# Prerequisites for Using Second-Level Cache and Choosing a Compatible Provider in Hibernate ORM

## 1. Problem: the same reference data is read thousands of times

Suppose an e-commerce application uses Hibernate ORM. Every request displaying an order needs the shipping country name, product category, or reference tax rate details. Such data is read frequently but rarely changes.

Business code might call:

~~~java
Country country = entityManager.find(Country.class, countryId);
~~~

When each HTTP request opens a new persistence context, Hibernate typically has to look up `Country` again. If `Country` is in the **current Session's** cache, no SQL is needed; however, an object in a previous Session does not automatically exist in a new Session.

Hibernate provides a **second-level cache (L2 cache)** so that a subset of persistent data can be shared across multiple Sessions/EntityManagers belonging to the same `SessionFactory`. With a compatible provider, repeated reads can be served from cache instead of always hitting the database.

However, the critical question is not "how do I turn caching on?" but rather:

> Which data should be cached, how strict are the consistency requirements, and which provider is genuinely compatible with the Hibernate version, transactions, and deployment architecture?

If chosen poorly, an L2 cache can cause the application to **read stale data**, waste heap memory, become hard to debug, degrade performance, or cause issues across multiple instances. For inventory or monetary balances, returning stale data can cause far worse consequences than the cost of an extra query.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish between first-level cache, second-level cache, query cache, and application-level cache.
2. Identify the conditions under which L2 cache delivers real benefits.
3. Decide which entities, collections, and data **should not** be cached.
4. Distinguish among `READ_ONLY`, `NONSTRICT_READ_WRITE`, `READ_WRITE`, and `TRANSACTIONAL` strategies.
5. Understand the roles of `@Cacheable`, `@Cache`, and `SharedCacheMode`.
6. Select a provider based on Hibernate version, Java/Jakarta/JCache, multi-node topology, and transactions.
7. Configure a demonstrative Hibernate JCache setup with Ehcache 3.
8. Control cache regions, TTL, capacity, eviction, out-of-ORM updates, and query cache.
9. Measure hits/misses/puts, SQL, and latency across independent Sessions.
10. Design integration tests and a rollback plan when deploying caching to production.

This article uses Java 17+, Jakarta Persistence, and Hibernate ORM 6.x as illustrative context. Artifact names, properties, SPI APIs, and provider capabilities can change across versions. When applying this, you must check the **compatibility matrix for your specific versions**, rather than relying solely on a library having "cache" in its name.

## 2. Four cache scopes easily confused

Before choosing a provider, determine which layer holds the data.

| Layer | Scope | Role | Automatically shared across requests? |
|---|---|---|---|
| Persistence context / first-level cache (L1) | One Session/EntityManager | Identity map, managed entity tracking, and dirty checking | No, if requests use separate Sessions |
| Second-level cache (L2) | SessionFactory and provider region mechanism | Holds cached entity/collection/natural-id data across Sessions | Yes, within the scope supported by the provider |
| Hibernate query result cache | Eligible queries, coordinated with Hibernate cache regions | Reuses cached query results while valid | Yes, when enabled and query opts in |
| Spring Cache/Redis/application cache | Service/application layer | Caches DTOs, responses, or custom values | Depends on application configuration |

L1 **is always a core component of the persistence context**. When an entity is already loaded and managed in the same Session, Hibernate normally returns the same instance by identifier key. L2 does not replace L1.

### 2.1. Read path by ID

~~~mermaid
flowchart TD
    A[Session.find Country by ID] --> B{Entity in L1?}
    B -->|Yes| C[Return managed instance]
    B -->|No| D{Entity eligible for L2?}
    D -->|No| G[SELECT from database]
    D -->|Yes| E{Valid entry in L2?}
    E -->|Hit| F[Build/hydrate managed entity in Session]
    E -->|Miss| G
    G --> H[Hydrate entity, consider putting entry into L2]
    H --> F
~~~

This diagram is a conceptual model. Actual execution also depends on cache mode, access strategy, inheritance, fetch plan, locking, provider, and transaction completion timing.

An **L2 hit does not mean the application receives the exact same Java object** used previously by another Session. Hibernate reconstructs or synchronizes the entity state for the current persistence context; the identity of the managed object is bound to that Session. L2 is not a pool of live managed entity objects for multiple threads to mutate directly.

### 2.2. L2 and query cache are different

If you call:

~~~java
entityManager.find(Country.class, 42L);
~~~

Hibernate can check the entity L2 cache by ID if `Country` is cached.

However, the query:

~~~hql
select c
from Country c
where c.isoCode = :code
~~~

does not automatically have its result cached simply because `Country` is cached in L2. Hibernate may still need to run the query to determine which IDs match the condition. **The query cache is a separate mechanism** that must be enabled and opted into on eligible queries.

### 2.3. L2 does not replace transactions or database constraints

A cache can avoid some SELECTs, but it is not the source of truth for:

- Unique key checks.
- Row locking to prevent concurrent writes.
- Guaranteeing non-negative balances and inventory.
- Atomic compare-and-swap/version checks.
- Referential integrity and transaction durability.

These rules still must be enforced using appropriate database transactions and constraints.

## 3. When is second-level caching actually beneficial?

First, you need a measurable hypothesis:

> The same entity/collection is read repeatedly across different Sessions; the data rarely changes; reducing round-trips to the database outweighs cache management costs.

### 3.1. High read-to-write ratio

Typically good candidates:

- Countries, provinces/cities, unit-of-measure tables.
- Rarely changing product category tables.
- Relatively stable reference configuration groups.
- Versioned business rules with rare updates.
- Moderately sized metadata reused across many requests.

This data typically has a **read-many/write-rarely** profile. If 10,000 requests read the same Country ID, cache hits can eliminate many redundant SELECTs after warm-up.

Conversely, if every read queries a previously unseen ID, the cache suffers a high miss rate and wastes memory without saving many queries.

### 3.2. Sufficiently stable data

There is no universal "fewer than X updates/hour is safe" threshold for all systems. You must consider:

- Does the data change during peak hours?
- When it changes, do nodes need to see the change immediately or can there be a delay?
- Are updates performed via JDBC, native SQL, ETL, stored procedures, or other applications outside Hibernate?
- Does a stale cached value cause a minor UI glitch or a business violation?
- Is there a reliable eviction/invalidation mechanism?

In particular, "rarely changes" does not mean "stale reads are acceptable". A configuration that changes once a year but governs access permissions or legal obligations may still be unsuitable for loose caching.

### 3.3. Hot dataset fits in memory

If a table has 50 million entities but only a few hundred keys are read repeatedly each day, caching can be useful with proper capacity limits. If every ID is read exactly once, L2 generally yields no meaningful hits.

Measure:

- Number of unique keys accessed in a time window.
- Hot/cold distribution (top 1%, 10% of keys).
- Average size of a cache entry.
- Frequency of misses and evictions.
- Actual lifetime of data in the cache.

Do not size cache capacity by the total row count in the table when only a small working set matters.

