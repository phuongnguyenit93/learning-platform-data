# Partitioning Keyspaces by Application, Environment, and Data Domain

## Learning Objectives

In the **Keys and Values** chapter of the **DATA_CACHING** module, this lesson helps you:

- Explain **key namespaces** (*keyspace partitioning*) and why application, environment, and data domain must be properly distinguished.
- Establish a stable, versioned, unambiguous cache key convention that does not expose sensitive information.
- Distinguish **name-based namespace separation** from **infrastructure and access isolation**.
- Add business dimensions (tenant, locale, region, currency, permissions, filters) when they affect the result.
- Connect key design to TTL, eviction, invalidation, cache stampede, Caffeine, Redis, and Spring Cache.
- Set verification criteria for correctness, freshness, capacity, and operational efficiency.

## 1. What Is a Key Namespace and Why Separate It?

A cache stores **key → value** pairs. If multiple data sources or services share one cache store, keys can collide unless their scope is clearly identified.

Consider the key:

```text
product:123
```

It does not indicate whether the data belongs to the **catalog** or **pricing** service; from **production** or **staging**; representing **product details**, **price**, or **stock**; or which data version the value follows. When two operations write the same key, one can overwrite the other's copy. Even without collisions, an overly broad delete can wipe out unrelated data.

A **key namespace** is an identifier structure used to group keys by ownership and meaning. In Redis systems, namespaces are commonly expressed using colon-separated prefixes:

```text
catalog:prod:product-detail:v3:tenant-42:sku-123:vi
```

This key indicates:

- **Owning application:** `catalog`.
- **Environment:** `prod`.
- **Data domain:** `product-detail`.
- **Cache contract version:** `v3`.
- **Scope and identity:** `tenant-42`, `sku-123`, locale `vi`.

Cached values are not the authoritative data source. Namespaces make caches easier to manage, reduce mix-ups, and aid invalidation, yet **key prefixes do not by themselves guarantee correctness, security, or resource isolation**.

## 2. Three Core Separation Dimensions

| Dimension | Question to Answer | Example | Risk If Missing |
| --- | --- | --- | --- |
| **Application / service** | Who owns, writes, and deletes the cache? | `catalog`, `pricing`, `recommendation` | Key collisions, mismatched value types, accidental deletion of another service's data |
| **Environment** | Which deployment does the data belong to? | `dev`, `staging`, `prod` | Test data appearing in production or actions hitting the wrong environment |
| **Data domain** | What kind of result is stored? | `product-detail`, `price-quote`, `availability` | Same ID yet different values and freshness requirements |

### 2.1. Separation by Application and Owner

Two services share product ID `SKU-123` while having different data contracts:

```text
catalog:prod:product-detail:v3:sku-SKU-123:locale-vi
pricing:prod:price-quote:v2:tenant-42:sku-SKU-123:VND
```

Assign **a single owner** to each cache group: who may write, read, and invalidate, and how values evolve across versions. If another service needs to read a cache owned by `catalog`, both sides must agree on schema, TTL, access permissions, and lifecycle. Do not treat a service's internal key as a contractless public API.

### 2.2. Separation by Environment

Example:

```text
catalog:dev:product-detail:v3:sku-SKU-123:locale-vi
catalog:staging:product-detail:v3:sku-SKU-123:locale-vi
catalog:prod:product-detail:v3:sku-SKU-123:locale-vi
```

Even with distinct names, if staging and production share **one Redis instance**, they still contend for memory, CPU, connections, eviction limits, or risk impact from global flush commands. Therefore, for critical production workloads, **isolate Redis instances/clusters, networks, and credentials/admin permissions** proportional to risk. Environment prefixes are an additional layer of distinction.

Redis logical databases (DB numbers) do not create independent security or resource boundaries. Redis Cluster supports only logical database `0`. Do not rely on DB 0 and DB 1 as a production isolation solution.

`environment` should come from trusted deployment configuration, never directly from client parameters.

