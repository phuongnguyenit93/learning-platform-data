# Query Cache Data Layout and Hibernate Version-Dependent Configuration

Hibernate's **query cache** is a mechanism that stores **the results of a query** so subsequent executions with the same query characteristics can reuse cached data instead of always re-running SQL. It sounds simple, yet a critical question is often overlooked:

> When caching a query that returns entities or collections, does Hibernate actually store **identifiers** or **the full fetched state** in the cache?

The answer **depends on the Hibernate version and query cache layout configuration**. These differences directly impact cache memory size, database reload costs, second-level cache (L2) effectiveness, caching of fetch-join results, and JVM load on large datasets.

A common example:

```java
List<Product> products = session.createQuery(
        "select p from Product p where p.active = true",
        Product.class
    )
    .setCacheable(true)
    .getResultList();
```

With the exact same HQL, depending on the Hibernate generation, the cached result can hold different data shapes:

- In Hibernate 5.x, entities in the query cache are generally represented by **identifier** (*shallow*).
- Hibernate 6.0–6.4 changed to a **full state** (*full*) representation for selected/fetched entities and collections in the query cache.
- Starting in Hibernate 6.5, applications can configure `FULL`, `SHALLOW`, `SHALLOW_WITH_DISCRIMINATOR`, or `AUTO` via property and annotation. With `AUTO`, Hibernate chooses the appropriate representation based on the entity/collection's L2 cacheability.

Do not assume another version stores the exact same format as the version you previously used. **This is a change in internal data layout, not merely a property rename.**

This lesson explains query cache structure, invalidation mechanics, version-specific layout behavior, concrete configuration, how to choose `FULL`/`SHALLOW`/`AUTO` by workload, and how to measure whether a "query cache hit" actually reduces SQL.

---

## 1. Distinguishing three mechanisms: L1, L2, and query cache

Hibernate has multiple caching mechanisms serving different questions.

| Mechanism | Scope | Typical retrieval unit | Enablement |
| --- | --- | --- | --- |
| First-level cache (L1) | One `Session`/`EntityManager` | Entity by identifier in Persistence Context | Tied to Session, always core |
| Second-level cache (L2) | `SessionFactory`, optionally distributed per provider | Entity/collection state by cache key | Requires provider and mapping/cache policy |
| Query results cache | `SessionFactory` and cache region | Query result by query key/parameters | Does not cache all queries by default; must enable and opt in per query |
| Query plan cache | Hibernate engine | Parsed/compiled HQL/Criteria plan | Separate mechanism, does not store result rows |

**L1 answers:** "Does this Session already contain entity ID=42?"

**L2 answers:** "Is the state of that entity or collection in the shared cache?"

**Query cache answers:** "Last time an equivalent query ran with these parameters, what was the computed result list, and is it still valid?"

### Query cache is not query plan cache

An application can parse HQL once, reuse the query plan, and still execute SQL every time. That is not a query results cache hit.

Conversely, a query cache hit can avoid executing the original SQL, yet under `SHALLOW` it may still need queries by entity ID to materialize the result.

Do not merge query plan cache metrics and query results cache metrics into a single "Hibernate cache hit" metric.

## 2. Example model

Consider two simple entities: `Product` and `Category`.

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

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
```

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(precision = 19, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    @Version
    private long version;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public boolean isActive() { return active; }
    public Category getCategory() { return category; }
}
```

Suppose there are 3 active products:

| ID | SKU | Name | Price |
| ---: | --- | --- | ---: |
| 11 | P-11 | Table | 500 |
| 12 | P-12 | Chair | 200 |
| 13 | P-13 | Lamp | 150 |

A query:

```hql
select p
from Product p
where p.active = true
order by p.id
```

returns three `Product` entities.

In the following sections, we compare queries returning **entities**, **scalars/DTOs**, and **`JOIN FETCH` associations**. These three shapes do not share identical cache layouts.

## 3. Enabling the query cache requires more than a single flag

In Hibernate, the following are generally required:

1. A compatible **cache region provider** configured.
2. `hibernate.cache.use_query_cache=true` enabled.
3. Specific queries opted into caching, e.g., `setCacheable(true)` or a Hibernate query hint.
4. If using `SHALLOW` to leverage L2, the involved entities/collections actually cached in L2 with a sufficiently high hit rate.
5. Cache regions and timestamp metadata configured so result invalidation works properly.

Spring Boot configuration skeleton example:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.use_query_cache=true
spring.jpa.properties.hibernate.generate_statistics=true
```

This is **not a complete runnable configuration**: you still need a provider/`RegionFactory` and dependencies matching your Hibernate/Java/Spring Boot versions, such as the Hibernate JCache module plus a JCache caching provider.

Without an active cache provider, setting the query cache property does not create a distributed cache by itself. Across different Hibernate versions, `RegionFactory` class names, module dependencies, and cache provider XML schemas can differ.

### Conceptual JCache configuration example

```properties
# Skeleton example only; requires a JCache provider on the classpath.
spring.jpa.properties.hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.use_query_cache=true
```

In real applications, separately configure the cache provider, eviction policies, TTLs, region sizes, serialization, and clustering environment. Never copy a properties snippet blindly and expect every environment to behave identically.

### Queries are not cached by default

Even after setting `use_query_cache=true`, Hibernate does not automatically cache all queries. Queries that should participate must be marked **cacheable**.

This is deliberate: query caching incurs entry-write and invalidation-tracking overhead; many volatile queries or high-cardinality parameter sets do not benefit.

## 4. Enabling caching for a query via Hibernate native API

```java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

List<Product> products = session.createQuery(
        """
        select p
        from Product p
        where p.active = :active
        order by p.id
        """,
        Product.class
    )
    .setParameter("active", true)
    .setCacheable(true)
    .getResultList();
```

`setCacheable(true)` instructs Hibernate to use the query results cache if global configuration permits.

From the second call onward with matching cache key characteristics and a still-valid entry, Hibernate can retrieve the query result from cache.

### Choosing a dedicated cache region

```java
List<Product> products = session.createQuery(
        "select p from Product p where p.active = :active",
        Product.class
    )
    .setParameter("active", true)
    .setCacheable(true)
    .setCacheRegion("catalog.active-products")
    .getResultList();
```

`catalog.active-products` is an application region name. Use stable, meaningful names—never generate a new region per user or request.

Separating regions helps tailor TTL/size/eviction per query category, though it does not eliminate update timestamps or invalidation overhead.

## 5. Enabling caching for a JPA query using a Hibernate hint

When working solely with `EntityManager`:

```java
import jakarta.persistence.TypedQuery;
import org.hibernate.jpa.HibernateHints;

TypedQuery<Product> query = entityManager.createQuery(
    """
    select p
    from Product p
    where p.active = :active
    order by p.id
    """,
    Product.class
);

query.setParameter("active", true);
query.setHint(HibernateHints.HINT_CACHEABLE, true);
query.setHint(
    HibernateHints.HINT_CACHE_REGION,
    "catalog.active-products"
);

List<Product> products = query.getResultList();
```

`HibernateHints` constants belong to the Hibernate API and are not mandatory portable hints across all Jakarta Persistence providers.

Older Hibernate documentation may show raw strings like `org.hibernate.cacheable`; using constants from your exact Hibernate version avoids typos and clarifies provenance.

### Named query

```java
@NamedQuery(
    name = "Product.activeCatalog",
    query = """
        select p
        from Product p
        where p.active = true
        order by p.id
        """,
    hints = {
        @QueryHint(
            name = "org.hibernate.cacheable",
            value = "true"
        ),
        @QueryHint(
            name = "org.hibernate.cacheRegion",
            value = "catalog.active-products"
        )
    }
)
```

This example uses common Hibernate hint strings to illustrate the annotation; verify `HibernateHints.HINT_CACHEABLE`/`HINT_CACHE_REGION` values in your active dependency. Whenever possible, prefer importing constants from the same Hibernate version rather than memorizing strings.

## 6. What does a query cache key contain?

A query result cache entry must distinguish calls **that could yield different results**.

Conceptually, the cache key can depend on:

- Interpreted query structure or SQL/HQL query plan.
- Values and types of named/positional parameters.
- Pagination bounds: offset and max results.
- Enabled filters and their filter parameters.
- Tenant identifier / data partitioning context.
- Other query attributes affecting the result set per Hibernate's implementation.

Conceptual representation:

```text
QueryCacheKey {
    query: "Product.activeCatalog",
    parameters: { active: true },
    firstResult: 0,
    maxResults: 20,
    tenant: "tenant-A",
    filters: { region: "NORTH" }
}
```

This is **not** the exact class or serialized format used internally by Hibernate. Internal key structures change across versions and implementations. Applications should never depend on the bytes or Java class of a query cache key.

### Same HQL, different parameter = different cache key

```java
findProductsByCategory(10L);
findProductsByCategory(20L);
```

Although both use the same HQL, their category IDs differ, so category 10's cached result must never be served for category 20.

### Same HQL, different page = different cache entry

```java
query.setFirstResult(0).setMaxResults(20);
query.setFirstResult(20).setMaxResults(20);
```

These are two distinct result sets. Caching many paginated pages can generate huge entry counts with poor hit rates.

**Query caching does not turn one cached page into every page of the dataset.**

## 7. The cache stores "results", not a Session or live managed Java entities

A common misconception is thinking the query cache preserves an attached `List<Product>` along with managed Java entities.

In reality:

- The cache region stores a reusable data representation across Sessions.
- Each Session maintains its own Persistence Context and identity map.
- Entity materialization and association handling must conform to the mapping and current Session.
- The query cache does not carry an open Session, JDBC `ResultSet`, transaction, or lazy proxies from an earlier request.
- Two queries from two Sessions must not be expected to return the same managed Java instance just because they hit the same cache entry.

You can picture it as:

```mermaid
flowchart LR
    QA["Session A: query Product"] --> DB["Database"]
    DB --> Q["Query cache: result entry"]
    DB --> L2["L2 cache: entity state"]
    QB["Session B: query Product"] --> Q
    Q --> HB["Hibernate materialization"]
    L2 --> HB
    HB --> PB["Session B: managed Product"]
