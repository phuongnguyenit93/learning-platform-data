# Choosing Scope: Request, Session, Process, or System-Wide

## 1. Cache Scope Is a Data-Sharing Decision

In the **DATA_CACHING** module, caching is used to reduce latency and calls to the data source, yet every cached copy raises three questions: **who may share it**, **how long does the copy live**, and **who is responsible for refreshing or deleting it**. Choosing the wrong scope can cause bugs worse than a slow cache: returning another user's data, retaining stale info after permissions change, or letting each instance serve a different result.

Suppose an e-commerce service receives a product view request. Building the page requires looking up product info, currency configuration, personalized promotions, and the shopping cart. These four pieces of data do not belong in the same cache:

- Intermediate data computed repeatedly **within a single request** can be memoized inside that request.
- Work-in-progress steps of a multi-page flow can be tied to the user's **session**.
- Nearly static reference configuration tables can reside in **per-process** application memory.
- Product catalogs served across multiple instances can live in a **system-wide shared** cache.

**Scope** describes the boundary within which a copy may be reused; it is not the name of a technology. Caffeine is typically a single-JVM cache, Redis typically serves as a shared cache store, and **Spring Cache** is an abstraction over multiple backends. One tool can participate in different designs, and one application can use multiple scopes.

### Four Questions to Answer

1. **Identical for whom?** Is the result identical across all users, all tenants, all sessions, and all calls?
2. **Identical for how long?** After the authoritative source changes, how long may an old copy remain acceptable?
3. **How wide a sharing scope is beneficial?** How many requests or instances actually reuse the result?
4. **How are copies removed?** Can you identify every location holding related copies after a write, logout, or permission change?

A copy should only be widened in scope when the data is genuinely shareable across that scope **and** appropriate freshness, capacity, and access-control mechanisms are in place.

## 2. Comparing the Four Scopes

| Scope | Who Can Reuse It? | Typical Lifecycle | Storage Location | Suitable Use Cases |
| --- | --- | --- | --- | --- |
| **Request** | Processing steps within the same logical request | Ends with the request | Request context or request-scoped object | Avoiding duplicate reads of a record while building one response |
| **Session** | Requests belonging to the same authenticated/identified session | Until session expiration, logout, or data cleanup | Session store or session-bound memory | Temporary wizard steps, session-specific preferences |
| **Process** | All requests handled by the same application instance | Until eviction, TTL expiry, or process shutdown | JVM heap, e.g., Caffeine | Hot reference data, rarely changed config, expensive-to-load results |
| **System-wide** | Instances or services authorized to access the same key set | Per shared store's TTL/eviction/invalidation | Redis or distributed cache tier | Shared catalogs, query results identical across nodes |

**"System-wide" refers to the sharing scope of a data domain, not that every user can read every value.** Redis may be shared across instances while keys still isolate tenants, permissions, versions, locales, or other factors that alter results.

### Axis of Distinction: Access Scope vs. Deployment Location

~~~mermaid
flowchart TD
    U["Caller"] --> R["Request context<br/>Used only within one request"]
    R --> S["Session context<br/>Reused across requests in one session"]
    R --> P["Instance A cache<br/>Shared among requests on A"]
    R --> G["Shared cache<br/>Redis / accessed across instances"]
    P --> D["Authoritative data source"]
    G --> D
    S -.->|"Can be stored in a shared session store"| G
~~~

The diagram shows that scopes are **logical choices**, not a mandatory pipeline of request → session → process → global. One read method may check request memoization, then Caffeine, then Redis, then the authoritative source; another may go straight to Redis. A shared session store also does not turn session data into data shared across sessions.

## 3. Request Scope: Memoizing Within a Single Execution

An HTTP request may invoke the same repository or external API several times. For instance, three components on a product detail page all need stock info for product 42. If those components run sequentially, a **request-scoped memo** lets the app load the data once and reuse it for the rest of the request.

