# Managing Caches During Deployments or External Data Changes

In applications using Java Persistence API (JPA), caching reduces queries, lowers latency, and saves database resources. However, caches can become a source of **stale data** whenever records are updated outside the normal JPA flow: SQL scripts run during deployment, Flyway/Liquibase data migrations, database admin tools, ETL/CDC, JDBC jobs, other microservices, bulk UPDATEs, or periodic data imports.

Consider an operational example:

```text
10:00  Node A reads Product#42, price=100000 VND.
       Product#42 may be stored in the L2 cache.
10:05  Operations team runs SQL:
       UPDATE products SET price=120000 WHERE id=42;
10:06  Node B reads Product#42 via JPA.
       If the cache was not invalidated, node B
       may still see price=100000.
10:07  Users place orders at the old price.
```

A valid, `COMMIT`ted SQL statement does not guarantee every cache tier in the application has been refreshed. Conversely, calling `clear()` on a single `EntityManager` does not necessarily clear shared caches across the entire system. To operate safely, we must identify **the cache type**, **who owns the cache**, **which write paths are observed**, **which application nodes are still running**, and **the level of consistency the business requires**.

This lesson, **"Managing Caches During Deployments or External Data Changes"**, belongs to the **"Operations and Migration"** chapter of the **Data Persistence Relational Access ORM JPA** module. It focuses on cache invalidation strategies, multi-node and rolling deployments, migrations/backfills, data changes via SQL/JDBC/ETL, post-commit event coordination, optimistic locking, multi-tenant security, realistic testing, and incident runbooks.

> **Core principle:** Caches are not authoritative sources of data. Fast but wrong reads can be more dangerous than slow but accurate ones—especially for account balances, access permissions, prices, order statuses, or inventory.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Explain the differences between the **L1 persistence context**, **JPA L2 shared cache**, **Hibernate query cache**, **Spring Cache/Redis**, and **client/CDN caches**.
2. Identify which caches can go stale from a change made by SQL, JDBC, migrations, or another service.
3. Distinguish **evict**, **refresh**, **clear**, **invalidate**, **expire**, **namespace/version**, and **bypass cache**.
4. Use `EntityManager.refresh()`, `EntityManager.clear()`, and `EntityManagerFactory.getCache()` within their proper scopes.
5. Understand why `@Version` does not automatically invalidate caches when external SQL fails to update the version properly.
6. Formulate strategies for **data migrations, rolling deploys, batch imports, CDC pipelines, and emergency data fixes**.
7. Design **post-commit** invalidation and evaluate weaknesses of best-effort event-only mechanisms.
8. Enforce tenant/authorization boundaries in cache keys, evictions, and messages.
9. Handle races between readers/writers/invalidation and between old/new nodes during deployments.
10. Test caching with real databases, multiple EntityManagers, and multiple application instances, with observability and fallbacks.

## 2. Walkthrough Data Model

Suppose we have a multi-tenant sales system storing products, prices, and commercial statuses.

```java
package example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_product_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class Product {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private String displayName;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ProductStatus status;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected Product() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public BigDecimal getPrice() { return price; }
    public ProductStatus getStatus() { return status; }
    public Long getVersion() { return version; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        price = newPrice;
    }
}

enum ProductStatus {
    DRAFT, ACTIVE, DISCONTINUED
}
```

The application may use this entity across:

- Catalog page: reading `displayName`, `price`, `status`.
- Checkout: capturing price snapshots and verifying sellable status.
- Admin panel: updating prices via `@Transactional` services.
- External ERP: importing price sheets via JDBC/staging tables.
- Flyway migrations: renaming statuses or normalizing prices.

These write paths **do not inherently notify the same caching system**.

### 2.1. Has a Change Become "Visible" Yet?

For every read, distinguish:

1. Has the database transaction committed the change?
2. Does the read query hit **primary or a read replica**?
3. Is there a persistence context holding an already-loaded entity?
4. Is there a shared L2 cache holding old state?
5. Is there a Hibernate query results cache or framework/application cache holding old responses?
6. Does an HTTP/CDN/browser cache hold an old response?

Checking only one layer is insufficient to prove the entire system sees new data.

## 3. Diagram of Data and Cache Layers

```text
Browser / Mobile App
      |
      | HTTP cache / CDN / client state
      v
API Gateway / Application Node A, B, C
      |
      | @Cacheable / Redis / Caffeine
      v
Business Service
      |
      | EntityManager (L1 persistence context)
      v
JPA Provider / Hibernate
      |
      | L2 entity/collection cache
      | optional query-result cache
      v
JDBC Connection / Transaction
      |
      +----> Primary Database
      |
      +----> Read Replica (potential replication lag)

External writers:
  SQL migration / DBA
  JDBC batch / ERP
  ETL / CDC sink
  other service
          |
          v
       Database
          |
          ?    Cache invalidation does not happen automatically
          v    across all layers / all nodes
     Application caches
```

### 3.1. Classification Table

| Layer | Typical Scope | Refresh Mechanism | Key Traits to Remember |
|---|---|---|---|
| JPA L1 | Single `EntityManager` | `refresh`, `detach`, `clear`, close EM | Identity map is always present for managed entities; not toggleable like shared cache |
| JPA L2 | Shared within a persistence unit/EMF, depends on provider/cache config | `Cache.evict(...)`, `evictAll()`, provider API | Not synchronized by default with external writers |
| Hibernate query cache | Query results/IDs/scalars per provider | Provider-specific invalidation/region eviction | Outside the portable `jakarta.persistence.Cache` API |
| Spring Cache/Redis | Method results/read-model objects, potentially multi-node | `@CacheEvict`, key/version, TTL, explicit delete | Not cleared automatically when JPA L2 evicts |
| HTTP/CDN/browser | Responses by URL/headers/keys | `Cache-Control`, `ETag`, surrogate purge | Independent of the persistence context |
| Read replica | DB copy, not a Java cache | Replication catches up / route primary | Returns old data even if all JPA caches are cleared |

### 3.2. Do Not Confuse "L1 Cache" with Redis

L1 here is JPA's persistence context, guaranteeing consistent identity for the same persistent identity within one `EntityManager`. Redis is an independent store that may cache DTOs/method responses. Invalidation mechanisms for the two layers **are completely different**.

### 3.3. There Is No "Single Command to Clear Every Cache"

`em.clear()` does not clear Redis, query caches, or L2 entries. `emf.getCache().evictAll()` does not clear managed objects in open `EntityManager`s, nor does it automatically clear Hibernate query regions, Spring Cache, or CDNs. A runbook must list every tier capable of returning stale data.

## 4. L1 Persistence Context: Cache of a Single `EntityManager`

An `EntityManager` holds managed entity instances in its identity map.

```java
EntityManager em = emf.createEntityManager();
try {
    Product first = em.find(Product.class, 42L);
    Product second = em.find(Product.class, 42L);
    assertSame(first, second);
} finally {
    em.close();
}
```

The second `find` can return the exact same object without issuing SQL. If a DBA updates the DB row between the two `find` calls, the managed object **does not automatically update its fields**.

### 4.1. Stale State Scenario

```text
EntityManager A:
  find Product#42 -> price=100000

External SQL:
  UPDATE products SET price=120000 WHERE id=42;
  COMMIT;

EntityManager A:
  find Product#42 -> still same instance, price=100000
```

This is identity map behavior, not a provider bug.

### 4.2. `refresh()`

To reload state from the database:

```java
Product product = em.find(Product.class, 42L);
em.refresh(product);
BigDecimal refreshedPrice = product.getPrice();
```

`refresh` reloads persistent state for a managed entity. It must run within an appropriate context/lifecycle/transaction and DB isolation; **it does not bypass snapshot isolation**. If a transaction holds a `REPEATABLE READ` snapshot, `refresh` may still not observe commits from other transactions per DB semantics.

### 4.3. `refresh` Can Lose Unflushed Local Edits

```java
Product product = em.find(Product.class, 42L);
product.changePrice(new BigDecimal("150000"));
em.refresh(product); // Local pending change may be overwritten!
```

Never call `refresh` unconditionally mid-command while mutating an entity. Refresh only when discarding/syncing local state matches an explicit policy.

### 4.4. `clear()`

```java
em.clear();
Product reloaded = em.find(Product.class, 42L);
```

`clear` detaches **all** managed entities in the current EM. The next `find` bypasses the old identity map, yet **may still read from the L2 cache** if shared caching allows it.

### 4.5. `clear` Is Not a "Safe Discard"

If the EM holds unflushed pending entity changes, `clear` drops unsynchronized changes. Do not call it inside an active transaction merely to "clear cache" without considering its impact on the unit of work. Use a new transaction boundary or flush prior to clearing **only if business commit semantics allow**.

### 4.6. `detach(entity)`

`em.detach(product)` detaches only a specific entity from the context. When refreshing a single entity without detaching the entire context, consider `refresh` or detaching and reloading; mind `DETACH` cascades, pending changes, and L2 cache.

### 4.7. Long-Lived `EntityManager`s Increase Stale Risk

Extended persistence contexts or manually holding an `EntityManager` across multiple tasks keeps cached state alive longer. With request-per-transaction setups, EMs are shorter-lived, though stale reads can still happen **within the same request/transaction** if external writes occur between reads.

### 4.8. Spring `@PersistenceContext` Proxy

A Spring-managed injected `EntityManager` is typically a proxy bound to the current transaction/context; calling `clear` on the proxy can affect all managed entities in the current transaction. Do not assume it clears only one repository method or one `Product`.

## 5. JPA Shared Second-Level Cache

The shared L2 cache helps multiple `EntityManager`s reduce database reads for eligible entity data. It is a **configurable/provider-dependent feature**; do not assume every JPA app enables it.

### 5.1. Shared Cache Modes

Jakarta Persistence defines `SharedCacheMode` with standard values:

| Mode | Meaning |
|---|---|
| `ALL` | Cache all entity types per policy |
| `NONE` | Disable shared entity cache |
| `ENABLE_SELECTIVE` | Cache only entity types marked cacheable |
| `DISABLE_SELECTIVE` | Cache by default except types marked disabled |
| `UNSPECIFIED` | Provider decides |

Exact details and actual support depend on the provider. `@Cacheable(true)`/`@Cacheable(false)` annotations interact with the configured mode.

### 5.2. Configuration Example

```xml
<persistence-unit name="catalogPU">
    <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
    <!-- classes and provider properties -->
</persistence-unit>
```

```java
@Entity
@Cacheable(true)
public class ProductCategory {
    // Low-churn reference data.
}
```

In Hibernate, enabling L2 caching also requires an appropriate cache region factory/provider and specific settings. Having `@Cacheable(true)` alone does not guarantee nodes have a shared clustered cache.

### 5.3. L2 Cache Scope Is Not Inherently Cluster-Wide

One node may hold cache in local RAM while another holds its own separate cache. Achieving cluster coherence requires a cache provider/config supporting invalidation/replication or an event/broadcast mechanism. Calling `EntityManagerFactory.getCache()` on node A does not automatically evict node B's L2 cache.

### 5.4. Distinguishing Entity Cache from Collection Cache

Caching `Product` state does not automatically cache `@OneToMany` associations. Hibernate has separate collection cache regions depending on mapping/config. When external SQL inserts a child row, inspect **collection memberships/query results**, not only entity data.

### 5.5. Cache Low-Churn Data

Country lists, product categories, or immutable metadata suit caching far better than account balances, inventory, or access permissions requiring strong freshness. Decide based on business staleness tolerance, not query frequency alone.

### 5.6. Portable Eviction Form

```java
Cache cache = emf.getCache();
cache.evict(Product.class, 42L);
```

`evict` requests removing **one entity instance** by primary key from the JPA shared cache. Verify that the physical cache backend/provider honors the command, and remember it does not clear L1 in active EMs.

## 6. Standard `jakarta.persistence.Cache` Operations

Jakarta Persistence exposes the `Cache` interface via `EntityManagerFactory.getCache()`.

```java
import jakarta.persistence.Cache;
import jakarta.persistence.EntityManagerFactory;

public class CatalogCacheAdmin {

    private final EntityManagerFactory emf;

    public CatalogCacheAdmin(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void evictOneProduct(Long productId) {
        emf.getCache().evict(Product.class, productId);
    }

    public void evictAllProducts() {
        emf.getCache().evict(Product.class);
    }

    public void evictAllEntities() {
        emf.getCache().evictAll();
    }

    public boolean mightContainProduct(Long id) {
        return emf.getCache().contains(Product.class, id);
    }
}
```

### 6.1. `evict(Class, primaryKey)`

Suited when an external script or service modified specifically `Product#42` and the ID is known. Narrow scope reduces post-invalidation misses. Still, if child collections or query results changed, evicting only the `Product` entity may fall short.

### 6.2. `evict(Class)`

Evicts shared-cache instances of one entity type. Useful when a data migration updates thousands of rows and enumerating IDs reliably is impractical. Trade-off: it can trigger a storm of DB cache misses; plan for traffic and warmup where appropriate.

### 6.3. `evictAll()`

Clears shared cache data for the corresponding persistence unit. This is a **heavy-handed measure**, typically used in global deployment runbooks when affected regions cannot be pinpointed. It does not automatically invalidate application DTO caches, query regions, L1 contexts, replicas, or other EMFs/nodes if caches are unshared/uncoordinated.

### 6.4. `contains(Class, id)` Is Not a Data Freshness Check

`contains` reports whether the cache provider holds an entry per API semantics, yet:

- Presence does not mean the entry is **fresh**.
- Absence does not guarantee reads hit the primary DB (could hit L1/query cache/replica).
- It is not a tool to validate data consistency between node A and node B.

### 6.5. `evict` Is Not a Database Transaction

Cache eviction commands do not normally participate in the same atomic transaction as an SQL `UPDATE` by default. Between DB commit and cache invalidation, reads may observe stale data. Later sections address this trade-off.

### 6.6. Evict the Right Persistence Unit

Applications with multiple `EntityManagerFactory` instances for separate datasources/persistence units must invoke the right factory. Evicting in the catalog PU does not refresh the billing PU's cache when they are distinct caches.

## 7. Per-Operation Cache Retrieve/Store Modes

Standard JPA provides cache modes to instruct the provider how to interact with the shared cache.

### 7.1. `CacheRetrieveMode.BYPASS`

```java
Product product = em.find(
    Product.class,
    42L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
```

The intent is to **bypass L2 cache** on retrieval. However, if `Product#42` is already managed in **the same EM's** L1 context, `find` may still return that managed instance. For a fresh DB read, use a new EM or handle `refresh`/detach/clear appropriately, while accounting for isolation.

### 7.2. `CacheStoreMode.BYPASS`

```java
Product product = em.find(
    Product.class,
    42L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS
    )
);
```

The goal is avoiding both reading from and populating/updating the shared L2 cache for that operation per JPA cache-mode contract; verify exact provider behavior/support on your real stack.

### 7.3. `CacheStoreMode.REFRESH`

`CacheStoreMode.REFRESH` requests refreshing shared cache state for results per JPA contract, yet does not replace database isolation semantics and does not invalidate related query/application caches automatically. Use only after verifying your current provider.

### 7.4. Do Not Use Bypass as a "Global Cure"

