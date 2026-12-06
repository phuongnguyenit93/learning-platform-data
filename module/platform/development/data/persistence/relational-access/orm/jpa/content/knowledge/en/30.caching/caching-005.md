# Selecting Cache Modes with CacheRetrieveMode and CacheStoreMode in JPA

In an application using **Jakarta Persistence (JPA)**, accessing the same entity twice does not necessarily produce two identical SQL statements. The entity may already reside in the **persistence context (first-level cache)** of the current `EntityManager`, or a copy of the entity state may be stored in a **shared cache (second-level cache)** shared across multiple persistence contexts. This mechanism helps reduce database reads, yet requires careful management when data is updated by multiple transactions, multiple application nodes, or systems outside JPA.

JPA defines two standard enums to control how a read operation interacts with the **shared entity cache**:

~~~java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;

CacheRetrieveMode.USE;
CacheRetrieveMode.BYPASS;

CacheStoreMode.USE;
CacheStoreMode.BYPASS;
CacheStoreMode.REFRESH;
~~~

Two independent control axes:

- **`CacheRetrieveMode`:** should **entity state be read from the shared cache** when finding an entity?
- **`CacheStoreMode`:** should **retrieved entity state be placed into the shared cache**, skip storing, or **force refreshing the cache from the database**?

Example:

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
~~~

This example illustrates wanting to load state from the database and refresh Product's shared cache. However, there is an important limitation: **if Product is already managed in `em`'s persistence context, JPA may return the existing managed instance instead of issuing a fresh DB read.** These cache modes are not commands to clear the first-level cache or "always re-SELECT regardless of state."

This lesson focuses on choosing each mode properly, setting them on `find()` and queries, coordinating `@Cacheable`, shared-cache-mode, `refresh()`/`evict()`, transactions and entity versions, avoiding confusion between cache hits and latest data, and testing on a real provider.

## 1. Why Must We Choose a Cache Mode?

Suppose we have a `products` table:

~~~text
id | sku        | name          | price  | version
10 | JAVA-BOOK  | Java Handbook | 100000 | 7
~~~

A service frequently reads Product information to display a catalog. If thousands of requests repeatedly read the same rarely changing Product, the shared cache can reduce queries:

~~~text
Request A / EntityManager A  ──┐
                              ├── Shared Entity Cache
Request B / EntityManager B  ──┤        Product#10
                              │
Request C / EntityManager C  ──┘
                              |
                              v
                          Database
~~~

However, when an administrator updates the price via SQL outside the application:

~~~text
Database: Product#10.price = 120000
Shared cache: Product#10.price = 100000
~~~

a new request may receive stale state if the cache was not invalidated/updated under the proper protocol.

The application must choose:

- For catalog screens tolerating slight data lag: **prefer cache to reduce load**.
- For an operation needing fresher state due to changes outside JPA: **bypass reading the shared cache**, optionally refreshing cached state.
- For a read task that should not warm the shared cache with lots of rarely re-accessed entities: **bypass storing new state into the cache**.
- For data highly sensitive to consistency: do not rely only on hints—also use transactions, validation, locking, and database constraints.

**Cache mode is a tool for controlling performance/freshness during entity loading, not a replacement for transaction isolation.**

## 2. Distinguishing Three Often-Conflated "Cache" Layers

Conceptual diagram:

~~~text
Application calls em.find(Product.class, 10L)
              |
              v
    ┌───────────────────────┐
    │ Persistence context   │
    │ First-level cache     │
    │ (per EntityManager)   │
    └───────────────────────┘
              |
              | managed Product#10 absent
              v
    ┌───────────────────────┐
    │ Shared entity cache   │
    │ Second-level cache    │
    │ (configuration-dep.)  │
    └───────────────────────┘
              |
              | miss/bypass/refresh
              v
    ┌───────────────────────┐
    │ Database / JDBC       │
    │ Rows, isolation, MVCC │
    └───────────────────────┘
~~~

### First-Level Cache: Persistence Context

Within one persistence context:

~~~java
Product first = em.find(Product.class, 10L);
Product second = em.find(Product.class, 10L);

System.out.println(first == second); // true
~~~

JPA manages **one instance** per entity identity in the context. This serves the identity map, dirty checking, and transaction semantics. It **is not the shared cache** that `CacheRetrieveMode`/`CacheStoreMode` primarily govern.

### Second-Level Cache: Shared Entity Cache

If the provider enables shared caching and Product is cache-eligible, Product state can be retained for other EntityManagers to reuse:

~~~text
EntityManager A loads Product#10 -> L2 may be populated.
EntityManager A closes.
New EntityManager B finds Product#10 -> L2 may be used.
~~~

Not every provider/application enables L2 cache the same way by default. Shared cache must be supported, configured, and verified.

### Query Cache: Not the Standard Cache API of These Two Enums

Some providers, such as Hibernate, have a **query result cache**: storing lists of IDs or query results by query/parameters. Standard JPA does not define a single portable API to enable all kinds of query-result caching.

**Do not confuse caching entity state with caching JPQL query results.** The two enums in this lesson express shared entity state caching; a provider-specific query cache may have its own configuration.

## 3. Two Control Axes: Retrieve and Store

Picture a single need to load Product#10:

~~~text
                      NEED TO LOAD ENTITY
                            |
                            v
                 CacheRetrieveMode ?
                      /         \
                   USE         BYPASS
                    |             |
            Can check L2      Do not use L2
                    |         as state source
                    +------┬------+
                           |
                           v
                 Product state obtained
                           |
                           v
                   CacheStoreMode ?
                 /         |         \
               USE       BYPASS      REFRESH
                |          |            |
          Allow storing   Do not      Force refresh
          eligible state  store       from DB and update
                          state       cache per mode
                                      semantics
~~~

This diagram is an **explanatory model**, not a mandated SQL/call-stack order of any JPA provider. In particular, `CacheStoreMode.REFRESH` has database-refresh semantics that can render the retrieve choice irrelevant in the usual sense.

### Mode-Selection Questions

| Use-Case Question | Direction of Choice |
| --- | --- |
| Is the shared cache acceptable as a state source? | `CacheRetrieveMode.USE` or `BYPASS` |
| Should loaded state be placed into the shared cache? | `CacheStoreMode.USE` or `BYPASS` |
| Must cached state be forcefully refreshed from the DB on load? | `CacheStoreMode.REFRESH` |

These two axes are only useful once you understand that **first-level cache prioritizes managed identity** and whether shared caching is actually enabled for that entity type.

## 4. CacheRetrieveMode.USE

~~~java
CacheRetrieveMode.USE
~~~

Meaning: **permits** the provider to use the shared cache when fetching entity state.

Example:

~~~java
Product p = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.USE
    )
);
~~~

If Product is not yet managed in `em` yet suitable state already exists in the shared cache, the provider **may** read it from cache instead of re-SELECTing the database.

### USE Does Not Guarantee a Cache Hit

L2 might:

- Not be configured/enabled.
- Not cache Product due to `@Cacheable`/shared-cache-mode.
- Not hold Product#10 yet.
- Have evicted/expired Product#10.
- Have been invalidated due to an update.
- Be unable to serve due to the provider's version/transaction strategy.

Thus `USE` means **allowed to use** cache, not "guaranteed zero SQL."

### When Is It Appropriate?

Product catalogs, reference information, or entities with high read frequency, infrequent updates, and properly configured cache consistency.

## 5. CacheRetrieveMode.BYPASS

~~~java
CacheRetrieveMode.BYPASS
~~~

Meaning: **do not use the shared cache as the source of entity state** for the applied operation.

Example:

~~~java
Product p = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

If Product is not yet managed in the current context, the provider will not use cached shared entity state as the load source under this mode.

### BYPASS Does Not Mean "Always Query Database"

This is the easiest mistake to make.

~~~java
Product a = em.find(Product.class, 10L);

// Suppose another transaction updates Product#10.

Product b = em.find(
    Product.class,
    10L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

If Product#10 **is already managed** in `em`, `b` can be the exact same object `a` with the old state. Shared cache BYPASS **does not clear the first-level identity map**.

To control re-reading a managed entity, use `em.refresh(entity)` under appropriate semantics, or end the current context and load in a fresh context. Later sections explain this in detail.

### When Is It Appropriate?

- A load that prefers not to rely on a potentially stale shared cache.
- Business logic checking state right after an external system updated the database.
- Diagnostics: comparing behavior when reading from shared cache versus bypassing shared cache.

**Do not treat BYPASS as an absolute consistency promise** against replica lag, database isolation, concurrent commits, or first-level cached state.

## 6. CacheStoreMode.USE

~~~java
CacheStoreMode.USE
~~~

Meaning: allows placing entity data read from the database into the shared cache via the provider's mechanism, and managing cached state when the entity is updated/committed per relevant rules.

Example:

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.USE
    )
);
~~~

### Why Have a Separate Store Mode?

A request may **not want to read stale data from the cache**, yet after reading the database **want to put the fresh state into the cache** so subsequent requests benefit:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.USE
);

Product product = em.find(
    Product.class,
    productId,
    hints
);
~~~

By intent, this means **bypass shared cache on read, yet allow updating/populating cache from newly loaded state**. It is useful when warming cache in a controlled way without trusting stale cached state.

### USE Does Not Mean Always Caching Every Entity

`@Cacheable`, shared-cache-mode, cache provider, eviction, capacity, and transaction strategy rules still apply. For a non-cacheable entity, choosing USE does not force it to be cached against configuration.