~~~mermaid
sequenceDiagram
    participant B as Caller
    participant S as Request Service
    participant M as Request Memo
    participant D as Authoritative Source
    B->>S: GET /products/42
    S->>M: get(product:42)
    M-->>S: MISS
    S->>D: load(product:42)
    D-->>S: Product v5
    S->>M: put(product:42, v5)
    S->>M: get(product:42) second time
    M-->>S: HIT v5
    S-->>B: Assembled response
    Note over M: Memo lifecycle ends when request finishes
~~~

### Operational Characteristics

- **Low risk of keeping data too long:** The copy is released when the request completes. A separate TTL is usually unnecessary if the request lifecycle is properly managed.
- **No sharing across requests:** The next request may still hit the authoritative source again. Request memoization reduces *intra-request duplicate load* but does not raise cross-request hit rate.
- **Boundary must match the logical request:** Placing a `Map` in a singleton or static variable turns request data into a process cache, risking data leaks. In async flows, never assume `ThreadLocal` follows the request across threads; propagate context or manage scope explicitly.
- **Intra-request consistency:** Subsequent reads may intentionally reuse the initial snapshot. If the same request mutates data, decide whether to clear/update the memo so it does not keep reading its own stale copy.

### Spring Illustration

~~~java
@Component
@RequestScope
public class RequestProductMemo {
    private final Map<String, ProductDto> values = new HashMap<>();

    public ProductDto getOrLoad(String key, Supplier<ProductDto> loader) {
        if (values.containsKey(key)) {
            return values.get(key);
        }
        ProductDto value = loader.get();
        values.put(key, value);
        return value;
    }

    public void invalidate(String key) {
        values.remove(key);
    }
}
~~~

In this example, **each HTTP request gets its own `RequestProductMemo` instance** when the bean is properly used in request scope. Components within that request share this object. A plain `Map` is fine for sequential execution; if a request fans out concurrent tasks, synchronize access and propagate context to those tasks. `@RequestScope` does not create cross-request caching and does not replace system-wide stampede protection.

Scoping a cache to a request can also bring a subtle benefit: values fixed during one response assembly remain more consistent in read timestamp, though it does not replace a DB transactional snapshot when business logic demands transactional consistency.

## 4. Session Scope: Retaining State Across Requests in One Session

A **session** is a set of requests treated by the system as sharing the same access context over a period of time. One user may have multiple sessions across different devices; a session may expire while the user's account remains active. **Session scope differs from user scope.**

Example: a user walks through three steps of a quote form. The system needs a temporary draft in the session across page transitions. Session data/cache for session A must never be returned to session B, even if both sessions belong to the same tenant.

| Data | Should It Be Tied to Session? | Reason |
| --- | --- | --- |
| Current wizard step, temporary UI preferences | **Maybe** | Temporary state whose lifecycle matches the session |
| Expensive computation specific to a session | **Maybe**, with bounded size | Worth reusing across requests in the same session |
| Shopping cart needing multi-device, multi-session recovery | **Usually not session-only** | Likely needs an account-backed authoritative record with conflict handling |
| Final price, stock for order confirmation | **Should not treat session as sole source** | Requires authoritative validation and transactions |
| Access permissions revocable at any moment | **Should not trust session cache indefinitely** | Must verify permission validity per security requirements |

### Easily Confused Boundaries

**Session state is not automatically a cache.** If data exists only in the session and cannot be reconstructed from an authoritative source, it is **session-scoped authoritative state**, not merely a cached copy. Explicitly define whether losing session data is acceptable.

**A session does not necessarily live in a single process.** With one instance, sessions might stay in JVM memory; when scaling across multiple instances, you may use a shared session store or session distribution mechanism. If a session lives only on instance A and the next request lands on B, the data disappears unless routing or replication handles it.

**Do not mix session IDs with public data.** Public values like catalog products can be shared across sessions; private data must have proper scoping and access controls. Use random, unpredictable session identifiers; never log raw session tokens in metrics/logs or expose them in keys, and purge session-bound data on logout if policy requires.

**Do not use sessions to bypass permission checks.** When an account's role changes, an active session might still hold old cached results. If caching permission-dependent data, implement invalidation, permission versioning, or re-verification before sensitive actions.

## 5. Process Scope: Single-Instance Cache

