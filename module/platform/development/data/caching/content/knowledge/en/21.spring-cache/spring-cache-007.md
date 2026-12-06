# Designing Keys with `key`, SpEL, and `KeyGenerator`

## 1. Why does cache key design determine correctness?

In a Java application using **Spring Cache**, a method can be annotated with `@Cacheable` so subsequent calls avoid querying the database or calling expensive APIs. This mechanism works correctly only if **two calls that can safely share a result actually map to the same key**, while two calls requiring different results receive **different keys**.

For example:

```java
@Cacheable(cacheNames = "products")
public ProductView getProduct(String sku) {
    return repository.findView(sku);
}
```

For the method above, Spring generates a default key from the `sku` parameter. That suffices if product data truly depends only on SKU. However, in a multi-tenant system, the returned value may also depend on:

- The tenant or organization owning the data;
- Language and locale;
- Currency or price list;
- User roles/groups if the response contains restricted fields;
- Schema version or pricing policy currently in force.

If a key omits a data dimension, the cache can return **context A's result to context B**. This is not merely a performance bug—it can produce wrong prices, wrong translations, or cross-tenant data leaks.

Conversely, if the key includes values that **do not alter the result**, such as a request ID or current timestamp, every request becomes a new key, dropping the hit rate and increasing database load.

This lesson belongs to the **Spring Cache** chapter of the **DATA_CACHING** module: learning to design caches to cut latency and data-source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, and applying Caffeine, Redis, and Spring Cache. The focus here is **rules for mapping method invocations to keys**, not scaling cache RAM.

After this lesson, you will:

1. Understand how the default `SimpleKeyGenerator` constructs keys.
2. Write `@Cacheable(key = "...")` using **Spring Expression Language (SpEL)** and know the available variables.
3. Distinguish `key`, `keyGenerator`, `condition`, and `unless`.
4. Design keys that are **dimension-complete, normalized, collision-free, and free of unnecessary sensitive data**.
5. Build custom `KeyGenerator` beans shared across methods, suited for both Caffeine L1 and Redis L2.
6. Ensure `@Cacheable`, `@CachePut`, and `@CacheEvict` adhere to the same key contract.
7. Test collisions, tenant isolation, versioned deployments, and observe hit/miss per cache region.

## 2. What does Spring Cache store under a key?

Spring Cache is an **abstraction**, not a standalone cache database. It translates method calls into operations on `CacheManager`/`Cache` provided by an implementation:

```mermaid
flowchart TD
    A["Caller invokes ProductService.getView(...)"] --> B["Spring Cache interceptor"]
    B --> C["Generate key from arguments + key/KeyGenerator"]
    C --> D["Look up key in Cache 'productView'"]
    D -->|HIT| E["Return cached value"]
    D -->|MISS| F["Invoke real method"]
    F --> G["Put result into cache if eligible"]
    G --> H["Return result"]
```

With standard `@Cacheable`:

- **Before the method runs:** select the cache, evaluate applicability conditions, and compute the lookup key.
- **On hit:** the method body may be skipped.
- **On miss:** execute the body, then decide whether to cache the result per policies such as `unless`.

The provider can be **in-JVM Caffeine**, **shared Redis**, or another cache. Spring resolves the key at the application layer; the provider determines comparison, serialization, region prefixes, and expiration.

### 2.1. Two parts of identity: cache name and cache key

A logical identifier typically looks like:

```text
Cache region: productView
Key:          tenant-A | SKU-42 | vi-VN | VND
```

Both the `productView` region and the key inside it participate in distinguishing data. Two methods using different `cacheNames` can share the same key without colliding **within their respective cache region contracts**. Two methods sharing **the same region** must ensure they never emit identical keys for distinct content.

With Spring Data Redis's `RedisCache`, a common configuration uses **a prefix derived from the cache name** to partition physical keys. Never assume every Redis serializer/configuration produces identical byte formats; inspect the real config, especially when running multiple application versions side by side.

## 3. How does the default `SimpleKeyGenerator` work?

When neither `key` nor `keyGenerator` is specified, Spring Cache normally uses `SimpleKeyGenerator`.

General rules:

| Method parameters | Default key |
| --- | --- |
| No parameters | `SimpleKey.EMPTY` |
| One standard single parameter | That parameter object itself |
| Multiple parameters | A `SimpleKey` holding the parameters in order |
| Arrays or special parameter types | Must check comparison/wrapping semantics of the active Spring version and runtime type |

Examples:

```java
@Cacheable("staticCatalog")
public CatalogSummary staticCatalog() { ... }
// No parameters: all calls in this region share one default key.

@Cacheable("products")
public ProductView bySku(String sku) { ... }
// One String: the sku value itself is typically the key.

@Cacheable("productByLocale")
public ProductView bySkuAndLocale(String sku, String locale) { ... }
// Two parameters: composite key ordered by sku, locale.
```

### 3.1. Default keys do not include the method name automatically

Suppose:

```java
@Cacheable("sharedProducts")
public ProductView findBySku(String value) { ... }

@Cacheable("sharedProducts")
public ProductView findByBarcode(String value) { ... }
```

Two methods sharing **the same cache name** and taking one `String` parameter can produce **the same key**, even though `"123"` carries two different meanings. If they return different content, that is a design collision.

Three main fixes:

1. **Separate cache regions:** `productBySku` and `productByBarcode`.
2. **Add business namespaces to keys:** `"sku:" + value` and `"barcode:" + value`.
3. **Use a shared `KeyGenerator` with method-distinguishing rules**, if multiple methods intentionally share a region.

Adding `#root.methodName` is not always ideal: renaming a method during refactoring creates a new namespace. Consider business identifiers and migration plans first.

### 3.2. Never pass arbitrary mutable objects as keys

A DTO parameter whose `equals/hashCode` depends on mutable fields causes unstable keys in Caffeine. A DTO lacking reliable value equality turns every request into a distinct key, causing continuous misses.

Dangerous example:

```java
class SearchFilter {
    String category;
    java.util.List<String> tags; // caller can still mutate
}

@Cacheable("search")
public SearchResult search(SearchFilter filter) { ... }
```

When using objects as keys, understand `equals/hashCode`, ownership, and serializability. For multi-attribute filters, **normalize into an immutable key** or use a `KeyGenerator` defining explicitly which fields affect output.

## 4. `@Cacheable(key = "...")`: specifying keys with SpEL

The `key` attribute on Spring Cache annotations takes a **SpEL expression**, not always a plain string literal.

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductView getBySku(String sku) { ... }
```

`#sku` references the parameter named `sku` when Spring detects parameter-name metadata. If parameter names are absent in bytecode/runtime, use positional form:

```java
@Cacheable(cacheNames = "products", key = "#p0")
public ProductView getBySku(String sku) { ... }
```

`#p0` and `#a0` both refer to the first parameter. Indexing starts at **0**, not 1.

