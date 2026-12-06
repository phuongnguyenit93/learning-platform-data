# Negative Result Caching and Invalid Key Filtering

> **Module:** DATA_CACHING · **Chapter:** Stampede Protection
>
> Caches normally hold **populated** results to cut latency and database load. However, high volumes of requests looking up **non-existent** keys can still overload the source: every cache read misses and falls through to query the source. Two complementary defenses are **negative caching** (caching confirmed negative results) and **invalid key filtering** (input validation, key-domain checks, and sometimes Bloom filters). This lesson examines how to apply them with Caffeine, Redis, and Spring Cache while protecting correctness, permissions, TTL, capacity, and load resilience.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize **cache penetration**: repeated requests passing straight through the cache to the source because keys have no data, and distinguish it from typical cache stampedes.
2. Distinguish **malformed keys**, **valid yet non-existent keys**, **insufficient permissions**, **deleted records**, **source errors**, and **indeterminate states**.
3. Design negative caches with explicit sentinels/result types, short TTLs, properly scoped keys, and invalidation when objects are created.
4. Structure input filtering, domain checks, Bloom filters, and load limits without creating dangerous false denials.
5. Implement patterns with Java, Caffeine, Redis, and Spring Cache; know when concurrent misses require single-flight.
6. Measure non-existent request rates, negative cache hits, source QPS, false positives/filter staleness, memory, and latency, and test failure modes.

## 2. Why Do Non-Existent Keys Overload the System?

A product-by-ID read API using cache-aside typically does:

~~~text
GET /products/982
    -> cache GET product:982
    -> hit: return DTO
    -> miss: DB SELECT product WHERE id = 982
    -> if found: SET value in cache with TTL
    -> if not found: return 404
~~~

If the service **does not cache non-existent outcomes**, requests to `/products/999999999` always miss. A bot can send millions of fake IDs, or a buggy client can loop on a missing ID. Every request can trigger a DB query even though there is no positive payload to cache.

~~~mermaid
sequenceDiagram
    participant U as 4 requests with non-existent ID
    participant C as Cache
    participant D as Database
    U->>C: GET product:9999
    C-->>U: Miss
    U->>D: SELECT id=9999
    D-->>U: Not found
    U->>C: GET product:9999
    C-->>U: Miss
    U->>D: SELECT id=9999
    D-->>U: Not found
    Note over D: Repeated source queries
~~~

This is commonly called **cache penetration**: queries targeting uncached non-existent objects repeatedly penetrate to the source. It differs from:

| Phenomenon | Cause | Appropriate Mitigation |
| --- | --- | --- |
| **Cache penetration** | Non-existent/uncacheable keys cause repeated misses | Input validation, negative cache, suitable Bloom filters, rate limiting |
| **Cache stampede / thundering herd** | Many requests miss one loading or newly expired key together | Single-flight, coalescing, TTL jitter, refresh/load caps |
| **Cache cold start** | Cache just restarted; most keys are absent | Selective warm-up, source concurrency limits, and fallbacks |
| **Capacity churn** | Working set exceeds RAM; useful keys evicted before TTL | Sizing, admission/eviction policies, reducing payloads/cardinality |
| **Invalidation burst** | Many keys deleted after source updates | Coalescing, scoped invalidation, warm-up, adequate source capacity |

Negative caching **does not solve all** cache penetration: if bots constantly invent distinct new IDs queried only once each, negative caching gets few hits while burning memory. In that case, format/domain validation, rate limiting, quotas, and DB protection matter more.

### Arithmetic Check

Suppose a source receives 2,000 lookups/second, of which 1,200 repeat against **the same set of non-existent IDs**, and 800 query real data.

If negative caching achieves a 95% hit rate across the non-existent group, source lookups for that group drop by roughly:

~~~text
Before: 1,200 lookups/second to source
After:  1,200 × (1 - 0.95) = 60 lookups/second to source
Saved:  1,140 lookups/second on non-existent keys
~~~

This is a **hypothetical** example excluding concurrent misses, invalidation, TTLs, errors, and brand-new keys. If all 1,200 requests target **1,200 unique keys**, the negative-cache hit rate can be near 0%; never treat 95% as an inherent property of the technique.

## 3. Classifying Requests Before Deciding What to Cache

These states are easily lumped together as “no data,” yet must be handled differently:

| State | Example | Correct Behavior |
| --- | --- | --- |
| **Malformed syntax** | `productId=abc` when API requires positive integer | Return 400/422 per contract; **do not call DB** and do not cache arbitrary strings negatively |
| **Out of valid domain** | Negative ID, out-of-range ID, oversized page | Reject in validation; never query source |
| **Valid yet non-existent** | Permitted lookup for ID 982; DB confirms no row | May cache **NotFound** with short TTL and proper scope |
| **Deleted** | ID previously existed, now deleted | Return 404/410 per contract; invalidate positive copy and negative-cache if appropriate |
| **Unauthorized access** | Tenant A requests tenant B's data | Return 403 or obfuscated 404 per security policy; **never treat shared NotFound as proof** |
| **Source timeout/500/503** | DB or upstream unresponsive | Transient error; never cache as “does not exist” |
| **Inconsistent source** | Read replica has not seen newly created object | Uncertain state; do not set long negative TTL from lagging replica |
| **Rate-limited** | Caller exceeded quota | Return 429/throttle; never cache response as missing resource |

