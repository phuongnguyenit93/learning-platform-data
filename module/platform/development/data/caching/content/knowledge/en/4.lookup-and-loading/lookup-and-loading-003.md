# Sequence of Cache Lookup, Source Loading, and Result Storage

> **Module:** DATA_CACHING · **Chapter:** Lookup and Loading
>
> A cached read path must follow the right order: **determine scope and key → look up cache → validate hit → on miss load source → decide whether to store result with appropriate TTL/limits → return data**. This seemingly simple sequence determines whether the cache genuinely reduces latency and source load while still protecting correctness, freshness, and capacity. This lesson applies to local Caffeine caches, distributed Redis caches, and the Spring Cache integration layer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain each step of **cache-aside / lazy loading**, distinguishing cache hits, misses, and invalid cached data.
2. Choose where to place permission authorization, parameter normalization, key generation, deserialization, source reading, and cache writes so wrong data is never returned.
3. Design time-to-live (TTL), capacity limits (eviction), invalidation, and policies for not-found results and transient errors.
4. Analyze concurrency contention among multiple misses or between a miss and a data update operation.
5. Apply the loading flow with Redis/Spring Cache/Caffeine and measure hit rate, latency, source load, and freshness to verify effectiveness.

## 2. Cache-Aside: The Standard Read Sequence

**Cache-aside** (also called *lazy loading* in this context) is a strategy where the application manages cache reads itself and fetches data from the source only when the cache cannot provide a valid result. The authoritative data source remains the place that defines accurate data.

```mermaid
flowchart TD
    A["Receive read request"] --> B["Authorize permissions; normalize input; build cache key"]
    B --> C["GET from cache"]
    C --> D{"Cache has valid result?"}
    D -->|"Valid hit"| E["Return result per freshness policy"]
    D -->|"Miss, decode error, or invalid data"| F["Load from authoritative source"]
    F --> G{"What result type does source return?"}
    G -->|"Success data"| H["Build snapshot/DTO; determine TTL"]
    H --> I["SET cache with bounded lifetime"]
    I --> J["Return newly loaded data"]
    G -->|"Not found"| K["Do not cache or short-TTL sentinel per policy"]
    K --> L["Return semantically accurate not-found"]
    G -->|"Transient error"| M["Apply error/fallback policy"]
```

### Step 1 — Authorize, Normalize the Request, and Determine the Key

Before deciding to use a cached copy, the application must know *who is allowed to read what* and what the request actually means.

- Check permissions per system design. For user-, tenant-, or policy-dependent data, never skip authorization merely because of a cache hit.
- Apply the same normalization rules to both the **key** and the **source query**: default values, locale, timezone, sort order, pagination, and filters.
- The key must contain enough identity and context that change the result, e.g., `catalog:product:v2:tenant:42:id:982:locale:vi`.
- Do not include random request IDs or the current timestamp in the key if they do not belong to data semantics; doing so creates a new entry on almost every request.

A proper key is a prerequisite for safely using a hit. **Setting a short TTL does not fix a key missing tenant or permission scope.**

### Step 2 — Look Up the Cache

The application invokes `get(key)`. Possible outcomes:

| Situation | Meaning | Next Action |
| --- | --- | --- |
| Valid value present and still usable per contract | **Cache hit** | Return result; still enforce required access controls |
| Key missing / expired / evicted | **Cache miss** | Read source |
| Bytes present but decode fails, wrong schema version, scope mismatch | **Unusable hit** | Record metric, discard broken value, treat as miss or apply error policy |
| Cache timeout or connection failure | **Cache infrastructure error** | Decide whether to read source directly, return error, or use fallback; never blindly treat every error as a harmless miss |

With Redis, a network GET still consumes a round trip and resources; with Caffeine, lookup is normally in-JVM memory access. Both are beneficial only when values are reused enough and hit cost is lower than or significantly offloads the source.

### Step 3 — On Hit, Verify Usability Conditions Before Returning