### 4.1. Literal strings vs. variables

```java
// Use a concatenation expression with a single-quoted literal inside SpEL.
@Cacheable(cacheNames = "products", key = "'sku:' + #p0")
public ProductView getBySku(String sku) { ... }
```

Compare:

```text
key = "#p0"          → value of first parameter
key = "'sku:' + #p0" → string prefixed with "sku:"
key = "'sku:'"        → EVERY call uses the constant key "sku:" (bug-prone!)
```

Do not mistake `key = "sku"` for "read variable `sku`"; without `#` and proper literal quotes, the expression may not evaluate as intended. Write explicit expressions, test generated keys, and use `#p0` whenever parameter-name discovery is uncertain.

## 5. Key SpEL variables in Spring Cache

Inside the cache annotation context, Spring exposes a root object and method arguments.

| Expression | Meaning |
| --- | --- |
| `#p0`, `#a0` | First parameter |
| `#p1`, `#a1` | Second parameter |
| `#sku` | Parameter by name, when names are available to Spring |
| `#root.args[0]` | First parameter via root argument array |
| `#root.methodName` | Name of the intercepted method |
| `#root.method` | `Method` metadata |
| `#root.target` | Target object |
| `#root.targetClass` | Class of the target object |
| `#root.caches[0].name` | Name of the first active cache |
| `#result` | Available only in certain **post-invocation** contexts; never use as `@Cacheable` lookup key |

Example using method name when intentionally sharing a region:

```java
@Cacheable(
    cacheNames = "sharedCatalog",
    key = "#root.methodName + ':' + #p0"
)
public ProductView findBySku(String sku) { ... }
```

Drawback: refactoring the method name changes the key. For Redis keys shared across versions during rolling deploys, a **stable schema namespace** is more reliable than Java method names.

### 5.1. Parameter names and compiler flags

To use `#tenantId`, `#sku`, or `#locale`, ensure your build/bytecode lets Spring resolve parameter names—commonly via the `-parameters` Java compiler flag and your Spring version's matching support.

If the environment omits them, SpEL will fail to find names as expected. `#p0`, `#p1`, or `#root.args[n]` removes name dependence, yet breaks easily if parameter **order** changes.

**Rule:** after any method signature refactoring, test that **generated keys do not change unintentionally** and equivalent calls still hit the same entry.

### 5.2. Avoid `#result` in `@Cacheable(key=...)`

`@Cacheable` needs the key **before deciding whether to invoke the method**. Thus, it cannot depend on a value **computed only after running the method** for the initial lookup key.

By contrast, `@Cacheable`'s `unless` is evaluated **after the method executes**, so it can reference the result where Spring supports it:

```java
@Cacheable(
    cacheNames = "products",
    key = "#p0",
    unless = "#result == null"
)
public ProductView getBySku(String sku) { ... }
```

Never assume Spring represents `#result` identically across all wrappers, `Optional`, and versions; when using `Optional`, check the abstraction's unwrap contract and write integration tests against a real cache manager.

## 6. Choosing complete dimensions: tenant, language, currency, permissions

Suppose an API returns a product view:

```java
public ProductView getView(
    String tenantId,
    String sku,
    java.util.Locale locale,
    String currency
) { ... }
```

If the result depends on all four fields, keying solely on `sku` drops crucial context.

```mermaid
flowchart TD
    A["getView(tenant-A, SKU-42, vi-VN, VND)"] --> K["key = SKU-42"]
    B["getView(tenant-B, SKU-42, en-US, USD)"] --> K
    K --> C["One entry may be served to two different contexts"]
```

Instead, include every dimension that genuinely alters the result:

```java
@Cacheable(
    cacheNames = "productViewsV3",
    key = "#p0 + ':' + #p1 + ':' + #p2.toLanguageTag() + ':' + #p3"
)
public ProductView getView(
    String tenantId, String sku, java.util.Locale locale, String currency) {
    return repository.loadView(tenantId, sku, locale, currency);
}
```

This example is **intentionally simple to show the components**. If inputs can contain `:` or arbitrary characters, raw concatenation can collide. In production, use unambiguous encoding, input validation, and clear normalization rules, shown next.

### 6.1. Do not dump arbitrary headers into keys

If the output does not depend on `User-Agent`, request ID, or trace tokens, including them destroys reusability:

```text
key = tenant + sku + locale + requestId

Request A: requestId=abc -> entry 1
Request B: requestId=xyz -> entry 2
Even though ProductView is identical.
```

A field belongs in the key when it **actually changes the cached value or validity**. Conversely, omitting inputs that affect the output causes wrong data or permission leaks.

### 6.2. Security scope cannot be inferred from keys alone

Adding `tenantId` to the cache key **does not replace authorization checks**. The application must still verify the caller is allowed to read that tenant, preventing clients from modifying a tenant string in a URL and reading someone else's data.

For data **varying by individual permissions**, consider separating shareable base data from per-request personalized fields, attaching entitlement/policy versions, or avoiding caching sensitive portions. Never store access tokens or passwords directly in keys, especially in Redis where keys appear in operational tooling.

## 7. Normalize keys before choosing SpEL or `KeyGenerator`

Two inputs with identical business meaning can be formatted differently:

```text
locale "vi-vn", "vi-VN"           → may represent the same locale
currency "vnd", "VND"            → same currency code if contract is case-insensitive
sku "sku-42", "SKU-42"            → equivalent only if confirmed by domain rules
tags ["red", "new"], ["new","red"] → equivalent if filter is an unordered set
```

**Normalization** produces identical keys for equivalent inputs **without erasing real business distinctions**.

| Component | Reference rule | Risk of improper normalization |
| --- | --- | --- |
| Tenant ID | Canonical ID issued by auth system | Merging distinct tenants if stripping/trimming arbitrarily |
| SKU | Matches domain's actual case sensitivity | Merging two distinct SKUs |
| Locale | `Locale.toLanguageTag()` from valid `Locale` | Dropping region subtags, serving wrong translation |
| Currency | Uppercase with `Locale.ROOT` for ISO codes | Mixing prices across currencies |
| Filter tags | Sort/deduplicate **only if order is meaningless** | Merging order-sensitive queries |
| Page/sort | Preserve page, size, field, and direction | Returning wrong page/results |
| Time window | Normalize to UTC and contract granularity | Serving data from the wrong window |
| Feature/price revision | Include generation when data meaning changes | Stale entries served post-deploy |

Ideally, normalize at the **domain/service boundary** and build keys from validated values. Normalizing only inside SpEL leaves the method body reading raw inputs and potentially producing results inconsistent with key assumptions.

## 8. Avoiding collisions from ambiguous string concatenation

Example:

```text
Key = tenant + ":" + sku

tenant = "a:b", sku = "c" → "a:b:c"
tenant = "a",   sku = "b:c" → "a:b:c"
```