### 2.3. Separation by Data Domain

One entity can produce multiple value types with different lifecycles:

```text
catalog:prod:product-detail:v3:sku-SKU-123:locale-vi
catalog:prod:category-tree:v1:locale-vi
pricing:prod:price-quote:v2:tenant-42:sku-SKU-123:VND
inventory:prod:availability:v1:warehouse-7:sku-SKU-123
```

Descriptions may change infrequently, whereas promotional prices and stock have completely different freshness requirements. Separating by **business-meaningful domain** enables:

- Defining dedicated TTLs and refresh policies.
- Identifying which events require invalidating which keys.
- Tracking hit ratio, miss ratio, key count, capacity, and evictions per group.
- Evolving serialization/schema for one value type with minimal impact on others.

Domain names should be specific enough that operators do not have to guess. `product` is usually more ambiguous than `product-detail` or `product-search-result`.

## 3. Recommended Key Structure Convention

A pattern applicable to many systems:

```text
<application>:<environment>:<domain>:<version>:<scope>:<identity>[:<variant>...]
```

| Component | Role | Notes |
| --- | --- | --- |
| `application` | Owning service | Stable across requests |
| `environment` | Dev/staging/prod | Trusted deploy config |
| `domain` | Kind of cached result | Governs TTL/invalidation by domain |
| `version` | Cache key/value version | Change on incompatible changes |
| `scope` | Tenant, region, or permission when needed | Never merge scopes with different results/authorization |
| `identity` | Record or query ID | Canonicalized, stable, unambiguous |
| `variant` | Locale, currency, sort, page... | Include every input that changes the result |

This template is a **suggested convention**, not a mandate that every application must use the exact same field count. If a field does not affect the result, omit it; if the result depends on another field, add it.

### 3.1. Cache Version Differs from API Version

In `product-detail:v3`, `v3` should be understood as the **cache contract version**, not by default the public API version or release number. When values or identity generation change incompatibly, changing the version lets old and new processes run side by side without overwriting each other's values.

Do not bump the version on every deployment if schema/semantics remain compatible, because creating a new namespace makes the cache cold and increases database load during warm-up.

### 3.2. Canonicalize Components

**The same logical request must generate the same key.** Define clearly:

1. Whether IDs are case-sensitive; **do not automatically lowercase** if the system distinguishes `sku-A` and `sku-a`.
2. How delimiters `:`, whitespace, Unicode, and special characters are encoded; do not concatenate raw inputs in a way that lets two different field combinations yield the same key.
3. Ordering and defaults for filters, sort, and page: equivalent parameter sets should yield the same key.
4. Key length limits and rules for overly long IDs or free-form query fields.
5. Which information **must not appear in plaintext** in keys: tokens, emails, phone numbers, secrets, session IDs.

For long input payloads, hash the **canonicalized representation**. However, hashing does not make low-entropy predictable data secret; when sensitive identifiers must be protected, consider HMAC with a secret key or opaque internal identifiers.

### 3.3. Do Not Omit Tenant Scope, Locale, and Authorization

A pricing API like:

```http
GET /price?product=SKU-123&currency=VND
X-Tenant-ID: 42
Accept-Language: vi
```

may also depend on **price list**, buyer contract, or promotion status. If prices differ between tenant 42 and 99, the key `pricing:prod:price:SKU-123` is **wrong** even though all three core layers are separated.

A valid representation could be:

```text
pricing:prod:price-quote:v2:tenant-42:sku-SKU-123:VND:price-list-B
```

If prices vary per user or session, reconsider whether a **shared cache** is appropriate. Never place sensitive identification or authentication data in keys.

**Verification rule:** If two valid requests can return different results, they must not share a cache entry unless another mechanism proves sharing is safe.

## 4. Generating Keys Consistently in Java

