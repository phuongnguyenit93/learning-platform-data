# Handling Non-Existent Keys with Negative Caching

## Learning Objectives

In the **Lookup and Loading** chapter of the **DATA_CACHING** module, this lesson helps you:

- Understand **negative caching** and distinguish a **cache miss** from a **lookup result confirming that data does not exist**.
- Identify when negative results should be cached and when source errors, authorization failures, or timeouts must never be mistaken for "not found".
- Design negative result representations, cache keys, TTLs, capacity bounds, and invalidation when data is newly created or restored.
- Evaluate risks of cache stampedes, cache penetration, race conditions, and stale negative entries masking newly created data.
- Practice implementations with **Caffeine, Redis, and Spring Cache**, and select metrics for latency, source load, freshness, and correctness.

## 1. Problem: Non-Existent Data Can Still Be Queried Repeatedly

Suppose a product lookup API receives frequent requests for `SKU-999`. The database returns **no record**. If you cache only products that exist, every request for `SKU-999` repeats the exact same query:

```text
Request 1 -> Cache miss -> Database: NOT_FOUND
Request 2 -> Cache miss -> Database: NOT_FOUND
Request 3 -> Cache miss -> Database: NOT_FOUND
...
```

Meanwhile, missing-key lookups can recur heavily:

- Users mistype IDs or follow broken links shared online.
- A product code has not been created yet, yet the UI keeps polling it.
- Bots or integration clients send the same invalid identifier repeatedly.
- A resource was deleted while older clients still hit its previous URL.
- A non-existent identifier is probed at high frequency.

**Negative caching** is the technique of temporarily storing the business conclusion **"no data exists for this key within the current lookup scope"**. When queried again while valid, the system returns not-found without querying the origin again.

Example:

```text
Request 1 -> Cache miss -> Database: NOT_FOUND
          -> Store {state: NOT_FOUND} with 20s TTL

Request 2 -> Cache hit: NOT_FOUND -> Return not-found result
Request 3 -> Cache hit: NOT_FOUND -> Return not-found result
```

This technique lowers latency and database/origin API load, at the risk of **masking newly created data** while the negative entry remains active. Consequently, controlling **correctness, freshness, and capacity** matters just as much as performance.

## 2. Three States That Must Remain Strictly Separate

A cache read and a source read answer two different questions:

1. **Does the cache hold a usable entry for this key?**
2. **Does the data source have a record matching the request?**

Never represent every answer with the same `null` and guess.

| State | Meaning | Common Handling |
| --- | --- | --- |
| **CACHE_MISS** | Cache holds no valid information for the key | Query data source |
| **FOUND** | Source or cache holds a valid result | Return data; can cache with domain TTL |
| **NOT_FOUND** | A successful source lookup confirmed no match within key scope | Can cache negative marker with appropriate TTL |
| **LOOKUP_ERROR** | Unknown whether data exists due to timeout, disconnect, or processing error | Handle error/retry/fallback per policy; **never write NOT_FOUND** |
| **NOT_AUTHORIZED** | Requester is not allowed access | Check permissions; never turn into a shared negative result |
| **INVALID_REQUEST** | Input fails syntax or business validation | Return input error; typically handled before cache |

**Key distinction:** "cache has no entry" (**CACHE_MISS**) is completely different from "cache holds an entry whose value is **NOT_FOUND**" (**negative cache hit**).

### 2.1. Distinguishing "Empty" Types at the Business Layer

| Source Outcome | Treat as Negative Cache? | Rationale |
| --- | --- | --- |
| No product for valid ID | **Possibly** | "This ID currently does not exist" is reusable information |
| Search list returns `[]` | **Depends on contract** | An empty list can be a valid positive result cached like normal data |
| Nullable field value is `null` | **Never infer NOT_FOUND** | Record exists; one attribute simply has no value |
| Error 500, timeout, DB unresponsive | **No** | Unknown if data exists; negative caching turns transient errors into prolonged falsehoods |
| Returns 403 due to missing permission | **Not by default** | Permissions differ across users and change over time |
| Returns 404 to intentionally hide forbidden resource | **Very cautiously** | Must never leak or share that outcome to authorized users |
| Resource deleted with reliable tombstones | **Possibly** | Needs refresh mechanism on restore and bounded retention |