Two distinct parameter pairs generate the exact same key. Options:

1. **Restrict allowed characters** per component with real validation.
2. **Escape/encode** components and use a controlled delimiter.
3. **Length-prefix**: write character/byte length before each part for unambiguous framing.
4. **Immutable composite keys** with value equality for Caffeine, and an explicit serializer for Redis.

Length-prefix concept example:

```text
encode("a:b") = "3:a:b"
encode("c")   = "1:c"
→ "3:a:b1:c"

encode("a")   = "1:a"
encode("b:c") = "3:b:c"
→ "1:a3:b:c"
```

Do not shorten keys using `String.hashCode()`: 32-bit hashes collide. When hashing for length or privacy, use an algorithm strong enough for your threat model alongside prefixes/versions and canonicalization rules; hashed keys still require testing and proper tenant scoping.

### 8.1. Why avoid arbitrary `toString()`?

A DTO whose `toString()` depends on mutable fields, includes default class names, or shifts across versions produces keys that are:

- Unstable across deployments;
- Inconsistent between Caffeine object equality and Redis string conversion;
- Risking accidental inclusion of emails/tokens/PII;
- Verbose, inflating cardinality/size;
- Impossible to invalidate reliably when formatting changes.

**A key is a data contract**, designed and versioned like a stable interface—not a byproduct of debug logging.

## 9. `key`, `keyGenerator`, `condition`, and `unless` are not the same

| Annotation attribute | Timing/meaning | Example |
| --- | --- | --- |
| `key` | SpEL expression determining key per call | `key = "#p0"` |
| `keyGenerator` | Bean name implementing `KeyGenerator` in Java | `keyGenerator = "productKeyGenerator"` |
| `condition` | **Pre-invocation** check for whether caching applies | `condition = "#p1 != null"` |
| `unless` | **Post-result** check to skip writing to cache | `unless = "#result == null"` |

**Never specify both `key` and `keyGenerator` on the same cache operation**: they are mutually exclusive key-generation strategies, and Spring normally rejects configuring both.

Example:

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0",
    condition = "#p1 <= 100",
    unless = "#result == null"
)
public SearchResult search(SearchQuery query, int limit) {
    return source.search(query, limit);
}
```

**This example is key-safe only if `limit` does not alter `SearchResult` content.** If `limit` changes the number of returned items, keying solely on `query` is **wrong**, even though `condition` restricts caching to `limit <= 100`. Fix by putting `limit` in the key, or normalizing requests into a single shared result upfront.

`condition` **does not add parameters to the key**, and `unless` **cannot fix an under-scoped key** after the result is already computed.

### 9.1. A more accurate version with `limit`

```java
@Cacheable(
    cacheNames = "catalogSearchV2",
    key = "#p0 + ':limit:' + #p1",
    condition = "#p1 > 0 && #p1 <= 100",
    unless = "#result == null"
)
public SearchResult search(String normalizedQuery, int limit) {
    return source.search(normalizedQuery, limit);
}
```

If queries can contain `:` or extra filters, improve encoding. Here, the key elements simply illustrate **how `condition`'s role differs from `key`'s role**.

## 10. Deliberately selecting cache regions and version prefixes

One way to reduce collisions is **choosing narrow cache regions**:

```text
productBySkuV3
productByBarcodeV3
productPriceV4
categoryNavigationV2
```

Inside each region, keys can stay simpler. When schemas or data semantics change, consider four separate concerns:

- **Namespace/cache name version:** `productPriceV4` never misreads V3 entries.
- **Data revision:** track record versions to block stale fills.
- **TTL and eviction:** control how long entries are retained.
- **After-commit invalidation:** reflect source changes.

These are **four distinct concerns**. Bumping the version in the cache name does not make data inside V4 fresher; conversely, a new record revision does not ensure old apps parse a changed serializer schema.

### 10.1. Multi-version rolling deployments

```text
App version A: productViewV2
App version B: productViewV3

Both versions can run side by side during a rollout
without misdecoding each other's payloads if namespaces are separated.
```

In Redis, old keys continue using RAM until TTL/eviction/cleanup. Account for memory headroom and cleanup plans; avoid running `FLUSHALL` on shared Redis just to clear one namespace.

## 11. When is SpEL `key` enough, and when is `KeyGenerator` needed?

SpEL is convenient when keys involve only one or a few fields:

```java
@Cacheable(cacheNames = "productsV3", key = "#p0")
public ProductView getProduct(String sku) { ... }
```

However, when a domain requires **the exact same key algorithm** across several methods, duplicating SpEL expressions invites drift. For example, `@Cacheable` calls `locale.toLanguageTag()` while `@CacheEvict` forgets normalization, causing invalidation to miss the active entry.

| Criterion | SpEL `key` | Java `KeyGenerator` |
| --- | --- | --- |
| One or two simple arguments | Clear, concise | May be unnecessary |
| Multi-part encoding logic | Long, hard-to-read expression | Clean, unit-testable Java code |
| Shared across read/write/evict | Easy to duplicate inconsistently | Single contract definition |
| Normalizing complex lists/filters | Expressions become brittle | Easy null checks, sorting, type safety |
| Catching schema/scope errors | Hidden inside strings | Can validate and fail fast |
| Debugging exact key | Needs expression evaluation context | Call `generate(...)` directly in unit tests |
| Reusability | Per annotation | Shared bean across `ApplicationContext` |

**Principle:** use the simplest option that protects invariants. Do not build a custom `KeyGenerator` merely to `return params[0]` when `key = "#p0"` is clear and stable.

## 12. Implementing a testable custom `KeyGenerator`

Spring provides `org.springframework.cache.interceptor.KeyGenerator` with:

```java
Object generate(Object target, java.lang.reflect.Method method, Object... params);
```

`target` and `method` identify the call site; `params` holds runtime arguments. The return value is the **key** used by Spring Cache. A generator for distributed caches should emit **deterministic, immutable, serializer-compatible** values, avoiding nulls or object-identity dependence.

Example for `productViewV3` taking tenant, SKU, locale, and currency as its first four parameters:

```java
import java.lang.reflect.Method;
import java.util.Locale;
import java.util.Objects;
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.stereotype.Component;

@Component("productViewKeyGenerator")
public final class ProductViewKeyGenerator implements KeyGenerator {
    @Override
    public Object generate(Object target, Method method, Object... params) {
        if (params.length < 4) {
            throw new IllegalArgumentException(
                "productView key needs tenant, sku, locale, currency");
        }

        String tenantId = requireNonBlank((String) params[0], "tenantId");
        String sku = requireNonBlank((String) params[1], "sku");
        Locale locale = Objects.requireNonNull(
            (Locale) params[2], "locale");
        String currency = requireNonBlank(
            (String) params[3], "currency")
            .toUpperCase(Locale.ROOT);

        // Each part is length-prefixed to prevent collisions
        // even if tenant/SKU contains ':' or '|'.
        return "product-view:v3|"
            + part(tenantId)
            + part(sku)
            + part(locale.toLanguageTag())
            + part(currency);
    }

