# Read Flow Under the Cache-Aside Strategy

> **Module:** DATA_CACHING · **Chapter:** Lookup and Loading

Cache-aside (also known as *lazy loading* at the application layer) is a data-reading strategy in which **the application checks the cache first**. If a valid value is already present (*cache hit*), the application returns the result from the cache; if not (*cache miss*), the application reads the authoritative data source, constructs the required representation, writes it to the cache according to policy, and returns the result. The cache is populated based on actual demand rather than loading all data upfront.

This is a common strategy when you need to reduce latency and database load while maintaining control over data scope, data age, capacity, and behavior during cache failures. In the **DATA_CACHING** module, understanding this read path accurately is the foundation for designing cache keys, TTL, eviction, invalidation, cache stampede mitigation, distributed caching, and practicing with Caffeine, Redis, and Spring Cache.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain each step of a cache-aside read and distinguish *hit*, *miss*, *load*, and *write-back-to-cache*.
2. Design keys and values that fit the data source and the scope of result sharing.
3. Explain the consequences of TTL, invalidation, cache failures, non-existent data, and concurrent requests.
4. Recognize scenarios where multiple requests miss simultaneously (*cache stampede*) or stale data is reloaded after an update.
5. Implement a read example using Spring Cache/Caffeine or Redis, understanding the limitations of annotations.
6. Measure hit rate, latency, source read count, and resource consumption to evaluate actual effectiveness.

## 2. Basic Read Flow: Hit and Miss

### 2.1. Diagram

~~~mermaid
flowchart TD
    A["Data read request"] --> B["Normalize input, determine permission scope, build cache key"]
    B --> C["GET key from cache"]
    C --> D{"Valid value present?"}
    D -->|"Hit"| E["Decode/validate value, return result"]
    D -->|"Miss"| F["Read authoritative data source"]
    F --> G{"Source returns result?"}
    G -->|"Yes"| H["Build contract-compliant value and write cache with TTL"]
    H --> I["Return result"]
    G -->|"Not found"| J["Return 404 or apply negative-cache policy"]
    G -->|"Source error"| K["Return error or fallback per defined policy"]
~~~

The path of a request can be described in pseudocode:

~~~text
read(input):
    authorize(input)
    key = buildKey(input)

    cached = cache.get(key)
    if cached is valid:
        return decode(cached)             # cache hit

    result = source.read(input)           # cache miss
    if result exists:
        cache.put(key, encode(result), ttl)
    return result
~~~

The pseudocode illustrates the idea, **without handling cache failures, concurrency, or correctness when data changes**. Those cases will be analyzed in later sections.

### 2.2. Example: Reading Product Details

An API `GET /products/735` needs to return public product information. Business inputs include `tenantId = 17`, `productId = 735`, `locale = vi`. The application constructs the key:

~~~text
catalog:product-public:v2:tenant=17:locale=vi:id=735
~~~

Suppose Redis is initially empty:

| Time | Action | Impact |
| --- | --- | --- |
| Request A | `GET key` → miss | Cannot return result yet |
| Request A | Read product 735 from database | Authoritative source must do the work |
| Request A | Write DTO to cache, TTL 300 seconds | Reusable data becomes available |
| Request A | Return DTO to client | Completes the first read |
| Request B arrives later | `GET key` → hit | No need to read database again |
| After TTL or eviction | `GET key` → miss | Must read and reload from source |

**Not every cache miss is an error.** A miss is normal when a key is read for the first time, has just expired, has just been invalidated, or has been evicted due to memory pressure.

### 2.3. Four Sources of Cache Misses

1. **Cold miss:** no entry exists because the application just started or a new namespace was deployed.
2. **TTL expiration:** the entry has reached its validity duration according to policy.
3. **Capacity eviction:** the entry was removed to make room for other data, even though its TTL may not have expired yet.
4. **Explicit invalidation:** the application deleted/changed the version because the source data changed.

Each type of miss requires a different operational response. Cold misses may need controlled cache warming; simultaneous TTL expirations can cause load spikes; sustained high eviction may indicate that the working set exceeds the RAM budget; invalidation is usually necessary behavior to preserve freshness.