At the HTTP layer, `404` can be cached under HTTP rules in certain cases. That **does not mean** every 404 response belongs in an application cache or CDN: inspect semantics, access control, and `Cache-Control` directives. Sensitive responses may need `private` or `no-store` per requirements.

## 3. Cache-Aside Flow with Negative Results

A cache-aside lookup can be structured as follows:

```mermaid
flowchart TD
    A[Receive key read request] --> B{Cache has valid entry?}
    B -->|FOUND| C[Return data]
    B -->|NOT_FOUND| D[Return not found]
    B -->|MISS| E[Read data source]
    E -->|Found| F[Write FOUND with data TTL]
    F --> C
    E -->|Does not exist| G[Write NOT_FOUND with short TTL]
    G --> D
    E -->|Error or uncertain| H[Return error or fallback per policy]
```

In the "read source" step, only **confirmed successful lookup outcomes** become `FOUND` or `NOT_FOUND`. A technical failure is never a business conclusion.

Two common value-organization styles exist:

**One cache storing explicitly stateful results:**

```json
{
  "state": "NOT_FOUND",
  "checkedAt": "2026-12-05T03:15:00Z",
  "sourceVersion": null
}
```

Or when found:

```json
{
  "state": "FOUND",
  "checkedAt": "2026-12-05T03:15:00Z",
  "data": {
    "sku": "SKU-123",
    "title": "Wireless mouse"
  }
}
```

**Two separate caches:** one holding real values, one holding negative markers. Convenient when applying distinct TTLs or capacity quotas to each category.

Either way, know precisely **what state is stored**. Redis returns `nil` when a key does not exist, yet returns a JSON string like `{"state":"NOT_FOUND"}` when the key exists holding a negative result. Those two cases are completely different.

### 3.1. Should Much Metadata Be Stored?

Usually a negative marker needs only explicit state and a TTL. When tracing or freshness verification is required, add:

- `checkedAt`: last time the source was successfully checked;
- `scope` or key-contract version if not fully encoded in the key;
- `sourceVersion` or sequence/tombstone if the source versions existence/absence state.

Never assume every `NOT_FOUND` carries a `sourceVersion`: many databases do not version records that **never existed**. `checkedAt` only proves **a check ran at that timestamp**, not that the key remains uncreated afterward.

## 4. When Does Negative Caching Pay Off?

Evaluate **repeat frequency of missing keys**, cost per source lookup, and probability that new values appear while negative entries live.

### 4.1. Quantitative Example

Suppose an API receives **10,000 reads/minute**:

- **6,000 reads** target existing keys.
- **4,000 reads** target non-existent keys.
- Without negative caching, all 4,000 missing reads trigger a source query.
- After enabling it, **70% of requests for non-existent keys** hit the negative cache.

Then:

```text
Negative cache hits = 4,000 x 70% = 2,800 / minute

Origin lookups for missing keys = 4,000 - 2,800
                                = 1,200 / minute

Avoided origin reads = 2,800 / minute
```

Assuming **no positive cache** and one source query per remaining request, total queries drop from 10,000 to ~**7,200/minute**: a **28% reduction**. These are assumed numbers; real systems also have retries, refreshes, concurrent misses, and other queries.

Conversely, if those 4,000 missing requests hit **4,000 completely distinct keys** in one minute, virtually zero negative hits happen in that window. Caching markers consumes memory while scarcely cutting source load.

### 4.2. Scenarios to Weigh

| Scenario | Potential | Conditions to Verify |
| --- | --- | --- |
| Broken old URL called repeatedly | High | Can the resource be restored or recreated? |
| Same wrong reference code mistyped often | High | Are negative TTL and key-count caps appropriate? |
| Optional config rarely created | Potentially high | Is invalidation wired when new config publishes? |
| Random unique IDs queried each time | Low | Low repetition; use rate limiting/validation instead |
| Key being created in an async write flow | Risky | Negative cache can hide newly visible data |
| Inventory, permissions, or transaction state | Must evaluate individually | Errors carry severe impact even with short TTLs |