    private static String part(String value) {
        return value.length() + ":" + value;
    }

    private static String requireNonBlank(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }
}
```

This code uses Java versions supporting `String.isBlank()`. Each part is length-prefixed by **Java `String` UTF-16 code units**; within the same Java stack under consistent canonicalization, it frames keys unambiguously. If interacting with services in other languages, agree on an **explicit byte-encoding, normalization, and byte-length spec** rather than assuming `String.length()` equals UTF-8 byte length.

### 12.1. Why does `KeyGenerator` ignore `target` and `method`?

In this example, the generator is dedicated to **one logical cache region** and a shared parameter contract. The business identity is already encoded in the `product-view:v3` prefix, decoupling it from Java class/method names to make refactoring safer.

If sharing one generator across **distinct data meanings**, distinguish them by region/prefix or explicit method-metadata rules. Never let `findByBarcode` and `findBySku` emit identical keys just because both accept a `String`.

### 12.2. Why accept `params.length >= 4`?

A write method may accept a fifth `UpdateCommand` parameter while the cached view remains keyed by the first four fields. Sharing the generator across `read`, `update`, and `evict` works **if and only if** those first four parameters keep consistent order and meaning.

If a new parameter alters cached content, it must enter the key. Never "ignore everything after argument four" out of habit. Whenever changing method signatures, unit tests must re-verify the contract.

### 12.3. Canonicalization is a business contract

This example uppercases currency only because it assumes currency codes are case-insensitive. It **does not uppercase SKU**: if SKUs `a` and `A` are distinct codes, folding both to `A` creates collisions.

Locales are formatted via `Locale.toLanguageTag()`, yet incoming APIs must still validate supported languages/regions. Never call `Locale.getDefault()` inside a generator: host/process defaults vary and will produce different keys for the same request.

## 13. Using the generator in `@Cacheable`, `@CachePut`, and `@CacheEvict`

Once the `productViewKeyGenerator` bean is registered, each annotation can reference the same bean name.

### 13.1. Reading cache

```java
import java.util.Locale;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductViewReader {
    private final ProductRepository repository;

    public ProductViewReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productViewV3",
        keyGenerator = "productViewKeyGenerator",
        unless = "#result == null"
    )
    public ProductView getView(
            String tenantId, String sku, Locale locale, String currency) {
        return repository.findView(tenantId, sku, locale, currency);
    }
}
```

`ProductView` and `ProductRepository` are application-defined types. The generator works because the four-parameter order matches the contract. `ProductView` should be an **immutable snapshot** (or explicitly defensively copied) with Caffeine, since Spring Cache does not clone objects on hits.

### 13.2. Writing updated values

```java
@CachePut(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public ProductView updateView(
        String tenantId, String sku, Locale locale, String currency,
        ProductUpdateCommand command) {
    return productWriter.updateAndReturnView(
        tenantId, sku, locale, currency, command);
}
```

Here, `@CachePut` always runs the method body and puts the return value under the key. The generator inspects the first four arguments, **omitting `command`** under the assumption that the command mutates the same view's source data rather than defining a separate partition.

**Transaction warning:** do not assume `@CachePut` synchronizes atomically with the database. If the DB transaction rolls back after the cache updates, or the DB commits while the cache update fails, they diverge. In many apps, **after-commit invalidation** with versioned reloads is safer than direct puts; choose based on your contract.

### 13.3. Evicting the right entry

```java
@CacheEvict(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public void evictView(
        String tenantId, String sku, Locale locale, String currency) {
    // Can be empty if this is a dedicated invalidation service.
}
```

When called through the Spring cache proxy, the entry matching those four arguments is deleted per `@CacheEvict`. However:

- `@CacheEvict` does not automatically invalidate every locale/currency variant of the product.
- Passing `"vnd"` when reads used `"VND"` still matches because the generator normalizes both.
- If parameter order on the evict method differs from the read method, the generator produces the wrong key or throws a type error.
- In standard Spring AOP proxy mode, calling `this.evictView(...)` inside the same bean **bypasses the interceptor**.

Write **integration tests** invoking real Spring beans to confirm `@CacheEvict` forces the subsequent read to reload from the source.

## 14. Never accidentally cache across security contexts

A common anti-pattern:

```java
@Cacheable(cacheNames = "profile", key = "#p0")
public ProfileView profile(String userId) {
    return profileService.loadForCurrentPrincipal(userId);
}
```

This method returns different fields depending on **the current principal**, yet keys solely on `userId`. If an admin reads first and a regular user reads the same ID next, the cache can serve the admin's view.

### 14.1. Safer design patterns

1. **Separate non-sensitive shareable base data** from parts needing per-request authorization/personalization.
2. When caching permission-dependent views, include a **verified scope/entitlement version** in the key or cache per principal with TTL/invalidation on permission changes.
3. Never cache authorization decisions requiring immediate revocation without a freshness contract and reliable invalidation.
4. Never read `SecurityContextHolder` directly inside SpEL as a shortcut without considering async execution, service calls, background jobs, and key stability. Passing verified context into domain APIs is easier to test and audit.
5. Never use keys as an **access-control mechanism**: cache hits must still sit behind access checks in the right layer.

### 14.2. Cache poisoning risks

If callers can control keys without validating tenant, locale, resource ID, or schema, they can cause the app to store a response under a key read later by others. This is **cache poisoning via broken key partitioning**.

Mitigations:

- Validate and canonicalize inputs before the cache layer.
- Never place caller-tailored responses into shared regions.
- Partition namespaces by tenant/permission and enforce key formats.
- Test two principals with different roles, two tenants sharing a SKU, and delimiter-containing inputs.

## 15. Caffeine and Redis have different key semantics

Spring Cache supports multiple providers, yet **key compatibility does not happen automatically**.

| Aspect | In-JVM Caffeine L1 | Distributed Redis cache |
| --- | --- | --- |
| Entry identity | Java key object and `equals/hashCode` in JVM | Converted/serialized key, usually bytes/string |
| Mutable keys | Hash/equality can shift after storage | Serializing on write vs. read can produce mismatched bytes after mutation |
| Custom key objects | Records/value objects work if equality is sound | Needs explicit key converter/serializer compatible across pods/versions |
| Cache name prefix | Each region is a separate object/cache instance | Usually prefixed physically per region if configured |
| Key length/size | Object overhead in heap | String/byte length increases RAM and network I/O |
| Multi-instance invalidation | Local to that JVM instance only | Shared L2 updates, yet L1s on other JVMs persist |

### 15.1. String-returning key patterns migrate more easily

The generator in Section 12 returns a `String`, making Caffeine vs. Redis behavior easier to reason about **provided cache managers share the exact same logical key contract and matching serializer config**.

Yet **do not assume String keys guarantee cross-tier consistency**. Caffeine holds per-process objects while Redis holds a shared keyspace; cross-pod invalidation, replica lag, and stale fills still require dedicated handling.

### 15.2. Composite object keys in Caffeine

For Caffeine-only caches, an immutable record makes a clean key:

```java
record ProductViewKey(
    String tenantId, String sku, String localeTag, String currency) {}
```

This record uses value equality across immutable `String` fields. When migrating to Redis, the key serializer/`ConversionService` must support a stable representation; never rely on `record.toString()` if formatting can shift across deploys.

### 15.3. Two-tier caches need a unified key contract

```mermaid
flowchart LR
    R["getView(tenant, sku, locale, currency)"] --> G["Standard KeyGenerator"]
    G --> K["Stable String key"]
    K --> L1["Caffeine L1"]
    K --> L2["Redis L2"]
    L2 --> DB["Database"]
```

All tiers must agree on:

- Namespace and version;
- Canonicalization of tenant/SKU/locale/currency;
- Key serialization and region separation;
- Update/evict rules;
- Value freshness and version rules.

**A high cache hit rate returning the wrong tenant or currency is a correctness failure**, not an operational win.

## 16. Keys and TTLs are two orthogonal design axes

SpEL `key` and `KeyGenerator` decide **which entry is selected**. TTL decides **whether that entry remains alive and servable under policy**.

Common confusions:

- `@Cacheable(key = "#p0")` does not attach an expiration time.
- `@CacheEvict` deletes a key without stopping stale replicas/loaders from writing it back.
- Two keys differing by currency do not necessarily share the same TTL.
- Renaming a cache to V4 does not invalidate V3.
- `condition` and `unless` control cache usage/writes, not per-key TTLs.

Region-level Caffeine configuration example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ProductCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViewV3");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats());
        return manager;
    }
}
```

This assumes caching interception is enabled (typically via `@EnableCaching` or equivalent config) and this `CaffeineCacheManager` bean is active. Switching to `RedisCacheManager` requires configuring Redis expiration, serialization, and prefixes—it **never inherits Caffeine's TTL**.

## 17. Reads, writes, and deletes must share one key contract

Suppose a product view depends on `tenantId`, `sku`, `locale`, and `currency`. A price update can invalidate **multiple keys**:

```text
productViewV3:tenant-A:SKU-42:vi-VN:VND
productViewV3:tenant-A:SKU-42:vi-VN:USD
productViewV3:tenant-A:SKU-42:en-US:VND
productViewV3:tenant-A:SKU-42:en-US:USD
```

**Evicting one key** deletes only that exact variant, not every key for the SKU. Options:

| Option | Strength | Risk |
| --- | --- | --- |
| Know all variants upfront and evict each key | Precise, minimal collateral misses | Variant set may grow or change |
| Use a dataset-scoped cache region | Easy region clear | Broad clear raises misses and source load |
| Attach `dataRevision/generation` to values or keys | Detects stale data | Needs version tracking, old-key lifecycle, fencing |
| Maintain a per-product cache key index | Finds exact variants to evict | Index itself must stay accurate; races and overhead |
| Cache shared base data, render views downstream | Fewer variants to invalidate | Extra per-request projection work |

### 17.1. `@CacheEvict(allEntries = true)` has wide blast radius

```java
@CacheEvict(cacheNames = "productViewV3", allEntries = true)
public void clearAllProductViews() { }
```

`allEntries = true` wipes every entry in **the targeted cache region**, not "all keys sharing this SKU". Use it only for intentional full-region clears, never as a default on single-product price changes; on Redis or large caches, broad clears trigger misses and stampedes.

### 17.2. After-commit invalidation

Suppose:

```text
1. Writer UPDATEs database.
2. Database COMMITs revision 43.
3. Emit invalidation or advance generation/floor in cache.
4. Readers reload valid revision.
```

Never evict the cache **before commit** and let a concurrent reader reload revision 42 mid-transaction, holding 42 past commit. Nor assume `@CacheEvict` + `@Transactional` creates atomicity between DB and Redis/Caffeine. Inspect operation timing, transaction synchronization, and durable event delivery.

When invalidations must never be lost, use a **transactional outbox** and idempotent consumers. When slow loaders arrive after invalidation, use **version/generation fences at publish time**; good key design alone does not stop stale fills.

## 18. Avoid placing `@Cacheable` on methods with unstable outputs

A method that is not a pure function of its declared parameters:

```java
@Cacheable(cacheNames = "quotes", key = "#p0")
public Quote quote(String sku) {
    return pricing.priceFor(sku, currentUser(), clock.instant());
}
```

The key holds only SKU while the response depends on user and timestamp, so cache hits return wrong results.

### 18.1. Options

- If prices come from **a shared versioned price book**, include the price book and revision in key or value.
- If prices vary per user, separate shared **base price** caching from **personalized discounts** computed after authorization.
- If output depends on "now", use **explicit time buckets** or skip caching rather than keying by raw per-request timestamps.
- If checkout demands exact freshness, re-verify against the authoritative source rather than relying solely on cache.

**Never hide dependencies inside singleton beans or `ThreadLocal`s while keying only on visible parameters.** Key correctness depends on **every input affecting the result**, not just Java parameter declarations.

## 19. Canonicalize filter/sort/pagination queries deliberately

Example:

```java
public SearchResult search(
    String tenantId,
    String category,
    java.util.Set<String> tags,
    int page,
    int size,
    String sortField,
    String direction
) { ... }
```

If results depend on all parameters, keys must include all of them. Yet `Set` iteration order can vary; concatenating `tags.toString()` is unstable across pods/versions in Redis.

A canonicalized key can use:

```text
region = searchResultsV2
tenant = tenant-A
category = shoes
tags = sorted distinct ["blue", "running"]
page = 1
size = 20
sort = price ASC

key = encodeBySchemaV2(
    tenant, category, tags, page, size, sortField, direction)
```

**Sort tags only when the query treats tags as an unordered set.** For ordered priority lists, ranking weights, or order-sensitive filters, reordering changes semantics and must not be canonicalized as a set.

### 19.1. Are null, empty, and default equivalent?

```text
category = null
category = ""
category = "ALL"
```

They might all mean "all categories", or mean three distinct things. Fold them only when the domain defines identical behavior. A `KeyGenerator` can validate and normalize, while the method body must also use **the same normalized query** so request A's key never caches raw input B's divergent result.

### 19.2. Long keys and privacy

Filters with thousands of values create huge Redis keys, raising network, heap, and serialization overhead. You can hash canonical representations using a **suitable cryptographic digest**, provided you:

- Still retain or verify filter schema/version;
- Evaluate collision risks and information leakage for small/guessable inputs;
- Never use 32-bit `Object.hashCode()` as a durable cache identifier;
- Never expose tokens/passwords or sensitive queries raw in logs/metrics.

## 20. `@CacheConfig` and default generator configuration

When a class shares a cache region and key generator, declare them at class level:

```java
import org.springframework.cache.annotation.CacheConfig;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import java.util.Locale;

@Service
@CacheConfig(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public class ProductViewService {
    @Cacheable(unless = "#result == null")
    public ProductView getView(
            String tenantId, String sku, Locale locale, String currency) {
        return loadProductView(tenantId, sku, locale, currency);
    }
}
```

This is an illustrative structure: `loadProductView` and `ProductView` are domain components. `@CacheConfig` sets class defaults; method-level annotations override defaults per Spring rules. When a method specifies its own SpEL `key`, ensure it **does not accidentally inherit a conflicting `keyGenerator` on the same operation**.

Applications can also configure a global default `KeyGenerator` via Spring caching configuration, though changing it impacts **every method lacking an explicit key**. Assess backward compatibility across all regions before rollout; never change a global generator to fix one cache while triggering mass misses everywhere else.

## 21. Spring AOP proxy limits affecting keys directly

Spring Cache typically works through **proxy-based interception**. Even with perfect annotations and `KeyGenerator`, calls bypassing the proxy never touch the cache.

### 21.1. Self-invocation

```java
@Service
public class ProductFacade {
    @Cacheable(cacheNames = "productsV3", key = "#p0")
    public ProductView load(String sku) {
        return repository.findBySku(sku);
    }

    public ProductView loadTwice(String sku) {
        ProductView a = this.load(sku);
        ProductView b = this.load(sku);
        return b;
    }
}
```

In standard Spring proxy mode, `this.load(...)` inside the same class **bypasses the proxy**, skipping `@Cacheable`. If the database runs twice, the bug is not necessarily the key—check first whether the call is intercepted.

Cleaner design patterns:

- Extract `ProductViewReader` into a separate bean called through injection by the facade.
- Keep cached methods interceptable per Spring's visibility/AOP rules.
- Enable `@EnableCaching` or equivalent configuration.
- Test with a **real `ApplicationContext`** to verify annotations take effect.

Avoid habitually routing `this` via self-injected proxies when services can be structured cleanly instead.

### 21.2. Method visibility, `final`, and proxy modes

Constraints on `private`, `final`, and interface vs. class calls depend on proxy mode (JDK dynamic proxy vs. class-based proxy) and Spring version. To avoid surprises, examples use **public service methods invoked from another Spring bean**.

A unit test calling `new ProductViewReader(...).getView(...)` directly only tests the method body, **not Spring Cache**. That explains why `KeyGenerator` unit tests pass while the live system misses completely.

### 21.3. Keys do not synchronize concurrent calls by themselves

Two threads producing the exact same missing key will both load from the source unless the config/provider coalesces work.

```java
@Cacheable(
    cacheNames = "productsV3",
    key = "#p0",
    sync = true
)
public ProductView load(String sku) { ... }
```

`sync = true` coordinates same-key loads **when supported by the provider**, yet does not turn local Caffeine into cluster-wide distributed single-flight; it also restricts options like `unless` or multiple cache regions. Check your Spring/cache manager version contract rather than stacking `sync=true` with arbitrary options untested.

## 22. Unit testing `KeyGenerator` before running Spring

A sound `KeyGenerator` should be tested as a **deterministic function**: canonically equal inputs yield the same key; semantically distinct inputs yield distinct keys.

JUnit 5 example assuming `ProductViewReader` and `ProductViewKeyGenerator` defined above:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.lang.reflect.Method;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class ProductViewKeyGeneratorTest {
    private final ProductViewKeyGenerator generator =
        new ProductViewKeyGenerator();

    private final Method method;

    ProductViewKeyGeneratorTest() throws NoSuchMethodException {
        method = ProductViewReader.class.getMethod(
            "getView", String.class, String.class,
            Locale.class, String.class);
    }

    private Object key(
            String tenant, String sku, Locale locale, String currency) {
        return generator.generate(
            this, method, tenant, sku, locale, currency);
    }

    @Test
    void equivalentCurrencyAndLocaleProduceSameKey() {
        Object a = key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "vnd");
        Object b = key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-vn"), "VND");
        assertEquals(a, b);
    }

    @Test
    void tenantAndCurrencyAffectKey() {
        Object baseline = key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "VND");

        assertNotEquals(baseline, key("tenant-B", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "VND"));
        assertNotEquals(baseline, key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "USD"));
    }

    @Test
    void lengthPrefixPreventsDelimiterCollision() {
        Object a = key("a:b", "c", Locale.ENGLISH, "USD");
        Object b = key("a", "b:c", Locale.ENGLISH, "USD");
        assertNotEquals(a, b);
    }

    @Test
    void invalidInputFailsEarly() {
        assertThrows(IllegalArgumentException.class,
            () -> key("", "SKU-42", Locale.ENGLISH, "USD"));
        assertThrows(NullPointerException.class,
            () -> key("tenant-A", "SKU-42", null, "USD"));
    }
}
```

**What this tests vs. does not test:**

- Tests currency/locale normalization and delimiter collision prevention.
- Tests early rejection of invalid inputs.
- Does not test Spring `@Cacheable` interception, physical Redis namespaces, or provider serializers.
- Does not test whether invalidation removes the exact entry.

For complex filters, add **property-based tests** across large input sets: delimiters, Unicode, null/empty, reordered lists, length limits, cross-tenant, and versions. Never treat a handful of example tests as proof of collision-freedom for every encoder.

## 23. Integration tests must prove read/write/delete behavior

A suite with `@EnableCaching`, a test `CacheManager`, and real Spring beans should confirm:

```text
1. App calls getView(tenant-A, SKU-42, vi-VN, VND)
   => repository called once.

