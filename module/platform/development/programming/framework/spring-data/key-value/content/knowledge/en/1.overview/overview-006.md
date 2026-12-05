# Distinguishing Object Storage from Spring Cache

When a service needs to read product information repeatedly, you can store products in a key–value data store and also use Spring Cache to keep read results close to where processing happens. Both mechanisms can appear in the same application—even sharing Redis or in-memory storage—but they solve two different responsibilities:

- **Spring Data KeyValue** provides a model and APIs to store, find, update, and delete data by keyspace and object key.
- **Spring Cache** provides an abstraction to temporarily store operation results—typically method return values—to avoid repeating expensive work.

To choose properly, look at which data is application state that must be managed and which data is only a copy that can be recomputed.

## 1. Storing Objects with Spring Data KeyValue

Spring Data KeyValue maps Java objects into a key–value store through an adapter. Each object type is organized in a **keyspace**; each object within a keyspace is identified by an **ID**. The keyspace partitions data by type or purpose, while the ID identifies a concrete record.

For example, a product management application can place Product objects in the products keyspace:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

import java.math.BigDecimal;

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

A repository provides the familiar CRUD API:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

For the repository to be created, the application must also enable the repository mechanism for the store type in use and provide the corresponding adapter. The interface above describes the operation contract for Product; it does not choose the storage backend on its own.

A service can save, read, and delete records through the repository:

~~~java
Product saved = productRepository.save(
    new Product("p-100", "Mechanical Keyboard", new BigDecimal("1250000"))
);

Product product = productRepository.findById("p-100")
    .orElseThrow();

productRepository.deleteById("p-100");
~~~

At a lower level, **KeyValueTemplate** and the **KeyValueOperations** interface allow operating directly with keyspace, ID, and object type. This approach is useful when you need finer-grained control over storage operations or when a repository does not express the application's needs cleanly.

The key point is that Spring Data KeyValue describes how the application works with data. **The adapter decides where data is actually stored and what capabilities exist.** A Map-based adapter fits learning, testing, or temporary data within a single process. It does not inherently provide durability across restarts, data sharing across multiple instances, or querying capabilities like a full database. With an adapter connecting to an external store, durability, availability, querying capabilities, and consistency depend on that store and its deployment configuration.

Therefore, a KeyValue repository can serve as a store for application state if the chosen adapter meets operational requirements. The name Spring Data KeyValue itself is not a guarantee that data will persist durably.

## 2. Caching with Spring Cache

Spring Cache focuses on keeping results for reuse. The application declares one or more caches through **CacheManager**; each cache has its own name and stores values under a cache key. Keys are typically generated from method parameters using default rules or SpEL expressions.

Spring Cache supports commonly used annotations:

- **@Cacheable**: checks the cache before running the method. If a matching value is found, Spring returns that value; otherwise, the method executes and its return value is placed into the cache.
- **@CachePut**: always executes the method and then puts the new result into the cache. This annotation fits when updating the cached value after a write operation.
- **@CacheEvict**: removes one entry or all entries from the cache when data is no longer valid.

The following example enables caching and uses ConcurrentMapCacheManager for an in-memory cache:

~~~java
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager("productById");
    }
}
~~~

A service that reads products can use @Cacheable:

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository productRepository;

    public ProductQueryService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Cacheable(cacheNames = "productById", key = "#id")
    public Product findById(String id) {
        return productRepository.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Product not found: " + id));
    }
}
~~~

When the call passes through the Spring proxy, the first read for ID p-100 runs the method body and queries the repository. If the call succeeds, the result is stored in the productById cache under key p-100. Subsequent calls with the same key can receive the result from the cache without calling the repository.

~~~mermaid
flowchart TD
    A[Caller invokes findById] --> B[Spring Cache checks cache]
    B -->|Cache hit| C[Return cached result]
    B -->|Cache miss| D[Execute method body]
    D --> E[ProductRepository]
    E --> F[KeyValueAdapter]
    F --> G[(Key–Value Store)]
    G --> H[Receive Product]
    H --> I[Store result in cache]
    I --> C
~~~

ConcurrentMapCacheManager in the example is simply a basic choice for development or demonstration. It does not by itself provide TTL, capacity limits, or a cache shared across multiple processes. For real environments, choose a suitable provider—such as Caffeine or Redis—and configure expiration, capacity, serialization, and cache sharing policies as needed. Those policies depend on the provider; Spring Cache annotations do not impose a uniform TTL policy across all cache types.

## 3. Comparing the Two Mechanisms