A hit does not automatically imply a safe result:

- The value must match the schema/serializer version; keys and values can be versioned separately.
- If data depends on permissions, the permission scope must be valid **at return time** or satisfy the defined revocation policy.
- Cache TTL alone does not prove the data is as fresh as the business requires. If the source changed without invalidating the cache, the snapshot can be stale.
- Never return internal mutable objects that callers could mutate and thereby corrupt the shared cache entry, especially in in-process caches.

Once all conditions pass, return immediately without calling the source. That is the benefit of a **useful hit**.

### Step 4 — On Miss, Load the Authoritative Source

Fetch data using the exact parameters corresponding to the key. Prefer optimized queries and a small DTO/projection tailored to the read requirement. For example, displaying a product card needs only ID, name, image, and reference price, not the full entity graph with ORM relations.

Do not lump every non-success situation into "not found":

- **Exists and readable:** build a snapshot to return and potentially store.
- **Does not exist:** return 404 or a strongly typed not-found result; may negative-cache within a defined scope.
- **Unauthorized:** return an access-denied response per policy; do not reuse results across users/tenants.
- **Source timeout, 5xx, or unavailable:** handle as a transient error; do not mistakenly store as "does not exist".

If the source serves data via a replica with replication lag, populating the cache from the replica **does not guarantee** the snapshot is the latest data. For workflows requiring tight consistency, choose an appropriate read source and synchronization mechanism.

### Step 5 — Normalize the Value, Decide Whether to Store, and Choose TTL

Not every loaded result should be cached. Before writing, check:

1. **Will it be reused?** If every query has unique parameters, skip caching.
2. **How long is stale data acceptable?** TTL should derive from the business contract and invalidation plan.
3. **Can it be stored safely?** Avoid holding unnecessary sensitive data; ensure proper scope and serializer.
4. **Is the value reasonably sized?** Bound object size, element counts, key counts, and eviction.
5. **Do success, not-found, and error results differ?** They need separate policies.

For instance, for rarely changing product descriptions, a 120-second TTL can be an *experimental hypothesis* if the business allows it. For rapidly changing source data, that TTL may be too long; for very stable public data, it may be too short and cause constant misses.

### Step 6 — Write to Cache and Return Result

Simple flow:

```text
result = cache.get(key)
if result is valid:
    return result

fresh = source.load(request)
if fresh is a cacheable success:
    cache.set(key, serialize(fresh), ttl)
return fresh
```

With Redis, prefer **writing value and TTL in a single atomic operation** such as `SET key value EX seconds` or a client `set(key, value, duration)`. Writing first and setting TTL in a separate command risks leaving a key without its intended expiration if a failure occurs between the two commands.

For non-mandatory caches, if writing to the cache fails after a successful source read, the application can usually still return the source data; record cache errors and protect the source when misses rise. However, do not routinely apply that fallback where the cache is a mandatory component of a consistency contract or another capability.

## 3. How Does a Query Flow Through the Cache?

Suppose a service looks up public product details by tenant with:

```text
Request: tenant=42, productId=982
Key:     catalog:product:v2:tenant:42:id:982
TTL:     120 seconds (assumed business-approved)
```

| Time | State | What Does the Application Do? | Source Load |
| --- | --- | --- | --- |
| t=0 | Cache empty | GET miss → read DB → build DTO → SET with TTL → return | 1 read |
| t=10 s | Key unexpired | GET hit → return DTO | 0 reads |
| t=80 s | Key unexpired | GET hit → return DTO | 0 reads |
| t=121 s | Key expired if unrefreshed | GET miss → read DB → SET new TTL → return | 1 read |

The **hit rate** across these four illustrative requests is 2/4 = 50%. Hit rate is not the fraction of fast requests: it also depends on hit latency, value size, network, and deserialization overhead. Under heavy load, also measure p95/p99, not just averages.

An approximate latency model:

```text
h       = valid hits / cache lookups
L_hit   = request latency on hit path
L_miss  = request latency on miss path (includes source read, possibly cache write)

E[L] ≈ h × L_hit + (1 - h) × L_miss
```

If hits take 2 ms, misses take 45 ms, and the hit rate is 80%, the ideal average is ≈ 10.6 ms. This is an arithmetic example, excluding errors, concurrency, and traffic distribution shifts. With 20% of requests taking the slow miss path, p95 can still lie close to the miss path.

## 4. Caffeine: In-Memory Loading Path of a Single Instance

When the cache sits inside the JVM, Caffeine fits small-to-medium datasets needing fast reads where each instance can hold its own copy.

```java
// Java 17+ example; ProductCard and ProductRepository are business types.
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductCardLookup {
    private final ProductRepository repository;
    private final Cache<String, ProductCard> cache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofMinutes(2))
                    .recordStats()
                    .build();

    public ProductCardLookup(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductCard get(String tenantId, long productId) {
        // tenantId must be obtained/verified via an authenticated context.
        String key = tenantId + ":" + productId;
        return cache.get(key, ignored ->
                repository.loadCard(tenantId, productId));
    }
}
```

Key observations:

- Caffeine's `cache.get(key, mappingFunction)` loads the value when absent and coordinates computation for the same key per the API contract, reducing duplicate loads **within the same cache instance**. If the loader returns `null`, Caffeine does not store it; handle not-found separately.
- TTL and `maximumSize` reduce the risk of holding stale data too long or consuming unbounded memory; example numbers must be measured and tuned to production.
- Different JVMs have separate caches. Multiple instances missing concurrently can still query the source simultaneously. One instance's `cache.invalidate(key)` does not automatically invalidate copies on other instances.
- Concatenating `tenantId + ":" + productId` in the example works only if components are strictly formatted; general systems should use an unambiguous key encoder.
- Use an immutable `ProductCard`; if mutable values are shared across threads, callers can inadvertently mutate the cached copy.

Caffeine usually avoids per-hit serialization/deserialization overhead, but the cache resides on the heap, so monitor memory, allocation, and GC. After a restart, the cache is empty and initial requests hit the source.

## 5. Redis: Application Directly Manages the GET → Source → SET Path

Redis fits when multiple instances want to share a single cache over the network. With straightforward cache-aside, each instance follows the same sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant R as Redis
    participant D as Database
    C->>A: GET /products/982
    A->>A: Check permissions + build key
    A->>R: GET key
    alt Valid hit
        R-->>A: JSON/bytes
        A-->>C: DTO
    else Miss
        R-->>A: nil
        A->>D: Read data by tenant and ID
        D-->>A: Snapshot
        A->>R: SET key snapshot EX ttl
        A-->>C: Newly read DTO
    end