2. Repeat identical four parameters
   => cache hit, repository not called again.

3. Change tenant-A to tenant-B
   => cache miss; never receives tenant-A's view.

4. Change currency VND to USD
   => cache miss; accurate price/currency.

5. Call evictView(tenant-A, SKU-42, vi-VN, VND)
   through Spring proxy
   => next read reloads entry properly.

6. Call updateView with same four args and new command
   => value updates matching entry if design uses @CachePut.

7. Switch namespace v3 to v4
   => never misreads values/schemas from old region.
```

### 23.1. Do not miscount repository calls due to setup

If `@BeforeEach` calls the repository to seed fixtures before asserting a single call, reset mock counters after setup. Invoke **through proxied beans**, never `new` services. With Redis, use a dedicated test Redis instance to inspect physical key formats and post-eviction state; never touch production Redis.

### 23.2. Test both Caffeine and Redis backends if both are used

| Test | Caffeine | Redis |
| --- | --- | --- |
| Equivalent keys hit | Based on equality/string | Based on serialized bytes |
| Wrong tenant key never hits | Isolated entry in instance | Isolated key/prefix and permissions |
| Exact variant eviction | Removed inside JVM | Removed using matching serialized key format |
| Mutable composite key | Test hash/equality | Test key conversion and bytes |
| Rolling deploy | New pod L1 starts cold | Multiple app versions see shared Redis |
| TTL | Caffeine policy | `RedisCache` policy |

**Identical keys do not guarantee identical TTLs.** Successful Redis eviction does not clear Caffeine L1 on every pod; notification mechanisms and version/generation checks are required for multi-tier caches.

## 24. Inspecting generated keys without exposing sensitive data

During debugging, it is tempting to log every parameter and key:

```text
DEBUG cache-key = tenant-A:user@example.com:token=...
```

That is an anti-pattern. Keys enter logs, traces, metric labels, and Redis operational tools.

**Prefer:**

- Logging `cacheName`, request type, generator name/version, and a deliberate hash when correlation is needed.
- Never logging passwords, access tokens, session cookies, or sensitive PII inside keys.
- Controlling metric label cardinality: `key=<every SKU>` creates massive cardinality.
- Enabling debug logging conditionally and temporarily.
- If masking sensitive IDs, evaluate HMAC/digests with proper key management; hashing does not grant authorization.

### 24.1. Controlled collision debugging

When two requests with different content share a key:

1. Capture **sanitized input dimensions** and the cache region.
2. Run `KeyGenerator.generate(...)` in a unit test with representative inputs.
3. Compare actual provider-serialized key bytes.
4. Check if another method shares the same cache region.
5. Verify no self-invocation or bypassed annotation caused a false diagnosis.
6. If key format must change, version the namespace and plan invalidation/warming.

## 25. Performance and cost of overly short or overly long keys

A good key is not just correct—it is **cheap to construct and store**.

### 25.1. Omitting dimensions inflates hit rate artificially

Suppose:

```text
Traffic: 10,000 requests/min
Wrong key: SKU only, omitting tenant
Hit rate: 99%