## 3. What Components Does Cache-Aside Have?

| Component | Responsibility | What Needs Clarification |
| --- | --- | --- |
| Client/API | Requests a data representation | Does the result vary by tenant/user/locale? |
| Application | Checks permissions, builds key, decides read and load | Does the key include all inputs that affect the result? |
| Cache | Stores a copy with bounded age/capacity | TTL, serializer, max size, error policy |
| Authoritative data source | Provides data compliant with the system contract | Database, external system, or business computation |
| Update path | Writes to source and triggers cache refresh | Post-commit invalidation, multi-instance synchronization |
| Observability | Measures hit, miss, latency, load, stale, and errors | Is there a real improvement compared to the baseline? |

Core idea: **the cache is a copy that can be rebuilt from the source**, and must never become the sole place holding critical business data. If the source is unreadable, whether returning a cached copy is safe is a separate business decision; cache-aside by default does not solve source availability.

### 3.1. Choose the Value Unit First

The same endpoint can cache:

- **A DTO by ID:** `ProductPublicView`. Easy to reuse across multiple flows; invalidation is usually by ID.
- **A query result:** a set of IDs or DTOs by filter. Effective when the query is expensive enough and parameters repeat.
- **A paginated page:** filter + sort + page/cursor + size. Can reduce latency for "hot" pages.
- **A business collection:** a list of IDs for "featured products" or "top 20 categories". Must keep membership and ordering updated.

Cache-aside is a **read/load pattern**, not a prescription for what type the value must be. The larger the unit, the more work can be saved on a hit, but it is usually harder to invalidate and consumes more space.

### 3.2. Design Keys for the Same Semantics and Same Permissions

The key `product:735` is insufficient if products can differ across tenants. A key can follow:

~~~text
<service>:<cache-purpose>:v<contract>:tenant=<id>:locale=<lang>:id=<id>
~~~

A query cache needs normalized filters and sorting, size/page, or cursor added. Avoid putting access tokens, cookies, secrets, or raw personal data in keys. A **cache version prefix** prevents reading values serialized under an old contract when the data type or meaning has changed.

Keys must be deterministic: two requests with the same semantics and access scope produce the same key; two requests yielding different data must never accidentally share the same key.

## 4. What Happens on a Cache Hit?

A typical hit path:

~~~text
request -> validate/authorize -> build key -> cache GET
        -> deserialize -> response
~~~

A hit is considered good when:

1. The entry matches the key and **matches the schema**.
2. The entry has not expired according to policy.
3. The content is authorized to be returned to the requester.
4. Staleness remains within business limits.

Do not confuse "the cache returned a value" with "the value is definitely correct." For example, a product was just moved from tenant A to B, but the old key has not been invalidated; an unexpired TTL does not mean returning the data is still valid.

If data must be fresh immediately after every change (for example, revoked access permissions), standard cache-aside with TTL and asynchronous invalidation may not meet the requirement. You need a stronger consistency mechanism, version/validation against the source, or to avoid caching that sensitive read path.

### 4.1. Hit Cost Is Not Zero

A hit still pays the cost of key construction, hashing, lookup, network transfer if Redis is remote, deserialization, response creation, and possibly permission checks. In-process Caffeine usually skips the network hop, though each instance holds its own cache; Redis is shared across instances, but incurs network I/O and operational overhead.

When the data source is already very fast or the hit rate is low, cache lookup overhead can make the read path **slower**.

## 5. What Happens on a Cache Miss?

The miss path adds the authoritative source and the cache write step:

~~~text
request -> cache GET (miss) -> source READ -> create DTO
        -> serialize -> cache SET + TTL -> response
~~~

Depending on requirements, the cache write step can be structured so that a write failure does not lose the result already read from the source. However, the application must decide explicitly: are cache errors allowed to be ignored, or must an error be returned because the cache is a mandatory system component? Do not blindly swallow all errors if doing so hides incorrect results or violates operational policy.

### 5.1. Distinguish "No Data" from "Read Error"