```

Java/Spring example using a Redis String holding JSON; code is split into two files by class name:

```java
// ProductCard.java
public record ProductCard(
        int schemaVersion,
        String tenantId,
        long productId,
        String title,
        long updatedAtEpochMillis
) {}
```

```java
// ProductCardService.java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCardService {
    private static final Duration TTL = Duration.ofSeconds(120);
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final ProductRepository repository;

    public ProductCardService(StringRedisTemplate redis,
                              ObjectMapper mapper,
                              ProductRepository repository) {
        this.redis = redis;
        this.mapper = mapper;
        this.repository = repository;
    }

    public ProductCard get(String tenantId, long productId)
            throws JsonProcessingException {
        // Caller must already be authenticated and authorized.
        String key = "catalog:product:v2:tenant:" + tenantId
                + ":id:" + productId;

        String json = redis.opsForValue().get(key);
        if (json != null) {
            try {
                ProductCard cached = mapper.readValue(json, ProductCard.class);
                if (cached.schemaVersion() == 2
                        && cached.tenantId().equals(tenantId)
                        && cached.productId() == productId) {
                    return cached;
                }
            } catch (JsonProcessingException malformedValue) {
                // Record cache_decode_error metric; treat corrupted data as miss.
            }
        }

        // Assumes not found throws ProductNotFoundException.
        ProductCard fresh = repository.loadCard(tenantId, productId);
        if (fresh.schemaVersion() != 2
                || !fresh.tenantId().equals(tenantId)
                || fresh.productId() != productId) {
            throw new IllegalStateException("Unexpected source projection");
        }

        // Write value and TTL in one atomic Redis operation.
        redis.opsForValue().set(key, mapper.writeValueAsString(fresh), TTL);
        return fresh;
    }
}
```

This is a **happy-path** example, assuming the application's `ProductRepository` is defined, `loadCard` returns a valid result or throws not-found, and `tenantId` is obtained/validated from an authenticated context. Production code must also address:

- **Redis error handling:** Connection/timeout failures are not JSON errors; configure appropriate timeouts, metrics, and tested fallback policies.
- **Schema:** Check versions and scopes, adding handling for old payloads during new rollouts. Never automatically deserialize arbitrary types from untrusted data.
- **Concurrency:** The snippet does not prevent multiple requests from missing the same key concurrently; under high load, add request coalescing/single-flight or suitable coordination.
- **Invalidation:** After successful source updates, invalidate related keys; TTL alone is insufficient if freshness requirements are shorter than the TTL.
- **Key encoding:** `tenantId` in the example must be constrained or encoded to avoid delimiter collisions and prevent exposing sensitive information.
- **Storing results:** Cache write failures must not discard a successfully read source response when the cache is merely an optional optimization. Separate that policy clearly from the illustrative flow.

Redis shares a key across instances, yet it does not guarantee the cache and database always hold the same revision. Nor does it create a synchronization lock whenever a key misses.

## 6. Spring Cache: Loading Flow Wrapped in @Cacheable

With Spring Cache, a service can let the abstraction manage lookup and cache writes:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard get(String tenantId, long productId) {
        // Runs only when the cache cannot return a result per provider mechanics.
        return repository.loadCard(tenantId, productId);
    }
}
```

You must enable `@EnableCaching`, configure an appropriate `CacheManager`, and ensure calls pass through the **Spring proxy**. Calling a `@Cacheable` method from another method inside the same bean typically bypasses the proxy, so the annotation may not apply. Assume tenant/permissions are enforced at the proper boundary rather than trusting an unverified client-supplied tenant ID.

**The Spring-managed flow** is typically: build key → query cache provider → if hit return value → if miss call source method → write value per policy → return. TTL, size limits, and serialization are normally configured on the provider/cache manager, **not automatically generated just by adding `@Cacheable`**.

`sync = true` asks the cache provider to support synchronizing concurrent load calls for the same key. With Caffeine, it can reduce duplicate loads for the same key **within one instance**. Do not infer that it provides cluster-wide single-flight when each instance keeps its own cache, or automatically creates a distributed Redis lock across processes. Behavior and limits of `sync` vary by cache implementation.

When results vary by permissions, language, or version, include the right parameters in the key or avoid reusing incompatible cached copies. A default SpEL expression based solely on two parameters does not automatically understand security policies.

## 7. Concurrent Cache Misses: Cache Stampede

Suppose a "hot" product receives 5,000 requests/s. Right when the key expires, hundreds of requests arrive before the first load completes:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant X as Cache
    participant D as Source
    par Nearly simultaneous
        A->>X: GET K
        X-->>A: miss
    and
        B->>X: GET K
        X-->>B: miss
    and
        C->>X: GET K
        X-->>C: miss
    end
    A->>D: load(K)
    B->>D: load(K)
    C->>D: load(K)
    Note over D: Same key, repeated source loads