## 7. CacheStoreMode.BYPASS

~~~java
CacheStoreMode.BYPASS
~~~

Meaning: **do not store entity state loaded by that operation into the shared cache** per store-mode semantics.

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS
    )
);
~~~

### When to Use It?

For example, an analytics task reading 100,000 Products once. If every entity enters a bounded-capacity L2 cache, they can evict "hot" entities out of the cache, hurting performance for critical requests.

A query:

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.tenantId = :tenant " +
        "ORDER BY p.id",
        Product.class)
    .setParameter("tenant", tenantId)
    .setHint(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS)
    .setMaxResults(500)
    .getResultList();
~~~

This expresses the intent **not to warm L2 with loaded state**. However, `StoreMode.BYPASS` does not turn the query into streaming, does not bound the first-level cache, and does not reduce row count if the query lacks pagination.

### BYPASS Does Not Mean Deleting Old Entries

If the shared cache already holds a Product#10, `CacheStoreMode.BYPASS` is not an `evict(Product.class, 10L)` command. It governs **storing new data** for the operation, not an API for deleting existing cached state.

To remove stale entries, use JPA `Cache.evict(...)` or a provider-specific mechanism while handling writer consistency.

## 8. CacheStoreMode.REFRESH

~~~java
CacheStoreMode.REFRESH
~~~

Meaning: **force refreshing the entity state used for caching from the database** under REFRESH mode semantics, rather than trusting existing cached state when executing an eligible load.

Example:

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
~~~

An operation on an entity **not yet managed in the context** can use this mode to proactively fetch fresh state from the DB and update the shared entity cache.

### Does REFRESH Write to the DB?

`CacheStoreMode.REFRESH` is for **reading/refreshing the cache**, not a business UPDATE Product operation. Of course, the provider may need to synchronize pending changes per query/operation flush semantics, yet REFRESH mode itself does not mean "write a new price to Product."

### REFRESH Is Not Synonymous with EntityManager.refresh()

These two APIs differ:

~~~java
CacheStoreMode.REFRESH
~~~

is a **cache mode for an operation**.

~~~java
em.refresh(managedProduct);
~~~

is a **direct operation requesting reloading a managed entity's state from the database** per JPA semantics.

When an entity is already managed, REFRESH mode is not a portable tool to completely replace `em.refresh(entity)`. Clearly distinguishing first-level and shared caches prevents false confidence that REFRESH mode altered state in an existing Java object.

## 9. Summary Table of Enum Values

| Enum | Value | Intended Behavior | Not Guaranteed |
| --- | --- | --- | --- |
| `CacheRetrieveMode` | `USE` | May read entity state from shared cache | Guaranteed cache hit |
| `CacheRetrieveMode` | `BYPASS` | Do not use shared cache to fetch state | Bypassing managed entity in L1 |
| `CacheStoreMode` | `USE` | May place eligible state into shared cache | Every entity always has an entry |
| `CacheStoreMode` | `BYPASS` | Do not store loaded state into shared cache | Auto-deleting already cached entries |
| `CacheStoreMode` | `REFRESH` | Requests refreshing cached state from DB | Old managed object auto-refreshes in all cases |

### Principle

When analyzing a JPA call, ask in order:

1. Is the entity already **managed in the current persistence context**?
2. Is the shared cache enabled/applicable for this entity type?
3. What retrieve mode does the operation have?
4. What store mode does the operation have?
5. What snapshot or version does the database/transaction hold?

Do not judge solely by the name `BYPASS` or `REFRESH`.

## 10. Common Retrieve/Store Combinations

| Retrieve | Store | Common Purpose |
| --- | --- | --- |
| `USE` | `USE` | Mode allowing normal use and population of shared cache |
| `BYPASS` | `USE` | Do not fetch from L2; allow storing newly DB-loaded state |
| `USE` | `BYPASS` | May use existing L2 yet avoid storing new state |
| `BYPASS` | `BYPASS` | Bypass both reading and writing shared cache for applicable load |
| `USE` | `REFRESH` | Refresh cached state from DB; retrieve USE does not promise using stale cached state |
| `BYPASS` | `REFRESH` | Explicitly express loading from DB and refreshing shared cache; BYPASS may be redundant for source selection |

### Why Are Not All Combinations Completely Independent?

When store mode is `REFRESH`, the operation's goal is **refreshing state from the DB**, not simply consulting a stale entry. Therefore, do not interpret `USE + REFRESH` as "use stale state if the cache has it, and call that a refresh."

### No Combination Is a "Strong Consistency Mode"

Even `BYPASS + REFRESH` does not automatically:

- Create a new snapshot if the entity is already managed in an old context.
- Bypass database isolation/MVCC.
- Read primary instead of replica if infrastructure routes elsewhere.
- Lock rows against concurrent updates.
- Synchronize all other application/HTTP/CDN caches.

Cache modes are one part of a consistency design, not a complete transaction protocol.

## 11. Default Modes and Configuration

With shared caching used normally, the common default modes are:

~~~java
CacheRetrieveMode.USE
CacheStoreMode.USE
~~~

However, the **effective** values on an operation are also governed by:

- Persistence unit/provider configuration.
- Properties on EntityManager.
- Hint maps on `find()`/`refresh()`.
- Explicitly specified query hints.
- Existence and policy of the shared cache.
- Whether the entity is cacheable.

### Default Configuration Does Not Mean Caching Is Actually Active

If the persistence unit sets shared cache mode to NONE or the provider has not configured a second-level cache, even if properties report USE, entity loading will still read the database.

**USE is a permission, not a command forcing the provider to create a cache.**

## 12. @Cacheable and shared-cache-mode Determine Whether an Entity Can Be Cached

Example:

~~~java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
@Cacheable(true)
public class Product {
    @Id
    private Long id;
    // ...
}
~~~

`@Cacheable` specifies eligibility for entity state to participate in the shared cache under relevant shared-cache modes.

### SharedCacheMode Modes

| Mode | High-Level Policy |
| --- | --- |
| `ALL` | Allows caching all entities in the persistence unit |
| `NONE` | Do not use shared entity cache |
| `ENABLE_SELECTIVE` | Cache only entities marked `@Cacheable(true)` |
| `DISABLE_SELECTIVE` | Cache entities except those marked `@Cacheable(false)` |
| `UNSPECIFIED` | Persistence provider decides default behavior |

### Example XML Configuration

~~~xml
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">
  <persistence-unit name="shopPU"
                    transaction-type="RESOURCE_LOCAL">
    <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
    <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
    <properties>
      <!-- Specific L2 cache provider/region factory config
           depends on Hibernate version and cache provider. -->
    </properties>
  </persistence-unit>
</persistence>
~~~

This is an illustrative config snippet, **not a complete `persistence.xml` ready to run in every environment**. With Hibernate, you must configure a cache region factory, cache provider, and version-matched dependencies if L2 is to actually function.

### Understanding the Right Decision Order

~~~text
Persistence unit shared-cache-mode
         |
         v
Is entity cache-eligible?  --- No ---> do not use L2 for that entity
         |
        Yes
         |
         v
Is provider/cache backend enabled and configured?
         |
         v
Operation CacheRetrieveMode / CacheStoreMode
         |
         v
Retrieve or store entity state per mode
~~~

Do not use `CacheRetrieveMode.USE` trying to force a `@Cacheable(false)` entity into the shared cache when configuration forbids it.

## 13. End-to-End Product Entity Model

Example of a Product with price and version:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Cacheable;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
@Cacheable(true)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Version
    @Column(nullable = false)
    private Long version;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must be non-negative");
        }
        price = newPrice;
    }
}
~~~

Here:

- `@Entity` and `@Id` identify the persistent entity.
- `@Cacheable(true)` allows Product to participate in shared caching under an appropriate shared-cache mode.
- `@Version` supports optimistic locking when updating via JPA managed entities.
- `tenantId` is a data-access scope, **not a cache mode variant**.

### Corresponding DDL

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_product_tenant_sku
        UNIQUE (tenant_id, sku),
    CONSTRAINT ck_product_price_nonnegative
        CHECK (price >= 0)
);
~~~

DDL may need identity syntax adjustments per DBMS. In multi-tenant designs, decide on appropriate unique keys and entity identity; in this example ID is a global primary key, while tenant scope is checked separately by the service.

## 14. Entity That Should Not Be Cached: StockSnapshot Example

Inventory changes rapidly. Some operations should not rely on L2 entity state as the final source of truth.

~~~java
@Entity
@Table(name = "inventory")
@Cacheable(false)
public class Inventory {

    @Id
    private Long productId;

    @Column(nullable = false)
    private long availableQuantity;

    @Version
    private Long version;

    protected Inventory() {
    }

    public long getAvailableQuantity() {
        return availableQuantity;
    }
}
~~~

The effect of `@Cacheable(false)` depends on `SharedCacheMode`; for example, under DISABLE_SELECTIVE or ENABLE_SELECTIVE, excluding an entity from caching is clearly expressed.

### Why Not Simply Use BYPASS on Every Read of Inventory?

If **every** operation always bypasses L2, configuring the entity not to participate in shared caching is simpler and avoids a code path forgetting the hint. However:

- Dropping L2 does not solve lost updates by itself.
- Transaction isolation and first-level cache still apply.
- Two transactions can still read the same stock quantity concurrently.
- Stock deduction decisions require appropriate atomic SQL/locks/versions/constraints.

**Fast-changing data with strict invariants must be protected in database transactions**, not merely by turning off caching.

