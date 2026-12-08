# Correctness and Access Control When Using Caching

Caching temporarily stores previously read or computed data so subsequent requests can receive results faster. In an MVC application, caches can live in the browser, reverse proxy, application layer, query service, or database. Caching reduces query time and system load, yet it also creates an extra copy of data with its own lifecycle.

A cache is only useful if the returned data remains accurate for the request context and the caller is permitted to view it. If a cache key omits the tenant or user, two requests can receive each other's data. If the cache is not refreshed after updates, the UI can display outdated prices, statuses, or permissions. If a cache decides access rights instead of the authoritative system, permission revocations may not take effect on time.

Therefore, cache design must answer three questions: what data is stored, who is allowed to receive it, and when does the cached copy become invalid? Performance is only part of the contract.

## 1. Where Does Caching Sit in the MVC Flow?

A request typically flows through the Controller, application service/query service, repository, and finally the database. A cache can sit between the service and repository to reuse query results:

~~~mermaid
flowchart TD
    R[HTTP Request] --> C[Controller]
    C --> A[Application / Query Service]
    A --> P[Check permissions and context]
    P --> K{Cache hit?}
    K -->|Yes| V[Cached snapshot]
    K -->|No| D[Repository / Database]
    D --> W[Store snapshot in cache]
    W --> V
    V --> M[Map to ViewModel or Response DTO]
    M --> O[HTML / JSON Response]
~~~

A cache hit means the application found a stored copy matching the requested key. It does not prove the copy is still fresh or that the current caller is authorized to receive it. The Controller must still coordinate the right use case; the application layer must still enforce permissions and required business rules.

Common cache locations:

| Location | Commonly Stored Data | Scope of Impact |
|---|---|---|
| Browser cache | Static assets, certain HTTP responses | One browser or user |
| CDN/reverse proxy | Public, cacheable content | Multiple users |
| Application cache | Query results, configuration, projections | Single instance or multiple instances depending on backend |
| Distributed cache | Shared data such as Redis | Multiple application instances |
| Database buffer/cache | Data pages and internal DB results | Managed by the DBMS |

Each layer has its own rules for keys, expiration, validation, and invalidation. Do not assume evicting an application cache clears copies stored in a CDN or browser.

## 2. Cache Keys Must Describe the Full Data Context

A cache key identifies a stored and retrieved entry. If two requests can receive different results, their keys must differ—or the data must be filtered per request after retrieval from the cache.

For example, a product may differ by tenant:

- Tenant A has its own product name, price, and status.
- Tenant B may have a different price or visibility policy.
- Users within the same tenant may have different visibility scopes.

A key containing only productId is insufficient if IDs are not globally unique or if data varies by tenant.

A cache key may need the following dimensions:

| Context Dimension | When Must It Be Included in the Key? |
|---|---|
| Tenant/organization | Data is partitioned by tenant |
| User | Personalized output or per-user data scope |
| Permission group/visibility scope | Output varies by role or sharing scope |
| Resource ID | Data for a specific product, order, or account |
| Filters and sorting | List output depends on query parameters |
| Page and page size | Caching each paginated slice separately |
| Locale | Localized content or language-specific formatting |
| Data version | Separating stale and fresh copies by version |
| Feature flags or configuration | Output depends on runtime features or settings |

Not every cache needs every dimension. Identify which factors can vary the data and design keys accordingly. Including too little information causes data leaks or wrong responses; including everything lowers cache hit rates and inflates entry counts.

### 2.1. Partitioning by Tenant

For multi-tenant data, a basic key format is:

~~~text
product:{tenantId}:{productId}
~~~

Tenant ID must come from the authenticated context or a trusted server-side source. Never accept a client-supplied tenant value as proof the user belongs to that tenant. If a request passes a tenant parameter, authentication and authorization layers must verify the caller is allowed to act within that tenant before using it.

### 2.2. Personalized Data

If output depends on the user, keys can include user ID or a stable visibility scope:

~~~text
dashboard:{tenantId}:{userId}:{period}
~~~

If multiple users share identical output under a permission group, you can cache by group or defined sharing policy. However, user permissions can change; caching solely by role name may be insufficient if two users with the same role have different resource scopes.

### 2.3. Caching Lists and Filters

Two queries /products?category=book&page=0 and /products?category=tool&page=0 must have distinct keys. If URL parameter order differs while semantics match, normalize query criteria before constructing the key. Also canonicalize multi-value filter ordering so the same set of conditions does not generate multiple keys due to parameter ordering.

Never build keys via arbitrary string concatenation over unbounded input. Keys should have a clear structure, bounded length, and contain no tokens, passwords, or secrets.

## 3. Cache Keys Do Not Replace Access Control Checks

A severe security flaw is assuming users may read cached data simply because they know an ID or construct the right key. A cache is not an authorization boundary.

Two common organizational patterns:

1. Cache tenant-scoped shared data, then enforce per-request authorization checks before returning results.
2. Cache personalized results with keys capturing full user/visibility context plus invalidation policies when permissions change.

The first approach is usually easier to control when non-sensitive tenant snapshots can be cached and policy checks applied per request. The second can reduce computation costs but demands stricter keying and permission invalidation.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application Service
    participant Z as Authorization Policy
    participant C as Cache
    participant D as Database
    U->>A: Request to view product
    A->>Z: Check permissions for user, tenant, resource
    Z-->>A: Allow / deny
    alt Allowed
        A->>C: Read snapshot by tenant and resource
        alt Cache hit
            C-->>A: Snapshot
        else Cache miss
            A->>D: Read data
            D-->>A: Snapshot
            A->>C: Store snapshot
        end
        A-->>U: ViewModel / Response DTO
    else Denied
        A-->>U: 403 or 404 per policy
    end
~~~

This example checks permissions before accessing the cache. For resources where checking permissions requires reading the data, you can cache the underlying data and run the policy check after retrieving the snapshot—provided no content is returned until authorization passes.

### 3.1. Do Not Cache an Authorization Decision Too Long

Permissions can change when a user is removed from a group, a tenant revokes access, a document changes owner, or an administrator suspends an account. Caching allowed=true for a long window lets users keep accessing data after revocation.

If authorization decisions must be cached:

- Set a short TTL aligned with risk tolerance.
- Invalidate entries when membership or policies change.
- Embed a policy version or authorization epoch in keys if the system versions permissions.
- Re-verify permissions on sensitive operations or at command execution time.
- Never rely on cached permissions as the sole guard for high-sensitivity data.

Hiding a button in the View or returning canEdit=false in a DTO is purely UI guidance. Update endpoints must still verify permissions at execution time.

## 4. Spring Example: Caching Snapshots by Tenant

Suppose the application uses an immutable ProductSnapshot to present product details. The cache stores snapshots built by the query service, not JPA entities with lazy relationships or mutable state.

~~~java
import java.math.BigDecimal;

public record ProductSnapshot(
        long productId,
        long tenantId,
        String name,
        BigDecimal price,
        String currency,
        long version
) {
}
~~~

Cached reader bean:

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductReader {
    private final ProductReadRepository repository;

    public CachedProductReader(ProductReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "productSnapshot",
            key = "#p0 + ':' + #p1",
            unless = "#result == null"
    )
    public ProductSnapshot find(long tenantId, long productId) {
        return repository.findSnapshot(tenantId, productId).orElse(null);
    }
}
~~~

The key includes both tenantId and productId. #p0 and #p1 reference parameters by position, avoiding reliance on compiler parameter-name retention. unless evaluates after the method returns and prevents caching null results under Spring Cache semantics. If you use sync=true to coordinate concurrent loads for the same key, adhere to its restrictions—for example, do not combine it with unless on the same method under the Spring Cache contract. Exact coordination guarantees also depend on the cache provider.

Facade enforcing per-request permissions:

