# Designing Stable Keys from Identity and Query Parameters

> **Module:** DATA_CACHING · **Chapter:** Keys and Values
>
> A cache is only safe when each *cache key* accurately identifies the result allowed to be reused. In the DATA_CACHING module, key design is the starting point for reducing latency and data source load while controlling correctness, freshness, and capacity. TTL, eviction, invalidation, cache stampede prevention, or choosing Caffeine/Redis/Spring Cache will not fix the bug where **two different results are assigned the same key**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **object identity**, **query parameters**, **access context**, and **data/representation version** in a cache key.
2. Define key **stability**, **semantic uniqueness**, and **reproducibility**; explain two failure modes: key fragmentation and key collision.
3. Canonicalize query parameters according to business semantics: default values, filter sets, sort order, pagination, dates/times, language, time zone, and tenant scope.
4. Build structured keys that avoid string-concatenation ambiguity; know when to use encoding, hashing, and versioning.
5. Apply keys in Caffeine, Redis, and Spring Cache; test correctness, data isolation, and hit rate effectiveness.

## 1. What Does a Cache Key Actually Identify?

Suppose an API reads a product description:

```http
GET /api/products/982?lang=vi
X-Tenant-Id: tenant-42
```

You cannot simply use the key `product:982` if product `982` for a different tenant or a different language returns different content. For contextual results like this example, a readable key is:

```text
catalog:product:v2:tenant:tenant-42:id:982:lang:vi
```

The key has four parts: the data type namespace (`catalog:product`), the key convention version (`v2`), the actual identity (`tenant-42`, `982`), and the parameter affecting the content (`vi`). Include `lang` in the key only when the content actually varies by language.

Logically, think of it as:

```text
result = F(data source, identity, parameters, context, access permissions)
key    = K(version, identity, canonicalized parameters, relevant context)
```

**Critical invariant:** While a cache entry is considered valid, **two requests with the same key must be allowed to receive the same result**. If an input component can make the result differ, that component must be reflected in the key, or reuse must be protected by another sufficiently strict mechanism (such as re-validating permissions when returning data).

Conversely, two semantically equivalent requests should produce **the same key** to leverage the cache:

```text
?tags=redis&tags=spring&page=0
?page=0&tags=spring&tags=redis
```

The two requests above can be equivalent **if** the API defines `tags` as an unordered set where duplicates may be removed and `page=0` is the default. If the API treats tag order as priority order, then they are **not** equivalent. Canonicalization rules must come from actual query behavior, never guesswork.

### Two Symmetric Errors

| Error | Example | Consequence |
| --- | --- | --- |
| **Missing distinguishing component** (*semantic collision*) | Using only `product:982` across tenants; omitting `currency` when converted prices differ | Returning wrong data, or even leaking data across tenants |
| **Extra component or lack of canonicalization** (*fragmentation*) | Adding a random request ID; preserving filter order when order has no meaning | One result is split across many keys, causing low hit rate and higher RAM consumption |

These are errors in **how a request is mapped to a key**. They differ from hash function collisions: a strong hash function has a very low collision probability, yet it cannot rescue a design that omitted tenant or access permissions.

## 2. Four Groups of Information to Consider

| Group | Example | Question to Answer |
| --- | --- | --- |
| **Identity** | Product ID, article ID, document ID, tenant ID | Is the ID globally unique or only within a tenant? Does it change when a display name changes? |
| **Query parameters** | Filters, keywords, sort field, sort direction, page/size, cursor | Which parameters change membership, ordering, or representation of the result? |
| **Context** | Locale, currency, time zone, enabled features, permission version, user/permission group | With the same ID and filters, can different contexts see different results? |
| **Version** | Key structure `v3`, data revision, schema/serializer version | When data or presentation rules change, can older entries still be read safely? |

**Stable identity** should prefer system-managed IDs over display names or mutable data. For example, use `user:6f2...` instead of `user:nguyen-van-a`, because users can rename themselves. However, a global ID still does not replace access control checks.

