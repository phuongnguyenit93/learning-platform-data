# Placing Cache in an Adapter or Decorator When Caching Is a Technical Detail

Caching reduces latency and load on databases or external services by temporarily holding previously read results. In Clean Architecture, if caching is only a **technical optimization**, the application should not need to know whether data is coming from Redis, local memory, or a database. Place caching inside an adapter or wrap an output port with an outer-layer decorator so the use case continues working against a stable contract.

For example, a use case needs to read product details. The application defines the `ProductCatalog` port. The persistence adapter reads data from the database; the `CachedProductCatalog` decorator checks the cache first, calls the adapter on a cache miss, and stores the result. The composition root wires the two implementations together. The use case contains no cache hit/miss branches, and the domain does not depend on any caching library.

This lesson belongs to the **Caching and Performance** chapter of the Clean Architecture module. Its goal is to determine when caching is a technical detail, choose where to place caching in an adapter/decorator, design keys and TTLs, handle invalidation, stale data, cache stampedes, and cache failures, and test to ensure optimization does not alter use case semantics.

## 1. When Is Caching a Technical Detail?

A cache is a technical detail when it changes only **how data is retrieved**, while the result observed by the use case still conforms to the same contract. For example, reading product information from Redis or from the database returns the same `ProductSummary` under a defined freshness policy.

Caching belongs in an adapter/decorator when:

- The goal is to reduce query count or lower latency.
- Data originates from another authoritative source, and the cache only holds a temporary copy.
- The use case does not need to choose between cache hit and cache miss behavior.
- TTL, serialization, eviction, and cache connections are implementation details.
- Redis can be replaced with a local cache, or caching disabled, without modifying business policy.

Caching can become part of business policy when freshness directly affects decisions. For example, the business allows using exchange rates up to 5 minutes old, or tolerates inventory delayed by at most 30 seconds. In such cases, the freshness bound must be expressed in the contract/use case and tested, rather than hidden inside an arbitrary TTL.

**Practical rule:** if removing the cache leaves the business outcome correct, the cache is usually a technical detail. If using stale data changes a decision that the business permits or forbids, freshness is a requirement that must be modeled explicitly.

### 1.1. Cache Placement in the Architecture

```mermaid
flowchart LR
    UC["Application use case"]
    PORT["ProductCatalog port"]
    DEC["CachedProductCatalog decorator"]
    DBAD["Database adapter"]
    CACHE[("Redis / local cache")]
    DB[("Database")]

    UC --> PORT
    DEC -. "implements port" .-> PORT
    DBAD -. "implements port" .-> PORT
    DEC --> DBAD
    DEC --> CACHE
    DBAD --> DB
```

The use case depends only on `ProductCatalog`. Both the decorator and the database adapter live in the outer layer, implementing/being used through the inner contract. The decorator calls the adapter on a cache miss. Cache clients, serializers, and Redis SDKs must not be imported into application/domain.

### 1.2. Cache Inside an Adapter vs. a Decorator?

| Placement | Use when | Example |
| --- | --- | --- |
| Inside the adapter | Cache is tightly coupled to the protocol/provider or serves only internal adapter needs | HTTP adapter using ETag/conditional requests; SDK caching tokens |
| Decorator around an output port | Cache is an optimization applicable independently of the data-source implementation | `CachedProductCatalog` wrapping a JPA adapter |
| Application/domain | Only when freshness/cache behavior is genuinely a business policy | Use case requiring data with explicit `asOf`/freshness |

Do not put caching into an entity just so the entity reads/writes Redis itself. An entity owns invariants and business behavior; it should not know about TTLs, cache keys, or serializers.

## 2. Starting from the Application's Output Port

The application defines what it needs to read, not how the cache works.