~~~java
@Service
public class ProductQueryFacade {
    private final ProductAccessPolicy accessPolicy;
    private final CachedProductReader cachedProducts;

    public ProductQueryFacade(
            ProductAccessPolicy accessPolicy,
            CachedProductReader cachedProducts
    ) {
        this.accessPolicy = accessPolicy;
        this.cachedProducts = cachedProducts;
    }

    public ProductSnapshot getFor(
            CurrentUser user,
            long tenantId,
            long productId
    ) {
        accessPolicy.requireCanRead(user, tenantId, productId);
        return cachedProducts.find(tenantId, productId);
    }
}
~~~

In this example, tenantId must be resolved from the authenticated tenant context, and the policy must verify the user has rights within that tenant. The repository must also query by both tenantId and productId so it can never retrieve another tenant's record by mistake. Never accept an arbitrary client-supplied tenant ID without verification.

Extracting CachedProductReader into a separate bean also ensures calls route through the Spring proxy. Spring Cache relies on proxies in standard configurations; calling another @Cacheable method within the same instance (self-invocation) bypasses the interceptor and skips caching.

### 4.1. Cache Data or Cache ViewModels?

Business/query snapshots are often reusable across multiple screens and APIs. ViewModel caches may include localized labels, UI flags, or personalized content, so keys require additional locale and user dimensions. Before caching a ViewModel, ensure the key covers every factor affecting output and never exposes private data to another user.

For data with mutable visibility permissions, it is generally safer to cache properly partitioned base data, then run policy checks and construct ViewModels per request. Never cache personalized HTML/JSON directly in a CDN or shared cache without proper privacy configuration.

## 5. Freshness: How Current Is the Cached Copy?

Caches can serve stale data after the primary source updates. Freshness defines the time window or condition under which the application accepts cached copies.

Common policies:

| Policy | How It Works | Suitable When |
|---|---|---|
| TTL (time to live) | Entry expires automatically once time elapses | Data changes infrequently |
| Invalidation | Deletes entry when source data changes | Stale window must be minimized |
| Write-through | Updates cache inline with the write flow | Cache must reflect updates after successful writes |
| Refresh-ahead | Refreshes before expiration | Hot data with high reload cost |
| Stale-while-revalidate | Briefly serves stale data while refreshing | Bounded staleness is acceptable |
| Versioned key | Increments version to read a fresh key namespace | Avoiding reuse of old cache entries after changes |

TTL is a time bound, not a freshness guarantee. If a product changes price right after a 30-minute TTL entry is cached, users can still see the old price for nearly 30 minutes without explicit invalidation.

Match acceptable staleness to the data:

- Avatars or rarely changing content can tolerate longer TTLs.
- Product catalogs can tolerate short delays with an invalidation workflow.
- Checkout prices, balances, inventory, or permission states typically require authoritative reads/checks right before sensitive operations.

Do not apply one global TTL across all data merely for configuration simplicity.

## 6. Cache-Aside and Updating Data

Cache-aside (lazy loading) is the typical pattern:

1. Read cache by key.
2. On hit, return cached data.
3. On miss, read from the data source.
4. Store result in cache with a TTL.
5. Return data.

On update:

1. Write changes to the data source.
2. After transaction commit, delete or refresh affected cache keys.

~~~mermaid
flowchart TD
    R[Read request] --> K{In cache?}
    K -->|Yes| H[Return cached data]
    K -->|No| DB[Read database]
    DB --> SET[Store in cache with TTL]
    SET --> OUT[Return result]
    W[Update request] --> TX[Database write transaction]
    TX --> COMMIT{Commit succeeded?}
    COMMIT -->|No| ERR[Return error, keep old cache]
    COMMIT -->|Yes| INV[Emit invalidation signal]
    INV --> DEL[Delete related keys]
~~~

If you delete cache entries before the database transaction commits and the transaction fails, subsequent requests can reload stale data and re-cache it. Deleting post-commit reduces that risk. Still, in multi-instance setups or under concurrent reads, race conditions between loading and invalidation must be handled.