```

The `Q → L2` path in this diagram applies to `SHALLOW`; `FULL` can hold enough fetched state to reconstruct results without consulting L2 for that state. Actual flow depends on query shape, fetch plan, and cache validity.

## 8. Three important storage regions

To understand the query cache, distinguish these storage areas.

### 8.1. Query results region

Typical default region name in modern Hibernate generations:

```text
default-query-results-region
```

It stores cached result entries by query cache key: scalar values, tuple values, and entity/collection data per the active layout.

### 8.2. Update timestamps region

Common default region name:

```text
default-update-timestamps-region
```

It stores the most recent modification info per **query space** (usually corresponding to tables or data spaces a query depends on). Hibernate checks it to decide whether a cached query result became stale after underlying data changed.

### 8.3. L2 entity/collection regions

Examples:

```text
com.example.catalog.Product
com.example.catalog.Category
com.example.catalog.Product.tags
```

Actual names depend on mapping/provider. These regions hold state for entities or collections marked cacheable.

**The query results region, timestamps region, and L2 domain-data regions are not identical.** They have distinct caching policies, sizes, and management requirements.

## 9. Timestamp-based invalidation mechanism

Suppose a query:

```hql
select p from Product p where p.active = true
```

depends on the `products` table.

Conceptual flow:

1. On first run, Hibernate fetches results from the DB and caches them with the result's logical timestamp.
2. Hibernate knows the query depends on the `products` query space.
3. When Hibernate executes changes touching that table, update timestamp metadata is updated per cache/transaction protocol.
4. On subsequent matching queries, Hibernate checks whether the cached result is still valid relative to involved query spaces' timestamps.
5. If still valid, cache can be used; otherwise, re-execute the query and update the result cache entry.

```mermaid
sequenceDiagram
    participant A as App
    participant Q as Query results cache
    participant T as Update timestamps region
    participant DB as Database
    A->>Q: get(query key)
    Q-->>A: cached result + logical timestamp
    A->>T: check relevant query spaces
    T-->>A: latest update timestamps
    alt Result still valid
        A->>A: Materialize from cached data
    else Result is stale
        A->>DB: Execute SQL
        DB-->>A: Fresh result
        A->>Q: put new cached result
    end
```

This diagram illustrates semantics, not exact internal classes or command sequences for every provider.

### Invalidation is generally at query-space level, not row ID level

For example, a cached query fetches Product IDs 1 through 10; another transaction updates Product ID=999 in the same `products` table. The timestamp check can mark the cached query result stale even though Product 999 was not in that result.

This invalidation is **coarse-grained**, yet far easier to guarantee soundly than analyzing arbitrary SQL predicates to prove whether an update affects a result set.

**Tables with high UPDATE/INSERT/DELETE rates can trigger heavy query cache churn**, even when individual query results rarely change.

## 10. Timestamps region must not be evicted like ordinary regions

The query results region can have bounded TTL/size as needed. However, the update timestamps region has a special requirement: Hibernate must know when results turn stale.

If timestamp entries expire or are evicted earlier than the query results they guard, the system risks lacking metadata to judge freshness reliably.

Hibernate documentation advises:

- Never set timestamps region expiration shorter than query results regions.
- Preferably **do not configure time-based expiration** on the update timestamps region.
- Do not apply ordinary size-based/LRU eviction on the timestamps region.

Conceptual policy example:

```text
query region "catalog.active-products":
    TTL = 5 minutes, bounded size per workload

timestamp region "default-update-timestamps-region":
    no short TTL / no LRU eviction
    retain entries per Hibernate-provider contract