```java
import java.util.Objects;
import java.util.Optional;

public interface ProductCatalog {
    Optional<ProductSummary> findById(
            TenantId tenantId, ProductId productId);
}

public record TenantId(String value) {
    public TenantId {
        Objects.requireNonNull(value);
        if (value.isBlank()) throw new IllegalArgumentException("EMPTY_TENANT");
    }
}

public record ProductId(String value) {
    public ProductId {
        Objects.requireNonNull(value);
        if (value.isBlank()) throw new IllegalArgumentException("EMPTY_PRODUCT_ID");
    }
}

public record ProductSummary(
        ProductId id,
        String name,
        long priceMinorUnits,
        String currency,
        long revision) {}
```

`ProductSummary` is an immutable read model intended for the use case. Do not cache JPA entities, Hibernate proxies, or objects containing lazy collections; they are tied to a persistence context and may not serialize safely. The persistence adapter converts storage records/entities to application types before returning.

The use case does not need to know about the cache:

```java
public sealed interface ProductLookupResult {
    record Found(ProductSummary product) implements ProductLookupResult {}
    record NotFound() implements ProductLookupResult {}
}

public final class GetProduct {
    private final ProductCatalog catalog;

    public GetProduct(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    public ProductLookupResult execute(
            TenantId tenantId, ProductId productId) {
        return catalog.findById(tenantId, productId)
                .<ProductLookupResult>map(ProductLookupResult.Found::new)
                .orElseGet(ProductLookupResult.NotFound::new);
    }
}
```

When caching is added or removed, `GetProduct` does not change. This is the primary benefit of keeping caching in the outer layer.

### 2.1. Why Does the Key Include Tenant?

A product can have different prices, display names, or visibility per tenant. If the key contains only the product ID, the cache can return tenant A's data to tenant B. The key must include every factor that alters the representation: tenant, product, locale, price list, currency, access permissions, or schema version depending on the contract.

Do not place sensitive data such as email addresses, access tokens, or personal information directly in the key. Use opaque IDs or controlled hashes if needed.

## 3. Cache-Aside Decorator for an Output Port

Cache-aside is a common pattern: read the cache first; on a miss, read the primary source; then store the result in the cache. The cache is not an authoritative data source.

To distinguish a cache miss from a cache hit whose value is `Optional.empty()`, the cache store must represent both cases:

- `Optional.empty()` from the cache store: no entry present.
- `Optional.of(CacheEntry(Optional.empty()))`: a cached not-found result.
- `Optional.of(CacheEntry(Optional.of(product)))`: a cached product.

A small outer-layer abstraction:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;

public record CacheEntry<T>(T value) {
    public CacheEntry {
        Objects.requireNonNull(value);
    }
}

public interface CacheStore<T> {
    Optional<CacheEntry<T>> get(String key);
    void put(String key, T value, Duration ttl);
    void evict(String key);
}

public final class CacheUnavailableException extends RuntimeException {
    public CacheUnavailableException(Throwable cause) {
        super("CACHE_UNAVAILABLE", cause);
    }
}
```

`CacheStore` belongs to the infrastructure/cache layer; the application does not import this interface. Implementations can use Caffeine, Redis, or another client. `CacheUnavailableException` is likewise an infrastructure/decorator exception, not a business outcome.

The decorator:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;

public final class CachedProductCatalog implements ProductCatalog {
    private final ProductCatalog source;
    private final CacheStore<Optional<ProductSummary>> cache;
    private final Duration ttl;

    public CachedProductCatalog(
            ProductCatalog source,
            CacheStore<Optional<ProductSummary>> cache,
            Duration ttl) {
        this.source = Objects.requireNonNull(source);
        this.cache = Objects.requireNonNull(cache);
        this.ttl = Objects.requireNonNull(ttl);
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL_MUST_BE_POSITIVE");
        }
    }

    @Override
    public Optional<ProductSummary> findById(
            TenantId tenantId, ProductId productId) {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(productId);

        String key = keyOf(tenantId, productId);

        try {
            var cached = cache.get(key);
            if (cached.isPresent()) {
                return cached.get().value();
            }
        } catch (CacheUnavailableException ex) {
            // Cache is an optimization: bypass cache and read primary source.
            return source.findById(tenantId, productId);
        }

        var result = source.findById(tenantId, productId);

        try {
            cache.put(key, result, ttl);
        } catch (CacheUnavailableException ex) {
            // Do not fail a successful read just because the cache errored.
            // Production code should increment metrics/log in a controlled way.
        }

        return result;
    }

    private String keyOf(TenantId tenantId, ProductId productId) {
        return "catalog:v2:tenant:" + tenantId.value()
                + ":product:" + productId.value();
    }
}
```

