# Distinguishing Cache Miss, Null Values, Empty Data, and Load Failures

> **Chapter:** Keys and Values  
> **Module:** DATA_CACHING

Caching reduces latency and data source load by reusing loaded results. Yet if a cache read returns `null` or an empty collection, we cannot conclude that the data **does not exist**. It could be a **cache miss**, a **business-meaningful null**, a **valid empty result**, or a mishandled **source load failure**. Confusing these states causes wasted repeated queries, hides incidents, and returns wrong results.

This lesson belongs to the **DATA_CACHING** module and focuses on cache design that lowers latency and database/API load while controlling correctness, freshness, and capacity. We separate key state from data state, then connect them to cache keys, TTL, eviction, invalidation, stampede prevention, and Caffeine, Redis, and Spring Cache.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **miss**, **valid null**, **valid empty data**, **not found**, and **load failure**.
2. Design cache value representations that preserve information about the source retrieval outcome.
3. Determine when "not found" results may be cached (*negative caching*) and when errors must surface.
4. Apply TTL, invalidation, and capacity policies suited to each outcome group.
5. Verify these scenarios across Caffeine, Redis, and Spring Cache.

## 2. Cache Lookups and Source Queries Answer Different Questions

A **cache lookup** answers: "Does this key currently have a valid cached copy?". **Reading the data source** answers: "According to the authoritative source, what is the result for this request?".

For example, a client calls `GET /products/42`:

- Cache has never stored `product:42`: **cache miss**. Not yet known whether the database has the product.
- Database confirms product ID 42 does not exist: **not found**. This is a business outcome that may be cached temporarily per policy.
- Database returns product ID 42 with `description` set to `null`: **the product exists**; one field has no value.
- `GET /products?category=keyboard` returns `[]`: **a successful search result with 0 items**.
- Database times out: **load failure**. Cannot conclude whether the true answer is null, nonexistent, or empty.

| Situation | Cache State | Source Data Meaning | Handling Approach |
| --- | --- | --- | --- |
| **Cache miss** | No usable entry present | **Unknown** | Load source or execute defined fallback. |
| **Valid null** | Can be a hit if explicitly represented | Value is permitted to be null | Store sentinel/typed outcome if caching is needed. |
| **Valid empty data** | Can be a hit | Query succeeded and returned `[]`, `{}`, or empty string | Cache like normal results when appropriate. |
| **Not found (absent)** | Can be a hit with negative cache | Source confirms object does not exist | Consider short TTL and invalidation upon creation. |
| **Load failure** | Not a valid fresh data entry | Could not retrieve reliable result | Raise error/retry/fallback; avoid faking empty values. |

**Key distinction:** `cache miss` is a state of the **cache copy**; `not found`, `null`, and `empty` are states of the **business result**. `load failure` is a state of the **retrieval operation**, proving nothing about the underlying data.

## 3. Processing Flow Diagram

```mermaid
flowchart TD
    A[Receive request and build key] --> B{Lookup cache}
    B -->|Hit| C[Decode value with status]
    C --> D[Return result per contract]
    B -->|Miss| E[Read authoritative source]
    E --> F{Load outcome}
    F -->|Found| G[Store FOUND with TTL]
    F -->|Valid empty| H[Store EMPTY or FOUND with empty data]
    F -->|Valid null| I[Store PRESENT_NULL if needed]
    F -->|Not found| J{Negative cache enabled?}
    J -->|Yes| K[Store ABSENT with bounded TTL]
    J -->|No| L[Return not found without storing]
    F -->|Timeout or error| M[Do not store fake result]
    G --> D
    H --> D
    I --> D
    K --> D
    L --> D
    M --> N[Return error or defined fallback]
```

The diagram captures **logical semantics**, not requiring every library to define identical status classes. The goal is preserving distinctions from cache lookup, source call, and serialization all the way to the HTTP response.

## 4. Cache Miss: "No Copy Yet" Does Not Mean "No Data"

A `miss` happens when:

- The key **has never been written**.
- The key **expired** per TTL or expiration rules.
- The entry was **evicted** due to entry count or memory limits.
- The entry was **invalidated** after a source update or manual deletion.
- The application changed the cache key due to tenant, locale, filter parameters, or data version changes.

Thus, "key not in cache ⇒ return 404" is wrong. A miss only means the application must enter its load or dedicated fallback path.