An ultra-sensitive endpoint may require reading from primary, bypassing L2, and running in an appropriate transaction. Turning bypass on for every query destroys caching benefits, spikes DB load, and still fails to fix L1 stale state elsewhere.

### 7.5. Strong-Consistency Reads

For permission/inventory/balance checks, prefer querying primary directly with appropriate transactions/locking/optimistic protocols rather than relying on an eventually consistent cache. **Bypassing cache does not lock rows** and does not stop another writer from updating right after the read.

## 8. Hibernate Cache Regions and Query Cache

Hibernate is a popular JPA provider adding proprietary cache APIs and concepts. Never treat all Hibernate APIs as portable Jakarta Persistence.

### 8.1. Entity Cache Regions

An entity type can reside in a region with a concurrency strategy such as read-only, read-write, or nonstrict-read-write depending on provider/cache config. Pick strategies based on data mutability and consistency requirements.

A mutable entity with external writers warrants extreme caution before enabling L2 caching: Hibernate tracks changes **flowing through Hibernate**, whereas external SQL writers do not notify the cache.

### 8.2. Collection Regions

Suppose `Category.products` uses collection caching. An SQL import adds `Product#99` to a category:

```sql
INSERT INTO products (id, category_id, ...)
VALUES (99, 5, ...);
```

Even if `Product#99` is evicted, `Category#5`'s collection cache may still hold the old membership list. Invalidate the relevant region/collection using Hibernate APIs/configuration, or disable collection caching for externally modified data.

### 8.3. Query Cache Caches **Query Results**

Example query:

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.tenantId = :tenant " +
        "and p.status = :active",
        Product.class)
    .setParameter("tenant", tenantId)
    .setParameter("active", ProductStatus.ACTIVE)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

HQL/JPQL query caching in Hibernate is not enabled merely by having an L2 cache; it requires provider configuration and explicit opt-in. Cached query results may store identifiers/scalars and rely on invalidation timestamps/query spaces depending on Hibernate version/query type. **Evicting `Product#42` does not automatically purge all cached query results referencing `Product#42`.**

### 8.4. External Changes Cause "Unknown Changes"

Hibernate knows affected query spaces/tables when it executes DML itself and invalidation is configured. Out-of-process SQL or external JDBC connections do not emit those signals into Hibernate. The query cache may keep returning stale ID lists or aggregates until invalidated or expired.

### 8.5. Native SQL and Synchronized Query Spaces

In Hibernate, certain native queries support APIs to declare synchronized query spaces/entities to coordinate flushing/query invalidation when executed **via Hibernate**. Support varies by version/query API. It **does not** turn an SQL script run from a DBA tool into an event Hibernate detects automatically.

### 8.6. Evicting Hibernate-Specific Regions

Depending on Hibernate version, `SessionFactory.getCache()` offers methods for entity/collection/query regions such as `evictEntityData`, `evictCollectionData`, and `evictQueryRegions`. Conceptual example:

```java
SessionFactory sf =
    emf.unwrap(SessionFactory.class);

sf.getCache().evictEntityData(Product.class);
sf.getCache().evictQueryRegions();
```

**Verify exact method names, signatures, and versions** on your Hibernate release, especially for collection region management. This API is provider-specific and does not replace `EntityManagerFactory.getCache()` in portable code.

### 8.7. Never Randomly Delete Query Cache Timestamps

In some Hibernate setups, update timestamps for query spaces are how stale result sets are detected. Clearing partial regions out of order or retaining query results longer than invalidation metadata can cause incoherence. Use provider-supported eviction/region lifecycles rather than mutating raw backend keys whose internal layout you do not control.

### 8.8. Query Cache for Aggregate Reports

A `select count(p)` or `sum(...)` query may cache scalar results. External `INSERT`/`UPDATE`/`DELETE` statements can make aggregates **wrong** even without any specific entity cache entry to evict. Invalidate **result sets / report caches** by query dependencies, or use appropriate TTLs/refreshes/read models.

## 9. Spring Cache, Caffeine, and Redis Are a Separate Layer

A service might have:

```java
@Cacheable(
    cacheNames = "productDetails",
    key = "#tenantId + ':' + #productId"
)
public ProductView getProduct(
        String tenantId, Long productId) {
    Product product = repository
        .findByIdAndTenantId(productId, tenantId)
        .orElseThrow();
    return ProductView.from(product);
}
```

If Redis/Caffeine still holds `ProductView(price=100000)`, calling `emf.getCache().evict(Product.class, 42L)` **does not remove that `ProductView`**.

### 9.1. Cache Keys Are Part of Data Security

Example keys:

```text
productDetails:TENANT_A:42
productDetails:TENANT_B:42
```

Omitting the tenant when IDs are only tenant-unique can leak Tenant A's data to Tenant B. For per-user permissions, keys or cache boundaries may also need permission scopes/roles/versions, or sensitive responses should not be cached at all.

### 9.2. `@CacheEvict`

```java
@CacheEvict(
    cacheNames = "productDetails",
    key = "#tenantId + ':' + #productId"
)
public void invalidateProductView(
        String tenantId, Long productId) {
    // Cache advice performs eviction.
}
```

Note that Spring Cache annotations normally apply via proxies; self-invocation can bypass advice. Verify the active cache manager and Redis/Caffeine scope.

### 9.3. TTL Is Not Strong Consistency

A 5-minute TTL bounds staleness **if cache and backend work as expected**, yet never guarantees users reading right after a commit see the new state. For permission changes, checkout prices, or lock states, 5 minutes of staleness may be unacceptable.

### 9.4. Per-Node Caffeine Differs from Shared Redis

Evicting a key from local cache on node A does not clear node B. Redis as a shared store simplifies cross-node eviction, yet near-caches/local caches, replica lag, and repopulation races can still occur. Verify your real topology.

### 9.5. TTL Stampedes

Evicting massive key sets right after deployment can send thousands of simultaneous requests to the DB. Use staggered TTLs, request coalescing/single-flight, bounded warmups, and traffic throttling. Never sacrifice correctness just to keep cache hit rates high.

### 9.6. HTML/API/Gateway Caches

Even when the service returns fresh DTOs, CDNs/browsers may hold stale `ETag`/`Cache-Control` responses. That requires HTTP cache policies plus surrogate key purges or versioned URLs for corresponding content—outside `jakarta.persistence.Cache`.

## 10. Write Paths Outside the Application

| Change Source | Example | Caches Potentially Unaware |
|---|---|---|
| DBA running SQL | UPDATE `Product.price` | L1/L2/query/application/CDN |
| Flyway/Liquibase data migration | Backfill status, alter enum values | Caches holding old state/serialized schemas |
| JDBC batch job | Update 500,000 stock rows | L2/query/DTO caches |
| Stored procedure | Update discounts, statuses | Regions not fully tracked by ORM |
| Another microservice sharing DB | Prices from ERP service | Current service's caches |
| ETL/CDC sink | Apply transformed data | Cache consumers missing invalidation |
| Manual repair | Fix broken record | Caches + audit/reconciliation |
| Bulk JPQL `UPDATE`/`DELETE` | `executeUpdate` | L1 and potentially other cache layers |
| Native SQL via JPA | Arbitrary `UPDATE` | Depends on provider synchronization/regions |
| DB trigger | Auto-update related fields | Cache entries for affected rows/tables |
| Backup restore | Replace entire dataset | Entire cache namespace may be invalid |

### 10.1. "Not Going Through JPA" Is a Red Flag Requiring Review

Not every external change demands flushing all caches. However, **any writer not participating in the invalidation protocol** can break the assumption that caches reflect the latest DB state.

### 10.2. Bulk JPQL Is Not Ordinary Entity Updating

Example:

```java
int changed = em.createQuery(
    "update Product p " +
    "set p.status = :inactive " +
    "where p.tenantId = :tenant " +
    "and p.status = :active")
  .setParameter("inactive", ProductStatus.DISCONTINUED)
  .setParameter("active", ProductStatus.ACTIVE)
  .setParameter("tenant", tenantId)
  .executeUpdate();
```

Bulk DML bypasses per-entity dirty checking/lifecycle callbacks, leaving L1 managed entities stale. Providers may invalidate certain shared regions when running bulk operations themselves, yet never automatically update Spring Cache/Redis/CDN caches. Do not rely on unverified behavior.

### 10.3. DB Triggers Creating Data Outside ORM Expectations

Updating `Price` may fire a trigger writing `price_history` or modifying `price_effective_at`. Even if `Product#42` is evicted, related reports/collection caches must also be reviewed. Map dependencies from **source tables → cache keys/regions**.

## 11. Why `@Version` Does Not Automatically Solve Stale Caches

`@Version` provides **optimistic concurrency** for writes adhering to the JPA/provider protocol. It is not a pub/sub invalidation mechanism across nodes.

### 11.1. External SQL Does Not Increment Version

```sql
UPDATE products
SET price = 120000
WHERE id = 42;
```

Suppose DB `version=7` beforehand. Afterward, version stays 7 unless a trigger or explicit update increments it. Another EM holding `version=7` can issue a new write whose version predicate still matches and overwrite fields from stale state depending on mapping/provider SQL.

### 11.2. External Writers Incrementing Version

With a numeric version and a guarded update:

```sql
UPDATE products
SET price = 120000,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42
  AND tenant_id = 'TENANT_A';
```

This helps **stale managed writers** detect version mismatches when updating the same entity. Still, an L2 cache storing `price=100000`/`version=7` can continue serving readers without cache invalidation/coherence; `@Version` does not query the DB on every cache hit to verify versions.

### 11.3. DB Triggers Protecting Versions Must Match Mappings

Triggers can bump versions for non-JPA writers, but they must coordinate with Hibernate/JPA version increments to prevent double increments, version-result mismatches, and spurious optimistic conflicts. Never apply triggers blindly when the app also increments versions.

### 11.4. Business Data Freshness and Concurrency Guards Are Separate Concerns

- **Version checks**: prevent writing stale state under contention.
- **Cache invalidation**: keep reads from seeing old data.
- **Authorization**: verify caller permissions to modify prices/statuses.
- **DB constraints**: enforce valid state.

One mechanism does not replace the other three.

### 11.5. External Writers Must Participate in the Protocol

Document a **data modification contract** for every source:

```text
Modify source rows using approved SQL/transaction
Validate tenant/scope/constraints
Maintain version/audit protocol if required
Commit
Publish durable invalidation/change event
Evict related caches
Verify freshness/functional result
```

For systems demanding strong consistency, an eventually consistent event may still fall short; later sections present stricter options.

## 12. When to Invalidate: Before, During, or After Commit?

Suppose the app uses Redis key `productDetails:TENANT_A:42` and updates a price:

```text
BEGIN;
UPDATE products SET price = 120000 WHERE id = 42;
COMMIT;
DELETE cache key;
```

Even this ordered sequence has a **stale window** after `COMMIT` before `DELETE`. Running `DELETE` before `COMMIT` introduces a different race.

### 12.1. Evicting Before Commit

```text
Writer W: DELETE cache(key)
Reader R: cache miss
Reader R: SELECT DB -> old price=100000 (W not yet committed)
Reader R: populate cache(old)
Writer W: COMMIT new price=120000

=> Cache holds old price.
```

**Evicting before commit is not always safe** because another reader can repopulate old data before the transaction commits.

### 12.2. Evicting After Commit

```text
Writer W: COMMIT new price
Reader R: cache hit old price for a few milliseconds
Writer W: DELETE cache(key)
Next reader: miss -> DB new price
```

Post-commit aligns better with eventual consistency, though a brief lag remains plus a race if an in-flight reader running an old DB query populates the cache **after eviction**.

### 12.3. Invalidation After Rollback

If an SQL `UPDATE` rolls back yet the cache is evicted, subsequent reads hitting the DB remain accurate, though unnecessary misses occur and may trigger cache stampedes. For broader side effects (query region purges, materialized summary refreshes), rollback timing can cause confusing behavior. Define an explicit policy.

### 12.4. Simple Protocols Do Not Mean Linearizability

Never claim:

> "We have `@TransactionalEventListener(AFTER_COMMIT)` so every read after commit sees fresh data."

The listener runs after commit, yet other nodes see delivery latency; readers may hold L1 state or stale query results; and replicas may still lag.

### 12.5. Choosing a Consistency Contract

| Requirement | Example | Approach |
|---|---|---|
| Eventual, stale up to 1 min | Catalog preview | TTL + after-commit invalidation, monitoring |
| Read-your-writes | Admin edits price then refreshes immediately | Bypass/refresh/primary read and version-aware response for that user |
| Strict checkout price | Billing must match confirmed price | Transaction/snapshot/revalidation, locked price per order policy, never trust DTO cache |
| Strong permission revocation | Revoking access | Never rely on cache TTL alone; check authoritative permission/version or fenced sync invalidation |
| Auditable billing | Ledger reports | Committed immutable source/snapshots, query/database consistency |

Key point: "Refreshing cache" and "guaranteeing correctness at a point in time" are distinct problems. Choose approaches based on SLOs and consistency requirements.

## 13. Spring Post-Commit Event Listeners

A simple pattern for **in-app updates**:

```java
public record ProductChanged(
    String tenantId,
    Long productId
) {}
```

Service:

```java
@Service
public class ProductCommandService {

    private final ProductRepository products;
    private final ApplicationEventPublisher events;

    @Transactional
    public void changePrice(
            String tenantId,
            Long id,
            BigDecimal newPrice) {

        Product product = products
            .findByIdAndTenantId(id, tenantId)
            .orElseThrow();

        product.changePrice(newPrice);

        events.publishEvent(
            new ProductChanged(
                tenantId, product.getId()));
    }
}
```

Listener:

```java
@Component
public class ProductCacheListener {

    private final CacheManager cacheManager;

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductChanged event) {
        org.springframework.cache.Cache cache =
            cacheManager.getCache("productDetails");
        if (cache != null) {
            String key =
                event.tenantId() + ":" + event.productId();
            cache.evict(key);
        }
    }
}
```

### 13.1. Illustrative Pattern, Not a Complete Production Solution

Here the event carries only the entity ID for simple eviction. If version is part of the cache consistency protocol, obtain the **accurately committed version** (or write an outbox record with the resolved version), rather than sending a placeholder version before flush.

### 13.2. Why `AFTER_COMMIT`?

The listener evicts only once the transaction is marked committed, avoiding invalidation on rolled-back updates. Still, never assume in-process listener delivery is durable.

### 13.3. Process Crash Between Commit and Listener

```text
DB commit successful
JVM process crashes
AFTER_COMMIT listener did not evict Redis
```

The cache stays stale until TTL or manual purge. In-process events are convenient yet **do not replace a durable change feed/outbox** when consistency requirements are high.

### 13.4. Listener Failure Does Not Roll Back a Committed Transaction

If Redis eviction fails after DB commit, rolling back the DB is **no longer possible** merely because an after-commit action failed. Use retries/alerts/repair flows. Never report "update rolled back" to users when the data actually committed.

### 13.5. Node-Local Caches

`@TransactionalEventListener` runs in the current process. If node B keeps its own Caffeine local cache, it is not evicted without broadcast/durable events or a shared cache topology.

### 13.6. Event Versions and Transaction Timing

