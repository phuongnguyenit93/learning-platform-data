# Evicting Cache Data via the EntityManagerFactory Cache API in JPA

In **Jakarta Persistence (JPA)**, querying an entity does not always emit a SQL `SELECT`. An entity already residing in the `EntityManager`'s **persistence context** can be returned directly from first-level memory; an entity stored in the **second-level shared cache** can be reloaded without reading all data from the database.

Caching helps reduce database accesses, especially for read-heavy, write-light data. However, caching also raises an essential question:

> **When a record has changed in the database, how do we remove the stale cached entry so the next read does not keep receiving outdated data?**

JPA provides a standard API:

```java
EntityManagerFactory emf = ...;
Cache cache = emf.getCache();
```

Its core operations include:

```java
cache.evict(Product.class, productId);
cache.evict(Product.class);
cache.evictAll();
```

They allow the application to request **evicting entity data from the second-level cache** bound to an `EntityManagerFactory`. Still, there is a critically important limitation:

> **`EntityManagerFactory.getCache().evict(...)` does not automatically remove managed entities sitting in the persistence context of an already-open `EntityManager`; nor does it write data to the database, commit/roll back transactions, or serve as a standard API to clear every provider-specific query cache or collection cache.**

This lesson belongs to the **Caching** chapter of the **Data Persistence Relational Access ORM JPA** module. We will cover the JPA cache model, each method on `Cache`, selecting eviction scope, combining with `EntityManager.refresh()` and `clear()`, handling after bulk JPQL/native SQL, external system update scenarios, transaction timing, multi-instance environments, performance risks, and practical testing strategies.

---

## 1. Three Data Layers to Distinguish

Before evicting a cache, you must know **where the data resides**.

A JPA application can view three storage layers:

```text
              Application service
                     |
                     v
      +-------------------------------+
      | EntityManager                 |
      | Persistence Context           |
      | First-level cache (L1)        |
      | Managed entities by identity  |
      +-------------------------------+
                     |
           lookup when L1 lacks it
                     |
                     v
      +-------------------------------+
      | EntityManagerFactory          |
      | Shared / Second-level cache   |
      | L2 (if enabled/supported)     |
      +-------------------------------+
                     |
        Cache miss / bypass / reload
                     |
                     v
      +-------------------------------+
      | Database                      |
      | Tables, columns, indexes,     |
      | constraints                   |
      +-------------------------------+
```

These three layers **do not share the same lifecycle or scope of impact**.

| Layer | Owner | Typical Scope | Related Tools |
| --- | --- | --- | --- |
| **Persistence context / L1** | `EntityManager` | One unit of work or one EntityManager | `find()`, `contains()`, `clear()`, `detach()`, `refresh()` |
| **Shared cache / L2** | `EntityManagerFactory` and provider | Shared across multiple EntityManagers of the same factory, per config | `EntityManagerFactory.getCache()` |
| **Database** | DBMS | Durable data and transactions | SQL DML, constraints, commit/rollback |

In JPA, L1 is a fundamental property of the persistence context. L2 is **optional** and depends on shared cache mode, configuration, provider, and the corresponding cache mechanism.

### 1.1. L1 Example

```java
Product first = em.find(Product.class, 101L);
Product second = em.find(Product.class, 101L);

System.out.println(first == second);
```

Within the same persistence context, one entity identity is represented by one managed instance; for the same ID, `find()` typically returns the already-managed instance without constructing a separate object from the database.

At this point **L1 governs returning the entity**, regardless of whether the second-level cache holds an entry.

### 1.2. L2 Example

Suppose:

```text
EntityManager #1:
    find(Product#101)
    -> database load
    -> provider may store in shared cache
    close()

EntityManager #2:
    find(Product#101)
    -> if L2 has an eligible entry
    -> provider can reuse cached data
```

Two different EntityManagers do not share L1's **managed object instance**. L2 typically stores **cached data** in a provider-managed form, and the provider uses that data to reconstitute an entity in the new persistence context.

This is the mechanism that helps multiple reads cut SQL when caching is appropriate.

### 1.3. L2 Is Not Necessarily Enabled

Do not assume that:

```java
emf.getCache()
```

means every entity is automatically cached.

Caching depends on:

- The persistence unit's shared cache mode.
- `@Cacheable` and mapping metadata.
- The provider's L2 configuration.
- Cache implementation/regions.
- Entity/association types.
- Cache state at access time.

**If the shared cache does not cache that entity, `evict(...)` may produce no observable change in SQL counts.**

## 2. Where Does the Cache API Come From?

JPA defines the `jakarta.persistence.Cache` interface.

```java
import jakarta.persistence.Cache;
import jakarta.persistence.EntityManagerFactory;

EntityManagerFactory emf = ...;

Cache cache = emf.getCache();
```

`Cache` is a **factory-level shared interface**, not an object belonging to a single `EntityManager`.

### 2.1. Important Operations

| API | Purpose | Scope |
| --- | --- | --- |
| `contains(Class<?> cls, Object primaryKey)` | Asks whether the cache holds data for the entity of that type and ID | One entity |
| `evict(Class<?> cls, Object primaryKey)` | Requests removing a specific entity from the cache | One entity |
| `evict(Class<?> cls)` | Requests removing cached entities of the given type | One entity type |
| `evictAll()` | Requests removing all cached entities within cache scope | Entire entity cache of the factory |
| `unwrap(Class<T> cls)` | Accesses provider-specific object/API when supported | Provider-dependent |

**Note:** `unwrap(...)` couples code to the provider when using extensions. This chapter prioritizes standard eviction methods first.

### 2.2. Direct Example

```java
Cache cache = emf.getCache();

boolean cached =
    cache.contains(Product.class, 101L);

cache.evict(Product.class, 101L);

cache.evict(Product.class);

cache.evictAll();
```

These are **three distinct eviction granularities**, not three mandatory sequential steps.

In a real application, if only Product#101 needs removal, **only call**:

```java
cache.evict(Product.class, 101L);
```

Do not also call `evict(Product.class)` or `evictAll()` just "to be safe" without a clear business reason.

## 3. Illustrative Product Entity Model

Suppose a catalog service manages products:

```java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
@Cacheable
public class Product {

    @Id
    private Long id;

    @Column(nullable = false, length = 150)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @Version
    private Long version;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }

    public Long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must not be negative"
            );
        }

        this.price = newPrice;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Product name is required"
            );
        }

        this.name = newName;
    }
}
```

`@Cacheable` is standard JPA metadata regarding shared caching. Yet **the annotation's presence does not guarantee the provider enabled L2 or that cache entries will definitely appear**.

### 3.1. Illustrative Schema

PostgreSQL example:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL
);
```

`@Version` allows the provider to use the version for optimistic concurrency control when updating entities via the regular managed-entity path.

**Cache eviction and version checking are two separate mechanisms**:

- `@Version` protects against updates based on stale versions.
- `Cache.evict(...)` requests not reusing a given cache entry on eligible reads.

Eviction does not auto-increment versions and does not replace transaction consistency.

## 4. Evicting One Entity: evict(Class, primaryKey)

This is the narrowest option in the standard API.

```java
Cache cache = emf.getCache();

cache.evict(Product.class, 101L);
```

Meaning: requests removing shared cache data for `Product` with primary key `101L`.

### 4.1. When Is It Appropriate?

- One specific product was changed outside JPA.
- A record was just updated by a batch job and the application knows the ID.
- An ingestion system reports a change to Product#101.
- An admin task needs to refresh one specific entity.
- A native/bulk DML operation may have affected an identified ID.

### 4.2. Class and ID Must Match

```java
cache.evict(Product.class, 101L);
```

differs from:

```java
cache.evict(Product.class, "101");
```

if the entity's Java primary key is `Long`.

Do not assume the provider converts arbitrary Strings into numeric IDs. Use the exact type and key matching the JPA entity identity.

### 4.3. Entities with Composite Primary Keys

Example entity with `@EmbeddedId`:

```java
@Embeddable
public class InventoryBalanceId
        implements java.io.Serializable {

    private Long warehouseId;
    private Long productId;

    // Appropriate constructors, equals, and hashCode.
}
```

```java
@Entity
public class InventoryBalance {