A compact helper example:

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class ProductCacheKeys {
    private static final Pattern SEGMENT =
            Pattern.compile("[A-Za-z0-9._-]{1,128}");

    private final String environment;

    public ProductCacheKeys(String environment) {
        this.environment = checked(environment);
    }

    public String detail(String tenantId, String sku, String locale) {
        return String.join(":",
                "catalog",
                environment,
                "product-detail",
                "v3",
                "tenant-" + checked(tenantId),
                "sku-" + checked(sku),
                "locale-" + checked(locale));
    }

    private static String checked(String value) {
        Objects.requireNonNull(value, "cache key segment");
        if (!SEGMENT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid key segment");
        }
        return value;
    }
}
```

How to call it:

```java
var keys = new ProductCacheKeys("prod");
String key = keys.detail("42", "SKU-123", "vi");

// catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:locale-vi
```

The example passes tenant ID `"42"` and the helper prepends `tenant-`. Passing `"tenant-42"` would yield `tenant-tenant-42`; therefore, the helper contract must specify that inputs are **raw IDs**, not already-prefixed segments.

The regex above suits simple ASCII IDs. For Unicode, paths, or free-form queries, use component encoding or canonicalized hashing instead of merely rejecting invalid characters. Reads, writes, and invalidations must **share the exact same key builder**, avoiding duplicated rules across codebases that drift out of sync.

## 5. Namespaces and Cache Lifecycle Policies

Separating prefixes defines scope, yet **does not automatically grant independent TTL, capacity, or invalidation per prefix**. Those behaviors depend on the provider and configuration.

### 5.1. Domain-Specific TTL and Freshness Requirements

| Domain | Example Characteristics | Design Approach |
| --- | --- | --- |
| `product-detail` | Descriptions change infrequently | TTL per acceptable staleness, invalidate on edit |
| `category-tree` | Rarely updated, heavily read | TTL and refresh mechanism upon config publish |
| `price-quote` | Changes by events, contracts | Short TTL or event-driven invalidation; avoid serving invalid prices |
| `availability` | Stock can change rapidly | Cache only when correctness holds; verify at authoritative source during transaction confirmation |

Too long a TTL serves stale data; too short a TTL lowers hit ratio and increases origin pressure. **Namespace names do not make stale data vanish** when the database changes.

### 5.2. Eviction and Memory Limits

In Redis, keys sharing one instance contend for the same memory budget and eviction policy. Adding a `pricing:` prefix does not give pricing its own RAM quota. A key explosion in one domain can evict another domain's entries.

When strong resource isolation is required, consider separate cache instances/clusters or application-level limits. In Caffeine, creating **separate cache objects** per domain allows independent `maximumSize`, `maximumWeight`, TTL, and policies aligned with application structure.

### 5.3. Scoped Invalidation

When product `SKU-123` updates its description, delete/refresh only the relevant `product-detail` variants by locale and tenant, without wiping inventory or pricing merely because they share a product ID.

Three common patterns:

- **Exact key deletion** when affected variants are known.
- **Publish invalidation events** to cache-holding consumers, handling late/duplicate events and consistency rules.
- **Switch namespace version** for wholesale schema or result-generation changes while ensuring old keys are reclaimed.

Avoid `FLUSHALL` or `FLUSHDB` to clear one domain in a shared store. `KEYS` on a large keyspace can cause severe blocking. `SCAN` iterates incrementally yet does not make prefix deletion **atomic** or provide a consistent snapshot while keys churn. At scale, design invalidation upfront rather than relying on full-cache scans.

### 5.4. Stampedes Do Not Disappear with Prefixes

A hot key expiring during thousands of concurrent requests can still trigger a **cache stampede**. Consider coalescing loads for the same key (*single-flight*), refresh-ahead, *TTL jitter*, or serving bounded stale values when business rules allow. Across multiple instances, an in-process lock alone does not prevent cluster-wide stampedes.

## 6. Applying by Cache Technology

### 6.1. Caffeine: Cache Names and Cache Instances in the JVM

Caffeine is an in-process Java memory cache. Two separate cache objects can share the same ID without key collisions because they reside in **two distinct storage structures**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSummary> productCache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .build();

Cache<String, CategoryTree> categoryCache = Caffeine.newBuilder()
        .maximumSize(2_000)
        .expireAfterWrite(Duration.ofMinutes(30))
        .build();
```

