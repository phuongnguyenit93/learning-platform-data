# Caching Business Data and Presentation Data

In a **MODEL_VIEW_CONTROLLER (MVC)** web application, a request typically reads data from a data store, passes it through the application layer, and builds a ViewModel or response to return to the browser. When multiple requests repeat the same read, the application may query the database, call external services, compute results, or render identical content repeatedly. **Caching** keeps reusable results so subsequent reads reduce response latency and downstream load.

Caches can store business data such as product details, catalogs, or configuration; they can also store presentation data such as ViewModels, aggregated results, HTML fragments, or HTTP responses. These two categories differ in lifecycle, consistency requirements, and user scope. Choosing the wrong data or cache key can cause the UI to display stale information, leak data across users, or base business operations on outdated state.

This lesson explains how to distinguish business data caching from presentation data caching, caching layers in MVC applications, read/write strategies, TTL and invalidation, staleness control, cache stampede mitigation, cache key security, and implementation using Spring Cache and Redis.

## 1. What Problem Does Caching Solve?

A cache stores a copy of previously computed or read results so subsequent accesses retrieve them faster. Instead of every request hitting the database or external services, the application checks the cache first. If valid matching data exists, the application reuses it; otherwise, it loads from the primary source and may populate the cache.

Examples:

- A product catalog page receives heavy traffic while data changes only a few times per day.
- A navigation menu is constructed from configuration shared across many requests.
- A product detail page combines data from multiple tables and a reviews service.
- A dashboard counts orders by status—an expensive computation that does not need millisecond-fresh updates.
- A ViewModel produces identical content across many requests with the same language and permission scope.

Caching can reduce:

- Database queries or dependent service calls.
- Network latency between components.
- CPU spent on repeated calculations and data transformations.
- Response construction time when a prebuilt representation can be reused.
- Peak load on backend systems when many users read the same data.

Caching also carries costs: memory, serialization, key management, synchronization, invalidation, operating Redis or a cache server, and the risk of stale data. Caching does not automatically make an application faster if data is rarely reused or cache lookup costs exceed source reads.

## 2. Distinguishing Business Data Caching from Presentation Data Caching

### Business Data Caching

Business data caching stores data close to the domain model or business read results, often shared across multiple use cases. Examples:

- Product details, list prices, or catalogs.
- Tax configuration, shipping rules, or lookup tables.
- Public organization profiles.
- Permission or policy lookups when backed by an appropriate update strategy.
- Slowly changing reference data such as countries, currencies, or status lists.

Business caches must be designed around data semantics and freshness. If prices, inventory, or order statuses change frequently and affect write decisions, do not rely on a stale cached copy as the final authority to confirm transactions.

### Presentation Data Caching

Presentation data caching stores results prepared for a specific View or response. Examples:

- Product detail page ViewModel.
- Paginated and sorted product lists.
- Aggregated results for a dashboard.
- HTML fragments or navigation menu markup.
- Locale-formatted JSON responses.

Presentation caches can depend on many factors beyond business data: language, time zone, permissions, roles, tenant, filters, pagination, themes, or feature flags. If the cache key omits factors affecting output, users may receive the wrong representation or see data they are not authorized to access.

### Comparison

| Criterion | Business Data Cache | Presentation Data Cache |
|---|---|---|
| Contents | Domain-near data or read projections | ViewModels, DTOs, fragments, or responses |
| Consumers | Reusable across multiple use cases | Typically tied to a screen or response contract |
| Dependencies | ID, tenant, data version, domain state | Source data plus locale, permissions, filters, sort, page, and UI config |
| Lifecycle | Governed by business data update policies | Governed by acceptable UI staleness |
| Primary Risk | Making business decisions using stale domain data | Rendering wrong content, mixing users, or leaking data |
| Example | `product:42` | `product-detail:42:vi-VN:public:v3` |

Technically, the two groups are not strictly disjoint. A projection can serve both as a business read result and as input to build a ViewModel. What matters is identifying who uses the data, what factors it depends on, and what consistency is required.

## 3. Where Does Caching Live in MVC Architecture?