**Rule:** negative caches should only store a negative state **authoritatively confirmed within the request's scope** with an explicit expiration. Never collapse `null`, 500 errors, missing permissions, and absence into one untyped sentinel.

### From "Does Not Exist" to "Not Visible"

A security-conscious API may intentionally return 404 to unauthorized callers to hide whether an object exists. That **does not permit** storing that response under a shared `productId`-only key: an authorized caller arriving later could be blocked by someone else's negative cache entry.

Enforce permissions on every request, or include **full trusted permission context** in negative cache keys if business rules justify caching that decision. For sensitive or immediately revocable permissions, it is generally safer **not to cache 403 decisions in shared form**.

## 4. Processing Pipeline: Filter First, Check Cache Second

~~~mermaid
flowchart TD
    A["Request with input parameters"] --> B{"Valid syntax and domain?"}
    B -->|No| C["400/422; do not query source"]
    B -->|Yes| D["Authenticate, authorize, normalize key"]
    D --> E{"Allowed to query this data?"}
    E -->|No| F["Deny per security policy"]
    E -->|Yes| G["Cache GET: Found / NotFound"]
    G --> H{"Valid cache outcome?"}
    H -->|Found| I["Return value within auth and freshness policy"]
    H -->|NotFound| J["Return confirmed negative while unexpired"]
    H -->|Miss| K["Limit source load + per-key single-flight"]
    K --> L["Read source with timeout"]
    L --> M{"Source outcome?"}
    M -->|Found| N["Cache Found; return value"]
    M -->|Confirmed NotFound| O["Cache NotFound short TTL; return 404"]
    M -->|Error/uncertain| P["Return contract error or fallback; do not negative-cache"]
~~~

This is a conceptual flow. **Validation** must run before generating unbounded keys or querying the DB; authentication/authorization must run before returning data or relying on cache. Exact ordering between authorization checks and filters depends on the API, yet **must never create an oracle leaking whether IDs exist**.

Instrument key paths with separate metrics: `invalid_request`, `negative_cache_hit`, `negative_cache_miss`, `authoritative_not_found`, `source_error`, and `source_read`. Watching overall cache hit rate alone does not reveal whether bad requests are being filtered properly.

## 5. Filtering Invalid Keys Before Touching the Cache

A strong filter rejects requests that **could never match a valid resource**, avoiding meaningless cache keys and unnecessary source checks.

### 5.1. Validate Type, Domain, and Parameter Size

Suppose an API defines product IDs as positive integers up to 18 digits; tenant comes from the verified token, and locale must be in a supported list:

~~~text
GET /products/abc                             -> invalid ID syntax; 400
GET /products/-12                             -> negative ID; 400
GET /products/99999999999999999999999999999   -> out of bounds; 400
GET /products/982?locale=vi                   -> valid parameters, proceed
GET /products/982?locale=xx-unknown           -> unsupported locale; 400/422
~~~

Base these rules on the **actual API contract** rather than arbitrarily rejecting large IDs that the data source still allows. A syntactically valid yet unallocated ID **is not a malformed key**: absence can be concluded only after the authoritative source or index confirms it.

### 5.2. Normalize Before Constructing Cache Keys

Query-equivalent strings should map to one canonical key when permitted by contract. Note that `locale=vi` and `locale=vi-VN` are **not automatically equivalent** if localized content differs; normalize according to actual semantics.

~~~text
product-card:v3:tenant:42:id:982:locale:vi:currency:VND
negative:v3:tenant:42:id:982:locale:vi:currency:VND
~~~

For lookups depending solely on tenant and ID, the negative key can be simpler; for lookups depending on permissions, locale, publish state, or version, include every dimension that **truly alters existence** in the key or avoid shared negative caching.

Exclude unbounded-cardinality fields like request ID, trace ID, current timestamp, or raw tokens from keys. If every request builds a unique key, negative caching cuts zero source QPS while hurting RAM, evictions, and log/metric cardinality.

### 5.3. Filter Using Authenticated Identity

If tenant in the URL can be spoofed, never treat it as proof of authorization. Authenticate the principal, resolve authorized tenants, and enforce access control on reads. In multi-tenant datasets, both positive values and negative sentinels must avoid cross-scope sharing.

For endpoints prone to ID probing, enforce path length/depth bounds, batch ID limits, filter combination limits, per-client rate limits, and anomaly monitoring. Avoid accidentally returning differing error messages or timing side channels that reveal whether sensitive records exist.

## 6. Designing Negative Caches: Sentinels, TTL, and Invalidation

### 6.1. Store Explicit States Instead of Overloading Null

A negative entry should carry unambiguous meaning:

~~~text
CacheLookupResult =
    Found(value, sourceRevision, fetchedAt)
  | NotFound(checkedAt, scope)
~~~

By distinguishing types, the application knows `NotFound` means **the source confirmed absence**, not “cache GET returned null.” A `null` from Redis `GET` may simply mean the cache key is absent; it **is not a DB query result proving missing data**.

Define rules for:

- **Positive TTL:** aligned with real value freshness budgets, e.g., 3 minutes for slow-changing descriptions.
- **Negative TTL:** typically shorter than positive TTL, e.g., 10–30 seconds, because an absent ID may soon be created. These figures are **examples**, not universal defaults.
- **Invalidation:** after creating an object, switching publish state, or changing permission scope, evict or obsolete related negative entries per consistency needs.
- **Capacity:** both positive and negative entries consume memory, metadata, and Redis commands. Enforce entry/byte caps, not just TTLs.
- **Source errors:** return exceptions/timeouts as errors rather than storing NotFound; never fold 403s into shared negative entries.

