# Distinguishing Entity Cache and Query Result Cache

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Caching

In a system using JPA, many developers say "caching is enabled" yet still see JPQL queries execute, or conversely: a query hits a cache yet the application still sends SQL to load each entity. Those phenomena are not necessarily bugs. They stem from **entity data caching** and **query result caching** being two distinct mechanisms.

- **Entity cache** typically keys by identifier: "For entity type `Product` and ID `42`, is there cached state to reconstruct the entity?"
- **Query result cache** keys by query specification and parameters: "For active Products, minimum price `100`, sorted by `price`, limited to 20 rows, which result set was previously computed?"
- **Persistence context / first-level cache** is yet another layer: managed entities already loaded into the **current EntityManager**, preserving identity and backing dirty checking.
- **Query plan cache** only retains parsed/compiled execution plans or metadata; **it does not store result rows**.

Therefore, you must distinguish **three data layers inside the ORM** as well as caches at other tiers (Spring method cache, HTTP cache, database buffer/result cache). When designing or debugging, the right question is not "Is caching turned on?" but **which cache type, what is the key, what data is stored, what is the scope, when is it invalidated, and how are hits/misses measured?**

This lesson focuses on the **Jakarta Persistence (JPA)** specification, clarifying what is portable JPA versus what belongs to **Hibernate ORM/provider-specific** behavior. Examples use `jakarta.persistence.*`. If a project uses older JPA with `javax.persistence.*`, package names and hint prefixes differ accordingly.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among **first-level cache**, **second-level entity cache**, and **query result cache**.
2. Distinguish entity caching by `(entity type, primary key)` from result caching by `(query, parameters, pagination, filters, ...)`.
3. Understand why one `EntityManager` can return the same Java object instance without running SQL.
4. Understand the role of `EntityManagerFactory` and `Cache` in standard JPA shared entity caching.
5. Use `@Cacheable`, `SharedCacheMode`, `CacheRetrieveMode`, and `CacheStoreMode` within their proper scope.
6. Understand that standard JPA **does not define a universal query result cache configuration API** equivalent to Hibernate's query cache mechanisms.
7. Distinguish Jakarta Persistence `@Cacheable` from Spring Cache `@Cacheable`.
8. Understand why L2 entity caching still runs JPQL SQL when the query result is uncached.
9. Understand why a query cache hit can still emit SELECTs to load entities if entity state is missing from L1/L2.
10. Explain invalidation upon entity insert/update/delete, filter membership changes, and updates outside the ORM.
11. Distinguish clearing entities from L1, evicting L2, and evicting the query cache.
12. Understand cache mode hints and the limits of `refresh()`, `clear()`, and `evict()`.
13. Analyze caching impacts on sensitive data, tenant isolation, consistency, and transactions.
14. Know when **to** cache frequently repeated queries and when not to cache queries with diverse parameters or rapidly mutating data.
15. Use logging and Hibernate statistics to measure entity hits/misses and query cache hits/misses separately.
16. Design cold/warm cache experiments with fresh EntityManagers to avoid false conclusions.
17. Recognize the effects of collection caching, lazy associations, and N+1 queries.
18. Design invalidation/TTL strategies aligned with data-freshness SLAs.

## 2. Map of Cache Layers

```text
                           APPLICATION
                                |
                                v
                   EntityManager / Session
                  +------------------------+
                  | FIRST-LEVEL CACHE (L1) |
                  | managed entities       |
                  | scoped to context      |
                  +------------------------+
                                |
                     JPA operation / JPQL
                                |
              +-----------------+------------------+
              |                                    |
              v                                    v
    SHARED ENTITY CACHE (L2)              QUERY RESULT CACHE
    by (type, primary key)                by query + params + ...
    entity state                          IDs/scalars/tuples per provider
              |                                    |
              +-----------------+------------------+
                                |
                                v
                  SQL / DATABASE ENGINE
                     tables and indexes
                                |
                      DB buffer / plan cache
```

Simplified diagram: cache lookup order is not always a single linear path. For example, when executing JPQL **without a query result cache**, the provider may send SQL to find matching rows and materialize entity states from L1/L2 depending on its plan. When the query cache returns IDs, fetching entities by ID can go through L1/L2 or the database. Do not picture the query cache as sitting "on top of L2 replacing everything."

### 2.1. Quick Comparison Table

| Aspect | L1 Persistence Context | L2 Entity Cache | Query Result Cache |
|---|---|---|---|
| Level of support | Core JPA | JPA defines shared cache API/modes; implementation per provider | No universal portable query-result-cache API in JPA |
| Scope | One persistence context / EntityManager | Usually shared across EntityManagers of the same EntityManagerFactory / cache region | Per provider/cache regions and configured lifetime |
| Logical key | Entity identity | Entity type + primary key, optionally tenant/region | Query + parameters + pagination + filters/sort/tenant/context |
| Contents | Managed instances, tracked state | State needed to reconstruct entities, not a shared managed Java instance | ID sets, scalar/tuple/projection results, provider metadata |
| Enabled by default? | Always active in JPA entity management | Depends on provider, config, and SharedCacheMode | Usually opt-in, provider-dependent |
| Replaces JPQL SELECT on DB? | Not guaranteed | **Not automatically** | Possibly, if query is eligible and cache hits |
| Helps `find` by ID? | Yes | Yes, if enabled and hit | Not primary purpose |
| Dirty checking? | Yes | No | No |
| Cleared by `em.clear()`? | Yes, detaches managed entities | No | No |
| Cleared by `emf.getCache().evict(...)`? | Does not auto-clear managed L1 | Yes per JPA API | Not implicitly |
| Stale risk | Long-lived contexts | Invalidation/TTL/provider/out-of-band writes | Dependency invalidation/TTL/external writers |

**Core point:** though all called "caches," their data, keys, scopes, and invalidation mechanics differ.

---

## 3. First-Level Cache: The Foundation to Grasp First

Each `EntityManager` manages a **persistence context**: a set of entity instances with distinct identity and lifecycle.

Example:

```java
EntityManager em = emf.createEntityManager();

try {
    Product first = em.find(Product.class, 42L);
    Product second = em.find(Product.class, 42L);

    System.out.println(first == second); // true when same managed identity
} finally {
    em.close();
}
```

For an entity of the same type/ID managed in one persistence context, JPA guarantees Java-object-level identity: `first` and `second` represent the same managed entity instance. The second `find` is typically resolved from the persistence context without an extra SELECT.

### 3.1. L1 Is Not an Optional Cache to Toggle On/Off

The persistence context is foundational to JPA, not a feature appearing only when configuring Hibernate L2. Even if configured with no L2 and no query cache, **L1 still exists**.

### 3.2. L1 Holds Objects with Managed State

L1 stores managed entity state, serving:

- Identity map.
- Change tracking / dirty checking.
- Relationships in the object graph.
- Merge, persist, remove, and flush.
- Synchronizing the unit of work with transactions.

An entity in L1 may already be modified in Java before flushing/committing. Never treat L1 data as always matching committed database values right away.

### 3.3. L1 Lives by Persistence Context, Not One SQL Statement

In a transaction-scoped context, lifecycle usually ties to the container/framework transaction. With an application-managed EntityManager, the context can live until `close()`, spanning multiple transactions depending on usage.

Thus, "L1 always exists for exactly one transaction in all JPA usage" is an overstatement.

### 3.4. Never Share EntityManager Across Threads

EntityManager is not thread-safe for concurrent multi-threaded access. L1 is neither a distributed cache nor a shared cache across request threads.

---

## 4. Second-Level Cache: Shared Entity State

The **second-level cache (L2)** is called second-level because it sits outside a single persistence context, typically attached to `EntityManagerFactory`/`SessionFactory` and provider cache regions.

Example:

```text
EntityManager A              EntityManager B
      |                            |
   L1 of A                      L1 of B
      |                            |
      +-----------+----------------+
                  |
                  v
        L2: Product#42 -> cached state
                  |
                  v
               DATABASE
```

If Product#42 is absent from B's L1 yet present in L2 and eligible for caching, the provider can instantiate a new managed Product **inside B** without running a SELECT for that entity state.

### 4.1. L2 Does Not Store One Shared Java Object Instance for All EMs to Edit

```java
EntityManager a = emf.createEntityManager();
EntityManager b = emf.createEntityManager();

try {
    Product pA = a.find(Product.class, 42L);
    Product pB = b.find(Product.class, 42L);

    System.out.println(pA == pB);
} finally {
    a.close();
    b.close();
}
```

Two separate persistence contexts **are not required** to return the same Java object instance. Normally they are separate managed instances; `pA == pB` is not a criterion for an L2 cache hit.

L2 shares **data/state** to reconstruct instances, not a single shared managed Java entity object across EntityManagers.

### 4.2. L2 Key Follows Entity Identity

Conceptually:

```text
Entity cache key:
  entityName = demo.domain.Product
  primaryKey = 42
  tenantId   = tenant-1 (if multi-tenancy scheme requires)
  region     = productRegion (provider-defined)
```

Exact key encoding is a provider/cache implementation detail. The principle, however, is **access by entity identity**, not by JPQL search predicate.

### 4.3. L2 and Query Results Differ from the Very Question Asked

```text
L2 asks:
  Does Product#42 have cached state?

Query cache asks:
  Does SELECT p WHERE p.active=true ORDER BY price
  with filter params X, Y have a cached result?
```

L2 does not automatically know "which Products have `active=true`" simply because many Products are cached.

---

## 5. Query Result Cache: Caching the Question and the Answer

A query:

```jpql
SELECT p
FROM Product p
WHERE p.active = true
  AND p.category = :category
ORDER BY p.price ASC, p.id ASC
```

with `category = "BOOK"` may yield:

```text
[Product#12, Product#19, Product#42]
```

**Query result cache** can store a representation of **the result set corresponding to that query and its parameters**.

The logical key usually includes:

```text
query:
  SELECT p ... WHERE active=true AND category=:category
bindings:
  category="BOOK"
pagination:
  offset=0, maxResults=20
sort/filter context:
  ORDER BY price ASC,id ASC
tenant/security context:
  tenant-1, filters applied
```

Stored results may be entity IDs, scalar values, tuples, or another internal format depending on query and provider/version.

### 5.1. Query Cache Is Not Query Plan Cache

Two concepts:

- **Query plan cache:** stores parse trees, plans/ASTs, and mapping/parameter metadata to cut parsing/compilation overhead.
- **Query result cache:** stores computed data results for a query with specific bind values to potentially skip re-executing the SQL if still valid.

When Hibernate logs "query plan cache hit," **never conclude SQL data SELECTs were skipped**.