```text
10:00 Cache lacks product:42           -> MISS
10:00 Database returns product #42   -> FOUND
10:00 Write cache with 120s TTL
10:01 Read product:42 again          -> HIT
10:02 TTL expires; entry invalid     -> MISS
10:02 Database still has product #42 -> FOUND
```

A cache hit also does not prove data matches the source at read time. TTL only bounds how long a copy is used; if the source changes earlier without invalidation, the cache can return stale data.

## 5. Null Values: API Signal or Business Data?

`null` is easily confused because in many Java APIs it signals **no result**, while business data itself can also allow null.

Distinguish:

1. `customer.nickname = null`: the customer record **exists**, nickname is simply unset. Null lives **inside a valid object**.
2. `loadCurrentPromotion()` returns `null` per contract: might mean "no active promotion", yet you must specify whether that is **absent** or a valid null value.
3. `cache.getIfPresent(key)` returning `null` in **Caffeine**: means **no valid mapping exists**. Caffeine does not store null values directly.

To prevent null values from being misinterpreted across layers, use a typed JSON envelope:

```json
{"kind":"FOUND","data":{"id":42,"description":null}}
```

```json
{"kind":"PRESENT_NULL"}
```

```json
{"kind":"ABSENT"}
```

The three payloads carry three distinct meanings. `PRESENT_NULL` is needed only when the domain genuinely has a **valid null value** distinct from nonexistence; if the domain has no such concept, avoid creating redundant states.

### Optional.empty() Does Not Solve Everything Automatically

`Optional.empty()` expresses "no value" in a Java method yet **does not inherently distinguish**:

- Source not queried because of a cache miss.
- Source queried and confirmed nonexistent.
- Business null value represented as empty.

Spring Cache handles `Optional` return values by unwrapping them; `Optional.empty()` may be treated as null at the cache abstraction layer. Whether it gets stored depends on the provider/adapter. For unambiguous negative caching, use an explicit outcome type or sentinel.

## 6. Empty Data Is a Valid Result

| Form | Example | Contract Meaning |
| --- | --- | --- |
| Empty list | `[]` | Query succeeded with 0 matching elements. |
| Empty map/object | `{}` | No properties/key-value pairs; still a valid value. |
| Empty string | `""` | Zero-length string; may differ from null. |
| Empty byte array | `byte[0]` | Zero-byte payload if format permits. |

A search API returning `[]` can be cached and reused. However, the code below forces valid empty queries to repeat endlessly:

```java
if (results == null || results.isEmpty()) {
    // Wrong if both null and [] are treated as cache miss
    return repository.searchAgain(criteria);
}
```

Check **whether an entry exists** independently of whether its content is empty. In Caffeine, `List.of()` is a non-null value and can be stored. In Redis, payloads `[]` or empty string also represent existing data once `SET`.

If caching empty search results for 60 seconds, duplicate requests during that window are served without hitting the database. When adding a new product matching those filters, invalidate related keys or accept display lag within the TTL window.

## 7. Not Found and Negative Caching

**Negative caching** temporarily stores a **source-confirmed negative result**, such as product ID 999 not existing. This avoids hammering the source repeatedly for the same nonexistent key.

```text
GET product:999
  -> Cache MISS
  -> Database confirms no record exists
  -> Cache {"kind":"ABSENT"} for 15 seconds
  -> HTTP 404

GET product:999 2 seconds later
  -> Cache HIT (ABSENT)
  -> HTTP 404 without calling database
```

A negative hit is still a **cache hit**; do not count it as a miss merely because the API returns 404.

### When Should Negative Results Be Cached?

- The authoritative source confirmed **no record exists**, not a timeout or permission error.
- Repeated reads hit the same key so avoiding queries helps.
- TTL is short enough for newly created objects to appear promptly; if immediacy is required, invalidate upon successful creation.
- Memory/key limits protect against bots or invalid requests flooding the cache with random nonexistent IDs.
- Access permissions and tenant/user isolation are enforced: never use tenant A's `ABSENT` to infer tenant B's state.

Negative caching **does not mean "cache every 4xx response"**. 401/403 or proxy errors may not reflect object existence; even a 404 returned to hide an unauthorized resource requires checking permission boundaries.

## 8. Load Failures Must Stay Separate from Empty Data

**Load failures** include timeouts, connection errors, broken databases, deserialization errors, rate limits, loader bugs, or malformed source responses.

### Anti-Pattern: Masking Errors with Empty Collections

```java
List<ProductDto> loadProducts(String category) {
    try {
        return repository.findByCategory(category);
    } catch (Exception ex) {
        return List.of(); // WRONG: disguises an error as a valid result
    }
}
```