For syntactically invalid keys, it is usually far better to **validate input before touching database or cache**, rather than storing countless negative markers for keys the system never accepts.

## 5. Designing Cache Keys So Negative Results Are Not Cross-Shared

A "does not exist" conclusion always has a **lookup scope**. For example, `SKU-999` might not exist in tenant A yet exist in tenant B. Sharing a cache key lets A's negative hit hide B's valid record.

Illustrative format:

```text
<application>:<environment>:<domain>:<version>:<scope>:<identity>
```

Examples:

```text
catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999
catalog:prod:product-lookup:v1:tenant-99:sku-SKU-999
```

If lookup results vary by language, region, permissions, or variant type, include every result-altering dimension. Use the exact same **key-normalization function** across cache reads, writes, and invalidation.

What to avoid:

- Collapsing tenants or permission groups with differing outcomes into one key.
- Putting raw login tokens, emails, or sensitive data into keys.
- Building keys directly from arbitrary inputs without length or count bounds.
- Concatenating parameters without unambiguous delimiters/encoding, causing key collisions.
- Caching a permission-denied `404` as a globally shared "resource does not exist".

**Security warning:** negative caches can create observable response-time differences across key groups, leaking existence signals. Pair with authentication, authorization, rate limiting, and context-safe logging.

## 6. Negative TTL: Cutting Load Without Hiding New Data Too Long

**Negative result TTL** is how long the system reuses a "does not exist" conclusion without re-querying the source. No single TTL fits every domain.

Timeline example:

| Time | Event |
| --- | --- |
| 10:00:00 | Lookup `SKU-999`: DB returns NOT_FOUND; negative entry cached with 30s TTL |
| 10:00:08 | Admin task creates `SKU-999` successfully in DB |
| 10:00:10 | New request hits NOT_FOUND entry and returns not found |
| 10:00:30 | Negative entry expires; subsequent request re-reads source |

Without post-creation invalidation, **visibility lag for the new key** can nearly equal the remaining negative TTL, even before counting replica lag, extra cache tiers, or async processing.

### 6.1. Factors for Choosing Negative TTL

| Factor | Negative TTL Consideration |
| --- | --- |
| Nearly permanently absent key | Can be longer if creation/restoration handling exists |
| Key likely created right after lookup | Should be short or paired with reliable invalidation |
| High repeat traffic and costly DB reads | Too short a TTL causes misses; balance against freshness |
| Source is an async replica with lag | Beware false NOT_FOUND caused by replication lag |
| Huge cardinality of bogus keys | Cap entry count, control admission, and bound TTL |
| Strict SLA for seeing newly created data | Need consistency/verification mechanisms instead of just tweaking TTL |

An experimental starting point might be **10–30 seconds** for NOT_FOUND and **5 minutes** for FOUND—strictly illustrative numbers for measurement, **not universal defaults**. Some workflows cannot tolerate even 1 second of stale negative responses.

You can add **TTL jitter** when many keys populate or expire together. Still, overly long TTLs cannot be fixed by jitter; design freshness and invalidation directly.

### 6.2. Never Use Negative TTL to Mask Source Outages

Exceptions, timeouts, open circuit breakers, or backend errors must never be converted into `NOT_FOUND` and cached for 30 seconds. That turns brief outages into lingering, hard-to-diagnose data corruption.

When the source fails, domain-appropriate choices are returning an error, bounded retries, falling back to valid existing data, or reporting temporary unavailability. Intentional short-lived failure caching is **error caching** with its own contract—never negative caching, and never labeled NOT_FOUND.

## 7. Invalidation on Data Creation, Deletion, or Restoration

Negative caching introduces a distinct staleness case: previously absent, **now present**.

When the source changes, evaluate:

| Source Operation | Cache Impact to Check |
| --- | --- |
| **Create** | Delete related NOT_FOUND markers; optionally populate FOUND post-commit |
| **Update** | Delete/refresh FOUND; if access scope changes, may affect negative markers too |
| **Delete** | Delete FOUND; cache non-existence only after confirmed deletion per contract |
| **Restore** | Delete NOT_FOUND markers and reload if needed |
| **Tenant/partition/ID change** | Invalidate both old and new keys across affected scopes |

