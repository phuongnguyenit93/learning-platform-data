# Bounding Time-to-Live for Negative Results

When a key is missing from the cache, the application usually has to query the data source. If the source answers that the object **does not exist**, the application can temporarily store that conclusion so subsequent requests do not repeat the same query. This technique is called **negative caching**. It helps with non-existent product codes, invalid URLs, or resources queried repeatedly; however, a "not found" conclusion can **become invalid very quickly** once a new record is created.

This lesson belongs to the **Lookup and Loading** chapter of the **DATA_CACHING** module. We examine how to **bound the time-to-live (TTL)** of negative results, determine when caching is permitted, handle new data creation, enforce access controls, isolate keys by tenant, prevent cache stampedes, and measure impact when using Caffeine, Redis, or Spring Cache. The overarching goal is reducing latency and source load while controlling **correctness, freshness, and capacity**.

## 1. What Is a Negative Result and Why Does It Need a Short Lifetime?

Suppose a product read API receives:

```http
GET /tenants/t-7/products/p-404
```

If product `p-404` does not exist in tenant `t-7`, the database query returns **no record**. Without negative caching, hundreds of calls for that ID can trigger hundreds of identical queries.

With negative caching, the application stores an **explicitly meaningful marker**:

```text
Key:     product:v2:t:t-7:id:p-404
Value:   { "kind": "NOT_FOUND" }
TTL:     8 seconds
```

During those 8 seconds, subsequent requests return not-found immediately without hitting the source again. Yet if the product is created at second 2, the cache can still serve `NOT_FOUND` until the negative entry is deleted or expires.

**Core point:** negative caching does not prove a resource will never exist. It only states: **"At a recent authoritative query, this resource was not found."** Therefore, negative markers require a **finite TTL** chosen according to the business's staleness tolerance.

### Three States to Distinguish

| Query State | Meaning | Should Store Negative Result? |
| --- | --- | --- |
| **FOUND** | Valid query returned an object | No; may cache **positive value** under its own policy |
| **NOT_FOUND** | Authoritative source confirmed no object within permitted lookup scope | **Possibly**, with short TTL and invalidation strategy |
| **UNKNOWN / ERROR** | Timeout, connection error, system error, lagging replica, or inconclusive source reply | **Never** convert this error into `NOT_FOUND` |

`null`, `Optional.empty()`, or HTTP 404 are merely representations at a given system layer. Before caching, identify the **actual cause**. If a repository returns `Optional.empty()` due to a wrongly scoped tenant query, permission filtering, or reading a lagging replica, "not found" may not mean "does not exist at the authoritative source".

## 2. The Freshness Problem When a Record Is Created

Consider a product created immediately after the application stores a negative result:

```text
10:00:00  GET p-404 -> primary store lacks product
          Cache writes NOT_FOUND, TTL = 10 seconds
10:00:02  INSERT p-404 transaction commits successfully
10:00:04  GET p-404 -> cache hit NOT_FOUND (stale relative to current source)
10:00:09  GET p-404 -> may still return NOT_FOUND
10:00:10  Negative entry expires
10:00:11  GET p-404 -> reads source, receives newly created product
```

This is a **false negative caused by stale cache**: the resource already exists, yet users still receive "not found".

If a negative entry is written at `t_cache` with a fixed TTL `T_neg` and the source changes right afterward, visibility masking due to **this entry alone** can approximate `T_neg`, assuming only unexpired entries are served, the read source is sufficiently fresh, and no other cache layer extends the stale copy.

Note: a TTL is a **limit on how long an entry is usable**, not a hard guarantee that users always see newly created records right after that exact interval. Factors that can extend observed lag include:

- Reloading a negative result from a **lagging read replica** after TTL expiry.
- Multi-tier caches where L1 assigns a fresh TTL to a still-valid negative entry read from L2.
- Serving stale mechanisms when the source fails or background refresh runs.
- Slow source queries, retries, or asynchronous cross-service data sync.
- An older read request writing `NOT_FOUND` into the cache **after** the new record already committed.

Therefore, beyond TTL you must define **the authoritative read path, invalidation timing, and failure behavior**.

## 3. Cache Only Reliable Absence Results

Not every "not found" reply or HTTP status code is a valid negative-cache candidate.

