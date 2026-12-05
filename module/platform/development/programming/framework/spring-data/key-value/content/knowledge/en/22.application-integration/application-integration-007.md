# Distinguishing KeyValue as a Primary Store from Spring Cache

Spring Data KeyValue and Spring Cache both work with key-value data, yet they solve two different problems. **Spring Data KeyValue is a data access layer**: the application stores, reads, updates, and deletes entities through repositories or `KeyValueTemplate`. **Spring Cache is a method-boundary caching layer**: the application retains the result of a method invocation so subsequent calls can reuse it without repeating the work.

When using KeyValue as a primary store, the data inside it is the authoritative source of business truth. When using Spring Cache, cached data is a copy that can expire or be evicted and must be rebuildable from the primary data source. Both technologies can be used together: the repository stores primary data while the cache accelerates frequent read paths.

## Differences in Purpose and Contract

| Criterion | Spring Data KeyValue | Spring Cache |
|---|---|---|
| Purpose | Accessing and managing domain data | Temporarily storing results to avoid repeated work |
| Main API | `KeyValueRepository`, `KeyValueOperations`, `KeyValueTemplate` | `CacheManager`, `Cache`, `@Cacheable`, `@CachePut`, `@CacheEvict` |
| Data unit | Entity/value addressed by keyspace and key | Result of a method invocation addressed by cache name and cache key |
| Lifecycle | Governed by the adapter/backend storage policy and business logic | Governed by TTL, eviction, and cache provider policies |
| When entry is absent | Repository/template returns a not-found state or empty result | Cache miss; the method executes to compute the result |
| Data role | Can serve as the primary data source if the backend meets requirements | Typically a rebuildable copy |
| Querying | CRUD, criteria, keyspace, sorting/paging depending on adapter | Cache lookup by key; does not replace general-purpose repository queries |

Calling both "key-value" does not mean the two abstractions share the same semantics. Spring Data KeyValue's keyspace organizes entities; Spring Cache's cache name groups cached method results. An entity's ID and a cache key do not necessarily share the same value either.

## Using Spring Data KeyValue as the Primary Data Store

When the repository is where the application persists business state, the service reads and writes data through the repository. Example product entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

The repository declares the domain type and ID type:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

With the Map adapter, repository and template configuration can be declared as follows:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class KeyValueStoreConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

This is an illustrative configuration for the Map adapter in a single process. When using another backend, replace the adapter with the corresponding implementation and verify that repositories and the template are wired to the intended storage bean.

The service uses the repository for save and read operations:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product save(Product product) {
        return repository.save(product);
    }

    public Optional<Product> findById(String id) {
        return repository.findById(id);
    }

    public void delete(String id) {
        repository.deleteById(id);
    }
}
~~~

In this example, `products` is the keyspace and `id` is the key. Data is stored according to the contract of the configured adapter. If the adapter is `MapKeyValueAdapter`, data lives in process memory: it can serve runtime storage, but it does not survive process termination and is not automatically shared across instances. Therefore, to use KeyValue as a primary store for data that must be preserved, choose an adapter/backend whose durability, backup, recovery, and consistency meet business requirements.

Spring Data KeyValue provides a data access abstraction; the abstraction itself does not promise that every adapter is durable, transactional, or distributed.

## Using Spring Cache to Accelerate Read Paths

Spring Cache wraps method invocations with caching. The application annotates methods to cache, and a configured cache provider retains the results. Example using Caffeine:

~~~java
import java.time.Duration;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("products");

        manager.setCaffeine(
                Caffeine.newBuilder()
                        .maximumSize(10_000)
                        .expireAfterWrite(Duration.ofMinutes(5))
        );

        return manager;
    }
}
~~~

This example requires the Caffeine dependency and corresponding Spring Cache integration. Caffeine is only the provider chosen for this example; Spring Cache can integrate with other providers. The TTL and size bounds in the snippet are Caffeine policies, not universal properties guaranteed by every Spring Cache implementation.

A service can cache read results from the repository:

~~~java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductService {

    private final ProductRepository repository;

    public CachedProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id")
    public Product findById(String id) {
        return repository.findById(id).orElse(null);
    }

    @CachePut(cacheNames = "products", key = "#result.id")
    public Product save(Product product) {
        return repository.save(product);
    }

    @CacheEvict(cacheNames = "products", key = "#id")
    public void delete(String id) {
        repository.deleteById(id);
    }
}
~~~

The three annotations have distinct meanings:

- `@Cacheable`: checks the cache first; if a matching entry exists, returns the cached result; on a miss, calls the method and stores the result under the cache key.
- `@CachePut`: always invokes the method and updates the cache with the returned value.
- `@CacheEvict`: removes a cached entry by key or clears the entire cache when `allEntries = true` is set.

The cache key in this example is the ID because the lookup method depends only on the ID. If the result also depends on tenant, locale, access permissions, or other parameters, the key must include all of those factors so data from one context is never returned to another.

## The Two Technologies Can Work Together

A common architecture uses a repository to hold the primary data source while Spring Cache retains copies of selected read results:

~~~mermaid
flowchart TD
    A["Request"] --> B["ProductService"]
    B --> C{"Cache hit?"}
    C -->|Yes| D["Return cached Product"]
    C -->|No| E["ProductRepository"]
    E --> F["Spring Data KeyValue"]
    F --> G["KeyValueAdapter / primary store"]
    G --> H["Product"]
    H --> I["Store result in cache"]
    I --> D
    B --> J["Save / Delete"]
    J --> K["Repository updates primary store"]
    K --> L["CachePut / CacheEvict"]
~~~

The cache-aside read path:

1. The service requests a product by ID.
2. Spring Cache looks up the matching cache key.
3. On a cache hit, the service receives the result without calling the repository.
4. On a cache miss, the method calls the repository to read from the primary source.
5. The result is placed into the cache and returned to the caller.

The write path must update the primary source and handle the related cache entry. You can use `@CachePut` to replace the entry with the new result or `@CacheEvict` so the next read reloads from the repository.

If caching is unnecessary or data changes too frequently, using only the repository is simpler. Adding a cache also means managing stale data, invalidation, TTLs, and behavior when the cache provider fails.

## Do Not Confuse a KeyValue Keyspace with a Cache Name

For example, an entity has:

```java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
```

While the cache uses:

```java
@Cacheable(cacheNames = "productDetails", key = "#id")
public Product findDetails(String id) {
    // Read primary data.
}
```

The two names may be the same or different, yet they belong to two independent namespace systems:

| Component | Example | Meaning |
|---|---|---|
| KeyValue keyspace | `products` | Group of `Product` entities in the adapter |
| KeyValue key | `P-100` | Record identifier within the keyspace |
| Cache name | `productDetails` | Group of cached results |
| Cache key | `P-100` | Cached result identifier inside the cache |

A cache key may reuse the same value as an entity ID, though that is a design choice. If a cache stores search results by category, the key must encode all search criteria—it cannot be just a single entity ID.

## Stale Data Risks and Invalidation

A cache can return stale data when the primary source has changed while the cached entry has not been updated or evicted. For example:

1. Request A reads `Product` P-100; the cache stores price 100.
2. Request B updates the price in the repository to 120.
3. The cache is neither updated nor evicted.
4. Request C receives price 100 from the cache.

To reduce this risk:

- Update or evict the cache after writes to the primary source succeed.
- Set a TTL suited to your tolerance for stale data.
- When updating an entity affects multiple query results, consider evicting the whole related cache group.
- Use after-commit events if you must ensure the cache is invalidated only after the primary store transaction commits.
- With multiple instances, choose a cache provider and invalidation mechanism that can be shared across instances.
- Do not cache shared mutable objects if callers can mutate state inside the cached instance.

`@CacheEvict` runs eviction after the method finishes successfully by default. However, if the method executes inside a transaction, the ordering between the cache interceptor and transaction commit must be designed explicitly. For strict consistency requirements, coordinate invalidation after commit or use an appropriate synchronization mechanism supported by the backend.