The example chooses **fail-open**: when the cache is unavailable, read from the primary source. This is appropriate when the database can absorb the load and the cache is strictly an optimization. Catch only classified cache exceptions; do not catch generic `Exception` or `RuntimeException`, which could swallow bugs in the decorator or serializer. In production, add metrics for cache unavailable, hit/miss, decode errors, and latency.

If the cache is required to protect the primary source from excessive load, fail-open can overload the database. In that case, pair it with a bulkhead/rate limit on the source, a circuit breaker, and a deliberate degraded mode. Do not assume fail-open is always right.

### 3.1. Do Not Cache Technical Errors as Normal Data

If the database times out, the decorator must not write an `Optional.empty()` into the cache as though the product does not exist. Cache only well-defined business outcomes. Technical failures must follow the port's error contract; never turn them into fake cache hits.

### 3.2. Negative Caching

Not-found results can be cached to avoid repeated queries for a non-existent ID. However, a negative cache should have a shorter TTL than valid data if a product can be newly created. When creating a product, evict the not-found key or wait for the TTL to expire per the freshness policy.

Do not cache `null` to represent multiple meanings. Use `Optional`/typed entries and clearly distinguish misses from not-found.

## 4. Designing Cache Keys and TTLs

The cache key determines whether two requests are allowed to share a result. Omitting a dimension of the data can return wrong data or leak data.

Example key for product summary:

```text
catalog:v2:tenant:<tenant-id>:product:<product-id>
```

If the representation depends on locale and price list:

```text
catalog:v2:tenant:<tenant-id>:locale:<locale>
          :price-list:<price-list-id>:product:<product-id>
```

Principles:

- **Sufficiently discriminating:** include every input that alters the result.
- **Namespaced/versioned:** `catalog:v2` separates keys when the schema/representation changes.
- **Deterministic:** the same logical request produces the same key across instances.
- **No secrets/PII:** use internal IDs or normalized values.
- **Bounded length and character set:** avoid arbitrary keys derived directly from user input.
- **Tenant boundary:** do not share keys across tenants if data differs.

TTL is the maximum duration an entry is kept before expiring. Choose TTL based on how fast data changes, the consequence of stale data, invalidation capability, and primary source cost.

| Data type | Common strategy | Considerations |
| --- | --- | --- |
| Slowly changing catalog/metadata | Longer TTL, invalidate on update | Accuracy of displayed information |
| Product detail/pricing | Short TTL or event invalidation | Price may change between viewing and checkout |
| Not-found results | Short TTL | A new record may have just been created |
| Inventory | Very short TTL or no caching for final decision | Prevent overselling |
| Access permissions/sessions | Dedicated policy, generally avoid arbitrary shared caching | Permission revocation and user isolation |
| External quotes/lookups | TTL per data validity window | Provider freshness and SLA |

TTL does not guarantee data remains fresh throughout the entry's lifetime. If business rules require data fresher than the TTL, read the primary source or check revision/version.

## 5. Invalidation: What to Do with the Cache When the Primary Source Updates?

Cache-aside is easy to implement, while invalidation is the hard part. Three approaches are common.

### 5.1. TTL Expiration

No deletion events need to be emitted; entries expire automatically. This is simple, but data can be stale up to the TTL. Suitable for slowly changing data or where the business accepts bounded staleness.

### 5.2. Evict After Commit

When updating a product, evict only after the primary-source write transaction commits successfully. If evicted before commit, a concurrent read request can reload old data while the transaction is still uncommitted.

With Spring, an outer-layer event listener can run after commit:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

public record ProductChanged(TenantId tenantId, ProductId productId) {}