A web application can employ multiple cache layers. They serve different purposes and do not replace one another.

```mermaid
flowchart TD
    U[Browser] --> B[Browser cache / HTTP cache]
    B -->|Cache miss or revalidate| W[Web server / reverse proxy]
    W --> C[Controller]
    C --> A[Application / Query Service]
    A --> L1[In-memory cache]
    L1 -->|Miss| L2[Distributed cache: Redis]
    L2 -->|Miss| R[Repository / ORM]
    R --> D[(Database)]
    D --> R
    R --> L2
    L2 --> L1
    L1 --> A
    A --> VM[ViewModel / Response DTO]
    VM --> V[View / Serializer]
    V --> B
```

This diagram is a conceptual model; a request does not necessarily pass through all layers. For example, an HTTP cache can serve a response without invoking the Controller; an application service cache can return a projection before the repository queries the database.

### Common Layers

| Layer | Location | Example | Scope |
|---|---|---|---|
| Browser cache | Browser | CSS, JavaScript, images, responses with cache headers | Single browser/user |
| HTTP/reverse proxy cache | CDN or proxy | Public pages, images, public GET responses | Can be shared across users |
| Application cache | Service or query layer | Reference data, projections | Single instance or multi-instance |
| Distributed cache | Redis/Memcached | Data shared across instances | Application cluster |
| ORM first-level cache | Persistence context/session | Entities loaded within transaction/session | Single persistence context |
| ORM second-level/query cache | ORM/provider | Entities or query results per configuration | Shareable across sessions in the system |

Do not enable every cache layer by default. Each layer needs a clear goal, expiration policy, and update strategy.

## 4. Choosing Which Data Is Worth Caching

Data suited for caching usually exhibits one or more characteristics:

- Read far more frequently than written.
- Expensive to read or compute.
- Many requests need the exact same result.
- Data changes are detectable and can be invalidated.
- The application tolerates a window where cached data lags behind the latest update.

Before caching, measure:

1. Which requests are slow, and how much time goes to database, external services, CPU, or rendering?
2. Is the exact same data read repeatedly?
3. Will the expected hit rate justify caching overhead?
4. When data changes, must the cache update immediately, or is bounded staleness acceptable?
5. Does the data depend on user, tenant, or permissions?
6. Can the system continue operating on cache misses or cache server outages?

Do not cache merely because a method is called often. If the query is already very fast, data rarely repeats, or cache keys have huge cardinality, caching can add complexity without meaningful gains.

## 5. Cache-Aside (Lazy Loading)

Cache-aside is the standard application pattern: the application checks the cache first; on a miss, it reads the primary source, writes the result into the cache, and returns it.

```mermaid
sequenceDiagram
    participant C as Controller/Service
    participant Cache as Cache
    participant DB as Database

    C->>Cache: GET product:42
    alt Cache hit
        Cache-->>C: Product snapshot
    else Cache miss
        Cache-->>C: Not found
        C->>DB: SELECT product 42
        DB-->>C: Product data
        C->>Cache: SET product:42 + TTL
    end
    C-->>C: Return result to use case
```

Advantages:

- Only data actually requested enters the cache.
- The application explicitly controls when to load and when to write the cache.
- The cache can be flushed or lost while authoritative data remains in the database.
- Easy to apply to query services and read repositories.

Disadvantages:

- The first read after a miss still queries the primary source.
- Multiple concurrent misses can load the same data simultaneously.
- The application must manage invalidation on updates.
- A brief window of stale cache can occur after database commits.

### Cache-Aside Example with Spring Cache

```java
@Service
class ProductQueryService {

    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#productId")
    public ProductViewData getProduct(String productId) {
        return repository.findViewDataById(productId)
                .orElseThrow(ProductNotFoundException::new);
    }
}
```

When the key exists in the cache, Spring Cache returns the stored value without invoking the method body. On a miss, the method executes and the result is stored per the cache manager configuration. This example assumes `ProductViewData` is an immutable DTO suited for serialization/caching; do not store managed JPA entities with lazy proxies by default.