TTL bounds how long an entry is kept, not a guarantee that data is always fresh. A long TTL reduces primary-store reads but widens the window during which stale data may be returned; a short TTL improves freshness but lowers the cache hit rate.

## Cache Misses, Cache Failures, and Resilience

Because caching is an optimization layer, an application should define behavior when cache misses occur or the provider is unavailable:

| Scenario | Handling Approach |
|---|---|
| Cache miss | Read from the primary source, then optionally repopulate the cache |
| Entry expired | Re-read from the primary source and refresh the entry |
| Cache provider temporarily failing | Decide whether to fall back to reading the primary source or return an error |
| Primary source failing | Never treat the cache as a substitute source if strict accuracy is required |
| Entire cache cleared | Allow gradual cache warm-up or proactively reload |
| Cache contains stale data | Invalidate, refresh, or wait for TTL per policy |

Never rely on a cache to guarantee uniqueness, integrity, or durability of business data. If the cache is wiped completely, the application must still be able to recover state from the primary source.

## Proxies and Invoking Cached Methods

Spring Cache annotations are typically applied via Spring AOP proxies. Consequently, a call from one method inside an object to another method on the same object (self-invocation) normally bypasses the proxy and does not trigger interception the way calls from another bean do.

Example:

~~~java
public Product loadForPage(String id) {
    return this.findById(id); // self-invocation may bypass the cache proxy
}
~~~

If caching must be applied, invoke the method through a Spring-managed bean from another collaborator or extract the cached logic into a separate service. Also verify that both the method and bean satisfy the proxy requirements of the active configuration.

## Choosing Technology by Data Role

| Need | Appropriate Choice |
|---|---|
| Storing entities, CRUD by ID/keyspace | Spring Data KeyValue |
| Repository and criteria-based queries | Spring Data KeyValue, depending on adapter capabilities |
| Caching method results to reduce primary-store reads | Spring Cache |
| TTLs, eviction, size limits | Spring Cache with a provider supporting those policies |
| Data surviving restarts | Persistent adapter/backend; do not default to the Map adapter |
| Cache shared across multiple instances | Distributed cache provider or shared cache backend |
| Cached data that can be lost and regenerated | Spring Cache |
| Preserving business data and recovering from failures | Primary store with suitable durability, backup, and recovery |

An application may use Spring Data KeyValue for primary data and Spring Cache for a subset of read results. It may also use only one of them when needs are simpler. The decision should rest on durability, consistency, query, latency, and operational requirements.

## Integration Testing and Operations

With Spring Data KeyValue as the primary store, test:

1. Saving an entity and reading it back by the same ID.
2. Updating and verifying the new values are persisted.
3. Deleting an entity and verifying it is gone.
4. Checking that keyspace and ID are resolved properly.
5. When durability is required, restarting the application or adapter/backend and verifying the data remains intact.

With Spring Cache, test:

1. First call results in a cache miss and calls the primary source.
2. Subsequent call with the same key results in a cache hit without calling the primary source again.
3. `@CachePut` replaces the entry with the new result.
4. `@CacheEvict` removes the entry so the next read reloads it.
5. TTL and eviction follow provider configuration.
6. Cache keys isolate tenants or result-affecting parameters properly.
7. Self-invocation does not accidentally mislead tests into thinking annotations were applied.
8. Behavior when the cache provider or primary source is unavailable.

When using both, test the primary-store write flow and cache invalidation, including transaction rollback and multi-instance cases. Monitor cache hit ratios, evictions, latency, and provider errors; also monitor keyspace size and heap usage if the primary store uses the Map adapter.

## Conclusion

Spring Data KeyValue manages entities and storage operations through repositories and templates; Spring Cache retains method results to cut down repeated reads. Choose KeyValue as the primary store when the adapter/backend meets storage and recovery requirements. Choose Spring Cache for copies that may expire, be evicted, and be rebuilt. When combining both, keep the repository as the authoritative data source, update or invalidate the cache after successful writes, design complete cache keys, and test consistency across the application lifecycle.