| Situation | Meaning | Behavior to Consider |
| --- | --- | --- |
| Cache key does not exist | No cached copy yet | Read source |
| Source returns "not found" | Object may not exist | Return 404 or conditional negative-cache |
| Source timeout | Cannot determine whether data exists | Report error / bounded retry; do not write "not found" |
| Cache unreachable | Cannot use cached copy | May bypass cache to read source if policy allows |
| Corrupted/undecodable cache payload | Cannot trust value | Record error, remove/ignore entry appropriately, and read source |

If cache-aside fails to distinguish a source timeout from "not found", the system may accidentally cache **false negative results** and prolong the failure even after the source recovers.

### 5.2. Negative Caching

When a non-existent ID is queried repeatedly at high frequency, always missing and hitting the DB is expensive. You can store a **"NOT_FOUND" sentinel** with a short TTL, if the business allows it.

For example:

~~~text
product-public:v2:t17:id9999 -> NOT_FOUND (TTL 15 seconds)
~~~

Only negative-cache a result **confirmed not to exist**; never cache timeouts or server errors as if they were 404s. You must handle newly created objects right afterward: invalidate the sentinel or keep the TTL low enough. Negative keys must still include tenant and all permission factors; **403/unauthorized** does not mean **does not exist**, especially when security policies intentionally hide the existence of a resource.

### 5.3. Not Every Miss Has to Be Cached

You can skip caching values that are too large, read only once, sensitive data, or unsuitable results. Some systems apply an admission policy: only cache after observing that a key is likely to be accessed again. When a cache returns null because the source lacks data, you need to know whether the framework/provider is caching null.

## 6. Implementing with Spring Cache

### 6.1. Minimal Example: Application Chooses Key and Defines Loader

In Spring Boot, `@Cacheable` expresses the model "if already in the cache, do not invoke the method; if missed, run the method and use the result to populate the cache", when the annotation is applied through the Spring Cache mechanism.

~~~java
public record ProductPublicView(
        long id,
        String name,
        long amountMinor,
        String currency
) {}
~~~

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productPublicViewV2",
        key = "#tenantId + ':' + #productId + ':' + #locale",
        unless = "#result == null"
    )
    public ProductPublicView findPublic(long tenantId, long productId, String locale) {
        return repository.findPublicView(tenantId, productId, locale)
                .orElse(null);
    }
}
~~~

The example assumes `repository.findPublicView` returns a public DTO already scoped by tenant and locale. If displayed prices vary by user, region, or customer contract, you must separate representations or add those dimensions to the key. The snippet does not handle per-caller access control separately: **permission checks must be performed on the appropriate call path even on a cache hit**.

A configuration with `@EnableCaching` and an appropriate `CacheManager` is required. Spring Cache is an abstraction; the actual storage technology can be Caffeine or Redis, and TTL is configured at the provider level rather than defined by `@Cacheable` in this example.

### 6.2. Reading Twice to Observe Behavior

Suppose the cache is initially empty:

~~~text
Call #1: findPublic(17, 735, "vi")
         -> cache miss
         -> execute repository.findPublicView(...)
         -> cache put
         -> return ProductPublicView

Call #2: findPublic(17, 735, "vi")
         -> cache hit
         -> method and repository are not invoked
         -> return ProductPublicView from cache
~~~

Between the two calls, if the entry's TTL expires, it is evicted, or it is invalidated, call #2 becomes a miss. To prove the cache is effective, measure repository/DB invocation counts and cache metrics rather than merely observing response times.

### 6.3. Important Caveats When Using Annotations

- `@Cacheable` is applied through a proxy in typical Spring AOP configurations; calling an annotated method from another method within the same object (*self-invocation*) may **bypass the cache interceptor**.
- By default, **do not assume** Redis errors are automatically ignored. If the cache provider throws an exception, the request can fail unless the system configures an appropriate error-handling policy.
- `unless = "#result == null"` prevents null results from being cached in this example, avoiding accidental long negative caching.
- `@Cacheable(sync = true)` can coordinate loading for the same key if the cache provider supports it, but it **does not equal** a distributed lock across all instances and all backends.
- Verify value types and serializers when changing DTO/cache schemas; v2 must not misread v1 bytes.