**Include context only when it affects the result.** If a product description is public and identical for everyone, putting the user ID in the key only creates thousands of useless copies. If pricing depends on customer tier, omitting the price tier produces wrong results.

### Dependency Matrix Before Writing Code

Consider the API `GET /catalog/search` returning a product list:

| Input | Can the result change? | Include in key? |
| --- | --- | --- |
| `tenantId` from authentication context | Yes, different tenants have different data | **Yes**, if using a multi-tenant shared cache |
| `q` after applying the exact search logic | Yes | **Yes** |
| `tags` defined by the API as a set | Yes, but tag order does not change the result | **Yes**, in canonicalized set form |
| `page` and `size` | Yes, changes the returned data slice | **Yes** |
| `sort=price,asc` | Yes, changes order and items per page | **Yes**, both field name and direction |
| `locale` | Yes if names/descriptions are localized | **Yes** in this case |
| `X-Request-Id` used only for tracing | No | **No** |
| Current timestamp | Only if the query uses a time-dependent concept | Must **define snapshot/bucket time**, do not use arbitrary `now()` |

This matrix should be verified against the actual query, serializer, authorization logic, and environment variables used by the code.

## 3. Stability: Same Meaning, Same Key

A good key generation function satisfies three properties:

1. **Deterministic:** The same canonicalized input data produces the same key across all calls, all instances, and after restarts.
2. **Complete:** Every difference that can change the result is accounted for, or a policy prevents improper reuse.
3. **Canonical:** Different representations that are business-equivalent are reduced to the same canonical representation.

Examples of canonicalization:

| Initial Input | Expected Canonical Representation | Condition for Validity |
| --- | --- | --- |
| `tags=[spring,redis]` and `tags=[redis,spring]` | `[redis,spring]` | Tags are a **set**, order has no meaning |
| Omitted `page` and `page=0` | `page=0` | API actually uses default 0 |
| Omitted `size` and `size=20` | `size=20` | API actually uses default 20 |
| `q=%20Redis%20` and `q=Redis` | `q=Redis` | Query engine also trims leading/trailing whitespace |
| `locale=vi-vn` and `locale=vi-VN` | `vi-VN` | Locale resolver treats them as equivalent |
| `sort=name,asc` and no sort passed | Same representation | Only when the official default is `name,asc` |

Do not automatically lowercase every keyword, strip all Vietnamese diacritics, deduplicate every list, or round every number. For instance, a case-sensitive search query, exact product-code lookup, or priority-ordered filter will change meaning if over-canonicalized.

### Canonicalize at a Single Boundary

The flow should be:

```mermaid
flowchart LR
    A["HTTP request"] --> B["Parse + validate"]
    B --> C["Apply defaults and canonicalize semantically"]
    C --> D["Immutable SearchSpec"]
    D --> E["Build key"]
    D --> F["Run source query"]
    E --> G["Cache lookup"]
    G -->|Miss| F
    F --> H["Write cache and return result"]
    G -->|Hit| I["Return cached result"]
```

The core point is that **the key generator and the source query must receive the same canonicalized input structure**. If the key sorts filters while query code still interprets filter order as significant, an incorrect semantic collision will occur. If the key layer trims whitespace while search does not, two different results may share a key.

## 4. Structured Key Design and Avoiding Ambiguity

An operationally friendly convention:

```text
<domain>:<resource>:<key-version>:<scope>:<identity>:<variant>

catalog:product:v2:tenant:42:id:982:lang:vi
catalog:search:v3:tenant:42:sha256:<digest>
```

The exact convention can vary, but it should:

- Have a **namespace** to prevent one module from overwriting another module's keys.
- Have a **version** when changing key structure or result meaning.
- Have an **access scope** sufficient to avoid returning data across tenants/users/roles.
- Have clear encoding and length bounds; do not let arbitrary user input break the structure.
- Use consistent naming across code, metrics, operational runbooks, and invalidation mechanisms.

### Do Not Simply Concatenate Strings with Colons

A careless example:

```text
key = tenantId + ":" + productId
```