```

A **cache stampede** occurs when multiple misses simultaneously recompute the same result. The consequence is source load spikes and rising latency, especially when batches of keys share identical TTLs and expire together.

Mitigations:

| Mitigation | Mechanism | Limitation to Remember |
| --- | --- | --- |
| **Single-flight / coalescing** | For the same key, only one caller loads; others wait for result | Usually per-process unless distributed coordination exists |
| **Refresh ahead** | Refreshes hot keys before expiration | Adds background load cost; needs caps and cancellation when no longer accessed |
| **TTL jitter** | Adds small variation to TTL so keys do not expire in lockstep | Does not prevent many requests from missing **one** hot key together |
| **Stale-while-revalidate** | Temporarily serves stale copy then refreshes | Use only when business accepts stale data; must bound stale window |
| **Distributed lock/lease** | Coordinates loading the same key across instances | Needs lease TTL, timeouts, crash handling, lock ownership validation, and re-check after lock acquisition |
| **Selective warmup** | Preloads truly hot keys after restart/deploy | Consumes source load; can cause load spikes if warming everything |

With distributed Redis locks, the standard coordination pattern is **double-check**: try reading → miss → request load ownership for key → **re-read cache after acquiring ownership** → read source only if still missed → write snapshot → release lease safely. Never delete another instance's lease if your own expired and was reassigned; use unique ownership tokens and atomic check-and-delete operations. When failing to acquire ownership, callers can wait briefly with bounded retries or use an approved fallback.

Never apply "serve stale data" to payment confirmations, access permissions requiring immediate revocation, or decisions relying on current live state.

## 8. Concurrent Source Reads and Source Updates: Stale Write Race

Even when the application deletes the cache after updating, a request **that already read an old value** can write it back into the cache:

```mermaid
sequenceDiagram
    participant R as Reader (miss)
    participant D as Database
    participant W as Writer
    participant C as Cache
    R->>C: GET key
    C-->>R: miss
    R->>D: SELECT
    D-->>R: version 1
    W->>D: UPDATE version 2 (commit)
    W->>C: DEL key
    Note over C: Key deleted
    R->>C: SET key = version 1, TTL
    Note over C: Old version just got reloaded
```

This timeline proves that **"write source then DEL key" is necessary in many cache-aside designs but does not eliminate every race**. Several options exist depending on consistency needs:

1. **Bound staleness duration with TTL:** Simple, suitable for display data that tolerates staleness up to a clear maximum.
2. **Revision/epoch in cache identity:** Key includes data version, e.g., `product:982:rev:17`, when readers obtain the current revision from a trustworthy source; `rev:16` is not used for a newer revision. Reading the trusted revision has its own costs and races to analyze.
3. **Pre-write version check or conditional write:** Use source version and atomic compare-and-update in the cache where appropriate; prevent lower-version snapshots from overwriting higher versions. Separate check and write steps do not prevent races.
4. **Read/write coordination or synchronized invalidation events:** Applied per key/dataset, handling retries and reordering; more complex than basic cache-aside.
5. **Read from source at critical decision points:** Do not rely on cache when transactional consistency is needed, such as deducting balances or reserving the last unit of stock.

No single TTL/invalidation policy fits every data type. Before choosing, establish **"how stale is allowed"** for each business action and the consequences of serving an older version.

## 9. When Should Results Be Written to the Cache?

| Source Result | Write to Cache? | Rationale and Guidance |
| --- | --- | --- |
| Valid data, accessed repeatedly, meets freshness rules | **Usually yes** | Small snapshot, right key, clear TTL/eviction, invalidation when needed |
| Non-existent object (definitive 404 semantics) | **Possibly**, short TTL | Negative caching to prevent repeated misses; must handle newly created objects |
| Caller lacks permission (403) | **Do not cache shared per object** | Do not mix with 404; permissions can change quickly and require isolation |
| Timeout, DB connection error, HTTP 5xx | **Not by default** | Avoid preserving transient failures or mistaking errors for "does not exist" |
| Very large payload, requested only once | **Consider skipping** | Value can bloat cache and evict useful entries |
| Data tied to an open/uncommitted transaction | **Avoid caching uncommitted state** | Another request might read invalid state |
| Data must be strictly fresh at decision time | **Do not use cache as decision source** | Must read/write authoritative source with proper concurrency guarantees |

### Illustrative Negative Caching

Avoid using `null` carelessly because libraries distinguish "absent key" from "null value" differently. You can define a typed result:

```text
CacheValue =
    Found(ProductCardSnapshot)
  | NotFound(observedAt, expiresAt)