In Java applications, a process cache typically lives on the JVM heap. Requests hitting instance A reuse the copy on A. **Instance B maintains its own cache**, even when running the exact same application version.

~~~text
Caller 1 ─┐
          ├──> Instance A ──> Caffeine A ──> authoritative source on miss
Caller 2 ─┘

Caller 3 ────> Instance B ──> Caffeine B ──> authoritative source on miss

Key "catalog:42" on A and B may hold two different versions.
~~~

### When It Fits

Process caching works well for heavily read datasets of moderate size with substantial query cost that **tolerate TTL-based staleness or have cross-node invalidation**. The upside is in-memory access without network hops; the downside is each JVM keeps its own copy, requiring memory per instance and handling restarts or scaling out.

Example Caffeine configuration for an application using Spring Cache:

~~~java
@Configuration
@EnableCaching
class LocalCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productSummary");
        manager.setCaffeine(
                Caffeine.newBuilder()
                        .maximumSize(20_000)
                        .expireAfterWrite(Duration.ofSeconds(60))
                        .recordStats()
        );
        return manager;
    }
}
~~~

~~~java
@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#tenantId + ':' + #productId + ':' + #locale",
        unless = "#result == null"
    )
    public ProductSummary getSummary(
            String tenantId, long productId, String locale) {
        return repository.findSummary(tenantId, productId, locale);
    }
}
~~~

The snippet above is an **illustrative configuration**; actual imports, repository beans, and types are needed to compile. `@Cacheable` works via Spring proxies when caching is enabled, so internal self-calls within the same object under standard proxy setups may bypass cache advice. `@Cacheable` does not turn Caffeine into a distributed cache.

If a product changes in the DB via instance A, `@CacheEvict` on A may only clear the key on A. B can keep returning the stale value until TTL expires. For stricter freshness, add cross-instance invalidation, key versioning, or switch to a shared cache scope. The Spring Cache abstraction does not synchronize Caffeine JVMs automatically.

### TTL and Eviction Inside a Process

These two policies answer different questions:

- **TTL:** Whether an entry is still valid by *time*. For example, `expireAfterWrite(60 seconds)` caps age since write/load.
- **Eviction:** When capacity limits are reached, which entries are dropped to free space. For example, `maximumSize(20_000)` bounds the estimated entry count Caffeine retains.

A key can be evicted before TTL expires, lowering hit rate and increasing DB reads. Using access-based TTL like `expireAfterAccess` can keep hot entries alive indefinitely as long as they keep being read, so it should not be treated as a hard upper bound on data staleness independent of traffic.

## 6. System-Wide Scope: Shared Cache Across Instances

When multiple instances need to see the same cached dataset, a shared store such as **Redis** prevents each node from loading redundant copies from the authoritative source. Callers may hit instance A today and B next, yet both use the same key in Redis.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Caller
    participant A as Instance A
    participant B as Instance B
    participant R as Shared Redis
    participant D as Authoritative Source
    U->>A: Read product:tenant7:42
    A->>R: GET key
    R-->>A: MISS
    A->>D: Load product
    D-->>A: Product v6
    A->>R: SET v6 + TTL
    A-->>U: Product v6
    U->>B: Read product:tenant7:42
    B->>R: GET key
    R-->>B: HIT v6
    B-->>U: Product v6
~~~

### Benefits and Costs

A shared tier reduces duplicate copies and allows one load to serve many instances. However, every Redis operation adds network latency, serialization/deserialization cost, connection management, and exposure to Redis outages. A hot key can also become a bottleneck or trigger a stampede upon expiry.

With Redis acting as a **cache**, the database or origin service remains the authoritative store. Redis can lose keys via TTL, eviction, restarts, or topology changes; the design must support valid reloads.

Example Spring Cache setup with Redis (used standalone or named explicitly when an application has multiple managers):