For one cache shared across multiple domains, you still need prefixes or keys with explicit type/scope. Across four instances, **each instance holds its own cache**, so you must account for multi-instance invalidation and per-instance hit ratios.

`maximumSize` bounds **entry count**, not bytes; if value sizes vary widely, consider `maximumWeight` and a `weigher`.

### 6.2. Redis: Shared Keyspace Over the Network

Redis allows multiple instances to read and write the same keys. Example:

```text
SET catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:locale-vi "<serialized-value>" EX 300
GET catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:locale-vi
```

`EX 300` sets a 300-second expiration. `<serialized-value>` is illustrative; real systems must standardize serialization and handle errors/timeouts.

**Redis Cluster:** Keys are distributed by hash slot. *Hash tag* syntax `{...}` can colocate keys in the same slot when multi-key operations genuinely require it. Do not blindly put `{tenant-42}` on every key of a large tenant, which can concentrate traffic onto one slot and create a hotspot. Standard prefixes do not require hash tags.

Redis namespaces are conventions; enforcing who can read/write/delete requires proper, tested **access controls, ACLs, networking, and credentials**. If environments share infrastructure, prefixes cannot prevent global admin commands or resource contention.

### 6.3. Spring Cache: Distinguish Cache Name from Entry Key

Spring Cache provides an abstraction for caching method results, for example:

```java
@Cacheable(
    cacheNames = "product-detail-v3",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public ProductDetail loadProduct(
        String tenantId, String sku, String locale) {
    return repository.loadProduct(tenantId, sku, locale);
}
```

With `loadProduct("42", "SKU-123", "vi")`, the key expression produces `42:SKU-123:vi`. The **physical storage key** depends on the provider and configuration. `cacheNames` separates caches within Spring yet **does not automatically include application/environment**.

When using Spring Data Redis, you can configure a prefix for cache names:

```java
RedisCacheConfiguration config =
        RedisCacheConfiguration.defaultCacheConfig()
            .computePrefixWith(
                cacheName -> "catalog:prod:" + cacheName + ":"
            )
            .entryTtl(Duration.ofMinutes(5));
```

This is an **illustrative configuration snippet**; `config` must be wired into `RedisCacheManager` and `prod` replaced by trusted deploy config. With cache name `product-detail-v3`, the prefix looks like `catalog:prod:product-detail-v3:...`. Having `@Cacheable` alone does not prove TTL, prefix, or eviction are active: verify the actual cache manager, applied configuration, and physical keys in a test environment.

With `@CacheEvict`, delete the exact cache name, entry key, and related cache tiers. If switching to the Caffeine provider, caches may already be separated in-process by name; physical namespace mechanics differ from Redis.

## 7. Changing Namespaces Without Disrupting the System

When value schema or identity construction changes, running multiple versions simultaneously can cause overwrites or deserialization errors if the old key is reused.

Reference workflow:

1. Identify the **incompatible** change and pick a new namespace, e.g., `product-detail:v4`.
2. Ensure old processes read/write `v3` and new processes read/write `v4` per their respective contracts during the overlap rollout.
3. Monitor **cold cache**: hit ratio drops, while origin QPS and p95/p99 may rise. Consider preloading hot keys when evidence justifies it.
4. Ensure `v3` keys have a TTL or bounded cleanup plan; do not leave old data occupying memory indefinitely.
5. Retire the old namespace only when certain no consumers still depend on it.

Multi-tier note: changing the Redis prefix does not automatically invalidate `L1` data in Caffeine. Application and distributed tiers need consistent versioning/invalidation rules.

## 8. Namespaces as an Operational Contract