Spring Cache uses proxies/interceptors in typical configurations. Calling a `@Cacheable` method from another method on the same instance (self-invocation) usually bypasses the proxy, so the annotation may not apply. Call through a proxied bean or use the explicit cache API when needed.

## 6. Read-Through, Write-Through, and Write-Behind

Beyond cache-aside, other strategies exist. Naming varies slightly across cache products, but the general concepts are:

| Strategy | On Read | On Write | Characteristics |
|---|---|---|---|
| Cache-aside | App checks cache; on miss reads source | App writes source, then updates/evicts cache | Flexible; app manages the cache |
| Read-through | Cache invokes loader on miss | Writes handled by another strategy | Loading logic integrated into cache layer |
| Write-through | Reads from cache once populated | Writes through cache and updates source synchronously | Simple for callers but must coordinate durability and errors |
| Write-behind/write-back | Reads from cache | Cache accepts write first, updates source asynchronously | Can reduce write latency but carries data loss risk and high complexity |

### Read-Through

Read-through fits when the cache layer has a loader to fetch data automatically on a miss. The caller only requests a read; the cache decides when to call the source. This reduces boilerplate, though you must understand your cache product's loader mechanics, timeouts, errors, and concurrency behavior.

### Write-Through

Write-through updates the cache and data source as part of the write operation. However, when the database and cache are separate systems, do not assume a simple write creates an atomic transaction across both. Define what happens if the database write succeeds while the cache update fails or vice versa.

### Write-Behind

Write-behind defers writes to the primary data store. It can help in high-throughput systems with dedicated durability mechanisms, yet it is not a safe default for critical business data. If the cache loses data before flushing to the database, updates are lost. It requires durable queues, retries, ordering, and monitoring.

For most standard MVC applications, cache-aside combined with post-commit invalidation is easier to reason about and control.

## 7. Caching Business Data

Business caches should hold well-defined data reusable across use cases. For instance, public product info can be cached by `productId` and data version.

```java
public record ProductSnapshot(
        String id,
        String name,
        String description,
        String categoryId,
        String currency,
        long version
) {}
```

A snapshot is a read-only representation; it is not an ORM-managed entity. When a use case modifies a product, the application service still loads or verifies the latest entity and applies domain behavior.

### Do Not Base Critical Transactions on Stale Cache

Data such as inventory, account balances, quotas, checkout prices, or payment status directly affects transaction correctness. Caches can serve initial displays, but before committing, verify against the authoritative source with proper transactions, locking, or constraints.

For example, a product page may display stock counts from a cache delayed by a few seconds. When a user places an order, the service must check and reserve/decrement inventory consistently in the backend—never rely solely on the cached quantity to guarantee an order can be fulfilled.

### Caching Reference Data

Lists of countries, currencies, product categories, or rarely changing settings are better candidates. You can configure longer TTLs and evict entries when administrators update configuration.

## 8. Caching ViewModels and Presentation Data

Caching ViewModels reduces aggregation, formatting, or multi-query costs for a screen. However, ViewModels frequently depend on user context and display settings.

For instance, a public overview page might combine:

- Product name and description.
- Category name.
- Localized status label.
- Total review count.
- Image URLs.

If identical content is displayed to many users, you can cache the ViewModel by product ID and locale. But if the ViewModel contains `showEditButton`, customer-tier pricing, or tenant-restricted data, the cache key must reflect that scope—or the data should not be shared in a common cache.

### Example: Caching a ViewModel by Locale

```java
@Service
class ProductPageService {

    @Cacheable(
        cacheNames = "productPages",
        key = "#productId + ':' + #locale.toLanguageTag()"
    )
    public ProductPageViewModel getPage(
            String productId,
            Locale locale) {
        ProductSnapshot product = productQuery.getProduct(productId);
        return pageMapper.toViewModel(product, locale);
    }
}
```

This works when content does not depend on per-user privacy rules. If tenant pricing, role-based content, or feature flags apply, include them in the key or separate personalized sections from shared sections.

### Cache Fragments Instead of Full Pages