If events need the new version, one approach is flushing so the provider assigns the new numeric version before writing a durable outbox record, bearing in mind flush can still fail on constraints before commit. Design write models/outbox schemas accurately instead of assuming setters bumped versions.

## 14. Transactional Outbox: More Durable Invalidation

An integration pattern writes an outbox row **within the same database transaction** as the business data change, and a relay worker emits the event post-commit.

### 14.1. Illustrative Schema

```sql
CREATE TABLE cache_invalidation_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    change_type VARCHAR(80) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL
);
```

If identifiers are not `BIGINT`, use the matching type. `aggregate_type`/`change_type` need versioned vocabularies; systems may use JSON payloads with versions and event trace IDs.

### 14.2. Inside One Transaction

```text
BEGIN
  update Product#42 price
  insert cache_invalidation_outbox(
      eventId, productId=42, tenant=A)
COMMIT
```

If the transaction rolls back, both the `Product` update and the outbox row roll back. If commit succeeds and the process crashes, the outbox row **persists** for the relay to process afterward.

### 14.3. Relay

```text
outbox polling / CDC
    |
    v
publish ProductChanged event
    |
    v
subscribers by application/cache domain
    |
    v
evict Product entity/query/DTO regions or keys
    |
    v
record delivery / ack / retry
```

### 14.4. At-Least-Once Delivery

Outbox relays can publish an event more than once (e.g., crashing after publishing before marking published). Eviction is generally idempotent when deleting the same key repeatedly, yet if events **rebuild/prewarm** caches or bump counters, design idempotency and ordering carefully.

### 14.5. Event Ordering

```text
Product#42 version 7 -> version 8
Product#42 version 8 -> version 9
```

If a subscriber receives version 9 before version 8, naive "write payload to cache" logic can overwrite newer state with older state. Prefer **invalidation over payload writes**, or compare-and-set using monotonic versions/source commit sequences. Event versions must carry consistent, trustworthy meaning.

### 14.6. Lost Messages and Replay

Outboxes enable recovery from relay downtime given proper retention/ack protocols. Monitor event age, retry counts, dead-letter queues, and worst-case lag between DB commit and cache invalidation. Maintain replay runbooks by sequence/event ID.

### 14.7. Outboxes Do Not Automatically Eliminate the Stale Window

Relays can lag by seconds; during that gap, old cache entries persist. If requirements demand "after commit, every node sees fresh state immediately," use stricter protocols or bypass caches on sensitive operations. An outbox is a **durability/propagation mechanism**, not a distributed transaction with the cache.

### 14.8. External Writers Must Write Outbox Rows or Have CDC Coverage

An external SQL script running `UPDATE products` without inserting into the outbox or having CDC coverage leaves the relay unaware of the change. Migration/ETL conventions must emit appropriate events or trigger invalidation per runbook.

## 15. CDC: Detecting Database Changes Outside JPA

Change Data Capture extracts committed changes from database logs (e.g., PostgreSQL WAL logical decoding or equivalents) and emits events to subscribers.

### 15.1. When CDC Is Useful

- ERPs or legacy services writing to the same database.
- DBAs repairing data directly.
- Batch imports/ETLs bypassing application APIs.
- Multiple services synchronizing read models/caches.
- Rebuilding state from committed row changes.

### 15.2. Does CDC Understand All Business Meaning?

A row update `price=120000` signals a `Price` change, yet does not inherently know:

- The caller's tenant permissions.
- Whether product listing pages, price filters, or recommendations need invalidation.
- Whether the search index must recompute.
- Whether a domain event like `PriceApproved` occurred.

CDC is a **source of data-change signals**; dependency mapping and invalidation decisions belong to the system.

### 15.3. CDC Lag

Keep in mind:

```text
DB commit at T0
CDC reads log at T0+500ms
Kafka/event bus delivers at T0+1s
Subscriber invalidates at T0+2s
```

During those 2 seconds, cached reads can be stale. Define freshness budgets and monitor end-to-end lag.

### 15.4. Ordering and Duplicate Events

Partition/group consumers by entity key when ordering matters. Pipelines often exhibit at-least-once delivery, replays, or reordering; eviction is easier to handle safely than cache-put payloads, yet concurrent fills still require versioning/fencing.

### 15.5. CDC and Large Migrations

A backfill updating 50 million rows can emit 50 million CDC events, overwhelming cache invalidation workers. Opt for region/namespace invalidation at the migration level, CDC throttling, or bulk snapshot strategies; preserve continuity/offsets without silently dropping critical change events.

### 15.6. Do Not Confuse CDC with Database Backups

CDC does not replace backups, PITR/reconciliation, and idempotent recovery. A cached read model can be rebuilt from the primary source if changelogs are complete and consistency policies permit.

## 16. Read-Miss vs. Invalidate Race: Stale Repopulation

Even when eviction occurs **after commit**, a long-running reader query can repopulate the cache with old data after eviction.

### 16.1. Timeline

```text
T1 Reader R: cache miss
T2 Reader R: SELECT old Product.price=100000
              (transaction/snapshot started before write)
T3 Writer W: COMMIT price=120000
T4 Writer W: EVICT cache key
T5 Reader R: PUT price=100000 into cache
T6 Reader S: cache hit price=100000
```

**Delete-after-commit does not eliminate every race** when cache-aside populators lack coordination.

### 16.2. Versioned Cache Keys (Generation/Epoch)

One way to reduce races is generation-based namespacing:

```text
catalog:v12:TENANT_A:42
catalog:v13:TENANT_A:42
```

After cutover, readers use `v13`; an old reader populating `v12` cannot pollute `v13`. Ensure consumers read only the new generation post-switch and old nodes no longer serve requests on the old namespace when correctness demands it.

### 16.3. Version-Aware Cache Writes

If cache entries carry `sourceVersion`, atomic compare-and-set can help:

```text
put(newEntry) only when
    newEntry.version >= cachedEntry.version
```

This requires backend atomicity. Still, with **external writes failing to increment versions**, comparing versions misses stale data. All writers must uphold the versioning protocol.

### 16.4. Invalidating with Generation Tokens

A key carries a generation counter:

```text
generation(TENANT_A:42) = 20
reader captures generation 20
writer commits then increments generation to 21
reader finishes old DB query
reader sees generation != 20 -> discards old fill
```

This is a fencing model; real implementations must ensure generation and cache value reads/writes are atomic or properly guarded/rechecked, otherwise races remain between checking generation and writing.

### 16.5. Cache-Aside Does Not Provide Strict Consistency

For checkout prices or recently revoked permissions, use primary-DB transactions, locks, or version checks rather than forcing application caches into linearizable stores. Never use stale caches as authoritative decision sources.

### 16.6. When Using TTLs, Document Their Limits

TTLs bound age since the last cache fill per policy; they cannot guarantee **every read after a DB commit** is fresh immediately. If an entry is repopulated with stale data after eviction, it can survive for an entire TTL period.

## 17. Cache Keys and Invalidation Dependency Graphs

One `Product` can appear across many cache keys:

```text
productDetails:tenantA:42
productList:tenantA:ACTIVE:page1
productList:tenantA:ACTIVE:page2
productsByCategory:tenantA:5
productSearch:tenantA:keyword=sua
productPriceAggregate:tenantA
promotionEligibleProducts:tenantA
```

Changing `price` can affect:

- Product detail cache.
- Price-sorted list pages.
- Price-filtered search/filter results.
- Discount eligibility.
- Promotion aggregates.
- Report totals.

### 17.1. Evicting One Entity Is Not Enough

`emf.getCache().evict(Product.class, 42L)` targets only the shared entity cache. If `productList` is a Spring Cache/Redis serialized DTO list, the list retains the old price. If queries filter by price, an item might need to appear in or disappear from cached result sets.

### 17.2. Building a Dependency Map

| Source Table/Field | L2 Entity | Collection | Query Regions | Application Cache |
|---|---|---|---|---|
| `products.price` | `Product#id` | Possibly category/product lists if embedding projections | Price/filter/sort queries | Details, search, reports |
| `products.status` | `Product#id` | Category active memberships | Active product queries | Menus, listings |
| `products.category_id` | `Product#id` | Old and new category collections | Category queries | Category pages |
| `inventory.quantity` | `Inventory#id` | Usually not | Availability queries | Stock badges |
| `user_roles` links | User/Role per mapping | `User.roles` membership | Permission lookup queries | Authorization cache |

### 17.3. Granularity

- **ID eviction** when exact IDs and dependent keys are known.
- **Region/type eviction** when changing huge sets or hard-to-enumerate dependencies.
- **Namespace version bump** when a release alters data interpretation/cache schemas.
- **Disable/bypass** when correctness cannot be guaranteed during maintenance windows.

### 17.4. Never Use Wildcard Key Scans Carelessly

Redis `KEYS prefix*` on large datasets can block or overload the store. Prefer keyed indexes/set memberships, controlled `SCAN`, generation prefixes, or direct cache region operations; verify backend/version semantics. Use TTLs to clean up old generations per retention plans.

### 17.5. Caching Paginated/Sorted Lists

Evicting only `page=1` fails when price/status changes shift sort order or membership; an item may move from page 2 to page 1. List results with wide invalidation dependencies usually suit short TTLs, catalog-generation keys, or explicit summaries/read models.

## 18. Multi-Instance Deployments: Local vs. Distributed Caches

A system with three pods:

```text
Pod A: L2 local Product#42 price=100000
Pod B: L2 local Product#42 price=100000
Pod C: L2 local Product#42 price=100000

DB: Product#42 price=120000 after migration
```

Calling `evict` on pod A applies only within pod A's cache scope. If B/C keep independent local caches, users routed to B/C still see the old price.

### 18.1. Inspect Topology

Ask:

1. Does caching use shared Redis/Infinispan/Hazelcast or local Ehcache/Caffeine?
2. Does L2 have a clustering/invalidation protocol, or does each JVM keep private regions?
3. Do query result caches share the same backing store?
4. Do Spring Cache and Hibernate L2 use **the same Redis cluster** or two distinct logical caches?
5. Are there per-pod near-caches?
6. Are old pods, scheduled jobs, or background consumers sharing the same cache space?

### 18.2. Broadcast Invalidation

A pattern:

```text
Change committed -> event bus
                  -> Pod A evicts relevant L2 / local cache
                  -> Pod B evicts relevant L2 / local cache
                  -> Pod C evicts relevant L2 / local cache
                  -> Redis delete/epoch bump if applicable
```

If an event goes to "only one subscriber in a consumer group," **not all pods** receive it. Design broadcast semantics or shared central generations/expirations affecting all readers.

### 18.3. A Node Temporarily Offline

Node B missed events while restarting. Upon returning, it may serve stale local caches if restarts do not clear state or caches are persisted to disk. Use offset/epoch replay, TTL/namespace versioning, or startup validation before serving traffic.

### 18.4. Do Not Rely on Ephemeral Process Lifecycles for Persistent Caches

Restarting a JVM clears L1/in-memory local caches, yet **does not** clear Redis/distributed stores or persisted cache files. "Restart the app to clear the cache" holds true only for specific layers/topologies.

### 18.5. Instance Identity and Rolling Deployments

During rolling pod updates, some pods run the old release while others run the new release. If they share a cache namespace while serialization or entity shapes changed, both may read/write incompatible cache entries. Plan this explicitly in the following sections.

## 19. Rolling Deployments: When Old and New Versions Coexist

A rolling deployment:

```text
Time T0: Nodes A/B/C all run release v1.
Time T1: Node A runs release v2; B/C remain v1.
Time T2: Node B runs v2; C remains v1.
Time T3: Node C runs v2.
```

During transition, both v1 and v2 read/write the shared DB and caches concurrently.

### 19.1. Changing Java Entity Shapes

Suppose v1 caches `ProductView`:

```json
{
  "id": 42,
  "price": 100000,
  "status": "ACTIVE"
}
```

v2 adds fields:

```json
{
  "id": 42,
  "price": 100000,
  "currency": "VND",
  "availability": "IN_STOCK",
  "status": "ACTIVE"
}
```

If v2 deserializes v1 Redis data into the new DTO without a backward-compatible schema, it may lack currency/availability, fail deserialization, or inject wrong defaults. Conversely, v1 reading a v2 payload may fail on unknown fields.

### 19.2. Cache Schema Versioning

One approach:

```text
catalog:productView:schema-v1:TENANT_A:42
catalog:productView:schema-v2:TENANT_A:42
```

Releases with differing cache representations do not share keys. This reduces serialization incompatibility, though **invalidation/freshness must still cover both namespaces** during coexistence.

### 19.3. Cache Schema Version Differs from Source-Data Version

- **Schema version**: format of the cached value.
- **Data version**: committed version of a `Product` row.
- **Release version**: application build/deployment artifact.
- **Generation/epoch**: namespace currently active for readers.

Never reuse one generic `v2` label across all of them without knowing what it represents.

### 19.4. Old Nodes Can Repopulate Old Caches

Evicting while v1 nodes remain live allows them to re-populate old-format keys or stale snapshots. After eviction, ensure either:

- Old readers receive no traffic when migration requires cutover.
- Or old/new reader protocols are compatible and invalidation hits both versions.
- Or each release uses its own namespace with a draining plan.

### 19.5. Blue-Green Deployments

Blue-green separates traffic between two fleets, yet sharing one DB and cache does not automatically guarantee data consistency. Review cache namespaces, data migrations, in-flight requests, and rollback behavior before switching traffic.

### 19.6. Traffic Draining

When a release changes cache semantics, a viable sequence is:

```text
Deploy compatible new version
Warm/test new cache generation if safe
Quiesce or drain old writers/readers when required
Finish data migration and commit
Invalidate/switch generation with coordination
Route traffic to compatible readers
Observe and retire old generation
```

This is a reference sequence; exact ordering depends on whether old versions can read/write both old and new schemas during the overlap window.

## 20. Expand–Migrate–Contract and Cache Compatibility

Safe deployments typically split schema changes into phases:

1. **Expand:** add schema structures while old code continues running.
2. **Migrate/backfill:** convert or populate new data.
3. **Switch reads/writes:** application begins using the new representation once data is ready.
4. **Contract:** drop legacy schema only once no old code depends on it.

Caches must follow these same phases.

### 20.1. Example: Splitting `price` into `base_price` + `currency_code`

Old schema:

```text
products.price
```

New schema:

```text
products.base_price
products.currency_code
```

Dropping `price` immediately and deploying v2 before v1 nodes stop breaks v1. Switching cache keys before DB backfill finishes causes v2 to cache nulls or wrong values.

### 20.2. Expand

Migration creates new nullable/compatible columns while keeping `price`. New code can dual-read or fall back per strategy. Avoid silently turning an old cached value missing currency into `"0 VND"` without justification.

### 20.3. Backfill

SQL scripts populate `base_price`/`currency_code` via domain mappings. If v2 caches values mid-backfill, mixed snapshots may be stored; choose generation cutovers, maintenance read modes, or validated dual-read logic.

### 20.4. Switch

Once new data is complete and new code is deployed, route reads to the new fields. Invalidate affected entity/query/application cache entries or activate a new generation populated from committed new state.

### 20.5. Contract

After verifying no old nodes/consumers remain, remove the old column and old cache namespace per retention policy. Never drop old data/caches before confirming rollback plans.