### 6.2. Why Can an Overly Long Negative TTL Cause Bugs?

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Negative cache
    participant D as Primary database
    R->>C: GET product:982
    C-->>R: Miss
    R->>D: SELECT id=982
    D-->>R: NotFound
    R->>C: SET NOT_FOUND, TTL 300s
    Note over D: Product 982 is CREATED and COMMITTED
    R->>C: GET product:982
    C-->>R: NOT_FOUND (still unexpired)
    Note over R: Returns 404 even though object exists
~~~

Here, stale negative state **hides a newly created object**. If the business tolerates at most 10 seconds of stale “not found,” a 300-second NotFound cache violates policy regardless of hit-rate gains.

Never measure negative TTL from when a bot sent a request and assume freshness is guaranteed. If the source was a lagging replica, the NotFound check was **already false** on the primary; negative TTL merely prolongs that divergence. Paths requiring read-after-create or read-your-writes may need primary reads, version/commit tokens, or bypassing negative cache.

### 6.3. Negative Entries Also Need Invalidation After CREATE

In a cache-aside flow:

~~~text
CREATE product 982 in DB -> COMMIT
    -> invalidate negative:tenant:42:id:982
    -> (if applicable) invalidate related projections/queries
~~~

If invalidation fails after DB commit, a **short negative TTL** caps degradation, or a transactional outbox committed alongside the source transaction recovers the intent. Even `DEL` after commit has a race: a reader that saw NotFound before CREATE can still write NotFound **after** deletion. Stopping that completely requires version/fencing or read-write coordination.

If an API can observe NotFound from multiple sources—primary DB, read replica, search index—define **which source is authoritative to confirm absence**. A search index behind on indexing must not be treated as immutable proof that an entity does not exist.

### 6.4. Do Not Use Negative Caching as an Authorization Mechanism

“Order not found” can mean non-existent, wrong tenant, or caller unauthorized. **Never store a shared NotFound across users** when an unauthorized lookup could make an authorized user see 404. Conversely, a wrongly scoped cached Found leaks data.

Run authorization checks before returning values or negative states that reveal sensitive facts. Depending on your threat model, either avoid negative caching protected resources or cache strictly within proven-safe scopes.

## 7. Java/Caffeine Example: Distinguishing Found and Missing

One way to avoid relying on null-caching semantics is defining an explicit result type:

~~~java
// LookupResult.java (Java 17+)
public sealed interface LookupResult
        permits LookupResult.Found, LookupResult.Missing {

    record Found(ProductCard value) implements LookupResult {}
    record Missing() implements LookupResult {}
}
~~~

Example using Caffeine `LoadingCache` to coalesce loads for the **same key within one JVM**, with a short illustrative TTL for both states:

~~~java
// CatalogLookup.java - illustrative
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.Optional;

public final class CatalogLookup {
    public record Key(long tenantId, long productId) {}

    private final ProductRepository repository;
    private final LoadingCache<Key, LookupResult> cache;

    public CatalogLookup(ProductRepository repository) {
        this.repository = repository;
        this.cache = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(15))
                .recordStats()
                .build(key -> loadFromPrimary(key));
    }

    private LookupResult loadFromPrimary(Key key) {
        // Repository: Optional.empty only when source truly confirms NotFound.
        Optional<ProductCard> found = repository.findFromPrimary(
                key.tenantId(), key.productId());
        return found.<LookupResult>map(LookupResult.Found::new)
                .orElseGet(LookupResult.Missing::new);
    }

    public LookupResult read(long tenantId, long productId) {
        if (tenantId <= 0 || productId <= 0) {
            throw new IllegalArgumentException("Invalid identifier");
        }
        // In production, tenant must come from authenticated context;
        // access permissions must still be checked on every read.
        return cache.get(new Key(tenantId, productId));
    }

    public void invalidateAfterCommit(long tenantId, long productId) {
        cache.invalidate(new Key(tenantId, productId));
    }
}
~~~

This illustrative code requires `ProductCard`, a real repository, and the Caffeine dependency. `ProductRepository.findFromPrimary` must distinguish **confirmed NotFound** from source errors by throwing exceptions or returning distinct result types; never catch every exception and turn it into `Optional.empty()`. `LoadingCache.get` coordinates same-key loads within the instance, yet across multiple JVMs loaders can still call the source concurrently.

**Intentional limitation of the example:** positive and negative share a 15-second TTL to keep the sentinel illustration concise. In real systems, positives usually have longer TTLs; use result-based expiry policies, two separate caches, or a wrapper controlling per-type TTLs. Verify provider capabilities to avoid a long default TTL keeping Missing entries alive too long.

If the repository returns mutable results holding personal data, never share instances across scopes. When creating an object, handle invalidation across **every Caffeine instance** or use appropriate versions/TTLs; `invalidateAfterCommit` here only clears the local JVM.

## 8. Redis: Storing Negative Sentinels Explicitly

In Redis, `GET` on a missing key returns nil/null on the client. **Redis nil does not mean source NotFound.** To cache negative results, store an explicitly typed value:

~~~redis
# Example sentinel with 15-second TTL for a valid, confirmed lookup.
SET negative:product:v3:tenant:42:id:982 "NOT_FOUND:v1" EX 15