A page often mixes public content and personalized content. Rather than caching the entire HTML page, cache the public navigation menu or category list while rendering account details per request. This lowers the risk of serving one user's content to another.

## 9. Cache Key Design

A cache key identifies a stored entry. Keys should:

- Include a namespace separating data types.
- Contain the resource or query identifier.
- Capture every factor that alters the output.
- Follow a canonical format so equivalent inputs yield the same key.
- Exclude secrets or sensitive personal data.

Examples:

| Data | Candidate Key |
|---|---|
| Product snapshot | `product:v2:{productId}` |
| Public localized list | `catalog:list:{locale}:{category}:{page}:{sort}` |
| Per-tenant dashboard ViewModel | `dashboard:{tenantId}:{period}:{locale}` |
| Role-based navigation menu | `navigation:{role}:{locale}:v3` |
| Regional tax configuration | `tax-config:{region}:{version}` |

If output depends on `tenantId`, `locale`, `role`, `currency`, `page`, `size`, `sort`, filters, or feature flags, the key must capture those variables. Normalize filter order and encoding so equivalent requests map to the same key.

### Never Put Sensitive Data into Keys

Avoid raw emails, phone numbers, access tokens, or session IDs in cache keys. Keys may appear in cache admin dashboards, logs, or metrics. When partitioning by user, use non-sensitive internal IDs or properly normalized and protected identifiers.

### Key Cardinality

If keys incorporate unbounded free-form parameters, the cache can accumulate vast numbers of rarely reused entries. Caching every URL with random query parameters or timestamps lowers hit rates and swells memory. Include only factors that genuinely change output and normalize defaults.

## 10. TTL and Data Freshness

**TTL (time to live)** is how long a cache entry is retained before expiring. TTL bounds how long data can remain stale if explicit invalidation fails or does not occur.

TTL alone does not guarantee fresh data. If the database updates right after the cache is populated, the cache continues serving the old entry until evicted or expired.

Reference policy examples:

| Data Category | Sample TTL | Rationale |
|---|---:|---|
| Rarely changing catalogs | Minutes to hours | Low write frequency, high read frequency |
| Public product details | Tens of seconds to minutes | Brief staleness is acceptable |
| Dashboard ViewModels | Tens of seconds to minutes | Expensive aggregations refreshed periodically |
| Static filters / countries | Hours or longer | Rarely modified |
| Access permissions | Short or tied to policy version | Revocations must take effect promptly |
| Balances or inventory for commits | Do not rely on cached TTL for final decisions | Authoritative check required at write time |

These intervals are starting points for discussion only. Real TTLs must reflect update rates, staleness tolerance, system load, and business requirements.

### Fixed TTL and Jitter

If thousands of keys are created together with identical TTLs, they can expire simultaneously and trigger a load spike on the database. Add small random jitter to TTLs to spread out expirations.

### Stale-While-Revalidate

For public data without strict immediacy requirements, you can serve a stale cached entry briefly while a background task refreshes the data. This lowers latency and prevents multiple requests from blocking on the refresh. Define the maximum acceptable stale window clearly and avoid applying it casually to sensitive data or critical transactions.

## 11. Invalidation When Data Changes

Cache invalidation removes or updates cached entries when the underlying source changes. It is typically the hardest aspect of cache design.

Common strategies:

1. **TTL-based:** let entries expire naturally. Simple to implement, but serves stale data until TTL elapses.
2. **Explicit eviction:** delete affected keys after updating or deleting data.
3. **Update-in-place:** write the new value to the cache after updating the source.
4. **Versioned keys:** embed a version in the key; new data uses a new key while old keys expire naturally.
5. **Event-driven invalidation:** publish an event post-commit so instances delete or update cached entries.

### Example: Evicting Cache After Update

```java
@Service
class ProductCommandService {

    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(String productId, String newName) {
        Product product = repository.findById(productId)
                .orElseThrow(ProductNotFoundException::new);

        product.rename(newName);
        events.publishEvent(new ProductChanged(productId));
    }
}
```

```java
@Component
class ProductCacheInvalidator {

    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache != null) {
            cache.evict(event.productId());
        }
    }
}
```