### 20.6. Crucial Question

If rolling back code from v2 to v1 after DB/data changes, can v1 still interpret the new representation/database? A cache flush cannot fix schema incompatibility or lost data. Rollback must be designed into the migration itself.

## 21. Data Migrations Modifying Large Row Sets

A migration may update 200,000 products:

```sql
UPDATE products
SET status = 'DISCONTINUED'
WHERE status = 'LEGACY';
```

After commit, every cached `Product` entry carrying the old status is potentially stale.

### 21.1. Count and Confirm Scope Before Mutating

```sql
SELECT COUNT(*)
FROM products
WHERE status = 'LEGACY';
```

Record tenant filters/cutoffs/affected IDs, preview counts, and prepare rollback/recovery plans. These safeguard source data; cache invalidation is only one step post-migration.

### 21.2. Small Row Counts

Capture affected IDs in a safe migration log, then:

```java
for (Long id : changedIds) {
    emf.getCache().evict(Product.class, id);
}
```

Simultaneously invalidate dependent Spring/Redis query/list keys. If running with node-local caches, broadcast events to all other nodes.

### 21.3. Large Row Counts

Per-ID eviction can flood the distributed backend. Alternatives:

- Evict the entire entity region.
- Bump the logical catalog generation.
- Disable read caching during a maintenance window.
- Build a new read-model snapshot and cut over.

Choose based on staleness tolerance and cache-stampede cost.

### 21.4. Never Evict Before Multi-Batch Migration Commits Fully

If a migration spans multiple transactions/batches, there is no single atomic commit point. Define whether reads may observe mixed states, or temporarily disable caching/traffic during backfill.

### 21.5. Batches and Watermarks

With 10 million rows:

```text
Batch 1 (ids 1..10000)   COMMIT
Batch 2 (ids 10001..20000) COMMIT
...
Final validation and cutover
```

If dashboards remain live, requests may observe some migrated rows alongside unmigrated ones. Use migration states/watermarks or dual-read compatible schemas when mixed states can exist.

### 21.6. Data Backfills Do Not Guarantee Accurate Query Caches

If a query cache holds `count(status='LEGACY')`, evicting the `Product` entity region may leave cached aggregate results intact. Include query-result invalidation in the runbook.

### 21.7. DB Triggers Affecting Other Tables

A migration updating `Products` may trigger updates to `CategorySummary`. Cache dependencies must include side-effect tables.

### 21.8. Post-Invalidation Throttling

A full-region eviction under heavy traffic can trigger:

- Sudden cache hit rate drops.
- DB CPU/I/O spikes.
- Throttled connection pools.
- Tail latency spikes.
- Request timeouts.

Use rate limits, staggered warmups, and cache-generation prepopulation—never prewarm from uncommitted data.

## 22. Changing Reference Data and Enum Values

Reference tables are often cached long-term due to low churn. Yet migrations altering enum/lookup values affect **business semantics** deeper than raw column values.

### 22.1. Example: Renaming a Status

v1:

```java
enum ProductStatus {
    DRAFT, ACTIVE, LEGACY
}
```

v2:

```java
enum ProductStatus {
    DRAFT, ACTIVE, DISCONTINUED
}
```

If the DB migrates `LEGACY -> DISCONTINUED` while v1 nodes still read, v1 can throw exceptions trying to map an unknown enum string.

### 22.2. Cache Eviction Does Not Fix Incompatibility

When v1 does not recognize `DISCONTINUED`, reading directly from the DB after eviction **still fails**. Use a release compatibility strategy:

- Deploy readers accepting both old and new values before altering the DB.
- Or drain/stop routing to old nodes during migration.
- Or apply converters/dual-field compatibility appropriately.

### 22.3. Cached Reference Data Can Stay Stale Long-Term

A `shippingMethods` lookup cached "forever" may miss newly added methods. Even without JPA L2, application caches/CDNs can hold the list. Tie explicit invalidation to the reference data lifecycle.

### 22.4. Changing the Meaning of an Existing Code

If `status='ACTIVE'` keeps the same string while business semantics shift from "visible" to "sellable," old cache entries still deserialize yet yield wrong decisions. Use semantic versioning for rules/read models, not just schema/JSON versions.

## 23. External Changes While the Application Serves Live Traffic

Three operational approaches:

### 23.1. Online, Eventual Consistency

Let external writers commit, emit change events, let subscribers evict, and accept staleness within a freshness budget. Suited for catalog previews or analytics with as-of watermarks—**not** automatically suited for checkout or security decisions.

### 23.2. Online While Protecting Critical Decision Paths

Allow brief catalog cache staleness, while checkout reads/revalidates authoritative Product/Price/Inventory inside a primary-DB transaction and records a price snapshot per domain policy.

### 23.3. Maintenance/Cutover Window

When data transformations are not backward-compatible or mixed states are unacceptable:

1. Stop/drain traffic on affected endpoints.
2. Drain in-flight writes.
3. Commit migration and validate data.
4. Invalidate/switch cache generations.
5. Boot compatible readers/writers.
6. Re-open traffic and monitor.

### 23.4. Never Rely on a Read-Only UI Banner to Block All Writes

A frontend banner does not stop direct API calls, background jobs, consumers, or service-to-service writers. Enforce maintenance gates at server/routing/DB permission layers.

### 23.5. Disabling Caches Does Not Halt Traffic

You can temporarily bypass caching for `Product` reads during backfill, yet if the DB cannot absorb raw traffic, rate limits or maintenance mode are still needed. Calculate capacity beforehand.

## 24. Runbook for Emergency DBA Data Fixes

Suppose a wrong price on `Product#42` must be fixed without time for a code deployment.

### 24.1. Before Modifying

- Identify tenant, business key, PK, and all related cached representations.
- Read current row, `version`, `updated_at`, `status`, and relevant FKs/references.
- Confirm approver, ticket/correlation ID, blast radius, and execution window.
- Inventory active app nodes, cache backends, read replicas, and maintenance constraints.
- Define rollback/reversal steps and success criteria.

### 24.2. Guarded SQL Repair Template

```sql
BEGIN;

UPDATE products
SET price = 120000,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42
  AND tenant_id = 'TENANT_A'
  AND version = 7;

-- Verify affected rows == 1 in client/DB tooling.
-- Otherwise ROLLBACK and investigate; never COMMIT blindly.

COMMIT;
```

This SQL illustrates a **numeric `@Version`** protocol. If production uses DB triggers or different version management, follow the actual design without double-incrementing. Never run un-scoped, unapproved ad-hoc SQL in production.

### 24.3. Post-Commit

1. Record committed version/price and affected row count.
2. Emit/record durable invalidation for `Product#42` and dependent caches.
3. Confirm all nodes/cache regions are covered or generation switched.
4. Wait for replica/source watermarks if reads hit replicas.
5. Query primary DB and read APIs across representative node routes.
6. Monitor cache hit rates, stale-read metrics, DB load, and errors.
7. Log audit results; do not close the ticket merely because SQL committed.

### 24.4. If Invalidation Fails

Do not arbitrarily roll back the DB simply because Redis failed **after** commit. Instead:

- Retry durable invalidation.
- Temporarily bypass affected caches/read paths.
- Evict broader regions/generations with operational notice.
- Throttle or disable affected endpoints if strict consistency is mandatory.

### 24.5. Never Call `evictAll()` as a Knee-Jerk Reflex

Flushing an entire L2 cache of 100 million objects for one `Product#42` edit can overload the system. Prefer targeted invalidation when dependencies are known; use broader flushes only when impact is unknown or a full clean slate is required.

### 24.6. Runbook with Explicit Completion Criteria

Example:

```text
DB row Product#42 price=120000, version=8
API read via all traffic-serving nodes returns compatible price
Product detail/list/report caches invalidated or generation advanced
Replica watermark >= correction commit watermark (if applicable)
No stale error alarms after configured propagation deadline
No unexpected DB overload
Audit ticket captures correction and verification
```

Until every criterion passes, do not declare the data fix reflected across all read paths.

## 25. Backup Restores and Broad Dataset Replacements

Database restores/PITR/cloning can invalidate **an entire cache generation**, even when row IDs and versions match pre-restore values.

### 25.1. Dangerous Scenario

```text
Before restore:
 Product#42 price=120000 version=9
 Cache holds price=120000 version=9

Restore DB to older snapshot:
 Product#42 price=100000 version=7

Cache still holds post-restore state.
```

If caches hold persisted keys or an old Redis namespace, the restarted app may serve data nonexistent in the restored DB.

### 25.2. Generations Must Not Depend Solely on Numeric Row Versions

After restore, row versions can **move backward**. A version-aware cache write accepting only higher versions may reject valid restored state. Use a **database incarnation/restore epoch** or full namespace invalidation upon point-in-time restores.

### 25.3. Procedure

- Block traffic to the restored DB until data and cache topology align.
- Bump global cache generation / database incarnation ID.
- Evict/bypass old cache namespaces; purge incompatible query/application results.
- Verify restarting nodes drop any persisted stale local caches.
- Verify sample business IDs and aggregate row counts.
- Re-open traffic with monitoring and a rollback plan.

### 25.4. Do Not Forget Search Indexes and Derived Stores

Elasticsearch/OpenSearch, materialized views, analytics warehouses, and application caches may still reflect **pre-restore** state. These derived stores must be rebuilt/reconciled—not just one Redis key.

## 26. Caches and Read Replicas: Two Distinct Sources of Staleness

A report can return old data even after all application caches are invalidated.

```text
T0: DBA commits price=120000 on primary.
T1: All local/L2/Redis caches evicted.
T2: API cache miss, SELECT from read replica.
T3: Replica still at price=100000.
T4: API repopulates cache with price=100000.
T5: Replication catches up to price=120000.
```

When caches fill from a lagging replica, stale state can outlive replication catch-up.

### 26.1. Preventing Repopulation from Stale Replicas

Options:

- After sensitive updates, route reads/refreshes to **primary** until replicas reach the commit watermark.
- Never populate shared caches from a replica failing source freshness checks.
- Track replica lag via DB LSN/GTID/watermarks rather than guessing with system clocks.
- After catch-up, re-invalidate derived keys that might have been filled with stale state.

### 26.2. Primary Reads Do Not Suffice If L1 Holds Old Objects

An `EntityManager` holding `Product#42` in L1 returns its managed copy even when connections route to primary. Use appropriate transaction/context lifecycles.

### 26.3. Replica Freshness Contracts

For dashboards tolerating 30-second lag, expose grounded `dataAsOf`/watermark metadata from the replica/pipeline. For checkout or permission revocation, route critical decision queries to the authoritative source per policy.

### 26.4. TTL Need Not Equal Replica Lag

A 5-second TTL paired with a 10-second replica lag causes repeated stale cache fills. Freshness policies must account for **source freshness**, not only cache entry age.

### 26.5. Cross-Node Consistency

Node A routing to primary and node B routing to a replica while sharing a Redis cache creates incoherence if B repopulates stale values. Allow only readers backed by sufficiently fresh sources to fill authoritative shared caches, or enforce version fencing.

## 27. Multi-Tenancy and Cache Isolation

In multi-tenant systems, stale or mis-scoped caches cause not just display bugs, but **data leaks**.

### 27.1. Shared-Table Tenancy

If `products` carries `tenant_id`, service queries must scope by tenant:

```java
Optional<Product> findByIdAndTenantId(
    Long productId, String tenantId);
```

Application cache keys must include the tenant:

```text
productDetails:{tenantId}:{productId}
```

### 27.2. Tenants Are Not Arbitrary Client Parameters

Derive tenant scope from authenticated principals/authorized delegations. Allowing clients to supply arbitrary `tenantId` values into cache keys opens cross-tenant probing or insecure direct object references.

### 27.3. JPA L2 Tenant Handling

A provider with multi-tenancy support may encode tenant identifiers inside cache keys; do not assume L2 always mixes tenants purely because PKs collide. Still, test your exact provider version/config and custom cache integration to confirm zero cross-tenant collisions.

### 27.4. Tenant-Specific Eviction

`emf.getCache().evict(Product.class, 42L)` uses the standard entity type+ID API with no tenant parameter. In a multi-tenant persistence unit with composite keys or provider-specific tenant-aware caches, verify eviction scope explicitly. When eviction must be tenant-accurate, use provider-supported APIs, proper tenant context, or region-level invalidation if safe routing cannot be guaranteed; never construct raw bare-ID keys for internal Hibernate caches yourself.

### 27.5. Authorization Caches Are Far Riskier Than Catalog Caches

Suppose a user's `ADMIN` role is revoked while a local role cache retains the permission:

```text
Database: user role=USER
Cache: user role=ADMIN
API: authorization based on cached role -> accepts forbidden action
```

Permission revocation demands strong consistency protocols: authoritative decision paths, centralized session/token versioning, synchronous revocation, or short-lived credentials matching the threat model—never treat long TTLs as secure.

### 27.6. Row-Level Security and Bypass Writers

Database RLS, Hibernate filters, or `@TenantId` restrict certain queries/writers, yet homegrown application caches can bypass scoping if keys are misdesigned. Test reads/writes/evictions across every data boundary.

### 27.7. Cache Poisoning via Negative Lookups

If `productDetails:TENANT_A:42` caches `NOT_FOUND` while an external writer creates `Product#42`, the API keeps returning 404. Negative caching requires bounded TTLs and invalidation on `INSERT`, not just `UPDATE`/`DELETE`.

## 28. Negative Caching and Newly Created Data

`Product#99` does not exist at T0:

```text
T0 API GET Product#99 -> DB no row -> cache NOT_FOUND.
T1 ERP creates Product#99 -> COMMIT.
T2 API GET Product#99 -> cached NOT_FOUND -> 404.
```

### 28.1. Cache Negative Results Deliberately

Negative caching shields the DB from repeated lookups on missing IDs or abuse traffic. External `INSERT`/`RESTORE` operations must invalidate negative entries.

### 28.2. Cache Keys Must Reflect Permissions

Never cache a "not found" response caused by caller A lacking permissions under a key shared with authorized caller B. Separate 403/404-hiding semantics from raw entity existence caches.

### 28.3. Never Keep `NOT_FOUND` Forever

When IDs can be created later or soft-deleted items restored, enforce short TTLs and invalidate on create/restore events.

### 28.4. Tombstones

Soft-deleted products may be cached as tombstones. On restore, invalidate tombstones alongside list/search results. If ID reuse occurs, also factor in cache generations/DB incarnations.

### 28.5. Deletes and Stale References

When external SQL deletes `Product#42`, entity/detail/list/collection caches may retain "ghost" records. With FK cascades, deleting one parent can remove thousands of children, requiring invalidation across **all affected entity types**, not just a single ID.

## 29. Collection and Relationship Caches After External SQL

Not all changes merely update a scalar column.

### 29.1. Moving a Product to Another Category

```sql
UPDATE products
SET category_id = 7,
    version = version + 1
WHERE id = 42
  AND category_id = 5;
```

Post-commit, examine:

- `Product#42` entity data.
- `Category#5` products collection (lost an item).
- `Category#7` products collection (gained an item).
- Cached category listings/counts/search results.
- Any derived materialized views.

### 29.2. Do Not Evict Only Category 7

