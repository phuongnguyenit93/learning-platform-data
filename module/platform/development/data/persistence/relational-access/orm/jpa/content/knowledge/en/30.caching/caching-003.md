# Evaluating Shared Cache Support by Provider in JPA

In an application using the Java Persistence API (JPA), many requests may repeatedly read the same categories, configurations, products, or reference information. If every request had to query the database, repeated reads could increase latency and I/O cost. **Shared cache**, commonly called the **second-level cache (L2)**, is a mechanism that allows different persistence contexts to reuse entity state previously stored by the provider.

However, having `@Cacheable` annotations in code or calling `EntityManagerFactory.getCache()` **does not prove** that L2 is enabled, performing well, or providing the consistency level required by the business. Aspects such as cache backend, TTL, regions, query cache, distributed invalidation, and statistics typically depend on the provider, version, and deployment configuration.

~~~text
HTTP Request A                    HTTP Request B
      |                                 |
EntityManager A                    EntityManager B
      |                                 |
Persistence Context A              Persistence Context B
   (L1 cache)                         (L1 cache)
      |                                 |
      +---------------+-----------------+
                      |
                      v
                Shared / L2 cache
                  per provider
                      |
                Cache miss/bypass
                      |
                      v
                   Database
~~~

This lesson focuses on how to **evaluate shared cache support by provider** in a verifiable way: distinguishing L1 and L2, interpreting `SharedCacheMode` and `@Cacheable`, using the JPA `Cache` API, clarifying Hibernate/EclipseLink differences, measuring cache hits across two EntityManagers, handling stale data, external SQL, multi-node, multi-tenant setups, and executing tests/benchmarks before enabling in production.

## 1. Distinguishing L1 and L2

### 1.1. First-Level Cache

Each persistence context manages entity instances by identity. Example:

~~~java
EntityManager em = emf.createEntityManager();

try {
    CatalogCategory a =
        em.find(CatalogCategory.class, 10L);

    CatalogCategory b =
        em.find(CatalogCategory.class, 10L);

    System.out.println(a == b);
} finally {
    em.close();
}
~~~

Two `find` calls with the same type/ID in one persistence context typically return the same managed instance. The second call may not need SQL. This is the **first-level cache/identity map**, a core part of the JPA persistence context, not proof of L2.

L1 is tied to managed/detached state, dirty checking, flush, and identity consistency. `SharedCacheMode.NONE` or `@Cacheable(false)` **does not disable L1**.

### 1.2. Shared Cache

L2 can be shared across independent persistence contexts belonging to the same provider/cache configuration.

~~~java
EntityManager first = emf.createEntityManager();
CatalogCategory categoryA;
try {
    categoryA =
        first.find(CatalogCategory.class, 10L);
} finally {
    first.close();
}

EntityManager second = emf.createEntityManager();
CatalogCategory categoryB;
try {
    categoryB =
        second.find(CatalogCategory.class, 10L);
} finally {
    second.close();
}
~~~

If L2 is properly configured and the cache entry is valid, the read in `second` can avoid issuing a SELECT to load that entity. The two Java objects are not necessarily the same instance because each persistence context manages its own identity.

### 1.3. Quick Comparison

| Criterion | L1 | L2 |
|---|---|---|
| Scope | One persistence context | Provider/cache backend |
| Manages managed identity | Yes | Does not replace L1 |
| Mandatory JPA semantics | Yes | API/policy standardized, implementation per provider |
| Shared across two EntityManagers | Not directly | Potentially |
| Evicted via `EntityManagerFactory.getCache()` | No | Yes |
| Automatically shared across JVMs | No | Not by default |
| Guarantees no SQL for any query | No | No |

## 2. Illustrative Model

Suppose there are two entities:

- `CatalogCategory`: a category that changes infrequently and is often re-read.
- `ProductOffer`: current price changes frequently and has writers from a promotions system.

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "catalog_category")
@Cacheable(true)
public class CatalogCategory {

    @Id
    private Long id;

    @Column(nullable = false)
    private String code;

    @Column(nullable = false)
    private String displayName;

    @Version
    private long version;

    protected CatalogCategory() {}

    public Long getId() { return id; }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "product_offer")
@Cacheable(false)
public class ProductOffer {

    @Id
    private Long id;

    @Column(nullable = false)
    private BigDecimal currentPrice;

    @Version
    private long version;

    protected ProductOffer() {}

    public Long getId() { return id; }

    public BigDecimal getCurrentPrice() {
        return currentPrice;
    }
}
~~~

Categories can be a good cache candidate due to a high read/write ratio. Selling prices require stricter freshness if they participate in billing decisions. There is no absolute ban on caching prices; an authoritative read path is needed inside command transactions if the cache may be stale.

## 3. How Much Does JPA Standardize?

Jakarta Persistence provides portable concepts:

- `SharedCacheMode` at the persistence unit.
- `@Cacheable` on entities.
- `EntityManagerFactory.getCache()`.
- `Cache.contains` and eviction operations.
- `CacheRetrieveMode` and `CacheStoreMode` via hints.

Components not comprehensively standardized by JPA:

- Region factories and cache backends.
- TTL, TTI, capacity, and eviction algorithms.
- Vendor-specific cache concurrency strategies.
- Query-result cache, collection cache, natural-ID cache.
- Cache distribution/replication/invalidation across nodes.
- Cache hit/miss statistics APIs.
- Atomic DB commit combined with cache update.
- Operational policies when the cache backend fails.

**JPA standardizes intent and several control APIs; the provider decides many execution details.**

## 4. Five Values of SharedCacheMode

~~~java
SharedCacheMode.ALL
SharedCacheMode.NONE
SharedCacheMode.ENABLE_SELECTIVE
SharedCacheMode.DISABLE_SELECTIVE
SharedCacheMode.UNSPECIFIED
~~~

### 4.1. ALL

Requests applying shared-cache policy to all entity types of the persistence unit under ALL semantics. Should not be used broadly if some entities change constantly or have hard-to-guarantee consistency requirements.

### 4.2. NONE

Requests not using a shared entity cache. L1 persistence context still operates. This is an important baseline for comparing performance/correctness.

### 4.3. ENABLE_SELECTIVE

Caches only entities marked `@Cacheable(true)` per policy. Usually suitable for starting with selected reference entities.

### 4.4. DISABLE_SELECTIVE

By default allows caching entities not marked `@Cacheable(false)`. Easy to accidentally expand caching when adding new entities, so team conventions are required.

### 4.5. UNSPECIFIED

Provider defines behavior. The same code may exhibit different SQL/cache behavior when switching from Hibernate to EclipseLink or changing versions/configs.

### 4.6. Cache Eligibility Matrix

| SharedCacheMode | `@Cacheable(true)` | `@Cacheable(false)` | No annotation |
|---|---|---|---|
| ALL | Per ALL | Per ALL | Per ALL |
| NONE | No L2 | No L2 | No L2 |
| ENABLE_SELECTIVE | Eligible for L2 | No L2 | No L2 |
| DISABLE_SELECTIVE | Eligible for L2 | No L2 | Eligible for L2 |
| UNSPECIFIED | Depends on provider | Depends on provider | Depends on provider |

**Eligible for L2** only states eligibility under standard policy. It does not guarantee the provider is configured with an active cache backend or that an entry is present.

## 5. Declaration in persistence.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="shopPU"
        transaction-type="RESOURCE_LOCAL">

        <class>com.example.shop.domain.CatalogCategory</class>
        <class>com.example.shop.domain.ProductOffer</class>

        <shared-cache-mode>
            ENABLE_SELECTIVE
        </shared-cache-mode>

        <properties>
            <!-- DB and provider properties -->
        </properties>

    </persistence-unit>
</persistence>
~~~

The example uses Jakarta Persistence 3.1 XML. In a Spring application, `EntityManagerFactory` may be configured via Spring Boot properties instead of this file. What matters is **which config source is actually used at runtime**, not merely having an XML file in the repository.

With JPA 2.x, API/hint namespaces may use the `javax.persistence` prefix; with Jakarta Persistence 3.x, use `jakarta.persistence`. Do not mix generations without verifying dependencies/provider.

## 6. @Cacheable Differs from Spring @Cacheable

JPA annotation:

~~~java
import jakarta.persistence.Cacheable;

@Cacheable(true)
@Entity
public class CatalogCategory {
    // ...
}
~~~

differs from Spring method result caching:

~~~java
import org.springframework.cache.annotation.Cacheable;
~~~

The Spring annotation can cache the return value of a method; the JPA annotation expresses shared entity cache eligibility. Both cache layers can coexist, yet they pose **two different invalidation problems**.

### 6.1. @Cacheable(true) Is Not Enough

An entity can still miss L2 because the backend is off, the entry expired, eviction occurred, a bypass hint was passed, update invalidation ran, or a provider-specific execution path was taken.

### 6.2. @Cacheable(false) Does Not Make Every find Run SQL

For an entity already managed in L1, calling `find` again can still skip issuing SQL.

### 6.3. Annotating the Root Does Not Automatically Cache All Children

Collection memberships, child entity state, and lazy associations have separate cache policies. Each type must be checked.

## 7. EntityManagerFactory.getCache()

~~~java
EntityManagerFactory emf = ...;

Cache cache = emf.getCache();
~~~

The `jakarta.persistence.Cache` API supports:

~~~java
boolean present =
    cache.contains(CatalogCategory.class, categoryId);

cache.evict(CatalogCategory.class, categoryId);

cache.evict(CatalogCategory.class);

cache.evictAll();
~~~

### 7.1. contains

Checks whether the cache reports an entry for that type/ID. Do not use this result as a guarantee that the next query issues no SQL: the provider might need associations, query result IDs, version checks, or the entry might be evicted.

### 7.2. evict(type,id)

Removes one entity entry from the shared cache per JPA semantics. Does not delete the database row, is not `em.remove`, and does not auto-refresh existing managed objects.

### 7.3. evict(type)

Requests eviction by entity class; can make many entries cold. Use intentionally rather than after every single-record update.

### 7.4. evictAll()

Evicts the entire shared entity cache. Useful for isolated benchmark baselines; calling it frequently in production can cause sudden DB load spikes.

### 7.5. The Cache API Has No Standard Statistics

JPA `Cache` does not provide hit/miss/put metrics, cache bytes, or TTL. Use extensions from Hibernate/EclipseLink/the cache backend to observe them.