This example illustrates post-commit invalidation within a single Spring application. It assumes the cache key equals `productId`. If keys include versions, locales, or tenants, evict the exact affected keys or use versioning/tagging. `AFTER_COMMIT` prevents evicting when transactions roll back; however, it does not guarantee durable delivery if the process crashes right after commit. For critical invalidation across multiple services or instances, consider a transactional outbox or durable event mechanism.

### Why Not Evict Before Commit?

If you delete from the cache before committing the database transaction, another request can observe a cache miss, read pre-commit stale data from the database, and repopulate the cache with old data. When the first transaction commits, the cache retains the stale entry. Invalidation timing and concurrent reads must be designed carefully.

Even post-commit eviction has a narrow race window between commit and invalidation execution. Where strict consistency is required, use versioned keys, transaction/outbox synchronization, or read directly from the authoritative source for critical actions.

## 12. Cache Stampede, Penetration, and Avalanche

### Cache Stampede

A stampede occurs when a popular key expires or is evicted, and many concurrent requests miss simultaneously and query the database together. This creates a load surge right when the cache is meant to protect the backend.

Common mitigations:

- Single-flight/request coalescing: only one request loads the data while others await the shared result.
- Bounded distributed locks so a single instance refreshes the entry.
- TTL jitter to stagger expirations.
- Stale-while-revalidate to keep serving stale entries within bounds.
- Pre-warming hot keys before predictable traffic spikes.

Locks require timeouts, owner checks, and safeguards against indefinite holds. Avoid distributed locks if their complexity outweighs the problem.

### Cache Penetration

Penetration occurs when requests repeatedly query nonexistent keys; every call misses and hits the source. Negative caching with a short TTL can help for certain "not found" cases.

Negative caches must distinguish "not found" from "database error" or "unauthorized." Never cache infrastructure failures as missing resources. Keep TTLs short so newly created resources are not hidden for long.

### Cache Avalanche

An avalanche happens when many keys expire simultaneously or the cache server fails, sending a flood of traffic to the database. Jitter, load shedding, bounded fallbacks, circuit breakers, and sufficient primary-source capacity help limit the blast radius.

## 13. Caching and Consistency

A cache is a replica of the primary source. When the source changes, replicas may lag behind. Define the consistency level each use case needs.

| Requirement Level | Example | Potentially Suitable Strategy |
|---|---|---|
| Brief staleness tolerable | Menus, public catalogs | TTL and periodic invalidation |
| Fast update after write | Recently edited profile page | Post-commit evict/update, bypass cache, or versioned keys |
| Must never write against stale data | Inventory, balances, payment status | Check primary source in transaction, locking/constraints |
| Cross-instance synchronization | Shared configuration | Distributed cache and event invalidation |
| Eventual consistency acceptable | Summary dashboards | Background refresh, TTL, display last-updated timestamp |

Do not promise instant cache synchronization when the underlying mechanism only uses TTL. If a dashboard displays slightly delayed totals, consider showing the last-updated timestamp so users understand the context.

### Read-Your-Writes

After users update data, they expect the next page to reflect their saved change. If the subsequent GET reads stale cache data, trust in the UI erodes. Options include:

- Evicting or updating cache post-commit.
- Reading directly from the primary source for immediate post-write requests.
- Embedding the new version in the URL/key to bypass old snapshots.
- Passing newly saved state in redirect flows where suitable, though the target GET endpoint still needs consistent read behavior.

## 14. Security and Cache Partitioning

Caches can be shared across users or tenants. If cache keys lack partitioning fields, private data can be returned to the wrong user.

For instance, an `OrderDetailViewModel` containing a customer's shipping address must not be cached solely by `orderId` if visibility or field masking differs by role. If two roles see different fields, the cache key must reflect permission scope—or cache shared base data first and apply role filtering afterward.

Principles:

- Verify tenant and permissions before returning cached data.
- Never treat a guessable cache key as a substitute for authorization.
- Partition keys by tenant when data is not shared across tenants.
- Never store private responses in shared HTTP caches/CDNs.
- Avoid placing tokens, passwords, session secrets, or sensitive PII in uncontrolled caches.
- Secure Redis with network isolation, authentication, TLS where appropriate, and least-privilege access.
- Avoid logging sensitive cached values or keys containing personal data.
- Align TTLs and deletion policies with data retention requirements.

A cache hit does not imply the caller is authorized to view the data. Authorization must be enforced independently and within the proper scope.

## 15. HTTP Caching for Responses and Static Assets

Browsers and proxies can cache HTTP responses using HTTP headers. This layer is separate from application service caching.

### Cache-Control

Common directives:

| Directive | General Meaning |
|---|---|
| `public` | Response may be stored by shared caches if other conditions allow |
| `private` | Restricted to client-private caches; not for shared caches |
| `no-cache` | May be stored, but must revalidate before reuse |
| `no-store` | Do not store response in any HTTP cache |
| `max-age=60` | Fresh for 60 seconds from the appropriate reference time |
| `s-maxage=60` | Freshness lifetime specifically for shared caches |
| `must-revalidate` | Once stale, must revalidate per rules before reuse |

Example:

```http
Cache-Control: public, max-age=3600
```

This can fit images or static assets with content-hashed filenames. Personalized responses typically require `private` or `no-store` depending on sensitivity and product requirements.

### ETag and Conditional Requests

The server can return an `ETag` representing a response version. The client sends `If-None-Match` on subsequent requests; if unchanged, the server returns `304 Not Modified` and the client reuses its cached copy.

```http
HTTP/1.1 200 OK
ETag: "product-42-v7"
Cache-Control: private, max-age=0, must-revalidate
```

Next request:

```http
GET /products/42
If-None-Match: "product-42-v7"
```

If the representation has not changed and the validator matches, the server returns 304. The ETag must accurately distinguish representations across user/locale scopes; never reuse the same ETag across differing representations if it would break revalidation.

### Vary

`Vary` indicates which request headers influence the response representation, such as `Accept-Encoding` or in some designs `Accept-Language`. Shared caches must key variants accordingly. Do not tack on `Vary` casually to mask missing cache key design; understand exactly which headers alter response content.

### Never Cache Private Responses in Shared Caches

Pages containing account info, orders, or permission-gated data must not be cached by CDNs or shared proxies for other users. Set appropriate headers and test real proxy/CDN behavior rather than checking only on localhost.

## 16. ORM Caching vs. Application Caching

### First-Level Cache

The JPA persistence context (typically scoped to a transaction/session) maintains an identity map of loaded entities. Accessing the same entity multiple times within one persistence context usually avoids issuing a fresh database load each time.

This is a short-lived local cache and does not replace shared caches across requests or instances. Once the persistence context closes, the first-level cache ends.

### Second-Level Cache

ORMs may support a second-level cache for entities or collections across sessions. Scope and consistency depend on the provider, regions, concurrency strategy, and configuration. Do not enable second-level caching across all entities without analyzing write frequency, relationships, and synchronization.

### Query Cache

Some ORMs offer a query cache storing entity identifiers or query results. Query caches often rely on entity/region caches and provider invalidation; they do not necessarily cache arbitrary standalone DTOs. Read provider documentation and measure carefully before enabling.

### Avoid Arbitrarily Caching Managed Entities

JPA entities carry proxies, lazy relationships, persistence context state, and references to large graphs. Putting entities straight into a distributed cache can cause serialization failures, uncontrollable staleness, or accidental relationship exposure.

In application caches, prefer immutable, explicitly designed snapshots/DTOs. When business mutations are needed, load the entity inside a transaction and invoke domain behavior.

## 17. Spring Cache Example with Redis

Spring Cache provides an abstraction allowing applications to use annotations or cache APIs without coupling tightly to one provider. Redis works well as a distributed cache when multiple instances must share state.

Conceptual configuration:

```java
@Configuration
@EnableCaching
class CacheConfiguration {

    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults = RedisCacheConfiguration
                .defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(defaults)
                .withCacheConfiguration(
                        "productDetails",
                        defaults.entryTtl(Duration.ofMinutes(2)))
                .withCacheConfiguration(
                        "referenceData",
                        defaults.entryTtl(Duration.ofHours(6)))
                .build();
    }
}
```

This requires Spring Data Redis dependencies and an environment-appropriate `RedisConnectionFactory`. TTLs here are illustrative; tune them per each cache's freshness needs. If using JSON serialization, configure safe type handling and schema compatibility; avoid deserializers that instantiate arbitrary untrusted types.

### `@Cacheable`, `@CachePut`, and `@CacheEvict`

| Annotation | Behavior |
|---|---|
| `@Cacheable` | Checks cache; on hit returns cached value, on miss runs method and caches result |
| `@CachePut` | Always runs method and updates cache with the result |
| `@CacheEvict` | Removes a key or clears the entire cache per configuration |

Example:

```java
@Service
class ProductService {

    private final ProductRepository repository;

    ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#id")
    public ProductViewData get(String id) {
        return repository.findViewData(id)
                .orElseThrow(ProductNotFoundException::new);
    }

    @CacheEvict(cacheNames = "productDetails", key = "#id")
    public void evict(String id) {
        // Method exists solely to trigger eviction.
    }
}
```

This snippet illustrates the annotations only; do not invoke `evict` before the write transaction commits. In real flows, publish a post-commit event to handle invalidation, or call the cache API explicitly in the application service with controlled ordering.

Do not apply `@CachePut` mechanically on update methods if the cache gets updated pre-commit or if the return value is not a complete snapshot. Control update timing and handle failures between database and cache carefully.

## 18. Cache Keys in Spring and Authorization

Spring Cache supports SpEL expressions to build keys. Example:

```java
@Cacheable(
    cacheNames = "tenantProductLists",
    key = "#tenantId + ':' + #locale.toLanguageTag() + ':' + #categoryId"
)
public List<ProductListItem> list(
        String tenantId,
        Locale locale,
        String categoryId) {
    return repository.findVisibleProducts(tenantId, categoryId);
}
```

This is only safe if `tenantId` comes from an authenticated context or has been authorized; never trust an arbitrary client-supplied tenant value. If output also depends on roles or visibility policies, the key or a subsequent filtering step must enforce them.

Never cache a personalized response solely under `resourceId`. For example, if admins see internal fields while customers see public info, separate representations or partition the cache by permission scope.

## 19. Error Caching and Negative Caching

Caching "not found" responses can help when many requests query the same nonexistent ID. Keep TTLs short and distinguish result types clearly.

Do not cache:

- Database timeouts or failures as if the resource did not exist.
- Authorization failures shared across users with differing permissions.
- Transient exceptions from dependent services.
- Error payloads containing private data or unstable state.

When a resource is created, stale negative cache entries can keep returning "not found" until TTL expires. Evict the corresponding negative cache on creation or use versioning/appropriate keys.

## 20. Cache Behavior During Outages or Redis Failures

A cache is normally a supporting component, not the system of record. Decide ahead of time how the application behaves when the cache is unreachable:

- For non-critical load, bypass the cache and read the primary source if available.
- For expensive reads, serve bounded stale values if policy permits.
- On widespread misses, cap concurrency so the database is not overwhelmed.
- For sensitive data or transactional decisions, never exceed stale policies merely to stay fast.
- Track cache errors separately from database errors to isolate root causes.

Do not turn a cache failure into a full request failure if the use case can fall back safely to the primary source. Conversely, never silently serve stale data when business rules require freshness.

## 21. Observing and Measuring Cache Effectiveness

Once deployed, verify that the cache actually helps without corrupting data.

Commonly tracked metrics:

| Metric | Meaning |
|---|---|
| Hit rate | Percentage of requests served from cache |
| Miss rate | Percentage requiring primary source loads |
| Eviction/expiration | Count of entries evicted or expired |
| Cache latency | Time to read/write cache entries |
| Backend query count | Database queries before and after caching |
| Load time p50/p95/p99 | Overall request latency |
| Memory usage | Cache memory footprint and growth trend |
| Serialization time/size | Conversion cost and entry payload size |
| Error/timeout rate | Errors accessing the cache or primary source |
| Stale response rate | Frequency of serving stale data if measured |