~~~java
@Configuration
@EnableCaching
class SharedCacheConfiguration {
    @Bean("redisCacheManager")
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofMinutes(2))
                        .disableCachingNullValues();
        return RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(defaults)
                .build();
    }
}
~~~

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "publicCatalog",
    key = "#tenantId + ':' + #locale + ':' + #page"
)
public CatalogPage listCatalog(String tenantId, String locale, int page) {
    return catalogRepository.loadPage(tenantId, locale, page);
}
~~~

The key above is **illustrative**. If the query also depends on sort, filter, currency, or price-tier version, include those dimensions in the key or normalize results under a fixed contract. `RedisCacheManager` requires serialization compatible with actual value types, key prefix policies, and per-dataset TTLs.

"Shared" does not mean all reads always see identical values forever: cache-aside still has a window between authoritative writes and cache invalidation. For multi-tenant data, a shared Redis store still needs key namespaces or isolated caches paired with application-layer access checks.

## 7. Choosing Scope Based on Sharing, Lifecycle, and Freshness

Work from business requirements down to the narrowest scope that delivers sufficient reuse. There is no need to push all data into Redis merely because the service runs multiple instances.

~~~mermaid
flowchart TD
    A["Is data / output being read repeatedly?"] -->|No| Z["No cache needed yet; measure first"]
    A -->|Yes| B{"Repeated only within one request?"}
    B -->|Yes| C["Request memoization"]
    B -->|No| D{"Meaningful only within one session?"}
    D -->|Yes| E["Session scope + expiry controls"]
    D -->|No| F{"Enough reuse per instance and node skew acceptable?"}
    F -->|Yes| G["Process cache: Caffeine"]
    F -->|No| H["Shared cache: Redis or distributed store"]
    C --> I["Design key, TTL / lifecycle, invalidation, and freshness checks"]
    E --> I
    G --> I
    H --> I
~~~

This flowchart is an **initial framing guide**, not an automated rule. Data tied to permissions, money, inventory, quotas, or transaction safety may require querying the authoritative source at decision time regardless of cache scope.

### Decision Matrix

| Dominant Condition | Scope to Consider | Additional Checks Needed |
| --- | --- | --- |
| Duplicate calculation within one request, no cross-request reuse needed | Request | If the same request writes data, does the memo need invalidation? |
| Temporary state along a single session journey | Session | Must it survive across instances, devices, or re-login? |
| Very hot, near-immutable data with high per-node read repetition | Process | Are node count and duplicated RAM footprint acceptable? |
| Many nodes share the same result with high cross-node reuse | System-wide | Network cost, serialization, tenant isolation, and Redis failure behavior? |
| Data requiring strong consistency on write | Possibly **do not cache** at decision step | What is the authoritative source and transaction boundary? |
| Very few repeat reads or overly large values | Do not cache, or narrow scope | Does caching cost more memory and ops overhead than it saves? |

**Choose by data item, not by endpoint.** A single endpoint may simultaneously use system-wide shared products, process-cached tax config, request-memoized aggregates, and temporary session selections.

## 8. Security Boundaries: Keys, Tenants, Sessions, and Permissions

A mis-scoped cache can cause data leaks that standard functional tests easily miss. Consider an API returning a customer's order list within a tenant:

~~~text
Wrong: cacheKey = "orders:recent"
       User B might receive results cached for User A.

Correct data partitioning:
       cacheKey = "orders:v2:tenant-7:user-93:page-1"

Still must authenticate/authorize on every appropriate access.
~~~

Including user ID in the key partitions data, yet **is not an authorization mechanism**. The service must still verify the caller is allowed to view that user ID. If the order list depends on role state, branch access, or filters, include those factors in the key or re-check permissions before returning data.

### Common Confusions

- **User scope vs. session scope:** One user can sign in on multiple devices, so session copies do not automatically sync across sessions.
- **Process scope vs. global scope:** A singleton, static `Map`, or Caffeine instance is shared among threads in **one** process, not across all JVMs.
- **Global cache vs. public data:** Shared Redis is just storage; key namespaces and read checks still govern who may access the data.
- **Cache keys vs. security tokens:** Never put passwords, raw access tokens, or raw session cookies in keys or logs. Use minimal, non-sensitive identifiers; derive partition keys from authenticated identity.
- **TTL vs. permission lifetime:** A long TTL cannot enforce revoked permissions. When revocation must take effect immediately, check the authoritative source or use reliable permission versioning/invalidation.