Two input pairs `("a:b", "c")` and `("a", "b:c")` both produce `a:b:c`. If the delimiter can appear inside the input, this is already a collision before Redis/Caffeine is even involved.

Solutions include **component encoding** with a stable rule (appropriate percent-encoding), **length-prefixed strings**, or a **canonical serializer** for a predefined structure. With length-prefixed encoding:

```text
part("a:b") + part("c") = "3:a:b1:c"
part("a") + part("b:c") = "1:a3:b:c"

part(x) = length(x) + ":" + x
```

When using length prefixes, you must standardize whether you count characters or bytes and the byte encoding (such as UTF-8) across languages/applications. In Java, `String.length()` counts UTF-16 code units, not UTF-8 byte length. If keys must be reproduced cross-language, specify an explicit byte-based encoding.

### Hashing Long Query Parts

For large filter sets, you can hash the **canonicalized representation**:

```text
canonical = "tenant=42;query=redis;tags=[backend,spring];page=0;size=20;sort=price:asc;locale=vi"
key       = "catalog:search:v3:" + SHA256(canonical)
```

The example above only illustrates canonical content, not a production-safe concatenation format. An implementation must use a serializer and unambiguous escaping/length rules.

SHA-256 yields compact, fixed-size keys with a very low technical collision probability. **SHA-256 is not protective encryption**: low-entropy input values (such as emails or phone numbers) can be guessed from the hash. Avoid putting PII, tokens, passwords, or secrets in keys; when an identifier must be derived from sensitive information, carefully review a dedicated design, potentially using HMAC with a secret key and appropriate key rotation. HMAC also does not replace access control.

## 5. Java Example: From Canonicalized Query to Reproducible Key

Build a query model already **validated and canonicalized** by the controller/service. Assume business logic confirms:

- `tagIds` is a set, so order does not matter.
- `sortFields` is an *ordered* list, because sort priority order is meaningful.
- `queryText` has been cleaned using the exact search engine logic.
- `locale` is a canonical string per the API convention.
- `tenantId` comes from the authenticated identity; clients cannot arbitrarily claim another tenant.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

// All fields are already validated/canonicalized at the input boundary.
public record SearchSpec(
        String tenantId,
        String queryText,
        Set<String> tagIds,
        List<String> sortFields,
        int page,
        int size,
        String locale
) {}

public final class CatalogCacheKeys {
    private CatalogCacheKeys() {}

    // Count UTF-8 bytes to avoid ambiguity across systems.
    private static String part(String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        return bytes.length + ":" + value;
    }