# Next lookup checks sentinel:
GET negative:product:v3:tenant:42:id:982

# When CREATE succeeds in DB:
DEL negative:product:v3:tenant:42:id:982
~~~

This is an interactive illustration only. Production code must enforce authorization, determine exact source state, and manage keys by schema version. With JSON payloads, use fields like `{"kind":"NOT_FOUND","schemaVersion":1}` and safe serializers; never treat empty strings, decode errors, or Redis nil as NotFound.

### 8.1. Setting TTL Atomically in SET

~~~redis
SET negative:product:v3:tenant:42:id:982 "NOT_FOUND:v1" EX 15
TTL negative:product:v3:tenant:42:id:982
~~~

`EX 15` attaches the expiration atomically with the Redis write, preventing a gap between `SET` and `EXPIRE` that could leave an immortal sentinel. In Redis, a new `SET` without an expiration drops the old TTL; use `KEEPTTL` only when the contract genuinely calls for keeping the previous lifetime.

With versioned data and concurrent writers, blind `SET`s can still reintroduce old NotFound markers after a writer created the object and called `DEL`. Under strict freshness SLAs, add revision fencing/epochs or reliable current-version checks.

### 8.2. Two-Namespace Layout and Lookup Order

You can use two keys:

~~~text
positive:product:v3:tenant:42:id:982 -> serialized ProductCard
negative:product:v3:tenant:42:id:982 -> NOT_FOUND:v1
~~~

Advantage: separate positive/negative TTLs and clear metrics. Trade-off: handling **two-key consistency**: if both positive and negative exist due to a race, never return arbitrarily based on GET order. Good designs define precedence, version guards, and invalidation/refresh ordering; never assume two `DEL` calls form a DB transaction.

Another option stores **one typed envelope** under one key, e.g.:

~~~json
{
  "kind": "NOT_FOUND",
  "schemaVersion": 1,
  "checkedAt": "2026-12-05T02:00:00Z"
}
~~~

An envelope avoids dual-key conflicts for the same identity, though assigning distinct TTLs can be harder if the provider configures TTL per cache name. Weigh schema, serialization, memory overhead, and entry counts instead of treating sentinels as "free."

### 8.3. Redis Full Memory or Unavailability

Redis `maxmemory-policy` can evict sentinels **before TTL expiry**, forcing future requests back to the source. Under `noeviction`, writes needing memory can fail. Negative caching is an **optimization**: never assume every `SET` succeeds or every sentinel survives its full lifetime.

During a Redis outage, invalid-key requests can hammer the DB unless protected by validation and load limits. Therefore combine rate limiters, bulkheads/source concurrency limits, and intentional errors/fallbacks; never let a disconnected Redis cache take down the data source.

### 8.4. Short TTLs Are Not Enough Against Unbounded Fake Keys

Suppose an attacker sends 50,000 distinct IDs per second with a 15-second negative TTL. If every fake ID is cached, steady state holds roughly:

~~~text
50,000 unique IDs/second × 15 seconds = 750,000 negative entries
~~~

This estimate assumes single appearances per ID and ignores eviction, overhead, and retries. Real memory usage also depends on Redis metadata, key lengths, and admission policies. A spammed negative cache can **evict hot positive keys from RAM**, lowering positive hit rates and inflating source load.

The fix is **never caching arbitrary unknown keys unconditionally**: validate formats, cap per-tenant cardinality/rates, consider admitting only patterns likely to repeat, size capacity properly, and measure reuse. Against fully random attacker IDs, even short negative caching must be weighed against your threat model.

## 9. Spring Cache: Representing NotFound with Result Types

Spring Cache uses `@Cacheable` to read/load results by cache name. A common mistake is returning `Optional.empty()` or `null` and assuming every provider stores "non-existent" identically. Because Optional unwrapping, `null` handling, and `disableCachingNullValues` vary across providers, represent absence with an explicit typed value.

~~~java
// ProductLookupService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductLookupService {
    private final ProductRepository repository;

    public ProductLookupService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogLookupResults",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public LookupResult find(long tenantId, long productId) {
        // Caller must verify tenant/permissions before entering method.
        if (tenantId <= 0 || productId <= 0) {
            throw new IllegalArgumentException("Invalid identifier");
        }

        return repository.findFromPrimary(tenantId, productId)
                .<LookupResult>map(LookupResult.Found::new)
                .orElseGet(LookupResult.Missing::new);
    }
}
~~~

`LookupResult` is the sealed interface from the Java section above. This assumes the repository throws on source errors and returns `Optional.empty()` only on confirmed NotFound. With proxy-based caching, invoke via the Spring proxy; intra-bean self-invocation normally bypasses caching advice.

### 9.1. Configuring Short TTL for the Combined Lookup Result

Example `RedisCacheManager` configuration:

~~~java
// LookupCacheConfig.java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
@EnableCaching
public class LookupCacheConfig {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration lookup =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(15))
                        .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
                .withInitialCacheConfigurations(
                        Map.of("catalogLookupResults", lookup))
                .build();
    }
}
~~~

Here both positive and negative share a 15-second TTL. **This is an illustrative constraint, not a general recommended setting.** Spring Redis Cache needs key/value serializers compatible with `LookupResult`/DTO, safe key namespaces, schema versions, and secure connections. Polymorphic sealed types may require explicit serializer configuration; **never enable unrestricted polymorphic deserialization on untrusted inputs**.