### 6.4. Caffeine or Redis for the Same Strategy?

| Aspect | Caffeine (In-JVM) | Redis (Shared) |
| --- | --- | --- |
| Lookup | Usually no network round trip | Requires connecting to/reading from Redis |
| Sharing across instances | Each JVM has its own cache | Multiple instances read the same keyspace |
| During scale-out | New instances start with a cold cache | Can leverage data already in Redis |
| Invalidation | Must be handled separately on every instance | Deleting a key in Redis affects Redis readers |
| Concurrent misses on same key | Can coordinate locally depending on API/provider capabilities | Needs cluster coordination evaluation; separate GET/SET does not prevent stampede |
| Operations | Bound heap, GC, and cache size | TTL, memory, eviction, network, availability, serialization |

**There is no single right choice for every workload.** Data unit, source latency, key repetition, acceptable staleness window, and deployment topology determine the choice.

## 7. Concurrency Scenario: Cache Stampede

Suppose `product:735` is very hot. When its TTL expires during peak hours, 500 requests arrive simultaneously before any request writes the new value:

~~~text
        Request 1  --miss--\
        Request 2  --miss---\
        Request 3  --miss---->  Database  (many identical queries)
                ...         /
        Request 500 --miss--/
~~~

This is a *cache stampede* or *thundering herd*: the cache is still running, yet many requests bypass reuse benefits and flood the source, which can cause spikes in queries/s, connection wait, and p99.

### 7.1. Ways to Reduce Stampedes Proportionally to Need

1. **Per-key request coalescing within an instance (single-flight):** one loader does the work, and requests for the same key share that result. For example, synchronous per-key loading APIs in local caches; check provider capabilities.
2. **Distributed coordination across multiple instances:** a short per-key lock or equivalent mechanism can be used; you must define timeouts, leases, dead lock-owner handling, and how other requests wait/fallback. Locks must never be held indefinitely.
3. **TTL jitter:** spread out expiration times across multiple keys to avoid mass simultaneous expiration; for **one** super-hot key, jitter across keys still does not prevent concurrent misses on that key.
4. **Refresh before expiration:** refresh hot data on a schedule/policy while controlling loader count; evaluate whether stale values can be returned during refresh.
5. **Concurrency limits, rate limiting, or backpressure at the source:** prevent thousands of misses from overwhelming the database.

You do not always need a distributed lock. If cache hit rates are high, load is low, and the DB can withstand miss bursts, a simpler mechanism may be better. Decide based on load metrics and freshness limits.

### 7.2. Cache Outage and Cold Cache Simultaneously

When Redis loses connectivity, all requests may go straight to the DB if the application allows bypass. This choice increases availability but **risks overloading the source**. If choosing bypass, you need short Redis timeouts, limits on source connections/reads, an appropriate circuit breaker, and metrics identifying when fallback is active.

## 8. Concurrency Scenario: Reloading Stale Data After Invalidation

Simple cache-aside has a less obvious race condition:

~~~text
Time      | Read Request R                  | Update Request W
----------+---------------------------------+-------------------------
t0        | Cache miss                      |
t1        | Starts reading value A from DB  |
t2        |                                 | Writes value B, commits DB
t3        |                                 | Evicts key from cache
t4        | R finishes reading A (old snap) |
t5        | R writes A into cache           |
t6        | New requests hit A, though DB=B |
~~~

This behavior can occur because the cache delete command at t3 **does not prevent** a loader that started earlier from writing the old value at t5. Even when eviction is called after commit, this race still needs evaluation.

### 8.1. Mitigation Approaches

- **TTL short enough for the staleness limit:** simple, but does not guarantee immediate fresh reads and may increase source load.
- **Record version or group generation:** only accept/read values tagged with a still-valid version. Requires designing comparison/CAS or determining source versions so old values never overwrite new state.
- **Read–write synchronization for critical keys:** coordinate loaders and writers per key, strictly defining lock scope, timeouts, and failure modes; more complex in distributed systems.
- **Read from source for paths requiring strong consistency:** choose not to cache or verify source version before returning, accepting the cost.
- **Post-commit event invalidation:** helps reduce many transaction-ordering bugs, though **evicting after commit alone does not fully resolve the loader race above**.