Beyond keys, evaluate cached content: do not retain large personal records or secrets longer than intended; apply appropriate retention policies and infrastructure access controls. Redis may persist data in backups/replicas depending on configuration, so deleting a key on the read path does not always erase it from every storage copy.

## 9. How TTL, Eviction, and Invalidation Change by Scope

TTL, eviction, and invalidation behave differently depending on who owns the cache:

| Scope | Expiration / Cleanup | Handling Authoritative Changes | Primary Risk |
| --- | --- | --- | --- |
| Request | Request ends, context destroyed | Clear memo if same request performs writes | Accidental cross-request reuse; broken async context |
| Session | Session timeout, logout, per-item expiry | Remove session items or bump state version | Stale permissions, leaks, session bloat |
| Process | Per-JVM TTL and memory eviction | Evict on current node; broadcast to other nodes if needed | Different nodes hold divergent copies |
| Global | Distributed store TTL/eviction | Delete shared key or bump version; propagate to L1 if present | Redis failure, hot keys, delayed invalidation |

### Understanding TTL Limits Correctly

Suppose an item is loaded at **T0** with a **120-second** TTL. The authoritative source updates at **T0 + 20s**. Without invalidation, the cache can serve the old copy until nearly **T0 + 120s**; subsequent requests reload. TTL *does not* guarantee reads see the latest DB version.

In sessions, alongside session timeout, **per-item TTL** may also be needed because an active session does not mean every cached calculation remains valid forever. In Caffeine, evictions under capacity pressure cause misses before TTL. In Redis, configure memory limits and suitable eviction policies, distinguishing keys lost to TTL from keys evicted under memory pressure.

**Do not pick TTLs by gut feel.** Derive them from acceptable staleness and measure change probability, DB load, hit rate, post-write deletion latency, and error rates. Reference prices and descriptions may tolerate brief staleness; permissions, checkout prices, and reservations require tighter guarantees.

### Correct Write Path per Scope

A common cache-aside pattern is **commit authoritative source, then invalidate cache**. With multi-node process caches and system-wide caches, understand which copies are affected. Deleting from Redis does not automatically purge Caffeine across JVMs.

~~~mermaid
sequenceDiagram
    participant W as Write Request
    participant D as Authoritative Source
    participant R as Redis
    participant A as Caffeine A
    participant B as Caffeine B
    W->>D: Update product 42
    D-->>W: COMMIT succeeded
    W->>R: DEL product:tenant7:42
    W->>A: Invalidate L1
    W->>B: Broadcast L1 delete event
    Note over A,B: Events can be delayed or fail
~~~

To avoid losing post-commit events, systems can use a **transactional outbox** with delivery, retries, and deduplication. Plain Redis Pub/Sub does not replay messages to disconnected subscribers. Even when deletion succeeds, a race can occur: **read old value → write new DB value → DEL cache → slow old read SETs old value back**. For data requiring immediate post-write accuracy, add stale-write guards, versioned keys, reconciliation, or direct authoritative reads by design.

## 10. Stampede Prevention and Memory Control by Scope

When a hot key expires, many concurrent misses can hit the authoritative source. Coordination capabilities depend on scope:

- **Within request:** Memoization eliminates duplicate reads across steps of the *same request*, but does not coordinate across independent requests.
- **Within process:** Caffeine `LoadingCache` or single-flight coalesces concurrent loads for the same key within **one JVM**; it does not coalesce across JVMs.
- **System-wide:** Multi-instance coordination is needed if concurrent misses pose a risk: shared-tier single-flight, carefully designed distributed locks, proactive refresh, or jittered TTLs. Distributed locks need timeouts, crash handling, and guards against overwriting newer values.
- **Within session:** Multiple browser tabs sharing a session can race to build copies; handle concurrency if session state mutates across parallel requests.

### Rough Capacity Budgeting

Suppose an average result is **5 KiB**, each instance retains **10,000 entries**, and the cluster has **8 instances**:

\[
\text{Estimated raw data size} = 5 \times 10{,}000 \times 8 = 400{,}000\ \text{KiB} \approx 390.6\ \text{MiB}
\]

This is only **ideal payload size**, excluding object overhead, keys, Caffeine internal structures, serializers, metadata, GC overhead, and additional copies. With a global cache, payload memory can be shared rather than multiplied per node, though overhead, replication, or backups still apply depending on topology. Always verify with **actual memory measurements**, not just key-count arithmetic.

Sessions can also grow unpredictably: active user count × per-session data size. Storing a few KB of temporary state is far safer than stuffing entire action histories or multi-page results into sessions.

## 11. Combining Multiple Scopes in One System

A large system may layer scopes, e.g., **request memo → Caffeine L1 → Redis L2 → authoritative source**. This is not a default for every endpoint; each layer should be added only to solve a measured cost.

~~~mermaid
flowchart LR
    Q["Request"] --> M["Request memo"]
    M -->|"miss"| L1["Instance Caffeine"]
    L1 -->|"miss"| L2["Shared Redis"]
    L2 -->|"miss"| DB["Authoritative source"]
    DB -->|"Populate"| L2
    L2 -->|"Populate"| L1
    L1 -->|"Populate"| M
~~~

**Read path:** On a miss, query the next layer; once retrieved, optionally populate closer layers per policy. **Write path:** After updating the authoritative source, invalidation must cover all copies capable of serving stale data—including node-level L1s and any reusable request/session entries.

Note: multi-tier caching **does not automatically guarantee read-your-writes**. If a request writes v7 while node B's L1 still holds v6, the user's next request routed to B can still see v6. If business requires writers to always see their latest writes, design explicitly for it—such as bypassing to the authoritative source briefly, pinning versions, or confirming invalidation before returning success.

**Do not mix personal data into a shared tier just because L2 exists.** If content varies by user or permissions, keys must isolate all dimensions and authorization checks must remain intact. Some data belongs strictly in request or session scope; extra layers can introduce bugs and operational complexity.

## 12. Practice: Choosing Scope for Four Data Types

Consider an e-commerce system with multiple Spring Boot instances, using Caffeine per JVM and Redis for cross-node sharing. Figures below are **assumptions for design practice**.

| Data | Access Pattern | Initial Recommended Scope | Key Policies |
| --- | --- | --- | --- |
| Public product info by tenant, locale | Very high reads, rare writes, shared across nodes | Global Redis; consider Caffeine L1 if measured beneficial | Tenant/locale keys; TTL and invalidation on product change |
| Static display config per deployment release | Very rare changes, heavily read on every node | Process Caffeine or in-memory loaded config | Explicit version and refresh on config change |
| Temporary shipping address draft before confirmation | Per session, lives across a few requests | Session, or account draft store if multi-device recovery needed | Expire, delete on completion, protect access, avoid bloat |
| Shipping fee calculation called repeatedly during one response | Repeated within one request; may depend on private inputs | Request memo first; widen only if sharing is proven | Key includes address/order/policy version; no private leak |

### Scenario A: Viewing a Product

1. Caller invokes **GET /products/42?locale=vi-VN** in tenant **t7**.
2. Service constructs key **product:v3:t7:42:vi-VN** and checks Redis (or L1 first if enabled).
3. On miss, service reads the authoritative source and populates the copy with an appropriate TTL.
4. When an admin edits the product, the service commits the authoritative source, then invalidates product keys and related lists.
5. Measure hit rate, p95/p99, origin queries, and invalidation lag to decide whether L1 is needed.

### Scenario B: User Permissions Change

A user just had report-viewing permissions revoked. If the report is cached per user in session or Redis with a long TTL, an existing cached copy does not mean the user is still authorized. **Verify permissions before returning**, and trigger refresh/invalidation on permission-change events; for sensitive points, query the authoritative permission store. Safety cannot be inferred solely from user-scoped keys.

### Scenario C: Saving an Order Draft