### 7.1. Post-Commit Invalidation

Emitting "resource created" before transaction commit lets consumers invalidate prematurely. Right afterward, a miss request reads the uncommitted DB, still observes NOT_FOUND, and writes back the negative marker. Therefore, emit invalidation **after commit**, or use transactional outbox/messaging when high reliability is required.

Yet "delete after commit" alone still does not stop every race condition. Consider:

```text
T1: Request A reads source -> NOT_FOUND, stalls before writing cache
T2: Transaction B creates product, commits
T3: B invalidates negative key (no marker exists yet)
T4: A writes NOT_FOUND into cache
T5: Request C observes NOT_FOUND even though product exists
```

This is **stale negative repopulation after creation**. Mitigations include short TTLs; per-key load coordination; **source version/generation/fencing tokens** with conditional writes where version contracts exist; or re-checking the source where strict correctness is required. Single-JVM locks do not solve races across multiple instances.

If the source provides no version for non-existent keys, you cannot compare versions solely by inspecting the NOT_FOUND marker; a dedicated mechanism (such as identity-level generation, tombstones, or re-verification) is needed.

### 7.2. Multiple Cache Tiers

An application may run:

- **L1:** Caffeine per instance.
- **L2:** Shared Redis.
- **Source:** Database or owning API.

Deleting the marker in Redis is insufficient if L1 in an instance still holds NOT_FOUND. With two-tier caching, define clearly how invalidation propagates across tiers, tolerated lag, and fallbacks. Where newly created items must appear immediately, consider skipping negative caching in L1 for those domains.

## 8. Preventing Cache Stampedes and Cache Penetration

Two frequently confused phenomena:

- **Cache penetration:** heavy queries for non-existent keys cut straight through the cache to the source. Negative caching cuts load **if missing keys repeat**.
- **Cache stampede:** many concurrent requests miss a key when the cache is empty or expired and load from the source simultaneously. Both **FOUND** and **NOT_FOUND** keys can stampede.

For instance, 2,000 requests ask for `SKU-999` at once. If all read the cache before the first completes its source query and stores the negative marker, they can still unleash 2,000 database queries.

Mitigations depending on architecture:

1. **Per-key single-flight / coalescing:** only one source lookup runs per key within a coordination scope while others wait or handle per policy.
2. **Distributed coordination when needed:** across multiple instances, evaluate distributed locks or a shared refresh stream; local locks coalesce only within one instance.
3. **TTL jitter:** lowers the chance of many keys expiring simultaneously.
4. **Rate limiting and input validation:** stops one client from generating endless novel queries; vital for unrepeated random keys.
5. **Bloom filters as an auxiliary layer:** if populated and maintained accurately for existing keys, a filter quickly rejects keys guaranteed absent. Standard Bloom filters can falsely claim **might exist** (false positives) and fail if newly created keys do not update the filter promptly. Bloom filters do not replace negative caching, authorization, or authoritative sources.

**No silver bullet exists:** negative caching handles repeated queries for missing keys; single-flight handles concurrent same-key misses; validation/rate limiting handles unbounded distinct bogus keys.

## 9. Caffeine Example: Two Caches with Separate TTLs

Caffeine **does not accept `null` values as entries**. If a loader returns `null`, never assume a negative entry was stored. One illustrative design uses two caches:

- `foundCache`: stores found `Product` objects with a 5-minute TTL.
- `missingCache`: stores `Boolean.TRUE` markers with a 20-second TTL.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;

public class ProductLookupService {
    private final ProductRepository repository;