### 5.2. Query Cache Does Not Mean "Auto-Cache Every JPQL Query"

In Hibernate ORM, query result caching must be **explicitly configured/enabled** and usually **marked cacheable per query**. Enabling the second-level cache does not automatically make every JPQL query cacheable.

### 5.3. Query Cache Cannot Stay Immutable When Tables Change

If a new Product is inserted into category BOOK, the result of `WHERE active=true AND category='BOOK'` may need to change. Query caches need proper invalidation/revalidation; otherwise they return missing or extra IDs/scalars.

---

## 6. Three Crucial Query Runs to Distinguish

Assume Product#42 already exists in the database and we use Hibernate with valid L2/query cache config.

### 6.1. Run A — `find` in the Same EntityManager

```java
Product p1 = em.find(Product.class, 42L);
Product p2 = em.find(Product.class, 42L);
```

Predictions to check:

- First call may load from DB/L2.
- Second call uses L1 if the entity remains managed.
- You cannot use this result to prove **L2** hit because only one persistence context was involved.

### 6.2. Run B — `find` in a Fresh EntityManager

```java
EntityManager em1 = emf.createEntityManager();
Product p1 = em1.find(Product.class, 42L);
em1.close();

EntityManager em2 = emf.createEntityManager();
Product p2 = em2.find(Product.class, 42L);
em2.close();
```

If Product belongs to the L2 cache, the entry was put, and it hasn't gone stale/evicted, `find` in EM2 **can** hit L2. This is a proper test for entity caching.

### 6.3. Run C — Running the Same JPQL in Two Fresh EntityManagers

```java
List<Product> first = queryBooks(em1);
List<Product> second = queryBooks(em2);
```

If only L2 is enabled **without query result caching**, the JPQL query identifying Products matching the predicate usually **still needs SQL**, even if some entity states are cached.

If query caching is enabled and the query is marked cacheable, the second run can hit the query cache and skip SQL for the result set—yet it may still need SQL to load any entity IDs missing from L1/L2.

---

## 7. Four-Case Matrix: Entity Cache vs. Query Cache

| L2 Entity Cache | Query Result Cache | JPQL Returning Entities |
|---|---|---|
| Off | Off | Query executes SQL; entities materialize from DB/persistence context |
| On, query cache off | Off | JPQL usually still executes SQL to find result set; can leverage L2 depending on materialization |
| Off or L2 miss | On, query result hit | Can skip SQL finding IDs/tuples, yet still needs SELECT for missing entity states |
| On, query cache hit | On | Can avoid both query-result SQL and many entity-load SQLs if all cache entries remain valid |

The table expresses **possibilities**, not a provider-independent promise on SELECT counts. Materialization behavior, cache eligibility, fetch plans, and consistency strategies depend on provider/version.

### 7.1. Diagnostic Questions

If the query cache hits yet SQL still runs, ask:

- Is the query cache storing entity IDs?
- Are those entity IDs already in L1/L2?
- Are LAZY associations accessed during DTO mapping?
- Did a collection/region cache miss?
- Does the query use a different fetch graph than expected?
- Is there other SQL (sequences, flushes, lazy loads) mistaken for the main query SQL?

If L2 hits increase yet JPQL SQL keeps running, ask:

- Was the query marked cacheable?
- Is query caching globally enabled?
- Are too many distinct query keys causing query cache misses?
- Was the query invalidated by updates to related tables?
- Was data changed by bulk SQL/outside the provider?

---

## 8. Sample Entities Used Throughout

We have product categories and products.

```text
Category (1) -------- (N) Product
                              |
                              +-- id
                              +-- sku
                              +-- name
                              +-- price
                              +-- active
                              +-- updatedAt
                              +-- version
                              +-- category
```

### 8.1. Category

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String code;

    @Column(nullable = false, length = 150)
    private String name;

    protected Category() {}

    public Long getId() { return id; }

    public String getCode() { return code; }

    public String getName() { return name; }
}
```

### 8.2. Product

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String sku;

    @Column(nullable = false, length = 180)
    private String name;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    protected Product() {}

    public Long getId() { return id; }

    public String getSku() { return sku; }

    public String getName() { return name; }

    public BigDecimal getPrice() { return price; }

    public boolean isActive() { return active; }

    public Instant getUpdatedAt() { return updatedAt; }

    public Long getVersion() { return version; }

    public Category getCategory() { return category; }

    public void changePrice(BigDecimal next, Instant now) {
        Objects.requireNonNull(next);
        Objects.requireNonNull(now);

        if (next.signum() < 0) {
            throw new IllegalArgumentException("Price must be >= 0");
        }

        price = next;
        updatedAt = now;
    }

    public void deactivate(Instant now) {
        active = false;
        updatedAt = Objects.requireNonNull(now);
    }
}
```

`@ManyToOne(fetch=LAZY)` in the example is a deferral hint per JPA, not a guarantee the provider won't fetch Category immediately. It also **does not auto-enable caching for Category**.

### 8.3. Illustrative DDL

```sql
CREATE TABLE categories (
    id BIGINT PRIMARY KEY,
    code VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(180) NOT NULL,
    price DECIMAL(19,2) NOT NULL,
    active BOOLEAN NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    version BIGINT,
    category_id BIGINT NOT NULL,
    CONSTRAINT fk_product_category
      FOREIGN KEY (category_id) REFERENCES categories(id)
);

CREATE INDEX idx_products_category_active_price_id
  ON products(category_id, active, price, id);
```

DDL is illustrative; boolean/timestamp/index syntax and `Instant` mapping depend on DBMS/JDBC provider. Caching is not configured at the SQL/schema level: ORM caches reside at the Java/provider layer.

---

## 9. What Does Standard JPA Provide for Shared Entity Cache?

JPA includes:

- `jakarta.persistence.Cacheable`.
- `jakarta.persistence.SharedCacheMode`.
- `jakarta.persistence.CacheRetrieveMode`.
- `jakarta.persistence.CacheStoreMode`.
- `jakarta.persistence.Cache`.
- `EntityManagerFactory.getCache()`.
- Hints `jakarta.persistence.cache.retrieveMode` and `jakarta.persistence.cache.storeMode`.

These apply to **shared entity cache/state**, not a universal API to mark a JPQL query result cacheable.

### 9.1. Jakarta Persistence @Cacheable

```java
import jakarta.persistence.Cacheable;

@Entity
@Cacheable(true)
public class Product {
    // ...
}
```

`@Cacheable(true)` marks an entity eligible for shared caching **according to SharedCacheMode and provider configuration**. It does not replace specific cache provider/region config, nor mean every query returning Product gets result-cached.

### 9.2. SharedCacheMode

| Mode | Meaning |
|---|---|
| `ALL` | Entities are shared-cached |
| `NONE` | Do not use shared cache for entities |
| `ENABLE_SELECTIVE` | Cache only entities selected via `@Cacheable(true)` |
| `DISABLE_SELECTIVE` | Cache most entities except those marked `@Cacheable(false)` |
| `UNSPECIFIED` | Provider determines behavior per default configuration |

This is a **persistence-unit policy**, not a query result cache setting.

### 9.3. persistence.xml Example

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
  <persistence-unit name="shopPU"
                    transaction-type="RESOURCE_LOCAL">

    <class>demo.domain.Category</class>
    <class>demo.domain.Product</class>

    <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>

    <!-- JDBC/provider/cache region settings are configured
         separately per environment, not inferred from JPA annotations. -->
  </persistence-unit>
</persistence>
```

Use the namespace/version matching your project's Jakarta Persistence. The example does not create a cache provider by itself; it declares entity eligibility.

### 9.4. A Real Implementation Must Exist

The shared cache API is standard, yet support/activation and region/storage configuration differ across providers. Do not assume "adding `@Cacheable` makes `find` across different EMs hit cache" if the provider has no configured region factory/adapter.

---

## 10. CacheRetrieveMode and CacheStoreMode

JPA provides hints to direct **reading from** and **writing to** the shared cache:

```java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;

Map<String, Object> hints = new HashMap<>();