    @EmbeddedId
    private InventoryBalanceId id;

    // ...
}
```

Eviction uses the **key object**:

```java
InventoryBalanceId id =
    new InventoryBalanceId(/* warehouseId, productId */);

emf.getCache().evict(InventoryBalance.class, id);
```

The snippet above is a structural example; constructors and ID class implementations must be properly defined per JPA before use. Do not pass only `warehouseId` if true identity comprises both warehouse and product.

### 4.4. Do We Need to Call contains() First?

You can check:

```java
Cache cache = emf.getCache();

if (cache.contains(Product.class, 101L)) {
    cache.evict(Product.class, 101L);
}
```

but **it is usually unnecessary**. `evict(...)` can be called directly without checking first just to decide whether to evict.

Moreover, there is a race condition:

```text
Thread A: contains(Product#101) -> false
Thread B: populates cache Product#101
Thread A: skips evict
```

Or:

```text
Thread A: contains(Product#101) -> true
Thread B: evicts Product#101
Thread A: evicts again
```

Thus, `contains()` is neither a synchronization lock nor an atomic **check-and-evict** guarantee. When the real goal is invalidation, **call evict directly**.

## 5. Evicting an Entire Entity Type: evict(Class)

```java
Cache cache = emf.getCache();

cache.evict(Product.class);
```

Meaning: requests removing cached data of entity type `Product`.

### 5.1. When Is Evicting the Whole Type Needed?

- A batch update modifies many Products without keeping the ID list.
- A pricing calculation change affects many products.
- A catalog import updates a broad set of records.
- Affected keys cannot be reliably identified.

### 5.2. Why Is It Costlier Than Evicting by ID?

An entity type may have hundreds of thousands of cache entries. After removing them, subsequent requests must reload from the database or corresponding source. The consequence can be **a surge in cache misses**, sudden database load spikes, and higher latency.

If only 12 out of 100,000 products changed and the app knows the IDs, calling:

```java
for (Long productId : changedProductIds) {
    cache.evict(Product.class, productId);
}
```

normally has a much narrower blast radius than `cache.evict(Product.class)`.

### 5.3. Does It Affect Subclasses?

With inheritance mappings and provider cache regions, cache organization details can be complex. Do not assume from `evict(BaseEntity.class)` that **every cache entry across all subtypes/regions** was cleared as expected in every provider/version.

When an application uses entity inheritance, verify entity types and provider-specific cache region mappings to pick the right eviction scope.

## 6. Broadest Eviction: evictAll()

```java
Cache cache = emf.getCache();

cache.evictAll();
```

This is the strongest option among standard eviction methods on `jakarta.persistence.Cache` for entity caches.

### 6.1. When to Consider It?

- A migration or import modifies multiple entity types.
- A cache consistency incident leaves affected keys unknown.
- An intentional operational task to flush most entity entries.
- A major sync from another system after confirming commit.

### 6.2. Why Not Call It Frequently?

`evictAll()` can:

- Wipe out most of the accumulated cache hit ratio.
- Force the database to serve many repeated queries.
- Trigger a **cache stampede** when many requests load popular entities simultaneously.
- Increase CPU, network, and heap churn while caches warm back up.
- Degrade response times right after invalidation events.

It is not a "cleanup" operation to run at the end of every HTTP request.

### 6.3. evictAll Does Not Clear Every Cache in the System

Other components may exist:

```text
EntityManagerFactory
    |
    +-- Standard JPA entity L2 cache
    |
    +-- Provider-specific query result cache
    |
    +-- Provider-specific collection regions
    |
    +-- Application Caffeine/Redis cache
    |
    +-- HTTP/CDN cache
```

`Cache.evictAll()` **is not a standard API to clear all of these cache layers**. Hibernate/EclipseLink-specific caches, Spring `@Cacheable`, Redis, or CDNs have independent invalidation contracts.

If the goal is synchronizing the entire caching system, identify **each layer** and its own mechanism.

## 7. What Does Cache.contains() Actually Tell Us?

```java
boolean present =
    emf.getCache().contains(Product.class, 101L);
```

`contains` asks whether **the cache associated with EntityManagerFactory** holds data for the entity with that type and key.

### 7.1. It Does Not Check L1

```java
boolean managed = em.contains(product);
```

and:

```java
boolean inL2 =
    emf.getCache().contains(Product.class, product.getId());
```

are two different questions:

| Check | Meaning |
| --- | --- |
| `em.contains(entity)` | Is that entity instance currently managed in `em`'s persistence context? |
| `cache.contains(Entity.class, id)` | Does the shared cache hold corresponding data per the Cache API? |

An entity may:

- Be in L1 but not in L2.
- Be in L2 but not yet in the L1 of a newly created EntityManager.
- Be in both.
- Be in neither, even though the row still exists in the database.

### 7.2. contains() Does Not Guarantee Freshness

If `contains(Product.class, 101L) == true`, it does not state:

- The entry is definitely fresh compared to the database.
- When the entry was created.
- Whether the cached version equals the latest version.
- Whether the next query is guaranteed a cache hit.
- Whether the caller's L1 sees the same value.

`contains()` is only a signal of **cache presence** per provider capability, not a consistency check against the database.

### 7.3. contains() Is Not a Performance Metric

Even if `contains()` returns true, a `find()` might retrieve from L1 without consulting L2. If the provider does not cache that entity, `contains()` may be false while the system still runs properly.

To measure L2 performance, use appropriate provider/database statistics/logs/metrics rather than counting `contains()` calls.

## 8. Most Important: Evicting L2 Does Not Remove Managed Entities from L1

Suppose:

```java
EntityManager em = emf.createEntityManager();

Product product1 =
    em.find(Product.class, 101L);

// Evict corresponding L2 entry.
emf.getCache().evict(Product.class, 101L);

// Same EntityManager:
Product product2 =
    em.find(Product.class, 101L);

System.out.println(product1 == product2);
```

Within the same persistence context, `product2` can still be **the exact managed instance `product1`**. The EntityManager is not required to re-query the database merely because the shared cache entry was evicted.

### 8.1. Diagram

```text
EntityManager A (L1)
   Product#101, price=100
          |
          | emf.getCache().evict(Product.class, 101)
          v
Second-level cache:
   Product#101 entry removed
          |
          | em.find(Product.class, 101)
          v
EntityManager A still keeps Product#101 managed
   -> can return price=100 from L1
```

This is the most common reason developers remark:

> "I called evict yet the query still returns old data."

In reality, **evict affected L2**, while the stale data sat in L1.

### 8.2. refresh() and clear() Solve Different Problems

`EntityManager.refresh(entity)` and `EntityManager.clear()` belong to the persistence context API.

| Operation | Primary Target | Scope |
| --- | --- | --- |
| `emf.getCache().evict(Product.class, id)` | Removes shared entity cache entry | L2 |
| `em.refresh(product)` | Refreshes managed entity state from database per JPA semantics | Entity in L1; L2 impact depends on fetch/store strategy |
| `em.clear()` | Detaches all managed entities from persistence context | L1 of one EntityManager |
| `em.detach(product)` | Detaches one entity instance | L1 of EntityManager |
| `em.close()` | Closes application-managed EntityManager | Ends EM scope |
| `em.flush()` | Synchronizes pending changes with database | Transaction, **not cache eviction** |

### 8.3. Do Not Equate clear and cache.evictAll

```java
em.clear();
```

does not mean other EntityManagers are cleared or L2 is evicted.

Conversely:

```java
emf.getCache().evictAll();
```

does not mean every open EntityManager detaches all its objects.

### 8.4. Refreshing a Managed Instance

```java
Product product = em.find(Product.class, 101L);

// Suppose the database change was committed externally.
em.refresh(product);
```

`refresh()` requests syncing entity state with the database per JPA, yet requires care:

- The entity must be managed.
- A transaction may be required depending on EntityManager type/lock mode.
- Local unsaved changes can be overwritten.
- The provider may throw an exception if state/lock/version forbids refreshing.
- Other EntityManagers' L2/query caches **are not implicitly invalidated everywhere** just by refreshing one entity.

When handling a transaction error or optimistic conflict, **do not use refresh to salvage a rollback-only transaction**.

### 8.5. When to Choose a New EntityManager?

For a read flow that must guarantee not reusing an old L1, opening a **fresh EntityManager** after updates commit and L2 policies are addressed is usually clearer:

```java
emf.getCache().evict(Product.class, 101L);

try (EntityManager fresh = emf.createEntityManager()) {
    Product reloaded = fresh.find(Product.class, 101L);
    // Read data inside the fresh persistence context.
}
```

Depending on the Jakarta Persistence version, `EntityManager` implements `AutoCloseable`, allowing try-with-resources; for container-managed EMs, follow container lifecycle and do not close an EM injected via `@PersistenceContext`.

When needing to **read directly from the database rather than L2**, you can combine cache retrieve modes as shown next.

## 9. Three Easily Confused APIs: evict, refresh, and clear

A quick mnemonic:

```text
evict (Cache API) :
    "Stop keeping this cached entity in shared L2."

refresh (EntityManager API) :
    "Reload this managed entity from the database."

clear (EntityManager API) :
    "Stop managing all entity instances currently
     held in this persistence context."
```

### 9.1. Scenario Needing Only evict

An external batch job committed changes to Product#101. The application knows the ID and new requests will use fresh EntityManagers.

```java
emf.getCache().evict(Product.class, 101L);
```

This is a reasonable step to prevent future reads from reusing the old L2 entry, if the entity is shared-cached.

### 9.2. Scenario Requiring L1 Handling

A long-lived service already holds managed Product#101. An external writer just updated the database.

```java
cache.evict(Product.class, 101L);
```

is not enough for state inside the service to update immediately. An intentional choice is needed:

- `refresh(product)` if continuing to use the managed instance and safe refresh applies.
- `detach(product)` or `clear()` then reload appropriately.
- End the old scope and open a fresh EntityManager.

### 9.3. Do Not clear Before flush When Pending Changes Exist

Incorrect:

```java
product.changePrice(newPrice);
em.clear();
```

If not yet flushed/committed, detaching can drop changes in the managed object instead of writing them as intended.

For write workflows, verify transaction state before choosing refresh/clear. These methods do not replace completing or rolling back a transaction.

## 10. Relationship Between Second-Level Cache and Shared Cache Mode

JPA configuration determines which entities are **eligible** for the shared cache.

`persistence.xml` may contain:

```xml
<persistence-unit name="catalogPU">
    <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
</persistence-unit>
```

This snippet illustrates an element inside a persistence unit; a complete `persistence.xml` also includes namespaces, provider/database, and other settings.

Standard modes include:

| Shared Cache Mode | General Semantics |
| --- | --- |
| `ALL` | Caches all entities, unless excluded per standard rules. |
| `NONE` | Does not request shared caching of entities. |
| `ENABLE_SELECTIVE` | Only entities explicitly declared cacheable are cached. |
| `DISABLE_SELECTIVE` | Shared cache is used except for entities declared non-cacheable. |
| `UNSPECIFIED` | Leaves behavior to provider and default configuration. |

### 10.1. @Cacheable

```java
@Entity
@Cacheable(true)
public class Product {
    // ...
}
```

or:

```java
@Entity
@Cacheable(false)
public class AuditEvent {
    // ...
}
```

`@Cacheable` conveys intended metadata under shared cache mode; it does not force the application to call eviction after every change.

### 10.2. What If Cache Is Disabled?

If the persistence unit does not use L2, calling:

```java
emf.getCache().evict(Product.class, 101L);
```

may have no useful cache entries to evict. Do not force a "cache hit" merely because this lesson covers the eviction API.

### 10.3. Do Not Use the Cache API to Enable L2

`Cache.evict(...)` only handles invalidation. It **does not turn on caching** if the provider is unconfigured. To use L2, configure shared cache mode and an environment-appropriate cache provider/region.

## 11. Cache Retrieve/Store Modes for a Single Read

JPA provides standard enums and hints for per-operation cache behavior:

- `CacheRetrieveMode.USE`.
- `CacheRetrieveMode.BYPASS`.
- `CacheStoreMode.USE`.
- `CacheStoreMode.BYPASS`.
- `CacheStoreMode.REFRESH`.

Distinguish **a cache hint on one read operation** from **global eviction of a shared cache entry**.

### 11.1. BYPASS on Read

Example:

```java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.EntityManager;

Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

Product product = em.find(
    Product.class,
    101L,
    hints
);
```

This snippet requires `java.util.Map`. `CacheRetrieveMode.BYPASS` requests not using the shared cache to retrieve data in that operation.

**Important:** If Product#101 is already managed in **that same EntityManager**, `find()` can still return the instance from L1. Bypassing the shared cache **does not turn `find()` into a query that always bypasses L1**.

### 11.2. BYPASS Is Not Evict

```text
BYPASS:
    The current read does not use L2 to retrieve state.

EVICT:
    Removes the L2 entry so subsequent related accesses
    stop reusing that entry.
```

A BYPASS query does not necessarily remove the old entry from the shared cache. If the cache entry is already stale and broader invalidation is needed, consider store/refresh policies and `evict` appropriately.

### 11.3. REFRESH Store Mode

Example read aiming to update the shared cache from the database:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);

Product product = em.find(
    Product.class,
    101L,
    hints
);
```

`CacheStoreMode.REFRESH` requests refreshing cache data per the hint semantics, yet should not be misread as:

- Forcing every managed instance in other EntityManagers to change instantaneously.
- Refreshing all provider-specific query caches.
- Preventing other transactions from racing with the read.
- Auto-committing pending changes.

### 11.4. Selection Matrix

| Goal | Suitable API |
| --- | --- |
| Remove one stale L2 entity | `Cache.evict(Entity.class, id)` |
| Remove all cached instances of an entity type | `Cache.evict(Entity.class)` |
| Remove all factory cached entity data | `Cache.evictAll()` |
| Skip L2 retrieval for this read | `CacheRetrieveMode.BYPASS` |
| Intentionally refresh managed data from DB | `EntityManager.refresh(entity)` |
| Drop existing managed state of an EM | `EntityManager.clear()` or `detach()` |

## 12. When Does JPA Manage Cache Consistency Automatically?

An entity modified through normal management:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();

Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("120.00"));

tx.commit();
```

In a supported cache configuration honoring the provider contract, JPA/the provider is responsible for coordinating modified entity data with its cache mechanism. **There is no need to add `evict(Product.class, 101L)` to every `persist`, `merge`, or dirty-checked write simply because L2 is enabled.**

### 12.1. Avoid Redundant Manual Invalidation

A service:

```java
@Transactional
public void changePrice(long id, BigDecimal price) {
    Product product = em.find(Product.class, id);
    product.changePrice(price);
    emf.getCache().evict(Product.class, id);
}
```

is not necessarily better than letting the provider manage caching for normal entity operations. Calling eviction while the transaction is still open also raises invalidation-timing issues and allows the cache to be repopulated mid-transaction.

Add eviction only when there is a **clear reason**: updates outside the provider, special cache integrations, or provider-specific cases requiring an explicit workaround.

### 12.2. Operations Requiring Closer Attention

Situations prone to desynchronizing caches:

- SQL UPDATE/DELETE executed outside normal managed-entity paths.
- JPQL bulk update/delete.
- Direct native SQL.
- Stored procedures.
- JDBC jobs.
- Other systems writing directly to the database.
- Concurrent ETL/imports.
- Migrations or data-correction scripts.

In these cases, the provider may not know exactly which entity entries changed. **Do not assume every cache is automatically invalidated accurately per ID.**

## 13. After JPQL Bulk UPDATE: Handle Both L1 and L2

JPQL bulk update:

```jpql
UPDATE Product p
SET p.active = false
WHERE p.price < :threshold
```

executed via:

```java
int rows = em.createQuery(
        "UPDATE Product p " +
        "SET p.active = false " +
        "WHERE p.price < :threshold"
    )
    .setParameter(
        "threshold",
        new BigDecimal("10.00")
    )
    .executeUpdate();
```

**Bulk JPQL DML does not synchronize each managed entity in the persistence context like ordinary dirty checking.**

### 13.1. Two Independent Problems

After a bulk UPDATE, there may exist:

1. **Stale L1:** the EntityManager still holds Product objects with old state.
2. **Stale L2 or insufficient invalidation:** the shared cache may retain entries mismatching the new data if the provider does not auto-handle the required scope.

Providers may have automatic invalidation mechanisms for bulk JPQL; exact behavior depends on implementation, query shape, and configuration. Do not automatically conclude every L2 entry is stale on seeing a bulk UPDATE, yet **you must design and verify it**.

### 13.2. Illustrative Workflow

Inside a transaction:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    // Any managed changes must be written before bulk DML.
    em.flush();

    em.createQuery(
        "UPDATE Product p " +
        "SET p.active = false " +
        "WHERE p.price < :threshold"
    )
    .setParameter(
        "threshold",
        new BigDecimal("10.00")
    )
    .executeUpdate();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

After committing successfully, if the provider/architecture requires manual invalidation and IDs are unknown:

```java
emf.getCache().evict(Product.class);
```

If the application continues using the old EntityManager that already loaded Products, handle L1 separately, or close the old scope and open a fresh EM.

### 13.3. Do Not Call clear() Indiscriminately

If the transaction has pending managed changes to preserve, `em.clear()` before flush can drop them.

A safer organization is running batch operations in a **dedicated EntityManager**, finishing the transaction, and closing the EM; new requests use fresh persistence contexts. If clearing mid-transaction is truly needed, understand flush state and effects on other entities.

### 13.4. Why Does Invalidation Timing Matter?

If you evict before the bulk DML transaction commits, another request can cache-miss and load **the unchanged old data** from the database, storing it back into L2.

If you evict after commit, there is still a race window prior to eviction, and providers/cluster caches may enforce different consistency rules.

Thus "evict after commit" is a **generally sensible coordination point**, not proof of atomic consistency between database commit and eviction in every system.

## 14. After Native SQL and Stored Procedures

An application may execute:

```java
em.createNativeQuery(
    "UPDATE products SET price = ? WHERE id = ?"
)
.setParameter(1, new BigDecimal("150.00"))
.setParameter(2, 101L)
.executeUpdate();
```

If the provider does not fully identify which tables/rows changed to refresh caches, L2 risks falling out of sync. A stored procedure can also modify multiple tables unknown to JPA code.

### 14.1. When the Exact ID Is Known

```java
emf.getCache().evict(Product.class, 101L);
```

### 14.2. When Entity Type Is Known, Not IDs

```java
emf.getCache().evict(Product.class);
```

### 14.3. When Multiple Entity Types Change

```java
Cache cache = emf.getCache();

cache.evict(Product.class);
cache.evict(Category.class);
cache.evict(InventoryBalance.class);
```

This scope can be preferable to `evictAll()` if the affected entity types are known.

### 14.4. If a Stored Procedure Updates Related Tables

Suppose:

```text
update_catalog_data()
    |
    +-- UPDATE products
    +-- UPDATE categories
    +-- UPDATE prices
```

You cannot simply evict Product and claim Category cache remains accurate. Identify **which entity types and associations** had their state altered by the procedure.

A strategy may include:

- Defining a contract: "which tables/entities does this routine mutate?"
- After successful commit, publishing invalidation events containing entity types/IDs.
- Handling entity caches and separate cache regions if used.
- Writing integration tests against the real provider/driver.

## 15. External Systems Updating the Database

This is the clearest use case for manual eviction.

Example:

```text
Application A:
    JPA + EntityManagerFactory
    L2 cached Product#101 price=100

External ERP:
    UPDATE products SET price=120 WHERE id=101
    COMMIT

Application A:
    If L2 has not been invalidated,
    new reads can see price=100
```

### 15.1. A Suitable Flow

```text
External writer commits update
            |
            v
Publish change event (productId=101)
            |
            v
Application receives event
            |
            v
emf.getCache().evict(Product.class, 101L)
            |
            v
Future reads from a fresh EM
can reload updated database state
```

### 15.2. Events Can Arrive Late

If the external writer commits at 10:00:00 yet the event arrives at 10:00:03, the application may read stale cache during those three seconds.

Depending on business rules, **eventual consistency** may be acceptable or tighter coordination is required. Manual eviction does not turn distributed event delivery into an atomic database/cache transaction.

### 15.3. Events Can Be Duplicated

A consumer may receive the same event multiple times. Calling:

```java
cache.evict(Product.class, 101L);
```

repeatedly usually remains compatible with "do not retain this entry," though workflows with extra logic beyond eviction must be designed idempotently. Do not rely on "exactly-once delivery" as a correctness requirement.

### 15.4. Event Order Can Be Inverted

A product transitions through versions 5 → 6 → 7. If version 7's event arrives before version 6's, a mechanism putting payloads directly into cache could overwrite newer data with older data.

Pure **eviction** typically depends less on payload versions than direct **cache puts**, yet races among loads, events, and invalidations still need assessment. For strict consistency, version-aware cache keys/entries, transactional messaging, or specialized architectures may be needed.

## 16. Multiple Application Instances and Distributed Caching

A production system may run:

```text
                   Load balancer
                 /      |       \
                v       v        v
             App A    App B    App C
              |        |        |
           EMF/L2   EMF/L2    EMF/L2
                 \     |      /
                    Database
```

Calling:

```java
emf.getCache().evict(Product.class, 101L);
```

on App A **does not automatically ensure** L2 on App B and App C is invalidated if their caches are local/lack proper cluster coordination.

### 16.1. Two Deployment Models

**Per-instance local cache:**

- App A has its own L2.
- App B has its own L2.
- Evicting on A only clears the cache within A's provider/EMF.
- Invalidation events/coordination are needed so B learns of changes.

**Distributed/coherent cache provider:**

- Multiple instances share a cache cluster supporting invalidation or synchronization.
- Behavior still depends on configured consistency mode and topology.
- Key ownership, replication, and failure recovery must be verified.

### 16.2. Do Not Infer Distribution from the Name "Second-Level Cache"

L2 means a cache outside a single EntityManager's persistence context that can be shared within the factory scope. It **is not inherently Redis, does not inherently support cluster invalidation, and does not inherently guarantee linearizable reads**.

### 16.3. When the System Needs Strictly Latest Reads

If a use case requires reading exact data at a transactional point, do not rely solely on asynchronous cache eviction. Consider:

- Transaction isolation.
- Locking/versioning mechanisms.
- Cache bypass with a suitable EntityManager.
- Direct database reads.
- Distributed cache consistency modes.
- Commit and invalidation notification ordering.

Trade-offs among correctness, availability, and performance must be defined by business needs.

## 17. Entity Cache vs. Query Result Cache

A scenario:

```jpql
SELECT p
FROM Product p
WHERE p.active = true
ORDER BY p.name
```

Some providers have a separate **query result cache**, storing ID lists or equivalent query result data. This feature is usually **provider-specific**, not fully controlled by default via `jakarta.persistence.Cache`.

### 17.1. Two Types of Stale Data

Suppose Product#101 flips `active` from true to false.

**Stale entity L2 cache:** Product#101 entity data holds old `active=true`.

**Stale query cache:** the cached "active products" query still includes ID 101 in its result list.

Evicting the Product#101 entity resolves the stale entity entry, yet **does not necessarily remove the ID list from the query cache** across every provider.

### 17.2. Hibernate Caches

Hibernate provides dedicated APIs/configs for query caches and entity/collection regions. Clearing query result caches or collection caches by region may require Hibernate-specific APIs from Hibernate's `SessionFactory`/`Cache`.

Do not label Hibernate-specific calls as **"standard JPA Cache API."** When using extensions, document the provider and version dependency explicitly.

### 17.3. Application Cache Is Yet Another Layer

Spring `@Cacheable` uses `CacheManager`, while Caffeine/Redis have their own key TTL/eviction rules; JPA `Cache.evictAll()` does not automatically clear data in those application caches.

Example:

```text
Controller -> Spring service cache
                   |
                   v
             JPA EntityManager
                   |
                   v
             JPA second-level cache
                   |
                   v
                Database
```

If the Spring service cache holds a stale Product#101 DTO, evicting JPA L2 **does not fix the DTO sitting in Spring cache**.

## 18. Collection Cache and Association Graphs

Suppose:

```java
@Entity
public class Category {

    @Id
    private Long id;

    @OneToMany(mappedBy = "category")
    private List<Product> products;
}
```

A provider may cache:

- Category entity data.
- Product entity data.
- Collection membership of `category.products` in a separate region.
- Query results for related queries.

### 18.1. Evicting Product Does Not Guarantee Evicting Collection Membership

When a Product moves to another Category, the fact that:

```text
Category#10.products contains Product#101
```

may live in a separate provider collection cache.

`Cache.evict(Product.class, 101L)` is not a portable promise that collection memberships of all Categories were invalidated accordingly.

### 18.2. Evicting Category Is Not Cascade Eviction Either

```java
cache.evict(Category.class, 10L);
```

must not be read as automatically evicting all related `Product` entities, regardless of `CascadeType.ALL` or `FetchType.EAGER`.

**Fetching, cascading, and cache eviction are independent mechanisms.**

### 18.3. When Relationships Change

Identify:

- Where foreign keys/memberships changed.
- Which entity cache entries hold related state.
- Which collection regions are cached.
- Whether query caches store related lists.
- Whether the provider auto-invalidates on managed changes.
- If an external writer modified the relationship, what synchronization mechanism must be added.

Do not look at one `cache.evict(Entity.class, id)` call and claim the whole graph is refreshed.

## 19. Simple CacheInvalidationService Pattern

In a Java or Spring application, you can wrap the standard API to give actions clearer names and prevent `evictAll()` abuse.

```java
package com.example.catalog;

import jakarta.persistence.Cache;
import jakarta.persistence.EntityManagerFactory;
import java.util.Collection;
import java.util.Objects;

public final class CatalogCacheInvalidator {

    private final EntityManagerFactory emf;

    public CatalogCacheInvalidator(
            EntityManagerFactory emf) {
        this.emf = Objects.requireNonNull(emf);
    }

    public void evictProduct(long productId) {
        Cache cache = emf.getCache();
        cache.evict(Product.class, productId);
    }

    public void evictProducts(
            Collection<Long> productIds) {

        Objects.requireNonNull(productIds);

        Cache cache = emf.getCache();

        for (Long id : productIds) {
            cache.evict(
                Product.class,
                Objects.requireNonNull(id)
            );
        }
    }

    public void evictAllProducts() {
        emf.getCache().evict(Product.class);
    }

    public void evictAllEntityCache() {
        emf.getCache().evictAll();
    }
}
```

### 19.1. Why Separate a Service?

- Clear intent: "invalidate Product cache."
- Prevents arbitrary layers from calling `evictAll()`.
- Central place to record metrics/audits when invalidations occur.
- Easy to add event fan-out across instances if needed.
- Keeps provider-specific behavior inside infrastructure rather than leaking into domain code.

### 19.2. Do Not Hide Broad Impact

Method names should reflect scope. `evictAllEntityCache()` is vastly broader than `evictProduct(id)`.

Do not write a generic `refreshCache()` method that internally calls `evictAll()` for every request.

### 19.3. The Service Does Not Solve Transaction Timing

Wrapping `Cache` does not guarantee calls run after commit. Callers still must coordinate invalidation timing with the modified data source.

## 20. Spring: Eviction After Transaction Commit

A use case where external/native updates are coordinated in a Spring transaction may need to **fire invalidation only after the transaction commits successfully**.

This can be implemented as:

```java
import jakarta.persistence.EntityManagerFactory;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public void registerEvictionAfterCommit(
        EntityManagerFactory emf,
        long productId) {

    if (!TransactionSynchronizationManager
            .isSynchronizationActive()) {
        throw new IllegalStateException(
            "A Spring transaction synchronization is required"
        );
    }

    TransactionSynchronizationManager
        .registerSynchronization(
            new TransactionSynchronization() {

                @Override
                public void afterCommit() {
                    emf.getCache().evict(
                        Product.class,
                        productId
                    );
                }
            }
        );
}
```

This snippet illustrates Spring infrastructure; it must be invoked in the proper place within an active transaction where transaction synchronization is enabled. Checking synchronization active alone does not prove the transaction is writing to the exact database required by business logic.

### 20.1. What Is Better Than Evicting Before Commit?

If the transaction rolls back, the `afterCommit()` callback will not execute as a successful commit; the application avoids pointless invalidation for changes that never persisted.

### 20.2. What Remains Unsolved?

- There is still a time gap between database commit and the eviction callback.
- The callback can fail after the database already committed.
- Distributed invalidation events can arrive late or be lost.
- Other EntityManagers still hold state in L1.
- Separate query/collection caches may need other mechanisms.

Hence this pattern is a **useful integration technique**, not an atomic distributed transaction spanning database and cache.

### 20.3. For Routine Managed JPA Updates

If an operation only mutates a managed `Product` and the provider already maintains L2 consistency properly, there is no need to register manual eviction callbacks just to duplicate the provider's mechanism. Have a specific requirement before adding manual invalidation.

## 21. Post-Eviction Behavior and Race Conditions

Eviction is a point-in-time cache action. Other transactions may still be loading data concurrently.

Example:

```text
T1: Reader A cache miss, starts SELECT Product#101
T2: Writer B commits price=120
T3: Writer B evicts Product#101
T4: Reader A receives price=100 from an older snapshot
T5: Provider/cache may handle the load result per its own policy
```

If the cache provider lacks proper versioning/coordination, a slow cache fill can reintroduce stale data after eviction.

**Do not treat a manual evict call as absolute proof of linearizability** under concurrent loads and writes.

### 21.1. Ways to Reduce Risk

- Use a cache provider with an appropriate consistency strategy.
- Include versions or timestamps to detect stale state.
- Emit invalidation events from reliable update sources.
- Make invalidation event processing idempotent.
- Consider bypassing cache for flows needing high freshness.
- Test concurrent reads/writes against the real DBMS/provider.

### 21.2. Cases Requiring Stronger Than Eventual Consistency

For example, checkout pricing rules may require **confirming the current price inside the transaction** rather than trusting an L2 catalog cache previously rendered in the UI.

Cached catalogs fit product browsing, while checkout operations must verify state per appropriate invariants and consistency.

## 22. Eviction Breadth and Performance Impact

Three main options:

| Option | Likelihood of Clearing Related Data | Cache Hit Impact |
| --- | --- | --- |
| `evict(Product.class, id)` | One entity entry | Usually smallest |
| `evict(Product.class)` | All Product entity entries | Moderate to large |
| `evictAll()` | All cached entity data within factory scope | Broadest |

### 22.1. Pick the Narrowest Sufficient Scope

When exact IDs are known, prefer ID-based eviction. When changes have unknown IDs yet can be bounded to an entity type, use class-based eviction. Use `evictAll()` only when its rationale and impact are evaluated.

### 22.2. Cache Stampede

After broad eviction, 1,000 requests may simultaneously ask for a very popular Product. Depending on cache strategy, many requests can query the database concurrently and cause a sudden load spike.

Mitigation techniques depend on provider/infrastructure:

- Cache warmup.
- App-tier rate limiting.
- Request coalescing/single-flight.
- TTL and refresh policies.
- Cache partitioning.
- Throttling batch invalidations intentionally.

Standard JPA `Cache` does not provide full APIs for these strategies.

### 22.3. Eviction Does Not Free Database Storage

`cache.evictAll()` is not `DELETE FROM products`. It deletes no rows or schemas and reclaims no database table space. It only affects cached data within the corresponding API scope.

## 23. Timeline Example: Product Modified Outside JPA

Suppose:

```text
Database Product#101:
    price=100, version=3

L2 Product#101:
    price=100, version=3
```

An external job runs and **commits**:

```sql
UPDATE products
SET price = 120,
    version = version + 1
WHERE id = 101;
```

The external writer updated version per the example contract. However, App A may still retain the L2 entry price=100/version=3 without an invalidation signal.

### 23.1. Evict Only the Specific Entry

```java
emf.getCache().evict(Product.class, 101L);
```

### 23.2. Read with a Fresh EntityManager

```java
EntityManager em = emf.createEntityManager();

try {
    Map<String, Object> hints = Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    );

    Product product =
        em.find(Product.class, 101L, hints);

    System.out.println(product.getPrice());
} finally {
    em.close();
}
```

If database transaction, isolation, and external update committed as assumed, the fresh read can pick up price=120. `BYPASS` explicitly expresses not reading state from L2 on this `find`.

Do not extrapolate this result into a promise that every transaction/session immediately sees the same snapshot regardless of isolation or replication lag.

### 23.3. What About an Old EntityManager?

If an old EM already manages Product#101 at price=100, L2 eviction does not change that object.

Close the old persistence context or proactively refresh per business logic and transaction state. Do not keep using the stale value in a sensitive calculation simply because `cache.evict` was called elsewhere.

## 24. Composite IDs, Tenants, and Security

Cache keys must correspond accurately to entity identity.

### 24.1. Composite Primary Key

```java
cache.evict(
    InventoryBalance.class,
    new InventoryBalanceId(3L, 101L)
);
```

This assumes `InventoryBalanceId` has a matching constructor and `equals/hashCode`. Do not replace the key with string `"3-101"` if JPA mapping uses an ID class.

### 24.2. Multi-Tenancy

In a multi-tenant system, the same ID `101` may exist in two tenants. How the provider constructs cache keys/regions may depend on tenant configuration.

Never allow a request to supply arbitrary tenant/keys to evict another tenant's data. Also do not assume `evict(Product.class, 101L)` from one tenant context works "tenant-scoped" across every provider; understand your implementation's multi-tenant cache behavior.

### 24.3. Eviction Is Not Authorization

An internal API taking `entityClass` and `id` that lets callers trigger `evictAll()` creates a performance denial-of-service risk. Expose only necessary invalidation actions with strict access control.

Never expose a public endpoint like:

```text
POST /admin/cache/evictAll
```

without proper authentication, authorization, auditing, rate limiting, and an operational plan.

## 25. The Cache API Does Not Replace Transaction Strategy

Common misconceptions:

> "I evicted before updating, so the next read is guaranteed to see new data."

No. If the update transaction has not committed yet, a reader can re-read old data and put it back into cache.

> "I evicted after updating the entity, so commit isn't needed."

No. Eviction neither saves data nor finishes a transaction.

> "I called evictAll inside a transaction; rollback will restore the cache entries."

There is no standard JPA contract making eviction and database rollback one atomic transaction. **Do not rely on rollback to restore evicted entries.**

> "Already evicted, so an open EntityManager will automatically see the new version."

No. L1 has its own lifecycle.

### 25.1. Operation Distinction Table

| Operation | Writes to Database? | Affects L1? | Affects L2? |
| --- | --- | --- | --- |
| `em.flush()` | Can execute pending DML | Synchronizes managed changes | Provider may coordinate per strategy |
| `tx.commit()` | Completes transaction if successful | Context/lifecycle per EM type | Provider syncs cache per policy |
| `em.refresh(entity)` | Re-reads data from DB per semantics | Refreshes managed instance | Depends on cache strategy/hints |
| `em.clear()` | Does not auto-commit DML | Detaches all managed entities | Does not auto-evict L2 |
| `emf.getCache().evict(Entity.class, id)` | No | Does not auto-detach/refresh | Removes corresponding entity entry |
| `emf.getCache().evict(Entity.class)` | No | Does not auto-clear other EMs | Removes entries of entity type |
| `emf.getCache().evictAll()` | No | Does not auto-clear all EMs | Removes shared cached entity data |

## 26. Testing Cache Eviction Properly

Caching depends on provider and configuration, so integration tests must run against the target DBMS/provider/cache strategy.

### 26.1. Key Test Questions

1. Is the entity type actually cacheable?
2. After reading and closing an EntityManager, did the provider put the entity into L2?
3. How does `cache.contains(...)` reflect the cache state reported by the provider?
4. Does evicting by ID make the corresponding entry disappear?
5. Does evicting by class affect other IDs of that class?
6. Does evictAll affect related entity cache regions?
7. Does an old EntityManager continue holding its managed instance?
8. Does a separate query cache require different invalidation?
9. Do external/native/bulk updates yield fresh reads afterward?
10. Do multiple app nodes receive invalidation properly?

### 26.2. Tests Must Separate Two EntityManagers

Do not write:

```java
Product p1 = em.find(Product.class, 101L);
cache.evict(Product.class, 101L);
Product p2 = em.find(Product.class, 101L);