### 3.4. L2 reduces real cost, not just SQL counts on paper

Cache lookup costs include hash/key creation, locking, serialization/deserialization, network (if distributed), GC, invalidation, and observability. L2 is effective when reading from cache is **significantly cheaper** than reading from the DB at a sufficiently high hit rate.

A **hypothetical example**, not a benchmark:

~~~text
DB SELECT for one entity:                 8 ms
Cache hit + hydrate:                      0.5 ms
Cache miss then database read:            8.5 ms
Assumed hit rate:                         90%

Approximate average = 0.9 × 0.5 + 0.1 × 8.5
                    = 1.3 ms
~~~

This simple calculation excludes write invalidation, warm-up, cache clustering, memory pressure, and mixed workloads. It merely illustrates why both **hit rate** and **cost per hit** matter.

## 4. When should L2 cache NOT be enabled?

Do not treat caching as a default optimization for all entities.

| Data type | Risk | Better approach |
|---|---|---|
| Continuously updated inventory/available stock | Reading stale inventory leads to wrong decisions | Transactions/locking or read models with clear semantics |
| Wallet/account balances, real-time credit limits | Financial discrepancies and concurrency bugs | Consistent queries/transactions, versioning, constraints |
| Very frequently updated entities | Constant invalidation, low hit rate | Do not cache or evaluate another read model |
| Read-once entities | High cache misses, wasted memory | Read directly from DB |
| Very large BLOB/CLOB/JSON | Heavy memory entries, expensive serialization | Projections and specialized caching when needed |
| Sensitive per-user data/rapidly changing permissions | Hard to enforce authorization and revocation | Enforce permissions on every access; consider not caching |
| Large, continuously mutating collections | Heavy entries, frequent invalidation | Paginated child queries |
| Tables frequently updated by external systems | No reliable eviction | Do not cache or enforce mandatory cache sync |

### 4.1. Be careful with financial state

A cached `PaymentStatus` used to display "Paid" should not by itself become the sole basis for shipping goods or settling a payment. Even if `READ_WRITE` is used, the system still must verify transactions/versions and status conditions in the database per business rules.

### 4.2. Do not cache just to hide N+1

If code executes 100 times:

~~~java
for (Order order : orders) {
    order.getCustomer().getName();
}
~~~

those 100 lazy lookups might be served by L2 after warm-up, lowering SQL count. Yet the fetch plan is still poorly designed. When the cache is cold, the SQL pressure returns. Fix N+1 first using a to-one fetch join, DTO projection, batch fetching, or a proper fetch plan, then measure whether L2 adds further value.

### 4.3. Caching does not fix missing indexes

A query that is slow because its `WHERE` clause lacks an index remains slow on every miss. Query caching only masks part of the symptom if requests repeat identical parameters and data does not change. Inspect the SQL plan and indexes before deciding to cache.

## 5. Prerequisites before choosing a provider

Before adding a cache library, answer:

1. **Which Hibernate version?** 5.x, 6.x, and minor versions differ in SPIs/adapters and dependencies.
2. **Which Java/Jakarta version?** Some `javax.*` packages still exist in JCache even though JPA moved to `jakarta.*`.
3. **How many nodes does the app have?** Single JVM, multiple replicas, auto-scaling, blue-green deployment?
4. **What consistency is required?** Immutable, best-effort, post-update invalidation, transaction-aware?
5. **Through which paths is data updated?** Hibernate managed entities, HQL bulk DML, native SQL, jobs, other services?
6. **Where does the cache live?** JVM heap, off-heap, disk, cluster/distributed store?
7. **What are the capacity and TTL requirements?** Memory limits, eviction policies, hot data regions?
8. **How is it measured/monitored?** Hit/miss/put/evict, memory, latency, cache unavailability?
9. **Operational aspects?** Cold start, schema migration, rolling deployment, provider outage?
10. **Compatibility testing?** Do integration modules actually run with the Hibernate and provider versions being deployed?

If you cannot answer the two questions about **consistency** and **external update paths**, do not enable L2 for sensitive entities yet.

## 6. JPA SharedCacheMode and entity caching scope

Jakarta Persistence defines a cache sharing policy represented by `SharedCacheMode`. General meanings of the modes:

| SharedCacheMode | General meaning |
|---|---|
| `ALL` | All eligible entities are cached per policy/provider |
| `NONE` | No entities are cached in the shared cache per JPA policy |
| `ENABLE_SELECTIVE` | Only opt-in entities are cached, e.g. `@Cacheable(true)` |
| `DISABLE_SELECTIVE` | Cached by default, except opt-out entities with `@Cacheable(false)` |
| `UNSPECIFIED` | Leaves default behavior to the provider |

For systems seeking cautious rollout, **`ENABLE_SELECTIVE`** is a solid choice: only evaluated and explicitly declared entities are eligible.

Common JPA property example used with Hibernate:

~~~properties
jakarta.persistence.sharedCache.mode=ENABLE_SELECTIVE
~~~

When using Spring Boot, persistence unit configuration may be managed via properties or `EntityManagerFactory` setup. Verify that the framework actually passes `SharedCacheMode` into the persistence unit as intended; do not simply set a property and assume every provider interprets it identically.

### 6.1. @Cacheable

~~~java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
@Cacheable(true)
public class Country {
    @Id
    private Long id;
}
~~~

`@Cacheable` is a Jakarta Persistence annotation indicating eligibility to use the shared cache according to `SharedCacheMode`. It does not select a cache provider or guarantee a cache region has proper TTL/capacity.

### 6.2. Hibernate @Cache

Hibernate provides an annotation to specify the access strategy and region:

~~~java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Cacheable(true)
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.countries"
)
public class Country {
    @Id
    private Long id;

    private String isoCode;
    private String displayName;
}
~~~

In this example:

- `@Cacheable(true)`: the entity is eligible under JPA selective caching policy.
- `@Cache(usage = READ_ONLY)`: Hibernate uses the cache region strategy for immutable data.
- `region`: cache region name that must match the provider configuration.
- `@Immutable`: tells Hibernate the entity should not be updated via normal dirty checking.

**`@Immutable` does not enforce write restrictions across all write paths**: the database, native SQL, or another application can still modify the table if permitted. External data changes will require eviction/reloading or a separate deployment strategy.

### 6.3. Do not enable ALL before sizing

Caching every entity can fill the heap with rarely reused data, causing churn and frequent invalidations. Certain associations or lazy attributes may also behave differently from expectations when cached. Start with a few easily measured, low-risk regions, then expand based on metrics.

## 7. Cache concurrency strategies

Hibernate does not merely need a key-value store; it needs an **access strategy** defining how cached data interacts with transactions and updates.

| Strategy | Suitable context | Consistency capabilities and notes |
|---|---|---|
| `READ_ONLY` | Data immutable after creation | Usually simple and efficient; not meant for regular entity updates |
| `NONSTRICT_READ_WRITE` | Read-mostly, tolerates a stale-read window | Eviction/invalidation has no strict read-after-write guarantee in all situations |
| `READ_WRITE` | Mutable entity needing cache sync with ORM updates | Stronger consistency protocol than nonstrict, but does not replace DB transactions |
| `TRANSACTIONAL` | Needs cache-level and database transaction coordination | Use only with a provider and transaction manager that support it |