hints.put(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

hints.put(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);

Product product = em.find(Product.class, 42L, hints);
```

Imports:

```java
import java.util.Map;
import java.util.HashMap;
```

### 10.1. CacheRetrieveMode

| Mode | Intent |
|---|---|
| `USE` | Permits fetching state from shared cache via provider mechanism |
| `BYPASS` | Bypasses shared cache on retrieval within hint scope |

### 10.2. CacheStoreMode

| Mode | Intent |
|---|---|
| `USE` | Permits placing loaded state into shared cache |
| `BYPASS` | Do not store in shared cache per hint |
| `REFRESH` | Forces fetching appropriate fresh state and refreshing shared cache data per semantics/provider |

### 10.3. Bypassing L2 Does Not Remove Entities Managed in L1

Key point:

```java
Product a = em.find(Product.class, 42L);

// Same EntityManager: Product#42 is already managed.
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

Product b = em.find(Product.class, 42L, hints);
```

Never treat `BYPASS` as guaranteeing `b` re-queries the database when `Product#42` is already in **L1**. The hint targets the **shared cache**, whereas the persistence context still prioritizes managed identity. To observe fresh DB state, use `refresh` or a fresh context with appropriate transaction/isolation.

### 10.4. Cache Hints Are Not "Read Regardless of Isolation"

Even when bypassing L2, SQL remains subject to transaction isolation, MVCC, replica routing, and database constraints. BYPASS does not promise reading "the globally newest value" inside a transaction viewing an older snapshot.

---

## 11. JPA Cache API: Inspecting and Evicting Entity State

```java
import jakarta.persistence.Cache;

Cache cache = emf.getCache();

boolean present = cache.contains(Product.class, 42L);

cache.evict(Product.class, 42L);

cache.evict(Product.class);

cache.evictAll();
```

Meanings:

- `contains(Product.class, 42L)`: asks the provider whether shared cache holds state for that entity identity per API.
- `evict(Product.class, 42L)`: removes one entity entry.
- `evict(Product.class)`: removes entries belonging to an entity type.
- `evictAll()`: requests removing cached entities from shared cache per API.

### 11.1. What `Cache.evict()` Does Not Do

It does not automatically:

- Detach Product#42 already managed in any open EntityManager.
- Delete database rows.
- Undo pending changes in a transaction.
- Guarantee query result cache regions are cleared.
- Alter data in other cache tiers such as Spring Cache or HTTP caches.

### 11.2. An Experiment Leading to Wrong Conclusions

```java
Product p1 = em.find(Product.class, 42L);

emf.getCache().evict(Product.class, 42L);

Product p2 = em.find(Product.class, 42L);
```

If `p1 == p2` and no SQL ran on the last call, the cause is very likely **L1**, not `evict` failing. To measure L2 eviction, open a **fresh EntityManager** after evicting.

### 11.3. Cache.contains Does Not Mean Query Result Cache Hit

`cache.contains(Product.class, 42L) == true` only concerns ID 42's entity state. It does not say the `WHERE active=true ORDER BY price` query has a cached result.

---

## 12. Defining Entity Cache Keys vs. Query Cache Keys

### 12.1. Entity Cache Key

Typically bound to identity:

```text
Product, ID=42
```

If Product#42 has `price=125`, the L2 entry lets the provider reconstruct Product#42 in another context. Changing a query price filter does not turn the entity key into "Product price >= 100."

### 12.2. Query Result Cache Key

Example:

```text
Query:
  SELECT p FROM Product p
  WHERE p.active=true AND p.price >= :minimum
  ORDER BY p.price ASC,p.id ASC

minimum=100
firstResult=0
maxResults=20
tenant=1
```

A different query:

```text
minimum=200
```

is normally **a different cache key**. Page 2:

```text
firstResult=20
maxResults=20
```

is also normally a different key.

### 12.3. Parameter Values Must Distinguish Keys

If a query cache failed to distinguish `minimum=100` from `minimum=200`, it would return wrong data. The provider builds keys incorporating query parameters, filters, pagination, tenant context, and result-affecting factors.

### 12.4. Many Keys Do Not Mean Effective Caching

If each request supplies a random keyword/price/date range, query key repetition can be near zero. The query cache stores lots of entries yet rarely hits.

That is one reason **query result caching requires workload evaluation**, not enabling for every search.

---

## 13. Path of `find` When L2 Cache Is Warm

An example:

```text
EM1.find(Product#42)
  L1 miss
  L2 miss
  SELECT Product#42
  managed Product instance in EM1
  put L2 per cache policy/lifecycle

EM1.close()

EM2.find(Product#42)
  L1 miss
  L2 hit
  new managed Product instance in EM2
  SELECT Product#42 may be avoided
```

### 13.1. Must Use a Fresh EM to Distinguish L1/L2

Never use two `find` calls in the same EM to claim an "L2 hit."

### 13.2. When Is L2 Not Used?

Several reasons:

- Entity not eligible under `SharedCacheMode`/`@Cacheable`.
- Provider cache not enabled/configured properly.
- Region miss, expired, or evicted.
- Cache retrieve mode BYPASS.
- Data not stored per policy.
- Provider handles special mappings/versions/tenant contexts differently.
- Entity state or loading path is ineligible for caching.

### 13.3. L2 Does Not Guarantee the Whole Association Graph Is Cached

Product#42 has a LAZY Category. Caching Product#42 does not necessarily cache Category#7 or related collections. Accessing `product.getCategory().getName()` may need a separate load.

---

## 14. Path of JPQL When Only L2 Is Enabled

Suppose:

```jpql
SELECT p
FROM Product p
WHERE p.active = true
ORDER BY p.price ASC, p.id ASC
```

With L2 only:

```text
JPQL execution
    |
    v
SQL to identify rows matching WHERE and ORDER BY
    |
    v
Materialize Product entities
    |
    +-- can reuse L1 managed entities
    |
    +-- can utilize L2 cached states per provider
    |
    +-- can load entity state from SQL/DB
```

**L2 does not store results for arbitrary predicates.** Hence seeing queries run SQL repeatedly is normal even when L2 entity caching is active.

### 14.1. Why Can't the Provider Simply Scan L2 to Return the List?

L2 usually does not hold **all** Products, possibly only Products loaded previously. There is no guarantee cached data forms the complete set needed to evaluate `WHERE active=true` and sort order. The database determines the result set per query semantics, unless a query result cache or another provider-validated mechanism exists.

### 14.2. Having Cached Entities Does Not Mean SQL SELECT = 0

For example, a test has 100 Products in L2 yet a JPQL query still runs SELECT to find 20 IDs in order. That is not necessarily a cache bug.

---

## 15. Path of JPQL on a Query Result Cache Hit

A query result cache (e.g., Hibernate) may store:

```text
Query key: active=true, category=BOOK, sort=price, page=0
Cached result: [Product#12, Product#19, Product#42]
```

Next run:

```text
Query request
      |
      v
QUERY RESULT CACHE HIT
      |
      +-- Product#12: L1/L2 hit
      +-- Product#19: L1/L2 miss -> may SQL load
      +-- Product#42: L1/L2 hit
      |
      v
List<Product>
```

### 15.1. Query Cache Hit Does Not Automatically Mean 0 SQL

If the cached query result holds IDs and L2 lacks corresponding entity state, the provider may need SQL to fetch entities. This is especially crucial when query caching is enabled yet entity caching is off or entries were evicted.

### 15.2. Scalar/DTO Queries May Store Differently

A query:

```jpql
SELECT p.id, p.name, p.price
FROM Product p
WHERE p.active = true
```

may be cached as scalar tuples/row values depending on provider/version, without instantiating managed entities like `SELECT p`. **Do not assert** that every Hibernate version's query cache stores only IDs; exact storage format is an implementation detail.

### 15.3. Query Cache Hits Can Still Trigger Lazy SELECTs

Even if the query returns Products fast, code like:

```java
for (Product p : products) {
    System.out.println(p.getCategory().getName());
}
```

can trigger SELECTs loading Category if unloaded. Query result cache does not cure association N+1 automatically.

---

## 16. Standard JPA Defines No Universal Query Result Cache API

Key teaching points:

- `@Cacheable` in `jakarta.persistence`: marks an entity for **shared cache**.
- `EntityManagerFactory.getCache()`: API for **entity cache** operations.
- `SharedCacheMode`/retrieve/store modes: govern **shared cache behavior**.
- Query result caching configures hints/stats/region eviction **depending on provider**.

There is no standard JPA annotation equivalent to:

```java
// Illustrative idea, NOT a standard JPA annotation:
@CacheThisJpaQueryResult
```

applicable across all providers to create a portable query result cache.

### 16.1. Hibernate ORM Has a Query Cache Extension

Hibernate example:

```java
TypedQuery<Product> query = em.createQuery(
    """
    SELECT p
    FROM Product p
    WHERE p.active = true
      AND p.category.code = :code
    ORDER BY p.price ASC, p.id ASC
    """,
    Product.class);

query.setParameter("code", "BOOK");

// Hibernate-specific (not portable Jakarta Persistence).
query.setHint("org.hibernate.cacheable", true);
```

In Hibernate, version-appropriate API/provider constants can avoid depending directly on hint strings. Other providers may ignore or reject this hint.

### 16.2. Should Every Query Be Cacheable?

No. Query caching is normally enabled **selectively** for queries repeated with identical parameters, low-churn data, and high enough query cost that gains exceed invalidation/cache storage overhead.

---

## 17. Hibernate: Configuring L2 and Query Cache

Common Hibernate properties:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.use_query_cache=true
hibernate.generate_statistics=true
```

These are **Hibernate properties**, not standard Jakarta Persistence properties.

### 17.1. Enabling Properties Alone Does Not Build a Complete Cache Backend

To genuinely use L2 and query cache, Hibernate needs a configured **region factory/cache provider**, such as JCache integration via the right module and compatible JCache implementation.

Configuration concept:

```properties
hibernate.cache.region.factory_class=jcache
```

Region factory values, dependencies, JCache provider URIs, cache definitions, and setup vary by Hibernate/Cache provider version. Never copy a config from a Hibernate 5 article into Hibernate 6/7 without checking compatibility.

### 17.2. A Typical Setup Includes

1. Choosing Hibernate ORM version.
2. Adding a compatible cache integration module (e.g., `hibernate-jcache` for JCache).
3. Adding a supported cache provider implementation.
4. Configuring region factory/backend.
5. Defining `SharedCacheMode`/entity eligibility.
6. Setting suitable concurrency/cache policies.
7. Enabling query cache only when needed.
8. Marking cacheable queries accurately.
9. Configuring eviction/TTL/sizing for regions.
10. Enabling statistics when measuring and disabling/minimizing overhead if production policy requires.

### 17.3. Do Not Treat Example Properties as Cross-Version Compatibility Guarantees

Exact names/support, region layouts, and caching behaviors changed across Hibernate generations. Cross-check against your project's actual dependencies. This lesson focuses on **distinguishing mechanisms**, not replacing version-specific documentation.

---

## 18. Marking Entities with @Cacheable and Hibernate @Cache

In a Hibernate project using shared cache, an entity can be declared as:

```java
import jakarta.persistence.Cacheable;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE,
       region = "catalog.products")
public class Product {
    // ...
}
```

### 18.1. Two Different Annotations

- `jakarta.persistence.Cacheable`: portable entity cache eligibility.
- `org.hibernate.annotations.Cache`: selects concurrency strategy and region via Hibernate extension.

Do not confuse them with:

```java
org.springframework.cache.annotation.Cacheable
```

from Spring Cache, used for **method-level caching**.

### 18.2. Concurrency Strategy Dictates Trade-Offs

Hibernate offers cache concurrency strategies like `READ_ONLY`, `READ_WRITE`, `NONSTRICT_READ_WRITE`, `TRANSACTIONAL` (exact support depends on provider/backend and version).

| Strategy (Hibernate) | General Idea | Notes |
|---|---|---|
| `READ_ONLY` | Nearly immutable data | Unsuitable for frequently updated entities |
| `READ_WRITE` | Targets reads/writes with specific cache synchronization | Has overhead and specific semantics; not absolute DB isolation |
| `NONSTRICT_READ_WRITE` | Allows looser consistency | Accepts a stale window by design |
| `TRANSACTIONAL` | Coordinates cache with compatible transactions | Backend/infrastructure must support it |

Do not pick a strategy just because its name sounds "safe." Verify data freshness requirements and cache topology.

### 18.3. Does @Version Solve All Cache Issues?

`@Version` supports optimistic concurrency in the ORM. It does not automatically notify external writers or all cache nodes if data changes via SQL outside the provider's invalidation mechanism.

---

## 19. Hibernate Query Cache via Unwrap

Besides hints, you can use the Hibernate API:

```java
TypedQuery<Product> jpaQuery = em.createQuery(
    """
    SELECT p
    FROM Product p
    WHERE p.active = true
    ORDER BY p.price ASC, p.id ASC
    """,
    Product.class);

org.hibernate.query.Query<Product> hibernateQuery =
    jpaQuery.unwrap(org.hibernate.query.Query.class);

hibernateQuery.setCacheable(true);
hibernateQuery.setCacheRegion("catalog.activeProducts");