| Aspect | Spring Data KeyValue | Spring Cache |
|---|---|---|
| Goal | Manage the application's key–value data | Reduce cost of repeated operations by reusing results |
| Managed unit | Objects or records in a keyspace | Return value of an operation, typically a method |
| Identifier | Keyspace combined with object ID | Cache name combined with cache key |
| Typical APIs | KeyValueRepository, KeyValueTemplate, KeyValueOperations | Cache, CacheManager, @Cacheable, @CachePut, @CacheEvict |
| How reads work | Application explicitly calls repository or template | Spring checks the cache when the method is called through caching proxy |
| How writes and deletes work | Application executes save, update, or delete operations | Application updates or evicts cached copies according to policy |
| Querying | Depends on adapter and supported query capabilities | Primarily lookup by cache key; does not replace a domain query API |
| Lifecycle | Follows business rules and application data management operations | Follows the cache provider's expiration, eviction, deletion, and capacity policies |
| Durability | Determined by the data store and adapter configuration | Not guaranteed by the abstraction; depends on provider and configuration |
| On data loss | Can lose application state if this is the primary store | Can typically be recomputed or reloaded from the source of truth |

Names or underlying storage technologies do not determine the role. A KeyValue adapter and a cache provider can both use Map or Redis. Even so, their usage contracts differ: repositories manage records according to a data model; caches manage copies of results by cache name and key.

## 4. Coordinating Storage and Caching

A common design uses a repository for reading/writing data while Spring Cache speeds up repeated lookups. In that setup, read and write flows must stay coordinated:

1. On read, Spring Cache looks up the result by key. On a cache miss, the method queries the repository and stores the result in the cache.
2. On update, the application writes the new data via the repository and updates or evicts the corresponding cache entry.
3. On delete, the application deletes the record in the repository and removes the cache entry so subsequent reads do not receive stale data.

Example using @CachePut to replace the cached value after saving and @CacheEvict to remove the cache entry after deleting:

~~~java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.CachePut;
import org.springframework.stereotype.Service;

@Service
public class ProductCommandService {

    private final ProductRepository productRepository;

    public ProductCommandService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @CachePut(cacheNames = "productById", key = "#result.id")
    public Product save(Product product) {
        return productRepository.save(product);
    }

    @CacheEvict(cacheNames = "productById", key = "#id")
    public void delete(String id) {
        productRepository.deleteById(id);
    }
}
~~~

With @CachePut, the method still executes and the return value is put into the cache. The expression #result.id reads the ID from the returned object. With @CacheEvict, the cache entry with the matching key is removed after the delete method completes successfully under default settings.

This example illustrates synchronizing a single cache by ID. If the application has multiple caches for different data views—such as product lists, product details, and search results—a single update can invalidate multiple cache entries. In that case, clearly identify dependent caches and choose to update individual entries, clear an entire cache, or use an appropriate invalidation event mechanism.

A common bug is writing data through one processing path while forgetting to update the cache. The repository then holds the new value while the cache keeps returning the old value. If multiple instances use separate local caches, evicting the cache on one instance does not automatically remove copies on other instances. Either use a shared cache provider or a mechanism to propagate invalidation across instances.

## 5. Checklist When Choosing

**Choose Spring Data KeyValue as the data store** when the application needs to manage records by ID, has explicit create/read/update/delete operations, and the adapter satisfies storage requirements. Verify durability, backup, recovery, query capabilities, consistency, and multi-instance behavior of the actual adapter.

**Choose Spring Cache to accelerate reads** when an operation may be repeated with the same input, its result can be reused for some period, and the application has clear rules for when results become stale. Select a cache provider based on requirements for TTL, capacity, distribution, serialization, and tolerance for cache loss.

**Use both** when the application needs a place to manage data and a read-acceleration layer. When implementing, be able to answer three questions:

- Which source is the system of record for product data?
- Which write operations must update or invalidate the cache?
- If the cache is cleared, expires, or restarts, can the application regenerate the result from the data source?

Do not treat a cache as the sole store for business data that must live long-term. Conversely, do not add caching if read costs are low or data changes so frequently that keeping cache entries fresh is more complex than the benefit gained.

When both mechanisms share a backend such as Redis, configure separate namespaces or prefixes, serialization rules, and expiration times appropriate to each purpose. Do not rely on internal key formats auto-generated by the adapter or cache provider; those formats may change across versions and configurations.

## 6. Self-Check

1. A Product record needs to be saved and looked up by ID after a user creates a product. Which API should be responsible for this operation?
2. A product read method is called frequently with the same ID and its result can be reused. Which annotation is suitable for avoiding repeated lookups?
3. After updating a product, why might calling repository.save() alone not be enough to ensure the next read receives the updated data?
4. If the KeyValue adapter is using an in-memory Map, what happens to the data when the application process stops?
5. If multiple application instances use separate local caches, how should cache invalidation be handled?

If you can answer these questions, you can distinguish the data storage responsibility of Spring Data KeyValue from the result reuse responsibility of Spring Cache, and understand why an application may need to coordinate both.
