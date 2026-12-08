# Placing Caches, Identifying the Source of Truth, and Handling Invalidation

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at helping learners organize software using layered architecture. In the **Cross-Cutting Concerns** chapter, we examine how to use caching to reduce latency and system load while identifying the source of truth and ensuring cached data is refreshed or invalidated at the right time. Caching affects multiple layers, yet it requires clear ownership, policies, and boundaries so stale data does not corrupt business behavior.

## 1. A Cache Is a Performance Copy

A cache temporarily stores data that was computed or read from another source so subsequent accesses are faster. Cached data may reside in a process's memory, in Redis, or in a dedicated store. Because a cache can be evicted, expire, or be lost upon process restart, it is normally not the place storing authoritative business state.

For example, a relational database stores order statuses and totals. A dashboard frequently reads order summary information. The system can cache the summary for 30 seconds to reduce repeated queries. If Redis restarts, the application can still read authoritative data from the database and rebuild the cache.

Distinguish three concepts:

- **Source of truth:** the place the system considers authoritative for determining the true state of data. For orders, this can be the transactional database.
- **Cache:** a rebuildable copy optimized for read speed with expiration or invalidation policies.
- **Read model/projection:** data reorganized to serve queries or views. It may be stored durably and updated asynchronously; hence it is not necessarily just a cache.

Avoid calling every data copy a "cache." A reporting projection may tolerate update lag yet have its own lifecycle and synchronization mechanism. A cache is typically treated as ephemeral data that can be discarded and reloaded.

## 2. Choosing Where to Place Caching by Data and Semantics

Caching can appear in several places:

| Location | Examples | Considerations |
|---|---|---|
| Client or CDN | Product images, static assets, public responses | HTTP cache headers, access rights, expiration, and refreshability |
| Presentation/API layer | Public endpoint responses | Never mistakenly cache user-specific or permission-dependent data |
| Application layer | Aggregated query results or read use cases | Cache per use-case semantics, control keys and invalidation |
| Data access layer | Reads by ID or repository queries | Isolate storage details, avoid letting cache obscure transactions |
| ORM/database | Persistence context, second-level cache, buffer cache | Understand the specific scope and mechanics of each technology |

There is no single location suited for every cache. Place a cache where the system clearly knows which data is cached, who uses it, when data changes, and who is responsible for invalidation. Caching at the controller can fit public responses; caching an aggregate by ID can fit a read adapter; caching business computation results may belong in an application service or a dedicated component.

Avoid adding caches at multiple layers for the same data without a clear reason. When a request passes through CDN, API cache, application cache, and ORM cache, diagnosing which copy is returning stale data becomes much harder.

## 3. Cache-Aside: Reading from the Source of Truth on Cache Miss

A common strategy is **cache-aside** (lazy loading): the application checks the cache first; if data is missing, it reads from the source of truth, populates the cache, and returns the result.

```mermaid
flowchart TD
    R[Read request] --> C{Data in cache?}
    C -->|Yes| H[Return cached data]
    C -->|No| D[Read source of truth]
    D --> P[Put result into cache]
    P --> H
```

Java example with a small cache abstraction:

```java
public interface OrderSummaryCache {
    Optional<OrderSummary> get(OrderId id);
    void put(OrderSummary summary);
    void evict(OrderId id);
}

public class CachedOrderSummaryReader {
    private final OrderSummaryCache cache;
    private final OrderSummaryRepository source;

    public CachedOrderSummaryReader(
            OrderSummaryCache cache,
            OrderSummaryRepository source) {
        this.cache = cache;
        this.source = source;
    }

    public Optional<OrderSummary> find(OrderId id) {
        Optional<OrderSummary> cached = cache.get(id);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<OrderSummary> loaded = source.findSummary(id);
        loaded.ifPresent(cache::put);
        return loaded;
    }
}
```

The example assumes the cache adapter sets TTL internally during `put`. If no record is found, `Optional.empty()` is not cached in this version. A system can choose negative caching to reduce repeated queries for non-existent IDs, provided it uses a short TTL and accounts for the case where a new record is created shortly afterward.