If the draft is only used while stepping through a wizard, session scope is reasonable. If users expect to resume a draft from phone to desktop or recover after session timeout, store the authoritative draft per account. Session can still cache part of it, but should not be the sole store.

### Scenario D: Scaling from 1 to 8 Instances

On one instance, Caffeine may deliver a very high hit rate. Once traffic spreads across 8 instances, keys load independently on each node; after updates, nodes risk serving different versions. You can add Redis L2, L1 invalidation events, or move fully to Redis. Base the choice on repeat-read counts, network cost, memory footprint, and allowed staleness—never blindly swap Caffeine for Redis.

## 13. Measuring by Scope and Validating Decisions

Wider scopes generally raise reuse potential, while also increasing copy consumers and invalidation complexity. Track both efficiency **and** correctness.

| Metric | Question to Answer |
| --- | --- |
| **Per-tier hits / misses** | How many loads do request memo, Caffeine, and Redis each save? |
| **p50, p95, p99 latency** | Do reduced origin queries actually help users, especially at the tail? |
| **Queries/sec and origin load** | How much DB/API load is eliminated, and are there expiry spikes? |
| **Per-instance memory & evictions** | Is process caching duplicating too much data? Is session storage growing too fast? |
| **Keys, bytes, Redis latency, timeouts** | Is the global tier becoming a bottleneck or new failure point? |
| **Copy age, invalidation lag, stale reads** | Are copies staying within the business-permitted staleness budget? |
| **Cross-scope / cross-tenant leaks** | Are there tests verifying user, tenant, session isolation, and permission checks? |

For example, an endpoint might show a **90%** hit rate in Caffeine on one instance, dropping to **45%** after scaling the cluster. This could reflect distributed traffic and insufficient per-node memory, or wrong keys, overly short TTLs, or low reuse. Break down metrics per tier and measure origin load before changing scope.

### Minimum Test Scenarios

1. **Same request:** Read the same key twice and verify only one origin load occurs per request; a new request must get a fresh memo.
2. **Two distinct sessions:** Same tenant, yet session A's data never appears in session B; test multiple tabs and logout.
3. **Two instances:** Read and mutate data via A, then read via B; verify consistency meets commitments even when invalidation events are delayed.
4. **TTL/eviction:** Actively test expiration and capacity pressure and observe reloads, rather than assuming hits.
5. **Redis/DB failure:** Confirm safe fallbacks, origin load caps, and no policy-violating stale responses.
6. **Permissions/tenants:** Test across users, tenants, versions, and locales on both cache hits and misses.

Never put high-cardinality user IDs or sensitive data directly into metric labels. Record aggregated labels like **cache name, tier, HIT/MISS result, error type, and business code** to avoid metric explosion and data exposure.

## 14. Decision Principles

Before implementing, document each cache with a brief contract:

~~~yaml
# Architectural illustration, not a direct Spring config file
data: product-summary
sourceOfTruth: product-service
scope: system-wide
consumers: all-product-api-instances
keyDimensions: [schemaVersion, tenantId, productId, locale]
maxStalenessGoal: 120s
ttl: 120s
invalidation: after-source-commit
capacityPolicy: bounded-memory-with-eviction
failurePolicy: bounded-fallback-to-source
observability: [hitRate, p95, sourceQps, invalidationLag]
~~~

Here `maxStalenessGoal` is a hypothetical design goal, **not a guarantee produced by TTL alone**. If strict post-write staleness bounds are required, check update lag, loader-vs-invalidation races, multi-tier caches, clocks, and failure handling.

For the same dataset, a similar setup might run at **process** scope if one instance suffices without sharing, or **request** scope if reuse exists only within one call. What matters is stating clearly why that scope fits **who shares the copy, its lifecycle, freshness, capacity, and deletion path**.

Pick the smallest scope that satisfies reuse needs and widen only when metrics prove beneficial. **Caffeine** excels at fast in-process reuse; **Redis** enables cross-instance sharing; **Spring Cache** expresses cache reads/writes cleanly at the application layer. Tools only deliver value when data boundaries are drawn accurately, the authoritative source is clear, and read, write, and invalidation paths are well controlled.