List<Product> products = hibernateQuery.getResultList();
```

This snippet illustrates the idea; generic unwrap may trigger unchecked warnings depending on Java/compiler, and exact API details must be checked against your Hibernate version. Importantly, `setCacheable(true)` and `setCacheRegion(...)` belong to **Hibernate**, not the `jakarta.persistence.TypedQuery` contract.

### 19.1. Query Cache Region Is Not Entity Cache Region

`catalog.activeProducts` can store **query result entries**. `catalog.products` can store entity states. Similar or distinct region names do not give the two cache types identical keys/values or invalidation APIs.

### 19.2. Same Query with Different Parameters Is a Different Key

```java
query.setParameter("minPrice", new BigDecimal("100"));
```

and:

```java
query.setParameter("minPrice", new BigDecimal("200"));
```

are typically two distinct query cache entries. Do not expect a query cache hit just because "they share the same JPQL text."

---

## 20. Pagination and Query Cache

Suppose:

```jpql
SELECT p
FROM Product p
WHERE p.active = true
ORDER BY p.price ASC, p.id ASC
```

API calls:

```java
query.setFirstResult(0);
query.setMaxResults(20);
```

Next page:

```java
query.setFirstResult(20);
query.setMaxResults(20);
```

The two results are **different slices** of the dataset and normally require separate cache keys.

### 20.1. Query Caches Easily Develop Huge Key Cardinality

A search having:

- 10,000 distinct keywords.
- 50 price ranges.
- Multiple sort orders.
- Hundreds of offsets.
- Tenant/user filters.
- Frequent data state changes.

generates huge combinations of query keys. Cache hit rates stay low while memory/cache churn stays high.

### 20.2. Use Query Caching for Popular First Pages

A potentially sensible use case:

```text
Top 20 best-selling products in category BOOK
Sorted by a ranking updated every 10 minutes
Many users request the exact same page
```

When consistency allows and keys repeat often, query caching or application response caching can add value.

### 20.3. Deep Pages and Per-User Filters

Rarely opened deep pages, varying query params, and constantly changing data generally fit poorly with query caching. Optimize queries/indexes first and consider keyset pagination.

---

## 21. Invalidation: The Hardest Part of Query Result Caching

Suppose the query cache stores:

```text
SELECT p WHERE active=true AND category='BOOK'
Result IDs: [12,19,42]
```

Another transaction inserts a new active Product#99 in BOOK:

```text
Database now should return [12,19,42,99].
```

If the query cache is unaware of the `products` change, it keeps returning the old result.

### 21.1. Entity Cache Invalidation Alone Is Insufficient

Even when Product#99 gets a fresh L2 entry, the old query result cache still lacks ID 99. That is why both caches must coordinate:

- Entity cache provides state for an ID.
- Query cache must know when ID/tuple sets may no longer be valid.

### 21.2. Changing Entity Price Can Also Change Sort Order

If Product#42 drops price from 200 to 50, `ORDER BY price ASC` must reorder results. Updating Product#42 in the entity cache does not auto-fix **the ID order** inside a cached query result entry.

### 21.3. DELETE and Deactivation

If Product#19 is deleted or `active=false`, the old query result must not keep returning it as a valid member once consistency policy requires fresh results.

### 21.4. COUNT Queries Also Undergo Invalidation

If the query cache holds:

```jpql
SELECT COUNT(p)
FROM Product p
WHERE p.active = true
```

then INSERT/DELETE/toggling `active` can make the count stale. Caching aggregate results is no safer than entity queries; proper invalidation is required.

---

## 22. Hibernate Invalidation and Query Spaces

In Hibernate ORM, query caching typically coordinates with **tables/query spaces** that a query depends on plus a mechanism updating modification timestamps. The provider uses metadata to decide whether cached query results remain usable after writes it knows about.

Conceptually:

```text
Cached query Q:
  depends on tables: products, categories

Transaction modifies products:
  product inserted/updated/deleted

Provider knows Q depends on products:
  Q result may be invalidated/revalidated

Next Q execution:
  cache miss / recompute / put new result
```

### 22.1. "Update Timestamps Region" Is an Implementation Concern

Hibernate's query cache manages timestamps/update metadata for query spaces. Region names/storage/strategies change across Hibernate versions. Therefore:

- Do not hardcode internal region names from old tutorials.
- Do not evict/disable the timestamps region arbitrarily.
- Overly short TTLs/eviction on invalidation metadata can risk incorrect reuse depending on cache strategy.
- Read docs and statistics for your exact Hibernate version.

### 22.2. Invalidation Can Be Coarse-Grained

A query filtering category BOOK can still be invalidated when a Product in another category updates, because the provider tracks at the table/query-space level rather than evaluating every row-by-row predicate.

Hence, frequently updated tables can cause constant query cache misses even if query keys repeat heavily.

### 22.3. No Promise to "Invalidate Only the Exact Affected Queries"

Providers trade off correctness against dependency-tracking overhead. Invalidation mechanisms can be broader than the exact rows changed.

---

## 23. How Write Paths Affect Invalidation

| Data Mutation Path | What to Evaluate |
|---|---|
| `em.persist`/dirty checking/`remove` and commit | Provider usually has L2/query invalidation sync |
| JPQL bulk `UPDATE`/`DELETE` | Bypasses per-entity managed lifecycle; provider may invalidate affected regions/query spaces—verify |
| Native SQL executed via provider | Provider may not infer all affected query spaces; needs test/synchronization/eviction |
| Direct JDBC, migrations, or scripts | ORM does not know all changes automatically |
| Triggers/stored procedures | Side effects may hit extra tables beyond the invoked SQL |
| External services writing to database | Must design coherence/invalidation |
| Direct DB admin updates | No guarantee ORM caches receive signals |
| Replica lag | Caches and queries may view different data states |

### 23.1. Bulk Update Does Not Mean Updating Managed Entities

Example:

```java
int changed = em.createQuery(
    """
    UPDATE Product p
    SET p.active = false
    WHERE p.price < :threshold
    """)
    .setParameter("threshold", new BigDecimal("10.00"))
    .executeUpdate();
```

A bulk update modifies the DB yet **does not immediately sync state of already-managed Product instances** in the persistence context. Regardless of the provider's L2/query cache invalidation, L1 can hold stale state. After bulk DML, design appropriate `clear`/refresh/transaction boundaries.

### 23.2. Native Updates and Dependent Tables

If a stored procedure modifies both `products` and `categories`, the provider may not know all side effects. Query result caches depending on both tables may need eviction via provider APIs or a dedicated invalidation workflow.

### 23.3. Never Treat TTL as a Replacement for Invalidation Correctness

A 60-second TTL only bounds one type of stale window; if business rules require accurate data right after commit, "accurate within a minute" fails. Conversely, if the SLA accepts 30 seconds of staleness, a matching TTL/invalidation cache policy may fit. **Write down the freshness contract explicitly.**

---

## 24. Evicting Entity Cache Does Not Implicitly Clear Query Cache

Example:

```java
emf.getCache().evict(Product.class, 42L);
```

This operation targets **entity entry Product#42** in the shared cache. If the query cache holds result IDs containing 42, do not assume it was also evicted merely because the entity entry was evicted.

### 24.1. Consequence

The query cache can still hit and return ID 42, forcing the provider to load Product#42 from the DB because its entity state was evicted. That differs from query cache invalidation.

### 24.2. Evicting Query Cache Requires Provider APIs

In Hibernate, `SessionFactory` provides cache region APIs, e.g., methods with the intent:

```java
org.hibernate.SessionFactory sessionFactory =
    emf.unwrap(org.hibernate.SessionFactory.class);

// Hibernate-specific; exact API depends on version.
sessionFactory.getCache().evictQueryRegions();
```

This illustrates the ability to evict query regions. In production, usually evict **specific regions** if supported by version/API, avoiding wiping unrelated query caches.

### 24.3. Query Cache Eviction Does Not Auto-Evict Entity L2

Conversely, clearing query cache results does not wipe Product states from L2. The next query may run SQL to locate IDs, yet the provider can still reuse entity cache entries during materialization.

### 24.4. Do Not Use evictAll() as a General Data-Fix Button

`Cache.evictAll()` can chill many cache entries, spiking database load. Before calling it, determine which cache is genuinely stale and which invalidation path is missing.

---

## 25. Entity Cache vs. Collection Cache

An entity with a collection association:

```java
@OneToMany(mappedBy = "category", fetch = FetchType.LAZY)
private List<Product> products;
```

Even when Category is L2-cached, **the list of Product IDs in `category.products` is not implicitly cached** under the same policy.

### 25.1. Collection Cache Is a Distinct Data Region

Hibernate can cache collection associations via separate configuration, e.g.:

```java
@OneToMany(mappedBy = "category", fetch = FetchType.LAZY)
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.categoryProducts"
)
private List<Product> products;
```

This config is provider-specific; it requires matching Category–Product mappings and Hibernate imports. It **is not the query result cache**.

### 25.2. Three Different Things

```text
Entity cache:
  Category#7 -> state(name="Books", ...)

Collection cache:
  Category#7.products -> [Product#12,#19,#42] (conceptual)