Do not pick a strategy solely because its name sounds "safe". The provider must genuinely support that strategy on the running Hibernate version.

### 7.1. READ_ONLY

Suitable for `Country` or version-managed reference code tables treated as immutable.

~~~java
@Entity
@Immutable
@Cacheable(true)
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.countries"
)
class Country {
    @Id Long id;
    String isoCode;
}
~~~

When an entity is cached as read-only, routine updates through Hibernate are not a supported use case for that region. Do not attempt "it updates rarely so keep `READ_ONLY`" if updates are valid business operations; choose another strategy or evict/rebuild only under controlled administrative procedures.

### 7.2. NONSTRICT_READ_WRITE

A catalog table used for display might be updated a few times a day and tolerate a very brief window of stale reads. `NONSTRICT_READ_WRITE` may be suitable provided that:

- The business accepts stale reads.
- Cached values are not used to make critical transactional decisions.
- Concurrent reads and writes across threads/nodes are tested.
- There is a plan when data is updated outside Hibernate.

Do not describe `NONSTRICT_READ_WRITE` as a guarantee that "every reader sees new data immediately after commit". It is designed for use cases with weaker consistency requirements than `READ_WRITE`.

### 7.3. READ_WRITE

~~~java
@Entity
@Cacheable(true)
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product-categories"
)
public class ProductCategory {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Version
    private long version;
}
~~~

`READ_WRITE` applies Hibernate/provider's access protocol to coordinate reads/writes through the ORM. Some implementations use soft locks or invalidation around transactions. **It is not equivalent to a `SERIALIZABLE` transaction**, does not replace `@Version`, and does not ensure writers bypassing Hibernate automatically trigger invalidation.

`@Version` in this example serves entity optimistic locking; this is distinct from the L2 cache concurrency strategy. Do not add a version field solely to "make caching safe" without understanding domain update rules.

### 7.4. TRANSACTIONAL

`TRANSACTIONAL` targets situations where the cache provider and transaction coordination (e.g., JTA/XA per provider capability) satisfy a transaction-aware contract. A Spring `@Transactional` backed by a local JDBC transaction **does not automatically mean** the cache provider supports `TRANSACTIONAL`.

Only choose it after verifying:

- The Hibernate adapter supports the strategy.
- The provider supplies an appropriate transactional cache.
- The transaction manager is configured accurately.
- Rollback/commit/concurrent writes across nodes have integration tests.

If those semantics are not needed, do not select `TRANSACTIONAL` just because it sounds "strongest".

### 7.5. No strategy turns the cache into the ultimate source of truth

Even with `READ_WRITE`, transactional data must still rely on database locks/versions/constraints when correctness is required. The cache is an acceleration layer, not the place to make inventory/balance decisions under the assumption that state is always strictly latest.

## 8. Choosing a provider: compatibility means compatibility at multiple layers

A cache provider only fits Hibernate if it has a **valid integration with the Hibernate L2 cache SPI**, not just a `get(key)/put(key)` API.

Layers to verify:

~~~mermaid
flowchart TD
    A[Hibernate ORM version] --> B[RegionFactory / Hibernate integration module]
    B --> C[Cache API, e.g. JCache JSR-107]
    C --> D[Provider implementation and version]
    D --> E[Java runtime, serialization, and classloader]
    E --> F[Transactions, cluster, invalidation, metrics]
    F --> G[Integration tests matching real deployment]
~~~

Only when all these layers align can a provider be considered a deployment candidate.

### 8.1. Common integration paths

| Approach | Description | Must verify |
|---|---|---|
| Hibernate JCache adapter + Ehcache 3 JSR-107 | Hibernate talks via JCache and Ehcache provides the implementation | Hibernate 6 module, JCache API, Ehcache version, XML, region strategy |
| Hibernate integration for Infinispan | Cache integration that can offer specialized clustering/distributed behavior | Module released for exact Hibernate version, transactions, and topology |
| JCache adapter + another JCache provider | Uses a supported JCache implementation | Access semantics, cluster behavior, expiry/invalidation, region creation |
| Custom provider `RegionFactory` | Specialized integration maintained by vendor/team | SPI binary compatibility, update/rollback correctness, long-term maintenance |

This table **does not claim every version** of a named provider is compatible. For instance, an Infinispan module built for a different Hibernate version may fail to load or error at runtime despite similar package names.

### 8.2. Ehcache 2 and Ehcache 3 are not the same dependency

Many older guides for Hibernate 4/5 use Ehcache 2 integration and `RegionFactory` names. Do not copy those dependencies or class names into Hibernate 6 expecting them to work.

For Hibernate 6, the common path is **`hibernate-jcache`** combined with a JCache provider like Ehcache 3. Inspect the classpath, JCache implementation version, and cache region config in your actual project.

### 8.3. JCache still uses the `javax.cache` package

A common point of confusion:

- Hibernate 6 entities/JPA use **`jakarta.persistence`**.
- JCache (JSR-107) typically still uses the **`javax.cache`** API.

Consequently, Hibernate JCache properties are named like:

~~~properties
hibernate.javax.cache.provider=...
hibernate.javax.cache.uri=...
~~~

This does not mean Hibernate 6 is using `javax.persistence`. The two standards have separate package histories. Do not rename the property to `hibernate.jakarta.cache.provider` unless your Hibernate version defines that property.

### 8.4. Spring Cache and Redis do not automatically become a Hibernate L2 provider

If an application already uses:

~~~java
@Cacheable("products")
public ProductDto getProduct(...) { ... }
~~~

that is usually a Spring Cache annotation on a service method, **not** `jakarta.persistence.Cacheable` on an entity, and it does not mean Hibernate L2 is using that cache.

Similarly, having a Redis connection or Caffeine cache in Spring Boot **does not automatically provide a Hibernate `RegionFactory`**. Using Redis/Caffeine as L2 requires a supported Hibernate integration with verified semantics; you cannot simply point Hibernate to an arbitrary Spring Cache bean.

### 8.5. Multi-node capability does not come from a provider's name alone

An in-heap Ehcache/JCache instance inside each JVM can be **node-local**. If an app runs 4 replicas, each replica has its own cache. One node updating the DB does not automatically tell the other 3 nodes to evict their entries.

A provider capable of distributed/clustered operation only helps if **topology, messaging, invalidation, and consistency are properly configured**. Do not treat "using cache provider X" as proof that L2 data is synchronized across nodes.

## 9. Step-by-step provider selection process

A systematic approach:

### Step 1 — Pin application versions

Record:

~~~text
Java runtime
Spring Boot version (if any)
Hibernate ORM version
Transaction manager and JTA/local mode
Database dialect
Number of app instances and scaling model
~~~

Do not pick a cache dependency before knowing the Hibernate version. Cache adapters often depend tightly on Hibernate SPIs.