@Component
public final class ProductCacheInvalidator {
    private final CacheStore<Optional<ProductSummary>> cache;

    public ProductCacheInvalidator(
            CacheStore<Optional<ProductSummary>> cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(ProductChanged event) {
        cache.evict(keyOf(event.tenantId(), event.productId()));
    }

    private String keyOf(TenantId tenantId, ProductId productId) {
        return "catalog:v2:tenant:" + tenantId.value()
                + ":product:" + productId.value();
    }
}
```

This example is tied to Spring transaction events. `ProductChanged` must be published inside the update transaction; the listener deletes the cache entry only after commit. If eviction fails, metrics/alerts and TTL act as an additional safety net. In distributed systems, in-memory events are not reliable enough to guarantee invalidation delivery.

### 5.3. Transactional Outbox for Distributed Invalidation

If multiple services/instances share a cache or invalidation needs durable delivery, write an outbox event in the same transaction as the data:

```mermaid
flowchart TD
    CMD["Update product use case"]
    TX["Database transaction"]
    ROW["Update product row"]
    OUT["Insert ProductChanged outbox event"]
    PUB["Outbox publisher"]
    CON["Cache invalidation consumer"]
    C[("Distributed cache")]
    CMD --> TX
    TX --> ROW
    TX --> OUT
    OUT --> PUB
    PUB --> CON
    CON --> C
```

The publisher may deliver an event multiple times; the consumer must be idempotent. Track processed event IDs or design eviction operations to be safely repeatable. The outbox guarantees the event is persisted alongside the primary-source change; it does not by itself turn the cache update and database commit into a distributed transaction.

### 5.4. Race Between Read and Invalidation

A race can occur:

1. Request A misses the cache and reads the old version from the database.
2. Request B updates the product, commits the new version, and evicts the cache.
3. Request A finishes slowly and writes the old version into the cache after eviction has occurred.

Thus, "evict after commit" does not eliminate every stale write. Depending on consistency requirements, use revision/version inside the cache entry, generation keys, compare-and-set, write-through, or fencing. For critical data, re-read the primary source or check the version at the final decision point. TTL only bounds how long staleness persists; it does not prevent the race immediately.

## 6. Cache Stampede and Concurrent Load

When a key expires, many requests experiencing a cache miss simultaneously can query the database at once. This phenomenon is called a **cache stampede** or thundering herd.

Appropriate mitigations depend on load:

- **Single-flight/request coalescing:** within a single instance, only one request loads the key; others wait for the same result.
- **Distributed lock:** use only when coordinating across multiple instances and with safe lease/timeout; locks must never be held indefinitely.
- **TTL jitter:** add/subtract a random interval so many keys do not expire at the exact same moment.
- **Refresh ahead:** refresh an entry before it expires if data and load warrant it.
- **Stale-while-revalidate:** return stale data within an allowed window while refreshing in the background.
- **Rate limit/bulkhead:** cap load reaching the primary source when the cache becomes ineffective.

Do not use stale-while-revalidate for data where a decision must rely on current state, unless the business explicitly permits that delay. Distributed locks also do not replace idempotency or transaction correctness.

## 7. Local Cache vs. Distributed Cache?

| Type | Advantages | Limitations |
| --- | --- | --- |
| Local/in-memory | Low latency, simple deployment | Each instance has its own copy; invalidation is not naturally synchronized |
| Distributed (e.g., Redis) | Multiple instances share entries; centralized TTL and eviction | Adds a network hop, operations, serialization, and failure modes |
| Multi-level (local + distributed) | Can reduce latency and Redis load | More complex invalidation and consistency |

Choose based on data, traffic, and consistency requirements. Do not add Redis just because "it's a big system"; a local cache can be enough for rarely changing metadata. Conversely, local caches for access permissions or tenant-sensitive data require very careful invalidation and key scoping.

For a distributed cache, define the TTL/eviction policy, memory and entry-size limits, serialization format/schema version, cache client timeouts/retries, authentication/network isolation, unavailable-cache behavior, and metrics for hit ratio/miss ratio/eviction/latency/error rate.

## 8. Cache Failure Policy: Fail-Open or Fail-Closed?

Caches can time out, lose connectivity, run out of memory, or return undeserializable entries. The fallback decision must follow semantics:

- **Fail-open:** bypass the cache and read the primary source. Sensible when the primary source can handle the increased load and the cache is purely an optimization.
- **Fail-closed:** reject requests when the cache fails. Sensible only when policy/security requires not proceeding safely without the cache, or when the system has a defined degraded mode.
- **Serve stale:** return an older entry within allowed, observable bounds. Use only when the business accepts it.

Do not fail-closed just because the cache uses Redis. A cache is usually not the authoritative data source. However, failing open during peak traffic can overload the database; combine it with bulkheads, rate limits, and circuit breakers on the primary source.

If a cache entry is corrupt, evict it and read from the primary source; record a metric for investigation. Never turn a deserialization error into a default value or empty data.

## 9. Wiring the Decorator in the Composition Root

The composition root decides whether caching is enabled and which decorator is used:

```java
import java.time.Duration;
import java.util.Optional;

@Configuration
public class CatalogConfiguration {
    @Bean
    ProductCatalog productCatalog(
            JpaProductCatalogAdapter databaseAdapter,
            CacheStore<Optional<ProductSummary>> cacheStore) {
        return new CachedProductCatalog(
                databaseAdapter,
                cacheStore,
                Duration.ofMinutes(3));
    }
}
```

When disabling caching in test or development environments, the composition root can inject `JpaProductCatalogAdapter` directly. The application does not change. Multiple decorators can be stacked if each has a clear responsibility, such as metrics/tracing and caching; ordering must be understood because the outermost decorator observes the behavior of inner decorators.

Cache decorators should not be instantiated manually inside a use case. Nor should they read environment variables themselves to pick Redis; configuration and provider selection belong in bootstrap.

## 10. Testing the Cache Decorator

Tests must prove that caching is an optimization and does not alter `ProductCatalog`'s contract.

### 10.1. Fake Cache for Unit Tests

```java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCacheStore<T> implements CacheStore<T> {
    private final Map<String, CacheEntry<T>> values = new HashMap<>();
    private Duration lastTtl;

    @Override
    public Optional<CacheEntry<T>> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    @Override
    public void put(String key, T value, Duration ttl) {
        values.put(key, new CacheEntry<>(value));
        lastTtl = ttl;
    }

    @Override
    public void evict(String key) {
        values.remove(key);
    }

    Duration lastTtl() {
        return lastTtl;
    }
}
```

This fake ignores expiration time to unit-test hit/miss behavior; TTL can be asserted via `lastTtl()`. Real TTL and eviction policies require integration tests against the actual cache implementation.

### 10.2. Cache Hit Does Not Call the Primary Source

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void cacheHitSkipsDatabaseAdapter() {
    var tenant = new TenantId("tenant-a");
    var id = new ProductId("product-7");
    var product = new ProductSummary(id, "Keyboard", 2500, "USD", 4);

    var cache = new InMemoryCacheStore<Optional<ProductSummary>>();
    ProductCatalog source = (t, p) -> {
        throw new AssertionError("source should not be called");
    };

    cache.put(
            "catalog:v2:tenant:tenant-a:product:product-7",
            Optional.of(product),
            Duration.ofMinutes(3));

    var cached = new CachedProductCatalog(
            source, cache, Duration.ofMinutes(3));

    assertEquals(Optional.of(product), cached.findById(tenant, id));
}
```

The test verifies that a hit returns the right value without touching the primary source.

### 10.3. Cache Miss Reads the Source and Stores the Result

```java
@Test
void cacheMissLoadsSourceAndStoresResult() {
    var tenant = new TenantId("tenant-a");
    var id = new ProductId("product-7");
    var product = new ProductSummary(id, "Keyboard", 2500, "USD", 4);
    var cache = new InMemoryCacheStore<Optional<ProductSummary>>();
    var calls = new AtomicInteger();

    ProductCatalog source = (t, p) -> {
        calls.incrementAndGet();
        return Optional.of(product);
    };

    var cached = new CachedProductCatalog(
            source, cache, Duration.ofMinutes(3));

    assertEquals(Optional.of(product), cached.findById(tenant, id));
    assertEquals(Optional.of(product), cached.findById(tenant, id));
    assertEquals(1, calls.get());
    assertEquals(Duration.ofMinutes(3), cache.lastTtl());
}
```

The first call misses, calling the source and populating the cache; the second hits and avoids calling the source again.

### 10.4. Negative Cache and Tenant Isolation

Add tests verifying:

- `Optional.empty()` can be cached as a negative hit without being confused with a cache miss.
- A different tenant produces a different key and does not receive the current tenant's data.
- Locale/price list are also included in the key if they alter `ProductSummary`.
- A cache miss must never be mapped to `NotFound` if the primary source throws a technical error.

### 10.5. Unavailable Cache Does Not Break Reads Under Fail-Open

```java
@Test
void unavailableCacheFallsBackToSource() {
    var product = new ProductSummary(
            new ProductId("product-7"), "Keyboard", 2500, "USD", 4);

    CacheStore<Optional<ProductSummary>> unavailable = new CacheStore<>() {
        @Override
        public Optional<CacheEntry<Optional<ProductSummary>>> get(String key) {
            throw new CacheUnavailableException(
                    new RuntimeException("connection refused"));
        }

        @Override
        public void put(
                String key, Optional<ProductSummary> value, Duration ttl) {
            throw new AssertionError("put is not attempted after get fails");
        }

        @Override
        public void evict(String key) {}
    };

    ProductCatalog source = (tenant, id) -> Optional.of(product);
    var cached = new CachedProductCatalog(
            source, unavailable, Duration.ofMinutes(3));

    assertEquals(
            Optional.of(product),
            cached.findById(new TenantId("tenant-a"),
                    new ProductId("product-7")));
}
```

This test applies only to the chosen fail-open policy. If the system uses fail-closed or stale fallback, test that exact policy and its business/operational rationale.

### 10.6. Integration and Concurrency Tests

With a real cache, verify TTL expiration, serialization/versioning, eviction, timeouts, restarts, and behavior when Redis is unavailable. Under concurrent load, test whether multiple simultaneous misses cause a stampede; whether invalidation can race with in-flight reads; and whether duplicate events corrupt state.

## 11. Data That Should Not Be Cached Arbitrarily

Do not cache everything simply because a query is slow. Evaluate the consequences of stale data:

- **Balances and financial transactions:** do not use stale caches to decide debits/credits.
- **Inventory:** can be cached for informational screens, but the reserve/checkout step must confirm atomically against the primary source.
- **Authorization/permissions:** caching requires clear TTL/invalidation so revocation is not delayed beyond allowed limits.
- **Prices and quotes:** must account for effective time, currency, price list, and expiry.
- **Personal/tenant data:** requires key isolation, encryption/retention, and proper deletion rights.
- **Expensive-to-compute yet immutable data:** generally a strong candidate when keys/versions are stable.

Caching does not replace transactions, locking, optimistic concurrency, or database constraints. Nor is it a source of truth for decisions requiring atomicity.

## 12. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Use case calls Redis directly | Application depends on infrastructure details | Wrap output port with a decorator |
| Entity caches/evicts itself | Domain knows about TTLs and cache clients | Keep caching in adapters/infrastructure |
| Caching JPA entities/proxies | Lazy loading, serialization errors, persistence leakage | Cache immutable read models/DTOs |
| Key contains only product ID | Data leakage across tenants/locales/price lists | Include all representation dimensions in the key |
| Cache timeout turned into not found | Wrong business result | Keep technical failures separate |
| Negative caching indefinitely | Newly created records remain treated as non-existent | Short TTL and evict on creation |
| Evicting before commit | Another request can reload stale data | Evict after commit/outbox |
| Assuming evict after commit eliminates all races | Slow reads can overwrite after eviction | Version/generation/fencing or TTL |
| Retrying failed cache infinitely | Increases load and request duration | Short timeouts, bounded retries, fallback |
| Serving stale for financial decisions | Transactions rely on no-longer-valid data | Confirm primary source on command path |
| Not measuring hit ratio/latency | Cannot tell whether cache helps or adds load | Metrics, tracing, and load testing |

## 13. Steps to Add Caching to an Output Port

1. Identify the query and the authoritative data source.
2. Define the output port using application-owned types without cache/vendor types.
3. Define the immutable representation to cache; never store ORM entities/proxies.
4. Design keys with tenant, locale, currency, permission, and version whenever they affect results.
5. Choose TTL/negative TTL according to freshness requirements.
6. Implement a cache-aside decorator or adapter-internal cache.
7. Choose fail-open, fail-closed, or stale fallback; catch only classified cache errors.
8. Design post-commit invalidation; use an outbox when durable distribution is needed.
9. Evaluate stampede risk, races, memory bounds, and primary-source load.
10. Wire the decorator in the composition root; allow disabling/swapping the cache without modifying use cases.
11. Test hits/misses, negative results, tenant isolation, TTL, cache outages, and invalidation.
12. Measure hit ratio, latency, evictions, stale serving, and database load before/after enabling the cache.

## 14. Practice Exercises

**Exercise A — Placement:** A use case reads product information via `ProductCatalog`. Draw the dependency graph when using a cache decorator and explain why the application does not need to import a Redis client.

**Exercise B — Key design:** Product summary varies by tenant, locale, and price list. Write the cache key and explain the risk if any component is omitted.

**Exercise C — Negative cache:** A product code does not exist yet but might be created later. Choose a negative TTL, an eviction approach upon creation, and a test distinguishing a cache miss from a cached not-found.

**Exercise D — Invalidation:** Analyze the race between a slow read request and an update/evict request. Propose a versioned key, generation, or outbox suited to the consistency requirement.

**Exercise E — Failure policy:** Redis times out while the database is healthy. Choose fail-open or fail-closed, state the load impact on the database, and specify protective mechanisms to add.

**Exercise F — Cache stampede:** A popular key expires simultaneously across multiple instances. Design single-flight, TTL jitter, or refresh-ahead; note the limitations of distributed locks.

**Exercise G — Testing:** Write unit tests proving a cache hit does not call the adapter, a miss calls the adapter once, unavailable cache obeys fail-open, and different tenants do not share entries.

### Self-Check Questions

1. When is caching a technical detail, and when is freshness a business policy?
2. Why does caching typically live in an adapter or outer-layer decorator?
3. Which interface does a cache decorator depend on, and where is it wired?
4. Why is a cache miss different from a not-found result?
5. Which factors must be included in a cache key?
6. What does a TTL guarantee, and what does it not guarantee?
7. Why must eviction occur after commit?
8. Which race can still happen even after post-commit eviction?
9. When should a transactional outbox be used for invalidation?
10. What is a cache stampede, and how can it be mitigated?
11. What risk does fail-open pose to the primary source?
12. Why should JPA entities/proxies not be cached?
13. Which data must be re-verified from the primary source before writing?
14. Which tests prove that caching does not change the use case contract?
15. Which metrics indicate whether caching actually improves performance?

## 15. Conclusion

**Placing caching in an adapter or decorator when caching is a technical detail** allows the application to keep depending on a stable output port, while TTL, keys, serialization, eviction, and cache clients stay in the outer layer. A cache-aside decorator can check the cache, call the primary-source adapter on a miss, and store the result without altering the use case.

The design must address key isolation, negative caching, post-commit invalidation, races with concurrent reads, stampedes, and policies when the cache is unavailable. For data affecting financial, inventory, or access-control decisions, caching does not replace verification against the primary source. The composition root controls enabling/disabling the decorator; unit and integration tests verify that hits/misses, freshness, and failure policies still honor the contract.