Outcome:
  Dashboard looks great.
  Yet some requests receive another tenant's data.
```

Never pick a key to maximize hit rate. **Correctness comes first**; optimize performance afterward.

### 25.2. Adding too many dimensions fragments the cache

```text
Request A: SKU-42, locale=vi-VN, requestId=001
Request B: SKU-42, locale=vi-VN, requestId=002

If key contains requestId:
  Two cache entries hold nearly identical values.
  Memory grows, hit rate drops, DB QPS rises.
```

Include only inputs that affect output; for mostly static data with small per-user variations, cache the **common portion** and compute per-user adjustments separately.

### 25.3. Key object and Redis serialization overhead

Building `String`s via concatenation/length-prefixing incurs allocations; multi-layer JSON encoding or cryptographic signing on every hit costs even more. In Caffeine L1, key objects consume heap. In Redis L2, byte length adds RAM, network, and command cost.

Measure:

- Key length p50/p95/p99 and total memory spent on keys.
- CPU/allocations for key generation, especially on large filter queries.
- Hit/miss and distinct keys/sec per region.
- Source DB/API QPS from misses; request p95/p99 latency.
- Size/TTL evictions and Redis memory pressure.
- Cost of old versioned namespaces lingering through rolling deploys.

Never optimize keys by dropping a meaningful business dimension. Preserve partitioning first, then refine canonicalization and data-caching models.

## 26. Design scenario: multi-tenant, multi-language storefront

A commerce system exposes:

```text
GET /tenants/{tenantId}/products/{sku}?locale=vi-VN&currency=VND
```

Inputs:

| Component | Affects view? | Key rule |
| --- | --- | --- |
| Tenant ID | Yes: separate pricing and catalog | Authorized tenant ID |
| SKU | Yes | Domain product ID |
| Locale | Yes: localized name and description | Canonicalized tag |
| Currency | Yes: unit/displayed price | Standard ISO currency code |
| Trace ID | No | **Exclude from key** |
| Access token | Used for auth, not view identity | **Never put raw token in key** |
| Policy revision | Possibly, if pricing/view depends on policy | Include in key/value per contract or invalidate on change |

### 26.1. Simple approach with SpEL

```java
@Cacheable(
    cacheNames = "productViewV3",
    key = "#p0 + ':' + #p1 + ':' + #p2.toLanguageTag() + ':' + #p3"
)
public ProductView getView(
    String tenantId, String sku, Locale locale, String currency) { ... }