Old category 5's cache may still display `Product#42`, while new category 7 lacks it. The invalidation dependency graph must cover **both old and new parents**, meaning change events may need both old and new category IDs.

### 29.3. Join-Table Changes

SQL example:

```sql
INSERT INTO product_tags (product_id, tag_id)
VALUES (42, 9);
```

If Hibernate caches the `Product.tags` collection, evicting `Product#42`'s entity data region may leave cached association memberships stale. Use provider collection eviction or broader region actions.

### 29.4. `@ElementCollection`

External SQL modifying a `product_attributes` collection table may leave root entity data looking unchanged; inspect collection cache regions and projection/result caches.

### 29.5. Database `ON DELETE CASCADE`

An external parent `DELETE` can remove child rows via FK cascades. JPA runs no per-entity callbacks and cache providers have no way of knowing deleted child IDs from out-of-process SQL. Region-wide eviction or comprehensive CDC coverage on child tables may be required.

### 29.6. Relationship-Count Read Models

If caching `productCountByCategory`, moving a product must decrement the old category count and increment the new category count. Evicting the single `Product` entity will not fix those two cached aggregates.

## 30. Query Caches and Pagination After Data Migrations

An active-products listing API:

```java
Page<ProductListRow> findActiveProducts(
    String tenantId, Pageable pageable);
```

List outputs depend on:

- Row membership by status/tenant.
- Sorting by name/price/updatedAt.
- Pagination offsets/cursors.
- Total counts.

If a migration flips the status of 20,000 products, cached pages/counts break in multiple ways.

### 30.1. Page Membership Changes

`Product#42` transitioning from `ACTIVE` to `DISCONTINUED` must vanish from all active listings. Evicting only `Product#42` while pages containing ID 42 remain cached causes the API to keep returning it or return short pages.

### 30.2. Sorting Changes

Changing `Product#42`'s price from 100000 to 120000 can shift its position between page 1 and page 2 when sorted by price. Invalidating a single page fails whenever items cross page boundaries.

### 30.3. Count Query Caches

`COUNT(status='ACTIVE')` requires refreshing on any `UPDATE`/`INSERT`/`DELETE` altering status; there is no single entity ID for scalar query results. Invalidate query/report regions or cache keys tied to the entire dataset.

### 30.4. Cursors vs. Snapshots

If users paginate lists during a live backfill, both offset and keyset pagination fluctuate as data changes. When reports require reproducibility/consistency, use snapshots/versions/watermarks rather than expecting cache invalidation to create snapshot coherence.

### 30.5. Cache Keys Are Part of the API Contract

List cache keys must include tenant, filters, sort, page/size, permissions, currency, locale, and schema/version whenever they affect output. Missing a single dimension can serve another request's view.

## 31. Post-Deployment Cache Stampedes

Full cache eviction can unleash massive simultaneous cache misses.

### 31.1. Scenario

```text
Before: 99% requests hit Redis
Deploy: FLUSH all Product caches
Next second: 5,000 requests miss simultaneously
DB: 5,000 expensive SELECTs/joins
Pool: saturated
Latency: p99 spikes
```

### 31.2. Mitigations

- Evict only affected IDs/regions when possible.
- Bump namespaces and prewarm popular keys from the **committed correct source** before traffic cutover.
- Coalesce/single-flight concurrent requests for the same key.
- Stagger expirations with jittered TTLs.
- Rate-limit expensive report/rebuild queries.
- Autoscale reads or temporarily provision extra DB capacity.
- Monitor pools, DB CPU, cache hits/misses, and error rates.

### 31.3. Do Not Apply "Stale-While-Revalidate" Everywhere

Stale-while-revalidate fits low-risk content like product previews, yet is unsafe for permission revocation, live bank balances, or checkout pricing. Every stale-serving layer must obey the business consistency contract.

### 31.4. Prewarming Can Seed Bad Data

Warming caches from a lagging replica or an in-progress migration populates old or mixed state. Verify source watermarks/data versions before filling a new generation.

### 31.5. Caches Do Not Fix Slow SQL

If flushing the cache collapses the DB, inspect query plans, indexes, pagination, and capacity to cut read costs instead of stretching TTLs indefinitely to hide performance debt.

## 32. Metrics and Observability

A cache invalidation protocol must be **observable**.

### 32.1. Recommended Metrics

| Metric | Question Answered |
|---|---|
| L1/L2 cache hit/miss | How many requests are actually served by cache? |
| Region size/eviction count | Are the right regions being evicted? |
| Query-cache hit/miss/stale signals | Are query results still hitting stale caches? |
| Redis key eviction/error/latency | Are deletes/generation bumps succeeding? |
| Event delivery lag | How long after DB commit is invalidation applied? |
| Outbox oldest pending age | Are events stuck or awaiting replay? |
| CDC consumer lag | Are external changes still unprocessed? |
| Replica apply lag/watermark | Is the read source caught up? |
| Cache generation mismatch | Which nodes still serve old namespaces? |
| DB QPS/pool wait/CPU | Did cache purging cause a miss storm? |
| Stale-read audit sampling | How often do API reads diverge from authoritative DB? |
| Error rate/p95/p99 | Are users impacted during invalidation? |

### 32.2. Hibernate Statistics

Hibernate provides second-level/query cache metrics/statistics when enabled; counter names, APIs, and overhead vary by version/provider. In production, configure appropriate sampling rather than heavy detailed logging.

### 32.3. Correlation IDs

Each change event should carry:

```text
eventId
tenantId
entityType/entityId
sourceCommitTime or watermark
cacheGeneration
sourceService/migrationId
traceId
```

Keep payloads minimal for traceability; avoid embedding full PII or secrets in logs/events.

### 32.4. Alert on Freshness Budgets

If policy states "Catalog cache stale at most 30 seconds," alert when outbox/CDC invalidation lag or stale-read sampling breaches that budget. Do not alert only when Redis is down; caches can be online while serving stale data.

### 32.5. Never Infer Cache Freshness from Hit Rate Alone

A 99% hit rate after a migration can mean 99% **stale** answers. Hit rate is a performance metric, not a correctness metric.

### 32.6. Measuring Business Discrepancies

Compare sample IDs or aggregates between the authoritative DB and API/read models across tenant/category/version dimensions to catch both stale data and buggy transform/migration logic.

## 33. Environment Testing: Real Databases, EMFs, L2, and Redis

Unit tests mocking caches prove neither provider invalidation semantics nor races with external SQL. Layer-specific integration tests are required.

### 33.1. Testing L1

1. Create `Product` with `price=100000` and commit.
2. EM A `find`s `Product#42`.
3. External JDBC connection `UPDATE`s `price=120000` + `COMMIT`.
4. EM A `find`s again, observing stale managed state.
5. `refresh` or open a new EM/bypass L2 as appropriate; assert read reflects DB per isolation.

### 33.2. Testing L2

1. Enable L2 with a real provider/cache region.
2. EM A loads `Product`, closes.
3. External JDBC `UPDATE` + `COMMIT`.
4. EM B loads `Product`; verify setup hits cache (if proving staleness).
5. Evict `Product` ID in the right EMF/cache region.
6. EM C loads `Product` and asserts fresh value.

Do not force a test to observe staleness when L2/provider is off or the query isn't cacheable; test **your actual configuration**.

### 33.3. Testing Query Cache

1. Cache a provider-supported count/list query.
2. External SQL changes status/inserts/deletes.
3. Check old query result (if cached per config).
4. Invalidate query region/query-dependent caches.
5. Re-run and assert accurate result.

### 33.4. Testing Spring Cache/Redis

1. Call API to populate `productDetails:tenant:id`.
2. Modify row via external JDBC.
3. Trigger invalidation event.
4. Assert key deleted/generation bumped and API returns new value.
5. Run with two app instances or two local cache managers if topology requires.

### 33.5. Testing Replica Sources

If production reads from replicas, integration tests should verify behavior under replication lag: never populate shared caches from stale replicas when forbidden by policy, or verify explicit as-of/TTL behavior where eventual consistency applies.

### 33.6. Testing Rollback

External writer `UPDATE`s then `ROLLBACK`s; caches must never claim the uncommitted value. Any pending event must not become a durable committed change event. Assert both DB and cache/response outcomes.

### 33.7. Testing Transaction Liveness

If EM A remains inside a `REPEATABLE READ` transaction, `refresh` after an external `COMMIT` may still not see the change as expected. Test snapshot isolation separately from L1/L2 staleness.

### 33.8. Test Teardown

Isolate DB/cache namespaces per test—never flush production Redis keys. Await async worker completion and close EM/DataSource resources so leftover async invalidations do not bleed into subsequent tests.

## 34. Integration Test Example: JDBC Changes Outside JPA

This illustrates the gap between EM state and committed DB data.

### 34.1. Setup

Assumptions:

- JUnit Jupiter and Spring Test or manual JPA bootstrap.
- A PostgreSQL test instance configured with deployment migrations.
- `Product#42` seeded and committed with `price=100000`.
- `EntityManagerFactory`/`DataSource` configured.
- The test method is not wrapped in an auto-rolling-back test transaction hiding uncommitted fixtures.

### 34.2. Using an Independent JDBC Connection

```java
void externalSqlPriceChange(
        DataSource dataSource,
        long productId,
        BigDecimal newPrice) throws SQLException {

    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        try (PreparedStatement ps = c.prepareStatement(
                """
                UPDATE products
                   SET price = ?,
                       version = version + 1,
                       updated_at = CURRENT_TIMESTAMP
                 WHERE id = ?
                """)) {
            ps.setBigDecimal(1, newPrice);
            ps.setLong(2, productId);
            int changed = ps.executeUpdate();

            if (changed != 1) {
                throw new IllegalStateException(
                    "Expected exactly one product");
            }
            c.commit();
        } catch (SQLException | RuntimeException failure) {
            c.rollback();
            throw failure;
        }
    }
}
```

This is a **test helper** for direct JDBC; production writers must add tenant/authorization predicates, version checks, affected-row guards, and auditing/outboxes per requirements. Align catch blocks with method exception signatures in real code; the focus here is illustrating a JDBC connection/commit independent of JPA.

### 34.3. Checking L1 Staleness

```java
@Test
void managedEntityDoesNotAutoRefreshAfterExternalSql()
        throws Exception {

    EntityManager em = emf.createEntityManager();
    try {
        Product first = em.find(Product.class, 42L);
        BigDecimal oldPrice = first.getPrice();

        externalSqlPriceChange(
            dataSource, 42L,
            new BigDecimal("120000.00"));

        Product again = em.find(Product.class, 42L);

        assertSame(first, again);
        assertEquals(
            0, oldPrice.compareTo(again.getPrice()));

        // To observe new DB state, choose an operation
        // appropriate for this transaction isolation:
        em.refresh(first);
        assertEquals(
            0,
            new BigDecimal("120000.00")
                .compareTo(first.getPrice()));
    } finally {
        em.close();
    }
}
```

This test assumes no enclosing repeatable-read snapshot blocks fresh visibility and no triggers interfere. Otherwise adjust transaction/context setup and assert accordingly. This is an **illustrative test case**, not a guarantee that `refresh` penetrates every DB snapshot.

### 34.4. Checking L2 with a Fresh EM

When L2 is enabled:

```java
EntityManager a = emf.createEntityManager();
Product loaded = a.find(Product.class, 42L);
a.close();

externalSqlPriceChange(dataSource, 42L, nextPrice);

// No guarantee this is a DB read if L2 is still populated.
EntityManager b = emf.createEntityManager();
try {
    Product maybeStale =
        b.find(Product.class, 42L);
} finally {
    b.close();
}

emf.getCache().evict(Product.class, 42L);

EntityManager c = emf.createEntityManager();
try {
    Product fresh = c.find(Product.class, 42L);
    // Assert price after ensuring source is primary/current.
} finally {
    c.close();
}
```

Do not treat `emf.getCache().contains()` as proof that a query hit L2; inspect Hibernate cache statistics/SQL logs in tests targeting that verification.

### 34.5. Why This Is Not a Unit Test

It requires real databases/connections/transactions, real cache provider behavior, and matching second-level cache configurations. Mocking `Cache.evict` proves only that a method was called, not that stale state vanished.

## 35. Testing Transaction and Invalidation Races

A test with two transactions:

```text
Reader R: begin, SELECT old price, block before cache PUT
Writer W: begin, UPDATE price, COMMIT
Writer W: invalidate Product cache
Reader R: complete cache PUT of old price
Reader S: GET cached Product -> ?
```

### 35.1. Deterministic Scenario

Using `CountDownLatch`:

```java
CountDownLatch readerFetchedOld =
    new CountDownLatch(1);
CountDownLatch allowReaderToPopulate =
    new CountDownLatch(1);
```

Reader:

```java
ProductView oldView = loadFromDatabaseSnapshot();
readerFetchedOld.countDown();
if (!allowReaderToPopulate.await(
        10, TimeUnit.SECONDS)) {
    throw new TimeoutException(
        "Reader not released");
}
cache.put(key, oldView);
```

Coordinator:

```java
assertTrue(readerFetchedOld.await(
    10, TimeUnit.SECONDS));
writerUpdateCommitAndEvict();
allowReaderToPopulate.countDown();
```

Finally assert DB holds the new value while a naive cache holds stale state; then enable generation/version-fencing and assert the stale fill is discarded.

### 35.2. Place Latch Markers Accurately

Call `readerFetchedOld.countDown()` **after the reader holds old data**, not before the SQL query. `writerUpdateCommitAndEvict()` returns only after DB commit and executing invalidation per protocol.

### 35.3. Never Use `Thread.sleep`

Sleeping 100 ms does not guarantee the reader queried the old snapshot or the writer committed. Timed latches prove exact ordering instead of relying on scheduler luck.

### 35.4. Multi-Node Race Tests

With pod-local caches, test:

- Node A holds old local cache, node B holds old local cache.
- External DB change commits.
- Invalidation reaches A while B has not received it yet.
- Requests to B take safe paths or observe bounded staleness per contract.
- Once B replays the event/checks epochs, it serves new data.

### 35.5. Testing Lost/Delayed Events

Simulate an event bus outage right after a committed change. With a durable outbox, the relay resumes and invalidates; when strict consistency is required, endpoints bypass affected caches during outages. Test recovery and lag alerts, not just happy-path publishing.

## 36. Testing Rolling Deployment Cache Compatibility

When cache payload formats change:

```text
Release v1 -> Redis key schema-v1
Release v2 -> Redis key schema-v2
```

Test:

1. v1 app instance writes v1 cached data.
2. v2 app instance reads the same DB without mis-deserializing incompatible v1 objects.
3. v2 writes v2 cached data.
4. Both v1 and v2 run concurrently during the coexistence window.
5. External writer updates `Product#42`; invalidation covers both generations or executes cutover cleanly.
6. After route switch, v2 returns new state.
7. Rollback simulation never forces v1 to read v2 cache payloads it cannot parse.

### 36.1. Why Not Test Only in One Process?

A single JVM cannot easily emulate two distinct deployed release classpaths coexisting simultaneously. Use integration environments running two builds/containers or dedicated serializer/cache-key contract tests.

### 36.2. Four Meanings of "Version"

Tests must distinguish release version, schema version, entity `@Version`, and cache namespace epoch. Mismatches can arise even when entity versions stay unchanged.