assertNotSame(p1, p2);
```

Because the same EntityManager can return the same managed instance; that test **misunderstands the scope of Cache.evict**.

### 26.3. Guiding Verification Pattern

```java
Cache cache = emf.getCache();

EntityManager em1 = emf.createEntityManager();
try {
    em1.find(Product.class, 101L);
} finally {
    em1.close();
}

boolean before =
    cache.contains(Product.class, 101L);

cache.evict(Product.class, 101L);

boolean after =
    cache.contains(Product.class, 101L);

System.out.println(
    "Cache before=" + before + ", after=" + after
);

EntityManager em2 = emf.createEntityManager();
try {
    Product p = em2.find(Product.class, 101L);
    // Verify business logic/state against DB fixture.
} finally {
    em2.close();
}
```

This is an **observation pattern**, not a portable unit test requiring `before` to always be true: if L2 is off/does not store Product, `before` can be false.

### 26.4. Do Not Treat SQL Count as the Sole Truth

SQL query counts can be influenced by:

- L1.
- L2.
- JDBC/database caches.
- Separate query caches.
- EAGER associations.
- Batching.
- Auxiliary provider queries.

Cross-check SQL logs against the provider's 2LC hit/miss/put/evict metrics if available, in an isolated test with stable data.

### 26.5. Testing an External Writer

To test genuine L2 staleness:

1. Seed test data and populate the entity into cache if config permits.
2. Use a connection/transaction **outside the managed JPA provider** to update the database.
3. Commit the external write.
4. Observe a fresh EntityManager's behavior before/after invalidation.
5. Verify version/business field values are correct.
6. Test multi-node cases if the product runs multiple instances.

If using `em.createNativeQuery("UPDATE ...")` through the same provider, the provider may detect the modified table and auto-invalidate caches—so that test **is not fully equivalent to an independent external writer**.

## 27. Notes on SQL Bulk DELETE

If a JPQL bulk delete or external job deletes Product#101:

```sql
DELETE FROM products WHERE id = 101;
```

while L2 still holds the old entry, the application can encounter data mismatching the database on the next read unless the cache strategy protects against it.

An ID-based invalidation:

```java
cache.evict(Product.class, 101L);
```

may be required when the external writer commits.

### 27.1. L1 Still Holds the Old Object

An EntityManager opened beforehand may already manage Product#101 and still return it. Evicting L2 does not make JPA automatically turn that managed object into `null`.

### 27.2. Relationships and Foreign Keys

When Product is deleted, a related association cache or query cache may still contain the old membership. Do not evict only Product and claim all Category/Product relationships are updated. Inspect the full data flow and cache regions.

### 27.3. @Version and External DELETE

If a stale managed entity is later updated by old version/ID, the provider may report an optimistic locking failure or related error. Cache eviction does not replace conflict detection at write time.

## 28. Common Mistakes

### 28.1. Using EntityManager.clear() to Clear L2

Wrong. `clear()` only detaches managed objects inside one persistence context.

### 28.2. Using Cache.evictAll() to Clear L1 of All EMs

Wrong. L2 eviction does not automatically remove existing managed instances.

### 28.3. Thinking evict() Executes DELETE SQL

Wrong. It does not delete database rows.

### 28.4. Thinking evict() Auto-Commits Transactions

Wrong. It does not replace `commit()`.

### 28.5. Checking contains() Then Calling evict() as an Atomic Operation

Wrong. There is a race condition between the two calls; just call evict directly.

### 28.6. Thinking contains() == true Proves Data Is Fresh

Wrong. It does not compare against the latest version in the database.

### 28.7. Evicting One ID Expecting All Related Entities to Cascade-Evict

Wrong. Cache eviction is not cascade PERSIST/MERGE/REMOVE.

### 28.8. Evicting Entities While Forgetting Query Cache

Wrong if the provider also caches query results without full automatic invalidation.

### 28.9. Evicting Entities While Forgetting Collection Cache

Wrong if collection memberships are cached in a separate region.

### 28.10. Calling evictAll to Refresh Spring @Cacheable

Wrong. Spring CacheManager has its own API and key space.

### 28.11. Manually Evicting Every Time After a JPA-Managed Update

Unnecessary by default. The provider normally owns cache consistency for managed changes under its contract; redundant eviction lowers cache hits and adds race complexity.

### 28.12. Evicting Before the Writer Commits and Assuming It's Done

Wrong. Another reader can cache-miss and load stale database data.

### 28.13. Assuming afterCommit Eviction Is Atomic with Database Commit

Wrong. There can be race windows or callback failures.

### 28.14. Assuming Eviction on App A Removes Cache Entries on App B

Wrong without distributed cache coherence or appropriate invalidation messaging.

### 28.15. Running evictAll After Every Request

Bad for performance: wipes out L2 benefits and triggers massive cache misses.

### 28.16. Calling refresh() on a Detached Entity

`refresh()` requires a managed entity per JPA semantics; do not use it carelessly instead of merge/find.

### 28.17. Clearing a Persistence Context with Pending Changes Unaware of Consequences

Can discard unsynchronized changes.

### 28.18. Using BYPASS Expecting to Bypass L1

Cache retrieve hints target the shared cache; managed entities can still be returned from the persistence context.

### 28.19. Thinking the Cache API Enables L2 Automatically

No. Shared cache mode/provider configuration determines caching.

### 28.20. Omitting Composite ID/Tenant in the Eviction Key

Can evict the wrong scope or fail to remove the intended entry.

### 28.21. Thinking evictAll Clears Caches of Every EntityManagerFactory in the Process

Each factory has its own cache scope per provider; do not assume one call coordinates all factories.

### 28.22. Using Cache to Solve Dirty Reads/Lost Updates

Wrong tool. Transaction isolation and concurrency issues require corresponding transactions/locking/versions/invariants.

## 29. Practice Exercises

### Exercise 1 — Evicting One Product

The application knows an external job updated Product#200.

**Answer:**

```java
emf.getCache().evict(Product.class, 200L);
```

This is a narrow invalidation for one entity.

### Exercise 2 — Evicting All Products

A batch job updates prices across the entire Product catalog without keeping the exact ID list.

**Answer:**

```java
emf.getCache().evict(Product.class);
```

Subsequent cache miss impact must be evaluated.

### Exercise 3 — Migration Across Multiple Entity Types

A migration changes Products, Categories, and Suppliers.

**Hint:** If the types are known, evict each corresponding class; use `evictAll()` only when broader scope is needed. Check query/collection caches separately.

### Exercise 4 — Stale L1 After Evict

An EntityManager already loaded Product#101. Calling `emf.getCache().evict(Product.class,101L)` and then `em.find(Product.class,101L)` still yields the old instance.

**Answer:** Completely expected because L1 holds it managed. Use refresh/clear/detach or a fresh EntityManager depending on context.

### Exercise 5 — Clearing L2 via clear()

```java
em.clear();
```

**Question:** Are all cached Products in the factory evicted?

**Answer:** No. That is a persistence-context operation.

### Exercise 6 — Cache Contains vs. Entity Managed?

```java
em.contains(p);
emf.getCache().contains(Product.class,p.getId());
```

**Answer:** The first checks whether the instance is managed in L1; the second checks the shared cache entry.

### Exercise 7 — contains() Then evict()

Two threads can interleave adding/removing a cache entry.

**Answer:** Do not rely on check-then-evict for atomicity; call evict directly when an invalidation event arrives.

### Exercise 8 — Bulk Update in the Same EntityManager

A service loads 10 Products then runs a JPQL bulk update changing `active`.

**Answer:** Managed Products can become stale. Handle L1 separately and check the provider's L2 invalidation policy; do not merely evict L2.

### Exercise 9 — External SQL Update

ERP commits a new price, yet the app receives no event for a few seconds.

**Answer:** There is an eventual-consistency window. The Cache API cannot detect external writes on its own; use events/coordination or bypass cache for sensitive cases.

### Exercise 10 — Stale Query Cache

The query cache for "active products" still returns the ID of a newly deactivated product even though Product#101 entity was evicted.

**Answer:** Inspect the provider-specific query cache and its invalidation. `Cache.evict(Product.class, 101L)` does not promise clearing all query results.

### Exercise 11 — Collection Cache

A Product switches Categories; `Category.products` is cached by the provider in a separate region.

**Answer:** Address cache invalidation for collection membership, not just Product entity data.

### Exercise 12 — Multi-Node

Evict Product#101 on App A, yet App B still returns the old price.

**Answer:** Check whether App B uses a local or distributed cache; design invalidation events or an appropriate coherent cache.

### Exercise 13 — CacheStoreMode.REFRESH

A single read wants to bypass the shared cache and refresh cache state.

**Hint:** Use `CacheRetrieveMode.BYPASS` with `CacheStoreMode.REFRESH` via query/find hints, ensuring the EntityManager does not already hold a stale instance in L1.

### Exercise 14 — EvictAll on an API Hot Path

Every catalog page request calls `evictAll()` then `find()`.

**Answer:** Counterproductive if L2 is meant to help. Invalidate when data-change events happen, not on every read.

### Exercise 15 — Transaction Rollback

A service evicts Product#101 before commit, then the update rolls back.

**Answer:** Eviction does not roll back with the database; the entry was removed needlessly, and fill races can happen. Design timing carefully.

### Exercise 16 — Composite ID

Entity InventoryBalance has key `(warehouseId, productId)`.

**Answer:** Evict using the corresponding ID object, not only one component of the key.

### Exercise 17 — Normal Managed Update

Managed `Product` is edited via setter and the transaction commits, with provider L2 operating properly.

**Answer:** Manual eviction is not needed by default; the provider maintains consistency per its contract. Add invalidation only for a specific reason.

### Exercise 18 — Cache Eviction and Version

External SQL updates price without incrementing version, then the application evicts the entity.

**Answer:** Eviction removes the stale cache entry, **yet does not fix the versioning contract**. Other JPA writers still face lost-update risk if external SQL fails to increment version properly.

## 30. Self-Check Questions

**1. Through which API do you access a persistence unit's second-level cache interface?**

`EntityManagerFactory.getCache()`.

**2. Which package does the Cache interface belong to in Jakarta Persistence?**

`jakarta.persistence.Cache`.

**3. Which method evicts one entity with a specific ID?**

`cache.evict(Entity.class, primaryKey)`.

**4. Which method evicts all cached entities of one entity type?**

`cache.evict(Entity.class)`.

**5. Which method evicts all cached entity data of the factory?**

`cache.evictAll()`.

**6. Which method checks whether the shared cache has a corresponding entry?**

`cache.contains(Entity.class, primaryKey)`.

**7. Does Cache.contains() prove freshness?**

No.

**8. How does EntityManager.contains(entity) differ from Cache.contains(Class,id)?**

One checks managed instances in L1; the other checks the shared L2 cache.

**9. Does Cache.evict automatically clear the persistence context?**

No.

**10. Does em.clear() automatically evict L2?**

No.

**11. What is the purpose of em.refresh(entity)?**

Reloads managed entity state from the database per JPA semantics, not clearing all of L2.

**12. Should you call clear when unflushed pending changes exist?**

Exercise extreme caution, as changes may be discarded.

**13. When only 3 changed IDs are known, should you use evictAll or per-ID evict?**

Prefer per-ID evict if it satisfies consistency requirements.

**14. Does @Cacheable turn on L2 infrastructure automatically?**

No. Appropriate shared cache mode and provider configuration are still needed.

**15. Does a bulk JPQL UPDATE auto-synchronize all managed entities?**

No. Bulk DML can leave the persistence context stale.

**16. Is manual eviction needed after every managed JPA update?**

Not by default. The provider is responsible for coordinating caches during normal entity updates.

**17. Why is an external JDBC writer a noteworthy case?**

The JPA provider may not know which rows changed in order to invalidate.

**18. What is one risk of evicting before commit?**

Another reader can load old data and put it back into cache before the writer commits.

**19. Does evicting after commit guarantee atomic consistency?**

No. Race windows, callback failures, or event delivery failures can occur.

**20. Is Cache.evictAll guaranteed to clear the Hibernate query cache?**

Never assume so. Query caches have provider-specific APIs/strategies.

**21. Is evicting Product#101 guaranteed to clear Category.products collection cache?**

Never assume so.

**22. Does evicting on one app node auto-clear another node's local L2?**

No, not without cache coherence or invalidation coordination.

**23. Does CacheRetrieveMode.BYPASS bypass L1?**

No. It applies to shared cache retrieval; L1 can still return a managed instance.

**24. Does eviction send DML to the database?**

No.

**25. Benefit of ID-based eviction compared to evictAll?**

Smaller blast radius, preserves unrelated cache entries, reduces cache misses.

**26. What must multi-tenant systems watch out for?**

Cache keys/regions and invalidation must obey tenant semantics without leaking or evicting the wrong scope.

**27. Does the standard Cache API solve cache stampedes?**

No; separate provider/infrastructure strategies are needed.

**28. Where can testing eviction with a single EntityManager go wrong?**

L1 retains the entity, so `find` results do not prove L2 eviction worked.

**29. When is evictAll reasonable?**

When factory-wide shared entity cache invalidation is genuinely required, factoring in operational impact.

**30. Most important principle?**

**Identify the exact cache layer holding stale data and evict at the narrowest sufficient scope, while coordinating transactions, persistence contexts, and other separate caches.**

## 31. Comprehensive Scenario: Syncing Prices from ERP

A sales system using JPA has:

- `Product` and `Category` L2-cached.
- Catalog screens using the provider's query cache.
- Spring services with a separate DTO cache.
- Three app instances serving requests.
- ERP writing new prices directly to the database.

A proper sync flow must consider **multiple cache types**, not a single `evict` call.

### 31.1. Business Goals

When ERP commits Product#101 changing price from 100 to 120:

1. New catalog requests do not retain the old price past acceptable limits.
2. Checkout pages must confirm prices under stricter consistency requirements.
3. App B/C do not serve stale cache indefinitely if App A received the event.
4. Avoid wiping all entity caches just for one Product.
5. Avoid losing pending JPA changes in other transactions.
6. Avoid putting wrong data into the DTO cache.

### 31.2. Proposed Flow

```text
ERP changes Product#101
       |
       v