Each cache group should document concrete operational details:

| Item | Example |
| --- | --- |
| Owner | `catalog` team |
| Authoritative data source | Catalog database |
| Key pattern | `catalog:prod:product-detail:v3:tenant-{id}:sku-{id}:locale-{code}` |
| Value type | `ProductDetailV3`, agreed serialization format |
| TTL | Based on acceptable staleness; never arbitrary |
| Invalidation | Delete exact variants by tenant and locale when description changes |
| Capacity and eviction | RAM/entry budget, monitor evictions and access frequency |
| Authorization | Explicit consumers allowed to read/write/delete |
| On cache failure | Timeout, rate-limited fallback to origin |
| Metrics | Hit/miss by domain, origin QPS, p95/p99, memory, excessive staleness |

When instrumenting, avoid using individual cache keys as **metric labels** if key counts are high; cardinality spikes can overwhelm observability backends. Aggregate by app, environment, domain, and low-cardinality groups, paired with dedicated hot-key inspection tools.

### Pre-Production Verification Checklist

| Scenario | Expected Outcome |
| --- | --- |
| Same SKU, different environment | No collision or mixing of staging/production data |
| Same ID, different application | Key belongs to proper owner and value type |
| Same SKU, different tenant | No cross-organization data leaks |
| Same SKU, different locale | No wrong-language responses |
| Schemas `v3` and `v4` running concurrently | No overwrites or deserialization errors |
| Product updated | Invalidates only relevant variants, leaving unrelated pricing/stock intact |
| Cache full | Eviction policy and limits behave as designed |
| Hot key expires | Origin does not suffer concurrent load beyond limits |
| Cache unavailable | Application applies appropriate timeout/fallback and load shedding |

## 9. Scenario Exercise

Three services share Redis: `catalog` stores product descriptions, `pricing` stores prices by tenant and currency, and `inventory` stores stock by warehouse. The team uses keys:

```text
product:123
price:123
stock:123
```

Besides production, the team deploys staging to test a new pricing feature. They want to add a `prod:` or `staging:` prefix and use a uniform 10-minute TTL.

**Questions:**

1. Rewrite the three keys with **application:environment:domain:version** and the required business dimensions.
2. Why is `pricing:prod:price:123` still insufficient if price depends on tenant and currency?
3. Is the `staging:` prefix enough to protect production from staging consuming excessive RAM or running broad delete commands?
4. When a product description changes while price and stock remain unchanged, which keys should be invalidated?
5. Should descriptions and inventory share the same 10-minute TTL? What criteria apply?
6. With Spring Cache + Redis, what must be verified to ensure prefix, cache name, and TTL are applied?

**Reference notes:**

- Candidate patterns: `catalog:prod:product-detail:v1:sku-123:locale-vi`, `pricing:prod:price-quote:v1:tenant-42:sku-123:VND`, and `inventory:prod:availability:v1:warehouse-7:sku-123`.
- Tenant/currency-dependent prices must include those dimensions in the key; otherwise wrong prices can be returned.
- Prefixes only separate names. Strong isolation requires separate infrastructure or strict limits and permissions.
- Delete/refresh only the relevant variants in the product-detail domain.
- TTL must reflect acceptable staleness and update frequency. For stock, transaction decisions may require verification against the authoritative source.
- Check the `CacheManager`/provider, prefix rules, key generator, TTL settings, and actual keys stored in Redis.

## Takeaways

Partitioning cache keys by **application, environment, and data domain** establishes clear ownership, lowers collision risk, and enables targeted invalidation. Keys must still distinguish **tenant, locale, currency, permissions, and result-altering parameters** to preserve correctness. To control freshness and capacity, combine namespaces with TTL, eviction, schema versioning, and stampede protection. To protect production, apply proper access controls and infrastructure isolation; prefixes are not a security mechanism. Finally, measure hit ratio, latency, origin load, and incidents per domain to verify operational value.