If that method sits behind `@Cacheable` or inside a Caffeine loader, a single timeout caches `[]`, making users see an empty category even though products exist.

### Clearer Handling

```java
List<ProductDto> loadProducts(String category) {
    // [] is a valid result when the query succeeds.
    // Exceptions propagate for the caller to handle per failure policy.
    return repository.findByCategory(category);
}
```

The application may **return an error**, **apply bounded retries** with timeout/backoff, or **serve stale data** where business rules permit. Stale fallback requires separate storage of old copies and staleness bounds; do not assume expired entries remain readable in every cache.

Some systems selectively cache failures to shield origins, yet that requires dedicated status types, TTLs, scopes, and policies. Never turn errors into `FOUND`, `ABSENT`, or `EMPTY`. Never cache stack traces or internal error messages as business data.

## 9. Representing States Explicitly

Separate two layers: **cache lookup result** and **source load result**.

```text
CacheLookup:
  MISS
  HIT(CachedOutcome)

CachedOutcome:
  FOUND(value)        // Existing value; internal fields may still be null
  EMPTY(value)        // Valid empty, if domain wants to track separately
  PRESENT_NULL        // Contract-valid null value
  ABSENT              // Source confirmed object does not exist

LoadOutcome:
  SUCCESS(CachedOutcome)
  FAILURE(error)      // Load error; never store as valid data
```

In many APIs, `EMPTY` is just `FOUND([])` and needs no separate state. Separate it only when TTL, metrics, or business logic require distinct rules. The goal is preserving meaning end-to-end across **source query → encode → cache → decode → HTTP response**.

## 10. Caffeine: Non-Null Sentinels for Nonexistent Results

**Caffeine** caches in the Java process heap. With `Cache<K,V>`, null values cannot be stored as entries. `getIfPresent(key)` returns null when no valid mapping exists; `get(key, mappingFunction)` does not store null results. If the loader throws an exception, Caffeine does not store a successful entry.

Java 17+ example with an outcome type:

```java
sealed interface ProductResult
        permits ProductResult.Found, ProductResult.Absent {
    record Found(ProductDto value) implements ProductResult {}
    record Absent() implements ProductResult {}
}

Cache<String, ProductResult> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();

String key = "tenant:" + tenantId + ":product:" + productId;

ProductResult result = productCache.get(key, ignored ->
    repository.findByTenantAndId(tenantId, productId)
        .<ProductResult>map(ProductResult.Found::new)
        .orElseGet(ProductResult.Absent::new)
);

if (result instanceof ProductResult.Found found) {
    return found.value();
}
throw new ProductNotFoundException(productId); // ABSENT, not MISS
```

Assume `repository` returns `Optional<ProductDto>` **on successful query**, and throws an exception on database failure. Then:

- `Found(product)` stores a result with data.
- `Absent()` is a **non-null sentinel** representing not found and is cacheable.
- Repository exceptions propagate out without turning into `Absent`.
- When an entry expires or is evicted, the next read misses and reloads.

**Limitation of this example:** `Found` and `Absent` share a 2-minute TTL for simplicity. When products may be newly created, consider a shorter separate TTL for `Absent` (separate cache or value-based `Expiry`) and invalidate immediately upon creation. Caffeine caches are local per instance; invalidating on one instance does not remove entries on others.

For list-returning queries, an empty `List<ProductDto>` is valid cacheable data as long as the result is non-null and the query succeeded. Never treat `list.isEmpty()` as a "miss".

## 11. Redis: Missing Keys Differ from Null and Empty Payloads

For **Redis** string keys, `GET` returns no value (*nil*, mapped to null depending on client) when the **key does not exist**. This differs from an existing key holding `"null"`, `"[]"`, or an empty string payload.

```redis
# Key does not exist: GET returns nil
GET cache:v1:tenant:acme:product:42

# Source confirms nonexistent: sentinel, short TTL
SET cache:v1:tenant:acme:product:42 '{"kind":"ABSENT"}' EX 15

# Product exists with null field
SET cache:v1:tenant:acme:product:43 '{"kind":"FOUND","data":{"id":43,"description":null}}' EX 120

# Search succeeded with zero items
SET cache:v1:tenant:acme:search:keyboards '{"kind":"FOUND","data":[]}' EX 60

# Case where whole result is defined as valid null
SET cache:v1:tenant:acme:optional-setting:theme '{"kind":"PRESENT_NULL"}' EX 30
```