```

`NotFound` needs a short TTL, such as a few seconds **if** business-appropriate, and must be invalidated when the object is created. Never cache 403 as NotFound in a public namespace; this policy must not create an oracle for probing the existence of sensitive objects.

## 10. What to Do When Cache Reads Fail?

Systems encounter Redis timeouts, cache cold starts, decode errors, or full caches. Treat them as normal read-path cases requiring design:

- **Cache unavailable:** If the cache is an acceleration tier and the source can handle the load, fall back to the source with appropriate timeouts, concurrency limits, or circuit breakers. Do not let thousands of concurrent requests overwhelm the DB.
- **Decode error / schema mismatch:** Record metrics by cache name and error type; treat as a miss or delete the corrupted key per policy, avoiding infinite retry loops on hot keys.
- **SET fails after successful source read:** Loaded data can usually still be returned if contract-compliant; log the write failure and avoid unbounded retries on the synchronous path.
- **Source also fails:** Return an error accurately or use a stale snapshot **only if** the business allows it, with bounded staleness and status marking for callers when needed.
- **Early cache eviction:** This is a valid miss; monitor evictions and memory to spot undersized caches or oversized values.

**Do not accidentally turn the cache into a hard single point of failure.** Testing behavior when the cache is empty, disconnected, and when the source is slow reveals whether fallbacks are genuinely safe.

## 11. TTL, Eviction, and Invalidation in the Loading Flow

These three mechanisms serve distinct roles:

| Mechanism | When Does It Happen? | Impact on Next Read |
| --- | --- | --- |
| **TTL expiration** | After configured lifetime elapses | Cache miss or reload per policy |
| **Eviction** | Memory/capacity limit reached or per replacement algorithm | Key removed before TTL; next read may miss |
| **Invalidation** | Source updated, version changed, or explicit deletion | Stale copy not used after successful deletion within invalidated cache scope |

**TTL is usually set on write**, though read-time TTL renewal rules differ between policies like expire-after-access versus expire-after-write. For data needing bounded snapshot age, be careful with extending lifetime on every hit: a hot key could live far too long past when the source was actually read.

When multiple caches sit on the read path, e.g., Caffeine (L1) → Redis (L2) → DB, the loading chain is typically:

```text
GET L1
  ├─ hit → return
  └─ miss → GET L2
       ├─ hit → populate L1 per policy → return
       └─ miss → GET DB → SET L2 → SET L1 → return