## 15. Standard Keys Used in Hint Maps

Jakarta Persistence uses the property names:

~~~text
jakarta.persistence.cache.retrieveMode
jakarta.persistence.cache.storeMode
~~~

Assigning enum values:

~~~java
Map<String, Object> hints = new HashMap<>();
hints.put(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS);
hints.put(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.USE);
~~~

### Are Key Names Case-Sensitive?

Yes. Property names are literal strings; use **exact** standard-defined names. Variants like:

~~~text
jakarta.persistence.cache.retrievemode
jakarta.persistence.cache.storemode
jakarta.persistence.cache.retrieve_mode
~~~

are not the same standard names.

### javax.persistence for Legacy JPA Projects

In JPA 2.x projects using the old Java EE namespace, keys start with:

~~~text
javax.persistence.cache.retrieveMode
javax.persistence.cache.storeMode
~~~

For Jakarta Persistence 3.x, use `jakarta.persistence.*`. Do not mix the two namespaces carelessly; check the running API/provider version.

## 16. find() with Retrieve USE and Store USE

This is the case where the application **allows caching to operate normally**.

~~~java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;
import jakarta.persistence.EntityManager;
import java.util.Map;

Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.USE,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.USE
    )
);
~~~

When Product is not yet managed:

~~~text
Does L2 have Product#10?
   |
   +-- Yes -> provider can take cached state
   |
   +-- No -> database SELECT
               -> state can be placed into L2
~~~

### Suitable Cases

- Frequently accessed product catalogs.
- Stable data or updates mostly going through the same JPA provider/cache protocol.
- Cache eviction/expiration and cache topology are monitored.
- Consistency guarantees provided by the current setup are acceptable.

Do not assume every Product SELECT disappears; JPQL listings, filtering/searching, and association loading still carry their own costs.

## 17. find() with Retrieve BYPASS, Store USE

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.USE
    )
);
~~~

Intent:

1. Do not use old shared cache state as the source on load.
2. Fetch Product from the database if no managed instance exists.
3. Allow storing the loaded state into the shared cache.

### A Use Case

After an admin event or batch outside JPA updates reference data, a service wants to read fresher state from the DB and allow the cache to be repopulated.

### Limitations

- If Product is already managed in the same `em`, the mode does not guarantee a fresh read.
- If the database read goes to a lagging replica, loaded state may still lag behind primary.
- If a concurrent writer commits right after SELECT, the newly populated cache may already not reflect the absolute latest data; a suitable invalidation/versioning protocol is needed.

## 18. find() with Retrieve USE, Store BYPASS

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.USE,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS
    )
);
~~~

This is a less noticed option:

- Can use existing cached entity state.
- If forced to fetch from DB, the operation requests not putting that state into L2.

### When to Use It?

A request reads a reference to some rarely reused Products, yet has no reason to forbid using cache if an entry happens to exist. The application wants to avoid L2 cache pollution.

### Do Not Use When Stale Data Must Be Avoided

Because retrieve is still USE, if L2 holds a stale Product, the operation can still read that cached state. Store BYPASS does not guarantee freshness.

## 19. find() with Retrieve BYPASS, Store BYPASS

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS
    )
);
~~~

The intent is **bypassing the shared cache for both retrieve and store** on this load.

### Use for Data That Should Not Warm the Cache

For example, a reconciliation job reading Products that should not keep state for many uncommon items in L2.

### Is It Equivalent to Cache NONE?

Not quite:

- The two modes here apply to the chosen operation.
- `SharedCacheMode.NONE` is a broader persistence-unit policy.
- `@Cacheable(false)` is an entity-level choice under shared-cache mode.
- The first-level cache inside EntityManager still works.
- Other operations can still use/cache Product.

### What If Both USE and BYPASS Still Emit SELECTs?

It may be because L2 is off, cache entries missed, Product is not cacheable, or the query returns DTOs/scalars without using shared entity state. Watching SQL alone is insufficient to infer a hint was ignored; check cache statistics and configuration.

## 20. find() with CacheStoreMode.REFRESH

~~~java
Product product = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
~~~

Purpose: refresh cached Product state from the DB when the operation performs an eligible load.

### Before and After Example

~~~text
L2 cached Product#10:
  price = 100000, version=7

Database Product#10:
  price = 120000, version=8

Find in a fresh context with storeMode=REFRESH:
  - requests re-fetching state from the database;
  - updates shared cache per mode if entity/cache applies.
~~~

### Does REFRESH Replace evictAll?

No. REFRESH targets **entity state related to the operation**; it does not mean "clear or refresh every entry across the persistence unit."

### Does REFRESH Guarantee All Associations Are Fresh?

Not by default. EAGER/LAZY fetch plans, collection state, related entities, first-level managed objects, and whether the provider caches associations all have separate semantics. To refresh a specific object graph, identify which entities/associations need handling and verify provider behavior.

## 21. Case Study: Mode Behavior When Product Is Already Managed

This is a very important thought experiment.

~~~java
EntityManager em = emf.createEntityManager();

Product first = em.find(Product.class, productId);
BigDecimal priceBefore = first.getPrice();

// Suppose another transaction updated the price in the DB.

Product again = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
~~~

Within one context, the JPA identity map typically maintains:

~~~java
first == again // true when same managed identity
~~~

Therefore, you cannot assert:

~~~text
again.getPrice() is guaranteed to be the newly updated price.
~~~

### How to Re-Read State for a Managed Entity

If you want to **explicitly reload state into a managed entity**, use:

~~~java
em.refresh(first);
~~~

within a valid lifecycle/transaction, noting that refresh can **overwrite pending changes on first** and is subject to database isolation.

If you want not to reuse the first-level context:

~~~java
em.close();

EntityManager freshEm =
    emf.createEntityManager();
try {
    Product fresh = freshEm.find(
        Product.class,
        productId,
        Map.of(
            "jakarta.persistence.cache.retrieveMode",
            CacheRetrieveMode.BYPASS,
            "jakarta.persistence.cache.storeMode",
            CacheStoreMode.REFRESH
        )
    );
} finally {
    freshEm.close();
}
~~~

In production, apply proper transaction boundaries for `RESOURCE_LOCAL`/JTA and data-access requirements; the snippet above only illustrates separating persistence contexts.

## 22. How Does em.refresh() Differ from CacheStoreMode.REFRESH?

### EntityManager.refresh(entity)

~~~java
Product p = em.find(Product.class, productId);
em.refresh(p);
~~~

`refresh()` requests updating **the persistent state of a managed instance** from the database per JPA rules. It can be useful when JPA entity state in RAM has gone stale.

### CacheStoreMode.REFRESH

~~~java
Map.of(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
)
~~~

This is a hint controlling **how the operation interacts with the shared cache**. It is not a direct call on a specific managed instance like `em.refresh(p)`.

### They Can Be Combined

JPA provides `refresh()` overloads accepting a Map of properties/hints in the appropriate API, for instance:

~~~java
em.refresh(
    p,
    Map.of(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
~~~

This illustrates an **explicit refresh** on a managed entity paired with a store-mode directive for the shared cache. The provider/DBMS decides detailed SQL and cache coordination.

### Important Warning

If `p` was modified in Java and not yet flushed:

~~~java
p.changePrice(new BigDecimal("150000.00"));
em.refresh(p);
~~~

the refresh operation can **discard pending changes** and replace them with DB state. Do not treat refresh as an unconditionally safe "read extra" operation.

## 23. Does em.clear() Resolve a Stale Shared Cache?

~~~java
em.clear();
~~~

`clear()` empties the **first-level persistence context** by detaching managed entities. It **is not a command to evict the entire shared cache**.

Example:

~~~text
L1: Product#10 price=100000
L2: Product#10 price=100000
DB: Product#10 price=120000
~~~

After:

~~~java
em.clear();
~~~

we can have:

~~~text
L1: no managed Product#10 left
L2: still holds Product#10 price=100000
DB: price=120000
~~~

If `em.find(Product.class, 10L)` uses `CacheRetrieveMode.USE`, state from L2 can still be reused.

### Combining Them

~~~java
em.clear();

Product fresh = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

This explicitly skips L1 **via clear** and bypasses L2 **via retrieve BYPASS**.

**However:** `clear()` detaches all managed entities and can drop unflushed pending changes. It is unsuitable inside a transaction actively editing multiple entities. Choosing a fresh context can be preferable to clearing the active working context.

## 24. JPA Cache API: Inspecting and Evicting Shared Cache

Standard JPA provides:

~~~java
import jakarta.persistence.Cache;

Cache cache = emf.getCache();
~~~

Some operations:

~~~java
boolean present =
    cache.contains(Product.class, productId);

cache.evict(Product.class, productId);

cache.evict(Product.class);

cache.evictAll();
~~~

### Meanings

| API | Purpose |
| --- | --- |
| `contains(Product.class,id)` | Checks whether the entity is present in the shared cache per contract |
| `evict(Product.class,id)` | Requests removing the entry for a specific entity identity |
| `evict(Product.class)` | Requests removing cached state for the entity class |
| `evictAll()` | Requests removing the entire shared entity cache |

### Why Is Evict Different from BYPASS?

- BYPASS decides whether one **operation** reads/writes the shared cache per mode.
- Evict proactively **removes existing cached state**.

After `cache.evict(Product.class,id)`, EntityManagers **already holding managed Product#10** can still keep using stale state from their first-level cache. Evicting L2 **does not retroactively sync all existing Java objects**.

### Should evictAll() Be Called on Every Update?

No. It is a broad operation that can crash cache hit rates and push many concurrent queries back to the DB. When invalidating because one Product changed outside JPA, evict **that exact entity identity** or design an event-driven invalidation protocol.

## 25. Two Cache Layers in One Concrete Walkthrough

Initially:

~~~text
DB Product#10: price=100000, version=7
L2: empty
L1-A: empty
L1-B: empty
~~~

### Step 1: EntityManager A Loads with Default

~~~java
Product a = emA.find(Product.class, 10L);
~~~

A provider with L2 enabled may do:

~~~text
DB SELECT -> price 100000
L1-A -> Product#10 100000
L2 -> Product#10 100000 (if store allowed)
~~~

### Step 2: EntityManager B Loads from L2

~~~java
Product b = emB.find(Product.class, 10L);
~~~

Possibly:

~~~text
L2 HIT -> price 100000
L1-B -> Product#10 100000
No SQL SELECT needed for this entity
~~~

### Step 3: A JDBC Job Updates the DB Outside the Cache Protocol

~~~sql
UPDATE products
SET price=120000, version=8
WHERE id=10;
~~~

L2 can still hold the old price if the external writer did not invalidate the cache.

### Step 4: B Calls find with BYPASS Inside the Same emB

~~~java
Product bAgain = emB.find(
    Product.class,
    10L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

Cannot promise 120000, because **L1-B still holds Product#10**.

### Step 5: New EntityManager C + BYPASS

~~~java
Product c = emC.find(
    Product.class,
    10L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
~~~

If the DB read is consistent with the update in step 3 and there is no stale snapshot/replica lag, C can observe price=120000 and the shared cache is refreshed per mode.

**Conclusion:** What matters is not only choosing the two enums, but also **which context is reading, which transaction committed, and which write path participates in the cache invalidation protocol**.

## 26. Setting Hints on a JPQL TypedQuery

A common pattern:

~~~java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;
import jakarta.persistence.TypedQuery;

TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE p.tenantId = :tenant " +
    "ORDER BY p.id",
    Product.class
);

List<Product> products = query
    .setParameter("tenant", tenantId)
    .setHint(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS)
    .setHint(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS)
    .setMaxResults(100)
    .getResultList();
~~~

### What Does the Hint Affect?

It expresses the shared entity cache policy applied to entity state loaded during the query per contract/provider.

**It does not turn a JPQL query into "disable every provider's query-result cache."** If the Hibernate query cache is enabled for a query via vendor-specific extensions, check how Hibernate itself configures bypassing/refreshing the query result cache.

### Does Not Necessarily Reduce SELECT Count

Many JPQL queries must run SQL to identify **which entity IDs satisfy WHERE/ORDER BY**, even when each ID's entity state is present in L2. There is no guarantee that "if the query returns 100 Products in L2, calling getResultList issues zero SELECTs."

## 27. Queries Returning DTOs Without Managed Entities

DTO:

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;

public record ProductRow(
    Long id,
    String sku,
    String name,
    BigDecimal price) {
}
~~~

JPQL:

~~~java
List<ProductRow> rows = em.createQuery(
        "SELECT NEW com.example.shop.dto.ProductRow(" +
        "p.id, p.sku, p.name, p.price) " +
        "FROM Product p " +
        "WHERE p.tenantId = :tenant " +
        "ORDER BY p.id",
        ProductRow.class)
    .setParameter("tenant", tenantId)
    .setHint(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS)
    .setMaxResults(50)
    .getResultList();
~~~

### Can We Conclude the DTO Bypasses the DB on an L2 Cache Hit?

No. A projection query returns scalar fields/constructor DTOs, not loading a managed Product entity state like `em.find`. The database typically must execute the JPQL query and return the selected columns.

### Are the Two Enums Still Useful?

They remain meaningful within the entity-cache scope a query/provider might touch; however, for **pure scalar/DTO projections**, do not expect the two hints to govern something equivalent to caching DTO results. If query-result caching is needed, that is a separate design/mechanism.

### Listing APIs

An endpoint reading only id/sku/name/price should generally use a DTO projection to cut persistent entity state and serialization graph overhead, rather than expecting L2 cache to solve all performance problems.

## 28. How Does Hibernate's Query Result Cache Differ?

In Hibernate, common concepts include:

~~~text
Persistence context / first-level cache
Second-level entity cache
Second-level collection cache (provider-specific)
Query result cache (provider-specific)
~~~

For instance, a Hibernate query-result cache can store ID lists or query-related values, yet its invalidation must be coordinated with entity/table changes.

### Do Not Confuse APIs

- `CacheRetrieveMode`/`CacheStoreMode` belong to JPA/Jakarta Persistence.
- Hibernate cache hints, `CacheMode`, query cache regions, `@org.hibernate.annotations.Cache`, and cache concurrency strategies are **provider-specific**.

Some projects also use Spring Cache `@Cacheable`:

~~~java
@org.springframework.cache.annotation.Cacheable("products")
public ProductDto getProduct(long id) { ... }
~~~

That is not `jakarta.persistence.Cacheable`. One caches method call results under Spring Cache; the other controls a JPA entity's eligibility for shared persistence caching.

### Three Types of "Cacheable"

| Annotation | Belongs To | What Does It Cache? |
| --- | --- | --- |
| `jakarta.persistence.Cacheable` | JPA | Entity state in shared persistence cache per mode |
| `org.hibernate.annotations.Cache` | Hibernate | Provider-specific region/concurrency strategy for entity/collection cache |
| `org.springframework.cache.annotation.Cacheable` | Spring Cache | Method results by key/TTL/cache manager |

**Do not use these annotations as if they were interchangeable.**

## 29. Hibernate-Specific Cache Modes Differ from JPA Enums

Some tutorials use:

~~~java
org.hibernate.CacheMode.NORMAL
org.hibernate.CacheMode.GET
org.hibernate.CacheMode.PUT
org.hibernate.CacheMode.REFRESH
org.hibernate.CacheMode.IGNORE
~~~

This is a **Hibernate API**, not `jakarta.persistence.CacheRetrieveMode` or `CacheStoreMode`.

Hibernate can map JPA's retrieve/store choices onto its internal cache mode, though implementation details/values depend on the version.

### When to Use JPA Enums?

If the application wants to stay portable across providers and only needs basic USE/BYPASS/REFRESH strategies, use the JPA enums and standard hints.

### When Is the Hibernate API Needed?

When a use case needs provider-specific features such as cache regions, query cache strategies, or statistics that JPA does not standardize. Clearly document that the code depends on Hibernate.

## 30. When Can Query Hints Be Ignored?

JPA providers might not support every **vendor-specific hint** and differ in how certain behaviors/cache backends are implemented. Unsupported hints may be ignored silently rather than failing the query right away.

For the **standard names** `jakarta.persistence.cache.retrieveMode` and `jakarta.persistence.cache.storeMode`, semantics are specified; however, observable effects appear only if the entity/shared cache is applicable and the operation passes through that cache path.

### Common Causes

1. Persistence unit does not enable shared caching.
2. Entity is not cacheable.
3. Entity is already managed in L1.
4. Query returns scalars/DTOs rather than entity state from L2.
5. Another association/fetch plan issues SQL.
6. Cache entry was evicted or not warmed up yet.
7. Provider-specific cache config is incomplete.
8. L2 cluster invalidation/provider semantics alter observable behavior.

### How to Diagnose

Do not just say "the hint didn't work" because you still see a SELECT. Observe **SQL + cache hit/miss/put metrics + context lifetime + entity cache eligibility**.

## 31. Modes at EntityManager Scope vs. Per-Operation

JPA provides mechanisms for properties/hints attached to operations like `find` and `Query.setHint`. Some properties can be set at the EntityManagerFactory/EntityManager level per contract and provider support.

Example usage:

~~~java
em.setProperty(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);
~~~

This sets the property on EntityManager within provider/JPA-supported operations; however, do not assume it immediately affects all existing cached objects.

### Prefer Specific Overrides

If a service has **just one query** needing BYPASS:

~~~java
query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);
~~~

is usually clearer in intent than changing a global property affecting other queries in the context.

### Do Not Share One EntityManager Across Multiple Threads

EntityManager is not a normal thread-safe resource. Mutating cache properties across concurrent requests on the same EntityManager causes race conditions and corrupts operation scopes.

Each request/transaction needs a persistence context managed by the framework's lifecycle.

## 32. Shared Cache and @Version

Versioned entity:

~~~java
@Version
private Long version;
~~~

Version helps the JPA provider verify competing updates and coordinate cache concurrency strategies, yet **is not a promise that all cached state is strictly up to date**.

### JPA Writer Scenario

~~~text
Product#10 in DB and L2: price=100000, v=7
TX_A reads and edits Product via JPA managed entity
TX_A commits: DB price=120000, v=8
Provider manages cache update/invalidation per configured strategy
~~~

An appropriate L2 cache concurrency strategy can reduce the chance of readers picking up invalid cached state upon transaction commit.

### External Writer Scenario

~~~text
Direct JDBC job:
UPDATE products SET price=130000, version=9 WHERE id=10
COMMIT
~~~

A JPA provider running in another process may **not receive an invalidation notice** without a shared event/cache cluster mechanism.

### Conclusion

Versioning, cache invalidation, and transaction isolation solve different layers. A Product having version=9 in the DB does not automatically wipe cache entries on every node unless they participate in a synchronization protocol.

## 33. Shared Cache and Transaction Isolation

Suppose two transactions:

~~~text
Transaction A:
  Fetches Product#10
  May use L2

Transaction B:
  UPDATE Product#10
  COMMIT

Transaction A:
  Uses already-managed Product#10
~~~

Even if L2 is refreshed right after B commits, **A's L1 may still hold the old managed Product**. Whether transaction A is permitted to see B's changes also involves DB isolation and persistence context semantics.

### Cache BYPASS Does Not Raise Isolation

~~~java
CacheRetrieveMode.BYPASS
~~~

is not equivalent to:

~~~text
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
~~~

And:

~~~java
CacheStoreMode.REFRESH
~~~

is not equivalent to:

~~~sql
SELECT ... FOR UPDATE;
~~~

### Financial or Inventory Data

If business logic must protect invariants under concurrent writers, use transactional locking, conditional UPDATEs, `@Version`, or database constraints. Cache BYPASS only eliminates one source of stale data; it does not prevent lost updates.

## 34. When Should We Avoid Caching Consistency-Sensitive Data?

Data such as:

- Immediately reservable inventory quantities.
- Remaining payment limits.
- Transaction deduplication states.
- Critical document versions in approval workflows.

usually must be decided via reliable transaction/read-write protocols.

### A Wrong Example

~~~java
Inventory inv = em.find(
    Inventory.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);

if (inv.getAvailableQuantity() >= quantity) {
    // After the read, another transaction can still alter stock.
    createOrder();
}
~~~

Merely bypassing L2 does not lock the row or protect the invariant between check and update.

### An Approach Worth Considering

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :q,
    version = version + 1
WHERE product_id = :productId
  AND available_quantity >= :q;
~~~

Combine with booking/order writes inside **the same database transaction**. If UPDATE affects 0 rows, handle out-of-stock/conflict per policy instead of creating the order as if stock remained.

**Using the right cache mode does not replace safe write design.**

## 35. Reading a Product Inside a Transaction with Unflushed Changes

Suppose:

~~~java
Product p = em.find(Product.class, id);
p.changePrice(new BigDecimal("130000.00"));

Product again = em.find(
    Product.class,
    id,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

In the current context, `again` is the same managed instance. It can return `130000`, which is **the uncommitted value in Java RAM**, not a value freshly SELECTed from the database because of BYPASS.

### Do Not Infer DB Has Committed

Before commit:

~~~text
Java managed Product.price = 130000
DB committed Product.price = 100000
~~~

A BYPASS hint on `find` does not alter dirty checking and transaction mechanics. To know whether a write committed, rely on the transaction boundary outcome, not another `find` call.

### What If refresh Is Called?

`em.refresh(p)` can overwrite the `130000` change in RAM with DB state, so do not use refresh to "verify a commit" while the transaction is dirty.

## 36. Refreshing from the Database Can Still See Old Data

Consider:

~~~text
T1: Transaction A begins under snapshot-like isolation.
T2: Transaction A reads Product#10 version=7.
T3: Transaction B updates Product#10 version=8 and COMMITs.
T4: Transaction A requests refresh or BYPASS.
~~~

The value A receives also depends on:

- Which snapshot the DBMS uses for the SELECT at T4.
- Isolation level and locking semantics.
- Whether the entity is managed or detached.
- Routing to primary vs. replica.
- How the provider handles refresh and caching.

Therefore, **re-reading from the database does not mean seeing the latest commit under all isolation levels**.

### Practical Approach When Fresh State Is Required

Usually needed:

1. End the old transaction/context appropriately.
2. Start a new transaction/read boundary with proper visibility.
3. Bypass/refresh shared cache if stale risk exists.
4. Read from a data source meeting the consistency policy.
5. Verify version or business preconditions before writing.

Do not use cache hints as a workaround for isolation semantics.

## 37. Caching Does Not Replace Authorization and Tenant Isolation

In a multi-tenant system:

~~~text
Tenant A: Product#10
Tenant B: Product#10
~~~

the entity identity model and cache key configuration must ensure state is never mixed across tenants.

### Do Not Trust Cache Modes to Filter Tenants

~~~java
Product p = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

Nothing in CacheRetrieveMode defines:

~~~text
Return only Product belonging to currentTenant.
~~~

Authorization must be enforced independently: query by tenant/ACL, validate ownership, Row Level Security if used, and cache isolation per multi-tenant provider configuration.

### A Service Querying with Explicit Tenant Scope

~~~java
List<Product> found = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.id = :id AND p.tenantId = :tenant",
        Product.class)
    .setParameter("id", productId)
    .setParameter("tenant", tenantId)
    .setHint(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS)
    .setMaxResults(1)
    .getResultList();
~~~

This query checks tenant in WHERE. Still, if managed Products/second-level caching have complex interactions, test behavior per provider and tenant strategy; cache mode is only one piece.

## 38. Pagination and Cache Pollution

A job fetching 100,000 Products:

~~~java
for (int page = 0; page < 1000; page++) {
    List<Product> batch = query
        .setFirstResult(page * 100)
        .setMaxResults(100)
        .getResultList();
    process(batch);
}
~~~

If store mode is USE and Product is cacheable, reading lots of rarely accessed Products can evict hot entries from the shared cache.

### An Option

~~~java
query.setHint(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS);
~~~

### Yet L1 Still Must Be Managed

An EntityManager surviving across the entire loop can accumulate managed Product objects in the first-level cache. `CacheStoreMode.BYPASS` **does not free managed objects in L1**.

For read-only batches, you can:

- Use DTO projections instead of entities.
- Create a fresh persistence context per batch.
- Use provider streaming/cursors when appropriate.
- Flush/clear intentionally if the batch also writes.

### Do Not Use Offset Pagination on Mutating Sets Without Accounting for Drift

If `process(batch)` modifies the WHERE condition, later pages may skip elements due to offset shifting. That is a batch pagination bug, not a cache bug. Keyset/cursor pagination or stable IDs are usually more suitable.

## 39. When Should We Use Store BYPASS?

Reasonable situations:

1. Large exports reading each entity once.
2. Data migrations/backfills reading huge sets of rarely re-accessed objects.
3. Short-lived inspection queries that should not warm the shared cache.
4. Analytics jobs whose access pattern differs from daily API workloads.

### When Should We Not?

If entities are routinely reused right after initial load and the system has a sound L2 cache, store BYPASS sacrifices cache warm-up, increasing SELECTs over time.

### What to Measure

- Cache hit ratio before/after the job.
- Evictions on hot regions.
- DB SELECT count.
- Time to first response and steady-state latency.
- Memory/GC/cache backend bandwidth.

Do not decide purely on intuition like "we shouldn't cache large datasets."

## 40. When Should We Use Retrieve BYPASS?

Situations:

- Data might be updated outside the JPA cache protocol.
- An audit operation requires not relying on potentially stale shared cache entries.
- Comparing DB values against cached values for diagnostics.
- A cache warm-up step prioritizing the DB as source before re-storing.

### Do Not Use BYPASS on Every Query Out of Fear of Staleness

If the L2 cache is properly synchronized and read traffic is heavy, bypassing everything can:

- Lower actual hit ratios.
- Increase DB load.
- Increase latency and contention.
- Give up cache gains without improving invariant consistency.

If the root problem is an external writer failing to invalidate the cache, fix **the cache invalidation protocol** or disable caching for that entity, rather than scattering BYPASS hints across a few services without a unified policy.

## 41. When Should We Use REFRESH?

`CacheStoreMode.REFRESH` can be useful when:

- Proactively refreshing cached state of an entity.
- Testing or recovering cache state after writes outside JPA.
- A service needs to load a fresh Product and let subsequent readers use that fresh state.

### Limitations

- Does not refresh the whole persistence unit.
- Does not fix stale managed objects sitting in other contexts.
- Does not guarantee transactions see all concurrent commits.
- Can generate significant extra database traffic.
- Overusing it on large queries can negate L2 benefits.

### A Better Policy for Changes Outside JPA

When a batch/import updates Product#10:

1. Ensure the write and version update reach the database properly.
2. After commit, emit an idempotent, properly ordered invalidation event.
3. Evict/update the exact Product cache entry or affected region.
4. Where needed, readers use BYPASS/REFRESH to reload.
5. Measure cache consistency under concurrent load and multiple nodes.

REFRESH is only **one tool** within that policy.

## 42. Compatibility with Optimistic Locking

A cached Product with:

~~~text
price = 100000
version = 7
~~~

While the DB has:

~~~text
price = 120000
version = 8
~~~

If code gets the stale object and tries to update via a versioned JPA managed entity, the provider can detect the version conflict on flush/commit.

### Do Not Use Conflicts as a Cache Refresh Tool

Incorrect:

~~~text
Read stale cached state.
Attempt UPDATE.
If OptimisticLockException -> keep retrying in the same context.
~~~

After a conflict, the transaction may be marked rollback-only and managed entities remain stale. If business rules allow retrying, use a **new transaction/context**, re-read state, and revalidate invariants. Cache retrieve BYPASS/REFRESH can help avoid stale L2 on the retry attempt, but does not replace a proper retry protocol.

### Verify expectedVersion from the Client

Even if the server uses BYPASS and reads Product version=8, if the client submitted a form viewed at version=7, the server must check expectedVersion/If-Match so it does not silently overwrite someone else's edit.

Cache mode has no idea which version the client edited against.

## 43. Database Writes via JPA and Cache Invalidation

With a JPA managed entity:

~~~java
em.getTransaction().begin();

Product p = em.find(Product.class, id);
p.changePrice(new BigDecimal("120000.00"));

em.getTransaction().commit();
~~~

The provider is responsible for coordinating database state and shared cache per the applicable JPA/cache configuration and transaction semantics.

### What Not to Conclude

From `@Version` or `CacheStoreMode.USE` alone, you cannot conclude:

- Every node in the cluster invalidates instantaneously.
- Stale reads are impossible in any time window.
- Native SQL/bulk UPDATEs elsewhere are recognized automatically.
- All collection associations update together consistently as a fully atomic cache transaction on every backend.

### When External Writes Exist

A system using:

~~~text
Application A: JPA
Application B: JDBC
Data migration: SQL script
Stored procedure: directly UPDATEs products
~~~

must have a **unified invalidation policy**. Do not treat JPA annotations in Application A as automatic control over Application B's writes.

## 44. Cache Eviction and Transaction Commit Boundaries

A common technique when an external write updates Product:

~~~java
cache.evict(Product.class, productId);
~~~

However, **eviction timing** matters.

### Evicting Too Early

~~~text
TX_A: UPDATEs Product but has not committed yet.
Application evicts Product from L2.
TX_B: reads DB, still sees old state, and can repopulate L2.
TX_A: COMMITs.
L2 risks holding stale state if no post-commit invalidation follows.
~~~

### Evicting After Commit

Once the write actually commits, invalidation triggered by a post-commit event generally avoids repopulating the cache with stale state during the pre-commit window.

### Also Consider Races

Even post-commit invalidation has races between distributed readers/writers. Systems need version comparisons, cache concurrency strategies, or event ordering if consistency requirements are strict.

**No single `evict()` call guarantees cluster-wide strong consistency in every architecture.**

## 45. Guarding Against Cache Penetration/Stampedes

When many requests simultaneously hit misses after eviction:

~~~text
Product#10 is evicted.
1,000 requests arrive in a short span.
All want to load Product#10 from the DB.
~~~

Some cache providers have synchronization/entry-loading strategies, yet do not assume JPA L2 automatically throttles concurrent requests in a uniform way.

### Mitigation Measures

- Tune cache TTL/capacity to the workload.
- Selectively warm hot entities.
- Use a cache provider with appropriate anti-stampede strategies.
- Avoid calling `evictAll()` too frequently.
- Measure cache miss peaks and DB load after deploys/batch updates.

### Do Not Solve It by Using REFRESH on Every Request

If every request uses `CacheStoreMode.REFRESH` to ensure freshness, the system shifts most read load back to the DB, forfeiting shared cache benefits.

## 46. Hibernate Statistics for Observing Cache Behavior

Standard JPA provides `Cache.contains()` and `evict()`, yet **does not define an identical detailed hit/miss/put metrics suite across all providers**.

For example, Hibernate can expose `SessionFactory` statistics:

~~~java
SessionFactory sf =
    emf.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();

long hits = stats.getSecondLevelCacheHitCount();
long misses = stats.getSecondLevelCacheMissCount();
long puts = stats.getSecondLevelCachePutCount();
~~~

This is a Hibernate-specific API requiring:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
~~~

and appropriate statistics configuration, such as enabling statistics in a test environment. API names/lifecycles depend on the Hibernate version.

### Interpreting Metrics Properly

- **Hit:** provider actually found suitable state in L2.
- **Miss:** checked L2, but no suitable state existed.
- **Put:** placed state into L2.

These metrics do not correspond 1:1 with SQL counts: a query might run a SELECT to find IDs while entity state comes from L2; conversely, a DTO query generates no L2 hits.

### Do Not Measure Just One Request and Conclude

Caches need warm-up and eviction policies; tests must control initial state and create **fresh EntityManagers** between steps so the first-level cache does not obscure L2 behavior.

## 47. Basic Testing: USE → BYPASS → REFRESH

Set up fixture:

~~~text
Product#10:
  price=100000
  version=7
~~~

### Phase A: Warm the Shared Cache

~~~java
EntityManager emA = emf.createEntityManager();
try {
    Product p = emA.find(
        Product.class,
        productId,
        Map.of(
            "jakarta.persistence.cache.retrieveMode",
            CacheRetrieveMode.USE,
            "jakarta.persistence.cache.storeMode",
            CacheStoreMode.USE
        )
    );
    assertNotNull(p);
} finally {
    emA.close();
}
~~~

### Phase B: Create a Controlled Stale Shared Cache

In a dedicated integration test, a connection/JDBC operation outside the JPA cache protocol updates Product and commits:

~~~sql
UPDATE products
SET price=120000, version=8
WHERE id=10;
~~~

Note that if the test shares an uncommitted transaction or the cache provider has external invalidation, results must be adjusted; the goal is testing a real stale L2 fixture.

### Phase C: Fresh EntityManager with Retrieve USE

~~~java
EntityManager emB = emf.createEntityManager();
try {
    Product p = emB.find(Product.class, productId);

    // May observe old cached state if L2 still holds it.
    // Do not assert every provider definitely returns 100000.
} finally {
    emB.close();
}
~~~

### Phase D: Fresh EntityManager with Retrieve BYPASS

~~~java
EntityManager emC = emf.createEntityManager();
try {
    Product p = emC.find(
        Product.class,
        productId,
        Map.of(
            "jakarta.persistence.cache.retrieveMode",
            CacheRetrieveMode.BYPASS,
            "jakarta.persistence.cache.storeMode",
            CacheStoreMode.REFRESH
        )
    );

    // If new committed state was read from DB:
    assertEquals(
        new BigDecimal("120000.00"),
        p.getPrice());
} finally {
    emC.close();
}
~~~

### Why Create a Fresh EntityManager at Each Phase?

To avoid pulling Product straight out of the first-level identity map. Reusing one EntityManager throughout the test causes managed state to dominate results, no longer measuring shared-cache retrieve/store modes accurately.

## 48. Testing That Store BYPASS Does Not Warm the Cache

Another test:

1. Evict Product#10 from L2.
2. Create a fresh EntityManager, load Product#10 with `retrieve=BYPASS` and `store=BYPASS`.
3. Close the EntityManager.
4. Check cache statistics/`contains` if reliably supported by the provider/cache backend.
5. Load Product#10 with `retrieve=USE` and observe hits/misses.

### Pseudocode

~~~java
Cache cache = emf.getCache();
cache.evict(Product.class, productId);

EntityManager em = emf.createEntityManager();
try {
    em.find(
        Product.class,
        productId,
        Map.of(
            "jakarta.persistence.cache.retrieveMode",
            CacheRetrieveMode.BYPASS,
            "jakarta.persistence.cache.storeMode",
            CacheStoreMode.BYPASS
        )
    );
} finally {
    em.close();
}

boolean cached =
    cache.contains(Product.class, productId);
~~~

With a cache provider honoring the mode and an isolated fixture, the expected outcome is that this operation does not actively populate Product into L2. However, concurrent/shared cache tests can be affected by other requests and cache implementations; combine specific metrics rather than treating `contains()` as an all-purpose internal probe.

## 49. Testing REFRESH When L1 Already Contains the Entity

A test must distinguish:

~~~text
Case 1:
  Fresh EntityManager, Product not yet managed.
  find(... CacheStoreMode.REFRESH).

Case 2:
  EntityManager already manages Product.
  find(... CacheStoreMode.REFRESH).

Case 3:
  EntityManager already manages Product.
  em.refresh(product).
~~~

### What the Test Must Observe

- Does a new SQL SELECT execute?
- Does the Product Java object keep the same identity?
- What version/price is returned?
- How do cache hits/misses/puts change?
- Is a transaction/database snapshot hiding the committed update?

**Do not equate Case 1 with Case 2.** That is the fastest way to catch the false assumption that `CacheStoreMode.REFRESH` forces every `find()` to re-SELECT even when the entity is already managed.

## 50. Testing Coordination with @Version

A scenario:

~~~text
TX_A:
  Loads Product#10 version=7

TX_B:
  Updates Product#10 version=8
  COMMITs

TX_A:
  Attempts to edit Product#10 and FLUSH
~~~

If both writes follow the optimistic version protocol, TX_A must detect the conflict or the database must reject the transaction per isolation, **even if TX_A's initial cache mode was USE**.

### What to Distinguish

- **Cache hit/miss:** where the initial state came from.
- **Optimistic conflict:** whether the provider detects the stale version on write.
- **Transaction isolation:** which concurrent histories the DBMS allows/forbids.

Do not treat a cache hit as proof an UPDATE will silently overwrite; nor treat `@Version` as a mechanism keeping caches permanently fresh.

## 51. Pitfalls When Benchmarking Cache Modes

A benchmark:

~~~java
for (int i = 0; i < 1000; i++) {
    em.find(Product.class, productId);
}
~~~

primarily measures the **L1 identity map**, not L2. After the first iteration, the remaining 999 calls return the exact same managed instance.

### A Sounder L2 Benchmark

~~~text
1. Initialize EntityManagerFactory and cache provider.
2. Warm L2 if measuring a hit scenario.
3. Create a fresh EntityManager per trial.
4. find Product under the mode being measured.
5. Close EntityManager.
6. Collect SQL metrics + L2 hits/misses/puts + latency.
7. Repeat across multiple entity keys and a representative access distribution.
~~~

### Separating Three Scenarios

| Scenario | Purpose |
| --- | --- |
| Cold cache | Measure DB SELECT and store overhead |
| Warm cache + USE | Measure L2 hit benefit |
| Warm cache + BYPASS | Measure cost when L2 is not used |

Do not compute a cache hit ratio across a service running mixed query types and attribute all latency to CacheRetrieveMode. Network, DB, serialization, transactions, and association fetching all contribute.

## 52. Caching and Fetch Plans Are Two Separate Axes

Entity:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Category category;
~~~

and:

~~~java
@OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
private List<ProductReview> reviews;
~~~

`FetchType.LAZY/EAGER` decides **when an association must be loaded** per JPA/provider semantics.

`CacheRetrieveMode`/`CacheStoreMode` decides **how entity-state loading interacts with the shared cache**.

### Two Axes Do Not Replace Each Other

A Product with a `FetchType.LAZY` category can load from L2, yet accessing `category` afterward can still trigger SQL or a separate cache lookup if `category` is not yet managed.

Conversely, `CacheRetrieveMode.BYPASS` does not force the provider to fetch every LAZY association immediately.

### When a Detail View Is Needed

For a Product detail API needing Category name and Reviews, query-level fetch plans such as `JOIN FETCH`, `EntityGraph`, or DTO projection remain essential. Cache mode does not solve N+1 queries with a single enum.

## 53. Impact of Refresh on Relationships/Collections

A root entity and its associations can involve several kinds of state:

~~~text
Product#10
  price
  version
  category -> Category#2
  reviews  -> Collection<ProductReview>
~~~

REFRESHing Product does not mean:

- Every Category in the system is refreshed.
- Every ProductReview in the cache is evicted.
- Every EntityManager managing Category#2 immediately sees new state.

JPA defines rules for cascade refresh and provider-managed relationship state, yet exact scope must be understood from mappings, cascade types, fetch plans, and the cache provider.

### CascadeType.REFRESH vs. CacheStoreMode.REFRESH

~~~java
@ManyToOne(cascade = CascadeType.REFRESH)
private Category category;
~~~

`CascadeType.REFRESH` propagates an **entity lifecycle refresh operation** per the mapping.

~~~java
CacheStoreMode.REFRESH
~~~

is a **shared cache store mode**.

Both share the word "REFRESH" but serve different functions. Do not sprinkle cascade REFRESH across the entire graph trying to update caches.

## 54. Evicting Associations vs. Entities

When Category#2 changes its name:

~~~java
cache.evict(Category.class, categoryId);
~~~

this targets the cached state of **Category#2**. Depending on the provider's cache structure, it does not necessarily delete every Product#10..#N or every cached query result containing the Category name.

If a Product DTO containing `categoryName` is cached separately in Spring Cache/Redis, evicting Category from L2 **does not automatically invalidate that DTO cache**.

### Mapping the Dependency Graph

~~~text
Database Category
    |
    +-- JPA L2 Category region
    |
    +-- Hibernate query result cache
    |
    +-- Spring Cache ProductDto
    |
    +-- CDN/HTTP response cache
~~~

Each layer has its own invalidation mechanism. CacheRetrieveMode/CacheStoreMode address only one specific JPA layer.

## 55. Security and Sensitive Data in Caches

A shared cache can cause entity state to outlive a single user's request/transaction. Therefore:

- Do not cache information restricted to specific scopes unless tenant/auth isolation is guaranteed.
- Do not place credentials, secrets, or tokens in entity caches without a clear justification and security policy.
- Inspect the provider's cache keys, cache regions, and serialization/encryption.
- Manage data retention/eviction appropriately.
- Never carelessly log cache contents or SQL bind params containing sensitive data.

### Bypass Is Not a Security Boundary

`CacheRetrieveMode.BYPASS` does not check user roles. An entity loaded straight from the DB for the wrong tenant is still a data leak.

**Security must be enforced by authorization, query filters, tenancy models, and database controls**, not cache hints.

## 56. Common Errors

| Symptom or Misconception | Cause | Resolution |
| --- | --- | --- |
| Set BYPASS yet no new SELECT observed | Entity already managed in L1 | Use fresh context / intentional refresh |
| USE yet no cache hits | L2 disabled/not cacheable/cache miss | Check SharedCacheMode, provider metrics |
| USE means "zero SQL" | Queries/associations can still query DB | Measure full use case |
| Store BYPASS means "evict old entry" | BYPASS is an operation store policy | Use `Cache.evict` |
| REFRESH refreshes the entire entity cache | Only state tied to the operation | Evict/refresh the proper scope |
| Refresh mode equals `em.refresh()` | Two APIs with different targets | Separate L1 refresh and L2 store mode |
| `em.clear()` clears L2 | Clear only affects persistence context | Use Cache API separately |
| `em.refresh()` is always safe when entity is dirty | Pending changes can be overwritten | Flush/rollback/design boundaries |
| Store BYPASS saves all memory | Entities still enter L1 | Manage EntityManager lifecycle/DTOs |
| Cache BYPASS prevents lost updates | Concurrent writers still exist | @Version/locks/atomic SQL |
| @Version auto-invalidates every cache node | External writers/clusters need protocol | Cache backend/invalidation design |
| DTO query is served from L2 entity cache | Projections are not managed entity loads | Inspect query execution/separate cache |
| Hibernate query cache is JPA L2 entity cache | Two distinct cache layers | Configure/measure separately |
| Spring Cache `@Cacheable` equals JPA `@Cacheable` | Different APIs and cache keys | Place the right annotation |
| `@Cacheable(true)` turns on all caching | Needs SharedCacheMode/provider backend | Configure and test |
| REFRESH every GET to stay fresh | DB load spikes, does not solve races | Design a consistency policy |
| External JDBC UPDATE yet cache stays stale | No invalidation | Evict/event/version protocol |
| Evict before commit eliminates staleness | Readers may repopulate with old state | Post-commit invalidation/ordering |
| `@Cacheable(false)` protects auth | Unrelated to access permissions | ACL/tenant checks |
| Test reuses EntityManager A for every step | L1 masks L2 behavior | Create multiple contexts |
| Judging cache solely by SELECT count | Query filtering/cross associations | SQL + cache metrics |
| Switched cache mode without resetting transaction | Old snapshot may still dominate | Proper transaction visibility |
| Query hint differs from standard due to casing | Property ignored | Use exact Jakarta literal |
| Using javax hints with Jakarta provider unverified | Namespace from older generation | Use `jakarta.*` for JPA 3.x |
| Calling `evictAll` on every Product edit | Cache hit rate plunges | Evict targeted entity/region |
| Bypassing everything instead of fixing cache protocol | DB load increases, consistency bugs persist | Fix invalidation or selectively disable L2 |
| Bulk update bypasses version/cache rules | Managed state and cache can go stale | Proper write/clear/evict protocol |

## 57. Workflow for Choosing Modes by Use Case

When designing a read operation, follow this sequence:

1. **Identify the entity and data freshness requirement.** Does data rarely change or update every second?
2. **Identify all write paths.** Only JPA with the same provider, or also JDBC/procedures/migrations?
3. **Check SharedCacheMode and @Cacheable.** Does the entity truly participate in L2?
4. **Determine persistence context scope.** Is the entity already managed?
5. **Choose retrieve mode.** Do you trust L2 as a state source?
6. **Choose store mode.** Want to populate L2, skip storing, or refresh?
7. **Determine transaction isolation and DB routing.** How are primary/replica reads and snapshots handled?
8. **Review the fetch plan.** Does the query return entities, DTOs, associations, or aggregates?
9. **Design invalidation.** Can external writes leave the cache stale?
10. **Measure.** Cache hits/misses/puts, SQL, latency, DB load.
11. **Test concurrency.** Two EntityManagers, external writers, multiple nodes if applicable.
12. **Document the decision** so other services do not apply conflicting modes to the same entity without understanding the impact.

### Practical Selection Table

| Use Case | Retrieve | Store | Notes |
| --- | --- | --- | --- |
| Stable Product catalog, standard caching | USE | USE | Enables cache reuse |
| Check fresh DB data, want to warm cache | BYPASS | USE or REFRESH | Weigh stale entry/refresh semantics |
| One-time entity export | BYPASS | BYPASS | Avoids L2 pollution; still manage L1 |
| Read rare entity, accept existing cached entry | USE | BYPASS | Avoids proactively storing more |
| Reload potentially stale shared cached state | BYPASS/USE | REFRESH | Use appropriate context; do not confuse with `em.refresh` |
| Inventory requiring transaction protection | Bypass cache if sensible | BYPASS if not storing | Still need atomic UPDATE/locks/constraints |
| Read-only DTO API | Depends | Depends | Query projections generally do not rely on L2 entity state |

**Do not treat this table as a rigid mandate:** every cache provider, workload, and consistency requirement must be verified with integration tests.

## 58. Practice Exercises

### Exercise 1 — Two Enums

How do `CacheRetrieveMode` and `CacheStoreMode` differ?

**Hint:** retrieve controls reading from the shared cache; store controls storing/refreshing entity state in the shared cache.

### Exercise 2 — Valid Values

How many standard values does CacheRetrieveMode have? How many does CacheStoreMode have?

**Hint:** retrieve `USE`, `BYPASS`; store `USE`, `BYPASS`, `REFRESH`.

### Exercise 3 — First-Level Cache

Within the same EntityManager, after loading Product#10, does calling `find(... retrieve BYPASS)` guarantee re-SELECTing the DB?

**Hint:** no; the managed instance can be reused from the persistence context.

### Exercise 4 — CacheStoreMode.BYPASS

A Product already exists in L2. Simply calling `find(... store BYPASS)`—does that guarantee the old entry is deleted?

**Hint:** no; store BYPASS is not evict.

### Exercise 5 — Evicting One Entry

You want to remove Product#10 from the shared cache. Which standard API fits?

**Hint:** `emf.getCache().evict(Product.class, 10L)` with the matching ID type.

### Exercise 6 — Evict and L1

Does `Cache.evict(Product.class,10L)` immediately update the price on an EntityManager already holding managed Product#10?

**Hint:** no; L1 is not auto-refreshed just because L2 was evicted.

### Exercise 7 — CacheStoreMode.REFRESH

When is REFRESH mode used? Does it mean every entity in the persistence unit refreshes?

**Hint:** forces refreshing cached state of an eligible load from the DB; not `evictAll`.

### Exercise 8 — em.refresh

What changes can `em.refresh(product)` lose?

**Hint:** unflushed pending changes on managed Product can be overwritten with DB state.

### Exercise 9 — @Cacheable

Does `@Cacheable(true)` on Product turn on L2 caching automatically across all providers?

**Hint:** no; shared-cache-mode/cache backend configuration also applies.

### Exercise 10 — SharedCacheMode

What is the difference between ENABLE_SELECTIVE and DISABLE_SELECTIVE?

**Hint:** ENABLE_SELECTIVE caches only entities opted in as true; DISABLE_SELECTIVE caches all except those marked false.

### Exercise 11 — USE/BYPASS

You want to bypass a shared cached Product yet allow storing newly DB-read state. Which combination do you pick?

**Hint:** `CacheRetrieveMode.BYPASS` + `CacheStoreMode.USE`.

### Exercise 12 — BYPASS/BYPASS

You want a read-only batch over many entities that neither consults nor warms L2. Which modes do you pick?

**Hint:** retrieve BYPASS, store BYPASS.

### Exercise 13 — USE/BYPASS

Why can retrieve USE + store BYPASS still return stale cached state?

**Hint:** retrieve USE permits using an existing L2 entry; store BYPASS does not remove it.

### Exercise 14 — @Version

Product has `@Version`. A native SQL update outside JPA does not invalidate L2. Does version guarantee all readers get fresh state?

**Hint:** no; version is part of the concurrency protocol; cache invalidation must still be managed.

### Exercise 15 — First-Level State

Within a transaction, Product's price was changed in Java but not committed. Does calling `find` with BYPASS prove that price has committed?

**Hint:** no; the object can still be the managed instance holding uncommitted state.

### Exercise 16 — Database Isolation

A transaction sits in an old snapshot. Does using retrieve BYPASS and store REFRESH guarantee reading another transaction's new commit?

**Hint:** no; DB isolation/snapshots and managed state still dictate visibility.

### Exercise 17 — Query DTO

A constructor projection returns ProductRow with id/sku/price. Is L2 entity cache guaranteed to serve the DTO query?

**Hint:** no; scalar/DTO projection differs from entity state loading.

### Exercise 18 — Query Cache

Is Hibernate's query cache the same API as JPA CacheRetrieveMode?

**Hint:** no; query result caching is provider-specific.

### Exercise 19 — Spring Cache

Is `org.springframework.cache.annotation.Cacheable` the same as `jakarta.persistence.Cacheable`?

**Hint:** no; caching method results differs from shared JPA entity caching.

### Exercise 20 — L1 Memory

A batch export uses store BYPASS, yet the same EntityManager loads 100,000 Products. Why might it still consume lots of RAM?

**Hint:** the first-level persistence context still manages entities; use DTOs/fresh EMs/appropriate batch lifecycles.

### Exercise 21 — Cache Warm-Up

You just evicted the Product cache due to a new data import. Why can having every request use REFRESH overload the DB?

**Hint:** every request forces fetching state from the DB, causing a stampede; warm-up/throttling/cache strategy is needed.

### Exercise 22 — Multi-Tenant

A `find` with BYPASS returns a Product belonging to another tenant. Is this a bug in CacheRetrieveMode?

**Hint:** no; missing authorization/tenant isolation.

### Exercise 23 — Evict Timing

Why can evicting the shared cache before an UPDATE transaction commits lead to stale entries being warmed back up?

**Hint:** a reader reads the old committed DB state and stores it back into L2 before the writer commits.

### Exercise 24 — Statistics

A benchmark calls `em.find(Product.class,10L)` 1,000 times on **the same EntityManager**. Why does it fail to measure L2 hits properly?

**Hint:** after the first call, the L1 identity map typically serves the remaining calls.

### Exercise 25 — Real Test

Design a test comparing USE, BYPASS, and REFRESH using fresh EntityManagers and a JDBC update outside the cache protocol.

**Hint:** warm L2, commit external update, open fresh EMs for each mode load, observe SQL/L2 stats and state.

### Exercise 26 — Cache Invalidation

A system has JPA, JDBC, stored procedures, and Spring Cache. Why is `@Cacheable(true)` alone insufficient?

**Hint:** multiple write paths and cache layers require dedicated invalidation/consistency protocols.

### Exercise 27 — Transaction

During checkout, you bypass L2 before checking stock without acquiring a lock or conditional UPDATE. Is overselling still possible?

**Hint:** yes; cache mode does not make check-then-act atomic.

### Exercise 28 — REFRESH and Cascade

Is `CacheStoreMode.REFRESH` the same as `CascadeType.REFRESH`?

**Hint:** no; one is a cache mode, the other is a lifecycle cascade.

### Exercise 29 — Hint Names

Write the exact two Jakarta Persistence property names used for retrieve/store.

**Hint:** `jakarta.persistence.cache.retrieveMode` and `jakarta.persistence.cache.storeMode`.

### Exercise 30 — Use-Case Analysis

A public catalog API has heavy read traffic, unified updates through JPA, and healthy L2 caching. Should every request default to BYPASS/BYPASS?

**Hint:** usually no; USE/USE can be far more effective. Measure and define freshness requirements.

## 59. Quick Reference Table

| To Remember | Answer |
| --- | --- |
| Which values does CacheRetrieveMode have? | `USE`, `BYPASS` |
| Which values does CacheStoreMode have? | `USE`, `BYPASS`, `REFRESH` |
| Retrieve USE | Permits reading shared entity cache |
| Retrieve BYPASS | Do not use L2 to retrieve state in applicable load |
| Store USE | Permits storing entity state into L2 |
| Store BYPASS | Do not store load's state; does not auto-evict |
| Store REFRESH | Refreshes cached state from database on applicable load |
| First-level cache? | Persistence context of EntityManager |
| Second-level cache? | Shared entity cache supported/configured by provider |
| Does bypassing L2 bypass L1? | No |
| Does REFRESH mode replace `em.refresh`? | Not by default |
| Does `em.clear()` evict L2? | No |
| Can `em.refresh(entity)` lose pending changes? | Yes |
| Standard Cache API | `emf.getCache().contains()/evict()/evictAll()` |
| Which entities can be cached? | Depends on SharedCacheMode, `@Cacheable`, and provider |
| Is query cache portable via these two enums? | Not the same standard JPA API |
| Can caching be used with `@Version`? | Yes, with proper coherence management |
| Can cache bypass replace database locking? | No |
| Does external SQL auto-invalidate L2? | Not assumed by default |
| When to use BYPASS/USE? | Want to load from DB, allow storing to cache |
| When to use BYPASS/BYPASS? | Neither consult nor warm L2 for this load |
| When to use REFRESH? | Want to refresh cached entity state from DB |
| Does a DTO query definitely use entity L2? | No |
| Does cache mode protect multi-tenancy? | No |
| How to test L2 properly? | Fresh contexts, cache warm-up, SQL + stats |
| How to choose modes | By workload, data freshness, invalidation, and transactions |

## Conclusion

**`CacheRetrieveMode` and `CacheStoreMode` are two standard Jakarta Persistence tools for expressing how an entity-loading operation interacts with the shared entity cache.** `CacheRetrieveMode.USE` allows using cached state, while `BYPASS` skips the shared cache when retrieving state; `CacheStoreMode.USE` allows storing, `BYPASS` skips storing, and `REFRESH` requests refreshing cached state from the database. Modes can be set via the two property hints `jakarta.persistence.cache.retrieveMode` and `jakarta.persistence.cache.storeMode` on `EntityManager.find()` or `Query.setHint()` per operation scope.

However, **the shared cache is not the persistence context**. If an entity is already managed in the current EntityManager, BYPASS/REFRESH modes do not promise that JPA ignores the identity map and re-SELECTs. `em.refresh(entity)`, `em.clear()`, and `EntityManagerFactory.getCache().evict(...)` solve different problems; do not substitute them mechanically. `@Cacheable`, SharedCacheMode, and the cache backend also determine whether shared caching actually operates.

In real applications, choose modes according to **required data freshness, read/write frequency, write paths outside JPA, transaction isolation, multi-tenancy, and performance**. When data carries critical invariants like inventory or payments, bypassing cache cannot replace optimistic locking, pessimistic locking, atomic conditional UPDATEs, or constraints. When multiple cache layers or multiple writers exist, maintain a consistent invalidation policy and integration tests using **multiple EntityManagers, committed state, and real cache metrics**.

The final principle is to **separate the source of truth, where copies are stored, persistence context lifecycle, and transaction boundaries**. Only by clearly understanding those four factors will choosing USE, BYPASS, or REFRESH deliver the intended performance and freshness rather than a false sense of safety.