| Situation | Cache Negatively? | Rationale |
| --- | --- | --- |
| Valid ID, permissions checked, primary confirms no record | **Yes**, if business policy allows | Confirmed absence within explicit scope |
| Non-existent public domain/slug path | **Possibly** | Needs TTL aligned with resource creation/update rate |
| Malformed ID syntax | Usually **skip source read**; validate input first | Return validation error immediately; avoid bloating cache with arbitrary input |
| HTTP `403 Forbidden` or denied access | **Never** cache shared as absence | Outcome depends on actor/permissions; risks leaking or wrongly hiding resources |
| HTTP `429 Too Many Requests` | **Never** convert into `NOT_FOUND` | Rate limiting, not absent resource |
| HTTP `500/502/503/504`, timeouts, DB errors | **No** | Insufficient proof that resource does not exist |
| List page with 0 items | **Does not mean** target entity is absent | An empty list is a positive result of a filtered query with its own cache policy |
| Reading from async replica right after create | **Be cautious** | Replica may lack the record yet, causing false `NOT_FOUND` |
| Intentionally deleted resource | **Possibly**, must account for undelete/restore | If resource can reappear, still bound TTL and invalidate |

In particular, **never treat an arbitrary API 404 response as automatic proof to store a negative marker**. Some APIs intentionally return 404 to avoid disclosing a resource's existence to unauthorized callers. Caching that `404` under a shared key can deny authorized users or mix permission contexts.

Safe design rule: **authenticate and authorize at the required boundary before reading cache; verify absence from a suitable source; write negative entries only for confirmed states**.

## 4. Choosing Negative TTL Based on a "False-Absence Budget"

There is no universal rule that "every negative entry must live 5 seconds". TTL must reflect the **consequence of continuing to return not-found after a resource appears**, weighed against source query cost.

### Deciding Factors

1. **Resource creation/reappearance rate:** frequently created products, newly activated accounts, or fresh booking codes generally need short TTLs. Permanently retired identifiers carry different risk.
2. **Business tolerance:** must users see a newly created product within 3 seconds, or can they wait 1 minute? Checkout or reservation flows are stricter than reference pages.
3. **Origin query cost and repeat traffic:** are missing-record queries expensive, and do duplicate requests repeat heavily?
4. **Change notification cadence and invalidation reliability:** how fast after creation can the system delete the negative marker for the exact key, and can events be dropped?
5. **Read-source consistency:** reading primary vs. replica; bounded replication lag?
6. **Multi-tier caching and fallback paths:** TTLs across tiers can chain or inadvertently extend.

### Reference Matrix for Design Discussion

The following values are **hypothetical starting points for design practice**, not standard thresholds:

| Data / Operation | Initial Experimental Negative TTL | What to Verify |
| --- | --- | --- |
| Product lookup by ID when new products are created often | 2–10 seconds | Do new products appear within the promised SLA? |
| Low-churn public info lookup | 15–60 seconds | Must newly published resources show up immediately? |
| Order ID lookup right after order creation | 0–2 seconds or **skip negative caching** | Avoid hiding newly created orders, especially if reading from replicas |
| Config key rarely added | Tens of seconds if allowed | If a new config is an emergency kill-switch, pick a dedicated policy |
| Permission or revocation status lookup | Usually **avoid shared negative caching** for access grants | Every security decision needs an appropriate verification path |

Suppose the business specifies "post-commit, newly created products must be queryable within **at most 5 seconds**". Do not immediately pick `T_neg = 5s` when event propagation, source queries, and extra cache tiers take time. Allocate a budget—for instance, **2 seconds** for the negative entry, **1 second** for refresh/source read, and the remainder for jitter and headroom. Numbers are meaningful only if every bound is **enforced and measured**.

If the bound is **strict for every read**, a short TTL is only an aid; ensure the read path cannot keep serving stale negatives when freshness is unverified, or define an error/wait policy instead.

### How Does Negative TTL Differ from Positive TTL?

An existing product may be cached for 60 seconds when updates trigger reliable invalidation. "Product does not exist" might only be cached for 5 seconds because creating a new record invalidates that conclusion immediately. **Negative TTLs are commonly shorter than positive TTLs**, driven by **business risk**, not a mandatory formula.