If you want 5 minutes for positive and 15 seconds for negative, you can:

- Use **two cache names** with distinct TTLs and manage lookup/store explicitly in a service/cache API.
- Use a provider supporting value/result-based expiry policies when supported and verified.
- Store an envelope/metadata with hard expiry inside the value and validate validity on GET before serving, avoiding stale persistence in Redis due to mismatched TTLs.

Do not expect `@Cacheable` to automatically split positive and negative returns into two TTLs by return type alone. For custom logic, separating a service or calling `CacheManager` directly offers clearer control.

### 9.2. Coalescing Cache Misses with `sync=true` Is Not a Distributed Lock

`@Cacheable(sync=true)` requests per-key coordination from supporting cache providers, which can cut duplicate loads **within the provider's supported scope**. With in-JVM Caffeine, same-key loads can coalesce. With `RedisCacheManager`, **do not assume** multiple pods share a distributed lock: pods can still miss concurrently and query the DB.

For hot non-existent keys, local single-flight or `Cache.get(key, loader)` prevents 100 concurrent source calls on one pod. If cluster-wide coordination is needed, design and evaluate Redis leases, timeouts, owner tokens, stale writes, and Redis-failure fallbacks separately.

## 10. Bloom Filters: Cutting Queries for Definitely Absent IDs

Negative caching works well when **the same non-existent keys are queried repeatedly**. When traffic consists of millions of single-use random IDs, a pre-DB screening layer like a **Bloom filter** can help if the valid ID set can be built and maintained reliably.

A Bloom filter is a probabilistic structure answering “could this element belong to the set?”:

- If an element is **absent according to a complete, consistent Bloom filter**, you can conclude it **is not in the inserted set**.
- If the Bloom filter says **possibly present**, the element **may exist or be a false positive**; cache/source lookup is still required to confirm.
- For standard Bloom filters, there are **no false negatives for elements properly inserted and retained**, assuming no bad deletions/corruption and consistent hashing.
- However, a filter **not yet updated after CREATE**, missing elements from a rebuild, or running an old version can report “absent” for an ID **already in the DB**. This is a **system-level false negative** due to synchronization lag, not a contradiction of Bloom filter math.

### Flow Using a Bloom Filter as a Prefilter

~~~mermaid
flowchart TD
    A["Well-formed ID; permission scope checked"] --> B{"Bloom filter right version and trustworthy?"}
    B -->|No| C["Skip filter; proceed to cache/source"]
    B -->|Yes| D{"What does filter return?"}
    D -->|"Definitely absent"| E["Return NotFound if contract permits"]
    D -->|"Possibly present"| F["Check positive/negative cache"]
    F --> G{"Valid cache hit?"}
    G -->|Yes| H["Return typed result"]
    G -->|No| I["Query source; optional coalescing"]
    I --> J["Update cache from authoritative outcome"]
    C --> F
~~~

**Warning:** The “Definitely absent → NotFound” branch is safe only when the filter covers the full set of queryable objects, is synchronized with the source, and misses no newly created records. Without proof of those conditions, treat the Bloom filter as an **optimization hint**, not a source of truth.

### 10.1. Bloom Filters Do Not Replace Authorization

Never let unauthenticated callers submit IDs and receive distinct responses based on Bloom outcomes if that leaks resource existence. Bloom filters can be partitioned per tenant or namespace, yet read permissions and keys must still be enforced per request; a per-tenant filter does not prove a user may access every object in that tenant.

Never let a Bloom filter create **business false negatives** on paths requiring read-after-create or just-restored data. Under strict requirements, route to the primary or check appropriate revisions/tombstones instead of rejecting via an outdated filter.

### 10.2. Sizing and False-Positive Rate Trade-Offs

A Bloom filter uses a bit array and multiple hash functions to represent an ID set. With expected elements `n`, bits `m`, and hashes `k`, the idealized false-positive rate is approximately:

\[
p \approx (1-e^{-kn/m})^k
\]

Near-optimal hash count:

\[
k \approx \frac{m}{n}\ln 2
\]

For **1 million IDs** targeting roughly **1%** theoretical false positives, the bit array takes nearly **9.6 million bits**, about **1.2 MB decimal** (excluding metadata, replication, and implementation overhead), with roughly **7 hashes**. This is a theoretical calculation, not a Redis RAM measurement or production false-positive guarantee.

Adding IDs well beyond planned `n` without resizing/rebuilding drives up the false-positive rate. False positives do not cause false denials, yet let more requests slip through to cache/DB. Filter lookup, maintenance, bandwidth, and CPU costs must also be measured.

### 10.3. Deletions, Updates, and Rebuilds

Standard Bloom filters **do not support safe single-element deletion** by clearing bits to 0, because multiple IDs share bits. Bad deletions cause false negatives for other IDs. Alternatives like counting Bloom filters support deletion, yet require careful validation of counter accuracy, concurrency, and operations.

For DBs with frequent CREATE/DELETE:

1. **CREATE:** ensure new IDs enter the filter **before the filter is trusted to reject**, or use versioned rebuilds/temporary overlays.
2. **DELETE:** a filter still returning “possibly present” for a deleted ID is an **acceptable false positive** for screening; source/negative cache confirms absence.
3. **Rebuild:** build new filter versions from a versioned snapshot; capture mutations occurring during the build so post-snapshot IDs are never lost, then swap versions atomically.
4. **Unsynchronized/unverified filter:** bypass strict negative short-circuiting and check cache/source per policy, paired with rate limits.