### 36.3. Rollback

Evaluate rolling back v2→v1 after DB migration. If the DB holds a new enum value v1 cannot parse, purging caches will not fix it; compatible readers or formal rollback migrations are required.

### 36.4. Deployment Validation

A release gate can verify:

```text
All active nodes understand new DB values
All active nodes use intended cache schema generation
Outbox/CDC lag within budget
Representative read API values match primary DB
No abnormal cache miss storm/DB overload
Rollback/read compatibility documented
```

## 37. Not All Data Belongs in a Cache

Caching carries consistency costs. Before enabling L2/Redis, evaluate:

| Data | Should Cache? | Notes |
|---|---|---|
| Countries, low-churn units | Usually yes | Invalidate on metadata migrations |
| Product category names | Yes | TTL/evict when admin or imports edit |
| Product prices for browsing | Yes, with freshness budget | Checkout needs dedicated authoritative price/revalidation policy |
| Inventory availability | Very cautiously | Display only; never authoritative for stock deduction |
| User roles/permissions | Extremely cautiously | Revocation consistency, scoping, and authorization |
| Account balances | Extremely cautiously | Never use stale caches for transfer authorization |
| Audit ledgers | Immutable views if appropriate | Do not skip append/adjustment read requirements |
| Long-running reports | Snapshots/materialized views fit well | As-of/versions and reconciliation |

### 37.1. Never Enable L2 Merely Because a Query Runs Often

An entity frequently mutated by uncontrolled external writers carries steep invalidation costs. When invalidation is unreliable, disabling L2 for that entity is often **safer and simpler** than fighting stale caches with long TTLs.

### 37.2. Never Cache Redundantly at Every Tier

If Spring Cache, Hibernate L2, query cache, and CDN all hold identical data without a dependency map, every migration must invalidate four layers. Choosing one cache tier with clear semantics beats multiple uncoordinated tiers.

### 37.3. Caching Immutable Data

Data versioned by immutable IDs/content hashes caches safely longer because new versions create new keys instead of mutating old ones. Still, if a "current version" pointer is cached, invalidate that pointer on release changes.

### 37.4. Security-Critical Paths

For permission and financial decisions, favor authoritative reads or provably consistent cache protocols. Otherwise, **bypass or disable caching** on critical decision paths.

## 38. Incident: Price Updated Yet API Still Returns Old Price

### 38.1. Symptoms

Primary DB:

```text
Product#42 price = 120000, version=8
```

API node A:

```json
{"id":42,"price":120000}
```

API node B:

```json
{"id":42,"price":100000}
```

### 38.2. Layered Investigation

1. Check whether node B's response came from a local app cache or repository.
2. Inspect Redis keys/namespaces/versions (without logging sensitive values).
3. Check Hibernate L2/query-cache hit counters on node B.
4. Confirm whether node B used a fresh EM/transaction or an extended L1 context.
5. Verify whether node B routed to primary or a replica.
6. Check outbox/CDC events for `Product#42` and delivery to B.
7. Check rolling deployment status and schema/cache generation mismatches.

### 38.3. Temporary Mitigation

If checkout pricing is impacted:

- Disable or bypass stale caches on the authoritative checkout path.
- Force DB primary/current-transaction validation.
- Perform targeted key + entity/query region invalidation across nodes per provider topology.
- If dependencies are unclear, perform a broader cache generation reset with a capacity plan.

### 38.4. Permanent Fix

Build dependency maps, route external writers through outbox/CDC or documented runbooks, monitor propagation lag, and add two-node integration tests plus data migration rehearsals.

### 38.5. Postmortem Verification

Never close with "cache cleared" without specifying:

```text
Cache tier
Node(s)
Region/key/namespace
Eviction time/event ID
Data source/watermark
Verification query
User-visible recovery time
```

## 39. Incident: Rolled-Back Release Cannot Read Cached Values

### 39.1. Symptoms

v2 serializer wrote a new DTO enum field into Redis. After rolling back to v1:

```text
IllegalArgumentException: Unknown enum value
JsonMappingException: Cannot deserialize ...
ClassCastException / serialVersionUID mismatch
```

### 39.2. Not Solved by JPA `clear`

The mismatch sits in Redis serialized payloads and Java DTO schemas; clearing L1 contexts is unrelated.

### 39.3. Remediation

- Route v1 reads exclusively to a compatible cache namespace, or bypass incompatible caches.
- Purge version-specific DTO keys rather than indiscriminately flushing organization-wide Redis.
- Verify DB schema/data remain compatible with v1; otherwise restore compatible readers/deploy strategies.
- Monitor cache misses and DB load during fallback.

### 39.4. Prevention

Serialization contract tests, versioned cache keys, expand–migrate–contract, backward compatibility, or zero-downtime release protocols.

## 40. Incident: CDC Backlog After a Large Migration

### 40.1. Symptoms

A data backfill updates 10 million products and the CDC queue spikes:

```text
Commit completed
CDC backlog: 10 million events
Redis invalidation delayed: hours
API still serving cached status values
```

### 40.2. Risk Triage

If cached statuses are low-risk display hints, lag may be tolerable with an as-of indicator. If status governs sellability or compliance policy, bypass/block affected read paths instead of silently waiting hours for the queue to drain.

### 40.3. Remediation

- Temporarily switch reads to authoritative sources or a new generation.
- For broad changes, invalidate regions/namespaces per migration checkpoint rather than firing per-ID deletes.
- Preserve CDC offsets without dropping events needed by other consumers.
- Throttle backfill/worker concurrency to fit DB/queue capacity.
- Ensure delayed events cannot overwrite newer cache generations with stale payloads.

### 40.4. Postmortem

Every large data migration requires a **cache impact estimate** and **event-volume estimate** alongside its data/DB risk plan.

## 41. Common Anti-Patterns

### 41.1. "SQL `COMMIT`ted so every client sees new data"

False because L1, L2, query/app caches, CDNs, and replicas can retain old state. Verify each read path per freshness contract.

### 41.2. Calling `EntityManager.clear()` to Wipe System Caches

`clear` detaches managed state for **a single `EntityManager`**. It does not purge L2/Redis/query regions and may drop unflushed changes.

### 41.3. Calling `getCache().evictAll()` and Claiming Redis Is Fresh

JPA's shared `Cache` is not Spring `CacheManager`. DTO/application caches must be invalidated separately.

### 41.4. Evicting on One Pod When Local Caches Exist Elsewhere

Nodes B/C retain stale L2/Caffeine data. Use cluster cache coherence, broadcasts, or generation mechanisms.

### 41.5. Relying on TTL for Immediate Revocation

A 5-minute TTL fails when revoked user access must take effect immediately. Use authoritative/security revocation protocols.

### 41.6. Evicting Before Transaction Commit

Concurrent readers can miss the cache, read old DB state, and repopulate stale entries before commit. Prefer post-commit invalidation while accounting for residual races.

### 41.7. Assuming After-Commit Listeners Are Durable Events

The JVM can crash between DB commit and listener execution. Use durable outboxes/CDC when recoverable invalidation is required.

### 41.8. Equating Outbox with Strong Consistency

Outboxes incur delivery latency and do not prevent stale reads prior to subscriber invalidation. Choose honest consistency contracts.

### 41.9. Letting Cached Readers Populate from Lagging Replicas

Caches can refill with old state **after eviction**. Guard with source watermarks, primary reads, or fencing.

### 41.10. Omitting Tenant from Keys

`productDetails:42` fails when IDs are unique only per tenant or responses vary by tenant. Enforce scoping on both reads and invalidations.

### 41.11. Failing to Invalidate Negative Caches on `INSERT`/`RESTORE`

APIs keep returning 404 after rows exist. Negative caches require maintenance just like positive entries.

### 41.12. Evicting Only the Entity When Parent-Child Links Change

Collection/query caches retain stale memberships. Invalidate both old and new parent collection regions and derived lists.

### 41.13. Evicting Only Product Details on Status Changes

Active list/search pages, counts, and reports stay stale. Map cache keys against source table dependencies.

### 41.14. Ignoring `@Version` in External SQL

Stale managed writers can overwrite external changes if the version protocol is broken. Even when versions increment, readers still need cache invalidation.

### 41.15. Trigger-Bumping Versions Without Checking JPA Compatibility

Can cause double increments or broken optimistic checks. Version management needs one documented protocol tested with integrations.

### 41.16. Treating `@Cacheable(true)` as Sufficient for Clustered Caching

Cache provider/region configs, backend topology, and invalidation coherence are still required. An annotation alone does not build a distributed cache.

### 41.17. Running Redis `KEYS *` in Production for One Product

Risks blocking Redis, impacting unrelated domains, and triggering stampedes. Use exact keys, provider APIs, controlled `SCAN`, or generation keys.

### 41.18. Caching Entire JPA Entities via JSON Serialization

Can pull lazy proxies/association graphs, leak fields, and produce incompatible payloads across releases. Prefer stable DTOs/read models with schema-versioned serializers.

### 41.19. Sharing One Namespace Across Incompatible DTO Releases

Rolling deployments trigger deserialization failures or missing fields. Version cache representations or maintain backward compatibility.

### 41.20. Invalidating Before Old Nodes Stop Repopulating

Old nodes can write stale formats/states after purging. Drain, fence, or use namespace cutovers.

### 41.21. Prewarming from Uncommitted Sources or Stale Replicas

New generations immediately hold stale or mixed state. Verify committed state and source watermarks before warming.

### 41.22. Updating 10 Million Rows Without Estimating CDC Volume

Event consumers/cache invalidators may lag for hours. Plan batching, lag controls, and region-level invalidation.

### 41.23. Ignoring Rollback Compatibility

Altered DB schemas/enums can break old releases even if caches are completely cleared. Expand–migrate–contract and rollbacks must cover source data.

### 41.24. Assuming JVM Restart Flushes Every Cache

Persistent Redis, distributed regions, browser caches, and search indexes survive restarts.

### 41.25. Re-Reading with the Same EM as Verification

L1 returns the cached managed instance. Use fresh transactions/contexts, bypass shared caches, or direct JDBC to verify authoritative DB state.

### 41.26. Failing to Log Before/After State in Emergency Fixes

Without baselines, versions, affected row counts, event IDs, and audits, proving success or executing rollbacks becomes guesswork.

### 41.27. Full Cache Flushes During Peak Traffic

Triggers DB miss storms. Plan capacity, throttling, warmup, and targeted eviction wherever possible.

### 41.28. Measuring Hit Rate Only

High hit rates can mean fast stale reads. Pair with freshness and reconciliation metrics.

### 41.29. Leaving Stale Search Indexes After DB Restore

Cache generations may advance while Elasticsearch/materialized views still reflect pre-restore snapshots. Rebuild/reconcile all derived stores.

### 41.30. Testing H2/Mock Caches and Assuming Production PostgreSQL/Redis Works

L1/L2/driver/cluster/replica/race semantics are environment-dependent. Run integration tests against a sufficiently production-like stack.

## 42. Cache Strategy Decision Table

| Scenario | Reasonable Starting Point | Scope to Verify |
|---|---|---|
| Single `Product` changed via JPA service | After-commit targeted eviction | L2, product DTO, list/query deps, nodes |
| DBA fixes one `Product` via SQL | Guarded SQL + version protocol + explicit invalidation | All caches, replicas, audit |
| JDBC import of a few thousand products | Durable change events/batch invalidation | IDs, query/list caches, throughput |
| Backfill of millions of rows | Region/epoch cutover, maintenance, or compatible live migration | CDC lag, mixed state, stampedes |
| Enum/status migration | Compatible code rollout prior to data change | Old nodes, serializers, cache schemas |
| New DTO fields during rolling deploy | Versioned cache schema keys | v1/v2 coexistence, rollback |
| Local L2 cache across multiple pods | Broadcast/cluster coherence/disable cache | Message delivery to all nodes |
| Redis product DTO cache | Targeted key eviction/namespace bump | Tenant-scoped keys, list pages |
| Critical stock/permission query | Primary authoritative read + lock/version protocol | L1, L2 bypass, transactional decisions |
| Long-running analytics | Snapshot/read model with as-of | Refresh watermarks, reconciliation |
| Read replica lag | Wait for commit watermark or route primary | Stale repopulation, source freshness |
| External restore/PITR | New database incarnation/cache epoch | Full derived state, backward compatibility |
| Stale aggregate query cache | Provider query-region eviction/recomputation | Scalar/list results, source tables |
| Stale 404 negative cache | Invalidate on insert/restore, short TTL | Existence and authorization scopes |
| Redis outage during invalidation | Durable retry + temporary bypass/disable | Cache downtime behavior, alerts |
| High misses after eviction | Controlled prewarm, load shedding | DB capacity, p95 latency |

### 42.1. Guiding Questions

Before enabling or retaining caching on data with external writers:

1. Who is the source of truth?
2. Which writers modify that source?
3. Which writers emit invalidation signals?
4. Which tiers, nodes, and regions hold cached copies?
5. Do cache keys include tenant/permissions/schema/generation?
6. What is the maximum tolerable staleness?
7. Can an in-flight reader query old state and refill the cache after eviction?
8. Do external changes bump versions and uphold optimistic locking contracts?
9. Should each backfill/release invalidate by ID, region, or full namespace?
10. Are DB/source watermarks and sample API outputs verified?
11. Are events durable, replayable, and idempotent?
12. When invalidation fails, how does the system degrade safely?

### 42.2. No Single Cache Strategy Fits Everything

Catalog pages can accept 30-second TTLs; checkout pricing requires revalidation; role revocation requires security-specific protocols; database restores require whole-generation invalidation. Design around **data semantics**, not just the cache engine.

## 43. Working Template: Deploying a Cache-Aware Migration

### 43.1. Pre-Deployment

1. Document schema/data changes, affected tables/fields, and estimated row counts.
2. List dependent JPA entities/collections/query regions and application/cache keys.
3. Assess whether migrations are backward-compatible with old nodes.
4. Determine whether cache serialization formats change or only values change.
5. Select generation/eviction/durable event strategies.
6. Set consistency SLAs per read path.
7. Estimate event volume, backfill duration, and Redis/DB capacity.
8. Prepare rollback/restore and cache incarnation plans.
9. Rehearse on test/staging DB with representative traffic and cached entries.
10. Align owners, approvals, runbooks, and observability.

### 43.2. During Deployment

1. Deploy compatible readers/writers or engage an appropriate maintenance gate.
2. Confirm all running nodes can read upcoming data formats/states.
3. Execute migrations in batches/transaction checkpoints.
4. Monitor affected rows, DB locks, replica lag, and outbox/CDC lag.
5. Prevent loss of event/invalidation sources.
6. Never switch to a new cache generation while sources remain incomplete/uncommitted.
7. Quiesce old nodes if needed to prevent old-format repopulation.
8. Commit final data versions and verify the authoritative source.
9. Invalidate scoped regions/keys or switch generations.
10. Route canary traffic and verify production-like API responses.

### 43.3. Post-Deployment