Techniques such as "double delete" are sometimes used to reduce risk, but arbitrary delays provide no absolute correctness guarantee. When the requirement is "read-your-writes must see updates immediately", formally specify the consistency model and verify with concurrency tests.

### 8.2. Multi-Level Caching Makes the Problem Harder

~~~text
Client -> API instance -> Caffeine L1 -> Redis L2 -> Database
~~~

If Redis is evicted while Caffeine in another instance still holds A, requests on that instance still hit A. You must define local TTLs, invalidation/event publishing mechanisms, generations, or acceptable staleness bounds. A Redis shared cache **does not automatically invalidate every local L1 cache**.

## 9. Coordinating Data Updates with the Read Path

Cache-aside typically pairs with **write to source first, invalidate cache afterward**:

~~~mermaid
sequenceDiagram
    participant W as Update request
    participant DB as Authoritative source
    participant C as Cache
    W->>DB: Update data
    DB-->>W: Commit succeeds
    W->>C: Evict related keys
    C-->>W: Ack or error
    Note over W,C: Handle evict errors, races, and related caches
~~~

When an update only modifies one object, the ID-based key can be identified. If a product changes category or price, query, page, and collection caches can become incorrect in **membership, ordering, and count** even if the object cache has been evicted.

For example, if a record just started matching the filter "price under 1 million", previously cached queries that **did not contain** the record must also be considered for invalidation. Therefore, it is not always possible to pinpoint every query key to delete solely by looking up the old value.

If the application processes updates inside a transaction, do not invalidate based on an uncommitted change. In Spring, you can use the `AFTER_COMMIT` transaction phase event or an outbox/CDC mechanism when reliable cross-service event delivery is needed. However, events can be delayed or lost, so monitoring, retries, and appropriate TTL/staleness-window policies are still required.

## 10. TTL, Freshness, and Eviction on the Read Path

TTL answers **"how long is this entry allowed to exist in time?"**; eviction answers **"which entry gets removed when capacity runs out?"**; invalidation answers **"when data changes, which entries must be invalidated immediately?"**. The three concepts are related, not interchangeable.

### 10.1. Choosing TTL Based on Business Needs

| Data | Characteristics | Guidance |
| --- | --- | --- |
| Public catalog metadata | Changes infrequently, short staleness acceptable | Can use longer TTL and event-based eviction |
| Prices / promotions | Changes by campaign or contract | Clear staleness limit, reliable invalidation |
| Inventory counts | Can change continuously | Be cautious; consider reading source or tight sync policy |
| Access permissions | Revocation needs quick effect | Do not use TTL as the sole safety mechanism |
| Dynamic search results | High key combination count | Balance hit rate, memory, and invalidation feasibility |

For example, a 5-minute TTL does not mean a price edit becomes visible after **exactly** 5 minutes; if just cached, the price can be stale for nearly 5 minutes, whereas proper invalidation can update it sooner. If using expire-after-access and a key is touched frequently, data age can stretch beyond expectations; when bounding age from load time, use expire-after-write or an equivalent mechanism.

### 10.2. Options to Bound Stale Data

- **Basic cache-aside:** miss reads source, hit returns cache; freshness relies on TTL/invalidation.
- **Refresh-ahead:** refreshes hot values before expiration; incurs background cost and coordination overhead.
- **Stale-while-revalidate:** if the business permits, stale data can be returned within a bounded window while refreshing in the background. This is an **additional policy**, not inherently built into every `@Cacheable` or provider.

Do not enable stale responses for sensitive data merely to improve availability. The maximum staleness threshold must be decided by business requirements.

## 11. Measuring Cache-Aside Effectiveness with Metrics

### 11.1. Three Mandatory Measurements

**Hit ratio:**

~~~text
Hit ratio = cache hit reads / (cache hit reads + cache miss reads)
~~~