ERP DB transaction COMMIT
       |
       v
Outbox/CDC/change event
       |
       v
Catalog invalidation consumer
       |
       +-- Product L2 cache:
       |     emf.getCache().evict(Product.class,101L)
       |
       +-- Provider query cache (if enabled):
       |     invalidate affected result regions
       |
       +-- Spring DTO cache:
       |     evict Product#101 / related DTO keys
       |
       +-- Other app nodes:
       |     broadcast/coherent invalidation
       |
       v
New EntityManager read
       |
       v
Reload current database state
       |
       v
Serve catalog response
```

### 31.3. At Checkout

Do not rely solely on a cache entry previously shown in the catalog. Checkout needs a transaction/domain rule establishing the current price and inventory, e.g., reading the latest data under an appropriate isolation/locking/versioning policy.

### 31.4. When Events Are Lost

A system wanting to prevent lost events can use a transactional outbox or change-data-capture with monitoring and retries, rather than fragile HTTP eviction calls. TTL can serve as an extra safety net, though TTL alone does not guarantee exact updates at commit.

### 31.5. When Caches Are Large

With one million events per day, never call `evictAll()` per event. Combine ID-based invalidation with suitable batching/coalescing.

### 31.6. Postconditions to Monitor

- Number of invalidation events received/processed.
- Lag from commit to cache eviction.
- L2 cache hit/miss ratio.
- Query cache hit/miss ratio if enabled.
- Reads detecting stale versions.
- Database load after batch eviction.
- Result divergence across instances.
- Failed or retried invalidations.

Observing these metrics establishes **consistency compliance against product SLAs**, rather than blindly asserting one API call "refreshed all data."

## 32. Final Takeaways

The standard API for interacting with JPA's second-level cache is accessed via:

```java
Cache cache = entityManagerFactory.getCache();
```

Three main eviction scopes:

```java
// One specific entity:
cache.evict(Product.class, 101L);