1. Compare primary DB values against outputs across every read path.
2. Confirm cache event lag sits within SLA.
3. Monitor cache misses, DB CPU/QPS/pool waits, and p95/p99 latency.
4. Verify tenant isolation and authorization-critical endpoints.
5. Confirm negative caches, list pages, aggregates, and collections are updated.
6. Sample-scan for stale records and record metrics.
7. Contract old schemas/cache generations only after old consumers exit.
8. Record release versions, migration IDs, and event/epoch IDs for audit.
9. Track follow-ups for residual mismatches or unexpired TTL keys.
10. Test or validate rollback routes if still required.

### 43.4. When Cache Dependencies Are Unknown

Do not guess-evict a single entity class and hope for the best. Temporarily bypass affected caches, rate-limit traffic if needed, or trigger scoped region/global epoch resets per runbook alongside capacity planning. Afterward, update dependency maps and invalidation automation.

## 44. Operational Safety, Privileges, and Auditing

### 44.1. Cache Clearing Is a Sensitive Operation

`evictAll()` or production Redis namespace bumps can impact many tenants and trigger heavy load. Admin endpoints exposing cache flushes require authentication, authorization, change approvals, rate limits, auditing, and must forbid arbitrary raw cache commands from public APIs.

### 44.2. Never Expose Internal Cache Keys

Cache keys may reveal tenant/user/resource IDs or internal patterns. Never return raw key listings to unauthorized clients to prevent cache enumeration or invalidation DoS.

### 44.3. Sensitive Data in Cached Values

Product preview caches are far less sensitive than user session/role/payment DTOs. Sensitive data requires encryption, access controls, and retention policies at the cache backend—not merely TTLs.

### 44.4. Invalidation Events Must Be Trusted

If a client can inject fake `ProductChanged(tenant=B, id=42)` events onto the bus, they can trigger eviction storms or corrupt flows. Authenticate producers, validate event schemas/scopes, and constrain consumer actions.

### 44.5. Auditing

Record:

```text
who/what triggered invalidation
tenant and affected entity/region
source transaction/migration ID
time/commit watermark
nodes or cache generation updated
outcome/error/retry
verification evidence
```

Never log full financial/PII payloads or credentials.

### 44.6. Operational Dry Runs

For multi-row migrations, run read-only dry-run queries to count affected IDs/regions and estimate invalidation load. Avoid running DML followed by `ROLLBACK` as a production "dry run" if triggers/locks/side effects cause impact; use staging or query-plan checks instead.

### 44.7. Runbook Warning

If a DB script commits successfully while invalidation fails, report **`PARTIAL_OPERATIONAL_COMPLETION`** rather than claiming the source change rolled back. Continue retrying or disable read caching and update incident status.

## 45. Practice Exercises

### Exercise 1 — Classifying Caches

An app has:

```text
EntityManager request scope
Hibernate L2 Product region
Hibernate query cache active products
Spring @Cacheable ProductView in Redis
Browser cached GET /products/42
```

`Product#42`'s price changes in the DB. Build a table showing which caches can go stale and how to refresh each. Explain why a single `em.clear()` does not solve all of them.

### Exercise 2 — L1 Stale State

Create `EntityManager` A and read `Product#42`. On JDBC connection B, update/commit the price. Call `find` again on A. Explain the identity map, then use `refresh` in an appropriate transaction/isolation to observe the new price.

### Exercise 3 — Pending Changes and `clear`

Inside an EM holding an unflushed `product.changePrice(...)`, call `em.clear()`. What can happen to the local change? Propose how to verify the application does not lose data when clearing.

### Exercise 4 — Single-Entity L2 Eviction

Write a Java method calling:

```java
emf.getCache().evict(Product.class, productId);
```

Then read `Product` using another EM. Explain why an earlier EM that already loaded it may still stay stale.

### Exercise 5 — Region-Level Eviction

A migration updates 500,000 `Product` rows without saving exact IDs. Compare `evict(Product.class)`, `evictAll()`, and bumping a catalog cache generation. Pick the option minimizing collateral impact on other cache domains.

### Exercise 6 — `contains` Does Not Prove Freshness

`Cache.contains(Product.class, 42L)` returns true. What does this tell you, and what conclusions **cannot** be drawn about price freshness?

### Exercise 7 — Bypassing L2

Write a JPA `find` with `jakarta.persistence.cache.retrieveMode=BYPASS`. If the entity is already managed in the same EM's L1, is a DB query guaranteed? Design a test differentiating both cases.

### Exercise 8 — Aggregate Query Cache

A cached query `count(Product where status=ACTIVE)` returns 200. External SQL flips 30 rows to `DISCONTINUED` and commits. Design invalidation for the query region, not just `Product` entity instances.

### Exercise 9 — Collection Membership

SQL moves `Product#42` from `Category#5` to `Category#7`. List entity, old/new collection, and query/DTO caches requiring attention. Write a post-commit test checking both categories.

### Exercise 10 — App Cache Untouched by JPA Evict

`@Cacheable(productDetails)` caches `ProductView` in Redis. Calling JPA `evict(Product.class, 42L)` still returns the old price on API requests. Implement invalidation via Spring `CacheManager` using a tenant-scoped key.

### Exercise 11 — Tenant Keys

Two tenants share `productId=42`. Design cache keys preventing collisions and write a test verifying Tenant A never reads Tenant B's cache even after invalidation/reload.

### Exercise 12 — Evicting Before Commit

Draw a timeline where a writer evicts before commit and a reader repopulates stale data. Explain why this fails to guarantee post-commit consistency.

### Exercise 13 — Evicting After Commit

Draw a timeline showing a stale cache hit during the DB commit→evict window. Define a freshness SLA for product browsing, and state when authoritative reads are required.

### Exercise 14 — Stale Repopulation Race

Use `CountDownLatch` to force:

```text
Reader fetches old DB state
Writer commits + evicts
Reader cache-puts old state
```

Write a test proving naive cache-aside fails, then add generation tokens or version-aware fencing.

### Exercise 15 — Local L2 Across Multiple Pods

Pods A, B, and C each keep local L2 caches. A DBA updates `Product#42`. `evict` runs on A. Why can B/C remain stale? Propose a broadcast/event replay/region approach.

### Exercise 16 — Missed Events on an Offline Node

Node B goes offline while `ProductChanged` fires, then restarts with a persisted local cache. Design startup epoch checks, replay, or TTL/namespace strategies.

### Exercise 17 — Transactional Event Listeners

Write `@TransactionalEventListener(AFTER_COMMIT)` deleting Redis `ProductView`. Test that transaction rollback does not trigger cache deletion on the success path. Explain the crash risk between DB commit and listener execution.

### Exercise 18 — Transactional Outbox

Design an outbox schema, insert `ProductChanged` in the same transaction as `UPDATE`, relay post-commit, and retry when Redis is down. Test zero event loss on process crash post-commit.

### Exercise 19 — Out-of-Order Events

`Product` versions 8 and 9 emit events, yet a subscriber receives v9 before v8. If the subscriber cache-puts payloads instead of evicting, what goes wrong? Design a CAS/`sourceVersion` protocol.

### Exercise 20 — CDC for External Writers

An ERP runs JDBC `UPDATE Products` hourly. Design a CDC/consumer cache invalidation pipeline handling duplicate delivery, lag, tenant scoping, and metrics.

### Exercise 21 — Backfilling 10 Million Rows

A migration must `UPDATE` 10 million rows. Estimate CDC event volume, DB load, and cache misses. Compare per-ID invalidation vs. bulk generation cutover with a rollback runbook.

### Exercise 22 — Rolling Deploy Payload Schemas

v1 uses `ProductView(id, price, status)`; v2 adds `currency`. Design cache schema keys letting v1/v2 coexist without deserialization failures plus invalidation during coexistence.

### Exercise 23 — Expand–Migrate–Contract

Split `products.price` into `base_price` and `currency_code`. Outline the four schema/data/reader cutover phases alongside cache generation and old-node draining plans.

### Exercise 24 — Enum Migration

v1 Java enum has `LEGACY`; v2 has `DISCONTINUED`. SQL converts DB values. Why does cache eviction fail to make v1 read the new value? Propose a release ordering.

### Exercise 25 — Stale Fills from Read Replicas

Primary commits a new price, replica lags 3 seconds, cache evicts post-commit, and a reader loads the old price from the replica and refills Redis. Design routing/watermarks to prevent stale fills.

### Exercise 26 — Negative Caching

The API caches `NOT_FOUND` for `Product#99`. An external `INSERT` creates `Product#99`. Design create/restore invalidation and test GET transitioning from 404 to 200 within SLA.

### Exercise 27 — Soft Deletes and List Caches

`Product#42` is soft-deleted via JDBC. Which cached pages/counts/negative entries must change? On restore, how does cache handling differ from physical `DELETE`?

### Exercise 28 — DB Restore

A DB restores from an older snapshot, rolling `Product` version back from 9 to 7. Why can version-aware writes accepting only higher versions fail? Design a database incarnation/epoch reset.

### Exercise 29 — Price-Fix Runbook

Write an operation scoped to `tenantId+id+expectedVersion`, checking affected rows, committing, publishing durable invalidation, verifying via primary DB/API nodes, and auditing the ticket.

### Exercise 30 — Permission Revocation

A user loses the `ADMIN` role while a permission cache retains it for 5 minutes. Explain why TTL fails strict revocation and design an authoritative permission/session-version protocol.

### Exercise 31 — Lock/Counter Caches on Critical Paths

Checkout reads `Product` price from Redis and stock from local cache. Decide which fields are display-only and which must be validated via primary transactions/locks or conditional `UPDATE`s.

### Exercise 32 — Cache Stampede

`evictAll()` causes 5,000 concurrent misses, exhausting the DB pool. Design targeted purges, prewarming, jittered TTLs, request coalescing, and load shedding; specify metrics to monitor.

### Exercise 33 — Query Cache Pagination

Users browse `ACTIVE` lists sorted by price at 20 products/page. A migration alters `Product#42`'s price/status. Why is evicting only the page containing `Product#42` wrong? Design query/list namespace generations.

### Exercise 34 — Multi-Instance Test

Two app instances share Redis while keeping separate Caffeine/L2 local caches. Seed DB, warm caches on both A and B, run external SQL `UPDATE`, emit events, and assert both nodes return the new price. Add a delayed-delivery case.

### Exercise 35 — Measuring Freshness

Set an SLO of "99.9% of catalog changes reflected within 30s." Select metrics for outbox age, CDC lag, cache generations, primary/API sample diffs, replica watermarks, and incident alerts.

### Exercise 36 — Auditing Cache Maintenance

An admin endpoint can reset catalog caches. Design authentication/authorization, rate limits, scoped key/region allowlists, audit trails, and stampede mitigation.

### Exercise 37 — Release Rollback

Release v2 migrated DB values and wrote `schema-v2` caches, yet must roll back to v1. Design compatibility checks and identify cases where code-only rollback is impossible.

### Exercise 38 — Updates via Stored Procedure

A stored procedure updates `Product`, `CategorySummary`, and `PriceHistory` in one DB transaction. Build a dependency map and event payload avoiding single-entity invalidation only.

### Exercise 39 — Testing Integrity on Event Bus Failure

A `Product` update commits while the Redis eviction relay fails. Assert the event stays pending, retries/replays succeed, the DB is not erroneously rolled back, and sensitive endpoints fall back safely.

### Exercise 40 — End-to-End System Design

Given `Product`/`Inventory`/`UserRole`, PostgreSQL primary + replica, local Hibernate L2, Spring Redis cache, Flyway, and ERP JDBC imports: design cache policies by data criticality, invalidation dependencies, external writer protocols, rolling deploy/backfill/restore runbooks, and integration tests proving correctness.

## 46. Self-Check Questions

**1. Is a cache an authoritative data source?**

No. The database/committed source of truth defines domain state; caches are copies/derived state for reads.

**2. Why can an external SQL `UPDATE` cause JPA to read stale data?**

Out-of-process SQL does not automatically invalidate L1, L2, query caches, or application caches holding old state.

**3. Where does JPA's L1 cache live?**

Inside each `EntityManager`'s persistence context.

**4. Can two `em.find` calls for the same PK within one EM return the exact same object?**

Yes. The persistence context's identity map enforces single-instance identity per JPA semantics.

**5. Does `EntityManager.clear()` clear the L2 cache?**

No. It detaches managed entities in one EM; shared cache is a separate tier.

**6. What can `em.clear()` lose?**

Unflushed pending managed changes can be dropped, so never invoke it arbitrarily mid-transaction.

**7. What does `em.refresh(entity)` do?**

Reloads persistent state for a managed entity per DB transaction/isolation; it can overwrite local unflushed edits.

**8. Does `refresh` bypass snapshot isolation?**

No. Database isolation/snapshot visibility rules still apply.

**9. How does `em.detach(entity)` differ from `clear`?**

Detach targets one entity (with cascade implications), whereas clear detaches all managed state in the EM.

**10. Is `EntityManagerFactory` L2 caching always enabled?**

No. It depends on `SharedCacheMode`, entity cacheability, and provider/backend config.

**11. Does `@Cacheable(true)` automatically create a Redis distributed cache?**

No. It is JPA cache metadata; cache provider and topology must be configured explicitly.

**12. What does `SharedCacheMode.ENABLE_SELECTIVE` mean?**

Shared caching is enabled selectively for entity types marked cacheable per JPA/provider rules.

**13. What is the purpose of `emf.getCache().evict(Product.class, 42L)`?**

Requests removing `Product#42` from the shared JPA cache within that persistence unit/provider scope.

**14. How does `emf.getCache().evict(Product.class)` differ from single-ID eviction?**

It evicts all instances of that entity type from the shared cache—broader scope.

**15. Does `evictAll()` clear Redis, browser caches, and all active L1 contexts?**

No. It operates strictly on the JPA shared cache per contract.

**16. Does `Cache.contains` prove an entry is fresh?**

No. It does not validate data against the current database state.

**17. Does JPA `CacheRetrieveMode.BYPASS` skip L1 managed entities?**

Do not assume so; bypass targets the shared cache, while L1's identity map can still return managed instances.

**18. Is Hibernate's query cache a portable JPA API?**

No. It is a provider-specific feature.

**19. Does Hibernate's query cache store only entities like L2?**

No. It can cache query results/IDs/scalars depending on provider/version.

**20. Why can external SQL break a cached `COUNT` query?**

Aggregate results are not recomputed/invalidated when source tables change outside the invalidation protocol.

**21. Are collection caches identical to entity caches?**

Not quite. Associations/collection memberships can reside in separate regions needing independent invalidation.

**22. Moving a `Product`'s category affects which caches?**

The `Product` entity, old and new category collection memberships, related queries/lists, and DTO read models.

**23. Is Spring `@Cacheable` part of JPA L2?**

No. It is an application-layer cache abstraction backed by Redis/Caffeine/etc. per `CacheManager`.

**24. Does evicting `Product#42` from JPA L2 delete `ProductView` in Spring Redis?**

Not by default; the application cache must be invalidated separately.

**25. Does clearing local Caffeine cache on pod A clear pod B?**

No, unless a dedicated coherence/broadcast protocol is present.

**26. Does a shared Redis cache solve every stale-data problem?**

No. L1/L2 local caches, query caches, read replicas, stale repopulation, and serialization compatibility still matter.

**27. Why do cache keys typically need a tenant ID?**