Query result cache:
  SELECT p WHERE category='BOOK' AND active=true
    -> [#12,#42] (conceptual)
```

Collection cache returns membership of a specific association, whereas query result cache represents results of an arbitrary query/filter.

### 25.3. N+1 Can Still Occur

If loading 100 Categories and calling `category.getProducts()` on each, a query cache on another JPQL query does not mean collections are loaded. Collection caching, batch fetching, or a separate fetch plan may be needed. Do not try to cure N+1 by turning on query caching on unrelated queries.

---

## 26. L1, L2, and Query Cache Across Transaction Lifecycles

### 26.1. Inside a Managed EntityManager

```java
Product product = em.find(Product.class, 42L);
product.changePrice(new BigDecimal("120.00"), Instant.now());
```

`product.getPrice()` reflects the Java edit right away, even before `flush()/commit()`. Shared query caches/L2 are not meant to publish this pending price as a committed value to other transactions.

### 26.2. Flush and Transaction Consistency

Before a JPQL query, the provider may auto-flush pending changes under `FlushModeType.AUTO` when needed so query results make sense within the transaction. Query caching must respect transaction-local changes and database modifications per provider semantics; **never rely on cached query results to read unflushed changes arbitrarily**.

### 26.3. Commit/Rollback

Entity cache write-through/updates/invalidations usually coordinate with transaction lifecycles per provider strategy. After rollback, the shared cache must not be treated as holding committed state for aborted changes.

### 26.4. Transaction Read-Your-Writes

If the application requires a query within the same transaction to reflect local edits, understand flush modes and provider execution semantics. Never default to blaming "stale query result cache" for every discrepancy; check pending edits, flushes, isolation, filters, and L1 state first.

---

## 27. Stale Data Can Come from L1, Not L2

Scenario:

```java
EntityManager em = emf.createEntityManager();

Product product = em.find(Product.class, 42L);

// Another transaction updates Product#42's price and commits.

Product again = em.find(Product.class, 42L);
```

`again` is usually the same L1 managed instance without auto-refreshing the new price. Even if L2 was invalidated, the current persistence context still holds the old state.

### 27.1. How to Diagnose

Use:

```java
em.refresh(product);
```

or close the old EM and open a fresh EM to observe state per DB transaction visibility. Never merely call `emf.getCache().evict(Product.class,42L)` expecting L1 to update.

### 27.2. em.clear vs. Cache.evict

| Operation | Primary Effect |
|---|---|
| `em.clear()` | Detaches all managed entities in **that EM** |
| `em.detach(product)` | Detaches one entity instance in that EM |
| `em.refresh(product)` | Reloads managed entity state from DB per current semantics |
| `emf.getCache().evict(Product.class,42L)` | Evicts shared cache state for entity identity |
| Provider query cache eviction | Evicts cached query result entries/regions |

If `em.clear()` runs while unflushed pending changes exist, unsynchronized edits can be lost. Resolve transaction/unit-of-work state before clearing.

### 27.3. Does Refresh Guarantee Reading Latest Committed Under All Isolation Levels?

No. Database isolation/snapshots and routing govern visible data. Even when the provider requests a DB refresh, a transaction on an old snapshot follows its own visibility rules.

---

## 28. Distinguishing Spring Cache @Cacheable and JPA @Cacheable

One source file may import:

```java
import jakarta.persistence.Cacheable;
```

stating the entity is eligible for JPA shared caching.

In a Spring service:

```java
import org.springframework.cache.annotation.Cacheable;

@Service
public class CatalogService {

    @Cacheable(cacheNames = "catalogList",
               key = "#categoryCode")
    public List<ProductCard> listCategory(String categoryCode) {
        // Repository query...
        return repository.findCardsByCategory(categoryCode);
    }
}
```

This is **Spring method caching**, caching **method return values** by `categoryCode` (and configured key logic).

### 28.1. Spring Method Cache Does Not Understand Hibernate Query Spaces

If a new Product is added, Spring Cache does not know `catalogList` must invalidate simply because JPA committed an insert. The application needs `@CacheEvict`, event/invalidation workflows, or an appropriate TTL.

### 28.2. JPA Entity Cache Does Not Cache Method Responses

Having Product#42 in L2 does not mean Spring `listCategory("BOOK")` has a method-result cache entry. The two mechanisms have different keys and lifecycles.

### 28.3. Spring @Cacheable Is Not Automatically Safe for Correctness

If a method depends on user/tenant, keying only on `#categoryCode` can hand one tenant another tenant's data if tenants have different catalogs and share the cache. Keys must include partitions/filters/security context or use separate regions, and never replace authorization checks with "returning cached data."

### 28.4. @CacheEvict Differs from JPA Cache.evict

`org.springframework.cache.annotation.CacheEvict` invalidates Spring cache entries. `EntityManagerFactory.getCache().evict` targets the JPA shared cache. They do not substitute for one another.

---

## 29. Database Buffer Cache and Database Result Cache Differ from ORM Caches

Databases typically cache:

- Data pages/index pages in buffer pools.
- Parsed/planned SQL statements.
- Server-side result caching in some DBMSs.
- Materialized views/indexes.

If running the same JPQL twice makes the second run faster, it may be a **warm DB buffer cache** even when JPA uses no query result cache.

### 29.1. Distinguish via Metrics

If the second run still sends a SELECT to the DB yet finishes faster, causes can include:

- DB buffer cache.
- Prepared-statement/plan reuse.
- Warm disk/OS cache.
- JVM JIT.
- Warm connection pool.

To prove a Hibernate query result cache hit, check **query cache hit metrics** and SQL logging, not timing alone.

### 29.2. Plan Cache Does Not Skip SQL

A plan cache hit cuts parse/planning overhead; it does not serve SELECT rows out of Hibernate RAM.

### 29.3. DB-Side Query/Result Caches Have Separate Invalidation

If a database engine uses server-side result caching, queries may skip disk reads, yet that is a DB mechanism, not JPA query cache. Know where the cache sits and who handles invalidation.

---

## 30. Performance: When to Use L2 Entity Cache?

L2 fits when:

- Entities are read by ID frequently across EntityManagers.
- Entities change rarely compared to read volume.
- Object state is relatively small/stable.
- Shared cache backend and invalidation strategy satisfy freshness requirements.
- Access distribution gives a good hit rate.
- DB read/serialization savings outweigh cache overhead.

Example:

```text
Category#7 ("BOOK")
Country#VN ("Vietnam")
TaxRule#42 (rarely changes)
StaticLookup#13
```

### 30.1. Not Every Entity Makes Sense to Cache

A constantly updated `Order` or an entity with huge fields can cause churn and coherence overhead. Caching too many entities also raises heap/distributed cache memory and eviction pressure.

### 30.2. L2 Cache Does Not Replace Indexes

If a query searches Products by price/category without proper indexes, L2 will not fix the SQL scan. Entity caching shines when accessing known identity keys.

### 30.3. Caching by ID and Multi-Tenancy

If the same ID exists across multiple tenant contexts (database-per-tenant/schema-per-tenant/discriminator), cache keys/coherence must partition properly. Use supported provider multi-tenancy features and test cross-tenant isolation.

---

## 31. Performance: When to Use Query Result Cache?

Query result caching can help when:

- Identical query text and bind values repeat often.
- Results are relatively small.
- Underlying tables update infrequently.
- The query is expensive relative to cache lookup/invalidation cost.
- Hit rate stays high after warm-up.
- Freshness SLA permits the provider's strategy.
- Entity states in L2 or scalar results avoid secondary SQL.

Example:

```text
Top categories by visits, updated a few times per hour.
Constant filters: active=true, featured=true.
First page of popular categories.
Configured status lists that rarely change.
```

### 31.1. When Query Cache Backfires

- Free-text search with unique keywords per request.
- Dynamic filters with vast parameter combinations.
- Diverse deep OFFSET/pages.
- Tables updated constantly, invalidating caches nonstop.
- Huge query results consuming high memory per entry.
- Constantly changing rankings/ordering.
- Sparse access patterns where keys rarely repeat.

### 31.2. Query Cache Adds Overhead on Misses

Every cacheable query pays lookup, put, dependency management, and memory overhead. If almost every request misses or gets invalidated before reuse, performance can be worse than uncached.

### 31.3. Cache Fewer, Right Queries

A sound strategy selects a handful of queries with **high key-repetition frequency** and benchmarks each query region rather than enabling cacheable on every repository method.

---

## 32. Two Kinds of "Stale" to Distinguish

### 32.1. Stale Entity State

```text
Product#42 in L2:
  price = 100

Database:
  Product#42 price = 120
```

If the provider fails to invalidate/update L2 after changes, `find(Product#42)` in a fresh context can return old state.

### 32.2. Stale Query Result Membership/Order

```text
Cached result:
  SELECT p WHERE price < 110 ORDER BY price
  => [#42,#51]

Database after updating #42 price=120:
  should be => [#51]
```

Even when Product#42's L2 state is 120, cached **membership** still keeps ID 42 if query result invalidation did not happen. That is a different failure.

### 32.3. Both Can Go Stale Together

Both entity price and query ID sets can be wrong simultaneously. Evicting Product#42 from L2 alone can fix stale entity state on reload, yet does not necessarily fix stale query membership.

---

## 33. Cache Correctness When Updated by External Writers

Suppose Application A uses Hibernate with L2/query caches. Application B uses JDBC directly to update `products`.

```text
App A:
  cached Product#42 price=100
  cached query [#42,#51]

App B:
  JDBC UPDATE products SET price=120 WHERE id=42
  COMMIT

App A:
  receives no invalidation from App B's ORM
```

Stale caches occur without a shared coherence mechanism.

### 33.1. Mitigation Approaches

- Route writes through the same ORM/cache mechanism that invalidates properly.
- Event-driven invalidation (outbox/CDC/message bus) with proper ordering/retries.
- Short TTL if SLA permits staleness.
- Explicit eviction at known job boundaries.
- Disable caching for data with uncontrolled external writes.
- Read directly from DB with cache bypass/refresh when strong consistency is needed.

### 33.2. Invalidation Events Are Not Inherently Foolproof

Events can drop, lag, duplicate, or reorder. Where correctness matters, build idempotent invalidation, retries, monitoring, and recovery/reconciliation. Simply "having Kafka" does not solve coherency.

### 33.3. Do Not Ignore Message Versioning

If a newer entry is already updated and an older invalidation event arrives late, version/timestamp-based invalidation differs from evict-only events. Evaluate the exact strategy, especially with distributed caches.

---

## 34. Caching in a Multi-Instance Cluster

If each node has a local in-memory L2:

```text
Node A L2: Product#42 price=100
Node B L2: Product#42 price=100
Database: price=100

Node A updates Product#42 to 120, commits.
Node A local cache updated/evicted.
Node B local cache still has price=100 without cluster invalidation.
```

### 34.1. Local Cache Does Not Automatically Become Distributed Cache

A cache backend may support cluster topologies, distributed storage, or invalidation messages, yet it must be configured properly. Enabling L2 per JVM does not guarantee cross-node cache coherence.

### 34.2. Shared Distributed Caches Still Have Consistency Models

Distributed caches involve network latency, partitions, eventual invalidation, and replication/recovery. Verify behavior under concurrent writes and node failures.

### 34.3. Choose Based on Requirements

A static reference table rarely changing may accept local TTLs. A price needing strict consistency may require strong invalidation, bypassing on critical paths, or another authoritative read source.

---

## 35. Cache and Transaction Isolation

L2/query caches are optimizations, not transaction isolation levels.

Situations to grasp:

- `READ COMMITTED` can let different statements see different committed states.
- `REPEATABLE READ` has DBMS-specific snapshot/locking semantics.
- `SERIALIZABLE` does not mean "query cache auto-syncs data."
- Within one persistence context, managed state does not auto-update after concurrent commits.
- Shared cache policies affect how state loads, yet never replace database constraints/locks.

### 35.1. Cache Does Not Prevent Lost Updates

Use `@Version`, optimistic locking, pessimistic locking, atomic SQL updates, or sound transaction design. Never treat having Product in cache as stopping two threads from overwriting prices.

### 35.2. Caching Data Requiring Latest Reads

If business decisions require point-in-time values (e.g., balance, inventory, credit limit), clarify where authoritative data lives and the consistency mechanism. You may need to bypass shared caches or lock/read DB in a transaction, though that alone cannot ensure correctness if update logic lacks synchronization.

### 35.3. Uncommitted Transaction State Must Not Leak via Shared Caches

Provider/cache concurrency strategies coordinate with transactions to avoid exposing pending edits prematurely. Never write custom code populating external shared caches before commit without a clear policy.

---

## 36. Query Cache with COUNT/SUM Aggregations

Example:

```jpql
SELECT COUNT(p)
FROM Product p
WHERE p.active = true
```

or:

```jpql
SELECT AVG(p.price)
FROM Product p
WHERE p.active = true
```

Scalar/aggregate queries can be cached by Hibernate if eligible/configured. However:

- Inserting/deactivating Products changes COUNT.
- Updating prices changes AVG.
- Cached results cannot "just add/subtract delta for one changed row."
- Invalidation can affect broad query spaces.

### 36.1. Counting totalElements for Pages

A `Page<ProductCard>` typically runs a content query and a separate count query. Caching the content query **does not implicitly cache count**; they are two separate queries with distinct keys/results.

### 36.2. Beware Frequently Updated Count Queries

Pending Order counts can change every second. Caching count results often increases stale metadata and invalidation churn. If the UI only needs `hasNext`, `Slice`/`pageSize+1` may fit better.

### 36.3. Do Not Use Cache as an Unmanaged Materialized Aggregate

If heavy reports require periodic refreshes, a materialized view/report table with an explicit refresh policy is often easier to manage than a constantly invalidated query cache. This is a workload-driven architectural choice.

---

## 37. Query Cache and Native SQL

With native SQL:

```java
Query query = em.createNativeQuery(
    """
    SELECT id, name, price
    FROM products
    WHERE active = true
    ORDER BY price, id
    """
);
```

whether the query can be cached and which table dependencies the provider tracks may need explicit config/metadata.

### 37.1. Query Spaces

If the ORM cannot tell which mutated tables relate to a native query, invalidation may be missing or overly broad depending on provider strategy. Some Hibernate APIs allow declaring synchronized query spaces/entities on native queries, with exact APIs varying by version.

### 37.2. Do Not Rely on Query Cache for SQL with Side Effects

Native/stored-procedure SQL can have side effects, triggers, temporary tables, or external functions. Only use query result caching when validity and dependencies are understood/controlled. Never cache queries with side effects or context dependencies omitted from the key.

### 37.3. Session Factors Can Affect Results

Timezones/session variables/row-level security, database settings, collations, or tenant schemas can alter results even when SQL text/parameters look identical. Ensure query cache keys/partitions capture every factor affecting results, or avoid caching such queries.

---

## 38. Query Cache and Sensitive Data

A cached query result can hold IDs/tuples reflecting:

- Tenant boundaries.
- User permissions.
- Sensitive fields.
- Private/archived states.
- Customer-specific pricing.

### 38.1. Never Cache User A's Result and Serve It to User B

If queries use dynamic security filters, providers may include filters/tenant context in keys. Yet if authorization happens outside the query, or Spring method cache keys omit user context, cross-user exposure can occur.

### 38.2. Cache Keys Do Not Replace Authorization

Every request must validate authentication/permissions properly. Never treat "another user's cached cursor/key" as proof the current user may view the data.

### 38.3. PII in Cache Backends

Distributed caches, metrics/logs, dumps, and debug tooling can expose sensitive info. Enforce access control, proper encryption/TTL, and data retention policies.

---

## 39. Observing SQL to Know Which Cache Actually Worked

An experiment should not merely print:

```java
System.out.println("Took 15 ms");
```

because latency depends on DB buffers, JVM, network, CPU scheduling, connection pools, and more.

Collect:

- SQL statement count.
- Query duration.
- L1 context behavior.
- L2 hits/misses/puts.
- Query cache hits/misses/puts.
- Meaningful query keys and cache regions.
- Rows returned and entity loads.
- Cache evictions/expirations.
- Cache size/heap/network.
- Transaction boundaries and DB writes.

### 39.1. Cold vs. Warm Data

```text
Cold:
  Fresh L1
  L2/query cache cold/evicted per test goal
  DB buffer may still be warm

Warm:
  Fresh L1
  L2/query cache populated
  Same query text/params as previous run
```

Specify **"cold" at which layer**. Clearing L2 does not make the DB OS buffer cold.

### 39.2. When Measuring Query Cache, Use Fresh EntityManagers

Running twice in the same EM lets L1 hide entity-load SQL, blurring query cache vs. L2. Use fresh EMs per run for clean interpretation.

---

## 40. Hibernate Statistics: Separate Metrics for L2 and Query Cache

Hibernate provides a statistics API. Depending on version, you can read counters:

```java
org.hibernate.SessionFactory sessionFactory =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics stats =
    sessionFactory.getStatistics();

stats.setStatisticsEnabled(true);

// Prepare separately outside transactions/operations being measured.
stats.clear();

// Execute JPA operations across fresh EntityManagers.
// ...

long l2Hits = stats.getSecondLevelCacheHitCount();
long l2Misses = stats.getSecondLevelCacheMissCount();
long l2Puts = stats.getSecondLevelCachePutCount();

long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();

System.out.println("L2 hits: " + l2Hits);
System.out.println("L2 misses: " + l2Misses);
System.out.println("L2 puts: " + l2Puts);

System.out.println("Query cache hits: " + queryHits);
System.out.println("Query cache misses: " + queryMisses);
System.out.println("Query cache puts: " + queryPuts);
```

This is a **Hibernate-specific API**. Names, calculations, and availability can vary across versions. Do not treat it as a portable Jakarta Persistence API.

### 40.1. Meaning of the Counters

- **L2 hit**: provider found an entity/collection cache entry via the respective mechanism.
- **L2 miss**: cache lookup found no entry.
- **L2 put**: state was placed into L2.
- **Query cache hit**: a cacheable query found a reusable result entry.
- **Query cache miss**: no valid result entry found.
- **Query cache put**: query result was cached.

Do not simply add L2 hits and query hits assuming SQL dropped by that exact sum. One query cache hit can resolve multiple IDs, or trigger extra SQL for missing entities.

### 40.2. Clearing Statistics Does Not Clear Caches

`stats.clear()` typically resets **counters**, not L2 or query cache contents. In cold/warm tests, evict via dedicated cache APIs and open fresh EntityManagers.

### 40.3. Measure After All Related Operations

If DTO mapping touches LAZY associations, those extra SQL statements must fall inside the measurement window. Do not record SQL only around the JPQL call while ignoring serialization.

---

## 41. Experiment A: Separating L1 Hits from L2 Hits

Setup:

1. Enable SQL logging and Hibernate stats if used.
2. Pick L2-eligible Product#42.
3. Evict Product#42's L2 entry using the appropriate API.
4. Open EntityManager A.
5. Call `find` twice inside A.
6. Close A.
7. Open EntityManager B.
8. Call `find` for ID 42 inside B.
9. Record SQL, L2 counters, and object identity.

### 41.1. Results to Interpret

| Operation | What to Observe |
|---|---|
| First `A.find(42)` | DB or cache path per cold setup |
| Second `A.find(42)` | L1 managed identity; typically no new SELECT |
| `B.find(42)` | L2 opportunity; hit if L2 populated and entry intact |
| A/B Java object equality | `==` across two EMs is not an L2 metric |

### 41.2. Retry with Retrieve BYPASS

Use `CacheRetrieveMode.BYPASS` in B to observe L2 lookup/hits and SQL changes. Start with a fresh context; if Product is already managed in B, bypass won't measure what you intend.

---

## 42. Experiment B: L2 Does Not Auto-Cache JPQL Results

Enable L2 only; **query result cache disabled or query not cacheable**.

Query:

```jpql
SELECT p
FROM Product p
WHERE p.active = true
  AND p.category.code = :code
ORDER BY p.price, p.id
```

Run 1:

```java
EntityManager em1 = emf.createEntityManager();
List<Product> first = queryByCategory(em1, "BOOK");
em1.close();
```

Run 2:

```java
EntityManager em2 = emf.createEntityManager();
List<Product> second = queryByCategory(em2, "BOOK");
em2.close();
```

Measure:

- Did JPQL SQL execute on both runs?
- Did L2 hits increase?
- Did entity loads/hydration change?
- Same result IDs, yet same Java instances? (Two separate contexts do not require same instances.)

### 42.1. Interpret Accurately

If Run 2 still runs SELECT to find Products while entity cache records hits, that does not prove entity caching is useless. It demonstrates **query cache and entity cache have distinct responsibilities**.

---

## 43. Experiment C: Query Cache Hits and L2 Hits

Setup:

1. Enable shared entity cache.
2. Enable Hibernate query cache.
3. Pick a JPQL query with fixed parameters.
4. Mark the query cacheable.
5. Use a fresh EntityManager on each run.
6. Run first query to populate.
7. Run second query with **exact same parameters/pagination**.
8. Record SQL + query cache counters + L2 counters.

### 43.1. Expected Scenario When Warm

If cache entries remain valid without invalidating writes, Run 2 can:

- Hit the query cache.
- Skip SQL for identifying the result set.
- Leverage L2 to materialize entity states.
- Still issue SQL for uncached associations or missing entity states.

### 43.2. Scenario: Query Cache Hits Yet Other SQL Still Appears

Evict L2 entity entries while keeping the query cache result (if provider permits without invalidating everything). Re-run the cacheable query:

- Query cache hits can still occur.
- The provider may SELECT needed entity states for cached IDs.

This experiment directly proves the two caches are separate.

### 43.3. Do Not Rely Solely on Execution Time

A faster second run could be DB caching. Require both query cache hit metrics and confirmation via logs that the base query SQL was skipped.

---

## 44. Experiment D: Changing Parameters and Pages

Run the same cacheable JPQL:

```text
Q(category="BOOK", page=0, size=20)
Q(category="BOOK", page=1, size=20)
Q(category="TOY", page=0, size=20)
Q(category="BOOK", page=0, size=20)
```

Record:

- Query cache hits/misses.
- SQL statements.
- Cached result key variations.
- Reuse rate of page 0 versus deeper pages.

### 44.1. Conclusion

Queries sharing identical JPQL text yet differing in parameters/pagination do not share the same cache entry. Only when revisiting a previously executed, still-valid combination can hits occur.

### 44.2. Sort Order Also Changes the Result Set

`ORDER BY price ASC` and `ORDER BY price DESC` need different results. Cache keys must capture query semantics, not just entity class.

---

## 45. Experiment E: INSERT Changes Membership

1. Cache query `WHERE active=true AND category=BOOK`.
2. Confirm query result is warm.
3. In another EntityManager/transaction, `persist` a new active BOOK Product.
4. Commit.
5. Open a fresh EntityManager.
6. Run the same cacheable query.
7. Verify whether the new Product appears.
8. Measure query cache misses/invalidation.
9. Check SQL and L2 state of the new Product.
10. Document coherence on your actual stack.

### 45.1. Key Point

Looking only at whether the new Product entered L2 without checking query membership does not prove the query cache invalidated properly.

### 45.2. Transaction Timing

Never run the verification query before the INSERT commits expecting another transaction to see the new Product. Note transaction isolation and cache invalidation boundaries explicitly.

---

## 46. Experiment F: UPDATE Changes Order and Filter Membership

1. Cache query `WHERE active=true AND price < 200 ORDER BY price ASC,id ASC`.
2. Pick Product#42 currently in the results.
3. In another transaction, change #42's price from 100 to 250.
4. Commit.
5. Re-run the query in a fresh EM.
6. Verify Product#42 no longer matches.
7. Measure query cache invalidation and L2 update/eviction.
8. Try changing price from 100 to 150 (still matching) to test **sort order** changes.
9. Record SQL/IDs/prices.
10. Distinguish stale entity state from stale result membership/ordering.

### 46.1. Two Dimensions of Change

- Product **leaves the result set**: membership invalidation must occur.
- Product **stays in the set yet changes order**: cached ordering must be re-evaluated.
- Product **changes a field unrelated to the query**: provider may still invalidate due to coarse-grained query-space tracking.

---

## 47. Experiment G: DELETE and Eviction

1. Cache a query including Product#42.
2. Call `emf.getCache().evict(Product.class,42L)`.
3. Re-run the cacheable query, observing query cache hits and entity loads.
4. Then delete Product#42 via JPA in a transaction.
5. Commit.
6. Re-run the query in a fresh EM.
7. Verify #42 no longer appears.
8. Distinguish **entity eviction** from **query invalidation caused by DELETE**.

### 47.1. Avoid Misunderstanding

Evicting an entity from L2 does not equal deleting the database row. Query results still contain that entity's ID while it exists and satisfies the predicate.

---

## 48. Experiment H: Bulk JPQL and Persistence Context

1. Open EM A and load Product#42 as managed.
2. Use bulk JPQL to update Product#42 in an appropriate transaction.
3. Observe managed Product#42's state in A.
4. `clear()` or use a fresh EM to read DB state.
5. Measure L2/query cache behavior.
6. Ensure cacheable queries match DB state after commit.
7. Try a native SQL update on the test DB.
8. Record whether the provider auto-invalidates on that native path.
9. Use explicit eviction/synchronization per provider API when needed.

### 48.1. Two Bugs That Often Co-Occur

- Stale L1 because bulk DML bypasses managed entities.
- Stale L2/query cache if the provider misses external modifications.

Fixing one layer does not automatically fix the other.

---

## 49. Experiment I: Spring @Cacheable vs. Hibernate Query Cache

Create a Spring service:

```java
@org.springframework.cache.annotation.Cacheable(
    cacheNames = "productCards",
    key = "#categoryCode"
)
public List<ProductCard> list(String categoryCode) {
    return repository.findCards(categoryCode);
}
```

Test:

1. Call `list("BOOK")` twice through the Spring proxy.
2. Observe whether the repository/JPA method runs the second time.
3. Compare against a Hibernate cacheable JPQL query.
4. Update Product and commit.
5. Without evicting Spring cache, observe the method cache can return stale results.
6. Add a proper invalidation policy.
7. Audit cache keys if requests carry tenant/user-specific filters.
8. Explain why Spring `@Cacheable` has no automatic JPA query-space invalidation.

### 49.1. Spring Proxies and Self-Invocation

In standard proxy-based Spring caching, a method in the same bean calling its own `@Cacheable` method directly bypasses the proxy, skipping the cache interceptor. That is a Spring method-interception issue, not proof JPA query caching failed.

---

## 50. Experiment J: Collection Caching and N+1

1. Create 50 Categories, each with 20 Products.
2. Load Categories via JPQL.
3. Access Products for each Category.
4. Record SQL collection loads.
5. Enable L2 for Category entities.
6. Retry with a fresh EM.
7. Check whether N+1 was resolved.
8. Configure collection caching or batch fetching per provider if suitable.
9. Compare JOIN FETCH, DTO projection, and collection cache.
10. Record Product object footprint and SQL rows.

### 50.1. Do Not Mask a Bad Query Plan with Cache

A query fetching 1,000,000 rows and paginating in memory remains very heavy even if L2/query cache hits on some runs. Fix cardinality/fetch plans before leaning on caches.

---

## 51. EntityGraph, JOIN FETCH, and Cache

A query with an Entity Graph:

```java
EntityGraph<Product> graph =
    em.createEntityGraph(Product.class);

graph.addAttributeNodes("category");

TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.active = true",
    Product.class);

query.setHint(
    "jakarta.persistence.loadgraph",
    graph
);
```

### 51.1. Fetch Plan Is Not Cache Policy

`fetchgraph/loadgraph` states which attributes to load for the use case. It does not auto-enable L2 entity caching or query result caching.

### 51.2. Query Cache and Fetch Plan Must Be Understood Together

If a query cache hits yet the graph requires an uncached Category, the provider still must honor fetch semantics, potentially needing extra SQL. Do not infer "query cache hit means the whole graph is satisfied."

### 51.3. Static EAGER Does Not Turn Query Cache into an Entity Graph Cache

An EAGER association must be loaded per mapping/query semantics; it may be fetched via JOIN/secondary SELECT. Query cache entries do not implicitly store the entire deep object graph.

---

## 52. Multi-Tenant Caching: Identity and Query Context

A multi-tenant app may have Product ID=42 in tenant A and tenant B with different prices.

### 52.1. L2 Entity Identity Must Be Tenant-Aware

Cache identity cannot simply be `Product.class + 42` if the same key means different things across tenants in that topology. Provider multi-tenancy integration must define partition/tenant keys and cache region semantics.

### 52.2. Query Cache Keys Must Be Tenant-Aware

`SELECT p FROM Product p WHERE p.active=true` looks identical in text yet may execute in different schemas/tenants. Cached results must be partitioned/synchronized per tenant.

### 52.3. Never Replace Security Enforcement with Cache Config

Continue enforcing authorization and mandatory filters at the data access layer. Query caching is not responsible for deciding who may view which row.

---

## 53. Reading Cache Statistics Properly

Suppose:

```text
L2 entity cache:
  hits   = 950
  misses = 50

Query result cache:
  hits   = 5
  misses = 995
```

Interpretation:

- Many entity lookups benefit from L2.
- Query result cache hit rate is very low.
- Enabling query caching may not pay off even though entity caching helps.

### 53.1. How Is Hit Rate Calculated?

```text
hit rate = hits / (hits + misses)
```

when the denominator is nonzero. Yet this number must be weighed alongside query cost, result size, invalidation, and measurement scope.

### 53.2. High Hit Rate Does Not Guarantee High Performance

If a cached query returns 50,000 entity IDs and the provider must load many entity states missing from L2, a cache hit may still fail to reduce latency.

### 53.3. Low Hit Rate Does Not Mean Cache Is Always Useless

A few very expensive queries that repeat occasionally might still benefit in a specific workload, though effort/cache memory and eviction overhead must be measured.

### 53.4. Observe by Cache Region and Query

Global counters can hide one effective query behind 99 other queries causing churn. When per-region/query APIs exist, measure by query group and endpoint.

---

## 54. Measuring Caches in Controlled Integration Tests

A workflow:

1. Run the target database (or compatible test DB if testing logic only).
2. Prepare fixed data and commit.
3. Enable appropriate provider metrics/logging.
4. Reset statistics.
5. Evict **the exact cache types** needed to establish cold state.
6. Use a fresh EM to execute query run 1.
7. Close EM.
8. Use a fresh EM to re-run the query with identical params.
9. Record SQL/metrics.
10. Execute a write transaction and commit.
11. Use a fresh EM to query again.
12. Compare expected data and cache invalidation.

### 54.1. Do Not Label Everything "Cold"

- Cold L1: open a fresh EM.
- Cold L2: evict appropriate entity regions/entries.
- Cold query cache: evict query result regions/entries via provider API.
- Cold DB buffer: a DB-level concern, not done by `stats.clear()`.
- Cold plan cache: also separate.

### 54.2. Results Need Both Correctness and Performance

A query cache test hitting cache yet returning stale data **fails correctness**, however fast. A strictly accurate cache incurring more overhead than benefit needs performance tuning.

---

## 55. What Should a Cache Report Record?

```text
TEST CASE:
  product list by category

ENVIRONMENT:
  JPA provider/version:
  DBMS/version:
  Cache backend/version:
  L2 enabled:
  Query cache enabled:
  Entity cache strategy:
  Query cache region:
  Cache TTL/size:
  Transactions/isolation:

QUERY:
  JPQL:
  Parameters:
  Pagination:
  Sort:
  Tenant/security filters:

COLD RUN:
  SQL statements:
  L2 hit/miss/put:
  Query hit/miss/put:
  Latency:
  Result IDs:

WARM RUN:
  SQL statements:
  L2 hit/miss/put:
  Query hit/miss/put:
  Latency:
  Result IDs:

WRITE INVALIDATION:
  Persist/update/remove:
  Commit time:
  SQL:
  Result after commit:
  Cache metrics:

CONCLUSION:
  Which cache was effective?
  Is result correct?
  What freshness guarantee holds?
  What is the memory and invalidation cost?
  What changes are needed?
```

---

## 56. Common Misconceptions

### 56.1. "With L2, JPQL No Longer Executes SQL"

Wrong. L2 caches entity states by ID; it does not implicitly cache ID/row sets of arbitrary queries.

### 56.2. "A Query Cache Hit Guarantees Zero SELECTs"

Wrong. Query cache may return IDs, requiring SELECTs for entity states/associations missing in L1/L2.

### 56.3. "JPA's @Cacheable Is Hibernate Query Cache"

Wrong. `jakarta.persistence.Cacheable` declares shared entity cache eligibility, not JPQL query results.

### 56.4. "Spring @Cacheable Auto-Syncs with JPA"

Wrong. Spring method caches and ORM caches are separate tiers; invalidation must be designed accordingly.

### 56.5. "Two Finds Without SQL Prove L2 Works"

Insufficient. In the same EntityManager, L1 can explain it.

### 56.6. "Cache.evict(Product.class,id) Removes Product from All EntityManagers"

Wrong. Managed entities sitting in L1 are not auto-detached or refreshed.

### 56.7. "em.clear() Clears L2/Query Cache"

Wrong. `clear` detaches managed entities in one persistence context, not shared cache regions.

### 56.8. "Query Cache Only Needs JPQL Text as Key"

Wrong. Query params, pagination, filters, and tenant/sort context can alter results.

### 56.9. "Same JPQL Text Always Means a Cache Hit"

Not when bind values differ, results were invalidated, entries were evicted, or the query is not cacheable.

### 56.10. "Inserting a New Product Makes Entity Cache Inform the Query"

Wrong. Query result membership still needs invalidation/recomputation.

### 56.11. "Changing Price Alone Means Query Cache Needs No Invalidation"

Wrong if filters/order/projections depend on price. Even when independent, providers may invalidate at broader query-space granularity.

### 56.12. "COUNT Queries Never Need Invalidation"

Wrong. COUNT results depend on inserts/deletes/updates of filtered data.

### 56.13. "Query Cache Is Always Good for Complex Queries"

No. If parameters vary wildly or tables churn constantly, invalidation/overhead can outweigh gains.

### 56.14. "Query Plan Cache Hit Means Result Cache Hit"

Wrong. Plan cache holds compiled plans/ASTs, not result rows.

### 56.15. "An Entity in L2 Always Includes All Collections"

Wrong. Entity regions and collection association regions are distinct concepts.

### 56.16. "TTL Guarantees Immediate Consistency After Commit"

No. TTL only bounds entry lifetime per policy, not transactional coherence.

### 56.17. "The Provider Always Knows When an External SQL Script Modified a Table"

Wrong. External writes/DB triggers/stored procedures may require explicit invalidation or disabling cache.

### 56.18. "Enabling READ_WRITE Cache Strategy Equals SERIALIZABLE"

Wrong. Cache concurrency strategy does not replace database transaction isolation or business locking.

### 56.19. "Caching Data Across All Tenants Together Is Harmless"

Wrong. Incorrect partitioning/keys/filters can leak data and cause correctness/security failures.

### 56.20. "Faster Latency Proves a Query Cache Hit"

Insufficient. DB buffers, JIT, pooling, and statement-plan reuse also speed up second runs.

---

## 57. Capstone Exercise: Choosing Caching for a Catalog API

Design two endpoints:

**Endpoint A:**

```http
GET /api/products/42
```

Requirements:

- Reads Product by primary key.
- Product rarely changes.
- Heavy reads across many EntityManagers.

**Endpoint B:**

```http
GET /api/products?category=BOOK&minPrice=100&sort=price&page=0
```

Requirements:

- Filters/sorts/paginates by parameters.
- Data can be inserted/updated/deleted.
- Some requests repeat identical query keys.

### 57.1. Evaluating Endpoint A

L2 entity cache is a solid candidate if Product is eligible, the cache strategy fits, and freshness is controlled.

Query result caching is not the primary mechanism needed for `find` by ID.

### 57.2. Evaluating Endpoint B

Determine:

- How many distinct parameter combinations exist?
- Is the first page hit repeatedly?
- How often per hour does the Products table update?
- Will query results get invalidated constantly?
- Are entities in the query result in L2?
- How many SQL loads happen after a query cache hit?
- Are there tenant/permission filters?
- Does the query return DTO values or entities?
- How long can data stay stale?

If query keys vary widely, prioritize indexes, DTO projections, stable pagination, and SQL optimization first. If a few hot category pages repeat heavily, consider selective caching.

### 57.3. Data-Driven Decision Making

Generate reports for:

- Warm L2, query cache OFF.
- Warm L2, query cache ON for selected queries.
- L2 OFF, query cache ON (to observe entity SQL loads).
- L2/query cache ON under workloads with updates.
- Application-level response cache if comparing against DTO response caching.

Never assume "all caches ON" is always fastest.

---

## 58. Review Questions

1. What key and scope does the L1 persistence context have?
2. Does L1 exist when Hibernate L2 is off?
3. Why do two `find` calls in the same EM fail to prove an L2 hit?
4. Under what key does L2 entity cache usually store data?
5. Does L2 share the same Java managed entity object across two EntityManagers?
6. How is the query result cache typically keyed?
7. Why do different query parameters produce different cache keys?
8. Why can `setFirstResult`/`setMaxResults` create different cached results?
9. How does the query plan cache differ from the query result cache?
10. Which cache type does Jakarta Persistence's `@Cacheable` target?
11. What does `SharedCacheMode.ENABLE_SELECTIVE` mean?
12. How does `SharedCacheMode.DISABLE_SELECTIVE` differ from `ENABLE_SELECTIVE`?
13. What API purpose does `EntityManagerFactory.getCache()` serve?
14. Does `Cache.contains(Product.class,42)` indicate a query result cache hit?
15. Does `Cache.evict(Product.class,42)` detach Product#42 in another EM?
16. How does `em.clear()` affect L1, L2, and query cache?
17. Does `CacheRetrieveMode.BYPASS` necessarily bypass L1?
18. What is the purpose of `CacheStoreMode.REFRESH`?
19. Why does standard JPA not provide a portable query cache switch like Hibernate?
20. In Hibernate, how is query caching marked on a query?
21. How does Hibernate's entity `@Cache` differ from Jakarta's `@Cacheable`?
22. How does Spring's `@Cacheable` differ from both ORM annotations?
23. Why can L2 hits rise while JPQL SQL keeps executing?
24. Why can a query cache hit still trigger SQL entity loads?
25. Does the query result cache necessarily store only IDs?
26. Does entity caching automatically cache `@OneToMany` collection membership?
27. How does collection caching differ from query result caching?
28. What must query cache invalidation track when the Products table changes?
29. How can inserting a new Product make an old query cache entry wrong?
30. In what ways can changing Product price make a cached query wrong?
31. Why must COUNT queries also be invalidated?
32. In what way can query-space invalidation be overly broad?
33. Why do frequent updates cause low query cache hit rates?
34. How does a bulk JPQL update affect managed entities currently in L1?
35. Why can native/external SQL writes cause stale caches?
36. Does cache TTL guarantee accurate data right after commit?
37. How do entity cache eviction and query cache eviction differ?
38. Which counters does Hibernate Statistics provide for L2 and query cache?
39. Why is `stats.clear()` not clearing caches?
40. Is a high cache hit rate sufficient to conclude an endpoint is fast?
41. Why does a faster second run not prove a Hibernate cache hit by itself?
42. Where must cold/warm tests use fresh EntityManagers?
43. How do you distinguish the DB buffer cache from the query result cache?
44. When is L2 more appropriate than the query result cache?
45. When is the query cache more appropriate?
46. When should you avoid caching results of multi-parameter queries?
47. What bug can caching by `categoryCode` without tenant context cause?
48. Which invalidation mechanism does Spring method caching need when JPA commits updates?
49. Does query caching replace index and pagination design?
50. For read-critical financial data, what else must be controlled besides cache?
51. What do separate cache regions for entities and queries help observe?
52. Why do provider versions affect query cache APIs/configuration?
53. If a Product was deleted while a cached query result still holds its ID, what can happen?
54. Why might editing a row in category TOY still invalidate a BOOK query?
55. When should DTO projections be used instead of returning managed entities in cacheable queries?
56. If a client needs a `Page` total, does caching the content query automatically cache the count query?
57. What must a multi-node system using local caches verify?
58. If the data freshness SLA is 30 seconds, how would you describe the cache policy?
59. If the SLA demands strict read-after-write, is TTL alone enough?
60. Which test protocol would you write to prove both correctness and performance?

---

## 59. Final Quick-Reference Table

| Question | Short Answer |
|---|---|
| What caches on `find(Product,42)`? | L1 first; L2 can help across contexts |
| What is L1's scope? | Persistence context / EntityManager |
| What key does L2 cache by? | Entity identity, type + PK (+ partition/tenant per provider) |
| What key does query result cache use? | Query + params + pagination + filters/context |
| Does L2 automatically skip JPQL SQL? | **Not guaranteed** |
| Does a query cache hit skip all SQL? | **No**, entity/association loads may remain |
| JPA's `@Cacheable`? | Entity shared-cache eligibility |
| Does JPA have a portable query result cache annotation? | **No universal equivalent** |
| Hibernate query cache? | Provider extension, opt-in and per-query cacheable |
| Spring `@Cacheable`? | Caches method results, independent invalidation |
| `em.clear()`? | Clears/detaches L1 in current EM |
| `emf.getCache().evict(...)`? | Evicts shared entity cache state |
| Evicting query result regions? | Provider-specific API |
| `CacheRetrieveMode.BYPASS`? | Bypasses shared cache, not L1 by default |
| Does entity cache help query membership? | Does not automatically know which rows match WHERE |
| Why does query cache go stale? | DML/params/dependencies/external writes |
| Why does entity cache go stale? | State changed yet entry unsynchronized |
| Collection cache? | Membership/state of collection association, distinct from query results |
| Should every JPQL query be cached? | No |
| How to measure? | SQL logs + L2/query stats + correctness + latency |
| Success criteria? | Accurate results, meaningful hits, acceptable cost/TTL |

### Summary Diagram

```text
     em.find(Product.class, id)
                |
                v
       L1 identity map?
         /           \
       HIT          MISS
        |             |
        v             v
     Managed       L2 state?
     instance       /    \
                  HIT    MISS
                   |       |
                   v       v
                Entity   SQL lookup
               instance  by primary key


     JPQL SELECT ... WHERE ...
                |
                v
        QUERY RESULT CACHE?
           /            \
         HIT            MISS
          |               |
          v               v
     Cached IDs/rows    Execute SQL query
          |               |
          +-------+-------+
                  |
                  v
       Materialize entity results
        /          |          \
     L1 hits     L2 hits    DB loads
                  |
                  v
           Application result
```

**Final rule:** **entity cache** answers *"is there cached state for the entity with this ID?"*; **query result cache** answers *"is there a cached result set for this query with these parameters and context?"*. They have distinct keys, scopes, costs, and invalidation policies. The L1 persistence context is a separate layer that must always be understood to avoid misdiagnosis; query plan caches, Spring method caches, and database caches are yet other mechanisms. A sound strategy must simultaneously guarantee **accuracy across write paths**, **tenant/security isolation**, **freshness matching business rules**, and **performance gains measured via SQL/cache metrics**, rather than relying on seeing a `@Cacheable` annotation or a single faster run.
