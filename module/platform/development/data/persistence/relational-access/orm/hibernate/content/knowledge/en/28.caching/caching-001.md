# Distinguishing First-Level Cache, Second-Level Cache, Query Cache, and Connection Pool

When a Hibernate application runs faster on the second access, it is easy to say: "the data was cached". But **which cache** is making the difference? The same system can have:

- **First-level cache (L1):** entity state residing in the `Persistence Context` of a `Session`/`EntityManager`.
- **Second-level cache (L2):** entity or collection state shared across multiple persistence contexts of the same `SessionFactory`, backed by a cache provider.
- **Query result cache:** stores the logical result of a query and its corresponding parameter set to avoid re-executing the same query while the data remains valid.
- **Connection pool:** reuses **database connections**, not entities or query results.

In addition to these four components, there are the **Hibernate query-plan cache**, **JDBC prepared-statement cache**, **database execution-plan cache**, and **database buffer pool**. They operate at different layers. You cannot take fewer connections as proof that the L2 cache is working; nor can you take a `find()` call that emits no SQL as proof that the query cache hit.

This lesson places each mechanism in its proper position within the Hibernate ORM 6.x architecture, explaining lifecycles, hit/miss mechanics, configuration, consistency, and observability. The goal is to identify **what resource is being reused** and **the boundaries of that reuse**, so you can choose the right optimization instead of enabling multiple cache types and expecting all queries to speed up.

## 1. High-level diagram: what does each layer reuse?

~~~mermaid
flowchart TD
    A["HTTP request / service use case"] --> B["EntityManager / Hibernate Session"]
    B --> C["Persistence Context - L1"]
    C -->|L1 miss or query needed| D["Hibernate ORM"]
    D --> E["L2 cache: entity / collection regions"]
    D --> F["Query result cache: cached query results"]
    D --> G["Query plan cache: parsed/compiled query plan"]
    D -->|Actual SQL needs to run| H["JDBC DataSource / Connection Pool"]
    H --> I["Reused physical DB connection"]
    I --> J["Database"]
    J --> K["DB buffer pool / execution plan cache"]
~~~

This diagram is conceptual and does not represent a mandatory call order for every code path. For example, an entity loaded by ID may check L1 then L2 before needing SQL; an HQL query may be compiled via the query-plan cache, check the query result cache, and only execute SQL on a miss. Although the exact order depends on the operation type, **each mechanism stores a different kind of resource**.

| Mechanism | What does it store/reuse? | Typical scope | Does it directly avoid SQL? |
| --- | --- | --- | --- |
| **L1** | Entity identity and state of managed entities, collection state in the persistence context | A single `Session`/`EntityManager` | Yes, when accessing the same managed identity again |
| **L2** | Entity/collection state by cache regions and keys | Multiple Sessions of the same SessionFactory; may be distributed depending on the provider | Yes, for supported load paths and cache hits |
| **Query result cache** | Query results by query/parameters/pagination/filter context | Shared per SessionFactory and cache regions | Can avoid re-executing the SQL query; may still need to load entity state |
| **Connection pool** | Opened connections/physical DB sessions | DataSource, across multiple requests and transactions | No; SQL still runs if the ORM needs data |
| **Hibernate query-plan cache** | Plans of HQL/JPQL/query metadata | SessionFactory | Avoids re-parsing/re-compiling the query; does not mean avoiding SQL |
| **DB buffer pool** | Data/index pages from disk | Database server/instance | Avoids disk I/O, though SQL may still run over JDBC |

**First diagnostic question:** "Did we reuse an entity, a query result, a query plan, a database connection, or data pages in DB memory?"

## 2. Example model

Suppose we have a product catalog application:

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ProductStatus status;

    @Version
    private long version;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public ProductStatus getStatus() { return status; }
    public long getVersion() { return version; }
    public Category getCategory() { return category; }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }
}
~~~

~~~java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(name = "categories")
public class Category {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Category() {}

    public Long getId() { return id; }
    public String getName() { return name; }
}
~~~

~~~java
package com.example.catalog;

public enum ProductStatus {
    DRAFT, ACTIVE, DISCONTINUED
}
~~~

Each `public` class/enum is a separate Java file. The examples focus on reading data; business constructors, validations, complete getters, and schema configuration are not the focus.

Some scenarios will deliberately enable L2 using `@Cacheable`/`@Cache`. **The entity above is not guaranteed to have L2 cache by default**. Enabling Hibernate or JPA caching does not mean every entity in the application is cached in the same way.

## 3. First-level cache: Persistence Context

**The L1 cache is tied to each persistence context and is always a core part of Hibernate's managed entity handling.** It does not require a separate Redis or Ehcache instance. When Hibernate manages an entity, the persistence context stores the mapping between `(entity type, identifier)` and the managed instance.

### 3.1. Same EntityManager, same entity identity

~~~java
try (EntityManager em = entityManagerFactory.createEntityManager()) {
    Product first = em.find(Product.class, 10L);
    Product second = em.find(Product.class, 10L);

    System.out.println(first == second); // Typically true.
}
~~~

If Product ID 10 exists and `em` manages that entity, the second `find()` usually does not need another SELECT because the identity is already in L1. Both variables point to **the exact same managed Java instance**.

Key points:

- L1 is not a serialized copy of Product.
- L1 supports the **identity map**: a persistence context cannot have two independent managed instances for the same entity identity.
- It enables Hibernate to track initial state, dirty checking, association proxies, and other lifecycle operations.
- It serves **correctness and identity consistency**, not just speed optimization.

If the Product does not exist, the behavior for negative lookups/cache misses depends on the API and mechanism; you should not assume every lookup for a non-existent ID is cached forever.

### 3.2. Two different EntityManagers: two separate L1 caches

~~~java
Product fromFirst;

try (EntityManager em1 = emf.createEntityManager()) {
    fromFirst = em1.find(Product.class, 10L);
}

try (EntityManager em2 = emf.createEntityManager()) {
    Product fromSecond = em2.find(Product.class, 10L);

    // Do not expect both variables to be the same managed instance.
    System.out.println(fromFirst == fromSecond); // Typically false.
}
~~~

`em1` and `em2` have two separate persistence contexts. Reading Product in `em1` does not place its Java object into `em2`'s L1. If L2 is disabled or misses, `em2` needs to read the database again.

If L2 is active, `em2` can retrieve the **entity state** from L2 and create a new managed instance in its own L1. **L2 does not cause two EntityManagers to share the same object reference**.

### 3.3. How does L1 work with HQL queries?

Re-running an HQL query in the same EntityManager does not mean the SQL query is skipped:

~~~java
List<Product> first = em.createQuery(
        "select p from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();

List<Product> second = em.createQuery(
        "select p from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

If the query result cache is not used and no specialized optimization applies, Hibernate may still run SELECT twice to determine the result set. However, if both return Product ID 10 within the same persistence context, the corresponding `Product` object is usually still **the same managed instance**.

Make a clear distinction:

- **Entity identity already in L1**: Hibernate does not need to create a second managed instance.
- **Which rows match a query**: usually still requires querying the database unless the query cache or another mechanism satisfies it.

### 3.4. L1 and dirty checking

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product product = em.find(Product.class, 10L);
product.changePrice(new BigDecimal("199.00"));

tx.commit();
~~~

When a managed Product changes, Hibernate uses the tracked state to detect dirty properties and flushes an UPDATE during the transaction (depending on the flush mode). This is part of the persistence context's job.

**L1 is not a read-only cache.** It holds working objects within a unit of work and can contain unflushed/uncommitted changes. Never treat the L1 state of a Session as a source of "committed values" that can be shared with other requests.

### 3.5. Evict, detach, clear, refresh

Commonly used operations:

~~~java
em.detach(product);   // Remove only product from the persistence context.
em.clear();           // Remove all managed entities from the context.
em.refresh(product);  // Reload the state of the managed product from the DB.
~~~

Notes:

- `detach` makes the entity no longer managed; a subsequent `find` may reload/look it up again.
- `clear` clears current management; it is **not** a statement to delete database rows.
- `refresh` updates the managed object from the persistent source according to provider semantics; it can discard local unflushed changes on the entity.
- `flush` synchronizes pending changes to the database transaction; it **does not clear L1**.
- `close` ends the EntityManager and its corresponding persistence context (it does not necessarily close the physical connection, which may be returned to the pool).

Do not call `clear()` arbitrarily to "improve performance" if dirty checking or unflushed pending state is still needed; detaching/clearing can discard unwritten changes.

### 3.6. L1 has no Redis-style TTL

L1 lives for the duration of the persistence context and has no independent expire-after-write policy per entity like a distributed cache. An EntityManager kept open too long can:

- Retain many managed objects in memory.
- Return stale state if data was updated by another transaction.
- Increase dirty checking/flush overhead.
- Lead to transaction design flaws or memory issues.

Scope it appropriately, typically per unit of work/request transaction rather than keeping a shared EntityManager open indefinitely. `EntityManager` and Hibernate `Session` are not thread-safe for concurrent access.

## 4. L1 can cause stale reads

Suppose transaction A reads Product ID 10. Transaction B updates the Product price and commits. Afterward, A calls:

~~~java
Product same = em.find(Product.class, 10L);
~~~

If Product is still managed in L1, A may receive the **previously loaded value**. The result does not always reflect the new price from B. This is important behavior to understand regarding transaction isolation and the persistence context.

### 4.1. Refresh when synchronization is truly needed

~~~java
Product product = em.find(Product.class, 10L);
em.refresh(product);
~~~

`refresh` instructs the provider to resynchronize state from the database according to the active isolation/locking semantics. However, if A has unflushed local changes, refresh may overwrite them. If business consistency matters, choose the right transaction scope, isolation, or locking instead of refreshing indiscriminately.

### 4.2. Bulk updates bypass managed state

~~~java
em.createQuery(
        "update Product p set p.price = :newPrice " +
        "where p.status = :status"
    )
    .setParameter("newPrice", new BigDecimal("150.00"))
    .setParameter("status", ProductStatus.ACTIVE)
    .executeUpdate();
~~~

Bulk HQL/JPQL DML does not synchronously update each managed Product in L1 via normal dirty checking. If the persistence context holds affected Products, their state can become stale. You must intentionally design `flush`/`clear`/`refresh` and transaction boundaries according to the specific contract; do not assume all managed objects update automatically after a bulk update.

**The L1 cache is independent of the connection pool:** switching/releasing a JDBC connection does not automatically clear managed entities; conversely, `clear()` does not mean closing the physical connection.

## 5. Second-level cache: shared across persistence contexts

The L2 cache is an area storing **entity/collection state** shared across multiple persistence contexts using the same Hibernate `SessionFactory`. It typically requires a suitable cache region factory and cache provider, such as a JCache implementation or a Hibernate-supported cache provider integration.

### 5.1. Cache hit across two Sessions

~~~text
Session A:
  find(Product, 10)
    L1 miss -> L2 miss -> DB SELECT -> store Product state per cache policy

Session A closes:
  L1 A is gone

Session B:
  find(Product, 10)
    L1 B miss -> L2 hit -> hydrate managed Product in L1 B
    may not need DB SELECT
~~~

This can reduce round trips and database workload when the same entity is accessed repeatedly across requests.

However, L2 usually does not share **the same mutable Java object** across Sessions. Entity state in the cache is managed via cache entries/regions; Session B constructs or uses a managed instance according to its own identity map. The exact storage mechanism depends on the cache provider and Hibernate version.

### 5.2. L2 is not enabled by default for every entity

For an entity to use the second-level cache, the following are generally required together:

1. A cache region factory and provider are configured properly.
2. L2 caching is enabled.
3. The entity/collection complies with the shared-cache policy and is marked cacheable in its mapping.
4. The cache region/policy is compatible with read/write consistency requirements.
5. Read operations use loading paths that can leverage the cache.

Do not assume that simply setting `hibernate.cache.use_second_level_cache=true` makes all SELECTs disappear. Without an appropriate cache region factory/provider, this setting does not create a distributed cache on its own.

### 5.3. Annotation mapping example

With Hibernate-specific cache annotations:

~~~java
import jakarta.persistence.Cacheable;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
@Table(name = "products")
public class Product {
    // Id, basic fields, version, associations...
}
~~~

`@Cacheable` belongs to Jakarta Persistence. `@Cache` and `CacheConcurrencyStrategy` are Hibernate extensions; the cache concurrency strategy governs how Hibernate coordinates the cache region with update operations.

This is an **annotation modification snippet** for the previously declared Product entity, not a request to create a duplicate Product class.

### 5.4. JCache provider

A common integration approach in Hibernate 6.x uses `hibernate-jcache` with a JCache-compatible provider:

~~~xml
<!-- Maven example: keep Hibernate core and jcache at the same version. -->
<dependency>
  <groupId>org.hibernate.orm</groupId>
  <artifactId>hibernate-core</artifactId>
  <version>6.6.0.Final</version>
</dependency>

<dependency>
  <groupId>org.hibernate.orm</groupId>
  <artifactId>hibernate-jcache</artifactId>
  <version>6.6.0.Final</version>
</dependency>
~~~

You also need the dependency and configuration for an appropriate **JCache provider**, such as an Ehcache- or Infinispan-based provider depending on your stack. `hibernate-jcache` is Hibernate's integration layer and does not provide all backing cache features on its own.

Reference configuration:

~~~properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory

# Cache provider, region definitions, TTL, heap/off-heap,
# cluster settings... must be configured per the provider.
~~~

Property names and provider capabilities may vary by Hibernate version and cache backend. The version examples here illustrate the 6.x line and are not instructions to pick the latest version for every project.

### 5.5. What is a region?

L2 typically partitions data into **cache regions** that can have independent policies:

- An entity region for Product.
- An entity region for Category.
- A collection region for a cached to-many association.
- Regions for query results or timestamp/invalidation metadata if the query cache is enabled.

Regions allow you to configure eviction, TTL, memory limits, statistics, and concurrency for different data groups. A region holding hot product catalog data can have a different policy from volatile data like inventory.

Do not treat the L2 cache as a simple Java `Map<Long, Product>` that can be read/written arbitrarily bypassing Hibernate. The ORM manages keys, type metadata, versions, transaction synchronization, and invalidation according to the cache strategy.

## 6. What is and is not suitable for L2

### 6.1. Read-heavy, rarely changing data

Often suitable entities:

- Product category catalogs.
- Code tables, provinces/cities, countries, rarely changing reference configurations.
- Relatively stable documents/metadata.
- Certain entities frequently read by ID.

Entities requiring caution:

- Balances, inventory, or reservation states that change constantly.
- Data with strict freshness requirements.
- Huge entities with many infrequently read fields.
- Data carrying complex access permissions or multi-tenant isolation.
- Data updated directly by external applications without an invalidation mechanism.

### 6.2. Cache concurrency strategies

Hibernate provides strategies such as:

| Strategy | Intended use | Notes |
| --- | --- | --- |
| `READ_ONLY` | Virtually immutable data | Unsuitable when the ORM needs to update the cached entity |
| `NONSTRICT_READ_WRITE` | Tolerates a stale data window per provider semantics | Should not be used for business rules requiring strong consistency |
| `READ_WRITE` | Mutable entity needing cache coordination with versioning/transactions | Not automatically equivalent to database transaction locking |
| `TRANSACTIONAL` | Provider supports an appropriate transactional cache | Do not assume every cache backend supports this |

Strategy names and support conditions must be verified against the exact Hibernate/provider version. Not every caching provider implements every concurrency strategy identically.

### 6.3. L2 is not the "source of truth"

The database remains the durable data source for the ORM. A cache can miss, be evicted, hit TTL expiration, restart, or fall out of sync during network incidents. The application must remain business-correct even when L2 is turned off.

A design where business logic is only correct if every request reads the same cached copy without DB constraints/transactions protecting it is usually unsafe. For example, decrementing inventory requires atomic updates/locking in the DB, not just reading the quantity from L2 and modifying it in memory.

## 7. Entity cache and collection cache are not the same

Suppose Category has a list of Products:

~~~java
@OneToMany(mappedBy = "category", fetch = FetchType.LAZY)
private Set<Product> products = new HashSet<>();
~~~

Caching the `Product` entity does not automatically mean caching **the list of Product IDs belonging to a Category**. To cache a collection mapping, you must configure the collection cache appropriately:

~~~java
@OneToMany(mappedBy = "category", fetch = FetchType.LAZY)
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
private Set<Product> products = new HashSet<>();
~~~

General meaning:

- The entity cache stores the state of each individual Product.
- The collection cache can store the set of elements/identifiers/association state by owner key, depending on the collection mapping type.
- A collection cache hit does not necessarily provide the full state of every element; Hibernate may still need entity loads, in which case the entity L2 cache can help.

This is why `collection cache hits` and `entity cache hits` should be measured separately when analyzing to-many loading.

### 7.1. Collection caches require proper invalidation

If a Product moves from Category A to Category B, the collection membership of both A and B changes. The cache region must reflect the association change, depending on the owning side, mapping, and cache strategy. Bulk updates, native SQL, or writes outside the ORM can bypass normal invalidation paths.

Do not enable collection caching just because the UI frequently opens categories; evaluate relationship mutation frequency and how data is written.

### 7.2. L2 does not replace batch fetching

A list of 100 products and 100 categories can trigger N+1 queries if the application accesses associations entity by entity. If L2 hits many Categories, the SQL count may drop, but on a cold cache or new keys, the N+1 problem still exists. Fetch joins, batch fetching, or DTO projections are fetch plan decisions independent of L2.

**Caching should not be the sole fix for a broken query plan.**

## 8. Query result cache: storing the result of a query

The L2 entity cache answers: "do we have the state of Product ID 10?". The query result cache answers: "do we have **the result of this query with this set of parameters**?".

Example query:

~~~java
List<Product> products = em.createQuery(
        """
        select p from Product p
        where p.status = :status
        order by p.id
        """,
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

Even if Product IDs 10, 11, and 12 are all in L2, Hibernate may still need to run the SQL query to know **which Product IDs currently have status ACTIVE and their order**. The entity cache does not automatically compute filtering or query results.

If the query result cache is enabled and the query is marked cacheable, Hibernate can reuse the computed result set:

~~~text
Query:
  status = ACTIVE, sort = id ASC
  -> cached result: [10, 11, 12, 20, ...]

Next run with the same query/parameters while cache entry is still valid:
  -> query result cache hit
  -> may not need to execute the SELECT to find IDs again
~~~

### 8.1. Query cache is not enabled automatically for every query

In Hibernate 6.x, query caching can be enabled via configuration:

~~~properties
hibernate.cache.use_query_cache=true
~~~

After that, **each query** must be marked cacheable via the Hibernate API or corresponding hint:

~~~java
import org.hibernate.query.Query;
import org.hibernate.Session;

Session session = em.unwrap(Session.class);

List<Product> products = session.createQuery(
        "from Product p where p.status = :status order by p.id",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .setCacheable(true)
    .getResultList();
~~~

Another approach uses a Hibernate-specific query hint with the JPA API:

~~~java
List<Product> products = em.createQuery(
        "select p from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
~~~

The hint name is Hibernate-specific and is not guaranteed by the Jakarta Persistence standard across all providers. Do not assume that setting `hibernate.cache.use_query_cache=true` causes Hibernate to automatically cache every query regardless of marking.

### 8.2. Cache keys depend on the query and parameters

Two calls to a query with `status=ACTIVE` and `status=DRAFT` are two different cases:

~~~java
.setParameter("status", ProductStatus.ACTIVE)
~~~

versus:

~~~java
.setParameter("status", ProductStatus.DRAFT)
~~~

The query cache must distinguish them. Factors affecting the cache key also include query text/shape, pagination, filters, and relevant provider/tenant contexts. Do not try to imitate this by hashing the HQL string manually in application code; Hibernate manages cache keys according to its own semantics.

### 8.3. Query cache does not necessarily contain whole entity objects

For queries returning entities, the Hibernate query cache typically stores **identifiers/logical results** (and necessary metadata), rather than simply freezing an entire mutable entity graph into a shared list of Java objects.

On a query cache hit:

1. Hibernate identifies that the query result is cached.
2. To return entities, it still needs the state for each entity ID.
3. State can come from L1, L2, or require reading the database.
4. Returned entities still belong to the current persistence context with proper identity semantics.

Therefore, **a query cache hit does not mean zero SELECT statements**. If entity state is not cached and not yet managed, Hibernate may need SQL to load entities by IDs.

This is why query result caching is usually more effective when the resulting entities also have an L2 cache strategy, or when the query returns stable scalar/DTO results per provider support.

### 8.4. Query cache and scalar/DTO results

A query such as:

~~~java
List<String> names = session.createQuery(
        "select p.name from Product p where p.status = :status",
        String.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .setCacheable(true)
    .getResultList();
~~~

can cache the corresponding result values according to Hibernate query cache support. For aggregates, scalars, constructor projections, tuples, or native queries, the level of support and caching behavior depend on the query/result mapping and version. Verify how the cache behaves in actual integration tests instead of assuming all result shapes share the same mechanism.

### 8.5. Queries can be assigned to dedicated regions

The Hibernate query API lets you specify a cache region, for example:

~~~java
List<Product> products = session.createQuery(
        "from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .setCacheable(true)
    .setCacheRegion("catalog.activeProducts")
    .getResultList();
~~~

Dedicated regions allow configuring memory limits, expiration, and metric tracking per query group. A region name does not improve data correctness; invalidation must still properly match the tables/entities the query depends on.

## 9. Query result cache must be invalidated when data changes

If the query cache stores the ID list `[10, 11, 12]` for ACTIVE status, and Product 12 just transitioned to DRAFT, a stale cached result would be wrong if used indefinitely.

Hibernate tracks the update timestamps of dependent query spaces/tables to decide whether a cached query result is still valid. When Hibernate manages changes appropriately, the query cache can be marked stale or invalidated.

Keep in mind:

- The query result cache **is not a permanent snapshot**.
- A related UPDATE/INSERT/DELETE can invalidate cached results.
- Having the same cache key is not enough to guarantee the cache hit is used.
- Synchronization/invalidation has overhead; on heavily written tables, the hit rate can be very low.
- Native SQL or direct writes from external systems require special handling so the cache does not go stale.

### 9.1. Why isn't the query cache a good fit for every table?

Suppose a query lists recent orders on an `orders` table that changes every second. Each order update may require invalidating related cached queries. If the cache is invalidated before the next reuse, it only wastes memory and management overhead while barely reducing queries.

The query cache is usually worth considering for:

- Stable reference lists.
- Rarely changing filters called very frequently.
- Moderately sized query results.
- Tables with a much lower write frequency than read frequency.
- Cases where a significant hit ratio and real latency reduction can be measured.

Do not enable the query cache across an entire repository just for a few hot queries.

### 9.2. External updates are a real risk

If another application updates the database via JDBC, a batch job, or direct SQL without notifying Hibernate, Hibernate's L2/query cache may not receive proper invalidation. You may need:

- Evicting the affected entity/collection/query regions.
- An event-driven invalidation mechanism or cache provider cluster invalidation.
- Appropriately designed TTL/hard expiration.
- Write-through/outbox/event consistency management according to the architecture.
- Avoiding caching data frequently modified by external systems.

TTL only bounds how long data can be stale in certain models; TTL **does not provide transaction consistency** or replace DB constraints.

## 10. Query-plan cache differs from query result cache

Both include the words "query cache", yet they refer to **two completely different things**:

| Type | What does it store? | Effect | Does it eliminate SELECTs? |
| --- | --- | --- | --- |
| Hibernate **query-plan cache** | Parsed/processed representation/plan of HQL/JPQL for reuse | Reduces query parsing/compiling/resolving | No |
| Hibernate **query result cache** | Query results for specific parameters/context | Can skip executing the result SQL when cache is valid | Possibly, though entity loads still depend on L1/L2 |
| DBMS **execution-plan cache** | DB server execution plans/statement metadata | Reduces re-optimizing the same SQL | No |
| JDBC/driver **prepared-statement cache** | Prepared statement handles/metadata per connection/driver | Reduces prepare overhead | No |

For example, running:

~~~java
em.createQuery(
        "select p from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

multiple times can leverage the query-plan cache even when **the query result cache is disabled**. Hibernate does not have to re-parse the HQL from scratch on equivalent calls if the plan cache hits, but the database may still execute the SELECT and return rows.

Do not use "query plan cache hit" metrics to conclude that data was served from L2 or the query result cache.

## 11. Connection Pool: not a data cache

A "connection pool" in the DB access context—such as HikariCP—holds a set of physical connections to the database so JDBC operations can **borrow and return** them instead of repeatedly creating new TCP/TLS/session/authentication connections.

### 11.1. Without a pool

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as Database
    App->>DB: Open new connection
    DB-->>App: Authentication/session setup
    App->>DB: SELECT Product
    DB-->>App: ResultSet
    App->>DB: Close physical connection
    App->>DB: Open new connection for next request
~~~

The cost of creating a physical connection can be substantial: socket, handshake, authentication, session setup, driver metadata, and connection limits on the DB server.

### 11.2. With a pool

~~~mermaid
sequenceDiagram
    participant App as Hibernate / JDBC
    participant Pool as HikariCP Connection Pool
    participant DB as Database
    App->>Pool: getConnection()
    Pool-->>App: Borrow existing connection
    App->>DB: SELECT Product
    DB-->>App: ResultSet
    App->>Pool: close() logical handle
    Note over Pool: Connection is returned to pool
    App->>Pool: Next getConnection()
    Pool-->>App: Reuse suitable connection
~~~

When the application closes the handle borrowed from `DataSource`, the pool usually keeps the physical connection open for the next borrow. Closing `EntityManager`/`Session` does not guarantee that the physical DB connection is destroyed; Hibernate may borrow/release connections at various points depending on the connection handling mode and transaction lifecycle.

**A pool stores connection objects/resources; it does not store rows, entity state, or HQL result sets.**

### 11.3. HikariCP example in Spring Boot

~~~properties
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.minimum-idle=5
spring.datasource.hikari.connection-timeout=30000
~~~

General meaning:

- `maximum-pool-size`: limit on connections managed simultaneously in the pool.
- `minimum-idle`: minimum target of idle connections, depending on pool mode/configuration.
- `connection-timeout`: maximum wait time to borrow a connection before timing out (in milliseconds for HikariCP).

This is an example of HikariCP configuration when Spring Boot uses this pool; these are not Hibernate L1/L2 properties. Pool sizing should be based on concurrency, database connection limits, transaction duration, and workload. Doubling pool size does not necessarily increase throughput if the bottleneck is CPU/I/O/locks at the database.

### 11.4. Does a pool have "hits/misses" like L2?

Do not use entity cache hit/miss terminology to interpret a pool. Pool metrics are typically:

- Active connections.
- Idle connections.
- Total connections.
- Pending/waiting threads.
- Connection acquisition latency.
- Timeouts and leak detection.

A reused connection can still execute **a brand new SELECT**. Conversely, if an L1 hit avoids needing SQL, the request might not even need to borrow a connection for that operation.

### 11.5. Pool and transactions

A transaction holds a connection for part or all of a unit of work depending on Hibernate's connection handling and transaction coordinator. A long transaction can keep a connection busy, exhausting the pool even when SQL volume is low. Therefore:

- Keep transactions short and well-defined.
- Avoid network I/O or waiting on user input inside a DB transaction.
- Ensure code returns connections via resource/transaction management.
- Monitor acquisition timeouts and pending requests.
- Do not confuse "pool connection exhaustion" with an "L2 cache miss".

Good caching can indirectly reduce SQL workload and connection pool pressure, but the two mechanisms have **separate configurations, limits, and metrics**.

## 12. The database buffer pool is yet another kind of cache

DBMSs like PostgreSQL, MySQL/InnoDB, SQL Server, or Oracle use memory to hold data/index pages. For example, the InnoDB buffer pool caches database pages to reduce disk reads. PostgreSQL uses shared buffers and the OS page cache; each DBMS has its own design.

A SELECT from Hibernate may still travel the full path:

~~~text
Hibernate -> JDBC connection -> SQL parse/execute -> DB buffer cache hit
                                                   -> rows returned to app
~~~

A DB buffer hit means the database did not need to read the corresponding disk page; **it does not mean Hibernate emitted no SQL**.

Therefore:

- Hibernate L1 hit: usually needs no SQL to retrieve the managed identity again.
- Hibernate L2 hit: may need no SQL to load entity state.
- Query cache hit: may not need to execute the query result SQL, though entity loads depend on state.
- Connection pool reuse: SQL still runs.
- DB buffer hit: SQL still runs, with less disk I/O.

When evaluating performance, combine Hibernate metrics, pool metrics, and database wait/IO/query plan metrics.

## 13. Which mechanisms can a request pass through?

### 13.1. Case A: same EntityManager, finding the same ID twice

~~~java
Product a = em.find(Product.class, 10L);
Product b = em.find(Product.class, 10L);
~~~

Typically:

1. The first call misses L1, and may hit or miss L2.
2. If L2 misses, Hibernate executes SQL via the connection pool.
3. The second call hits L1, returning the same managed instance.
4. You cannot conclude from this result that L2 is enabled.
5. The query cache is not involved because this is a load by ID, not a cacheable HQL query result.

### 13.2. Case B: new EntityManager, finding the same ID

~~~java
try (EntityManager first = emf.createEntityManager()) {
    first.find(Product.class, 10L);
}

try (EntityManager second = emf.createEntityManager()) {
    second.find(Product.class, 10L);
}
~~~

In the second EntityManager, the new L1 is empty. If Product is cached properly, L2 can hit; if L2 is off or misses, SQL is needed. Even if both calls use the same physical DB connection thanks to the pool, that **does not reuse the Product row**.

### 13.3. Case C: running the same HQL query twice

~~~java
List<Product> first = em.createQuery(
        "from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();

List<Product> second = em.createQuery(
        "from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

If query cache is disabled:

- The HQL query plan can be reused.
- SELECT may still run the second time.
- Managed Products can still be the same instances thanks to L1.

If query cache is enabled, the query is marked cacheable, and the cache entry is valid, the second call can retrieve the logical result from the query cache. However, returning entities still requires the state for those IDs: L1/L2 may satisfy it, or separate SQL may occur depending on the loading path.

### 13.4. Case D: request with a warm connection pool

~~~text
Pool has 10 ready connections.
A new request borrows a connection.
Hibernate runs a brand-new SELECT.
Database returns 500 rows.
Request returns the connection to the pool.
~~~

The connection pool is working effectively, yet **there is no evidence of any L1/L2/query cache hit**. The request might still be slow because of a full table scan query.

## 14. Scenario comparison table

| Scenario | L1 | L2 | Query result cache | Connection pool |
| --- | --- | --- | --- | --- |
| `find` same ID twice in one EntityManager | Can hit on the 2nd call | May not need lookup on the 2nd call | Not involved | Only needed if SQL is emitted |
| `find` same ID in two different EntityManagers | Fresh L1 each time | Can serve the 2nd call | Not involved | Can reuse connection |
| Same HQL query re-run, not marked cacheable | Retains managed instances | Can assist entity loads | No query cache hit | Reuses connection if SQL is needed |
| Same cacheable HQL query, identical parameters | Keeps entity instance in session | Assists loading entity state | Can hit if entry is valid | May not need connection for query result |
| Different query parameter | Identity map still keyed by ID | Entity cache keyed by ID | Different cache key, usually needs another entry | Unrelated to query key |
| Update managed entity in transaction | Tracks changes | Appropriate invalidation/update per strategy | May be invalidated | Connection used for UPDATE |
| Native SQL outside Hibernate modifies DB | Can become stale | Can become stale | Can become stale | Only reuses connection, does not sync cache |
| Pool connection exhaustion | L1 does not solve this itself | L2/query hits can reduce some SQL demand | Can reduce DB calls on hit | Needs capacity/transaction leak handling |
| L1 clear | Clears managed state in context | Does not clear L2 automatically | Does not clear query cache | Does not close entire pool |
| Evict L2 Product region | Does not detach already managed entities | Evicts shared state | Does not necessarily evict all query results | Does not affect pool |
| Database restart | In-process L1 may still exist | Depends on process/provider | Depends on provider/invalidation | Pool must re-establish connections |
| DB buffer cache hit | Not implied | Not implied | Not implied | SQL still passes through connection |

The word "can" is intentional: cache hits also depend on mapping, loading path, provider, configuration, transaction, and cache entry validity.

## 15. Cache invalidation: who is responsible?

A cache is only useful when data is both **reused** and **consistent with the consistency contract**. Different mechanisms hold different responsibilities.

### 15.1. L1

Hibernate manages entity state within the persistence context scope. When updating through the managed entity itself, L1 sees local changes. If data changes externally, L1 can go stale. Remedies: refresh, clear, new transaction scope, appropriate isolation/locking.

### 15.2. L2

Hibernate and the cache provider coordinate by entity/collection region, cache strategy, and transaction. Normal ORM updates have invalidation/update mechanisms per strategy; native/bulk/external updates may require separate synchronization/eviction checks. Never assume Hibernate knows about every external write.

### 15.3. Query cache

The query result cache depends on invalidation of related query spaces/tables. If source data changes continuously, many cached results quickly lose validity. If external systems update the DB, a mechanism to invalidate the query cache and related L2 entries may be needed.

### 15.4. Connection pool

A connection pool does not cache row values, so it has no equivalent "record invalidation". It manages connection lifecycles, health checks, idle eviction, max lifetime, and recovery after DB/network errors. A pooled connection may hold session-level state depending on the driver/DBMS, so the pool must reset necessary state before handing a connection to another request; do not use arbitrary session variables without guaranteeing cleanup.

## 16. Evicting at the right layer

### 16.1. Evicting entities from L2 using the JPA cache API

~~~java
Cache cache = entityManagerFactory.getCache();

// Evict cache entry for Product ID 10 if cached.
cache.evict(Product.class, 10L);

// Evict the cache region for the entire Product entity.
cache.evict(Product.class);

// Evict all entity cache entries managed by the JPA Cache API.
cache.evictAll();
~~~

Import `jakarta.persistence.Cache`. `EntityManagerFactory.getCache()` accesses the JPA shared cache. How eviction affects other regions (collection/query caches) depends on the provider; do not treat `cache.evictAll()` literally as a command to "reset every cache and pool".

**L1 in open EntityManagers is not automatically detached** just because an L2 eviction occurred. Those managed objects can still hold previously loaded state.

### 16.2. Evicting query regions with Hibernate

Hibernate's `SessionFactory` provides provider-specific/ORM-specific cache APIs for cache regions, such as accessing `SessionFactory.getCache()` and evicting query regions depending on the version:

~~~java
SessionFactory sf = emf.unwrap(SessionFactory.class);

// Hibernate API example; verify exact method for your version.
sf.getCache().evictQueryRegions();
~~~

This snippet requires importing `org.hibernate.SessionFactory`. When investigating consistency, verify which region is evicted and whether a corresponding query cache/region actually exists. Do not continually evict the entire cache on every request; doing so renders caching useless.

### 16.3. Pools do not use Cache.evict

To adjust the connection pool, use `DataSource`/HikariCP configuration/APIs (pool sizing, max lifetime, idle timeout, metrics). The JPA Cache API does not manage connection pools.

## 17. Transactions and cache consistency

Caching does not replace the ACID properties of a database:

- **Atomicity:** a write transaction succeeds or rolls back according to DB semantics.
- **Isolation:** visibility of changes between transactions.
- **Durability:** committed changes are durably stored.
- **Constraints:** PK, FK, UNIQUE, CHECK, etc., protect invariants.

### 17.1. Optimistic locking still needs a DB version

Product uses:

~~~java
@Version
private long version;
~~~

When Product is updated, Hibernate can use the version to detect lost updates. An L2 cache with `READ_WRITE` helps manage cache state per provider semantics, but it does not replace `@Version` or DB locks. The cache can be evicted at any time; logic preventing overwriting concurrent updates must still be correct on a cache miss.

### 17.2. Cache and multi-instance deployment

If there are three application instances, each has its own `SessionFactory` and local cache provider:

~~~text
Instance A: separate L2 cache
Instance B: separate L2 cache
Instance C: separate L2 cache
Database: shared
~~~

A updating Product does not automatically make B or C evict the cache entry if the provider lacks a cluster/invalidation synchronization mechanism. A distributed cache/invalidation channel can address this appropriately, but you must check network partitions, TTL, update ordering, and transaction consistency.

**Do not treat a local L2 cache as a distributed cache just because all instances share the same database.**

### 17.3. Multi-tenancy

Cache keys must properly distinguish tenants/contexts according to Hibernate/provider multi-tenancy mechanisms. The query result cache must also distinguish filters/parameters and security scopes. Even when Hibernate provides tenant-aware keys under proper configuration, the application must still enforce authorization predicates and avoid leaking data from one tenant to another in custom DTO/application caches.

Cache correctness and access control are two separate requirements.

## 18. Full configuration: Spring Boot + Hibernate 6 + HikariCP example

A configuration file may contain independent property groups:

~~~properties
# 1) JDBC connection pool (Spring Boot / HikariCP)
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.minimum-idle=5
spring.datasource.hikari.connection-timeout=30000

# 2) Hibernate statistics (observe in dev/test)
spring.jpa.properties.hibernate.generate_statistics=true

# 3) Hibernate L2 cache (requires hibernate-jcache and compatible JCache provider)
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory

# 4) Hibernate query result cache (enable only if there is a fitting use case)
spring.jpa.properties.hibernate.cache.use_query_cache=true
~~~

Requirements to run this in practice:

- `hibernate-core` and `hibernate-jcache` match in version.
- A JCache provider recognized by Hibernate with compatible regions/config is present.
- Entities intended for caching are declared per JPA/Hibernate shared-cache policy.
- Queries intended for caching are marked cacheable.
- HikariCP is the active DataSource pool; if the project uses another pool, the properties differ.
- Do not confuse a stats logger or cache configuration with guaranteeing DB performance.

### 18.1. A service example

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.Session;
import org.hibernate.query.Query;

public class CatalogService {
    private final EntityManagerFactory emf;

    public CatalogService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Product loadById(Long productId) {
        try (EntityManager em = emf.createEntityManager()) {
            return em.find(Product.class, productId);
        }
    }

    public List<Product> loadActiveProducts() {
        try (EntityManager em = emf.createEntityManager()) {
            Session session = em.unwrap(Session.class);
            Query<Product> query = session.createQuery(
                    "from Product p where p.status = :status " +
                    "order by p.id",
                    Product.class
            );
            query.setParameter("status", ProductStatus.ACTIVE);
            query.setCacheable(true);
            return query.getResultList();
        }
    }
}
~~~

Product's LAZY collections/associations may still be uninitialized when the EntityManager closes; if the service returns entities to an API, a mapper outside the context may hit `LazyInitializationException`. An API should return DTOs following an explicit fetch plan rather than relying on caching to accidentally initialize the graph.

In Spring, transaction boundaries are typically managed with `@Transactional` and an injected EntityManager; the example above simply illustrates each method having its own persistence context. Imports like `java.util.List` must be added when used.

### 18.2. Is query caching on loadActiveProducts always beneficial?

No. A query reading all ACTIVE Products may return hundreds of thousands of IDs, and status may change frequently. The query result cache can easily be invalidated and consume memory. Measure hit rate, result size, and latency. Consider replacing it with a paginated query with stable filters, or only caching small reference datasets.

## 19. Measuring the right cache layer

### 19.1. Hibernate statistics

Can be enabled with:

~~~properties
hibernate.generate_statistics=true
~~~

Reading statistics:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
        emf.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long secondLevelHits = stats.getSecondLevelCacheHitCount();
long secondLevelMisses = stats.getSecondLevelCacheMissCount();
long queryCacheHits = stats.getQueryCacheHitCount();
long queryCacheMisses = stats.getQueryCacheMissCount();
long queriesExecuted = stats.getQueryExecutionCount();
~~~

These methods illustrate the Hibernate 6.x Statistics API. Depending on the version/provider, there are also separate counters for entity fetch, collection fetch, puts, timestamps, and regions. `Statistics` can introduce overhead; in production, consider collection intervals and sampling.

### 19.2. L1 does not have the same kind of hit counter as L2

L1 identity lookup is part of the persistence context. A `find` served from L1 can result in **zero SQL and zero L2 hits**, so L1 effectiveness cannot be determined solely from L2 statistics.

How to observe:

- Enable SQL logging in dev/test environments.
- Compare the first and second `find` calls in **the same EntityManager**.
- Create a new EntityManager and repeat to distinguish L1 from L2.
- Control cache state and transaction boundaries.
- Read statistics before/after an isolated scenario rather than only inspecting global application totals.

### 19.3. SQL logging

With Hibernate 6:

~~~properties
# Configure logger via Logback/Log4j/Spring Boot:
# org.hibernate.SQL = DEBUG
# org.hibernate.orm.jdbc.bind = TRACE
~~~

`org.hibernate.SQL` shows the actual SQL emitted; `org.hibernate.orm.jdbc.bind` can display bind parameters at TRACE level. Do not enable bind parameter logging indiscriminately in production if personal data or secrets are present.

### 19.4. HikariCP metrics

Pool metrics typically flow through Micrometer/Actuator with appropriate Spring Boot integration:

- Active, idle, pending, and total connections.
- Connection acquisition wait time.
- Timeouts upon pool exhaustion.
- Connection creation/destruction frequency and health state.

Do not compare `queryCacheHitCount` with `hikaricp.connections.active` as metrics of the same kind: one measures query result reuse, the other measures busy connections at observation time.

### 19.5. Database metrics

To know whether the DB buffer cache is helping, you need DBMS-specific statistics on buffer hits, disk reads, execution time, rows scanned, and query plans. Hibernate cannot measure disk/index query costs on behalf of the DBMS.

## 20. Isolating observation per layer

To understand the logic before integration testing, you can construct four independent scenarios.

### 20.1. Scenario 1 — L1 only

~~~java
try (EntityManager em = emf.createEntityManager()) {
    Product a = em.find(Product.class, 10L);
    Product b = em.find(Product.class, 10L);
    System.out.println(a == b);
}
~~~

Expected: same managed instance; typically no second SELECT is emitted. Nothing can be concluded about L2 from this.

### 20.2. Scenario 2 — L2 across two contexts

~~~java
try (EntityManager em1 = emf.createEntityManager()) {
    em1.find(Product.class, 10L);
}

try (EntityManager em2 = emf.createEntityManager()) {
    em2.find(Product.class, 10L);
}
~~~

If Product is not cached, the second call can still emit SQL. If L2 mapping/provider is proper and the entry exists, the second call can hit L2; verify with statistics and SQL. Avoid running this test with a shared EntityManager or a data context already warmed by prior setup.

### 20.3. Scenario 3 — Query cache

~~~java
try (EntityManager em = emf.createEntityManager()) {
    Session s = em.unwrap(Session.class);

    s.createQuery(
            "select p from Product p where p.status = :status",
            Product.class
        )
        .setParameter("status", ProductStatus.ACTIVE)
        .setCacheable(true)
        .getResultList();

    s.createQuery(
            "select p from Product p where p.status = :status",
            Product.class
        )
        .setParameter("status", ProductStatus.ACTIVE)
        .setCacheable(true)
        .getResultList();
}
~~~

Requires enabling query cache and a query cache region provider. If the cache key matches and the entry is still valid, a query cache hit can be observed. To eliminate L1 effects, test with separate EntityManagers for the two runs; also monitor the entity L2 cache and SQL so you do not confuse a "query cache hit" with "no SQL emitted at all".

### 20.4. Scenario 4 — Connection pool

Execute multiple short transactions, each with its own SELECT or UPDATE, and observe active/idle connections. Even with high pool reuse, SQL is still executed; what to compare is connection creation/acquisition overhead and pool contention.

**Do not try to prove the effectiveness of individual layers solely via total latency.** Latency is also affected by JIT warm-up, database buffer cache, network, contention, query plans, and row counts.

## 21. Why can enabling all caches at once backfire?

There are costs often overlooked:

- **Memory:** L2 regions and query result sets retain data; overly broad caching puts pressure on heap/off-heap memory.
- **Serialization:** distributed L2 caches may need to serialize entries and transfer them over the network.
- **Invalidation:** each write transaction may have to update or invalidate multiple regions.
- **Cache stampede:** many requests miss the same key simultaneously and hit the DB all at once.
- **Stale data:** external writers or missing cluster invalidation produce outdated results.
- **Harder observability:** multiple simultaneous mechanisms complicate attributing hits/misses.
- **Session memory:** L1 holds a large managed graph during a long batch job.
- **Pool saturation:** increasing pool size beyond DB capacity creates contention instead of throughput.
- **Cache key explosion:** queries with too many parameter combinations rarely hit the query cache.
- **Operational complexity:** regions, TTLs, evictions, provider upgrades, and compatibility.

Optimization should be measured by request/business use case: throughput, p95/p99 latency, DB CPU/IO, cache hit ratio, memory, and consistency. Do not treat a high cache hit count as the end goal if user latency does not improve or data is wrong.

## 22. Common misconceptions and fixes

| Misconception | Why is it wrong? | Correct understanding |
| --- | --- | --- |
| "Second `find()` emits no SQL, must be an L2 hit" | L1 in the same persistence context is enough | Create a new EntityManager to observe L2 |
| "With L2 on, no JPQL query runs SQL" | Entity cache is keyed by identity, does not compute result sets | Query cache or optimized queries are still needed |
| "Query cache holds full entities" | Entity results often use IDs + entity load semantics | May need L1/L2/DB to hydrate entities |
| "Query plan cache hit means no SELECT" | Plan cache does not cache rows | SQL can still be executed |
| "Pool of 20 connections means 20 Products are cached" | Pool does not store rows/POJOs | Pool stores DB connections |
| "Database buffer cache hit means Hibernate cache hit" | DB still processes SQL over JDBC | DB buffer cache reduces disk I/O |
| "L2 shares the same Java instance across all Sessions" | Each persistence context has its own identity map | L2 shares state, not mutable managed objects |
| "Cache has a TTL so it is always consistent" | TTL is only a bound on staleness | Transactions/locking/invalidation govern consistency |
| "Enabling cache fixes N+1" | Cold cache still has N+1; cache keys can miss | Fix fetch plans, batching, and projections first |
| "Bulk JPQL update automatically updates all entities in L1" | Bulk DML bypasses dirty-checking state sync | Use appropriate clear/refresh and transaction boundaries |
| "External SQL definitely invalidates L2/query cache" | Hibernate may not know about external changes | Evict/event invalidation or avoid caching |
| "`@Cacheable` automatically creates a provider and cache region" | Mapping needs a backing region factory/provider | Configure a provider and measure |
| "Increasing Hikari pool always speeds things up" | Database has CPU/I/O/lock/connection limits | Size according to workload and metrics |
| "JPA `Cache.evictAll` clears all Sessions" | Separate L1s still hold managed entities | Evict L2 and clear/close L1 as needed |
| "Query cache fits lists updated every second" | Constant invalidation lowers hit ratio | Measure hits/misses; consider removing query cache |

## 23. Choosing optimization by symptom

### 23.1. One request calls `find` on the same ID multiple times

Check the persistence context scope first. If using the same EntityManager, L1 usually handles identity reuse. You do not need to turn on Redis/L2 just to fix code within a single transaction.

### 23.2. Multiple requests read the same lookup data by ID

Consider L2 for rarely changing entities. Check the provider, region policy, consistency, and multi-instance deployment effects.

### 23.3. The same small list query runs very frequently

The query result cache can be useful if parameters and result sets repeat and tables have low writes. If the query returns entities, consider adding L2 to avoid ID loads. If it returns DTOs/scalars, check Hibernate support and measure overhead.

### 23.4. N+1 when traversing associations

Choose fetch joins, batch fetching, or DTO projections first. L2 can help on a warm cache but does not make the query plan safe under all new data.

### 23.5. Requests wait too long to borrow a connection

Inspect Hikari active/pending counts, transaction duration, connection leaks, and DB load. The issue lies in the connection pool/transaction boundaries, not necessarily L2 or the query cache.

### 23.6. SQL still runs but DB disk I/O is low

The DB buffer cache may be helping rather than Hibernate's cache. Queries may still consume CPU, network, and row processing.

### 23.7. Data is sometimes stale even though DB updated

Identify whether the read came from L1, L2, or the query result cache; inspect stale persistence contexts, external writers, transaction isolation, TTL, and invalidation. Do not rush to call `evictAll()` on every request—fix the actual source of desynchronization.

## 24. Practical checklist before enabling cache

1. **Identify the read pattern.** Repeated access by entity ID, by query parameters, or heavy collection access?
2. **Define the freshness contract.** How stale can data be? Do any operations require strictly fresh reads?
3. **Identify the unit of reuse.** L1 managed object, L2 entity state, query results, or DB connection?
4. **Pick the right fetch plan first.** Do not use caching to mask N+1 or unpaginated collection fetches.
5. **Control lifecycle.** Keep EntityManager scope/transactions reasonable; do not hold L1 indefinitely.
6. **Choose provider/regions for L2.** Hibernate 6/JCache compatibility, memory limits, clustered invalidation.
7. **Only cache genuinely hot and consistency-compatible data.** Apply policies per entity/collection.
8. **Only mark queries cacheable when reuse is high.** Evaluate parameters, result size, and write frequency.
9. **Size the connection pool based on database and concurrency.** Do not arbitrarily match HTTP thread count.
10. **Measure the right metrics.** Hibernate L2/query hits, SQL count, Hikari pending, DB buffer/disk/plan.
11. **Verify external writes, bulk DML, and failover.** Cache invalidation is part of correctness.
12. **Monitor production and have a cache disable/evict plan.** Cache is a toggleable optimization; the database must remain the source of truth.

## 25. Self-check exercises

1. Two `em.find(Product.class, 10L)` calls in the same EntityManager return the same Java object. Does that prove L2 is enabled? Why or why not?
2. Two EntityManagers read the same Product ID. Does L2 cache make both Product variables point to the same instance?
3. Why can the L2 entity cache hit for many Product IDs while a new HQL query still needs SQL?
4. What does the query result cache store differently from the entity cache? Why might a query cache hit still need SQL to load entities?
5. How does the Hibernate query-plan cache differ from the query result cache?
6. What resource does the HikariCP connection pool reuse? Does it keep the ResultSet of the previous query?
7. Why does a DB buffer cache hit not mean Hibernate emits no SELECT?
8. When Product is updated directly via native SQL in another system, is the L2/query cache guaranteed to be invalidated?
9. What state inside an open EntityManager can become stale after a bulk JPQL UPDATE?
10. Why is a `READ_ONLY` cache region unsuitable for a frequently updated entity?
11. When a list query's data changes continuously, why can the query cache hit ratio be low despite identical requests?
12. With a three-instance application and three local L2 caches, why must cluster invalidation be considered?
13. Does increasing `maximum-pool-size` automatically reduce the number of SQL queries executed?
14. Is unflushed modified data in L1 considered committed data that other sessions are allowed to read?
15. If a mapper hits N+1 when iterating to-one associations, why should you try fetch plans/batch fetching instead of just turning on L2?

**Hints:** (1) No, L1 suffices; (2) No, each context has its own managed instance; (3) Entity state and query result sets are two different things; (4) Logical results/IDs differ from entity state; (5) Plan cache helps parse/compile, result cache skips query execution when valid; (6) Physical connections, not rows; (7) SQL still executes on the DB; (8) No; (9) Stale managed state; (10) Caching strategy does not fit mutation; (11) Continuous invalidation; (12) A shared DB does not automatically sync local caches; (13) No; (14) No; (15) Cold cache still has N+1.

## 26. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): persistence context, second-level cache, query cache, fetching, and statistics.
- [Hibernate ORM 6.6 Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/): `SessionFactory`, `Cache`, `Statistics`, `Query.setCacheable`, and cache concurrency APIs.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): cache provider configuration docs and version migration guides.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): EntityManager lifecycle, shared cache, `Cache`, and `@Cacheable`.
- [Spring Boot HikariCP configuration](https://docs.spring.io/spring-boot/reference/data/sql.html): DataSource, connection pool, and Hikari configuration in Spring applications.
- [HikariCP project](https://github.com/brettwooldridge/HikariCP): connection pool sizing, connection timeout, metrics, and pool lifecycle.

**Final takeaway:** **L1 holds managed entities of a single persistence context; L2 holds shared entity/collection state; the query result cache holds query result sets by parameters; the connection pool holds DB connections for reuse.** The query-plan cache and DB buffer cache belong to yet other layers. When analyzing performance, always ask "what is being reused, across what boundary, and who is responsible for invalidation?", then check SQL, Hibernate cache statistics, pool metrics, and database metrics. Cache configuration is only beneficial when it delivers better performance **while keeping data accurate and consistent with the business contract**.