### Step 2 — Define consistency goals

For each candidate entity, classify:

~~~text
Truly immutable?
Read-mostly, and how long can it be stale?
Updated via ORM or multiple writers?
Involves money/inventory/access control?
Will a cache miss or cache outage break the system?
~~~

The answers lead to the access strategy and cache scope, not the other way around.

### Step 3 — Choose a supported adapter

If you want JCache, use the Hibernate JCache module matching your exact version and a JCache provider documented as compatible. If you want a provider-specific integration like Infinispan, use the exact module built for your Hibernate version.

Do not grab a `RegionFactory` class from an old Hibernate blog post without confirming the class exists at runtime.

### Step 4 — Verify provider capabilities

Evaluation checklist:

- `READ_ONLY`/`READ_WRITE`/`NONSTRICT_READ_WRITE`/`TRANSACTIONAL` intended for use.
- Local vs. distributed regions and cross-node eviction sync.
- TTL/TTI, heap/off-heap/disk capacity, eviction policy.
- Transaction synchronization and rollback handling.
- Serialization of cache keys/values in a cluster.
- Region naming, implicit creation, startup fail-fast behavior.
- Metrics, logging, cache health, failover.
- Behavior during provider restarts or network partitions.

### Step 5 — Pilot with one entity first

Pick a `READ_ONLY` Country/reference entity, enable statistics, and prove:

1. First Session misses the cache and reads the database.
2. Another Session from the same `SessionFactory` hits the cache without re-reading the entity row.
3. Eviction forces the subsequent read back to the database.
4. On data updates, the cache region handles them properly per strategy.

### Step 6 — Test in a realistic deployment

A provider passing a single-JVM test is not proven to work across 3 pods. For clustered deployments, test cross-node writes, rolling restarts, cache unavailability, and schema upgrades.

## 10. Example configuration: Hibernate 6 + JCache + Ehcache 3

This example **illustrates how the pieces fit together**, not pinned dependency versions for every Spring Boot release.

### 10.1. Required dependencies

With Gradle using Spring Boot dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.hibernate.orm:hibernate-jcache")
    implementation("org.ehcache:ehcache")
}
~~~

Artifact versions are omitted here assuming a BOM/dependency management handles them. **You must verify** that Hibernate core and `hibernate-jcache` share the same compatible line/version, Ehcache 3 is a compatible JCache implementation, and the JCache API resolves in the dependency graph.

Depending on the Ehcache/Java packaging version, extra requirements such as JAXB, classifiers, or exclusions may apply. Do not mechanically copy an artifact pair from a Hibernate 5 app to Hibernate 6. If dependency management does not govern versions, pin versions tested together and inspect the dependency tree.

### 10.2. `application.properties` configuration

~~~properties
# Enable L2; without a provider and cacheable entity,
# this property alone creates no caching value.
spring.jpa.properties.hibernate.cache.use_second_level_cache=true

# Hibernate 6 JCache RegionFactory:
spring.jpa.properties.hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory

# JCache implementation:
spring.jpa.properties.hibernate.javax.cache.provider=org.ehcache.jsr107.EhcacheCachingProvider

# Config resource must be resolved properly by the provider.
spring.jpa.properties.hibernate.javax.cache.uri=ehcache.xml

# Query cache is a separate feature; disabled in this example by default.
spring.jpa.properties.hibernate.cache.use_query_cache=false

# Enable statistics only when needed for observation/testing.
spring.jpa.properties.hibernate.generate_statistics=true
~~~

The path to `ehcache.xml` and resource resolution via URI depend on the JCache provider. If the app cannot find the XML, inspect the classpath URI/provider API instead of renaming files or classes without reading the logs. The `RegionFactory` class name in the example is for the Hibernate 6 JCache model; other versions may differ.

### 10.3. Configuring a bounded-capacity region

An illustrative Ehcache 3 XML:

~~~xml
<config xmlns="http://www.ehcache.org/v3">
    <cache alias="reference.countries">
        <key-type>java.lang.Object</key-type>
        <value-type>java.lang.Object</value-type>
        <expiry>
            <ttl unit="hours">12</ttl>
        </expiry>
        <resources>
            <heap unit="entries">2000</heap>
        </resources>
    </cache>
</config>
~~~

The region alias must match `region="reference.countries"` in Hibernate `@Cache`. This is an illustrative configuration outline; verify the namespace/schema, how the JCache provider maps key/value types, and the XML URI with your actual Ehcache version. Hibernate may store internal cache entry types, so do not restrict `key-type` to `Long` or `value-type` to `Country` without understanding the internal representation.

### 10.4. Do not allow uncontrolled automatic region creation

Some integrations/providers may create missing caches with default configurations. If a region is undefined, the cache might get an inappropriate TTL/capacity or even lack expected bounds.

Good practice:

1. Declare allowed regions explicitly.
2. Configure explicit capacity limits and eviction/expiry.
3. Understand the missing-region creation policy and prefer failing fast when appropriate.
4. Check startup logs to confirm region/provider names.
5. Observe memory and hit rates after warm-up.

Do not assume the XML config was loaded just because the application booted successfully.

### 10.5. Configuring a first entity

~~~java
import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import org.hibernate.annotations.Immutable;

@Entity
@Table(name = "countries")
@Immutable
@Cacheable(true)
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.countries"
)
public class Country {
    @Id
    private Long id;

    @Column(name = "iso_code", nullable = false, unique = true)
    private String isoCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Country() {}

    public Long getId() { return id; }
    public String getIsoCode() { return isoCode; }
    public String getDisplayName() { return displayName; }
}
~~~

In a real project, `Country` data must be operated as genuinely immutable with a clear procedure if the catalog changes via migrations/admin tools. At that time, evict/clear or version the cache to avoid stale entries.

## 11. What data does L2 cache store?

A common mistake is imagining entity caching as storing a complete Java object graph:

~~~text
Country { id, name, provinces: [Province, Province, ...] }
~~~

Hibernate L2 typically manages cached state by region and entity/collection keys. **Caching an entity does not automatically cache all associations or the entire graph**.

### 11.1. Entity region

Entity `ProductCategory` is cached by identifier and related key components determined by Hibernate/provider. Entries usually contain the state needed to hydrate the entity, not a single managed entity shared across all Sessions.

For example:

~~~java
ProductCategory category = em.find(ProductCategory.class, 7L);
~~~

If the region holds a valid entry, Hibernate can skip the `ProductCategory` entity SELECT. Yet accessing `category.getProducts()` can still require SQL because the collection has not been cached or initialized.

### 11.2. Collection region is separate

If you need to cache membership of a collection:

~~~java
@Entity
public class ProductCategory {
    @Id
    private Long id;

    @OneToMany(mappedBy = "category", fetch = FetchType.LAZY)
    @Cache(
        usage = CacheConcurrencyStrategy.READ_WRITE,
        region = "catalog.category-products"
    )
    private Set<Product> products = new HashSet<>();
}
~~~