If a serializer decodes JSON `"null"` into Java `null`, the application risks confusing it with a nonexistent key. An envelope with `kind` or a cache lookup API returning an "entry present" flag preserves the distinction.

```text
Key does not exist         -> MISS -> load source
{"kind":"FOUND","data":[]} -> HIT  -> return valid empty result
{"kind":"ABSENT"}          -> HIT  -> return not found
{"kind":"PRESENT_NULL"}    -> HIT  -> return business null
Redis timeout              -> CACHE ERROR -> handle per error policy
```

Redis connection errors **must not be recorded as ordinary misses**. The application may fall back to source when Redis is unavailable, yet must track cache errors and increased origin loads separately. Source mutations must delete/update affected keys; negative-cache TTL alone does not make "not found" accurate immediately after creation.

## 12. Spring Cache: Annotations Depend on the Cache Provider

**Spring Cache** is an abstraction: `@Cacheable` checks the cache, executes the method on miss, and stores/retrieves results via the configured `CacheManager`/provider. Null-caching behavior differs across providers and adapters; never assume every backend treats null identically.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    // Intentionally do not cache null values.
    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1",
               unless = "#result == null")
    public ProductDto findOne(String tenantId, Long productId) {
        return repository.findByTenantAndId(tenantId, productId)
            .orElse(null);
    }

    // [] is a valid result and can be cached.
    @Cacheable(cacheNames = "productSearch",
               key = "#p0 + ':' + #p1")
    public List<ProductDto> findByCategory(String tenantId, String category) {
        return repository.findByCategory(tenantId, category);
    }
}
```

In the first method, `unless = "#result == null"` prevents null from being cached; later requests hit the database again if the product does not exist. This is proper behavior when negative caching is not desired. To cache "not found", use an explicit `Found/Absent` outcome type. In the second method, `[]` is cached as a normal list if the provider stores returned lists.

Some Spring Cache adapters use an internal sentinel for nulls (e.g., `NullValue`) when configured; that still does not distinguish timeouts from not found. `Optional.empty()` is likewise not a consistent negative sentinel across all providers. If a method throws an exception before returning, the standard `@Cacheable` path does not write a successful entry for that call.

When updating data, `@CacheEvict` or invalidation must use the exact matching key and coordinate with transactions **after successful commit** to avoid reloading pre-update data. Spring's proxy-based caching also requires watching out for self-invocation, as internal calls can bypass annotations.

## 13. Implications for TTL, Eviction, Invalidation, and Cache Stampedes

### Matching TTL to Each Value's Meaning

| Outcome Type | TTL / Invalidation Considerations |
| --- | --- |
| `FOUND(product)` | Match update frequency; invalidate on edit/delete. |
| `FOUND([])` | Can be short if lists change often; invalidate when new items match filter criteria. |
| `ABSENT` | Usually short; invalidate on object creation if immediate visibility is required. |
| `PRESENT_NULL` | Match contract freshness for null results. |
| `FAILURE` | Do not cache as data by default; apply dedicated retry/fallback policies. |

No single TTL fits all systems. Long TTLs increase hit rate yet keep stale data longer. Overly long negative TTLs make newly created products keep returning "not found".

### Eviction and Invalidation Still Cause Misses

An `ABSENT` entry with a 15-second TTL can be evicted early under memory pressure. A `FOUND([])` entry can be invalidated when a matching product is added. Once an entry disappears, the next read must **reload and classify from source**, never infer data state from the evicted entry.

### Concurrent Misses Can Cause Cache Stampedes

If 500 requests query a freshly expired key simultaneously, hundreds of origin loads can trigger without coordination. For a nonexistent ID, before `ABSENT` is written, concurrent requests can also hit the database together. Mitigations include **per-key single-flight**, concurrency limits, controlled refresh, and TTL jitter.

Caffeine's `cache.get(key, mappingFunction)` supports atomic per-key computation within **one instance**. Redis is shared, yet separate `GET` and `SET` commands do not limit loads across instances; multi-instance coordination requires its own mechanism. If using distributed locks, include timeouts and owner-only lock release.

## 14. Cache Keys Must Reflect Data Scope

Even with accurate status classification, a flawed cache key still returns wrong data.

```text
tenant:acme:product:42              # Belongs to tenant acme
tenant:beta:product:42              # Never mix with acme
tenant:acme:search:q=keyboard:vi    # Language-specific query
```

When results depend on permissions, currency, locale, API version, or filter params, keys and permission checks must enforce proper isolation. Tenant A's `ABSENT` does not prove the same ID is missing in tenant B. Never merge keys just to raise hit rate when requests differ in meaning.

Serialization schema changes must also be managed: older app versions may not understand new `FOUND`/`ABSENT` envelopes. Version keys like `cache:v2:...` or apply compatible migration workflows.

## 15. Operational Observability: High Hit Rate Does Not Prove Correctness

If 40% of requests query nonexistent IDs, caching `ABSENT` can quickly boost hit rate. That reduces queries, yet does not prove new products become visible fast enough or real data is cached effectively.

| Metric | Purpose |
| --- | --- |
| `cache_hit` / `cache_miss` | Measure copy reuse. |
| `hit_found` / `hit_empty` / `hit_absent` | Know which result kinds the cache serves. |
| `load_found` / `load_empty` / `load_absent` | Know source states after successful loads. |
| `load_failure` and timeouts | Spot incidents; avoid treating errors as empty data. |
| Load latency, source QPS, p95/p99 | Measure saved latency and source load. |
| Memory, evictions, value size | Detect negative keys or large payloads crowding memory. |
| Stale reads / false not-found after create | Evaluate freshness and invalidation. |

Label metrics by **cache name** and outcome status, not high-cardinality keys/IDs that explode cardinality and leak data.

## 16. Behavioral Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Empty cache, product exists in DB | Miss → FOUND; next read hits without redundant load. |
| Empty cache, DB confirms missing | Miss → ABSENT if negative caching enabled; next read returns 404 from cache. |
| Product has `description = null` | Still returns product; never turns into "not found". |
| Successful search returns `[]` | Stores empty list; next read hits even with zero elements. |
| DB timeout when entry absent | Returns error/fallback; never writes fake `ABSENT`, `EMPTY`, or `PRESENT_NULL`. |
| Redis timeout on lookup | Records cache error, runs separate fallback; never counts as normal miss. |
| Product created after `ABSENT` cached | Invalidates key or negative TTL is short enough; does not serve 404 past freshness limit. |
| Item added after `[]` cached | Invalidates/updates query key or waits within allowed TTL. |
| Entry evicted before TTL | Next read misses and reloads from source. |
| Many concurrent requests miss together | Bounds origin loads, protects source from stampede. |

Test across **cold cache**, **warm cache**, TTL expiration, Redis disconnects, and database failures. Verify actual metrics rather than assuming from request counts.

## 17. Self-Check

**Scenario A — Empty list or system error?** An orders API returns `[]` if a customer has no orders. The database occasionally times out. How do you prevent users from seeing "no orders" on source failures?

*Hint:* Construct `FOUND([])` only after the query succeeds; timeouts become `FAILURE`, writing no new data entry.

**Scenario B — Newly created product.** At 10:00, ID 900 does not exist so `ABSENT` is cached for 120 seconds. At 10:00:05, ID 900 is created. Why might users still receive 404 at 10:01? How to fix?

*Hint:* The negative entry is still hitting; invalidate the key after creation/commit or shorten negative TTL to satisfy freshness bounds.

**Scenario C — Caffeine returns null.** `cache.getIfPresent("x")` returns `null`. Can you conclude the loader ran and returned null?

*Hint:* No. In Caffeine, that only indicates no valid entry exists. Use a sentinel when representing business nulls.

**Scenario D — Redis stores string "null".** Key was set with `SET key "null"` yet the JSON library decodes it to Java `null`. How do you preserve knowledge that the key exists?

*Hint:* Use an explicit envelope/sentinel or cache lookup result carrying presence metadata, rather than relying solely on the deserialized value.

**Scenario E — Load failure cached.** A Spring method catches DB exceptions, returns `Collections.emptyList()`, and is annotated `@Cacheable`. Consequence? Fix?

*Hint:* The error gets cached as a valid empty list until expiry/deletion; let exceptions propagate and handle them per failure policy.

## Summary

A cache is both fast and accurate when we distinguish **no copy yet (miss)**, **source-confirmed absence (absent)**, **valid null**, **valid empty data**, and **load failure**. Caffeine needs non-null sentinels to store absent/null outcomes; Redis needs explicit payload conventions to separate missing keys from null/empty data; Spring Cache depends on provider and return representation. Negative-cache only confirmed results, never disguise errors as `null` or `[]`, and tune TTL/invalidation to business freshness. These distinctions lower origin load, prevent stampedes, and raise hit rates without sacrificing correctness.