```

This is readable, yet safe only when input characters are validated/canonicalized against collisions and every read/evict method uses the exact same expression.

### 26.2. Approach using `KeyGenerator`

```java
@Cacheable(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public ProductView getView(
    String tenantId, String sku, Locale locale, String currency) { ... }
```

This centralizes canonicalization/encoding into a unit-tested bean reused by updates/evictions, simplifying multi-pod and multi-backend compatibility checks.

### 26.3. When product price changes

Suppose the database commits revision 43 of `SKU-42` for tenant A. Tenant A's locale/currency entries may now be stale. Never evict only `tenant-A:SKU-42:vi-VN:VND` if customers also read `en-US:USD`.

Possible plan:

1. Identify the **affected variant set** to invalidate, or restructure caching around shared base pricing with fewer variants.
2. Emit after-commit invalidations, using retries/outbox if reliability demands it.
3. On reload, check revisions and block slow loaders from writing after invalidation.
4. Monitor miss/load spikes and protect the database with concurrency/rate limits.

**A proper `KeyGenerator` finds the right entry; it does not know every other entry depending on the same product.** That is why key design must go hand in hand with invalidation.

## 27. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Key contains only SKU in multi-tenant app | May serve wrong tenant's data | Include verified tenant or split regions |
| Omitting currency/locale when output varies by them | Wrong price/translation | Include all dimensions and canonicalize |
| Putting request ID or exact timestamp in key | Low hit rate, keyspace bloat | Keep only business-meaningful inputs |
| Sharing one cache name across methods with identical default keys | Collisions between distinct return types | Split regions or namespace by method |
| Using mutable DTOs/arrays as keys without checking equality | Unstable lookups/evictions | Immutable keys with value equality |
| Concatenating delimiters without escaping | Distinct argument sets yield identical keys | Length-prefix or proper encoding |
| Using `#sku` when compiler omits parameter names | Runtime expression/key failure | Enable `-parameters` or use `#p0` and test |
| Using `#result` in `@Cacheable` lookup key | Key unknown before invoking method | Use parameters for lookup keys, `#result` post-call |
| Using `condition` instead of key components | Differing requests share one key | Include differentiating inputs in key |
| Declaring both `key` and `keyGenerator` | Invalid cache operation configuration | Pick one |
| Generator relying on DTO `toString()` | Unstable keys, info leaks | Canonical format and version |
| Read and evict methods with differing param order | Evicts wrong key, stale data persists | Shared contract + tests |
| Calling cached method via `this` | Spring proxy bypassed | Invoke through another Spring bean |
| Assuming `@CachePut` rolls back with DB | DB/cache diverge on errors | After-commit, invalidate/outbox, revisions |
| Wiping whole region on single product edit | Stampede, source load spike | Evict exact variants or redesign keys |
| Changing key format without versioning namespace | Old/new pods misread data | Versioned regions and rollout plan |
| Assuming Redis serializer matches Caffeine equality | Hits differ across tiers | Test real keys and serializers |
| Logging keys with tokens/PII | Data leaks, high metric cardinality | Redact, hash/correlate safely |
| Optimizing hit rate while ignoring freshness | Serves stale data very quickly | TTL, invalidation, versioning/fencing |

## 28. Self-check exercises

**Question 1.** What default keys does Spring Cache generate when a method has zero parameters, one `String` parameter, and two parameters?

**Question 2.** Two methods `findBySku("123")` and `findByBarcode("123")` share `cacheNames="products"` without specifying keys. What can happen?

**Question 3.** How do `key = "#p0"` and `key = "'sku:' + #p0"` differ?

**Question 4.** What advantage does `#p0` have over `#sku` when the build omits parameter names? What risk does it carry during refactoring?

**Question 5.** Why is `#result` unsuitable for `@Cacheable(key=...)`, whereas `unless` can inspect `#result`?

**Question 6.** Does `condition = "#p1 < 100"` automatically include `p1` in the cache key? What if the method output varies with `p1`?

**Question 7.** Two pairs `("a:b","c")` and `("a","b:c")` are joined with `:`. How do you prevent collision?

**Question 8.** Why might `List.copyOf(filter.tags)` still be unsafe for a filter key if elements inside the list remain mutable?

**Question 9.** A method returns the same product priced per tenant and currency. Is keying only on SKU safe? What else must be checked beyond the key?

**Question 10.** When is a `KeyGenerator` preferable to a short SpEL expression?

**Question 11.** If `@Cacheable` and `@CacheEvict` share a `KeyGenerator` yet their method signatures order parameters differently, what errors can happen?

**Question 12.** Why does directly testing `new ProductViewReader(...).getView(...)` fail to prove Spring annotation caching works?

**Question 13.** Do `RedisCache` and Caffeine guarantee matching physical keys when a `KeyGenerator` returns a custom record object?

**Question 14.** Updating a product's price requires removing four locale/currency variants. Does `@CacheEvict` on one key delete all four?

**Question 15.** Why must `@CachePut` and database transactions coordinate commit timing? Does a right key prevent stale fills?

**Question 16.** If a key is `tenant + sku + locale + currentRequestId`, how does hit rate behave? Should `currentRequestId` be removed?

### Suggested answers

1. Zero parameters: `SimpleKey.EMPTY`. One standard parameter: that value itself. Multiple parameters: `SimpleKey` holding the arguments in order.
2. **Key collision** within the same region, returning barcode results for SKU calls or vice versa. Split regions or add namespaces.
3. `#p0` is the first argument directly; the second prepends literal `sku:` to it.
4. Does not require parameter names in bytecode; however, reordering parameters changes the key's meaning.
5. `@Cacheable` lookup needs the key before calling the method; `unless` runs after obtaining the result to decide whether to cache.
6. **No.** `condition` only decides whether caching applies to that call; `limit` must enter the key if it alters output.
7. Use validation/encoding or **length-prefix** components.
8. Only the list structure is copied; mutable elements can still change `equals/hashCode` or key serialization.
9. Unsafe when prices vary by tenant/currency; you must also authorize the tenant and enforce freshness/invalidation.
10. When multiple dimensions, complex canonicalization/encoding, or shared contracts across multiple methods are needed.
11. It can generate different keys for identical data or throw `ClassCastException` on parameter casts.
12. Direct calls bypass the Spring proxy, so the `@Cacheable` interceptor never runs.
13. No. Verify conversions/serializers and shared key contracts; canonical strings are usually simpler.
14. No. Key-based `@CacheEvict` deletes only that key; removing variants requires a dedicated strategy.
15. Caches can update before DB commit or diverge on rollback; a right key does not replace versioning/fencing, after-commit, and invalidation.
16. Each new request ID spawns a new key, killing reuse and bloating memory; remove it if output does not depend on that ID.

## 29. Production rollout checklist

- [ ] Each region has a defined contract of **which inputs alter results** and cache lifetime.
- [ ] `@Cacheable` keys include required tenant, locale, currency, filters, page/sort, and permission scope.
- [ ] No request IDs, arbitrary timestamps, or output-irrelevant data added to keys.
- [ ] All keys canonicalized per **domain** rules, never collapsing distinct IDs.
- [ ] Encoding prevents delimiter collisions, and keys remain stable across instances/deploys.
- [ ] No raw tokens/passwords/unnecessary PII inside cache keys or metric labels.
- [ ] With SpEL, parameter-name preservation or `#p0` verified; re-tested after method refactors.
- [ ] No `#result` in `@Cacheable` lookup keys and no simultaneous `key`/`keyGenerator`.
- [ ] Custom `KeyGenerator` returns non-null, immutable/deterministic keys and handles null/invalid inputs cleanly.
- [ ] Read/write/evict methods share **the same key contract**; integration tests call through Spring proxies.
- [ ] Verified self-invocation, `@EnableCaching`, proxy visibility, and `CacheManager` wiring.
- [ ] Tested two tenants with same SKU, multiple locales/currencies, Unicode/delimiters, and filter ordering.
- [ ] Caffeine and Redis use serializers, namespaces/prefixes, and versions compatible with the contract.
- [ ] Key format/schema changes use versioned namespaces and old-key cleanup plans.
- [ ] After-commit DB invalidation covers **all affected variants**; avoid clearing entire regions needlessly.
- [ ] TTLs, memory limits, backpressure, and stampede protection in place for region version switches/clears.
- [ ] When strong freshness is needed, minRevision/version guards exist rather than relying on right keys alone.
- [ ] Measure hits/misses, distinct key counts, size/evictions, source QPS, p95/p99, and cross-tenant errors.

**Conclusion:** In **DATA_CACHING**, Spring Cache's `key` is not just a quick string to "turn on caching". It defines **the sharing boundary across requests**: missing a dimension risks returning the wrong tenant, price, or language; adding extra dimensions fragments the cache and increases source load. `SimpleKeyGenerator` fits simple cases, SpEL works inline on annotations, and `KeyGenerator` centralizes testable canonicalization contracts. To deploy safely, align keys across `@Cacheable`, `@CachePut`, and `@CacheEvict`, verify Spring proxy behavior, account for Caffeine vs. Redis differences, and combine TTL, after-commit invalidation, versioning/fencing, and real metrics. **A right key is necessary for a cache to be both fast and accurate, yet it does not replace system-wide freshness and consistency policies.**