## 5. TTL Must Count from Confirmed Absence, Not Reset Forever on Reads

An easily overlooked technical detail is the **TTL renewal policy**:

- **Expire-after-write:** the negative entry expires a fixed interval after being stored. Appropriate to avoid extending stale conclusions indefinitely.
- **Expire-after-access:** every read can push back expiration. A continuously queried negative key can survive **forever** even after the new resource appears.
- **Refresh-after-write:** refreshes in the background, yet if refresh fails and the library retains the old entry, a **hard deadline** is required so `NOT_FOUND` is never served indefinitely.
- **Stale-if-error:** reusing negative results during source failures risks masking newly created records. Allow only if business-approved and tightly bounded.

Dangerous example:

```text
Negative cache TTL = 10 seconds, TTL reset on every GET
Client polls this key every 1 second
=> Expiration timestamp continuously pushed forward
=> Data gets created, yet NOT_FOUND never expires on its own
```

In Redis, a standard `GET` command **does not renew TTL**. Only explicit re-writes with a new expiry or an application/library layer actively extending lifetimes cause that behavior. In Caffeine, `expireAfterWrite` and `expireAfterAccess` mean different things; pick deliberately and verify live configuration.

When applying **TTL jitter** to prevent simultaneous negative expirations, jitter downward within the max bound, e.g., 70%–100% of nominal TTL. Never add positive jitter past the committed **hard TTL**.

## 6. Designing Semantically Explicit Negative Keys and Values

Negative results must bind to the **exact lookup scope** confirmed by the source:

```text
catalog:prod:productLookup:v2:t:tenant-A:id:p-404
catalog:prod:productLookup:v2:t:tenant-B:id:p-404
```

Two tenants can share the same `productId`; a negative marker in tenant A must never hide a valid product in tenant B.

For queries depending on locale, time window, filters, or result types, keys must include all dimensions that **actually alter the result**. Avoid embedding tokens, emails, phone numbers, or sensitive data in keys since keys appear in logs/traces. Use only **validated, normalized** IDs and parameters.

Representations should distinguish states:

```json
{ "kind": "FOUND", "schemaVersion": 2, "value": { "id": "p-42", "name": "Balo" } }
```

```json
{ "kind": "NOT_FOUND", "schemaVersion": 2 }
```

**Do not use an empty string or ambiguous `null`** when it could represent valid data or be stripped by serializers. `NOT_FOUND` is an **intentionally cached value**, whereas **cache miss** means the key is absent/expired and the application must query the source.

When caching multiple resource types or evolving formats, consider `schemaVersion` in the namespace so one app version never misreads payloads written by another. When changing `NOT_FOUND` conventions, bump the key contract or manage a controlled migration.

### Preventing Cache Bloat from Arbitrary Queries

Attackers or buggy clients can fire millions of random IDs, all non-existent. Storing every negative outcome can fill memory with one-off keys.

Combine:

- Syntax validation on IDs before querying and before writing cache.
- Max entry/weight caps and short TTLs; watch eviction rates.
- Rate limits per actor/tenant/IP to protect the service.
- Consider caching negative keys only upon repeat queries or admission rules.
- Enforce per-tenant quotas or isolation if one tenant could evict other tenants' entries en masse.

**Negative caching does not replace rate limiting** and must not turn every random string into a long-lived entry in Redis.

## 7. Cache-Aside Flow Distinguishing Negative, Positive, and Source Errors

A sound read flow:

```mermaid
flowchart TD
    A[Receive read request] --> B{Authorized for this scope?}
    B -->|No| X[Deny per permission policy]
    B -->|Yes| C[Read cache with canonical key]
    C --> D{Cache outcome?}
    D -->|Unexpired FOUND| E[Return value]
    D -->|Unexpired NOT_FOUND| N[Return not found]
    D -->|Cache miss| F[Read authoritative source]
    F --> G{Source outcome?}
    G -->|Data present| H[Cache FOUND with positive TTL]
    H --> E
    G -->|Confirmed absent| I[Cache NOT_FOUND with negative TTL]
    I --> N
    G -->|Error or uncertain| J[Fallback or return error per policy]
```

Pseudocode:

```python
def lookup_product(actor, tenant_id, product_id):
    authorize_read(actor, tenant_id, product_id)
    key = make_product_key(tenant_id, product_id)

    cached = cache.get(key)
    if cached is not None:
        if cached.kind == "FOUND":
            return cached.value
        if cached.kind == "NOT_FOUND":
            raise NotFound()  # use negative marker only within TTL

    try:
        product = primary_repository.find_by_tenant_and_id(tenant_id, product_id)
    except DatabaseError:
        # Source failure does not prove product absence.
        raise ServiceUnavailable()

    if product is None:
        cache.put(key, CacheEntry.not_found(), ttl_seconds=5)
        raise NotFound()

    cache.put(key, CacheEntry.found(product), ttl_seconds=60)
    return product
```

This is **illustrative code**, assuming `cache.get` ignores expired items and every source query filters by tenant. Production needs timeouts, circuit breakers, retry caps, concurrency handling, post-write invalidation, and checks verifying sufficient freshness.

Simple cache-aside does not guarantee newly created records appear **immediately after commit**, especially when an absence read started before creation and writes to the cache afterward. We address that next.

## 8. Invalidation Immediately After Record Creation

A short negative TTL is the **safety net**. When the system knows a new resource was just created, the proactive approach is **deleting or replacing** the corresponding negative marker.

```text
Before:
  productLookup:v2:t:tenant-A:id:p-42 -> NOT_FOUND (4s TTL left)

After INSERT p-42 commits:
  DEL productLookup:v2:t:tenant-A:id:p-42

Next read:
  Cache miss -> reads source -> FOUND
```

Emit invalidation **after commit succeeds**; deleting the negative marker **before** commit lets another read query the uncommitted source and reload `NOT_FOUND`. With post-commit events, handle delayed or lost events (fallback TTL, outbox, or reconciliation as required).

### Concurrency Trap: Post-Commit Delete Alone Is Still Not Enough

```mermaid
sequenceDiagram
    participant R as Read request
    participant DB as Primary store
    participant W as Create request
    participant C as Cache
    R->>DB: SELECT p-42
    DB-->>R: No record
    W->>DB: INSERT p-42, COMMIT
    W->>C: DEL key p-42
    R->>C: SET key p-42 = NOT_FOUND
    Note over C: Stale negative entry revives after invalidation
```

Even with correct write transactions and invalidation events, **an in-flight read request** can write back a stale negative marker *after* the deletion. When the business only needs records visible within a few seconds, short negative TTLs bound the impact. When stronger guarantees are needed, apply one of the genuine design controls:

1. **Version/fencing:** permit cache writes only if source version/state has not changed since reading; an invalidation bumps generation so stale writes are rejected.
2. **Bypass negative cache on paths needing read-after-create:** post-creation, clients read the authoritative source directly or attach a high-consistency requirement.
3. **Designed atomic write/invalidation coordination:** e.g., version-conditioned cache-aside paired with transactional outbox and revision-aware consumers.
4. **Bound TTL and accept eventual consistency:** simplest choice when business commitments permit it.

Never claim "calling `DEL` post-commit guarantees every request sees new records immediately". Concurrency model and read paths govern that guarantee.

### When the Read Source Is a Replica

If a creation event arrives before read replicas catch up:

```text
T0 Primary commits INSERT p-42
T1 Negative entry p-42 deleted
T2 Reader queries read replica still lacking p-42
T3 Reader writes NOT_FOUND back to cache
T4 Replica finally applies INSERT
```

Route absence checks to the **primary** or wait until the replica reaches the needed sync position under strict consistency. Otherwise, include replication lag inside the freshness budget and negative TTL. Caching "not found" from a replica does not mean the primary confirms the record is absent.

## 9. Implementing with Caffeine: Separate TTL for Negative Results

Caffeine supports **per-entry lifetimes** via the `Expiry<K, V>` interface. This works well when caching both objects and negative markers in one local cache with different TTLs.

The Java example below shows the core mechanics; `ProductDto`, `Repository`, and service classes belong to the application:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

record ProductLookup(boolean found, ProductDto value) {
    static ProductLookup present(ProductDto product) {
        return new ProductLookup(true, product);
    }
    static ProductLookup missing() {
        return new ProductLookup(false, null);
    }
}