Count within the same window, same cache tier, and same read-flow scope. If you have L1 Caffeine + L2 Redis, define hit ratios separately per tier; a request that misses L1 but hits L2 is not a system-wide miss.

**Source read reduction:**

~~~text
Source reads avoided ≈ eligible reads × hit ratio
~~~

Valid only when one hit actually replaces one source read and there are no other read bypasses or refreshes. Measure actual `query/s` or load on the database to verify.

**User latency:**

Measure p50/p95/p99 and endpoint errors under the same traffic distribution before and after. Fast hits do not prove overall endpoint p99 dropped: if misses exceed 1% of requests, p99 can still be heavily affected by the source and contention.

### 11.2. Example Average Time Calculation

Suppose a read path has the following **illustrative** numbers:

- Cache lookup `T_cache = 4 ms`.
- Source read on miss `T_source = 80 ms`.
- Cache hit ratio `h = 0.85`.
- Ignore serialization/cache-write overhead and load-induced variance in this rough calculation.

~~~text
E[T_read] ≈ T_cache + (1 - h) × T_source
          ≈ 4 + 0.15 × 80
          ≈ 16 ms
~~~

Before caching, the read segment took an average of about `80 ms` under these assumptions. The result `16 ms` is the **expected value of the read segment**, not the API p95 or a guarantee that latency stays under 16 ms. Whenever hit ratio, cache load, network, or miss behavior changes, re-measure the actual distribution.

### 11.3. Measuring Source Load

Suppose an endpoint receives 200 req/s, of which 70% are eligible for caching and achieve an 80% hit ratio:

~~~text
Avoidable source reads ≈ 200 × 0.70 × 0.80 = 112 reads/sec
~~~

This figure is only an estimate assuming each eligible request previously performed one source read. If load spikes during expiration, refresh-ahead, or background jobs, actual load reduction must be measured at the DB/downstream.

### 11.4. Minimum Dashboard

| Metric Group | Observations | Questions |
| --- | --- | --- |
| Hit/miss by cache name | Cache hits/misses, load attempts | Is the cache achieving enough reuse? |
| Latency | Cache GET, source load, endpoint p95/p99 | Is end-to-end latency actually decreasing? |
| Authoritative source | DB query/s, CPU, connection wait, timeout | Is load truly reduced? |
| Cache memory | Entry count, bytes, eviction, expiry | Is the working set exceeding budget? |
| Correctness | Stale events, version mismatches, wrong tenant/locale | Is incorrect data being served? |
| Fault tolerance | Cache timeouts, fallbacks, source errors | Do cache outages cascade to API/DB? |

Do not use full keys, user IDs, or dynamic query strings as metric labels because cardinality becomes very high and sensitive information risks exposure. For Redis/shared caches, also monitor network traffic, connection count, and latency; for Caffeine, monitor RAM/GC and per-instance behavior.

## 12. Designing a Verifiable Experiment

A reliable cache-aside experiment needs a baseline and stopping criteria:

1. **Baseline:** record application version, dataset, load level, key distribution, read/write ratio, whether cache is cold or warm, p95/p99, and DB query/s.
2. **Limit scope:** cache only a projection/endpoint with repeated access, such as public product metadata by tenant + ID.
3. **Define key/value/TTL:** include schema version, permission boundaries, invalidation rules, and miss handling.
4. **Test cold and warm:** initial misses followed by hits; simulate concurrent misses on a hot key.
5. **Test source changes:** update records, observe post-commit requests; verify across multiple instances if using a local cache.
6. **Test failures:** Redis timeout, corrupted payload, DB error, cache reaching RAM limit; inspect fallback and error rates.
7. **Compare against baseline:** under the same workload, measure latency, load, correctness, and memory; if targets are not met, narrow the scope or disable the cache.

A sample target table (**illustrative** thresholds, adjust to actual SLOs):

| Metric | Before Experiment | Post-Experiment Requirement |
| --- | ---: | --- |
| Endpoint p95 at 200 req/s | 280 ms | Under 180 ms |
| Endpoint p99 | 650 ms | No abnormal spikes during concurrent misses |
| DB read/s | 140 | Reduced proportionally to actual hits |
| API 5xx errors | 0.2% | Not exceeding 1% |
| Max staleness for metadata | Direct read | Within approved business bounds |
| Cache memory | Unused | Within budget / no continuous eviction |