### 6.1. Invalidate Only After Commit

You can publish an application event inside the transaction and process invalidation during the AFTER_COMMIT phase:

~~~java
public record ProductChanged(long tenantId, long productId) {
}
~~~

Update service:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {
    private final ProductRepository products;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository products,
            ApplicationEventPublisher events
    ) {
        this.products = products;
        this.events = events;
    }

    @Transactional
    public void rename(long tenantId, long productId, String newName) {
        Product product = products.findForUpdate(tenantId, productId)
                .orElseThrow(ProductNotFoundException::new);
        product.rename(newName);
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}
~~~

Post-commit cache eviction listener:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(ProductChanged event) {
        Cache cache = cacheManager.getCache("productSnapshot");
        if (cache != null) {
            cache.evict(event.tenantId() + ":" + event.productId());
        }
    }
}
~~~

This illustrates invalidation within one application and one cache manager. ProductRepository.findForUpdate needs locking or concurrency control fitting business rules; the listener does not replace the write transaction.

TransactionalEventListener(AFTER_COMMIT) only processes events in-process. If the process terminates right after commit before the listener completes, or if multiple instances maintain separate local caches, some instances can retain stale copies. For high-reliability invalidation across services/instances, use durable messaging or a Transactional Outbox to publish events post-commit with retry support.

### 6.2. Race Between Cache Miss and Invalidation

A subtle race condition:

1. Request A experiences a cache miss and starts reading the old record from the database.
2. Request B updates the record, commits, and evicts the cache key.
3. Request A finishes its stale query after B evicted the key.
4. Request A writes the stale value into the cache after invalidation.

The cache now holds stale data despite invalidation having run. TTL caps how long the stale copy persists, but does not prevent the race.

Ways to reduce risk:

- Embed version/generation numbers in keys or entries so stale reads cannot overwrite the current namespace.
- Coordinate reads/writes via locks or provider mechanisms if load allows.
- Perform conditional cache updates guarded by version.
- Keep TTLs short for freshness-sensitive data.
- For critical decisions, read from the authoritative source instead of relying on the cache.

No single strategy fits all data. Define acceptable staleness windows and fallback behavior when invalidation fails.

## 7. Multiple Instances and Distributed Caches

An instance's local in-memory cache does not automatically synchronize with other instances:

~~~mermaid
flowchart TD
    subgraph A[Instance A]
        CA[Local Cache A]
        SA[Spring MVC A]
    end
    subgraph B[Instance B]
        CB[Local Cache B]
        SB[Spring MVC B]
    end
    SA --> CA
    SB --> CB
    CA -. Does not auto-sync .- CB
    CA --> DB[(Database)]
    CB --> DB
~~~

If an update hits instance A and only evicts local cache A, instance B keeps serving stale data. Three common solutions:

1. Use a shared distributed cache so instances read the same namespace and share invalidation.
2. Broadcast invalidation events to every instance holding a local cache.
3. Use versioned keys or TTLs to bound reuse of stale copies.

A distributed cache enables data sharing, yet does not magically solve all consistency issues. Configure serializers, timeouts, eviction policies, key partitioning, authenticated connections, and behavior when the cache backend is unreachable.

If the cache backend fails, the application needs a clear policy:

- Fall back to the database for manageable loads.
- Bypass the cache and proceed with the authoritative source.
- Reject the operation if permissions or correctness cannot be verified.
- Cap fallback concurrency so a cache outage does not overload the database.

Never let a cache outage cascade into a full outage from unrestricted database stampedes.

## 8. Caching Sensitive Data and HTTP Responses

Caches can store personal data, payment details, profiles, or private documents. Define where data lives, who can access it, retention duration, and deletion mechanics.

### 8.1. Browser and Shared Proxy Caches

HTTP caching provides directives such as Cache-Control: private, public, no-store, max-age, and s-maxage. Choose directives by sharing scope:

- public allows shared caches to store the response if other HTTP rules permit.
- private restricts caching to the client's private cache, forbidding shared caches.
- no-store forbids any cache from storing the response.
- no-cache does not mean "do not store"; it requires revalidation before reusing a stored copy.

Responses containing account data, payment info, or permission-gated content typically need private or no-store depending on risk. Never mark personalized responses public just for speed.

### 8.2. Application/Distributed Caches

For server-side caches:

- Store only fields truly required.
- Never store passwords, access tokens, or authentication secrets in business caches.
- Restrict TTLs and access controls on the cache backend.
- Secure network transport and credentials to Redis or cache services.
- Delete user/tenant cached data upon account deletion or data retention termination.
- Avoid logging sensitive cache keys or values.

A cache is an additional data store. Deleting data from the database while forgetting to purge caches can leave deleted data accessible.

## 9. Cache Stampede, Penetration, and Avalanche

Caches can add system stress when many requests suffer cache misses together.

### 9.1. Cache Stampede

A hot key expires. Hundreds of concurrent requests miss simultaneously and query the database to rebuild the entry, causing a load spike right when caching is needed most.

Mitigations:

- Single-flight/request coalescing: only one task loads a key while concurrent callers wait for the result.
- Refresh-ahead: refresh entries shortly before expiration.
- TTL jitter: add random offsets so keys do not expire simultaneously.
- Stale-while-revalidate when business rules allow serving stale data during refresh.
- Concurrency limits and timeouts on loader tasks.

Spring @Cacheable's sync attribute can coordinate loading for the same key within cache provider capabilities, though it restricts combining attributes and not every provider implements a distributed lock. Do not assume it prevents multiple JVMs from loading the same key simultaneously.

### 9.2. Cache Penetration

Clients repeatedly request nonexistent IDs. No cache entry exists, so every request hits the database. Attackers can generate random IDs to bypass the cache.

Mitigations:

- Validate IDs and input ranges before querying.
- Use short-TTL negative caching for missing results where appropriate.
- Apply rate limiting and monitor anomalous request patterns.
- Consider Bloom filters for large ID sets and fitting workloads.
- Never cache technical or authorization errors in ways that leak data.

### 9.3. Cache Avalanche

Many keys expire at once or the cache backend loses data, driving a surge of requests straight to the database.

Mitigations:

- TTL jitter.
- Bounded warm-up for hot data.
- Concurrency-limited fallbacks.
- Circuit breakers and bulkheads around cache/database access.
- Monitoring hit/miss rates and data source load.

## 10. Negative Caching and Errors

Caching "not found" results briefly can reduce repeated queries for missing IDs. However, clearly distinguish:

- Resource genuinely does not exist.
- User lacks permission to view the resource.
- Database or dependent service is failing.
- Malformed request.

Never cache arbitrary exceptions as empty results. If the database hits a transient error and the app caches null, subsequent requests keep getting "not found" even though data exists. If a 403 decision is cached per user, newly granted permissions will not take effect until expiration.

Negative entries need short TTLs, properly scoped keys, and invalidation when resources are created or permissions change. Never leak the existence of cross-tenant resources through distinct error handling or timing side channels.

## 11. Caching in Spring: Updates and Eviction

Spring Cache provides core annotations:

| Annotation | Meaning |
|---|---|
| @Cacheable | Reads cache; on miss invokes method and stores result |
| @CachePut | Always invokes method and updates cache with result |
| @CacheEvict | Removes a key or clears the whole cache |
| @Caching | Combines multiple cache operations |
| @EnableCaching | Enables annotation-driven caching |

@CacheEvict can be used for simple operations:

~~~java
@CacheEvict(
        cacheNames = "productSnapshot",
        key = "#p0 + ':' + #p1"
)
public void evictProduct(long tenantId, long productId) {
    // Method body can be empty; the interceptor performs eviction.
}
~~~