A high hit rate alone does not prove a cache is good. A cache with a 99% hit rate that serves wrong data or leaks across tenants is unacceptable. Measure latency, source load, correctness, and error behavior together.

### Testing Caches

- Cache miss: method reads primary source and writes result to cache.
- Cache hit: primary source loader is not invoked again.
- TTL: entry expires and reloads as expected.
- Invalidation: after update/delete, subsequent read receives fresh data.
- Tenant/role/locale: keys never mix representations or permissions.
- Redis outage: fallback adheres to policy.
- Stampede: concurrent requests do not cause uncontrolled backend load.
- Serialization: stored values remain readable after app restarts or compatible deployments.
- Negative cache: newly created resources are not masked by stale negative entries.

Cache tests should exercise both cache and data source. Do not mock the cache and assume invalidation works in a real Redis setup.

## 22. Common Design Mistakes

### Caching Everything

Caching increases complexity and creates multiple copies of data. Only cache use cases with measurable benefit and clear freshness policies.

### Relying on TTL as the Sole Consistency Mechanism

TTL only caps maximum staleness per configuration; it does not propagate updates immediately. Data requiring quick updates needs explicit invalidation or versioning.

### Caching Managed JPA Entities

Entities carry proxies, lazy relationships, and persistence state. Cache immutable snapshots/DTOs instead of serializing arbitrary entity graphs.

### Omitting Tenant, Locale, or Permissions from Cache Keys

Users may receive content belonging to another tenant, language, or role. Enumerate every factor affecting representation and partition keys properly.

### Evicting Before Transaction Commit

Concurrent requests can reload stale data before the first transaction commits. Trigger invalidation post-commit and address race windows per consistency needs.

### Treating Redis as the Source of Truth

Caches can expire, evict, or lose data. Authoritative business data must live in durable storage and be verified on writes.

### Retrying Infinitely on Cache Errors

Unbounded retries amplify outages. Enforce timeouts, retry caps, backoff, and fallbacks.

### Failing to Measure Hit Rate and Latency

The cache might rarely hit or cost more in serialization than it saves. Observe metrics before and after rollout.

## 23. Workflow for Designing Caching for an MVC Use Case

When adding caching to a screen or service, follow this sequence:

1. **Identify the bottleneck:** measure requests, queries, service calls, and rendering time.
2. **Determine what to cache:** business snapshot, projection, ViewModel, fragment, or HTTP response?
3. **Identify consumers:** public, per-tenant, per-role, or per-user?
4. **Design keys:** include every factor that alters output and exclude sensitive data.
5. **Select cache layer:** browser, HTTP proxy, application, distributed cache, or ORM.
6. **Select strategy:** cache-aside, read-through, write-through, or another suitable option.
7. **Set freshness:** TTL, jitter, stale window, and read-your-writes rules.
8. **Design invalidation:** post-commit, events, versioned keys, or TTL; handle dropped events.
9. **Handle concurrency:** stampedes, negative caching, fallbacks, and retry limits.
10. **Protect data:** authorization, tenant isolation, HTTP cache headers, and cleanup.
11. **Measure:** hit/miss, latency, memory, backend query count, and errors.
12. **Test:** hits/misses, staleness, invalidation, authorization, and cache server outages.

## Conclusion

Caching helps MVC applications reuse data and read results to reduce database load, dependent service calls, and UI rendering costs. Business data caches typically serve multiple use cases; presentation data caches serve a single View or response and may depend on locale, filters, tenant, or permissions. Choose the appropriate cache layer, design complete keys, and set TTLs/invalidation aligned with acceptable staleness.

A cache is an acceleration replica, not an authoritative source replacing the Domain Model or database. For critical business actions, the server must verify the latest data and permissions in the write path. Monitoring stampedes, stale data, key security, failure fallbacks, and hit/miss metrics ensures caching improves performance without compromising application correctness.