During load tests, keep concurrency, key distribution, and observation duration equivalent. Comparing a "warm" cache to an unwarmed system can produce misleading results. Measurement duration must be long enough to capture TTL expirations, invalidations, and traffic fluctuations.

## 13. Case Study Exercise

A learning platform has an endpoint `GET /courses/{id}` at 500 req/s during peak hours. 80% of reads target 10% of courses. Course metadata changes a few times per day, whereas each student's **enrollment permission** can change immediately after payment. The service runs 8 instances; the database faces heavy load during live class hours.

Design requirements:

1. Which portion of data should be cached? Why not cache the entire response keyed solely by `courseId`?
2. Construct an appropriate key for multi-tenant/multi-language metadata.
3. Sketch the request paths for hits and misses.
4. After an instructor edits the course title, how must the cache change?
5. When 8 instances simultaneously miss a featured course, how do you curb a stampede?
6. If Redis times out after 500 ms, how should the endpoint behave? What risks exist for the database?
7. Which metrics show whether cache-aside is truly beneficial?

### 13.1. Suggested Solution

**1. Scope:** cache public metadata (`CoursePublicView`), keeping each student's enrollment/permission state separate. Because a student's access contract changes immediately after payment, a shared cache keyed per `courseId` is insufficient; check permissions on a separate path under the appropriate consistency policy.

**2. Key:** for instance `learning:course-public:v2:tenant=42:locale=vi:id=735`. Include only dimensions affecting content in the key; namespace/version prevents mixing DTO types.

**3. Flow:** cache hit → validate and return DTO; miss → read DB by tenant and locale → if found, write with appropriate TTL → return DTO. Source errors must never be disguised as "not found".

**4. Updates:** after DB commit, invalidate the metadata keys for affected locales (and any pages/collections whose content or ordering depends on the changed title). If using local Caffeine, synchronize across instances or accept a short TTL.

**5. Stampede:** coordinate per-key loaders, optionally using per-instance single-flight and a controlled limit/lock at the shared layer when needed. Bound miss bursts and monitor source queries.

**6. Cache outage:** avoid making every request endure full long timeouts if possible; configure reasonable timeouts and a bypass or fail policy aligned with SLOs. Bypassing all 500 req/s can saturate the source, so apply backpressure, concurrency limits, and monitoring.

**7. Measurement:** hit rate (per tier), p95/p99, database read/s, connection wait, error rate, memory/eviction, staleness, and cache error counts. In particular, compare under the same key distribution, because 80% of traffic concentrating on a hot subset is a key assumption for expecting hits.

## 14. Implementation Checklist

~~~text
Read flow and authoritative data source:
Cache unit: object / query / page / collection:
Cache key (tenant, permissions, locale, filter, version...):
Value/DTO, serializer, null/NOT_FOUND semantics:
Which users are allowed to share the same value?
TTL and max staleness per business contract:
Entry/memory limit and eviction policy:
Hit -> what result is returned, are extra permission checks needed?
Miss -> what source is read, how are timeouts/404 handled?
Source update -> which entries are evicted post-commit?
Is loader-invalidation race accepted or controlled by a mechanism?
Stampede: concurrent misses on same key, source limits, single-flight/lock?
Cache failure: bypass/fail, timeout, backpressure:
Local Caffeine / shared Redis / multi-tier and synchronization approach:
Metrics: hit/miss, load, p95/p99, DB QPS, RAM, errors, stale:
Evaluation of cold/warm, data correctness, and rollback criteria:
~~~

**Takeaway:** cache-aside is the sequence **read cache → on miss read source → populate cache → return result**. The difficulty in real systems lies not in a few GET/SET commands, but in keeping **keys context-accurate, values properly versioned, lifetimes valid, source changes reflected, concurrent misses from overloading the source, and overall benefit measured**. Only once these conditions are verified through testing does cache-aside achieve its goal of reducing latency and source load while preserving correctness.