```

You must define per-tier TTLs and how invalidation reaches every instance/L1. If L1 TTL exceeds the allowed lifetime of the Redis/L2 entry, queries can keep serving stale copies from L1 even after L2 is updated. Do not blindly treat L2 as an "absolute source of truth" when it is also a cache.

## 12. Measuring End-to-End Read-Path Effectiveness

Simply counting hits is not enough. Measure both how many resources the cache saves **and** whether data remains sufficiently fresh and accurate.

| Measurement Group | Metrics | Analysis |
| --- | --- | --- |
| Traffic | Requests/s, hit/miss by cache name, hot keys, key cardinality | Low hits may stem from overly granular keys, short TTL, or low repeat access |
| Latency | End-to-end API p50/p95/p99; GET, deserialize, DB load, SET times | Slow Redis hits can make reads costlier than expected |
| Source load | DB/API QPS, CPU, connection pool, query latency | Is the cache truly reducing load or merely shifting it? |
| Memory | Value size, key count, used memory, GC/heap, eviction | Are we holding too much data or oversized values? |
| Freshness | Snapshot age, stale violations, invalidation lag | Does configured TTL satisfy business requirements? |
| Reliability | GET/SET errors, decode failures, timeouts, fallbacks, source overload | When the cache fails, does the system protect the source and stay functional? |
| Stampede | Concurrent loaders on same key, lock wait, miss bursts | Is a thundering herd occurring after expiration/cold start? |

Example measurement plan for a catalog API:

1. Measure a **no-cache** baseline under representative traffic: p50/p95/p99 and DB QPS.
2. Enable the cache with TTL and capacity bounds backed by an explicit hypothesis; measure hit rate and hit/miss costs.
3. Test warm cache, cold cache, hot-key TTL expiration, source updates, and Redis loss.
4. Test two simultaneous miss requests, source writes during reader loads, non-existent data, and source failures.
5. Conclude effectiveness only when latency/source load improve **while freshness, correctness, and capacity** stay within agreed bounds.

Avoid using full cache keys (especially user IDs or personal parameters) as metric labels due to high cardinality and data-exposure risks. Group by cache name, query type, miss reason, or authorized segment.

## 13. Decision and Troubleshooting Exercises

### Scenario A — Caching a Course Information Page

A course description page receives 20,000 reads/day and updates only a few times per week. The goal is to display updates within one minute after publication.

**Hint:** Cache-aside with keys by ID and language and finite TTL works well. Delete keys or bump versions after successful publication; verify how invalidation reaches every instance if using Caffeine L1. Measure actual data age rather than blindly trusting configured TTL.

### Scenario B — Concurrent Misses on One Hot Product

When a Redis key expires, hundreds of instances simultaneously GET miss and call the DB. The DB overloads every time the cache periodically expires.

**Hint:** Confirm stampede via duplicate-load metrics and DB QPS; consider properly scoped single-flight, jitter, refresh-ahead, distributed lease coordination, and concurrency/fallback limits. A single hot key missing concurrently can still stampede even with TTL jitter across keys.

### Scenario C — Cache Deleted Yet Stale Data Reappears

A reader starts loading version 7. A writer updates the DB to version 8 and executes DEL on the key. The reader finishes and SETs version 7 again.

**Hint:** This is a stale write race. TTL only limits how long staleness persists; use versions/revisions with atomic conditional updates or suitable synchronization. If a decision operation requires the latest state, read the source at decision time.

### Scenario D — Cache Fails and All Traffic Floods the DB

Redis disconnects for two minutes. All requests fall back to the DB, exhausting the connection pool and cascading the outage.

**Hint:** Fallbacks must have budgets: timeouts, concurrency limits, bulkheads/circuit breakers, and business priorities. Shed source load or return transient errors instead of trying to serve every request. Test cache outages under representative load.

## 14. Cache-Aside Read-Path Implementation Checklist

- [ ] Identified the authoritative source, acceptable staleness level, and where permissions must be checked.
- [ ] Normalized requests and designed keys reflecting identity, tenant, and relevant parameters.
- [ ] Distinguished valid hits, misses, decode errors, and cache unavailability.
- [ ] Defined source snapshot extraction, DTO, serializer, scope, and schema version.
- [ ] Decided which results are cached, which are excluded, and whether negative caching is needed.
- [ ] Written values with TTL at the right time alongside appropriate maximum size/eviction.
- [ ] Established a post-update invalidation strategy, race handling, and staleness bounds.
- [ ] Addressed hot-key stampedes, single-flight scope, and coordination failures.
- [ ] Tested empty cache, eviction, timeouts, decode errors, and disconnects.
- [ ] Measured hit/miss, p95/p99, DB load, memory, stale age, and stability under failure.

**Takeaway:** The cache-aside sequence is **look up the right key → use only valid hits → load source on miss → store only eligible results with a clear lifecycle → return data**. Success is not just a high hit rate, but genuinely reduced load, zero incorrect responses, and resilience when the cache is unavailable.