A collection cache can store information about the elements/identifiers in the collection, depending on mapping type. **It does not mean `Product` entities are automatically cached in the entity region**. When the collection holds entity IDs, Hibernate may still read `Product` from the database if `Product` has no cache entry and is not yet in L1.

Therefore, when caching collections, measure all of:

- Collection region cache hits.
- Target entity region cache hits/misses.
- SQL queries emitted to load target entities.
- Invalidation cost when adding/removing/reordering collection items.

### 11.3. Why large collections should usually not be cached

A category with 100,000 Products can produce a massive cached collection entry. If Products are added/removed frequently, the entry gets invalidated constantly. If the UI only needs the first 20 products, caching full membership does not solve pagination design.

In such cases, it is usually better to query:

~~~hql
select p
from Product p
where p.category.id = :categoryId
order by p.id
~~~

and paginate or use a DTO projection as needed.

### 11.4. Natural-ID cache

Hibernate provides a dedicated mechanism for lookups by a stable business key:

~~~java
@Entity
@NaturalIdCache
@Cacheable(true)
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.countries"
)
public class Country {
    @Id
    private Long id;

    @NaturalId(mutable = false)
    private String isoCode;
}
~~~

Natural-id caching optimizes mapping a business key like `isoCode` to an entity identity in Hibernate-supported cases; the entity data region and natural-id cache serve separate roles. If a natural ID can change, you must understand mutable natural-id semantics and invalidation. Do not treat `@NaturalIdCache` as a substitute for a DB `UNIQUE` constraint.

## 12. Query result cache: enable only with strong justification

The Hibernate query cache is not the same as the L2 entity cache. Enabling the query cache application-wide without marking eligible queries brings no automatic benefit to every SELECT.

Hibernate-specific example:

~~~properties
hibernate.cache.use_query_cache=true
~~~

~~~java
List<Country> countries = entityManager
    .createQuery("""
        select c
        from Country c
        order by c.displayName
        """, Country.class)
    .unwrap(org.hibernate.query.Query.class)
    .setCacheable(true)
    .getResultList();
~~~

With the query cache, Hibernate stores result information and coordinates invalidation/timestamps across query spaces. Representation details (identifiers, scalar values, row representations) vary across Hibernate versions; do not assume it only stores IDs or always stores full entity objects.

### 12.1. Conditions for a useful query cache

- The same HQL/query shape and parameters repeat frequently.
- The underlying dataset is not updated often.
- Results are moderate in size without generating excessive key combinations.
- Proper region/expiry and invalidation are configured.
- Cache hits and actual SQL reduction are measured.

If every request has a unique filter set or timestamp, the query cache can create thousands of entries that are never reused.

### 12.2. Query cache invalidation and timestamps

Hibernate needs to know when data in involved tables changes so cached query results are no longer considered valid. Regions serving update timestamps/invalidation have longevity requirements aligned with query results, depending on the provider/version.

If the timestamps region expires too early or is evicted improperly while query results remain alive, freshness verification can be compromised. **Do not habitually set a short TTL on the update-timestamps region**; consult the requirements for your Hibernate version/provider and test update behavior.

### 12.3. Query cache does not fix slow queries

If a query takes 2 seconds on a miss, warm-up/restarts or invalidations still inflict a 2-second load. Indexes, projections, JOIN strategies, and row limits must be optimized independently.

## 13. TTL and eviction policies do not guarantee correctness

An entry with a 12-hour TTL means the provider may consider it expired after that period (per configured semantics); **it does not mean all changed values sync within 12 hours**.

### 13.1. TTL is only a time-based refresh mechanism

Suppose `Country.displayName` is modified directly via SQL by another system:

~~~sql
UPDATE countries
SET display_name = 'New Name'
WHERE id = 42;
~~~

Hibernate in another JVM does not necessarily receive notification. The L2 entry may keep returning the old name until it is evicted/expired or the cache is cleared.

If the business requires updates to appear immediately, a 12-hour TTL **is not a solution**. You need controlled write-through/invalidation, event/cross-node synchronization, or to avoid caching.

### 13.2. Capacity and eviction policy

Region limits:

~~~text
reference.countries: 2,000 entries
catalog.categories: 20,000 entries
~~~

Should be chosen based on working set and entry size, not just DB entity count. When capacity is too small, hot keys get evicted continually, yielding low hit rates and higher CPU/GC. When capacity is too large, memory pressure slows down both the JVM and the cache provider.

### 13.3. Cache stampede and cold start

After a restart or mass eviction, thousands of requests can miss simultaneously and slam the database. Providers vary in loading/locking features; do not assume Hibernate L2 automatically prevents every thundering herd.

Operational mitigations can include:

- Capacity planning for the DB during warm-up.
- Rolling restarts node by node instead of flushing all caches at once.
- Preloading a small reference dataset if the benefit is clear and tested.
- Rate-limiting or request coalescing at the service layer when needed.
- Monitoring hit rate/DB QPS right after deployment.

Indiscriminately prewarming millions of entities can slow startup and fill regions with non-hot data.

## 14. Is data updated through Hibernate or another path?

This is a decisive factor when adopting L2.

### 14.1. Updating a managed entity through Hibernate

~~~java
@Transactional
public void renameCategory(Long id, String newName) {
    ProductCategory category =
        entityManager.find(ProductCategory.class, id);
    category.rename(newName);
}
~~~

With a cacheable entity and an appropriate strategy, Hibernate knows the entity changed through the ORM lifecycle and coordinates cache actions per the transaction/access strategy.

### 14.2. Bulk HQL or native SQL

~~~java
entityManager.createNativeQuery("""
    UPDATE product_categories
    SET name = :name
    WHERE id = :id
    """)
    .setParameter("name", newName)
    .setParameter("id", id)
    .executeUpdate();
~~~

Native/bulk DML can bypass callbacks, dirty checking, and parts of the regular entity update pipeline. Hibernate has invalidation mechanisms for certain bulk operations, but coordination with native SQL, query spaces, and cache regions depends on API/version. **Do not assume every native update automatically updates all cached entities/collections/query results on every node**.

When using native/bulk DML:

1. Identify affected entity/collection/query regions.
2. Check whether Hibernate detects affected query spaces.
3. Choose an appropriate post-commit eviction/synchronization mechanism if needed.
4. Test across separate Sessions and separate nodes.
5. Do not clear the cache before commit, allowing another request to reload stale data back into the cache.

### 14.3. External writers

ETL jobs, admin consoles, stored procedures, other services, or DBAs updating the database directly may bypass Hibernate cache integration. For such data, choose among:

- Routing all writes through a layer that coordinates invalidation.
- Publishing reliable cache-invalidation events after commit.
- Not using L2 for that entity.
- Accepting bounded stale data confirmed by the business and applying TTL.

Updates outside the ORM are an **architectural constraint**, not merely a performance detail.

## 15. Evicting cache by entity or entire region

The JPA Cache API provides eviction operations:

~~~java
import jakarta.persistence.Cache;
import jakarta.persistence.EntityManagerFactory;