This complexity pays off only when fake-ID traffic and DB lookup costs are high. For small ID lists that fit in an exact set/bitset, an exact filter is simpler to govern than a probabilistic Bloom filter.

## 11. Comparing Defense Layers Against Non-Existent Keys

| Technique | Based On | What It Detects | What It Cannot Do |
| --- | --- | --- | --- |
| **Input validation** | API contract: type, domain, length, filters | Definitely malformed/unacceptable parameters | Tell whether a syntactically valid ID exists in DB |
| **Exact ID set filter** | Full synchronized set/bitset of IDs | Membership in a known set | Stay accurate if updates lag or namespaces are missing |
| **Bloom filter** | Probabilistic structure over ID set | Screens out many non-members; “possibly present” still requires verification | Guarantee existence, handle delayed CREATEs automatically, or check auth |
| **Negative cache** | Source-confirmed NotFound per key/scope | Avoids repeated source queries for **the same negative key** | Help much for single-use random IDs, or auto-refresh on CREATE |
| **Single-flight** | Concurrent requests loading the same key | Coalesces simultaneous misses into one loader in scope | Block lookups across distinct keys or cache long-term |
| **Rate limit/quota/bulkhead** | Caller/source rate and concurrency | Prevents source overload | Confirm whether a resource exists |

These layers complement one another. Systems typically prioritize **validation and permissions**, then **semantic positive/negative caching**, combined with **single-flight** for hot keys and **rate limits/bulkheads** against floods. Add Bloom filters only with evidence of heavy invalid-ID volume and a safe membership pipeline.

## 12. Consistency Under CREATE, DELETE, and Concurrent Reads

### 12.1. CREATE Can Turn Cached NotFound Stale

Suppose:

~~~text
t0   Reader A SELECT id=982 → NotFound
t1   Writer B INSERT id=982 → DB COMMIT
t2   Writer B DEL negative:982 → OK
t3   Reader A SET negative:982 = NotFound, TTL 30s
t4   Reader C GET negative:982 → NotFound even though object exists
~~~

Even when **post-commit invalidation** succeeds, reader A can overwrite with stale absence after `DEL`. This is a **stale-write race**, identical to an old loader writing stale positive values. Single-flight merely reduces how many reader As exist; it does not stop A from publishing stale outcomes.

Depending on the contract:

- If up to 15 seconds of stale 404 is acceptable, short negative TTLs and monitoring may suffice **when the read source is also fresh enough**.
- If callers must see newly CREATED objects immediately (**read-your-writes**), bypass negative caching/read the authoritative source or use revision tokens.
- If stale 404s after commit are strictly forbidden for all requests, design **revision fences/epochs**, current-revision protocols, or source consistency guarantees; `DEL` alone is insufficient.
- With a Bloom filter, CREATE must update the filter/overlay or stop stale-epoch “definitely absent” branches from rejecting new IDs.

### 12.2. DELETE Can Turn Cached Found Stale

Conversely, if an object is deleted while the positive cache still holds a value, the API can keep returning `Found`. Thus invalidation must cover **both positive and negative entries** depending on the transition. Positive TTLs, post-commit events, and schema versions must be designed independently of negative TTLs.

For permissions/security state, never let an unexpired positive copy continue granting revoked access. Verify at the authoritative source or trusted permission version on decision paths.

### 12.3. Replica Lag and Slow Indexing

~~~text
10:00:00  DB primary COMMITs new product id=982
10:00:01  Read replica still lacks id=982
10:00:01  Replica lookup → NotFound
10:00:01  Redis SET NOT_FOUND TTL 60 seconds
10:00:03  Replica catches up and now has id=982
~~~

If loaders treat a lagging replica's NotFound as authoritative, negative caching extends inconsistency **nearly a full minute after the replica caught up**. Read-after-create paths should read the primary or verify commit watermarks; eventual display paths may tolerate bounded staleness.

## 13. Preventing Cache Stampedes on Negative Results Too

A non-existent hot key can also stampede: 500 requests ask for an uncached ID concurrently and all miss before the first stores the sentinel. Hence **negative caching** and **single-flight** complement each other.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant F as SingleFlight K
    participant D as Source
    participant C as Negative cache
    A->>C: GET K
    C-->>A: Miss
    B->>C: GET K
    C-->>B: Miss
    A->>F: Join K
    F-->>A: Leader
    B->>F: Join K
    F-->>B: Follower
    A->>D: SELECT K
    D-->>A: Authoritative NotFound
    A->>C: SET NOT_FOUND TTL 15s
    A->>F: Complete K
    F-->>B: Same NotFound result
    Note over A,B: Single source read in this flight
~~~

**Per-key single-flight** has scope limits: Caffeine loading APIs coordinate within one JVM; multiple instances sharing Redis do not automatically share a cluster-wide in-flight Future. Distributed leases cut duplicate loaders in some cases, yet require timeouts, token-safe unlocks, fencing, and leader-crash handling.

If every request queries a **different key**, single-flight cannot coalesce them; rely on input validation, appropriate Bloom filters, key-cardinality limits, per-tenant rate limits, concurrency caps, and circuit breakers to protect the source.