Expiry<String, ProductLookup> expiry = new Expiry<>() {
    long ttl(ProductLookup entry) {
        return TimeUnit.SECONDS.toNanos(entry.found() ? 60 : 5);
    }

    @Override
    public long expireAfterCreate(String key, ProductLookup value, long now) {
        return ttl(value);
    }

    @Override
    public long expireAfterUpdate(String key, ProductLookup value,
                                  long now, long currentDuration) {
        return ttl(value);
    }

    @Override
    public long expireAfterRead(String key, ProductLookup value,
                                long now, long currentDuration) {
        return currentDuration; // do not extend negative TTL on each read
    }
};

Cache<String, ProductLookup> localCache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfter(expiry)
    .build();
```

Usage:

```java
// Enforce actor authorization before accessing cache.
ProductLookup result = localCache.get(canonicalKey, ignored ->
    repository.findByTenantIdAndId(tenantId, productId)
        .map(ProductLookup::present)
        .orElseGet(ProductLookup::missing)
);

if (!result.found()) {
    throw new ProductNotFoundException();
}
return result.value();
```

`localCache.get(key, loader)` coalesces same-key computation within **one Caffeine instance**. It does not solve stampedes across instances. If the repository throws an exception, let the error follow the error policy; never catch exceptions and return `ProductLookup.missing()`.

Also, local caches on instance A and B are separate stores. Creating a product requires invalidating across affected instances or accepting negative entries lingering up to each instance's max TTL.

## 10. Implementing with Redis: One Key, Two TTLs

With Redis, `SET` accepts an expiration on write, e.g.:

```redis
SET catalog:prod:product:v2:t:tenant-A:id:p-42 "{\"kind\":\"NOT_FOUND\"}" EX 5
```

When a product is found, the application can replace **the same key** with a `FOUND` representation under its own TTL, e.g., 60 seconds:

```redis
SET catalog:prod:product:v2:t:tenant-A:id:p-42 "{\"kind\":\"FOUND\",\"value\":{\"id\":\"p-42\"}}" EX 60
```

A plain `GET` only reads without extending TTL. Using a single key with an explicit `kind` field prevents two separate keys (one positive, one negative) from coexisting and contradicting each other. Still, **overwrites can race** with slow requests: a delayed `SET NOT_FOUND` can replace a newer `FOUND`. Short TTLs limit error windows, whereas high consistency requires versions or conditional writes.

A Spring example using `RedisTemplate` or `StringRedisTemplate` can pick TTL per branch:

```java
// Illustrative code; value is schema-validated serialized JSON.
if (product != null) {
    redis.opsForValue().set(key, encodeFound(product), Duration.ofSeconds(60));
} else {
    redis.opsForValue().set(key, encodeNotFound(), Duration.ofSeconds(5));
}
```

When the object is created at the source, delete the exact key:

```java
// Execute only after the creation transaction commits successfully.
redis.delete(productKey(tenantId, productId));
```

To prevent negative caches from letting random-key attacks crowd the cache, configure Redis memory limits and eviction policies; TTL does not guarantee an entry survives its full duration since it can be evicted early. A miss after eviction must be treated as absent from cache, never inferred as `NOT_FOUND`.

### Distributed Redis and Stampede Prevention

If 200 instances miss an ID simultaneously, each can query the database. Options include:

- Per-instance single-flight/coalescing to merge duplicate requests locally.
- Distributed locks with expiration and token/fencing checks when preventing stale writers, plus wait bounds and fallbacks.
- Capping concurrent source queries, backoff retries, and TTL jitter.
- Prewarming the cache after resource creation when popular keys are predictable.

Never treat a distributed lock as "guaranteed race-free" without considering timeouts, crashes, lock expiration, and write order. For negative caching, **a very short negative TTL + rate limiting** is often simpler and sufficient compared to complex distributed locks.

## 11. Spring Cache: Caveats When Caching `null` and `Optional.empty()`

Spring Cache commonly uses `@Cacheable` in cache-aside style, yet you should not assume negative caching semantics solely from a method returning `null` or `Optional.empty()`.

Example:

```java
@Cacheable(cacheNames = "products", key = "#p0 + ':' + #p1",
           unless = "#result == null")