    private final Cache<String, Product> foundCache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofMinutes(5))
                    .build();

    private final Cache<String, Boolean> missingCache =
            Caffeine.newBuilder()
                    .maximumSize(2_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .build();

    public ProductLookupService(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<Product> find(String tenantId, String sku) {
        // Production key builders must normalize and validate inputs.
        String key = "catalog:prod:product-lookup:v1:tenant-"
                + tenantId + ":sku-" + sku;

        Product product = foundCache.getIfPresent(key);
        if (product != null) {
            return Optional.of(product);       // Positive hit
        }

        if (Boolean.TRUE.equals(missingCache.getIfPresent(key))) {
            return Optional.empty();          // Negative hit
        }

        // Only Optional.empty() from a successful lookup means NOT_FOUND.
        // Timeouts or DB errors must throw exceptions, not become empty.
        Optional<Product> loaded =
                repository.findByTenantAndSku(tenantId, sku);

        if (loaded.isPresent()) {
            missingCache.invalidate(key);
            foundCache.put(key, loaded.get());
        } else {
            foundCache.invalidate(key);
            missingCache.put(key, Boolean.TRUE);
        }
        return loaded;
    }

    public void invalidateAfterChange(String tenantId, String sku) {
        String key = "catalog:prod:product-lookup:v1:tenant-"
                + tenantId + ":sku-" + sku;
        foundCache.invalidate(key);
        missingCache.invalidate(key);
    }
}
```

`ProductRepository` and `Product` are assumed domain components. `invalidateAfterChange` should be called **only after a successful source change** per the system's transaction/event policy.

**Example limitations:** the two `getIfPresent` calls and put/invalidate calls do not form an atomic transaction across both caches. Concurrent requests or events can interleave and write stale results after newer ones. This code only illustrates distinguishing states and TTLs; for strict correctness, add per-key coordination, version verification, stale-overwrite prevention, or change storage design. Also source environment names like `prod` from trusted deployment configuration in production.

**Alternative:** use `Cache<String, Optional<Product>>` to store both `Optional.of(product)` and `Optional.empty()` as **non-null objects**. Cleaner, though both states share one TTL policy unless using per-entry expiry or separate caches.

## 10. Redis Example: Storing Explicit Negative Markers

Redis `GET` returns `nil` when a key does not exist. Thus to separate **miss** from **negative hit**, store an explicit value with a TTL.

Example:

```redis
SET catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999 "{\"state\":\"NOT_FOUND\",\"checkedAt\":\"2026-12-05T03:15:00Z\"}" EX 20
GET catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999
TTL catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999
```

In production code, serialize values with a proper library and apply error handling; the inline string illustrates stored JSON. If `GET` returns JSON with `state=NOT_FOUND`, it is a **negative hit**; if it returns `nil`, it is a **cache miss** requiring source lookup.

For FOUND outcomes, you can store a `state=FOUND` payload under the same key with a different TTL. When transitioning from NOT_FOUND to FOUND, write **the complete valid value along with its matching TTL**, preventing FOUND entries from inheriting overly short lifetimes or negative entries from persisting too long.

### 10.1. Redis Does Not Automatically Prevent Stale Overwrites

Standard `SET` is "last write wins". A slow request receiving NOT_FOUND can overwrite a newer FOUND copy. If the source supports per-key versions/generations, use atomic compare-and-set operations (Lua scripts or equivalent) to block older versions from replacing newer ones. Without version contracts, short negative TTLs and post-commit invalidation only **reduce risk**, never guaranteeing absolute consistency.

Multi-instance caches must also account for network load, memory, serialization, key bounds, and Redis outage behavior. Redis namespaces organize keys, not automated access control.

## 11. Spring Cache: Caveats When Caching `null` and `Optional.empty()`

Spring Cache commonly uses `@Cacheable` in cache-aside style, yet you should not assume how negative values behave solely from returning `null` or `Optional.empty()`.

Example:

```java
@Cacheable(cacheNames = "products", key = "#p0 + ':' + #p1",
           unless = "#result == null")
public ProductDto getProduct(UUID tenantId, UUID productId) {
    return repository.findByTenantAndId(tenantId, productId).orElse(null);
}
```

With `unless = "#result == null"`, calls returning `null` **are not cached**, meaning **negative caching is not enabled**. Removing `unless` makes null-caching behavior depend on the cache implementation, `allowNullValues`, and how value wrappers are handled. Returning `Optional.empty()` also requires checking exact adapter semantics.

Moreover, `@Cacheable` TTLs are typically configured per **cache name/cache region**, not automatically varied by positive vs. negative result. To achieve `TTL_NEG=5s` and `TTL_POS=60s`, you can:

1. Use an **explicit stateful value type** (`FOUND` / `NOT_FOUND`) with per-entry custom expiry if provider-supported, as in Caffeine.
2. Use **`RedisTemplate`** setting TTL per branch as shown earlier.
3. Use **two cache regions** (positive/negative) with separate TTLs, while carefully ordering reads and synchronizing deletes/updates so positive and negative entries never contradict each other.
4. Implement a custom `Cache`/`CacheManager` or dedicated access layer for complex rules.

Ensure cached methods never bypass authorization checks: `@Cacheable` can return cached results directly without running the method body. Enforce actor/tenant permissions at a **boundary guaranteed to run on both hits and misses**, never solely inside the `@Cacheable` method.

## 12. Common Mistakes and How to Spot Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating `null` from cache as "absent at source" | Cannot distinguish misses from negative hits | Use explicit markers/result types |
| Caching timeouts or DB errors as NOT_FOUND | Transient errors become prolonged false not-found responses | Separate business results from technical failures |
| Sharing negative keys across tenants/permissions | Masks valid data or leaks state | Scope keys properly and enforce authorization |
| Overly long negative TTL | Newly created resources still reported absent | Match TTL to freshness goals and reliable invalidation |
| Forgetting invalidation after create/restore | Negative cache lingers until TTL expires | Post-commit invalidation across every tier |
| Overly broad pattern deletion in Redis | Impacts unrelated domain caches | Design clean namespaces and delete exact keys |
| Ignoring concurrent loads | Cache stampede, sudden DB query spikes | Single-flight, coordination, and load caps |
| Caching every random ID | High cardinality/memory, low hits | Validate inputs, rate limit, cap cache, control admission |
| Allowing stale NOT_FOUND to overwrite new FOUND | State flips backward | Source versioning/fencing or re-verification |
| Tracking only overall hit ratio | Misses low negative hit rate or masked new data | Split positive/negative metrics and creation visibility lag |

### 12.1. Verification Test Matrix

Verify at minimum:

1. **First query for missing key:** cache miss → source confirms NOT_FOUND → writes marker with TTL.
2. **Second query within TTL:** negative hit → zero source queries.
3. **After TTL expiry:** request re-queries source; if key now exists, returns FOUND.
4. **Create before TTL expires:** post-commit event invalidates marker; next read sees new data per consistency contract.
5. **DB timeout:** returns error/fallback appropriately and never stores NOT_FOUND.
6. **Two tenants, same ID:** one tenant's negative marker does not affect the other.
7. **Concurrent requests on expiring negative key:** source load stays within design threshold.
8. **Slow NOT_FOUND request finishing after create:** does not regress state past policy; verify anti-race controls.
9. **Cache full:** eviction does not trigger source load explosions.
10. **Multi-instance / L1 + L2:** negative invalidations reach tiers or obey explicit staleness bounds.

## 13. Measuring Whether Negative Caching Truly Helps

Measure before and after rollout under comparable workloads covering cold cache, warm cache, and data creation/deletion phases.

| Metric | Interpretation | Caveat |
| --- | --- | --- |
| **Negative cache hits** | Count of NOT_FOUND markers served from cache | Can appear high because one client spams one wrong ID; does not prove user benefit |
| **Origin-confirmed NOT_FOUND** | Lookups hitting the source and confirmed absent | Distinguish from errors/timeouts |
| **Negative hit ratio** | `negativeHits / (negativeHits + originNotFound)` over observed negative traffic, counted consistently | High ratio still does not prove correctness |
| **Positive hit ratio** | Reuse rate of real data cache | Watch for eviction pressure from negative entries |
| **Origin QPS and p95/p99** | Actual benefit to source and request latency | Look at tail latency when negative TTLs expire |
| **Negative entry count/bytes/eviction** | Capacity footprint and churn of absent keys | Watch for cardinality explosions |
| **Create-to-visible latency** | Time from successful data commit until API returns FOUND | Measure specifically on newly created and read records |
| **Stale negative served** | Count returning NOT_FOUND when source already holds record | Requires sampling or reliable origin comparison |
| **Stampede/duplicate loads** | Concurrent loads of the same key on miss/expiry | Check both positive and negative keys |

While you can define negative hit ratio as above, remember: on a cache hit the app skips the source and **cannot know for sure whether the source is still empty**. Hence a high negative hit ratio does not prove correctness; test creation/restoration flows and sample against the origin when necessary.

### 13.1. The TTL Trade-Off Problem

Suppose a system enjoys high negative hits, yet customers complain "after creating a product, I wait 60 seconds to see it". **Increasing negative TTL** saves a few DB queries while worsening freshness. You should:

- Measure creation/restoration frequency and visibility SLAs.
- Verify post-commit invalidations reach every instance.
- Measure slow NOT_FOUND writes occurring post-create and replica lag.
- Lower negative TTL or disable negative caching where correctness cannot be guaranteed.
- Check whether saved origin QPS justifies the added memory and complexity.

This is a data-driven trade-off among **latency, source load, freshness, and capacity**, never optimizing a single hit-rate number.

## 14. Case Study Exercise

A support ticket service has `GET /tickets/{id}`. In one minute:

- **2,000 requests** hit existing tickets.
- **3,000 requests** hit non-existent tickets, many repeating the same IDs.
- Each DB query for a missing ID averages **25 ms**.
- The team wants to cache NOT_FOUND for 30 seconds and FOUND for 5 minutes.
- Users can create a new ticket using an ID that previously did not exist.

**Questions:**

1. Why is `null` returned from the cache insufficient to conclude a ticket does not exist? What extra state is needed?
2. If **80%** of the 3,000 missing-key requests are served by negative hits, roughly how many source lookups are avoided per minute?
3. With a 30-second negative cache, under what circumstances can a newly created ticket remain hidden?
4. If the API is multi-tenant, what minimum dimensions must keys distinguish?
5. When the database times out, should a NOT_FOUND marker be stored?
6. Two requests both read NOT_FOUND, then one successfully creates the ticket: what race condition can occur?
7. If invalid IDs keep growing and rarely repeat, what measures beyond negative caching are needed?
8. When using Spring Cache with Redis, what configuration is needed so FOUND and NOT_FOUND have different TTLs?

**Reference Answers:**

- **CACHE_MISS** must differ from **negative cache hit**; use a `NOT_FOUND` marker or explicit stateful result type.
- Avoided source lookups: `3,000 × 80% = 2,400/minute`, saving ~`2,400 × 25 ms = 60,000 ms = 60 seconds` of aggregate origin query processing per minute under simple assumptions; this does not mean cutting 60 seconds from a single request's latency.
- If a ticket is created while `NOT_FOUND` still has TTL remaining or a stale request writes late, users may fail to see the new ticket; post-commit invalidation and contract-aligned race handling are needed.
- Keys must distinguish at least **application, environment, domain, tenant, and ID**, plus any dimensions affecting permissions/results.
- Timeouts do not confirm absence, so **never** cache NOT_FOUND.
- The NOT_FOUND request can finish and write the cache **after create committed and invalidation ran**; TTL alone merely bounds the stale window.
- Apply input validation, rate limiting, marker count caps, admission control; consider pre-check filters where data suits.
- Per-state TTLs require configuring **state-aware** provider/custom policies or separate caches; a bare `@Cacheable` annotation cannot automatically assign two TTLs.

## Key Takeaways

**Negative caching temporarily stores the conclusion "no data exists", not the absence of a cache entry.** It shines when many requests repeat queries for the same non-existent key, cutting latency and source load. Proper design distinguishes **MISS, FOUND, NOT_FOUND, and ERROR**, uses properly scoped keys, bounded negative TTLs, invalidation upon creation/restoration, and concurrency controls. Caffeine, Redis, and Spring Cache can all implement this pattern, provided you explicitly verify marker representation, TTL policies, eviction, and cross-instance consistency. Success must be measured via **origin QPS, latency, capacity, negative hit rate, and time-to-visibility for new data**; a high hit rate never excuses returning "does not exist" when a resource genuinely exists.