To isolate data scope, prevent collisions/cross-tenant leaks, and match authorization contexts.

**28. Should a `tenantId` from a request be trusted blindly in cache keys?**

No; verify the authorized tenant scope first.

**29. What is negative caching?**

Caching "not found / nonexistent" results to absorb repeated misses.

**30. How can an external `INSERT` break negative caching?**

The cached `NOT_FOUND` key keeps returning 404 even after the DB row exists.

**31. Does `@Version` automatically invalidate L2 on every external SQL `UPDATE`?**

No. It primarily protects optimistic writes when external writers follow the version protocol; invalidation is separate.

**32. What is the risk if an external writer skips bumping the version?**

Stale managed writers can miss the external change and overwrite newer state depending on mapping/update SQL.

**33. Does bumping version via SQL guarantee cached reads are fresh?**

No. Caches can still return old versions/prices until invalidated or bypassed.

**34. Why must version-bumping DB triggers be designed carefully?**

They can clash with JPA provider version management, causing double increments or false optimistic failures.

**35. Why avoid evicting before commit?**

Concurrent readers can miss cache, read old DB state, and repopulate stale entries before the writer commits.

**36. Does post-commit eviction completely eliminate stale windows?**

No. Delivery latency and races with in-flight readers populating stale data post-eviction still exist.

**37. What does `@TransactionalEventListener(AFTER_COMMIT)` provide?**

Runs a handler after the transaction commit phase per Spring semantics, suited for best-effort post-commit invalidation.

**38. Do `AFTER_COMMIT` listeners survive process crashes?**

No; if the process dies between DB commit and listener execution, eviction is lost.

**39. What weakness does a transactional outbox solve?**

Persists change events in the same DB transaction as business updates so a relay can retry after crashes.

**40. Does an outbox guarantee strong consistency between DB and Redis?**

No. Delivery/invalidation still lags asynchronously even though the event is durable.

**41. Why can outbox events be delivered twice?**

At-least-once delivery—crashing after publishing before marking published; consumers require idempotency.

**42. Why does event ordering matter when cache-putting payloads?**

An older delayed event arriving after a newer one can overwrite fresh entries without version/fencing guards.

**43. What is CDC?**

Change Data Capture extracts committed database changes via transaction logs or equivalents for downstream systems.

**44. Does CDC automatically know cache business dependencies?**

No. It reports source changes; the application maps them to affected keys/regions/read models.

**45. How does CDC lag affect caching?**

Cache invalidation happens later than DB commit, widening the staleness window.

**46. How do versioned namespaces help during rolling deploys?**

They isolate cached payload formats/generations so old and new releases do not misread incompatible formats.

**47. Are schema version and entity version the same thing?**

No. One defines cached object format; the other tracks row concurrency state.

**48. Why drain old nodes before a strict cache cutover?**

Old readers/writers may repopulate legacy caches or rely on obsolete formats/source semantics.

**49. What does expand–migrate–contract accomplish?**

Preserves compatibility during zero-downtime schema/data migrations so older releases do not break on new schemas.

**50. Does cache eviction fix old code unable to read a new enum value?**

No. Code/schema compatibility must be handled at the application and deployment layers.

**51. Why verify source watermarks before prewarming caches post-migration?**

Reading from a lagging replica or mid-migration DB fills the new cache generation with old or mixed state.

**52. Why can a read replica refill stale cache after eviction?**

The replica lacks the committed change, so a cache-missing reader loads the old row from the replica and caches it.

**53. Does a 30-second cache TTL guarantee fresh post-commit reads?**

No. TTL bounds cache age per policy without providing read-after-write linearizability.

**54. Can a DB restore decrease `@Version`?**

Yes. Restored snapshots can hold lower versions than cached entries previously recorded.

**55. Why use database incarnations/cache epochs after a restore?**

To distinguish keys from an older DB history and prevent serving state from a superseded timeline.

**56. Should Redis `KEYS *` be a standard production purge command?**

No. It risks blocking/overloading Redis and over-purging; prefer targeted eviction or namespace strategies.

**57. Does a high cache hit rate prove correctness?**

No. A cache can hit stale data very fast.

**58. What metric measures invalidation delay?**

Elapsed time from DB commit/source watermark until cache keys/regions/generations reflect updates on read paths.

**59. Why are paginated list queries harder to invalidate than single entity details?**

Status/price/sort updates shift membership, ordering, page boundaries, and total counts across many pages.

**60. Can large data migrations cause cache stampedes?**

Yes. Broad evictions spike miss rates and overload DBs/pools without traffic/warmup planning.

**61. Should inventory caches drive checkout stock deduction?**

No if stale reads risk overselling; use an authoritative DB concurrency protocol or proven consistent mechanism.

**62. What risk comes from a stale `ADMIN` permission cache after revocation?**

Privileges remain usable unintentionally; use stronger revocation consistency than long TTLs.

**63. What must tests verify when external SQL modifies entities?**

Committed DB state, L1/L2/query/app cache responses, and targeted eviction/bypass paths—not just SQL row counts.

**64. How do multi-node tests differ from single-node tests?**

They test cluster invalidation distribution, local near-caches, offline-node replay, and release coexistence.

**65. If cache invalidation fails post-commit, can you roll back the DB?**

Not merely for cache failure; the DB transaction already committed. Retry/repair/bypass and log an operational incident.

**66. When is disabling caching the right call?**

When data mutates rapidly via uncontrolled external writers, strong freshness is required, or coherence cost outweighs gains.

**67. Must every cached dataset share the same SLA?**

No. Product previews, permissions, financial decisions, and analytics have distinct consistency/freshness needs.

**68. Why must event consumers authenticate producers?**

To prevent spoofed invalidation events, eviction DoS, or cross-tenant interference.

**69. Is a migration complete as soon as SQL `COMMIT` succeeds?**

Not necessarily. Verify data accuracy, cache propagation, replicas/derived stores, app compatibility, and SLOs.

**70. Most important operational rule?**

**Every external data change requires a plan to refresh the right cache tiers, across the right nodes, after commit, with freshness verification and safe fallbacks if invalidation lags or fails.**

## 47. Operational Checklist for JPA Caches During Data Changes

### 47.1. Identify Data and Change Sources

1. Which data changed? Entities/IDs, tables/columns, associations, aggregate dependencies?
2. Is the source of truth the primary database, a ledger, or another system?
3. Is the writer a JPA service, bulk JPQL, JDBC, ETL, DBA SQL, CDC sink, or DB trigger?
4. Does the operation carry proper tenant/owner/authorization scoping?
5. How many rows and which IDs are affected?
6. Has the transaction committed? Are there deferred constraints or rollback risks?
7. Did the external writer uphold `@Version`/audit/`updatedAt` protocols?
8. Do triggers/FK cascades alter additional tables/relationships?
9. Is the data change compatible with currently running code/schemas/cache formats?
10. Are rollback, restore, and snapshot incarnation strategies defined?

### 47.2. Map Cache Topology

11. Do active `EntityManager`s/extended contexts hold stale L1 state?
12. Is JPA L2 enabled, and which entity types are cacheable?
13. Are collection regions/relationships impacted?
14. Is Hibernate query cache or scalar aggregate caching active?
15. Do Spring Redis/Caffeine/Guava caches hold DTOs or method results?
16. Are negative caches (`NOT_FOUND`), list pages, or search/filter/sort caches present?
17. Do HTTP/CDN/browser caches retain old responses?
18. Which nodes hold local caches vs. shared backends?
19. Do keys/regions include tenant, permissions, currency, locale, schema/epoch dimensions?
20. Do read replicas or derived stores lag differently from caches?

### 47.3. Select Invalidation Protocol

21. Can exact entity IDs be evicted?
22. Must old/new parent collections or child entity regions be invalidated?
23. Must query/report regions or application list keys be cleared?
24. For large row sets, are region eviction or namespace epochs better than per-ID events?
25. Does eviction occur post-commit per policy?
26. Are durable outboxes/CDC in place if external writers or after-commit crashes are risks?
27. Do events reach **all** nodes holding local caches?
28. Do consumers handle idempotency, ordering, or version fencing where needed?
29. Is there a stale repopulation race between old readers and eviction?
30. If Redis/event bus fails, do read paths bypass, degrade, or tolerate staleness per SLA?

### 47.4. Deploy and Migrate

31. Can old and new releases read both old and new DB values during the overlap window?
32. Are cache serializers/DTO formats backward- and forward-compatible?
33. Are schema-versioned keys or release namespaces used where required?
34. Have old nodes drained or been fenced off from the new generation?
35. Can backfills produce mixed states and partial commits?
36. Do CDC/outboxes have capacity for migration event bursts?
37. Have cache warmup sources committed and replicas passed watermarks?
38. After broad eviction, can the DB/pool absorb miss stampedes?
39. Do read-critical endpoints revalidate against authoritative sources/transactions?
40. Do restores/PITR bump database incarnations/cache epochs?

### 47.5. Test and Verify

41. Have L1 stale/read-after-refresh tests run under explicit transaction isolation?
42. Have L2 eviction tests run with real cache providers, fresh EMs, and exact regions?
43. Have query cache aggregate/list tests covered external `INSERT`/`UPDATE`/`DELETE`?
44. Have multi-node Redis/local cache tests covered lost/delayed events?
45. Have stale repopulation races and generation fencing been tested?
46. Are tenant authorization and negative cache correctness tests sufficient?
47. Have migration compatibility and code rollback simulations run?
48. Have primary DB vs. API response diffs been verified across multiple nodes?
49. Are replica/outbox/CDC lag and invalidation completion within freshness SLOs?
50. Are error rates, cache misses, DB CPU/pool waits, and p95/p99 latency normal?

### 47.6. Close and Audit

51. Does the migration/runbook log actor, ticket, affected IDs, version, and commit markers?
52. Is there log/ack/retry evidence for invalidation events/keys/regions/generations?
53. Is there proof old cache payloads are no longer read on active traffic paths?
54. Confirmed no old nodes remain using incompatible cache formats?
55. Are alerts active if event lag or stale-read sampling crosses thresholds?
56. Is there a cleanup plan for old generations/keys post-retention?
57. Is DB modification success tracked separately from cache invalidation success?
58. If partially completed, does incident status reflect that accurately?
59. Are follow-ups logged to automate dependency maps/invalidation if manual steps erred?
60. Are consistency/freshness contracts documented for operators and developers?

## 48. References for Project Implementation

Cross-check exact implementation details against your JPA provider and infrastructure versions:

- [Jakarta Persistence specifications](https://jakarta.ee/specifications/persistence/): persistence context, `Cache`, `SharedCacheMode`, `CacheRetrieveMode`, `CacheStoreMode`, and locking semantics.
- [Jakarta Persistence API documentation](https://jakarta.ee/specifications/persistence/): `EntityManager.refresh`, `clear`, `detach`, `EntityManagerFactory.getCache`.
- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html): L2 cache, collection/query cache regions, cache concurrency strategies, provider-specific eviction, and statistics.
- [Spring Framework Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html): `@Cacheable`, `@CacheEvict`, `CacheManager`, proxy behavior.
- [Spring Framework Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and transaction phases.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/): transactions, snapshots, replication, WAL, maintenance SQL, and monitoring.
- [Redis Documentation](https://redis.io/docs/latest/): key expiry, eviction, operational commands, distributed cache concerns.

These links serve as official lookup points; verify against the exact major versions running in your stack. Specifically, **Hibernate APIs and cache implementation details change across versions**, while standard Jakarta Persistence APIs do not mandate cluster eviction or query-region semantics.

## 49. Summary

During deployments or external data modifications, the real problem is not simply "clearing the cache," but **ensuring every read path interprets a single committed state accurately, compatibly with the active app version, and within required freshness bounds**.

Principles to remember:

1. **Distinguish every cache tier:** L1 lives in each `EntityManager`; shared L2 is scoped to persistence units/cache providers; Hibernate query caches, Spring Cache/Redis, HTTP/CDNs, and replicas are separate systems.
2. **Never confuse `clear()` with `evictAll()` or vice versa.** Each API acts on a distinct scope; `clear` can also drop unflushed changes.
3. **`@Version` does not automatically invalidate caches.** External writers must uphold optimistic concurrency protocols if required while cache layers are independently updated or bypassed.
4. **Cache invalidation requires a dependency map.** Changing prices, statuses, or associations affects entities, collection memberships, query results, sorted pages, counts, and DTO caches.
5. **Post-commit eviction still has a stale window and repopulation races.** Eventually consistent protocols need explicit SLAs; critical data may need authoritative reads, locks, version fences, or generation protocols.
6. **After-commit listeners do not survive crashes.** Transactional outboxes/CDC enable recovery/replay, yet do not guarantee strong consistency while delivery remains asynchronous.
7. **Multi-node caches require broadcasts or shared coherence.** Evicting in one JVM does not clear caches on other pods.
8. **Rolling deployments demand compatibility:** data/schema values, cache payload formats, old/new nodes, rollbacks, epoch namespacing, and out-of-order events.
9. **Large migrations need cache impact plans:** batch windows, mixed states, query-region invalidation, CDC lag, stampedes, warmups, and verified source watermarks.
10. **Read replicas can turn fresh caches stale again.** Never populate shared caches from replicas below business freshness requirements.
11. **Database restores must reset data incarnations.** Never rely solely on monotonic per-row versions if PITR can roll versions backward.
12. **Protect tenants and permissions in cache keys and invalidations.** Stale or colliding keys risk data leaks and privilege escalation.
13. **Measure both correctness and performance:** cache hit rates, lag, stale-read sampling, primary DB/API diffs, error rates, DB load, and latency.
14. **For overly sensitive data, skipping caching can be the best design.** A cache lacking reliable invalidation carries higher risk than its latency gain justifies.
15. **A runbook completes only after verified state reaches the appropriate read paths**, not immediately after SQL `COMMIT` or a Redis `DEL`.

### 49.1. Practical Operational Workflow

```text
Data change request / deployment
               |
               v
       Identify source of truth
               |
               v
     Map affected tables / entities
               |
               v
   Map L1/L2/query/DTO/client caches
               |
               v
  Select consistency & freshness budget
               |
               v
   Choose ID / region / epoch strategy
               |
               v
   Plan old/new code + schema versions
               |
               v
       Run authorized DB change
               |
               v
        COMMIT + source watermark
               |
               v
     Durable invalidation / CDC relay
               |
               v
      All cache readers catch up
               |
               v
   Verify primary / replica / API output
               |
               v
    Monitor lag / misses / DB pressure
               |
               v
     Audit and close operational change
```

### 49.2. Three Decision Questions

**Question 1 — Which caches could still hold old data?** Look beyond a single `EntityManager`; list shared caches, query results, Redis, node-local state, browsers, and replicas.

**Question 2 — When are readers allowed to see old data?** Without a clear answer, you lack a consistency contract. For checkout prices, permissions, and balances, verify authoritative state directly inside the business decision.

**Question 3 — What does the system do if an invalidation event is delayed or lost?** Rely on durability, retries, epochs, fallbacks, and staleness observability—never hope messages always arrive on time.

> **Operational rule:** *Every data change outside JPA needs a plan to synchronize read paths, not just an SQL statement. A cache entry is trustworthy only when its source, version, scope, and freshness match the business decision being made.*