public ProductDto getProduct(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndId(tenantId, productId).orElse(null);
}
```

With `unless = "#result == null"`, returning `null` **skips storing in cache**, meaning **negative caching is disabled**. Removing `unless` makes null-caching behavior depend on the cache implementation, `allowNullValues`, and value-wrapper handling. Returning `Optional.empty()` likewise requires verifying exact adapter behavior.

Furthermore, default `@Cacheable` TTLs are configured per **cache name/cache region**, not automatically varied per positive or negative outcome. To achieve `TTL_NEG=5s` and `TTL_POS=60s`, you can:

1. Use an **explicit value type** (`FOUND` / `NOT_FOUND`) with per-entry custom expiry if provider-supported, like Caffeine.
2. Use **`RedisTemplate`** writing per-branch TTLs as shown above.
3. Use **two cache regions** (positive/negative) with distinct TTLs, defining read ordering and synchronizing updates/deletes so negative and positive copies never conflict.
4. Implement a custom `Cache`/`CacheManager` or dedicated access layer for advanced rules.

Ensure cached methods never bypass authorization checks: `@Cacheable` can return cached results directly without executing the method body. Enforce actor/tenant permissions at a **boundary guaranteed to run on both hits and misses**, never solely inside `@Cacheable` methods.

## 12. Multiple Cache Tiers Can Extend Negative Lifetimes

A common topology:

```text
Application -> Caffeine L1 -> Redis L2 -> PostgreSQL
L1 negative TTL: 4 seconds
L2 negative TTL: 6 seconds
```

If L1 expires at second 4 and reads a still-live `NOT_FOUND` from L2, L1 can store a **fresh negative entry for 4 more seconds**. L2 expires at second 6, yet L1 can keep serving negative results nearly until second 8. Therefore, **never take `min(TTL_L1, TTL_L2)` as the upper bound on how long a negative conclusion is served**.

Controls:

- Include `validatedAt` or `expiresAt` from source confirmation and **never extend the hard deadline** when propagating up tiers.
- Locally, track expiration via monotonic clocks; with timestamps from other nodes, account for clock skew and remaining TTL.
- On invalidation, delete or invalidate across **both L1 and L2** when required by freshness contracts.
- Never allow `stale-while-revalidate` or `stale-if-error` to keep serving negative responses past the hard deadline.
- Where read-after-create guarantees are needed, use an authoritative read path rather than trusting multi-tier negative entries.

A record's `lastUpdatedAt` also cannot validate a "no record" conclusion: **non-existent data has no record timestamp**. Relevant metadata is *when absence was confirmed* and how fast that state can change.

## 13. Measuring Effectiveness and False Negatives

A sound design proves both **query-reduction benefit** and **risk of hiding new data**.

| Metric | Meaning | Note |
| --- | --- | --- |
| `negative_cache_hit_total` | Count of direct negative cache serves | Can look high because one client spams invalid IDs; insufficient proof of user value |
| `negative_cache_miss_total` | Lookups checking source because no negative marker existed | Distinguish misses from cache errors, evictions, or version changes |
| `negative_fill_total` | Newly stored negative conclusions | Compare to unique keys to detect abnormal cardinality |
| `negative_to_found_lag` | Time from resource creation/commit until reads stop returning negative | Measure on newly created and read scenarios |
| `false_negative_response_total` | Not-found returns when source already holds the record | Needs sampling against authoritative source; cannot be inferred from cache alone |
| `cache_eviction_total` and memory | Capacity pressure from negative/positive entries | Scope by cache name; never use arbitrary `userId` as metric label |
| Origin QPS, p95/p99 latency | Efficiency and load on negative expiration | Monitor during rollouts, cold caches, Redis errors, and mass expirations |
| Invalidation lag/failure | Delay and rate of creation events failing to refresh cache | TTL is only a safety net when invalidation lags or drops |

A simple trade-off example: a missing ID is queried **100 times/second** for one minute. Without negative caching, roughly **6,000 origin reads/minute** occur. With a 10-second negative TTL, a single synchronous loader, and steady traffic, ideally reads drop to roughly **6 origin reads/minute** for that ID. Actual counts can be higher due to concurrency, multiple instances, evictions, and errors; this is a **mechanism-estimation example**, not a performance guarantee.

Also measure **business impact**: if a newly created product is masked for 7 seconds when requirements allow at most 3 seconds, high hit rates cannot compensate for violating freshness.

## 14. Verification Test Matrix

Before enabling negative caching in production, test at least:

| Scenario | Expected Outcome |
| --- | --- |
| Same missing ID read repeatedly | After initial miss, reads within TTL do not keep querying source |
| Create ID right after storing `NOT_FOUND` | Invalidation or TTL expiry reveals record within business bounds |
| Absence read completes after INSERT and DEL | Does not hide past policy limits; under strong guarantees, anti-race controls work |
| Delete negative marker then read lagging replica | Does not store prolonged false `NOT_FOUND` outside contract |
| DB connection error, timeout, 503 | Never writes `NOT_FOUND`; returns proper error/fallback |
| Unauthorized user reads existing ID | Never turns `403` into shared negative entry |
| Tenant A lacks ID, tenant B has same ID | A's negative key does not mask B's data |
| Negative key read continuously | TTL is not extended indefinitely by GETs |
| Negative Caffeine L1 + negative Redis L2 | Total negative serving window stays within expected hard deadline |
| Negative cache fills from random IDs | Size limits, rate limits, and eviction/source-load monitoring hold |
| Multiple instances miss together | Source load stays bounded; no excessive stampede |
| Negative sentinel schema changes | Old/new readers never misinterpret `NOT_FOUND` vs. positive values |
| Invalidation event dropped | Fallback TTL and read path maintain acceptable limits |
| Redis unavailable | App falls back to source or errors properly without defaulting to `NOT_FOUND` |

When testing, **intentionally induce races** by pausing a request right after the source returns "absent", executing INSERT+commit+invalidation, and letting the old request resume cache writing. This catches bugs missed by sequential tests. Logs and debug output must avoid exposing sensitive info in keys or payloads.

## 15. Pre-Rollout Design Checklist for Negative Caching

Suppose you need to cache `GET /tenants/{tenantId}/products/{productId}`:

1. **Scope:** enforce authorization and build keys with `tenantId`, `productId`, and appropriate version.
2. **Absence source:** confirm from an authoritative store or source with strong-enough consistency; separate `NOT_FOUND` from timeouts and `FORBIDDEN`.
3. **Staleness budget:** ask product owners "after creation, what is the max delay before the record must be visible?"; set negative TTL below the budget after subtracting other delays.
4. **Representation:** use an explicit `NOT_FOUND` sentinel, never confused with cache miss or valid values.
5. **Expiration:** prefer expire-after-write, never extending indefinitely per read.
6. **Data changes:** delete/replace negative markers post-commit; address races between stale reads and fresh invalidations.
7. **Multi-tier:** calculate total negative serving time across tiers without resetting hard deadlines.
8. **Resource bounds:** bound negative keys, memory, eviction, request rates, and cache stampedes.
9. **Observability:** track negative hits/misses, false negatives, create-to-visible lag, source load, and invalidation failures.
10. **Failures:** keep explicit fallback policies; if unable to verify, never assume a resource does not exist.

### Short Exercise

A service issues new voucher codes on demand. Users try reading `voucher-900` before it is issued:

```text
T0  API reads -> NOT_FOUND, negative TTL 30 seconds
T1  3 seconds later, system creates voucher-900 and commits
T2  4 seconds later, user re-reads and still receives NOT_FOUND
Business requirement: new vouchers must be queryable within at most 5 seconds post-commit.
```

Determine: **(1)** does a 30-second TTL meet the requirement; **(2)** how does deleting the key post-commit help and what race remains; **(3)** if the system reads from a 4-second-lagging replica, how should reads be routed; **(4)** what metrics and tests verify the 5-second bound?

Hint: shrinking TTL to 5 seconds alone may still fall short once sync delay, queries, and multi-tier caching are included. Viable options include **skipping negative caching on paths requiring high consistency**, or combining a short TTL with post-commit invalidation and a sufficiently fresh read path while verifying key races.

## Conclusion

Negative caching is valuable because it eliminates repeated queries confirming the same absence. Yet **"does not exist" becomes false the instant new data is created**. Cache only confirmed negative results, use explicit sentinels, **bound TTL to business limits**, invalidate post-commit, control races and replica lag, avoid renewing deadlines across tiers, and measure both source load and false negatives. Only then does negative caching reduce latency and system load without silently masking newly created data.