```

This is a design outline, not provider-specific XML config.

### Do not treat TTL as a data-sync solution

TTL only limits how long an entry stays in cache. The query cache still relies on update timestamps, L2 invalidation, and transaction/cache consistency. If an external job updates the DB unbeknownst to Hibernate, the cache can go stale long before TTL expires.

## 11. `SHALLOW` layout: storing a shallow representation

In `SHALLOW` layout, the query cache stores entity identifiers or collection owner keys, plus required metadata per data type/version, instead of the full fetched entity state.

Example HQL result:

```hql
select p from Product p where p.active = true order by p.id
```

Illustrative model:

```text
Query result entry (SHALLOW)
  queryKey = (HQL + parameters + page + ...)
  result = [Product#11, Product#12, Product#13]
```

This is a conceptual representation; actual format includes metadata/version-specific fields and possibly discriminators.

On materialization:

1. Query cache returns the list of IDs.
2. Hibernate must construct matching `Product` instances in the current Session.
3. It checks L1/L2 for `Product` state.
4. If absent from cache, Hibernate loads from the database by ID.

### Advantages

- Query result entries are typically smaller for wide entities.
- Avoids duplicating full entity state across query cache and L2.
- Works well if `Product` already enjoys high L2 cache hit rates.
- Reduces heap/cache provider pressure when multiple queries return the same entities.

### Disadvantages

- A **query cache hit does not guarantee zero SQL**.
- When L2 entity state is missing, Hibernate may SELECT per ID or via batch loading.
- If L2 hit rate is low, total cost can be worse than running the original query.
- With fetch-joined collections, extra association loads may occur if state is missing from L2.

**`SHALLOW` is most valuable when the L2 hit rate of the corresponding entities/collections is genuinely high.**

## 12. `FULL` layout: storing fuller fetched data

`FULL` stores fetched entity/collection data directly in the cached query result instead of only IDs.

For the same three Products (11, 12, 13), conceptual layout:

```text
Query result entry (FULL)
  queryKey = (HQL + parameters + page + ...)
  result = [
     Product#11 {sku="P-11", name="Table", price=500, ...},
     Product#12 {sku="P-12", name="Chair", price=200, ...},
     Product#13 {sku="P-13", name="Lamp", price=150, ...}
  ]
```

Actual stored data is not necessarily Java objects or JSON as depicted; Hibernate serializes/caches internal processed JDBC structures per mapping.

### Advantages

- Can reconstruct fetched entity data without reloading individual entities from the DB.
- Useful when query result entities are not L2 cached.
- Supports re-materializing join-fetched data from the query cache without returning to the DB.
- Reduces SQL compared to `SHALLOW` under workloads with frequent L2 misses.

### Disadvantages

- Larger result cache entries; multiple queries may duplicate the same entity data.
- Higher heap/off-heap/network cost in distributed caches.
- Can increase memory pressure and garbage collection.
- On frequently updated tables, large entries get invalidated and recomputed continuously.
- Wide result rows with many fields/LOBs/associations can inflate total cache size sharply.

**`FULL` is not "better" than `SHALLOW` across every criterion.** It trades entry size to avoid separate state materialization trips.

## 13. When is `SHALLOW_WITH_DISCRIMINATOR` used?

For entity inheritance / polymorphic queries:

```hql
select p
from PaymentMethod p
where p.active = true
```

an ID may require knowing the concrete subtype. When `SHALLOW` stores only the ID, Hibernate may have to resolve the subtype during loading, sometimes querying extra tables depending on the inheritance mapping.

`SHALLOW_WITH_DISCRIMINATOR` retains the ID **plus the appropriate discriminator** to instantiate the right entity type without costly subtype-resolution queries on L2 misses.

| Layout | Entity info in cached result | Scenario |
| --- | --- | --- |
| `SHALLOW` | Identifier | Entities/collections with very high L2 hit rate |
| `SHALLOW_WITH_DISCRIMINATOR` | Identifier + discriminator when needed | Polymorphic entity hierarchies |
| `FULL` | Fetched state | Poor L2 coverage, need to avoid secondary loads |
| `AUTO` | Hibernate chooses by cacheability | Balanced default in 6.5+ |

Do not enable discriminator mode as a blind cure-all for inheritance issues without measuring. It does not replace L2 and does not guarantee zero SQL after a query cache hit.

## 14. How does `AUTO` choose a layout?

Starting in Hibernate ORM 6.5, `hibernate.cache.query_cache_layout` defaults to `AUTO`.

Per Hibernate 6.5 documentation and modern User Guides:

- Entities/collections **cacheable in L2** → typically chooses `SHALLOW`.
- Entities/collections **not cacheable in L2** → typically chooses `FULL`.

Rationale:

- If L2 can hold state, the query cache need not duplicate all that state again.
- If L2 does not hold state, caching only IDs would force Hibernate to reload many entities, so `FULL` helps avoid that.

### "Cacheable" does not mean "guaranteed cache hit"

`AUTO` checks **configured L2 cacheability**, without knowing at runtime whether every entity returned by a query is currently resident in L2.

Consequently, an entity marked cacheable that frequently misses L2 can still cause `AUTO`/`SHALLOW` to emit extra SQL. To optimize properly, measure query hit rate alongside L2 hits/misses—do not rely solely on annotations.

### `AUTO` is not a continuously self-tuning optimizer

Do not interpret `AUTO` as an adaptive algorithm monitoring throughput and dynamically flipping `FULL ↔ SHALLOW` per workload. Per the documentation, it decides based on entity/collection cacheability.

## 15. Version table: the biggest change in query caching

| Version branch | Entity/collection layout in query cache | Has `hibernate.cache.query_cache_layout`? | Key notes |
| --- | --- | --- | --- |
| Hibernate 5.x | Primarily `SHALLOW` / identifiers | No 6.5 layout API | L2 hit rate governs materialization cost |
| Hibernate 6.0–6.4 | Switched to `FULL` for entity/collection results | No 6.5 standard layout option | Query cache memory can rise sharply when upgrading from 5 |
| Hibernate 6.5+ | `FULL`, `SHALLOW`, `SHALLOW_WITH_DISCRIMINATOR`, `AUTO` | Yes | `AUTO` default, selects per L2 cacheability |
| Supported Hibernate 7.x | Continues configurable layout model per entity/collection | Yes, in 7.x User Guide | Check User Guide/Javadocs for exact patch/version |

This **table describes entity/collection layouts**; do not assume every scalar/DTO query across releases follows the exact same transformation.

### Why did Hibernate 6.0 switch to `FULL`?

The 6.5 Migration Guide explains that moving from shallow to full in 6.0 enabled **re-materializing join-fetched data directly from the query cache without going back to the database**. The trade-off was higher memory consumption and potentially increased GC.

### Why did 6.5 add configuration options?

From 6.5 onward, applications can pick the layout suited to their cache strategy:

- `FULL` when prioritizing avoidance of secondary loads.
- `SHALLOW` when backed by a strong L2.
- `AUTO` to let Hibernate decide by cacheability.
- Per-entity/collection overrides when one global setting does not fit all mappings.

**Do not add `@QueryCacheLayout` to a Hibernate 6.2 project expecting it to work:** the annotation was introduced in 6.5.

## 16. Global layout configuration in Hibernate 6.5+

Use the property:

```properties
hibernate.cache.query_cache_layout=AUTO
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.cache.query_cache_layout=AUTO
```

Alternatives:

```properties
# Keep full layout similar to 6.0–6.4 behavior:
spring.jpa.properties.hibernate.cache.query_cache_layout=FULL
```

```properties
# Closer to shallow representation in Hibernate 5:
spring.jpa.properties.hibernate.cache.query_cache_layout=SHALLOW
```

```properties
# Default from 6.5: chooses by entity/collection L2 cacheability:
spring.jpa.properties.hibernate.cache.query_cache_layout=AUTO
```

Configure only **one** effective value in your application config. The snippets above are mutually exclusive alternatives, not three lines enabled simultaneously.

### When wanting discriminator support

For certain polymorphic entity cases:

```properties
spring.jpa.properties.hibernate.cache.query_cache_layout=SHALLOW_WITH_DISCRIMINATOR
```

This is a sweeping global choice. Usually consider it only when model traits and benchmarks demonstrate benefit. Do not configure it just because the longer name sounds "safer".

### This is a Hibernate-specific setting

No Jakarta Persistence standard requires all providers to understand `hibernate.cache.query_cache_layout`. Switching to EclipseLink or an older Hibernate version renders this config non-portable.

## 17. Per-entity layout configuration with `@QueryCacheLayout`

Starting in Hibernate 6.5, this annotation is available:

```java
import org.hibernate.annotations.CacheLayout;
import org.hibernate.annotations.QueryCacheLayout;

@Entity
@QueryCacheLayout(layout = CacheLayout.SHALLOW)
public class Product {
    @Id
    private Long id;
    // ...
}
```

Meaning: when `Product` is represented in cached query results, Hibernate can use `SHALLOW` layout per this entity's configuration.

### Overriding for an entity not cached in L2

```java
@Entity
@QueryCacheLayout(layout = CacheLayout.FULL)
public class LargeReportRow {
    @Id
    private Long id;
    // ...
}
```

This example illustrates the layout annotation, not a recommendation to cache every `LargeReportRow`. If rows are large, results change rapidly, or queries do not repeat, `FULL` still wastes memory with no benefit.

### Annotation configures layout, not query caching itself

`@QueryCacheLayout` **does not replace**:

- `hibernate.cache.use_query_cache=true`.
- `query.setCacheable(true)`.
- `RegionFactory`/cache provider configuration.
- L2 entity cache mapping if wanting to leverage `SHALLOW`.

It only adjusts how entities/collections are represented **when a cacheable query actually caches results**.

## 18. Layout on collection attributes

The annotation can be placed on persistent collection fields/getters:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.CacheLayout;
import org.hibernate.annotations.QueryCacheLayout;

@Entity
public class Category {

    @Id
    private Long id;

    @OneToMany(mappedBy = "category")
    @QueryCacheLayout(layout = CacheLayout.SHALLOW)
    private List<Product> products = new ArrayList<>();
}
```

For `SHALLOW` on a collection to be effective, the collection needs proper L2 caching; adding `@QueryCacheLayout` alone does not make the collection L2-cacheable.

For example, Hibernate `@Cache` may be added to the collection when application policy permits:

```java
@OneToMany(mappedBy = "category")
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE
)
@QueryCacheLayout(layout = CacheLayout.SHALLOW)
private List<Product> products = new ArrayList<>();
```

In a real project, weigh both element entity L2 caching and collection caching, owning relationships, consistency/cascades, invalidation feasibility, and read/write ratios. Never treat every mutable collection as cache-worthy.

### Collection cache and entity cache are not the same

Collection caching can retain element IDs/membership; entity caching holds individual `Product` state. For collections of entities, reconstructing the list may require both.

If you cache only collection membership without caching `Product` state, Hibernate may still query to load `Product` entities. When evaluating `SHALLOW`, inspect both collection L2 and entity L2 hits/misses.

## 19. Example L2-cacheable entity

A rarely changing `Product` can be marked cacheable:

```java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {

    @Id
    private Long id;

    private String name;

    private boolean active;

    // ...
}
```

`READ_WRITE` is a Hibernate L2 concurrency strategy, not synonymous with a read-only entity. For immutable catalogs, a strategy like `READ_ONLY` may fit if the mapping/data truly obeys an immutable contract.

When `Product` has L2:

- `AUTO` can choose `SHALLOW`.
- The query cache stores the list of identifiers.
- L2 stores `Product` state.
- Cache hits across both layers can avoid SQL when reconstructing results.

However, if L2 experiences heavy eviction or the region is too small, entity state will often be missing when the query cache hits. In that case, a query cache hit can still trigger SQL loading `Product` by ID.

## 20. Execution flow with `SHALLOW` layout

Suppose the query returns Product IDs `[11, 12, 13]`.

### First call — query cache miss

```text
Hibernate query key lookup -> MISS
SELECT ... FROM products WHERE active = true
Store query result as IDs: [11,12,13]
Optionally populate L2 states if entities cacheable
Return managed Product objects
```

### Second call — query cache hit, L2 populated

```text
Hibernate query key lookup -> HIT
Validate timestamps -> valid
Get IDs: [11,12,13]
L2 lookup Product#11, #12, #13 -> HIT
Rebuild managed Product objects in current Session
No original query SELECT needed, no SELECT by IDs needed
```

### Third call — query cache hit, L2 evicted

```text
Hibernate query key lookup -> HIT
Validate timestamps -> valid
Get IDs: [11,12,13]
L2 lookup Product#11, #12, #13 -> MISS
Hibernate must load state by ID from DB
May emit extra SELECT / batch SELECT
```

This highlights a crucial lesson:

> **Increasing query cache hit counts does not prove SQL dropped to zero.** Observe L2 hits/misses and SQL executions together.

## 21. Execution flow with `FULL` layout

Same three Products query:

```text
Hibernate query key lookup -> HIT
Validate timestamps -> valid
Read fetched Product state from query cache entry
Re-materialize result state in current Session
Return Product instances
```

For data contained in the entry, Hibernate avoids re-running the original query and avoids secondary entity loads just to restore that data.

However:

- Unfetched `LAZY` associations can still trigger SQL when accessed later.
- Entities lacking unrequested data per fetch plan do not automatically become "all relationships fully initialized".
- The DB can still be hit for other associations, other queries, flushes, cache invalidation, or L1/L2 state.
- `FULL` does not mean caching an unbounded object graph.

**`FULL`** here means **full fetched data in the query result**, not "entire database rows and every relationship in the entity graph".

## 22. `JOIN FETCH` and layout

Consider the query:

```hql
select distinct c
from Category c
left join fetch c.products
where c.id = :id
```

The query returns `Category` and fetched `products`.

### With `FULL`

The cached result can store fuller entity and fetched collection data, supporting re-materialization of the join-fetched result on subsequent calls with fewer DB trips.

### With `SHALLOW`

The cached result mainly stores identifiers/owner keys; Hibernate still must honor the eager initialization demanded by `join fetch`. If `Product`/`Category`/collection are absent from L2, Hibernate may have to run additional SELECTs to assemble the fetched state.

The Hibernate 6.5 migration guide emphasizes that choosing `SHALLOW` **does not alter fetch semantics**: associations requested to be fetched must still be initialized. The difference lies in loading from cache vs. DB.

### Watch out for large collections

If `Category` has 50,000 Products, caching a query that join-fetches all of them creates huge entries under `FULL` or triggers heavy secondary loads under `SHALLOW`.

Do not try to solve that by arbitrarily flipping layouts. You likely need paginated Product/DTO APIs rather than fetching the whole collection.

## 23. Query cache with scalars and aggregates

Not every query returns entities:

```hql
select count(p)
from Product p
where p.active = true
```

The result is `Long`.

```hql
select p.id, p.name, p.price
from Product p
where p.active = true
order by p.id
```

The results are scalar tuples.

For such queries, cached results must store **result values**. You cannot use just a Product ID to reconstruct an aggregate `COUNT` or a tuple selecting specific columns without recomputing.

### `FULL`/`SHALLOW` primarily distinguish entity and collection state

Global layout settings and per-entity/collection annotations describe how Hibernate represents **entities/collections** in the query cache. Do not interpret `SHALLOW` as caching `count(p)` as an identifier.

For scalars/aggregates, what usually needs measuring is:

- Do identical query keys/parameters repeat?
- Does the underlying data change often?
- Is the aggregate expensive enough that caching helps?
- Is the entry invalidated constantly?

### Caching counts is not always sensible

A dashboard running `count(*)` on a continuously written table will suffer cache invalidation on every transaction modifying that table, giving a poor hit rate. A periodically updated summary table may outperform query caching when reports tolerate lag.

## 24. Query cache with DTO projections

Example DTO:

```java
public record ProductCard(
    Long id,
    String sku,
    String name,
    BigDecimal price
) {}
```

Query:

```java
List<ProductCard> cards = session.createQuery(
        """
        select new com.example.catalog.ProductCard(
            p.id, p.sku, p.name, p.price
        )
        from Product p
        where p.active = true
        order by p.id
        """,
        ProductCard.class
    )
    .setCacheable(true)
    .setCacheRegion("catalog.cards")
    .getResultList();
```

If your Hibernate version permits caching that query result, the cache retains the data needed to build the projection per provider mechanics. DTOs are not managed entities and carry no standalone L2 entity lifecycle.

### Why are DTO queries sometimes better than `FULL` entity queries?

- Selects only 4 columns instead of full entity state.
- Avoids materializing entities/proxies merely to serialize JSON.
- Cached result payloads can be smaller when `Product` has many large fields.
- No lazy associations left to trigger outside the service.
- Often advantageous for list and reporting APIs.

Still, DTO queries require proper invalidation, and high parameter variance still yields low hit rates.

**Choosing the right projection is a query-layer decision; layout is a decision about how cached entity/collection results are represented.** The two techniques complement rather than replace each other.

## 25. `AUTO` + DTO: do not misplace expectations

If a query returns pure scalars/DTOs, switching `Product` from `@QueryCacheLayout(SHALLOW)` to `FULL` does not automatically speed up the DTO query. DTO results do not necessarily reconstruct `Product` entities from L2 the way entity queries do.

When evaluating:

- Entity queries: measure query cache + L2 + secondary loads.
- DTO/scalar queries: measure query cache key hits/misses, invalidation, and base SQL.
- Fetch joins: also measure collection state/row explosion.
- Aggregate projections: measure query cost, frequency, and update rate.

Pick caching strategies based on **result shape**, not merely the entity named in `FROM`.

## 26. Query cache keys can fragment across parameters

Suppose users search products by keyword:

```hql
select p from Product p
where lower(p.name) like :keyword
order by p.name
```

Each distinct keyword can create a separate entry:

```text
"table" -> query key A
"chair" -> query key B
"lamp"  -> query key C
"corner desk" -> query key D
...
```

With tens of thousands of distinct keywords, hit rates drop sharply while the cache consumes large amounts of memory.

### Pagination multiplies entry counts

With page size 20:

```text
status=PAID, page=0 -> entry 1
status=PAID, page=1 -> entry 2
status=PAID, page=2 -> entry 3
...
```

If users browse hundreds of pages and data updates quickly, the query cache fills with rarely reused entries.

### Queries with few parameters and rarely changing data

Queries like `find active product categories` or `find country codes` tend to have stable results, low variation, and frequent repetition—making them much better cache candidates.

**Never cache blindly assuming "every query is expensive to run"**; weigh key repetition likelihood against entry maintenance costs.

## 27. Separate regions do not make per-query invalidation finer-grained

Suppose:

```text
catalog.active-products
catalog.featured-products
reports.monthly-sales
```

are three query cache regions.

Each region can have its own TTL/size/eviction policy. Nevertheless, timestamp tracking still relies on involved query spaces.

If both catalog queries depend on the `products` table, updating `products` can mark cached results in **both regions** stale—even if the modified Product does not appear in the featured list.

Region separation helps manage resources and policies, yet **it does not turn invalidation into row-level predicate-aware caching**.

## 28. External writes and stale data

Hibernate can detect mutations executed through the ORM or queries properly synchronized via provider mechanisms. However, if another application writes directly to the table:

```sql
UPDATE products
SET price = 99.00
WHERE id = 11;
```

Hibernate in the current application does not necessarily know that update occurred.

Common sources of stale caches:

- Batch jobs outside Hibernate using raw JDBC.
- Ad-hoc SQL scripts/manual DBA table edits.
- Another microservice updating the shared database using a different cache infrastructure.
- Native SQL/Stored procedures without registered synchronized query spaces/invalidation.
- Read replica lag or slow cluster cache propagation.
- Partitioned cache providers or unsynchronized metadata.

### Solutions

- Trigger appropriate invalidation/eviction after out-of-band writes.
- Establish clear data ownership, minimizing independent writers.
- For native queries run via Hibernate, configure synchronization/query spaces per API/version where needed.
- For reports not requiring real-time consistency, pick deliberate TTL/snapshot policies.
- If strictly latest data is mandatory, bypass the query cache for that use case.

Never assume `hibernate.cache.use_query_cache=true` tracks writes from every external system connected to the database.

## 29. Native SQL and query synchronization

Hibernate provides APIs to declare entities/query spaces associated with native queries, e.g. on Hibernate native queries:

```java
session.createNativeQuery(
        "select id, name from products where active = :active"
    )
    .addSynchronizedEntityClass(Product.class);
```

This snippet illustrates declaring related entities/tables. Real native SQL also requires result mapping, parameter binding, and execution.

This helps Hibernate identify query spaces to coordinate flushing/invalidation properly per version and query type capabilities.

However:

- Registering synchronization on a SELECT does not update timestamps for writes happening outside Hibernate.
- A stored procedure may modify tables beyond the registered list.
- DDL, triggers, and database jobs follow separate semantics.
- With JDBC `Session.doWork`, raw SQL does not automatically pass through all ORM cache invalidation mechanisms.

Do not treat `addSynchronizedEntityClass` as a universal fix for external updates.

## 30. Cache eviction, refresh, and scope selection

To discard cached query results, Hibernate exposes APIs through `SessionFactory.getCache()`.

Example:

```java
SessionFactory factory =
    entityManagerFactory.unwrap(SessionFactory.class);

factory.getCache().evictQueryRegion(
    "catalog.active-products"
);
```

This targets a single query cache region. Some version APIs allow evicting all query regions or other data regions.

### Evicting query regions differs from evicting L2 entity regions

- Evict query region: drops cached query result entries in that region.
- Evict entity L2: drops cached entity state by entity type/ID.
- Evict collection L2: drops cached collection state.
- Clear Persistence Context: detaches managed entities in the current Session.

These are **four different operations**.

### Changing layout is not just flipping a runtime flag

Query cache entry formats are internal details that may be incompatible across version upgrades or layout changes. When rolling out a Hibernate version or layout change, plan to invalidate/rotate regions/cache namespaces per provider docs and release notes rather than reusing old serialized entries without compatibility guarantees.

## 31. Per-call query cache refresh

Hibernate supports cache mode controls, such as the native API:

```java
List<Product> products = session.createQuery(
        "from Product p where p.active = true",
        Product.class
    )
    .setCacheable(true)
    .setCacheRegion("catalog.active-products")
    .setCacheMode(CacheMode.REFRESH)
    .getResultList();
```

`CacheMode.REFRESH` bypasses reading stale cached results per cache mode semantics and updates the cache with fresh data where applicable.

In JPA, you may see:

```java
query.setHint(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);
```

Exact behavior depends on Hibernate version and how cache modes interact with query regions/second-level caches.

**Do not treat `REFRESH` as a substitute for transaction consistency** or proof against database replica lag. It only tunes caching behavior within Hibernate.

## 32. Hibernate 5 configuration and region name differences

Default query cache region names have evolved across Hibernate history.

Hibernate 5.0 documentation described region/class names like:

```text
org.hibernate.cache.internal.StandardQueryCache
org.hibernate.cache.spi.UpdateTimestampsCache
```

Later Hibernate 5.x docs and Hibernate 6/7 use default names:

```text
default-query-results-region
default-update-timestamps-region
```

Therefore **never copy default region names from an old Hibernate guide into a newer version** without verifying your active config/provider.

### Why do region names matter?

Cache providers often configure TTL, size, and expiry by region name. If misnamed:

- Policies intended for the query region may never take effect.
- The timestamps region might receive an inappropriate eviction policy.
- A new region might be auto-created with unexpected default settings.
- Memory limits/metrics will not reflect the regions the app thinks it manages.

When upgrading Hibernate, inspect active region names in the provider cache manager to catch mismatches.

## 33. Example configurations by goal

### Case A: Hibernate 5.x, strong catalog L2

Do not use `hibernate.cache.query_cache_layout` as that API does not exist in 5.x.

Approach:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.use_query_cache=true
# RegionFactory and provider per matching Hibernate 5.x version.
```

Mark `Product` L2-cacheable and repetitive queries cacheable. Monitor L2 hit rate, query hit rate, and SELECTs by ID.

### Case B: Hibernate 6.0–6.4, fixed `FULL` in that line

Approach:

```properties
hibernate.cache.use_query_cache=true
# No 6.5 query_cache_layout property yet.
```

If memory/query cache usage spikes after upgrading from Hibernate 5, verify that the query cache shifted to full fetched state. Never drop the 6.5 property into 6.2 expecting it to alter layout.

You can adjust query shapes/projections, narrow regions, reduce cached queries, or upgrade to a version supporting configurable layouts along an evaluated release path.

### Case C: Hibernate 6.5+, using `AUTO`

```properties
hibernate.cache.use_query_cache=true
hibernate.cache.query_cache_layout=AUTO
```

Choose L2 mappings intentionally; measure whether SQL and memory drop.

### Case D: Hibernate 6.5+, preferring `SHALLOW`

```properties
hibernate.cache.use_query_cache=true
hibernate.cache.query_cache_layout=SHALLOW
```

Worth **experimenting** when involved entities/collections have effective L2 caching. If entities are missing from L2, many per-ID SQL queries may fire.

### Case E: Hibernate 6.5+, preferring `FULL`

```properties
hibernate.cache.use_query_cache=true
hibernate.cache.query_cache_layout=FULL
```

Try when L2 coverage is sparse or fetched entity state must be kept to avoid reloads, while measuring cache size and GC.

**No configuration snippet is an "absolute best practice"**: layout choice always depends on query results, L2 policy, read/write counts, and cache provider.

## 34. `AUTO` or `FULL` when an entity is not L2 cached?

Suppose `Product` has no `@Cacheable`/`@Cache` and L2 does not store `Product` state.

With `SHALLOW` query caching, Hibernate gets IDs and then may query the DB for `Product` state. With 100 IDs, restoring state can generate many SQL queries depending on batching.

With `FULL`, the query cache stores fetched state, avoiding reloads by ID for those fetched fields.

`AUTO` choosing `FULL` for non-cacheable entities/collections is a sensible default in Hibernate 6.5+. Still:

- If a query returns tens of thousands of wide entities, full entries can get very heavy.
- Frequently updated data invalidates quickly.
- Caching a rarely repeated query remains pointless.

Do not jump to "L2 is off → turn on `FULL` query cache for every entity query". It may be better to **skip query caching**, use DTO projections, or tune SQL.

## 35. `AUTO` or `SHALLOW` when an entity is L2 cached?

Suppose `Product` has L2 caching:

```java
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
@Entity
public class Product {
    // ...
}
```

A frequently repeated catalog query can benefit from `SHALLOW`:

- Query cache holds IDs with small entries.
- L2 holds entity state.
- Query cache hits and L2 hits happen together repeatedly.
- DB traffic decreases.

However, if there are 100,000 Products and L2 only holds 500 entries, most query cache hits will still need SQL to load entities. `AUTO` only sees that `Product` **is configured cacheable**, not that the live region constantly evicts due to undersizing.

In that scenario, consider increasing L2 capacity, switching to a query projection, narrowing the catalog, or benchmarking `FULL`. Never change settings based on a single hit ratio alone.

## 36. Are there network trade-offs between `FULL` and `SHALLOW`?

With a distributed cache provider:

- `FULL` entries can transmit more bytes over the network per put/get.
- `SHALLOW` entries are smaller but can trigger many L2 lookups per entity.
- L2 state might also live on remote nodes.
- L2 misses can incur database round-trips.
- Updates/invalidations may broadcast metadata across nodes.

A choice optimal for a local in-memory cache is not necessarily optimal across a cluster.

Example:

```text
FULL:
    1 large query cache entry read
    May need 0 L2 lookups for fetched state

SHALLOW:
    1 small query cache entry read
    + multiple L2 lookups
    + possible DB loads on L2 misses
```

This is a cost model, not guaranteed network call counts. Providers may batch reads or maintain near caches.

**Benchmarks must run on the real cache topology**: single-node vs. multi-node, JVM memory, serialization, and network latency.

## 37. Query cache and transaction consistency

The cache is not a transaction snapshot copy capable of replacing database isolation.

Points to remember:

- The current Session may already hold entity state in L1.
- Database isolation determines which data a transaction is allowed to see.
- L2 and query caches follow their own concurrency/invalidation semantics.
- Concurrent writes, cluster propagation, or out-of-band updates can introduce lag.
- Query caching does not guarantee serializable isolation.
- Read replicas may trail the primary, and caching atop them does not make data fresher.

For business rules requiring strong consistency—e.g., checking stock at order placement, preventing overselling, validating balances—never rely on the query cache as the source of truth.

A query cache great for display screens may be completely inappropriate for pre-commit validation steps.

## 38. Multi-tenancy and cache partitioning

In a multi-tenant system, two tenants can share `Product` ID=11 with completely different data.

Query cache keys and L2 keys must prevent tenant mixing according to the multi-tenancy/provider mechanism. Never hand-roll cache keys from just HQL + ID without tenant scope.

Conceptual diagram:

```text
tenant-A, query active-products -> [11,12,13]
tenant-B, query active-products -> [11,16]
```

Never return tenant-A's list to tenant-B just because the HQL text matches.

### Shared schema with tenant predicate

If using a shared schema:

```hql
select p
from Product p
where p.tenantId = :tenantId
  and p.active = true
```

(`tenantId` is a hypothetical property added to `Product` in a real application.)

The tenant parameter must be bound from a trusted security context. Even when the query cache key distinguishes parameters, omitting the tenant predicate is an **authorization and query semantics bug** that caching cannot fix.

### Tenant filters and cacheability

Hibernate filters, soft deletes, or security filters can affect query results. Query caching must interact properly with filter state; check version behavior, especially with native SQL, custom loaders, and cache region sharing.

## 39. Does the query cache store "raw SQL content"?

Do not imagine the query cache stores raw SQL text and an open JDBC `ResultSet`.

It stores a **reusable representation of result data**, alongside metadata required for lookup and freshness evaluation per Hibernate's design.

For entity queries, how entities are represented is the core focus of `FULL` / `SHALLOW`.

For scalars/tuples, values can be cached in corresponding representations.

Never store `ResultSet`, cursors, Connections, or Java Sessions for reuse.

### Do not inspect cache entries directly as a stable API

A cache provider may expose serialized objects inside regions, yet application logic should never read a query cache entry and cast it to Hibernate internal types. Internal classes and serialization formats can change across versions.

Use Hibernate Query APIs to run queries; use cache metrics and eviction APIs for management.

## 40. Cache layout and JVM memory

Signs `FULL` is proving expensive:

- Query cache regions consume much more heap/off-heap after enabling.
- GC time rises.
- Allocations/serialization bytes increase.
- Frequent cache evictions occur.
- Many query cache puts yet few hits.
- Throughput drops even though SQL count fell.

Signs `SHALLOW` is misfiring:

- High query cache hits yet SQL count remains high.
- Frequent L2 cache misses.
- DB shows many primary-key SELECTs right after cache hits.
- Latency rises from scattered loads.
- L2 region continuously evicts due to undersizing.

### Measure all three metric groups together

1. **Query cache:** hits, misses, puts, and invalidations/evictions if supported by provider.
2. **L2:** entity/collection cache hits/misses/puts per region.
3. **Database/JVM:** prepared statements, query latency, rows read, memory, GC.

A single metric is rarely enough to choose a layout.

## 41. Hibernate Statistics: reading query cache metrics

Enable statistics in test environments:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Obtain Hibernate `SessionFactory`:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();

long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();

long l2Hits = stats.getSecondLevelCacheHitCount();
long l2Misses = stats.getSecondLevelCacheMissCount();

long statements = stats.getPrepareStatementCount();
```

Getter names match modern Hibernate ORM; always verify Javadocs for your exact version.

### Calculating hit ratio

```java
long lookups = queryHits + queryMisses;

double queryHitRatio = lookups == 0
    ? 0.0
    : (double) queryHits / lookups;
```

Interpretation:

- High hit ratio with heavy DB SQL can indicate `SHALLOW` + L2 misses.
- Low hit ratio can indicate fragmented query keys or constant invalidation.
- Many puts with few hits can indicate wasted cache overhead.
- High L2 hit ratio with query cache misses still executes root SQL to find matching IDs.

### Beware global statistics

`Statistics` is `SessionFactory`-scoped and aggregates across concurrent requests. Never reset global stats in production to measure one concurrent request. In sequential integration tests, you can clear before each isolated scenario.

## 42. Experiment comparing `FULL` and `SHALLOW`

To know whether a layout helps, build a repeatable measurement:

### Dataset

- 1,000 active `Products`.
- Realistic `Category`/`Product` associations.
- Some `Products` with many attributes.
- With or without L2 cache depending on scenario.
- A query returning the same `Product` set across multiple Sessions.

### Trial A — `FULL`

1. Enable query cache.
2. Set `query_cache_layout=FULL` if supported by version.
3. Run the query once to warm up.
4. Close Session, open a new Session.
5. Re-run the query with identical parameters.
6. Record query hits, L2 hits/misses, SQL, cache entry size, GC, and latency.

### Trial B — `SHALLOW`

Repeat under identical conditions with `SHALLOW`. Run both variants:

- Sufficiently large L2, high hit rate.
- Partially evicted L2 or intentional misses.

### Trial C — `AUTO`

Repeat when `Product` is cacheable and when non-cacheable, verifying choices match expectations.

### Comparing results

| Criterion | FULL | SHALLOW | AUTO |
| --- | --- | --- | --- |
| Query cache hit/miss | Measure | Measure | Measure |
| L2 hit/miss | Measure | Measure | Measure |
| SQL after cache hit | Measure | Measure | Measure |
| Cached entry size | Measure | Measure | Measure |
| Latency p50/p95/p99 | Measure | Measure | Measure |
| JVM allocations/GC | Measure | Measure | Measure |
| Update/invalidation impact | Measure | Measure | Measure |

Do not pre-fill results like "`FULL` is always 0 SQL" or "`SHALLOW` always uses less total system memory"; those must be verified against your workload.

## 43. Why must tests open a new Session?

If running two queries back-to-back in the same Session:

```java
List<Product> first = query.list();
List<Product> second = query.list();
```

L1 Persistence Context already holds many `Products` from the first run. Even if the query cache returns IDs, Hibernate can pull entities from L1 without L2/DB, masking `SHALLOW`'s true behavior in a fresh request.

Better pattern:

```java
try (Session s1 = sf.openSession()) {
    s1.createQuery(hql, Product.class)
      .setCacheable(true)
      .getResultList();
}

try (Session s2 = sf.openSession()) {
    s2.createQuery(hql, Product.class)
      .setCacheable(true)
      .getResultList();
}
```

Transactions/read-only boundaries may be needed depending on config. Use identical parameters and ensure no invalidating writes occur between runs.

### Controlling cache warm/cold states

- New Session to eliminate L1 effects.
- Warm/cold L2 per test objective.
- Warm/cold query cache per test objective.
- Change only one variable at a time when comparing layouts.
- Measure outside JVM/JIT warm-up if conducting serious latency benchmarks.

## 44. Testing invalidation upon data modification

A test should prove the query cache does not return stale cached results after an ORM update affecting the dataset.

Scenario:

```text
T1: INSERT Product#11 active=true; commit.
T2: Cacheable query for active products; cache miss -> result includes #11.
T3: Identical query; cache hit.
T4: UPDATE Product#11 active=false via Hibernate; commit.
T5: Identical query in a new Session.
    -> Result no longer includes #11.
```

Measure:

- How query cache hits/misses/puts evolve.
- Whether the query is invalidated after T4.
- Whether SQL re-executes after the update.
- Whether returned data is accurate.

If the test misses the T4 update, inspect transaction boundaries, query spaces, timestamps region, cache provider, and the test Session's L1 cache.

### External SQL test

If there are writers outside Hibernate, add a scenario updating via the external mechanism and verify your designed application cache policy: evict/refresh, TTL, or orchestration. **Never treat this as automatic Hibernate-guaranteed behavior.**

## 45. Query cache with empty results

Suppose a query:

```hql
select p from Product p where p.sku = :sku
```

finds no `Product`.

An empty cached query result is still a query result and can be reused depending on the mechanism/provider.

This helps when the app repeatedly queries a non-existent key, yet carries risks:

- When a new `Product` is INSERTed, the cached empty result must invalidate properly.
- External writers can leave stale empty results if cache is unsynchronized.
- Query keys with widely varying SKU parameters fill the cache with rarely repeated misses.
- For natural-key lookups, the natural-id cache or direct lookup APIs may suit better than query caching depending on mapping.

Do not cache every negative lookup just because "empty results are tiny".

## 46. Query cache does not fix N+1 lazy associations

Query:

```java
List<Product> products = session.createQuery(
        "from Product p where p.active = true",
        Product.class
    )
    .setCacheable(true)
    .getResultList();

for (Product p : products) {
    System.out.println(p.getCategory().getName());
}
```

Even on a query cache hit, `category` can remain an uninitialized lazy proxy. Unless `Category` is L2 cached or pre-fetched, the loop can emit extra SELECTs.

This is **N+1 from the fetch plan**, not proof that the query cache is "broken".

Appropriate fixes:

- DTO projection selecting `category.name`.
- `JOIN FETCH` to-one when returning entities.
- `EntityGraph` per use case.
- Batch fetching for the association.
- L2 caching `Category` if the catalog is stable and hit rates warrant it.

A `FULL` layout on the `Product` query does not convert `LAZY` associations into fetched state.

## 47. Query cache and paginated collection fetching

A query like:

```hql
select distinct c
from Category c
left join fetch c.products
order by c.id
```

combined with `setFirstResult`/`setMaxResults` forces the provider to paginate in memory because to-many JOINs multiply SQL rows. Caching does not erase the flawed pagination design.

If a list API only needs Category ID/name and `productCount`, consider a DTO/aggregate query. If you must fetch Products for a page of Categories, paginate IDs first, fetch collections for that ID set, then map DTOs.

Do not turn on query caching with `FULL` layout merely to hide the cost of fetch-joining a high-cardinality collection.

## 48. Natural-id cache, entity cache, and query cache differ

Suppose `Product` has a unique SKU:

```java
@NaturalId
private String sku;
```

Hibernate supports natural-id caching under proper mapping and configuration. For highly repetitive SKU lookups, natural-id caching can fit better than creating a query cache entry per HQL parameter.

Differences:

- Natural-id cache maps a natural ID to an entity identifier.
- L2 entity cache stores entity state by ID.
- Query results cache stores results of general queries.

Do not force query caching as the sole solution for key lookups when Hibernate offers a specialized cache API.

## 49. When query caching is worth considering

Query caching is usually worth testing when:

- The query has low parameter variation.
- The result set remains stable for a substantial period.
- Many requests repeat equivalent queries.
- The underlying SQL is relatively expensive.
- Source data does not update too frequently.
- Cache regions have ample memory and properly configured timestamps.
- Metrics confirm reduced overall latency/DB load.

Examples:

- Active `Category` list.
- Rarely changing country or province/city code lists.
- A few fixed catalog filters.
- Finalized snapshot reports.
- Low-churn public info with a stable query shape.

## 50. When query caching is usually unsuitable

Query caching can be useless or harmful when:

- Text search uses wildly varying keywords.
- Deep pagination continuously shifts offsets.
- Source tables have high update rates.
- Queries are cheap and well-indexed in the DB.
- Results contain thousands of large entities/collections.
- `FULL` entries consume excessive memory and GC.
- `SHALLOW` triggers heavy entity reloads due to L2 misses.
- Multiple writers exist outside Hibernate with no invalidation policy.
- Queries touch sensitive data or need specialized strong consistency.
- Cache clusters cannot guarantee required timestamp metadata propagation.

**Do not cache queries just to achieve pretty hit ratios.** The goal is cutting total request cost while delivering correct results per freshness policy.

## 51. Hibernate upgrade risks

When upgrading Hibernate 5 → 6 or 6.4 → 6.5+, watch out for:

### 51.1. Entry layout changes

Hibernate 5 shallow and Hibernate 6.0–6.4 full have distinct memory profiles. Hibernate 6.5+ default `AUTO` can even produce different layouts between cacheable and non-cacheable entities.

### 51.2. Metadata/cache entry compatibility

There is no guarantee a newer version can deserialize cached query entries written by an older version in a shared cache. During rolling upgrades, check compatibility across Hibernate, cache provider, serialization, and cache namespaces.

Without explicit mixed-version support, plan to clear/rotate query regions before switching to a new layout.

### 51.3. Region names and configuration

Older guides used class-like region names; newer guides describe `default-query-results-region` and `default-update-timestamps-region`. Verify actual region names and TTL/eviction policies after upgrading.

### 51.4. Jakarta namespace

Hibernate 6 aligns with the Jakarta Persistence shift across many stacks (`jakarta.persistence.*` replacing `javax.persistence.*`). Package renames do not imply cache layout compatibility; they are two independent changes.

### 51.5. Query shape/fetch behavior

Even with unchanged HQL, SQL generation, fetch plans, entity materialization, and cache internals may differ. Regression-test data, SQL counts, and cache metrics on the target version.

## 52. Process for choosing a layout during an upgrade

A practical workflow:

1. Record Hibernate core version, Spring Boot version, and JPA/Jakarta namespace.
2. Identify the current provider/`RegionFactory` and cache modes.
3. Inventory all `cacheable` queries and query regions.
4. Classify queries: entity, collection fetch, scalar/DTO, aggregate.
5. Verify whether involved entities/collections are truly L2 cacheable.
6. Measure query cache hits/misses/puts and L2 hits/misses.
7. Measure executed SQL, memory, GC, and latency on representative workloads.
8. If upgrading 5 → 6, account for the shallow/full shift.
9. If upgrading 6.4 → 6.5+, test `AUTO` first, then deliberately benchmark `FULL`/`SHALLOW`.
10. Plan cache clear/region rotation for migration if formats are incompatible.
11. Audit timestamp region policies, especially cluster replication/eviction.
12. Regression-test results after INSERT/UPDATE/DELETE and external writes.
13. Base rollout/rollback plans on metrics, not merely whether the app boots.

Although a layout name looks like a minor detail, it changes cache object sizes and state reload counts, so treat it as an operational/performance decision.

## 53. Common mistakes

### Mistake 1: believing the query cache always stores only IDs

Accurate for Hibernate 5 and `SHALLOW`, but wrong if Hibernate 6.x uses `FULL`.

**Fix:** verify version and layout before concluding.

### Mistake 2: believing the query cache always contains full entities

Wrong for Hibernate 5 or 6.5+ `SHALLOW`/`AUTO` on cacheable entities.

**Fix:** distinguish cache layout generations.

### Mistake 3: using `query_cache_layout` in Hibernate 6.2

The layout setting was introduced in 6.5.

**Fix:** use only on supported versions; do not assume older versions understand it.

### Mistake 4: confusing query cache with L2 entity cache

Query cache stores query results; L2 stores entity/collection state.

**Fix:** measure metrics separately and remember `SHALLOW` requires L2.

### Mistake 5: seeing query cache hits and assuming zero SQL

With `SHALLOW` and L2 misses, SELECTs by ID still occur.

**Fix:** measure SQL count and L2 misses alongside query hits.

### Mistake 6: enabling `use_query_cache` without marking queries cacheable

Queries do not cache automatically by default.

**Fix:** call `setCacheable(true)` or use the appropriate hint.

### Mistake 7: failing to configure a cache provider

Setting properties without a proper `RegionFactory`/provider keeps query caching from working as expected.

**Fix:** verify dependencies, `RegionFactory`, and live regions.

### Mistake 8: giving the timestamps region a short TTL

This can compromise staleness metadata durability.

**Fix:** avoid ordinary time/size eviction on the timestamps region per Hibernate guidance.

### Mistake 9: using LRU for timestamps

Hibernate docs advise against LRU eviction for the timestamps region.

**Fix:** configure the timestamps region separately with an appropriate policy.

### Mistake 10: using `SHALLOW` while L2 constantly misses

Query cache stores IDs, then Hibernate SELECTs tons of entities.

**Fix:** improve L2 effectiveness, test `AUTO`/`FULL`, or stop caching the query.

### Mistake 11: using `FULL` for massive result sets

Entries grow huge, spiking memory and GC.

**Fix:** narrow query shapes, use projections, tune TTL/region sizes, and benchmark.

### Mistake 12: treating `AUTO` as runtime hit-ratio auto-tuning

`AUTO` decides by cacheability, not by continuously adjusting to runtime hit ratios.

**Fix:** decide overrides based on benchmarks.

### Mistake 13: adding `@QueryCacheLayout` and assuming caching is active

The annotation only adjusts layout once query caching is in use.

**Fix:** you still need global enablement, a provider, and cacheable queries.

### Mistake 14: treating internal cache provider objects as a stable API

Internal entry/key formats can change.

**Fix:** rely on Hibernate query APIs and metrics.

### Mistake 15: changing layout while retaining old cached entries

Mixed versions can trigger incompatibilities.

**Fix:** plan cache migration and namespace/region rotation.

### Mistake 16: caching search queries with nearly unique keywords

Many entries, minimal reuse.

**Fix:** only cache queries with parameter locality and repetition.

### Mistake 17: ignoring pagination in cache key fragmentation

Every page creates a distinct entry.

**Fix:** track hit ratios per query and page, not just per endpoint.

### Mistake 18: forgetting invalidation for external SQL

Hibernate does not automatically detect changes from external writers.

**Fix:** establish eviction/refresh policies or bypass cache where needed.

### Mistake 19: assuming custom query regions avoid table-level invalidation

Timestamps still operate by query spaces.

**Fix:** account for coarse invalidation and table update rates.

### Mistake 20: using cache to mask an N+1 query

Lazy associations can still trigger secondary SELECTs.

**Fix:** fix fetch plans/projections first.

### Mistake 21: measuring cache hits within a single Session

L1 can hide L2 misses.

**Fix:** test across independent Sessions.

### Mistake 22: looking only at query hit ratio

Hides L2 miss costs, byte sizes, and GC.

**Fix:** inspect SQL, L2 metrics, memory, and latency.

### Mistake 23: using query cache for strongly consistent inventory checks

Caches have their own transaction/invalidation semantics and do not replace DB locks/version checks.

**Fix:** use proper transaction/concurrency controls.

### Mistake 24: sharing caches across wrong tenants

Risks cross-tenant data leakage.

**Fix:** use proper Hibernate multi-tenancy, tenant predicates, and namespace policies.

### Mistake 25: dumping all report results into one region

A single heavy report can evict useful catalog results.

**Fix:** assign regions by workload and monitor memory/invalidation.

### Mistake 26: choosing `FULL`/`SHALLOW` without checking fetch joins

Join-fetched collections have different materialization costs than simple entities.

**Fix:** measure fetched collections, L2 cache, and SQL counts.

## 54. Lab 1: identifying your version

In your project, find the `hibernate-core` version actually loaded at runtime (not just directly declared in Gradle/Maven).

Classify:

- 5.x: classic shallow behavior.
- 6.0–6.4: full behavior of that line.
- 6.5+: layout property and annotation available.
- 7.x: consult User Guide/Javadocs for your exact running version.

Never copy configuration before confirming resolved dependencies.

## 55. Lab 2: enabling query cache and marking a query

Design a small catalog query whose results change rarely.

```java
List<Product> products = session.createQuery(
        "from Product p where p.active = :active",
        Product.class
    )
    .setParameter("active", true)
    .setCacheable(true)
    .setCacheRegion("catalog.active-products")
    .getResultList();
```

Run across two independent Sessions and observe query cache hits/misses. Record parameters, region name, and emitted SQL.

## 56. Lab 3: `SHALLOW` + L2 hit

On Hibernate 6.5+:

```properties
hibernate.cache.query_cache_layout=SHALLOW
```

Enable L2 for `Product` with an appropriate cache concurrency strategy. Warm the query cache and L2; re-run the same query in a new Session. Measure SELECTs and L2 hits.

Then intentionally evict `Product` L2 state via the appropriate API/cache policy while preserving the query cache entry if possible; re-run and compare SQL counts.

## 57. Lab 4: `FULL` vs. `SHALLOW`

Keep the same dataset and query; run `FULL` and `SHALLOW` in turn.

Build a table:

| Test | Query hits | L2 misses | SQL count | Query region bytes |
| --- | ---: | ---: | ---: | ---: |
| FULL | Measure | Measure | Measure | Measure |
| SHALLOW | Measure | Measure | Measure | Measure |

Explain why query hits match while SQL and memory can differ.

## 58. Lab 5: `AUTO` and cacheable entities

On Hibernate 6.5+, set:

```properties
hibernate.cache.query_cache_layout=AUTO
```

Test `Product` with and without L2 cache mapping. Use profiling/metrics to verify behavior matches `SHALLOW`/`FULL` expectations by cacheability.

## 59. Lab 6: join-fetched collection

Create a `Category` with 5 `Products` and run:

```hql
select distinct c
from Category c
left join fetch c.products
where c.id = :id
```

Enable query cache; compare `FULL`/`SHALLOW` on 6.5+ with L2 collection/entity caches toggled on/off. Confirm the association remains initialized per fetch semantics, even though actual SQL may differ.

## 60. Lab 7: invalidation

1. Cache the active `Product` query.
2. Re-run to observe a hit.
3. Update a `Product` via ORM in a new transaction.
4. Re-run the query from a new Session.
5. Verify results and cache metrics.
6. Explain why updating a `Product` outside the result set can still invalidate a query backed by `products`.

## 61. Lab 8: cache key fragmentation

Test a query with `:keyword` and pagination `offset`:

- 1 keyword, same page, repeated 100 times.
- 100 keywords, once each.
- Same keyword, 100 different pages.

Compare puts/hits/misses, query region size, and total latency. Explain why identical request counts produce wildly different cache efficiency.

## 62. Lab 9: DTO projection

Create `ProductCard` and a `select new ...` query selecting only ID, name, and price. Compare:

- `FULL` entity query.
- `SHALLOW` + L2 entity query.
- Cacheable DTO query.

Measure bytes, SQL, and materialization overhead. Comment on why projection and cache layout are separate decisions.

## 63. Lab 10: timestamp region policy

In your cache provider, inspect:

- Actual timestamps region name.
- TTL and eviction policy.
- Query results TTL.
- Cluster replication settings.
- After-commit timestamp update handling.

Ensure the timestamps region is not configured with a short TTL or LRU like ordinary result regions.

## 64. Lab 11: version upgrade

Build an upgrade checklist from Hibernate 5.x or 6.2 to 6.5+/7.x:

- Review shallow/full/auto changes.
- Review region names and provider dependencies.
- Plan region rotation/eviction on format changes.
- Compare SQL counts, GC, cache bytes, and hits/misses.
- Test external writes and transaction invalidation.

## 65. Self-check questions

**1. How does the query cache differ from L1?**

L1 manages entities within a single Session; the query cache stores results of cacheable queries reused across Sessions per provider/config.

**2. How does the query cache differ from the L2 entity cache?**

Query cache answers a query with a set of parameters; L2 stores entity/collection state by cache key.

**3. Does the query plan cache store data rows?**

No. It serves query parsing/compilation and does not replace the query results cache.

**4. Does setting `hibernate.cache.use_query_cache=true` cache every query?**

No. Specific queries must still be marked cacheable.

**5. Which entity representation did Hibernate 5 generally use?**

Shallow/identifier representation.

**6. What changed in Hibernate 6.0–6.4?**

Switched to full entity/collection fetched state in the query cache for better re-materialization, trading off higher memory usage.

**7. Which version introduced `hibernate.cache.query_cache_layout`?**

Hibernate 6.5.

**8. What is the default layout value starting in Hibernate 6.5?**

`AUTO`.

**9. When does `AUTO` choose `SHALLOW`?**

When the entity/collection is configured L2-cacheable per Hibernate rules.

**10. When does `AUTO` choose `FULL`?**

When the entity/collection is not L2-cacheable.

**11. What does `SHALLOW` store?**

Entity/collection identifiers instead of full fetched state, plus required metadata where applicable.

**12. What does `FULL` store?**

Fetched entity/collection data needed to re-materialize the cached query result.

**13. When is `SHALLOW_WITH_DISCRIMINATOR` useful?**

When retaining concrete subtype info for polymorphic entities avoids extra subtype-resolution queries.

**14. Why can a query cache hit still emit SQL?**

Under `SHALLOW`, Hibernate may need to load entity/collection state if absent from L1/L2.

**15. Does a `FULL` query cache automatically load all lazy associations?**

No. It keeps fetched state per query without turning the whole lazy graph eager.

**16. Does `@QueryCacheLayout` enable query caching?**

No. It only configures how entities/collections are laid out inside cached query results when query caching is active.

**17. What is the timestamps region used for?**

Holding metadata on query-space modifications to detect whether cached query results are stale.

**18. Why should you avoid TTL/LRU eviction on the timestamps region?**

Because losing invalidation metadata prevents accurately judging freshness of cached query results.

**19. Is query cache invalidation usually row-level or table/query-space-level?**

Usually query-space-level (coarse-grained); an update to the same table can invalidate multiple results.

**20. Do external SQL updates automatically invalidate the query cache?**

Not guaranteed. Appropriate synchronization/eviction is required.

**21. Why shouldn't every keyword search be cached?**

Each parameter set creates a separate entry rarely reused, lowering the hit ratio.

**22. Does pagination affect query cache keys?**

Yes: different offsets/limits represent distinct result sets.

**23. Is a scalar `count(p)` query cached as Product IDs?**

No; scalar aggregate results are cached as result values, distinct from entity/collection representations.

**24. Does putting queries in separate regions prevent one Product update from invalidating both Product queries?**

Not necessarily; timestamp invalidation still works by query spaces.

**25. When upgrading Hibernate 5 → 6, what is most important to measure?**

Memory/cache size, GC, SQL count, and query result re-materialization caused by shallow → full.

**26. Why must tests open new Sessions?**

L1 in the same Session can mask L2 misses and per-ID SELECTs under `SHALLOW`.

**27. Why can't decisions rely solely on query cache hit ratio?**

Because `SHALLOW` can hit the query cache while still emitting SQL; you need L2 metrics, DB calls, memory, and latency.

**28. Does the query cache replace authorization/tenant isolation?**

No. Data and cache keys must honor tenant/security scopes; queries must still enforce access filters.

**29. Does the query cache replace transaction isolation?**

No. Cache consistency depends on provider/invalidation and does not guarantee isolation properties.

**30. When should you stop caching a query?**

When query keys rarely repeat, data updates constantly, or cache churn/memory/extra SQL outweigh measurable benefits.

## 66. Core takeaways

- **The query cache stores query results**, L2 stores entity/collection state, L1 belongs to the Persistence Context, and the query plan cache stores compiled query plans.
- **Hibernate 5.x uses classic shallow representation**, **Hibernate 6.0–6.4 switched to `FULL`**, and **Hibernate 6.5+ allows choosing layouts**, defaulting to `AUTO`.
- **`FULL`** stores fetched entity/collection state, avoiding secondary loads at the cost of memory/GC.
- **`SHALLOW`** stores IDs/owner keys; effective when L2 hit rates are high, though query hits can still emit SQL.
- **`SHALLOW_WITH_DISCRIMINATOR`** assists certain polymorphic entity queries.
- **`AUTO`** chooses `SHALLOW` for L2-cacheable entities/collections and `FULL` for non-cacheable ones; it does not dynamically tune itself by runtime hit ratio.
- **`hibernate.cache.query_cache_layout` and `@QueryCacheLayout` exist only in Hibernate 6.5+**; never apply them blindly to 5.x/6.2.
- **Query caching needs global enablement + provider + per-query opt-in**, not just a layout annotation.
- **The query results region and update timestamps region have different roles**; timestamps must not undergo ordinary time/size eviction.
- **Query-space invalidation** causes cache churn on heavily written tables.
- **Cache keys distinguish query, parameters, pagination, and context**, so keyword searches or deep pagination usually reuse poorly.
- **A query cache hit does not prove SQL is zero**, especially with `SHALLOW` and L2 misses.
- **DTO/scalar projections and strong fetch plans** often deliver greater value than caching entire entity graphs.
- **Do not use query caching for strongly consistent data** without assessing transaction/cache provider/cluster semantics.
- **Version upgrades require checking cached entry compatibility, region names, and benchmarks**, not merely verifying startup.
- **Measure query hits, L2 hits, SQL count, memory, GC, and latency together** before picking `FULL`/`SHALLOW`/`AUTO`.

The main takeaway is that **the query cache does not have a single fixed data layout across all Hibernate versions**. Understanding whether Hibernate stores **identifiers** or **fetched state** lets you pick a layout suited to L2, control cache overhead, and avoid falsely assuming a query cache hit means zero SQL. Effective design always starts from query patterns, data volatility, and verification on your actual Hibernate version, provider, and workload.

---

## Official references

1. [Hibernate ORM 6.5 Migration Guide — Configurable Query Cache Layout](https://docs.hibernate.org/orm/6.5/migration-guide/) — documents the `SHALLOW` (Hibernate 5) → `FULL` (6.0) shift and configurable `AUTO`/`FULL`/`SHALLOW` in 6.5+.
2. [Hibernate ORM 6.5 Javadocs — CacheLayout](https://docs.hibernate.org/orm/6.5/javadocs/org/hibernate/annotations/CacheLayout.html) — `AUTO`, `SHALLOW`, `SHALLOW_WITH_DISCRIMINATOR`, `FULL`.
3. [Hibernate ORM 7.2 User Guide — Caching / Query cache layout](https://docs.hibernate.org/orm/7.2/userguide/html_single/#caching-query) — query result cache, regions, timestamps, and layout descriptions in Hibernate 7.x.
4. [Hibernate ORM 5.0 User Guide — Caching](https://docs.hibernate.org/orm/5.0/userguide/html_single/chapters/caching/Caching.html) — reference for legacy cache behavior and region naming.

During implementation, prioritize documentation for your exact **minor/patch version**, rather than projecting one Hibernate generation's behavior onto every other generation.