    private static String sha256(String text) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(text.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    public static String searchKey(SearchSpec spec) {
        // Tags are a set => sort; sortFields order must be preserved.
        String tags = spec.tagIds().stream()
                .sorted()
                .map(CatalogCacheKeys::part)
                .collect(Collectors.joining());

        String sort = spec.sortFields().stream()
                .map(CatalogCacheKeys::part)
                .collect(Collectors.joining());

        String canonical = part(spec.tenantId())
                + part(spec.queryText())
                + part(tags)
                + part(sort)
                + part(Integer.toString(spec.page()))
                + part(Integer.toString(spec.size()))
                + part(spec.locale());

        return "catalog:search:v3:" + sha256(canonical);
    }
}
```

This snippet uses Java 17+ (for `record` and `HexFormat`); the two `public` types `SearchSpec` and `CatalogCacheKeys` must be placed in their respective Java files. The example assumes all fields are non-`null`, and `tagIds` and `sortFields` are valid and free of semantically duplicate values. A real implementation must validate `page >= 0`, keep page size within bounds, allow only valid sort fields, validate locale, and ensure `queryText` is canonicalized **with the exact same query logic**. Each field of `SearchSpec` appears in a fixed order in `canonical` with a UTF-8 length prefix; `tags` and `sort` also encode themselves unambiguously.

If a result-changing field is added, such as `currency` or `priceGroup`, you must update `SearchSpec`, the key builder, and the version convention. Never silently add a filter condition to the source query while forgetting to extend the key.

### Common Pitfall: Sort Order

```text
sort = ["price:asc", "rating:desc"]
sort = ["rating:desc", "price:asc"]
```

These two lists are **not** equivalent. Alphabetically sorting the sort list to "stabilize" it will produce the same key for two different priority orders. Only sort `tagIds` when they truly have set semantics.

### Common Pitfall: Dates, Times, and "Today"

The API `/orders?from=...&to=...` should canonicalize according to the time model defined by business logic. For example, the same instant may be sent as `2026-12-05T00:00:00Z` and `2026-12-05T07:00:00+07:00`; if the query operates on UTC instants, both can be normalized to the same `Instant`. However, a request for "orders within the day in the user's time zone" must preserve the **time zone** or the UTC interval computed from that time zone; do not strip the time zone before determining day boundaries.

For queries depending on `now()`, putting the exact current instant into the key means almost every request creates a new key. You can consider a **time bucket** (such as a one-minute window) only when the business accepts data within that window, and you must account for data changing inside the window. When immediate freshness is required, direct reads or a specialized update design may be more appropriate.

## 6. Using Keys in Spring Cache, Caffeine, and Redis

**Spring Cache** provides the annotation mechanism and abstraction layer; **Caffeine** typically stores cache in the Java process; **Redis** stores shared cache over the network. The key generation function is a data contract that must remain consistent regardless of cache provider.

One way to integrate with Spring Cache is to place the key builder in a bean and use Spring Expression Language:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Component("catalogKeyFactory")
class CatalogKeyFactory {
    public String search(SearchSpec spec) {
        return CatalogCacheKeys.searchKey(spec);
    }
}

@Service
class CatalogQueryService {
    private final CatalogRepository repository;

    CatalogQueryService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogSearch",
        key = "@catalogKeyFactory.search(#p0)"
    )
    public SearchPage search(SearchSpec spec) {
        return repository.search(spec);
    }
}
```

`CatalogRepository` and `SearchPage` here are illustrative application types. You need to enable caching with `@EnableCaching`, declare the appropriate dependencies/cache manager, and ensure the method is invoked through the Spring proxy. Internal calls to a `@Cacheable` method from within the same bean typically bypass the proxy, so the annotation may not be applied.

With **Caffeine**, separate instances can produce the same key yet the caches remain independent copies. An eviction in instance A does not automatically remove the corresponding entry in B; you must design multi-node invalidation or accept staleness up to the TTL. You can configure `maximumSize`, `expireAfterWrite`, and hit/miss statistics, then tune parameters through measurement.

With **Redis**, instances can share keys and cached data, but you must align on cache name/namespace, serializer format, TTL, data compatibility rules across application versions, Redis permissions, and eviction policy. Redis does not inherently understand `tenantId`, `locale`, or caller permissions: if the key is wrong, wrong results will simply be shared faster.

Note the two key layers in Spring:

```text
Cache name (cacheNames) : logical key produced by KeyGenerator or SpEL expression
       catalogSearch    : catalog:search:v3:<sha256>
```

Depending on the `CacheManager`, Redis may prepend a prefix based on the cache name before the logical key. Therefore, the physical key in Redis may differ from the value returned by `searchKey`. Do not assume the physical key structure to delete keys manually; inspect the actual configuration and align invalidation with that configuration.

### Right Keys Still Need TTL, Eviction, and Invalidation

For example, the key `catalog:product:v2:tenant:42:id:982:lang:vi` is easy to identify and delete after updating a product. In contrast, one product appears across thousands of search pages with different filters; updating it does not easily tell you which search keys to evict.

Three approaches are commonly combined:

- **Finite TTL** for aggregate queries that do not require immediate consistency.
- **Invalidation by identity or data group** for objects whose related keys can be identified, after a successful source write.
- **Dataset version/epoch** to create a new namespace when a batch refresh is needed; old data must be cleaned up via TTL/eviction or appropriate administrative tools.

Versioning is a lifecycle control tool, not a reason to keep old keys forever. When versions change frequently, key counts and RAM usage can grow rapidly.

When a hot key's TTL expires, many requests can miss simultaneously and cause a **cache stampede**. Accurate keys help coalesce the right group of requests, yet you still need techniques such as single-flight, refresh-ahead, TTL jitter, or distributed coordination when running multiple instances. In-process coalescing scope differs from Redis cluster-wide scope.

## 7. Security and Data Boundaries

A technically well-structured key can still be **wrong about access permissions**:

```text
Wrong: account:balance:account-982
Right in some contexts: account:balance:tenant:42:account:982
```

The "right" example above only separates tenants; it does not prove the caller has permission to view the balance. For personal data or permission-dependent results, clearly determine:

1. Is the data cached at **public, tenant, permission-group, or per-user** level?
2. When permission is revoked, **how long** before the permission expires in the cache?
3. Are permissions checked on every data return, or are permission versions/reliable invalidation used?
4. Do observability/logs/metrics leak identifiers, sensitive parameters, or query contents?

**Do not trust a tenant ID taken from an arbitrary query parameter.** The tenant or access scope used for the key must be verified against the request's authentication context and authorization controls. Even a per-user key does not automatically guarantee that user is allowed to read.

Do not put access tokens, passwords, session secrets, or plaintext personal information into Redis keys. Keys can appear in monitoring systems, logs, administrative tools, or backups. For sensitive results with strict deletion/revocation policies, evaluate whether caching is appropriate before implementing.

### Be Careful with Negative Caching

Caching "not found" values can reduce repeated queries for nonexistent IDs, but you must not conflate **"no data"** with **"no permission"**. A 403 response should not be cached as "does not exist" in a public namespace. If using negative caching, distinguish result types, permission scopes, and short TTLs to avoid hiding newly created data.

## 8. Capacity Sizing and Tracking Key Effectiveness

Key design directly affects how many entries must be retained. One estimate:

```text
Possible keys ≈ tenants × locales × filter combinations × pages × sort options
```

For example, 100 tenants × 2 locales × 50 filter combinations × 10 pages × 2 sort options = **200,000 possible keys**. If each value averages ~8 KiB, the payload alone can take roughly **1.53 GiB** when all keys are present, excluding keys, management structures, serializers, allocators, and replication. This is an illustrative upper bound; actual numbers depend on traffic, TTL, and eviction policies.

When the combination space is huge with few repeated queries, caching full search results may be wasteful. Consider caching shared reference data or sub-computations, optimizing queries/indexes, bounding filters/page sizes, or caching only popular queries.

| Metric | What does it tell you? | Sign to investigate |
| --- | --- | --- |
| Hit rate by cache name / query group | Data reusability | Very low despite storing many keys: likely key fragmentation |
| Key count and key creation rate | Input diversity and cache growth | Growing with every request: possibly putting timestamp/request ID in the key |
| Evictions, memory, and value size | Whether capacity keeps up | Frequent evictions, rising GC or memory pressure |
| Hit and miss p50/p95/p99 latency | Practical benefit | Hashing/serialization too expensive, slow Redis network, high miss tail |
| Data source QPS and hot queries | Whether cache reduces source load | Hit rate rises but DB load does not drop proportionally |
| Rate of stale data exceeding threshold | Correctness and freshness | TTL/invalidation fails to meet business contract |
| Cross-tenant/permission errors and invalidation count | Isolation and operations | Key missing context or insufficient revocation mechanism |

Avoid using **full high-cardinality key values** as metric labels. Label only by namespace, cache name, query type, or reason group; when investigating a specific key, use controlled logging while limiting sensitive data.

## 9. Testing Cache Key Invariants

Before deploying, build a test table for each key type. The table below assumes canonicalized queries and set semantics for `tags`:

| Change from Original Request | Expected Outcome | Why? |
| --- | --- | --- |
| Reorder `tags=[redis,spring]` to `[spring,redis]` | **Same key** | Tag order does not affect result |
| Omit `page` vs `page=0` | **Same key** | Both resolve to default page 0 |
| Change `page=0` to `page=1` | **Different key** | Pagination result changes |
| Change `size=20` to `size=50` | **Different key** | Item count and page boundaries change |
| Change `sort` priority order | **Different key** | Result order changes |
| Change `tenantId=42` to `tenantId=43` | **Different key** | Two tenants must be isolated |
| Change `locale=vi` to `locale=en` when translations differ | **Different key** | Content is localized |
| Change tracing request ID | **Same key** | Does not affect data |
| Call same request on two different instances | **Same key** | Key generation is deterministic |
| Source data is updated | **Key may stay the same** | Requires TTL/invalidation/revision to control freshness |

In addition to pairwise tests, add property-based tests where possible:

- **Stability:** Same `SearchSpec` produces the same key across repeated calls.
- **Equivalence:** All input forms defined as equivalent by the API produce the same key.
- **Discrimination:** Every variable known to change the result produces a different key (barring negligible hash collision probability).
- **Cross-language / cross-process:** Same canonical spec, same encoding, and same version produce the exact same byte sequence.
- **Updates:** After modifying data, subsequent reads do not receive stale versions beyond the allowed window; specifically test eviction events and race conditions.

**Note:** A "two keys are different" test is not enough to prove permission separation. You must add integration tests for access permissions and non-leakage, especially when reusing cache across tenants.

## 10. Design Exercises

### Exercise 1 — Order List Key

API:

```http
GET /orders?status=PAID&from=2026-12-01&to=2026-12-06&page=0&size=25&sort=createdAt,desc
```

The user belongs to tenant `T17`. Assume the result contains only orders that user is authorized to view. Propose the key inputs, then explain whether it should be cached.

**Suggested answer:** At minimum you need tenant scope, appropriate permission/user scope, status, date range according to time zone/boundary convention, page, size, sort, and version. If results must update near-instantly or permissions change constantly, a complete key alone is not enough: you need freshness bounds, invalidation, and permission re-checks. You may decide not to cache if hit rate is low or permission risk is too high.

### Exercise 2 — Find the Bugs in the Key

```java
String key = "search:" + request.query()
        + ":" + request.filters().toString()
        + ":" + System.currentTimeMillis();
```

**Suggested answer:** The timestamp makes nearly every request generate a new key; `toString()` on filters is not a stable serialization contract, especially when iterating over maps/sets with unspecified order; tenant, locale, sort, page/size, and other contexts may be missing. Migrate to a validated, canonicalized `SearchSpec` and build the key from a predefined serializer.

### Exercise 3 — Fix a Cross-Tenant Cache Bug

Two tenants both have `productId=982`, yet the API uses `product:982` and shares Redis. Tenant B receives tenant A's description.

**Suggested answer:** Isolate tenant scope in the key using the authenticated identity; enforce authorization at the API; invalidate/drop the broken cache namespace and assess the scope of exposed data. Simply setting a short TTL does not fix the logic bug. Add tests for two tenants with colliding IDs and monitor for anomalous access.

## 11. Checklist When Designing a New Key

- [ ] Identified **which outputs can be safely reused**.
- [ ] Listed every component that changes data, access scope, or representation.
- [ ] Defined the semantics of default values, ordered/unordered filters, pagination, and sorting.
- [ ] Aligned canonicalization rules with the source query execution logic.
- [ ] Used stable IDs, namespace, version, and unambiguous encoding.
- [ ] Determined when NOT to put user ID, request ID, or timestamp into the key.
- [ ] Properly isolated tenant/permissions and avoided plaintext secrets/PII in keys.
- [ ] Established TTL, eviction, invalidation, and a version migration plan.
- [ ] Tested that equivalent requests produce the same key and semantically different requests produce different keys.
- [ ] Measured hit rate, cardinality, memory, source load, latency, and result freshness.

**Remember:** A stable key is not merely an "unchanging" string. It is **the contract mapping request semantics to data allowed to be reused**. Complete keys protect correctness; sensible canonicalization improves hit rate; namespaces, versioning, and lifecycle design keep caching sustainable in operation.