Negative caches can also expire together if batches of sentinels are written together. **TTL jitter** smooths synchronized expirations across *many keys*, though it does not replace single-flight when multiple callers hit the same key.

## 14. Measuring Negative Caching and Key-Filtering Effectiveness

The goal is not merely raising cache hit rates; prove **reduced source queries for valueless requests** without trading away accuracy via false NotFounds, blocked new resources, RAM exhaustion, or data leaks.

| Measurement Group | Metrics | Meaning |
| --- | --- | --- |
| Input | Invalid format counts, out-of-range counts, rejected batch/filter counts | Load stopped before cache/DB |
| Permissions | Denied requests by endpoint/permission class (no IDs exposed) | Separates security denials from source NotFound |
| Cache | Positive hits, negative hits, positive misses, negative misses by group | Evaluates reusability of each outcome |
| Source | Authoritative NotFound rate, found rate, source reads, DB QPS/CPU/pool | How much repeat negative load still hits the source? |
| Errors | Timeouts, 5xx, cache decode errors, Redis failures, fallbacks | Avoids silently turning errors into NotFound |
| Capacity | Negative entry counts, TTL distributions, evictions, used bytes, key cardinality | Are negative entries evicting hot positive keys? |
| Correctness | Stale NotFound after CREATE, false denies, negative invalidation lag | Are negative caches hiding new objects past limits? |
| Bloom filter | Query count, definite-absent count, maybe-present count, measured FPP, update lag, filter version | Is the filter valuable, complete, and synchronized? |
| Concurrency | Duplicate source loads/key, follower waits, in-flight counts, rate-limit rejects | Are miss coalescing and load caps effective? |
| User experience | p50/p95/p99 latency, 404 rate by cause, SLA breaches | Backend wins must not break UX |

### 14.1. Ratios with Explicit Denominators

~~~text
negative_reuse_ratio =
    negative_cache_hits /
    (negative_cache_hits + authoritative_not_found_loads)

fraction_rejected_before_source =
    requests_rejected_by_validation_or_safe_filter /
    all_lookup_requests

source_qps_reduction =
    1 - source_reads_after / source_reads_before
    # Compare only across equivalent workloads.
~~~

These are **approximate indicators**: requests may traverse Caffeine L1, Redis L2, Bloom filters, or single-flight. Keep denominators within the same cohort and avoid double-counting. A Bloom “definitely absent” counts as a safe rejection only when completeness and freshness hold.

### 14.2. HTTP 404 Rate Alone Cannot Explain Root Causes

HTTP 404s can come from bad routing, resource-hiding policies, authoritative absence, or negative cache hits. A rising 404 rate neither proves the DB is safe nor that the API is answering correctly.

Dashboards should reveal pre-source rejections, source reads for missing IDs, negative reuse ratios, consumed RAM, instances where the **source already has the object yet the API returned NotFound** (via controlled probes/traces), and p99/DB QPS under cold caches or floods.

If negative entry counts climb without lowering source QPS, bots using **non-repeating keys** are likely polluting the cache. Lowering admission, tightening rate limits, or filtering inputs helps more than lengthening TTLs.

### 14.3. Securing Metrics and Logs

Never put full IDs, tokens, emails, phone numbers, sensitive query strings, or high-cardinality tenant IDs into metric labels. Favor cache name, outcome type, endpoint, and key-length buckets; inspect specific IDs through sampled, access-controlled traces. Negative sentinels need neither personal data nor detailed security reasons.

## 15. Testing Source Protection and Correctness

| Test Case | Setup | Expectation |
| --- | --- | --- |
| Malformed/oversized | Send letters, negative numbers, huge strings | Rejected before DB with no negative key created |
| Authoritative NotFound | Repeat valid ID absent on primary | Loads source once; subsequent calls hit sentinel within TTL |
| Non-repeating ID flood | Burst many random IDs | Rate limits, bounded source QPS, and bounded negative entries |
| CREATE after NotFound | Cache negative, COMMIT CREATE, then GET | Never serves stale 404 past freshness budget |
| Concurrent CREATE/lookup | Reader sees NotFound; writer COMMITs + DELs; reader SETs | Stale-write race detected and prevented |
| DELETE while positive live | Cache Found, then DELETE | Never serves Found against contract |
| DB error or timeout | Inject fault in repository | Never caches NotFound on transient errors |
| Read replica lag | Primary COMMITted CREATE, replica lags | Never negative-caches from replica violating freshness SLO |
| Wrong auth or tenant | Caller A denied, B permitted | Never lets shared NotFound block B |
| 100 concurrent same-key calls | Hold loader with barrier | Proper coalescing and all followers released |
| Bloom false positive | Filter says maybe present; DB lacks ID | Still queries source; never treats Bloom as Found |
| Stale Bloom after CREATE | Filter lacks newly committed ID | Never returns false negative; falls back/syncs |
| Pre-TTL eviction | Force low Redis memory in test | Misses safely without semantic errors; source stays protected |
| Invalidation event failure | Stop consumer, CREATE then GET | TTL/retry bounds staleness per contract |
| Redis/Caffeine restart | Cold cache, load rises | No retry storms or exhausted DB pool |

### Reproducing Races with Barriers Instead of Sleep

~~~text
Reader A: GET cache -> miss
Reader A: DB SELECT -> NotFound
            [wait at barrier before SET]
Writer B: INSERT -> DB COMMIT
Writer B: DEL negative key -> OK
            [release Reader A]