Cache-aside is straightforward to adopt because the application controls when to read and write the cache. The drawback is that a cache miss incurs a read from the source of truth, and multiple concurrent requests missing simultaneously can query the same key together. For high-traffic data, request coalescing, single-flight, or bounded locking can reduce cache stampedes.

## 4. Identifying the Source of Truth Before Caching

Before enabling caching, clearly identify which source is authoritative for each kind of data. A system can have multiple sources of truth across different domains: the order database is authoritative for order status; the payment service is authoritative for card transaction results; the identity service is authoritative for account profiles.

Never choose a cache as the source of truth merely because it is fast or holds the latest record at a given moment. A cache can be evicted, updated late, or overwritten by a stale request. If data is updated by another system, the application must identify the owner and the mechanism for receiving changes from that source.

For example, payment status may be updated via a provider webhook. The application must verify the webhook signature, update the status in the payment domain's source of truth, and then trigger cache refresh or invalidation. Writing `PAID` directly to the cache without updating the source of truth causes the state to vanish when the cache expires or the process restarts.

When using read replicas, remember that a replica is a read copy and can lag behind the primary. If a use case writes data and immediately needs to read the new result, reading from a replica or stale cache can return prior state. You can read from the primary in flows requiring read-your-writes, or use synchronization/routing matched to consistency requirements.

## 5. Cache Keys Must Capture the Full Data Scope

The cache key determines whether two requests share the same cached value. If the key omits a factor that alters the outcome, the application may return one request's data to another request.

Example of caching an order list by tenant and filters:

```java
String key = "orders:v2:tenant:" + tenantId.value()
    + ":status:" + status
    + ":page:" + page
    + ":size:" + size
    + ":sort:" + sortField + ":" + direction;
```

Production keys must include every criterion affecting the result: tenant, permissions or access scope if results depend on authorization, filters, sort, page/cursor, locale if content is localized, and data structure version. A canonicalization function can prevent two equivalent representations from generating two different keys.

Do not use a key containing only `orderId` if data is partitioned by tenant and IDs are not globally unique. Likewise, never share responses containing sensitive fields across users with different permissions. If results depend on identity or permissions, scope the cache accordingly or cache only shared data and apply permission checks after reading.

Avoid placing sensitive information such as access tokens or personal emails into keys observable inside the cache system. Use internal IDs or normalized representations and consider key length limits.

## 6. TTL, Eviction, and Invalidation Are Distinct Policies

Caches require a way to end data lifecycles. Common mechanisms:

- **TTL (time to live):** expires automatically after a duration. Easy to operate, yet data can stay stale until TTL expires.
- **Eviction:** removes one or more entries when space is needed, such as LRU or size-bounded policies. Memory-pressure eviction does not guarantee recently changed data is removed promptly.
- **Invalidation:** actively marks an entry invalid when a related event or write operation occurs.
- **Refresh:** actively reloads a new value before or after expiration, either synchronously or asynchronously.

TTL does not fully replace invalidation when business rules require fast updates. Conversely, invalidation does not replace TTL because events can be lost, consumers can fail, or a write path can omit signaling. Many systems combine write-time invalidation with TTL as a safety upper bound on data staleness.

TTL should be based on staleness tolerance and rate of change rather than picking one global number across the application. Rarely changing configuration data can have a long TTL; account balances or payment statuses may need to read the source of truth or use tighter consistency. Adding small random jitter to TTL helps prevent many keys from expiring simultaneously and spiking load on the source of truth.

## 7. Invalidating Cache After Writes

With cache-aside, a common approach is updating the source of truth first and then deleting the associated cache entry. The next read will load the fresh value.

```mermaid
sequenceDiagram
    participant A as Application Service
    participant DB as Source of Truth
    participant C as Cache
    A->>DB: Update order and commit
    DB-->>A: Commit succeeded
    A->>C: Evict order cache
    Note over A,C: Next read will reload from source of truth
```

Do not delete the cache before the database transaction commits if the goal is for the next read to observe new data. Another request might experience a cache miss while the write transaction is uncommitted, read the old value, and populate the cache with it. Once the transaction commits, the cache would hold stale data.

With Spring, you can publish an event within the transaction and perform eviction after commit:

```java
public record OrderChangedEvent(OrderId orderId) {}

@Service
class UpdateOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    UpdateOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void changeStatus(OrderId id, OrderStatus status) {
        Order order = orders.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
        order.changeStatus(status);
        orders.save(order);
        events.publishEvent(new OrderChangedEvent(id));
    }
}

@Component
class OrderCacheInvalidator {
    private final OrderSummaryCache cache;

    OrderCacheInvalidator(OrderSummaryCache cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderChangedEvent event) {
        cache.evict(event.orderId());
    }
}
```

This example uses Spring transaction-bound events so eviction only runs after the transaction commits. An in-process listener is not a durable delivery mechanism: if the process crashes after commit before the listener runs, the signal may be lost. With distributed caches or multiple instances, a mechanism to propagate invalidation to other nodes is required.

### Transactional Outbox for durable invalidation

If event delivery is critical, the application can write an outbox record in the same transaction as the business mutation. A publisher reads the outbox after commit and sends the event to a broker. Consumers on each instance receive the event and evict local caches or update distributed caches. Because the outbox is written within the same transaction, the data change and the intent to publish are persisted atomically.

Outbox patterns typically provide at-least-once delivery, so consumers must be idempotent. Repeated invalidation events are generally safe if the operation only deletes keys. When updating cache entries with payloads, include a version or sequence number so an older update cannot overwrite a newer one.

## 8. Multi-Instance Caches and Stale Data Risks

An in-memory cache inside each JVM is a local cache. If the application runs three instances, each holds its own copy. When one instance updates data and evicts only its own cache, the remaining two instances can still serve stale values.

Several options exist:

| Cache Type | Characteristics | What Must Be Handled |
|---|---|---|
| Local in-memory | Low latency, no network hop | Each instance has its own copy; requires short TTL or broadcast invalidation |
| Distributed cache | Multiple instances share a store such as Redis | Manage connections, key namespaces, network failures, TTL, and access control |
| Hybrid local + distributed | Local cache in front, distributed cache behind | Synchronize invalidation across local caches and coordinate multi-layer TTLs |

With Redis, instances can use pub/sub or a message broker to receive invalidation signals. Pub/sub typically does not persist messages for offline consumers; if durability is required, use a persistent broker or outbox with retries. Regardless of approach, TTL remains useful as a maximum age bound for any copy.

When data requires strong consistency, distributed caching does not solve the problem automatically. Define acceptable lag, tolerance for stale reads, and fallback behavior if the cache or invalidation channel fails. Some sensitive use cases can bypass the cache and read the source of truth directly.

## 9. Common Consistency Pitfalls

### Cache refilled with stale data after eviction

A read request starts before a write transaction commits. It misses the cache, reads old data from the database, and writes it to the cache. The write transaction commits and eviction may happen before or after that put depending on timing. If the stale put lands after eviction, the cache retains stale data. Risk can be reduced via versioning, ordering controls, per-key locking, or tailored refresh/invalidation designs. Do not assume "write then evict" eliminates all race conditions.

### Cache stampede when popular keys expire simultaneously

When a hot key expires, hundreds of requests can hit the source of truth at once. Use TTL jitter, per-key single-flight, background refresh, or stale-while-revalidate to smooth load. Explicitly specify whether callers may receive stale data during refresh or must wait for fresh data.

### Caching authorized data with an underscoped key

If results are filtered by tenant or permissions, the key must include that scope or cache only permission-independent data. Authorization checks must still run on the server. Never let the cache become a bypass around authorization.

### Cache outage preventing reads

If caching is strictly an optimization, cache errors should usually fall back to the source of truth when possible. However, fallback can overload the database. Use short timeouts, concurrency limits, circuit breakers, or rate limits; when the cache fails, the application must protect the source of truth.

## 10. Spring Cache Example and Caveats

Spring Cache provides an annotation abstraction for caching method results:

```java
@Service
class ProductQueryService {
    private final ProductRepository products;

    ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    @Cacheable(cacheNames = "productSummary", key = "#productId")
    public ProductSummary findSummary(String productId) {
        return products.findSummary(productId)
            .orElseThrow(() -> new ProductNotFoundException(productId));
    }

    @CacheEvict(cacheNames = "productSummary", key = "#productId")
    public void evictSummary(String productId) {
        // Method solely for eviction.
    }
}
```