Cache cache = entityManagerFactory.getCache();

// Evict entry for a single Country.
cache.evict(Country.class, 42L);

// Evict the entire Country entity region.
cache.evict(Country.class);

// Evict shared cache data managed by the provider per JPA API.
cache.evictAll();
~~~

Hibernate's `SessionFactory` Cache API offers additional provider-specific operations for entity, collection, and other regions.

### 15.1. What does eviction mean for L1?

Evicting L2 **does not automatically remove managed objects in existing EntityManagers**. If Session A already loaded `Country` and keeps it in L1, after L2 eviction Session A may still return that instance on a subsequent `find`. Keep the separate scopes of L1 and L2 in mind.

### 15.2. Eviction timing

If a transaction updates the DB without committing yet, and evicts L2 too early:

~~~text
T1: update not yet committed
T2: evict cache
T3: another request misses and reads old committed record
T4: another request puts old value back into cache
T5: first transaction finally commits
~~~

Without an appropriate synchronization protocol, stale entries can persist. Do not manually script eviction around transactions without considering the lifecycle/caching strategy. For external writers, trigger invalidation **after a successful commit** and design retries/idempotency for events.

### 15.3. `EvictAll` is not a routine operational pattern

Wiping the entire L2 after modifying a single `ProductCategory` forfeits the benefit of unrelated regions and creates a cold-cache spike. Use properly scoped region/entry invalidation and monitor it. `EvictAll` can be useful in controlled deployments/migrations or tests, not as a default update mechanism.

## 16. Second-level cache in a multi-node environment

A system with three application instances:

~~~mermaid
flowchart LR
    A[App instance A] --> D[(Database)]
    B[App instance B] --> D
    C[App instance C] --> D
    A --> E[Local L2 A]
    B --> F[Local L2 B]
    C --> G[Local L2 C]
~~~

If each node has a local L2:

1. A loads Country #42 into cache A.
2. B loads the same Country into cache B.
3. A updates the entity and synchronizes cache A.
4. B can still hold the stale value unless there is a cross-node invalidation mechanism.

Before deploying multiple replicas, verify which mode the provider operates in:

| Architecture | Benefit | Risks to check |
|---|---|---|
| Local per-JVM | Very fast hits, simple operations | Cross-node invalidation is not automatic |
| Cluster replicated | Multiple nodes share or sync entries | Network, replication overhead, split-brain |
| Distributed partitioned | Larger combined capacity, partitioned data | Remote latency, ownership/rebalance, failover |
| Near-cache local + remote | Fast hot reads with shared remote store | Local invalidation, stale near-cache |

### 16.1. Choose for correctness first

A product category being stale for a few seconds might be tolerable in UI display, whereas access permissions or pricing values determining billing may not. Do not pick a local provider just because single-node benchmarks look great if production runs multiple instances and requires cluster-wide read-after-write.

### 16.2. Network partitions and cache provider failures

Determine:

- When the remote cache times out, does Hibernate fall back to the database or fail the query?
- Does provider retry/backoff push requests past SLAs?
- Is cached data lost on node restarts?
- During a cluster split, can stale entries be read?
- During rolling upgrades, is key/value serialization compatible between old and new versions?

These behaviors stem from implementation and configuration and must be tested directly. They cannot be deduced from `@Cache` on an entity.

## 17. Multi-tenancy, access control, and sensitive data

The L2 cache is typically keyed by entity identifier and required metadata. In a multi-tenant architecture, standard Hibernate design can include the tenant identifier in the cache key when multi-tenancy is properly configured. However, that **does not replace verifying tenant isolation in integration tests**.

### 17.1. Do not treat L2 cache as an authorization filter

The L2 entity cache is a data optimization mechanism, not a place that automatically enforces all HTTP request authorization policies. If a user can request an entity ID belonging to another user, the service must still check permissions on every access path.

### 17.2. Security relying on database RLS

If the application relies on database row-level security, a cached entity can be returned from L2 without emitting a SELECT to the DB for that read. Do not assume DB RLS is re-evaluated on every cache hit.

The system must clarify:

- Should RLS-governed entities be cached at all?
- Are tenant/principal included in the key/scope?
- Is authorization enforced at the application layer?
- Does permission revocation trigger proper invalidation/rechecking?

If you cannot prove safety, avoid L2 on data where cache reads would bypass authorization checks.

### 17.3. Isolating caches for sensitive resources

A provider may write entries to disk/off-heap, replicate across the network, or serialize them. Evaluate encryption, cache cluster ACLs, retention/TTL, backup/logging, and personal data scope. Do not assume "cache is in RAM" means zero data exposure risk.

## 18. Measuring real hits, misses, and puts

You cannot conclude L2 is active simply because `@Cacheable` is present or logs show "CacheManager initialized".

Hibernate Statistics:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long hits = stats.getSecondLevelCacheHitCount();
long misses = stats.getSecondLevelCacheMissCount();
long puts = stats.getSecondLevelCachePutCount();

double hitRate = hits + misses == 0
    ? 0.0
    : (double) hits / (hits + misses);
~~~

These counters belong to the `SessionFactory` and accumulate across threads/requests. Only capture before/after deltas in isolated tests when attributing metrics to a single use case.

### 18.1. Do not confuse L1 hits with L2 hits

Incorrect measurement:

~~~java
Country first = em.find(Country.class, 42L);
Country second = em.find(Country.class, 42L);
~~~

If both calls occur in the same EntityManager, the second is usually served by L1. This **does not prove L2 is working**.

The proper way to test L2 is reading the entity through **two independent Sessions** from the same `SessionFactory`, ensuring the cache entry was put and the first transaction/Session completed.

### 18.2. Two-Session integration test

~~~java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

// Only clear/evict in isolated tests.
sf.getCache().evictEntityData(Country.class);
stats.clear();

try (Session first = sf.openSession()) {
    Transaction tx = first.beginTransaction();
    Country country = first.find(Country.class, countryId);
    assertNotNull(country);
    tx.commit();
}

long firstHits = stats.getSecondLevelCacheHitCount();
long firstPuts = stats.getSecondLevelCachePutCount();

try (Session second = sf.openSession()) {
    Transaction tx = second.beginTransaction();
    Country country = second.find(Country.class, countryId);
    assertNotNull(country);
    tx.commit();
}

long secondHits = stats.getSecondLevelCacheHitCount();

assertTrue(firstPuts > 0);
assertTrue(secondHits > firstHits);
~~~

This is a skeleton: you need imports for `Session`, `Transaction`, `EntityManagerFactory`, and JUnit assertions; fixture `countryId` must exist. Some cache implementations/strategies have different put timings or skip caching under specific conditions, so tests must run against the actual provider/dialect and verify SQL.

### 18.3. Metrics to monitor