Reader A: SET NotFound with TTL
Reader C: GET -> inspect result
~~~

Sequential tests miss this bug entirely. Under contracts forbidding NotFound after commit, reader C must not see the stale negative value. Under bounded-stale contracts, measure divergence even when events or replicas lag.

Test three separate traffic profiles: **heavily repeated negative IDs**, **unique negative IDs**, and **hot positive IDs interleaved with CREATE/DELETE**. Compare baselines against validation, negative caching, single-flight, and Bloom filters where appropriate. Measure source QPS, p95/p99, false denies, memory, positive evictions, and convergence time in controlled environments—never flood customer production data.

## 16. Practice Scenarios

### A. API Scanned with Random IDs

A bot sends 30,000 distinct IDs/second. All are syntactically valid yet mostly non-existent.

**Analysis:** Negative caching yields low payoff because keys do not repeat and consumes RAM. Enforce quotas/rate limits, batch limits, and concurrency caps. If a reliable ID set is maintained, a Bloom filter screens out useless lookups—without letting stale filters reject new objects. Apply protection at both gateway **and** service/source layers without replacing auth checks.

### B. Thousands of Requests Querying an Unpublished Product

A product URL leaks before publication time. Thousands of requests/second query a key not yet in the public catalog.

**Analysis:** Short-TTL negative caching and single-flight curb load well. However, “exists in DB but unpublished” must follow visibility policies rather than being treated identically to DB NotFound. Once publication commits, invalidate negative entries and related projections; if instant visibility is needed, use revisions/primary reads.

### C. Malformed Keys Cached Unboundedly

A developer caches NotFound for every `/products/abc-<random>` string. Bots generate millions of strings; Redis evicts hot product cards.

**Analysis:** Malformed inputs must be rejected **before** creating cache keys or hitting the DB. Bound input lengths, parameter domains, cardinality, TTLs, and RAM budgets; watch `evicted_keys`, key lengths, positive hit rates, and source QPS.

### D. Newly Created Order Still Returns 404 on GET

A client creates an order successfully and immediately GETs by ID; Redis still holds a 60-second NotFound cached prior to CREATE.

**Analysis:** If the API promises read-your-writes, this violates contract. Return the committed DTO directly, route reads to primary/bypass negative caching via operation tokens, or enforce invalidation/version fences. Shrinking TTL alone cannot guarantee immediacy against races or replica lag.

### E. Bloom Filter Rebuilt Hourly

A filter is built from a 10:00 DB snapshot. A product is CREATED at 10:01, yet requests until 11:00 get blocked by the “definitely absent” branch.

**Analysis:** The filter is structurally intact yet missing new elements. Never treat it as proof of absence when the source mutates continuously without synchronization. Add update-on-create/overlays, versioned delta rebuilds, or source fallbacks when freshness is unverified.

### F. Caching 403 as NotFound Keyed by userId

One unauthorized account queries ID 982 and gets 404 per resource-hiding policy. The service caches NotFound without proper scope or under `userId` wrongly. Authorized users later get 404 too.

**Analysis:** Wrong semantics and wrong scope. Never cache deny responses as shared NotFound; separate permission decisions from existence, prevent ID enumeration, and check permissions for every caller.

## 17. Implementation Checklist

- [ ] Distinguished **invalid input**, **authoritative NotFound**, **unauthorized**, **source errors**, and **lagging replicas**.
- [ ] Validated types, domains, lengths, and batch/filter limits **before creating cache keys or querying DB**.
- [ ] Enforced authentication and authorization on every request; negative caches neither leak IDs nor cross tenants.
- [ ] Cache values use typed `Found/NotFound` or explicit sentinels; never confuse Redis nil with source absence.
- [ ] Chose negative TTLs based on acceptable **stale 404s after CREATE**, not solely hit rates.
- [ ] Invalidated negative entries after CREATE/publish and positive entries after DELETE; handled post-invalidation reader races.
- [ ] Ensured read-after-create/read-your-writes paths never violate contracts due to negative entries or replica lag.
- [ ] Bounded entry counts/bytes and admission; avoided storing non-reusable fake keys unconditionally.
- [ ] When using Bloom filters, verified covered sets, false-positive rates, CREATE updates, and safe versioned rebuilds.
- [ ] Ensured Bloom filters never replace authorization or reject new records due to sync lag.
- [ ] Added per-key single-flight/coalescing for concurrent misses; understood single-JVM vs. cluster scope.
- [ ] Added quotas, rate limits, bulkheads, and controlled errors/fallbacks for Redis or DB outages.
- [ ] Instrumented metrics separating positive/negative hits, authoritative NotFounds, invalid inputs, source QPS, RAM/evictions, and stale NotFounds.
- [ ] Tested DB 500s, Bloom false positives, lost invalidations, multi-tenancy, concurrent CREATEs, and cold starts.
- [ ] Prepared tuning and rollback plans if misses, errors, or staleness exceed budgets.

**Key Takeaway:** **Invalid key filtering** stops definitely bad requests from reaching the source; **negative caching** avoids repeating source-confirmed absence lookups; **Bloom filters** screen out many non-member IDs when completeness and synchronization are trustworthy. All three must work alongside authorization, TTL/invalidation, single-flight, and load limits. Effective stampede protection lowers DB QPS while **never turning source outages, missing permissions, or newly created records into false “does not exist” responses**.