## 8. L1 and L2 Eviction Are Not the Same

~~~java
CatalogCategory category =
    em.find(CatalogCategory.class, categoryId);

emf.getCache().evict(
    CatalogCategory.class, categoryId
);

String name = category.getDisplayName();
~~~

`category` is still a managed instance in the current EntityManager, so `name` may still reflect the previously read value. Evicting L2 does not auto-refresh L1.

| Operation | Target |
|---|---|
| `em.clear()` | Detaches all managed entities from the current context |
| `em.detach(entity)` | Detaches one entity |
| `em.refresh(entity)` | Reloads state of a managed entity |
| `cache.evict(type,id)` | Removes shared cache entry |
| `cache.evictAll()` | Removes shared entity cache |

Caution: `em.clear()` can drop unflushed pending dirty changes from management. `em.refresh()` can overwrite pending values. Do not use them carelessly inside a business transaction just to "test the cache."

## 9. CacheRetrieveMode: Read from L2 or Not?

~~~java
CacheRetrieveMode.USE
CacheRetrieveMode.BYPASS
~~~

- `USE`: Allows the provider to retrieve from the shared cache per policy.
- `BYPASS`: Requests bypassing the shared cache when fetching data for the operation.

~~~java
CatalogCategory category = em.find(
    CatalogCategory.class,
    categoryId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

### 9.1. BYPASS Does Not Bypass L1

If the EntityManager already manages a Category with the same ID, `find` can return the current instance. To verify BYPASS actually reads the DB, use a **fresh EntityManager that does not hold that entity**.

### 9.2. Hint on a Query

~~~java
List<CatalogCategory> categories =
    em.createQuery(
        """
        SELECT c FROM CatalogCategory c
        WHERE c.code LIKE :prefix
        """,
        CatalogCategory.class
    )
    .setParameter("prefix", "E%")
    .setHint(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
    .getResultList();
~~~

The hint affects shared entity cache retrieval per provider semantics; it does not disable the database buffer cache, Spring method cache, or every vendor-specific query-result cache.

## 10. CacheStoreMode: Store or Refresh L2

~~~java
CacheStoreMode.USE
CacheStoreMode.BYPASS
CacheStoreMode.REFRESH
~~~

- `USE` allows storing per cache policy.
- `BYPASS` requests not storing data into L2 for the operation.
- `REFRESH` requests refreshing the shared cache with state fetched from the DB per store mode semantics.

### 10.1. Read DB and Refresh Cache

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);

CatalogCategory category = em.find(
    CatalogCategory.class,
    categoryId,
    hints
);
~~~

Test in a fresh context, because an entity already managed in L1 can cause `find` to return the stale object without performing the intended data retrieval.

### 10.2. Combination Table

| Retrieve | Store | Intent |
|---|---|---|
| USE | USE | Use shared cache normally |
| BYPASS | USE | Do not read from L2, yet can store |
| USE | BYPASS | Can read L2, do not store |
| BYPASS | BYPASS | Bypass retrieve/store L2 |
| BYPASS | REFRESH | Fetch DB state and request L2 update |

Do not turn the table into an absolute SQL-count promise: query path, L1, and provider implementation still dictate execution.

## 11. Hibernate: Support Does Not Mean Configured

Hibernate has second-level cache integrations and region strategies, yet an application merely using Hibernate ORM **does not necessarily have a working L2 cache backend enabled**.

Items to check:

- Hibernate version, integration modules, and JPA API generation.
- `hibernate.cache.use_second_level_cache`, region factory.
- Actual cache backend/provider.
- Entity cacheability, region names, and concurrency strategy.
- TTL/capacity and eviction policy.
- Statistics APIs to measure hits/misses/puts.
- Whether query cache is enabled separately if needed.
- Cluster consistency and transactions.

### 11.1. JCache

Some Hibernate versions use the Hibernate JCache module alongside a JCache provider. Configuration intent may look like:

~~~properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=jcache
~~~

This is not a complete config usable across all versions. You must select the right module, region factory identifier, JCache backend, cache regions, and expiry/sizing.

### 11.2. Hibernate-Specific Annotations

In supported versions:

~~~java
@Cacheable(true)
@org.hibernate.annotations.Cache(
    usage = org.hibernate.annotations.CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog-category"
)
@Entity
public class CatalogCategory {
    // ...
}
~~~

The `org.hibernate.annotations.Cache` annotation is not portable across all JPA providers. It can help declare Hibernate-specific regions/strategies when appropriately configured.

### 11.3. Hibernate Statistics

The provider can expose L2 hits, misses, puts, and per-region counters. Use them in integration tests, but do not treat them as methods of JPA `Cache`.

## 12. EclipseLink: Shared Object Caching Has Distinct Characteristics

EclipseLink has its own shared identity maps/caches and caching policies. Default shared caching may differ from Hibernate depending on the version.

Check:

- Whether shared caching is enabled by default on entity types.
- How `SharedCacheMode` and `@Cacheable` are applied.
- Cache size/type/expiry and invalidation.
- Identity map/shared object cache behavior.
- Cache coordination across multiple nodes.
- Whether external DB changes are detected.
- Query result cache if used.
- How cache hits/SQL are measured.

An EclipseLink-specific property in applicable configurations:

~~~properties
eclipselink.cache.shared.default=true
~~~

This **is not a portable JPA property**. Do not copy this property over to Hibernate or assume one setting finishes configuring a distributed cache.

### 12.1. Do Not Compare Providers Using Accidental Defaults

If Hibernate runs cache-off and EclipseLink runs cache-on, a small benchmark cannot conclude that EclipseLink has a better query engine. Compare under the same read/write workload and correctness SLA with equivalent policies.

## 13. Capability Matrix by Provider

| Capability | Standard JPA | Hibernate | EclipseLink |
|---|---|---|---|
| Persistence context/L1 | Yes | Yes | Yes |
| `SharedCacheMode` | Yes | Corresponding implementation | Corresponding implementation |
| `@Cacheable` | Yes | Per configuration | Per configuration |
| `Cache.contains/evict` | Yes | Has implementation | Has implementation |
| Retrieve/store hints | Yes | Test query path/version | Test query path/version |
| Region/cache backend | No | Vendor/backend-specific | Vendor-specific |
| TTL/capacity | No | Cache backend/provider | Cache backend/provider |
| Query-result cache | Not portable | Extension | Extension |
| Collection cache | Not portable | Extension | Extension |
| Distributed coordination | No | Backend/deployment-specific | Coordination/deployment-specific |
| Hit/miss statistics | Not in JPA Cache | Provider-specific | Provider-specific |
| External SQL invalidation | No blanket guarantee | Must be tested | Must be tested |

Do not conclude "provider X supports every cache type better" solely from the matrix. It identifies standard scope and items that must be verified on the actual stack.

## 14. How to Test Real Caching with Two EntityManagers

This is the pivotal test:

~~~java
Cache cache = emf.getCache();

cache.evict(CatalogCategory.class, categoryId);

// First persistence context.
EntityManager emA = emf.createEntityManager();
CatalogCategory a;

try {
    a = emA.find(
        CatalogCategory.class, categoryId
    );
} finally {
    emA.close();
}

// Second persistence context.
EntityManager emB = emf.createEntityManager();
CatalogCategory b;

try {
    b = emB.find(
        CatalogCategory.class, categoryId
    );
} finally {
    emB.close();
}

assertNotNull(a);
assertNotNull(b);
assertEquals(a.getId(), b.getId());
~~~

These assertions only check objects/data. To confirm an **L2 hit**, record SQL counts or provider L2 statistics between the two runs.

### 14.1. Measurement Plan

~~~text
1. Evict Category ID from cache
2. Reset counters in test harness
3. EM A find -> close -> measure SELECT/L2 put
4. EM B find -> close -> measure SELECT/L2 hit
5. Compare against SharedCacheMode.NONE
6. Verify category values are still accurate
~~~

Do not treat zero SQL inside the same EM as proof of L2. Do not assume a cache hit prevents all EAGER/LAZY associations from issuing SQL.

### 14.2. Cache.contains Is a Secondary Indicator

`cache.contains(type,id)` is useful for observing entry presence, yet it does not guarantee the next query will emit no SQL: the entry can be evicted at any time or the query might need other data.

## 15. BYPASS and REFRESH Test Suite

An acceptance suite:

- Warm the Category entry in L2.
- Update Category using an independent transaction.
- Commit.
- Read with a fresh EM using the default cache policy.
- Read with another fresh EM using retrieve BYPASS.
- Read with another fresh EM using retrieve BYPASS + store REFRESH.
- Check values, SQL counts, and L2 state after refresh.

Example:

~~~java
EntityManager em = emf.createEntityManager();

try {
    CatalogCategory c = em.find(
        CatalogCategory.class,
        categoryId,
        Map.of(
            "jakarta.persistence.cache.retrieveMode",
            CacheRetrieveMode.BYPASS,
            "jakarta.persistence.cache.storeMode",
            CacheStoreMode.REFRESH
        )
    );

    assertNotNull(c);
} finally {
    em.close();
}
~~~

Do not reuse an EM that already manages Category; L1 can mask the test result.

## 16. Entity Cache vs. Query-Result Cache

A query:

~~~java
List<CatalogCategory> categories =
    em.createQuery(
        """
        SELECT c FROM CatalogCategory c
        WHERE c.code LIKE :prefix
        ORDER BY c.code
        """,
        CatalogCategory.class
    )
    .setParameter("prefix", "A%")
    .getResultList();
~~~

can still run SQL to find IDs matching the filter, even if Category entities are already cached by ID.

### 16.1. Query Cache Is a Vendor Extension

A query-result cache can store result lists/IDs for a query + parameters. JPA `Cache.contains(Entity.class,id)` is not an API for checking query-result entries.

### 16.2. Query Cache Invalidation Differs from Entity Cache

If Category changes its `code`, the result set of `LIKE 'A%'` can change. Invalidating one entity entry is not enough to prove the query-result cache was updated.

### 16.3. Distinguishing the Layers

| Cache | Content | Standard JPA? |
|---|---|---|
| L1 | Managed entity state | Yes |
| L2 | Shared entity state | Has API/policy |
| Query cache | Query results/IDs | Not portable |
| Collection cache | Collection membership/state | Not portable |
| Natural-ID cache | Natural key lookup | Not portable |
| Spring cache | Method return values | Not JPA |
| HTTP cache | Response representation | Not JPA |
| DB buffer cache | Data/index pages | Not JPA |

## 17. L2 Does Not Automatically Fix Lazy Loading or N+1

An Order has:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
~~~

An L2 hit on the Order root does not guarantee `lines` is initialized. If Order becomes detached and `lines` has not loaded, Hibernate `LazyInitializationException` can still occur.

If a loop reads 100 Orders and invokes the lazy Customer getter, a warm cache can reduce SQL. Yet a cold cache can still trigger N+1. The right solution at the query layer is a fetch plan/DTO projection/batch fetch—not relying on cache "luck" to mask poor design.

### 17.1. Separate Collection Cache

Verify collection membership caching, child entity caching, invalidation when adding/removing a Line, nested associations, and native SQL child updates. Do not infer a collection cache hit from an entity L2 hit.

### 17.2. JOIN FETCH and L2

A JPQL JOIN FETCH may actively load the association from the DB, even if some entity state is cached. Query plans, association cardinality, and pagination still need independent optimization.

## 18. Cache Consistency on Data Writes

Common write paths:

1. Managed entity update via JPA.
2. JPQL bulk UPDATE/DELETE.
3. Native SQL.
4. External JDBC service.
5. Database triggers.
6. ETL or admin scripts.
7. Another application instance using the same provider.
8. Another application using a different provider/backend.

A sound shared cache must have a clear policy for each write path. `@Version` supports optimistic locking for managed updates, yet **does not automatically make every external SQL update emit invalidation**.

### 18.1. Managed Update and Rollback

Test:

~~~text
Warm L2
BEGIN transaction
Modify managed Category
FLUSH
ROLLBACK
Read Category with fresh EM
~~~

The outcome must not treat rolled-back changes as committed state.

### 18.2. Bulk JPQL DML

~~~java
int changed = em.createQuery(
        """
        UPDATE CatalogCategory c
        SET c.displayName = :newName
        WHERE c.code = :code
        """
    )
    .setParameter("newName", "Electrical")
    .setParameter("code", "ELECTRICAL")
    .executeUpdate();
~~~

Bulk DML bypasses per-entity managed lifecycle/dirty checking unlike normal entity updates. Providers may have mechanisms to invalidate related cache regions, yet behavior depends on provider/version. Do not assume every bulk update automatically keeps L1 and L2 in sync.

### 18.3. External SQL

~~~sql
UPDATE catalog_category
SET display_name = 'Electronics'
WHERE code = 'ELECTRICAL';
~~~

If the script bypasses the provider, L2 may not be notified. You need eviction events, TTL, cache coordination, or cache bypass for critical reads.

## 19. Order of Commit and Invalidation

### 19.1. Evict Before Commit

If the application evicts L2 before the DB commits, another request can miss, reload the old committed state, and write that stale entry back into L2.

### 19.2. Evict After Commit

There is a window where the DB has committed while the cache is not yet invalidated. If the process crashes before the eviction event, the stale entry can persist longer.

### 19.3. What Does This Mean?

JPA does not standardize `Cache.evict` as an atomic part of DB commit. If the domain needs strict read-after-write consistency across nodes, there must be a compliant protocol/provider integration, or cache bypass on that read path. A short TTL only shrinks the stale window rather than guaranteeing immediacy.

## 20. Local L2 Cache vs. Cluster Cache

~~~text
App Node A -> EntityManagerFactory A -> L2 A
                                         |
                                         v
                                      Database
                                         ^
                                         |
App Node B -> EntityManagerFactory B -> L2 B
~~~

Two L2 caches can be independent. If A updates the DB, B may retain the old entry.

### 20.1. Deployment Models

- Independent local caches.
- Local caches with invalidation messages.
- Shared distributed backing cache.
- Near-cache + distributed backend.

### 20.2. Crucial Questions

- Is cache data genuinely shared or does it only receive evictions?
- Can invalidation messages be lost?
- Is there replication lag?
- When a node goes offline and reconnects, how is the cache rebuilt?
- Are DB commit and cache update atomic?
- When the cache backend goes down, does it fall back to DB or fail?
- Do namespaces/keys distinguish tenants?

The JPA standard does not provide all these answers; read backend documentation and test in the actual topology.

## 21. Provider-Specific Concurrency Strategies

Some Hibernate integrations support terms such as:

- `READ_ONLY`.
- `NONSTRICT_READ_WRITE`.
- `READ_WRITE`.
- `TRANSACTIONAL`.

### 21.1. READ_ONLY

Suitable for immutable/read-only entities. If a nightly job still modifies the DB without invalidating the cache, there is stale risk.

### 21.2. NONSTRICT_READ_WRITE

Allows a less strict consistency policy in some cases; requires a clear SLA on the stale window.

### 21.3. READ_WRITE

Provides provider/backend cache update coordination, yet does not guarantee automatic sync with every external raw SQL writer.

### 21.4. TRANSACTIONAL

Requires compatible backend/transaction manager integration; not available by default merely because JPA runs inside a transaction.

**Do not copy strategy names mechanically between Hibernate and EclipseLink.** Compare with correctness tests, not just configuration names.

## 22. Cache Capacity and Performance

A cache has bounded memory, entry sizes, TTL/TTI, and backend-specific eviction policies.

### 22.1. Working Set

If 10 million entities are read sparsely yet only 20,000 hot IDs appear regularly, analyze the working set and capacity rather than caching everything by default.

### 22.2. Memory and Garbage Collection

L2 can increase heap/off-heap usage, metadata, serialization, and GC pressure. Query counts may drop while P99 latency rises if cache overhead is high.

### 22.3. Warm and Cold Cache

Benchmarks must cover cold starts, warm states, and mixed reads/writes. Measuring only 100% hits does not reflect auto-scaling/restarts/evictions in production.

### 22.4. Thundering Herd

After mass eviction or a cache outage, many requests simultaneously miss hot keys and hit the DB. Proper capacity planning, warm-up, load protection, or rate limiting is needed.

### 22.5. Hit Ratio

\[ \text{Hit ratio} = \frac{\text{L2 hits}}{\text{L2 hits} + \text{L2 misses}} \]

Use consistent provider metric definitions. A high hit ratio does not guarantee a fast endpoint if remote cache networking, deserialization, or GC is expensive.

## 23. Multi-Tenant Data Isolation

Suppose:

~~~text
Tenant A: Category local ID 10 = Electronics
Tenant B: Category local ID 10 = Books
~~~

If cache keys use only local ID and the provider/application fails to isolate tenants properly, cross-tenant data leakage can occur.

### 23.1. Multi-Tenancy Policy

Verify tenant ID is part of cache identity/namespace per provider multi-tenancy integration or that the data model uses globally unique keys. Do not assume a `WHERE tenantId` in a query always fixes an incorrect cache key collision.

### 23.2. Cache Does Not Replace Authorization

An `em.find(Class,id)` cache hit still needs security/tenant validation before returning data. Caching only optimizes retrieval; it does not decide access permissions.

### 23.3. Sensitive State

Permissions, entitlements, tokens, payments, and personal data need dedicated retention/expiry/eviction/encryption/access policies. If immediate revocation is required, do not use a stale cache without a coherence mechanism.

## 24. Provider Evaluation Criteria

| Group | Key Questions |
|---|---|
| Portability | Do SharedCacheMode and hints work as expected? |
| Configuration | Are backend/region factory enabled? |
| Entity coverage | Which mappings are cacheable? |
| Correctness | Does it return stale data beyond SLA? |
| Invalidation | How are JPA/native/external updates handled? |
| Transaction | Are commit/rollback reflected accurately? |
| Query behavior | Are query/collection caches separate? |
| Cluster | Is invalidation across 2+ JVMs reliable? |
| Tenant isolation | Does cache identity distinguish tenants? |
| Performance | Do SQL count, P95/P99 improve? |
| Resources | Are RAM/GC/cache network acceptable? |
| Failure | Is there a clear policy for backend down/partition? |
| Operations | Are metrics, alerts, and rollback configs in place? |

### 24.1. Do Not Ask Only "Does It Support Caching?"

Ask under **what conditions** caching is supported: provider/version, backend, region strategy, entity type, query path, single-node or cluster, DB dialect, and transaction manager.

### 24.2. Do Not Treat Speed as the Sole Criterion

A fast provider returning stale data outside the SLA fails requirements. Correctness and tenant isolation are prerequisites.

## 25. Benchmark Report Template

| Profile | Data Correctness | L2 Hit Ratio | SELECT/request | P95 Latency | RAM | Notes |
|---|---|---|---|---|---|---|
| Hibernate L2 off | Not measured | — | Not measured | Not measured | Not measured | Baseline |
| Hibernate selective | Not measured | Not measured | Not measured | Not measured | Not measured | Backend/region |
| EclipseLink cache off | Not measured | — | Not measured | Not measured | Not measured | Baseline |
| EclipseLink selective | Not measured | Not measured | Not measured | Not measured | Not measured | Cache policy |
| Tuned provider backend | Not measured | Not measured | Not measured | Not measured | Not measured | TTL/strategy |

Do not invent fake numbers. When comparing, hold schema, database, connection pool, heap, workload, hit distribution, read/write ratio, and consistency contract equivalent.

### 25.1. Required Metadata to Record

~~~text
JPA API version:
Provider and version:
Cache backend and version:
Java runtime:
Database and dialect:
Transaction manager:
SharedCacheMode:
Cacheable entity list:
Region/TTL/capacity:
Instance count:
External writers:
Stale-data SLA:
Observed SQL/hit/miss/latency:
~~~

## 26. Minimum Acceptance Test Suite

### Test A — L1 Not Confused with L2

Within the same EntityManager, call `find` twice with the same ID and measure identity/SQL.

### Test B — Two Persistence Contexts

EM A loads and closes; EM B loads; observe L2 hit and SELECT count.

### Test C — Cache Off Baseline

`SharedCacheMode.NONE`; measure SQL and latency.

### Test D — Selective Policy

With `ENABLE_SELECTIVE`, Category is cacheable while Offer is not cacheable per policy.

### Test E — Evict

Warm an entry, evict by ID, open a new EM, and observe miss/SQL.

### Test F — Retrieve BYPASS

Read in a new EM, verifying BYPASS actually avoids L2 retrieval.

### Test G — Store REFRESH

Read DB after an external update using BYPASS + REFRESH, then inspect the new entry.

### Test H — Transaction Commit

Managed update commits; another EM reads the right state.

### Test I — Transaction Rollback

Update then roll back; cache must not return uncommitted state as committed.

### Test J — Bulk/Native SQL

Warm cache then update via bulk JPQL or external SQL; verify stale/evict policy.

### Test K — Cluster

Node A commits update; node B reads within SLA.

### Test L — Tenant Isolation

Two tenants sharing the same local ID must not misread each other's cached data.

### Test M — Backend Outage

Cache down; application falls back/fails per policy without returning bad data.

### Test N — Query/Collection Cache

If provider extensions are enabled, test query-result membership, collection mutations, and invalidation separately.

## 27. An External Writer Test

~~~text
EM A:
  find Category#10, warm L2
  close

JDBC transaction:
  UPDATE catalog_category
  SET display_name = 'New Name'
  WHERE id = 10
  COMMIT

EM B:
  find Category#10 with default cache policy
  close

EM C:
  find Category#10 with retrieve BYPASS
  close

Compare:
  Returned values
  SQL/statistics
  Whether stale window is acceptable
~~~

Do not assume EM B is definitely stale or definitely fresh; that is precisely what **the provider evaluation must verify**. Using fresh EMs prevents L1 from masking results. Ensure the external update commits before reading and clean up fixtures after the test.

## 28. Common Thinking Errors

| Claim | Why Wrong |
|---|---|
| `@Cacheable(true)` means L2 is on | Missing backend/config |
| Two finds in one EM with no SQL means L2 hit | Could be L1 |
| Evict auto-refreshes managed entities | L2 and L1 are distinct |
| BYPASS reads DB even if L1 already has entity | BYPASS only applies to shared cache |
| `Cache.contains` true guarantees zero SQL | Queries/associations/races can still issue SQL |
| L2 auto-caches all JPQL query results | Query cache is a separate feature |
| Root cached means Lines cached | Collection cache is separate |
| L2 fixes N+1 | Fetch plan needs optimization |
| Shared means all pods share data | Requires distributed coordination |
| @Version auto-invalidates raw SQL | External writers may not notify |
| TTL guarantees immediate consistency | TTL allows a stale window |
| READ_WRITE handles all external writers | No blanket guarantee |
| Caching every entity is faster | Has memory/write/eviction overhead |
| Query cache is a portable JPA API | No |
| Switching Hibernate to EclipseLink requires no changes | Vendor extensions and defaults differ |
| Cache hit auto-verifies permissions | Authorization is still mandatory |

## 29. Practice Exercises

### Exercise 1. L1 or L2?

Two `find` calls with the same ID in one EntityManager emit only one SELECT.

**Answer:** Does not prove L2; can be caused by L1.

### Exercise 2. ENABLE_SELECTIVE

Category has `@Cacheable(true)`, Offer has no annotation.

**Answer:** Category is opted in; Offer is not selected under this shared mode.

### Exercise 3. DISABLE_SELECTIVE

Offer has `@Cacheable(false)`.

**Answer:** Offer is excluded from shared cache; unannotated entities are normally eligible for caching.

### Exercise 4. NONE

**Question:** Does it disable the identity map?

**Answer:** No. L1 still operates.

### Exercise 5. UNSPECIFIED

Two providers using this mode yield different SQL counts.

**Answer:** Defaults depend on the provider; record config/version and use an explicit policy for comparisons.

### Exercise 6. Evict

Evict Category#10 while the current EM still holds the old object.

**Answer:** Evicting L2 does not remove the L1 managed instance.

### Exercise 7. BYPASS

An EM already manages Category; `find` same ID with BYPASS still has old data.

**Answer:** Bypassing shared cache does not force L1 reload. Test with a fresh EM.

### Exercise 8. Refresh Cache

Need to read the DB and update the L2 entry.

**Answer:** Try retrieve BYPASS + store REFRESH in a fresh context; verify provider behavior.

### Exercise 9. Query Cache

SELECT Categories with LIKE still runs SQL when entity L2 is warmed.

**Answer:** Entity cache does not automatically store query-result membership.

### Exercise 10. @Version

External SQL updates Category without notifying L2.

**Answer:** `@Version` does not automatically shield the cache from all external writes.

### Exercise 11. Two JVMs

Node A updates; node B has a local cached entry.

**Answer:** Appropriate invalidation/coordination is needed to guarantee freshness.

### Exercise 12. Cross-Tenant Key

Two tenants have ID=10 with different data.

**Answer:** Cache keys/namespaces must distinguish tenants; test isolation.

### Exercise 13. High Hit, Slow API

95% L2 hit rate, yet P99 increased.

**Answer:** Measure cache networking, CPU/GC, serialization, and memory; hit ratio is not the end goal.

### Exercise 14. Spring @Cacheable

Spring cache exists on the service and JPA `@Cacheable` on the entity.

**Answer:** Two different cache layers requiring independent invalidation policies.

### Exercise 15. Provider Migration

Switching Hibernate to EclipseLink while keeping Hibernate-specific region properties.

**Answer:** No portability guarantee; reconfigure and run acceptance tests.

### Exercise 16. Cache Backend Down

**Answer:** Need fallback/timeout/error policy, plan DB capacity, and check correctness.

### Exercise 17. Bulk UPDATE

JPQL bulk UPDATE changes a field while EM manages the old entity.

**Answer:** L1 can be stale; also test L2 invalidation per provider.

### Exercise 18. Cache All

An app has millions of frequently changing Orders and enables ALL.

**Answer:** Likely inefficient with heavy invalidations and stale risk; start selectively with read-mostly data.

### Exercise 19. Collection Cache

Order root hits L2, yet `order.getLines()` still emits SQL.

**Answer:** Root caching does not automatically imply collection membership is cached.

### Exercise 20. TTL

30-second TTL, requirement is to see every committed update within one second.

**Answer:** TTL alone is insufficient; need an invalidation/consistency protocol or bypass for authoritative reads.

## 30. Provider Evaluation Checklist

1. Are JPA provider and version recorded?
2. Is the cache backend/module actually installed?
3. Is SharedCacheMode explicit or UNSPECIFIED?
4. Is `@Cacheable` applied to the right entities?
5. Were two separate EntityManagers tested?
6. Are L1, L2, and query cache distinguished?
7. Are SQL instrumentation and cache hit/miss metrics in place?
8. Were `Cache.contains`, `evict`, `evictAll` tested?
9. Was it tested that L1 retains instances after L2 eviction?
10. Was retrieve BYPASS verified in a fresh EM?
11. Does store REFRESH refresh entries as intended?
12. Were managed updates, commits, and rollbacks tested?
13. Were JPQL bulk and external SQL tested?
14. Is there a data freshness SLA?
15. Are query/collection caches tested separately if used?
16. Was multi-node cache coordination tested?
17. Do cache keys distinguish tenants?
18. Is authentication/authorization enforced before returning cached data?
19. Are TTL, capacity, and eviction policies defined?
20. Does the working set fit in memory?
21. Were cold/warm/mixed read/write workloads tested?
22. Are DB CPU, heap/GC, and P95/P99 observed?
23. Were backend outages and fallbacks tested?
24. Is stale cache avoided for critical write decisions?
25. Are provider-specific extensions documented?
26. Are contract tests present for provider upgrades/migrations?
27. Are targeted eviction and config rollback plans ready?
28. Is there clear operational ownership for handling stale incidents?

## 31. Decision Flow

~~~text
              Should shared cache be enabled for entity?
                            |
                            v
                  Read-heavy, write-light?
                      /           \
                    No            Yes
                     |             |
                     v             v
                Consider        Define SLA for
               not caching    stale/invalidation
                                   |
                                   v
                         SharedCacheMode +
                         @Cacheable
                                   |
                                   v
                       Configure provider/backend
                                   |
                                   v
                        Test two EntityManagers
                                   |
                                   v
                       Test commit/rollback/
                       bulk SQL/external writers
                                   |
                                   v
                        Test multi-node/tenant
                                   |
                                   v
                         Correctness meets SLA?
                            /           \
                          No            Yes
                           |             |
                           v             v
                       Disable/rework  Measure P95, SQL,
                       coherence       hit ratio, RAM
                                         |
                                         v
                                 Measurable benefit?
                                   /         \
                                 No          Yes
                                  |           |
                                  v           v
                              Disable/tune  Enable selectively
                                             + monitor
~~~

## 32. Summary

**JPA's shared cache is an optimization tool for reads across persistence contexts, not a guarantee that every provider enables or coordinates caching identically.** JPA standardizes `SharedCacheMode`, `@Cacheable`, `EntityManagerFactory.getCache()`, and retrieve/store hints. Meanwhile, backends, region policies, query/collection caches, TTL, metrics, and cluster consistency are provider/version-dependent decisions.

Key principles:

1. **L1 always belongs to the persistence context; L2 is an optional shared layer per provider and config.**
2. **Two `find` calls in the same EM do not prove L2.** Measure across two independent EMs.
3. **ENABLE_SELECTIVE is usually easier to control when starting out**, especially for read-heavy, write-light reference data.
4. **`@Cacheable(true)` only expresses eligibility**; you must verify cache backend, regions, and SQL behavior.
5. **The Cache API evicts L2 rather than auto-refreshing L1**; bypassing shared cache also does not make managed instances disappear.
6. **Entity cache, query-result cache, and collection cache are different mechanisms**; do not extrapolate from one L2 hit.
7. **Hibernate and EclipseLink have different defaults/extensions**, requiring exact reporting of provider version/cache integration.
8. **Bulk DML, native SQL, external writers, and multi-node deployments are critical invalidation test cases.**
9. **@Version, TTL, and cache hit ratio do not replace an explicit consistency SLA.**
10. **Tenant isolation, security, and business correctness always outrank SQL reduction gains.**
11. **Benchmark with realistic data/workloads**, including cold/warm cache, read/write mix, SQL count, P95/P99, and memory.
12. **Enable shared cache in a controlled manner**, with observability, fallbacks, and regression tests upon provider upgrades/migrations.

Evaluating shared caching does not stop at "does the provider support it?", but must establish **under what configuration, within what scope, to what degree of data accuracy, who owns invalidation on updates, and how much performance actually improves**. Only once those are demonstrated does shared caching become a reliable optimization in a JPA application.