// All cached entities of one type:
cache.evict(Product.class);

// All cached entity data of the factory:
cache.evictAll();
```

And the inspection method:

```java
boolean present =
    cache.contains(Product.class, 101L);
```

Concepts to understand beyond syntax:

1. **`Cache` primarily affects the EntityManagerFactory's shared/L2 entity cache**; it does not clear L1 persistence contexts of open EntityManagers.
2. **`evict` does not modify the database, commit transactions, or equal `refresh` or `clear`.**
3. **Choose the narrowest sufficient scope**: by ID first, by class when needed, `evictAll` only with clear intent.
4. **Cache.contains does not prove freshness**, and checking before evicting does not create atomicity.
5. **Manual eviction is unnecessary after every managed JPA write** if the provider properly manages cache consistency; pay special attention to bulk/native SQL and external writers.
6. **Transaction timing matters**: evicting before commit permits reloading old data; evicting after commit does not create distributed atomicity.
7. **Query caches, collection caches, Spring/Redis caches, and caches on other app nodes** may need dedicated invalidation mechanisms.
8. **Entity graphs, composite keys, tenancy, and provider configuration** define which data is actually affected.
9. **Measure and test with independent EntityManagers and real DBMS/provider/caches**; never infer L2 eviction effectiveness from a `find()` inside the same persistence context.

Conclusion: **proper cache eviction means removing the right data at the right layer, right time, and right scope**. `EntityManagerFactory.getCache()` offers the standard tool for second-level entity cache invalidation; ensuring the application never serves stale data still requires cohesive design across transactions, L1, L2, provider-specific caches, external writers, and concurrent application instances.