This abbreviated example illustrates the API; cache provider configuration, TTL, and serialization must be set up separately. With `@Cacheable`, Spring looks up the key and invokes the method only on a miss. `@CacheEvict` deletes the key when the method runs, yet if eviction is invoked within a write transaction, commit ordering matters. Combine it with a post-commit transaction-bound event as shown earlier or an appropriate synchronization mechanism.

Spring cache annotations normally rely on proxies. Calling a `@Cacheable` method from another method in the same object (self-invocation) can bypass the proxy and skip the interceptor. Also check cache keys, `unless`/`condition`, cached types, and exception behavior. Do not cache errors or incomplete results without an explicit policy.

## 11. Measuring and Operating a Cache

You cannot evaluate a cache merely by feeling that an endpoint seems faster. Track:

- **Hit ratio:** fraction of requests served from cache. A high hit ratio does not prove data is always fresh or the overall system is faster.
- **Miss rate and load latency:** frequency of source-of-truth reads and query latency on misses.
- **Eviction/expiration rate:** entries removed due to TTL or memory pressure.
- **Cache size and memory usage:** capacity, key count, and unusually large keys.
- **Invalidation lag:** delay from source-of-truth commit until related caches are refreshed or evicted.
- **Fallback/error rate:** frequency of cache errors forcing reads from the source of truth.

Measure p95/p99 latency and database load before and after enabling caching. A cache with a high hit ratio yet large invalidation lag can cause business defects. A cache that adds heavy serialization, network hops, or key management may fail to improve net performance.

## 12. Testing Caching and Invalidation Policies

Test caching behavior across meaningful scenarios:

- **Cache hit:** data is returned from cache and the source repository is not queried again.
- **Cache miss:** data is loaded from the source of truth, cached, and returned accurately.
- **Write then invalidation:** after commit, related keys are deleted; the next read returns fresh data.
- **Transaction rollback:** if a write fails and rolls back, do not emit invalidation as if data succeeded unless policy requires otherwise.
- **Key scoping:** different tenants, filters, locales, or permission sets never receive each other's data.
- **TTL and negative caching:** entries expire on schedule; newly created records are not masked by negative caching for too long.
- **Multi-instance:** invalidation reaches all nodes via the chosen mechanism; consumers handle duplicate messages safely.
- **Cache outage:** application falls back with bounds and does not overload the source of truth.
- **Race conditions:** test concurrent read misses alongside writes and evictions to detect stale-refill risks.

Tests should use a controllable clock or test cache provider rather than sleeping for real time. Integration tests with Redis or the real provider are necessary when serialization, TTL, pub/sub, or transactional behavior differs from in-memory fakes.

## 13. Checklist Before Introducing a Cache

Before caching a piece of data, answer:

1. What is the source of truth for this data and who is allowed to update it?
2. How much staleness can the use case tolerate? Which operations must read the source of truth?
3. Which layer hosts the cache, who owns the keys, and who owns invalidation?
4. Do keys include tenant, filters, sort, locale, and required permission scope?
5. What roles do TTL, eviction, and invalidation play? Is TTL enough or are post-commit events required?
6. How many instances run and how is cache state synchronized among them?
7. What happens if the cache or invalidation channel fails?
8. Are there risks of cache stampede, stale refill, or leaking sensitive data?
9. Which metrics and tests prove the cache both improves performance and preserves semantics?

## 14. Key Takeaways

A cache is a performance copy; the source of truth defines authoritative state. Identify the source of truth and acceptable staleness before choosing cache placement, keys, TTL, and invalidation strategies. Cache-aside is a common pattern: read cache first, fall back to the source of truth on miss, and populate the cache. On writes, typically update the source of truth and invalidate after commit; for multi-instance setups or durable delivery, use events/outbox and appropriate synchronization. TTL caps copy age yet does not fully replace invalidation. Cache keys must capture full data and permission scopes, and cache failures must be handled without overloading the source of truth. Measure hit/miss rates, latency, and invalidation lag, and test race conditions so caching genuinely helps without breaking business correctness.