| Metric | Meaning |
|---|---|
| L2 hit count/hit ratio | Valid entry lookups found and hit ratio |
| L2 miss count | Lookups needing data from another source |
| L2 put count | Entries inserted into cache per Hibernate semantics |
| Provider eviction count | Data evicted due to TTL/capacity/policy |
| Region entry count/heap bytes | Space consumed |
| DB SELECT/QPS | Database load before/after rollout |
| p50/p95/p99 latency | Experience under realistic load |
| GC pause, heap pressure | Java memory cost |
| Cache/network errors | Provider stability |
| Invalidation lag | Time until new data becomes visible across nodes |

Do not look solely at hit rate. A cache with a 99% hit rate where each hit takes a 20 ms network call to a cache cluster can perform worse than a 2 ms DB index lookup, or cause severe tail latency when the network jitters.

### 18.4. Region-specific statistics

Hibernate Statistics generally provides ways to inspect metrics per cache region, with APIs varying by version. During evaluation, separate:

~~~text
reference.countries
catalog.product-categories
catalog.category-products
query result regions
~~~

One well-performing region can mask another region suffering heavy misses/evictions if you only inspect `SessionFactory`-wide totals.

## 19. How to benchmark before enabling caching

A sound benchmark includes:

1. **Baseline without L2:** identical database/data, load, fetch plans, and pool.
2. **Cold cache:** after startup/eviction, measure SQL and latency while the cache is empty.
3. **Warm cache:** run the workload long enough to populate the working set.
4. **Update workload:** simulate realistic ORM writes and external updates.
5. **Multi-node:** if production runs multiple nodes, test the same topology.
6. **Failure:** cache node restart, timeout, network partition (where simulatable).
7. **Comparative metrics:** DB QPS, p95/p99, heap, GC, provider network.

### 19.1. Workloads must resemble production

Benchmarking the exact same Country ID 100,000 times produces flattering hit rates that fail to represent a service reading thousands of distinct IDs and updating every minute.

Generate a hot/cold key distribution and read/write ratio matching expected traffic. Measure under realistic concurrent request counts.

### 19.2. Beware cache warm-up after deploy

A system may look fast after 30 minutes, yet every autoscaling event pushes SQL surges to the database and spikes p99. Benchmark results should cover cold-start/warm-up, not just steady-state.

### 19.3. Should query cache be enabled at the same time?

Avoid changing two variables simultaneously if you want to understand the real benefit of L2 entity regions. Test L2 for one entity first; later, if query result repetition is clear, test the query cache on selected queries and measure the delta independently.

## 20. Common configuration mistakes

| Symptom | Possible cause | Fix |
|---|---|---|
| `@Cacheable` present but every Session still emits SELECT | Missing RegionFactory/provider, `SharedCacheMode` disallows, region not active | Check startup config, provider, and Statistics |
| Second `find` runs no SQL in same EntityManager | Likely an L1 hit, not proof of L2 | Test using two separate Sessions |
| `ClassNotFoundException` for RegionFactory | Old class name or missing `hibernate-jcache` module | Align version/module and published class name |
| No caching provider / `CacheManager` error | Missing JCache implementation, classpath, or bad URI | Inspect dependency tree and provider config |
| `javax.cache` error when using Jakarta Persistence | Confused JCache package with `javax.persistence` | Use proper JCache API and Hibernate adapter |
| Hibernate boots, but cache is unbounded | Region auto-created with defaults | Configure explicit regions/limits and test |
| `READ_ONLY` entity still gets updated | Cache strategy conflicts with domain | Choose `READ_WRITE` or a truly immutable model |
| Stale data after native SQL | Changes bypass expected invalidation | Sync/evict after commit and test |
| Different data across app nodes | Local cache lacks cross-node invalidation | Pick a cluster strategy or drop L2 for that region |
| High L2 hits yet many queries remain | Lookup queries, collections/associations, or uncached counts | Distinguish entity/query/collection caches |
| Low cache hits | Working set too big, low TTL, single-read keys | Drop region or tune capacity/TTL |
| Rising heap/GC | Region too large or too many entries | Bound capacity, inspect sizes and eviction |
| Query cache returns unexpected results | Update timestamps/query spaces/expiry misconfigured | Inspect cache regions and update paths |
| Security regression on cache hits | Authorization relied too heavily on DB filters/RLS | Enforce permissions in app, test multi-tenancy |
| Transaction rollback leaves wrong data | Strategy/provider lacks proper transaction coordination | Pick compatible provider/strategy, test rollback |
| Cache stops working after Hibernate upgrade | SPI/dependency/version mismatch | Check BOM, adapter, and provider together |

## 21. Correctness tests

Testing must go beyond asserting cache hits.

### 21.1. `READ_ONLY` with immutable data

1. Seed `Country` fixture in the database.
2. Clear Session, evict L2 entry, and reset Statistics.
3. Session A reads `Country` by ID.
4. Session B reads the same ID.
5. Verify B achieves an L2 hit and reduces SELECTs.
6. Attempt to mutate `Country` through a controlled write path to verify domain disallows updates.
7. Evict the entry and confirm subsequent reads fetch fresh data if modified externally in DB.

Do not create a test that mutates the DB while deliberately skipping invalidation and treat the stale return as "cache works great"; that only demonstrates a freshness risk.

### 21.2. `READ_WRITE` and rollback

1. Create a cacheable `ProductCategory` with `@Version`.
2. Read it to warm L2.
3. In transaction A, update its name and roll back.
4. Another Session reads it again and must see the old committed value.
5. In transaction B, update and commit.
6. Another Session reads it again and must see the newly committed data per the consistency contract/provider.
7. If clustered, repeat across nodes.

Run these steps against your real cache provider and transaction manager. Do not infer from annotations that all providers uphold the same consistency guarantees.

### 21.3. Native SQL and external writers

1. Warm the entity cache.
2. Run a native UPDATE in a separate transaction.
3. Commit.
4. Read from another Session/node before eviction.
5. Observe whether a stale read occurs.
6. Execute your designed invalidation mechanism.
7. Read again and confirm the correct value.

The goal is verifying **actual write paths**, not just Hibernate-managed updates.

### 21.4. Multi-node integration test

With two app instances:

~~~text
Node A: read Country #42 -> warm cache A
Node B: read Country #42 -> warm cache B
Node A: update if domain allows -> commit
Node B: read Country #42 -> verify freshness
Restart node A/B -> verify warm-up
Disconnect cache cluster -> verify failure behavior
~~~

If the provider is configured local-only and the business accepts staleness until TTL, the test should assert that exact contract. If the business requires every node to see updates immediately after commit, local-only without cross-node invalidation is an invalid design.

### 21.5. Do not reuse one EntityManager across the entire test

L1 can mask L2 behavior. After seeding fixtures, flush/commit and open a fresh persistence context. In benchmarks, never reuse already-managed entities across iterations meant to measure cache hits.

## 22. Controlled rollout playbook

A safe L2 cache rollout:

1. **Pick one small entity** that is read-many/write-rarely with low staleness risk.
2. **Use selective `SharedCacheMode`**, avoiding system-wide caching.
3. **Configure provider/region explicitly**, bounding heap and TTL.
4. **Choose access strategy deliberately**, typically `READ_ONLY` for immutable reference data.
5. **Write two-Session tests**, adding update/eviction tests.
6. **Enable metrics**, recording baseline SQL and p95 latency.
7. **Canary on a fraction of traffic** if architecture allows.
8. **Monitor warm-up, miss spikes, and DB load** post-deploy.
9. **Verify multi-node invalidation** before scaling out.
10. **Have a cache kill switch/rollback** and a safe cache-clearing procedure if stale data surfaces.

### 22.1. Progression from simple to complex

~~~text
Country (immutable, read by ID)
    ↓
ProductCategory (read-mostly, updated via ORM)
    ↓
Small, rarely changing collection
    ↓
A specific query result cache if genuinely repetitive
    ↓
Complex multi-node/concurrency use cases
~~~

Do not turn on entity, collection, and query caching en masse in one go and then try to trace root causes when performance degrades.

### 22.2. When to turn caching off after a trial

Sometimes the best conclusion is **not to use L2** for the chosen entity:

- Low hit rate after sufficient warm-up.
- Heap/GC increases while p95 fails to improve.
- Every update invalidates many regions.
- Cross-node consistency cannot be met.
- External writers cannot emit reliable invalidations.
- N+1 queries or missing indexes are the real bottleneck.

Disabling a cache region is not a failure: it is a decision grounded in data and correctness requirements.

## 23. Comprehensive practice exercises

### Exercise A — Distinguishing L1 and L2

1. Create a `Country` entity with stable data.
2. Read it twice in the same EntityManager; observe no second SELECT.
3. Read it in two separate EntityManagers without L2; observe SQL.
4. Enable the provider and a `READ_ONLY` region.
5. Read via two new Sessions; check Statistics hits/misses.
6. Explain why the two entity objects from the two Sessions are not the same single managed instance.

### Exercise B — Selecting candidate entities

Given four data types:

~~~text
Country: rarely updated
ProductCategory: updated a few times/day
InventoryBalance: updated continuously
PaymentTransaction: heavy writes, strict accuracy required
~~~

Choose:

- Which entities should/should not be cached.
- Access strategy if cached.
- Acceptable staleness level.
- Invalidation approach for updates outside the ORM.
- Metrics proving benefit.

Do not force a single access strategy on all of them just to simplify configuration.

### Exercise C — Provider compatibility

1. Record the Hibernate ORM version from dependency management.
2. Choose the matching `hibernate-jcache` version.
3. Pick a supported Ehcache 3 JCache implementation version.
4. Inspect the dependency tree and runtime classpath.
5. Configure `RegionFactory`, provider URI, and region XML.
6. Confirm application startup and metrics from the intended provider.
7. Test omitting a region config to observe behavior; deliberately choose fail-fast or auto-create policy.

### Exercise D — Consistency

1. Warm a `READ_WRITE` `ProductCategory` in Session A.
2. Update via ORM and commit.
3. Read again in Session B; verify the new value.
4. Repeat with a rollback.
5. Update directly via JDBC/native SQL; observe behavior and add invalidation.
6. Test with a second node if production is multi-node.

### Exercise E — Collection and query cache

1. Create a `Category` with multiple `Products`.
2. Cache the `Category` entity, then access its collection in a new Session; observe SQL.
3. Only when justified, cache the collection and measure remaining entity lookups.
4. Run a repetitive HQL query with fixed parameters and selectively enable query cache.
5. Update the related table and check query result invalidation.
6. Compare hit rate and heap/DB load before/after.

### Exercise F — Benchmarking and rollout

1. Build a workload reading many hot keys and some cold keys.
2. Measure with no cache, cold cache, and warm cache.
3. Add an update workload.
4. Record hits/misses/puts, evictions, p95, DB QPS, and heap/GC.
5. Shrink region capacity to reproduce eviction churn.
6. Make an enable/disable decision based on metrics and consistency requirements.

## 24. L2 cache provider selection checklist

Before promoting a provider to production, verify:

1. **Have cache-eligible entities/regions been identified?**
2. **Is there evidence of repeated reads across Sessions?**
3. **Are there measurable baselines and targets for DB QPS/latency?**
4. **How much data staleness does the business tolerate?**
5. **Are Hibernate ORM, `hibernate-jcache`/provider module versions explicitly compatible?**
6. **Are JCache `javax.cache` and Jakarta Persistence clearly distinguished?**
7. **Does the provider support the chosen access strategy?**
8. **Are region names, capacities, expiries, and auto-create policies explicit?**
9. **Is the cache local or clustered? Has multi-node invalidation been tested?**
10. **Have transaction commit, rollback, and optimistic locking been tested?**
11. **Do native SQL, ETL, and external writers have reliable invalidation?**
12. **Are entity cache, collection cache, and query cache properly distinguished?**
13. **Are sensitive data/tenants/RLS protected on every cache hit?**
14. **Are per-region metrics available for hits/misses/puts/evictions, heap, and latency?**
15. **Have tests used two separate Sessions without L1 masking L2 behavior?**
16. **Have provider failures, cold starts, rolling deploys, and network partitions been tested if applicable?**
17. **Is there a way to evict/disable/rollback if stale data or cache overload occurs?**

## 25. Key takeaways

**Second-level caching is a conditional optimization, not something to switch on across all entities at once.**

- **L1 cache** belongs to each Session/EntityManager; **L2** shares data across Sessions within the `SessionFactory`/provider scope.
- **Query cache** is a distinct mechanism; caching entities by ID does not automatically cache all `SELECT/WHERE` queries.
- Small, stable, read-many/write-rarely data makes good candidates; money, inventory, and fast-changing permissions carry high risk.
- **Define correctness and staleness tolerance first** before picking a cache access strategy.
- `@Cacheable`, `@Cache`, `SharedCacheMode`, and `RegionFactory` are separate components; missing one integration layer can stop caching from working as intended.
- `READ_ONLY` is for immutable data; `NONSTRICT_READ_WRITE` accepts loose consistency; `READ_WRITE` uses an update protocol; `TRANSACTIONAL` is strictly for suitable provider/transaction infrastructure.
- Hibernate 6 JCache uses its own adapter, and the JCache API uses **`javax.cache`** packages even when entities use **`jakarta.persistence`**.
- Ehcache, Infinispan, other JCache providers, and Redis/Spring Cache **are not directly interchangeable** without proper Hibernate integration and operational guarantees.
- TTL/eviction does not guarantee external updates appear immediately; multi-node consistency must be verified.
- Cached entities, cached collections, and query result caches have distinct scopes and costs.
- Measure across **two independent Sessions**; an L1 hit in the same Session does not prove an L2 hit.
- Base rollout decisions on hits/misses/puts, actual SQL, p95/p99 latency, heap, invalidation, and correctness tests.

The best practical path is to **start small, choose low-churn data, configure a version-matched provider, test correctness across multiple Sessions/nodes, and measure benefits before expanding**. When these prerequisites hold, Hibernate's second-level cache can substantially cut redundant reads; when they do not, a system without L2—but with solid SQL, indexes, and fetch plans—is often safer and easier to operate.