However, avoid placing eviction casually before the write transaction commits. Ordering between transaction interceptors and cache interceptors, cache manager settings, and commit timing all affect correctness. For post-commit invalidation, an AFTER_COMMIT event listener or transaction-aware cache integration is usually clearer.

Notes when using annotations:

- Methods must be invoked via the Spring proxy for interceptors to run in standard proxy configurations.
- Self-invocation bypasses the proxy and skips cache annotations.
- Cache keys must explicitly capture all parameters affecting output.
- unless evaluates after method return; condition evaluates before method invocation.
- Cache provider configuration determines support for TTL, serialization, atomicity, and synchronization.
- Never cache results depending on SecurityContext unless the key includes or re-verifies that context.

## 12. Caching and Business Consistency

Not all data requires strong consistency. Classify data by the consequences of users seeing stale values:

| Data | Stale Tolerance | Approach |
|---|---|---|
| Images, static content | Usually high | Long TTL, versioned URLs |
| Catalogs and product descriptions | Short window acceptable | TTL + invalidation |
| Summary reports | Depends on report point-in-time | Snapshots with explicit generation timestamp |
| Catalog display prices | Short staleness if disclosed | Refresh/invalidation; re-verify at checkout |
| Pre-checkout inventory | Low | Read/reserve in transaction or conditional update |
| Balances and transactions | Very low | Authoritative data source and transaction control |
| Access permissions | Risk-dependent | Re-check per request/command; permission invalidation |

A UI may display cached data for fast responsiveness, yet critical writes must re-verify at execution time. For instance, showing cached stock on a product page never means order placement can decrement stock from that cached number without checking the database.

If a product embraces eventual consistency, disclose the last-updated timestamp or "syncing" status when meaningful to users. Never present a stale snapshot as guaranteed live state.

## 13. Versioned Caching and Scoped Eviction

For frequently changing data, embed a version in the key:

~~~text
product:{tenantId}:{productId}:v{version}
~~~

When data updates from version 8 to 9, new requests read version 9 and ignore version 8. Old entries expire naturally via TTL. This reduces reliance on deleting every stale key, though it requires a reliable source for the current version and may add metadata to synchronize.

For list caches, changing one product can invalidate many keys across categories, filters, sorts, and pages. Common strategies:

- Evict an entire tenant- or category-scoped namespace when key count is small.
- Maintain tags/indexes tracking keys dependent on a resource.
- Use a tenant- or type-level generation/version counter.
- Use short TTLs when exact dependent keys cannot be enumerated cleanly.

Avoid calling allEntries=true on large caches on every write if wiping the whole cache triggers a miss storm. Scope invalidation to actual dependencies.

## 14. Testing Cache Correctness and Access Control

Test caches across hits, misses, expirations, invalidations, and callers with different permissions.

1. **Key isolation:** the same resource ID across two tenants produces two distinct entries.
2. **User isolation:** different users never receive each other's personalized ViewModels.
3. **Authorization on hit:** requests with revoked permissions are still denied even on a cache hit.
4. **Authorization on miss:** unauthorized requests do not leak data via responses or cache keys.
5. **Cache invalidation:** successful updates stop stale entries from being served.
6. **Rollback:** failed transactions never leave uncommitted data reflected in cache.
7. **Race:** concurrent cache miss and update do not persist stale data beyond freshness policy.
8. **TTL:** entries expire per provider configuration.
9. **Negative caching:** not-found entries do not hide newly created resources after invalidation.
10. **Backend outage:** fallbacks or errors stay bounded and do not overload the database.
11. **Multi-instance:** invalidation reaches instances or shared namespaces as designed.
12. **Sensitive data:** keys, values, and logs exclude tokens or unnecessary secrets.

Example testing the facade when data may be cached:

~~~java
@Test
void authorizationIsCheckedEvenWhenSnapshotMayBeCached() {
    CurrentUser user = new CurrentUser(25L);
    when(accessPolicy.requireCanRead(user, 7L, 42L))
            .thenThrow(new AccessDeniedException("Not allowed"));

    assertThrows(
            AccessDeniedException.class,
            () -> facade.getFor(user, 7L, 42L)
    );

    verify(cachedProducts, never()).find(7L, 42L);
}
~~~

This test verifies the facade checks permissions before calling the cached reader bean. Integration tests should use a real cache provider or equivalent setup to verify keys, TTL, serialization, and invalidation.

## 15. Observing Caches in Runtime

Cache metrics reveal whether caching helps or introduces faults:

- Hit rate and miss rate per cache name.
- Entry counts, evictions, and expirations.
- Cache read latency and source load latency.
- Cache backend error, timeout, and reconnect rates.
- Concurrent loads for the same key.
- Invalidation counts, event publish/receive latency, and event handling errors.
- Entry sizes and total memory consumption.

Do not optimize hit rate alone. A cache with a high hit rate that returns stale data or leaks across users is a broken cache. Monitor freshness, authorization failures, invalidation errors, and version skew alongside performance.

Mask or normalize logged keys if they contain sensitive identifiers. Use low-cardinality labels on metrics; never put arbitrary userId or resourceId values in labels, as that creates huge time-series counts.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Key contains only resource ID in multi-tenant systems | Can serve another tenant's data | Include tenant in both key and query |
| Using client-sent tenant ID without verification | Cross-tenant access | Resolve tenant from trusted context and check membership |
| Cache hit skips authorization | Users retain access after revocation | Enforce per-request auth or tightly versioned/TTL permission caches |
| Caching personalized responses as public | Shared proxies/CDNs serve wrong users | Use private/no-store appropriately |
| Relying on long TTLs alone for freshness | Stale data persists too long | Use invalidation or versioned keys |
| Evicting before transaction commit | Cache reloads pre-commit stale data | Invalidate post-commit |
| Assuming AFTER_COMMIT guarantees multi-instance sync | Other local caches keep stale data or crash drops event | Distributed invalidation or transactional outbox |
| Caching mutable/lazy entities | Unexpected mutations, N+1, or session errors | Cache immutable snapshots/DTOs |
| Treating sync=true as a distributed lock | Multiple JVMs can still load concurrently | Check provider guarantees or use proper coordination |
| Caching all exceptions and nulls | Transient outages turn into persistent misses | Distinguish not-found from system errors with separate TTLs |
| Unbounded fallback on cache outage | Database melts down during cache outage | Bulkheads, rate limits, circuit breakers |
| Cache keys containing tokens or secrets | Secrets leak into logs/metadata | Use non-sensitive identifiers and secure the backend |

## 17. Safe Cache Design Checklist

Before enabling caching for an MVC use case, confirm:

- What data is cached, and what remains the authoritative source?
- Which tenant, user, role, locale, filter, or version dimensions affect output?
- Do keys distinguish every context producing different output?
- Do tenant and user contexts originate from authenticated sources?
- Is authorization verified on every cache-hit request rather than bypassed by the cache?
- Is the data freshness-sensitive, and what is the maximum tolerable staleness?
- Do database writes trigger post-commit invalidation?
- Are races between cache misses and invalidations addressed?
- Do multiple instances share a cache or reliably receive invalidations?
- How are negative caching, stampedes, and backend outages handled?
- Do HTTP responses carry proper directives for personalized data?
- Does the cache store only immutable snapshots and strictly required fields?
- Do tests cover tenant isolation, revoked permissions, rollbacks, and races?
- Do metrics track freshness, invalidation errors, and hits/misses without exposing data?

Caching eliminates duplicate work, yet every entry is a replica with an access scope and validity lifetime. In MVC, define the data context before building keys, verify permissions before returning results, and tie invalidation to committed writes. For sensitive operations such as payments, inventory, or permission changes, always re-verify against the authoritative source. Designed this way, caching speeds up the application without corrupting data or widening access unintentionally.
