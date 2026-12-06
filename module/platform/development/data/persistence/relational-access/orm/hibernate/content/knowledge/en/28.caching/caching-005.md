# Query Cache Differs from Caching an Entire Entity Graph in Hibernate

A Hibernate query may return a list of `Product` entities, where each product references a `Category`, has many `Review` items, and links to a `Supplier`. When **query cache** is enabled, many developers infer: "Hibernate cached the query fetching products, so next time all details of the products, categories, reviews, and suppliers are already in the cache."

That inference **is wrong**.

**The query cache stores the result of a query execution under a cache key.** Depending on version and configuration, the stored result can consist of **entity/collection identifiers** or **the full state of entities/collections actually fetched by that query**. However, it **does not traverse and copy the entire object graph** from the root entity across all associations—especially unloaded `LAZY` relationships.

For example:

```java
List<Product> products = session.createSelectionQuery(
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

for (Product product : products) {
    System.out.println(product.getName());
}
```

The next run can **hit the query cache**, skipping the SQL query that filters products. Yet if the code subsequently calls:

```java
for (Product product : products) {
    System.out.println(product.getCategory().getName());
    System.out.println(product.getReviews().size());
}
```

Hibernate **may still need extra SELECTs** to initialize `category` or `reviews` if they were not fetched and are absent from caches that can serve those loads.

This lesson explains the relationship between **persistence context (first-level cache)**, **second-level entity/collection cache**, and **query results cache**, how Hibernate 6.x changed result storage layouts, staleness checking mechanisms, and how to measure real effectiveness instead of looking at a single "query cache hit" counter.

---

## 1. Three cache types often confused with one another

In Hibernate, distinguish at least three layers:

1. **First-level cache (L1)**: the persistence context of an individual `Session`/`EntityManager`.
2. **Second-level cache (L2)**: an entity/collection state cache shared across `SessionFactory` scope per provider configuration.
3. **Query cache**: a cache storing query results for queries explicitly marked cacheable.

Additionally, an application may have an **application cache** like a Redis DTO cache or HTTP response cache; that is a separate layer and not equivalent to Hibernate's query cache.

```mermaid
flowchart TD
    A["Application: runs HQL / Criteria"] --> B["Persistence Context - L1"]
    A --> C{"Is query cache valid?"}
    C -- "Hit" --> D["Cached query result / row data"]
    C -- "Miss or stale" --> E["Execute SQL query on DB"]
    E --> F["Store result in query region"]
    F --> D
    D --> G{"Need to materialize entity / association?"}
    G --> B
    G --> H["Entity / Collection L2 cache"]
    H --> I{"L2 hit?"}
    I -- "Yes" --> J["Hydrate entity / collection"]
    I -- "No" --> K["Additional SELECT from database"]
    K --> J
    J --> B
```

This diagram is a **conceptual model**, not a mandatory step-by-step sequence for every query: internal execution depends on cache layout, association fetch plan, L1 state, second-level cache, and Hibernate version. Notably, when the query cache uses the `FULL` layout, fetched entity/collection data can be materialized directly from the query cache without consulting L2 or the DB for those fields.

### 1.1. Quick comparison table

| Aspect | L1 / persistence context | L2 entity/collection cache | Query cache |
|---|---|---|---|
| Scope | One `Session`/`EntityManager` | Multiple sessions sharing a `SessionFactory` | Multiple query executions per region |
| Primary unit | Managed entity instance + state | Entity ID or collection role + owner key | Query key and corresponding result |
| Activation | Default | Needs provider + eligible mapping/policy | Requires enabling query cache and opt-in per query |
| Repeating same query | Can reuse managed instances | Can serve entity/collection data | Can skip re-running original SQL query |
| Auto-caches all LAZY relations? | No | No | No |
| Dirty checking | Yes, for managed entities | Not where dirty checking happens | Not where dirty checking happens |
| Lifetime | Persistence context lifecycle | Per cache policy/region | Per validity, timestamps, and region policy |
| Data shared across transactions | Not directly | Yes, per consistency strategy | Yes, per query cache policy |

**Key point:** the query cache optimizes **query execution**; it is not a feature that freezes any arbitrary object graph into an immutable offline snapshot.

## 2. Example model: Product, Category, Review, Supplier

Suppose a catalog has the following model:

```mermaid
classDiagram
    class Product {
        Long id
        String name
        boolean active
        Category category
        Supplier supplier
        List~Review~ reviews
    }
    class Category {
        Long id
        String name
    }
    class Supplier {
        Long id
        String name
    }
    class Review {
        Long id
        int rating
        Product product
    }
    Product "0..*" --> "1" Category
    Product "0..*" --> "1" Supplier
    Product "1" --> "0..*" Review
```

Simplified mapping:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    private String name;
    private boolean active;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "supplier_id")
    private Supplier supplier;

    @OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
    private List<Review> reviews = new ArrayList<>();

    protected Product() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public Category getCategory() { return category; }
    public Supplier getSupplier() { return supplier; }
    public List<Review> getReviews() { return reviews; }
}

@Entity
@Table(name = "categories")
public class Category {
    @Id
    private Long id;
    private String name;

    protected Category() {}

    public String getName() { return name; }
}

@Entity
@Table(name = "suppliers")
public class Supplier {
    @Id
    private Long id;
    private String name;

    protected Supplier() {}

    public String getName() { return name; }
}

@Entity
@Table(name = "reviews")
public class Review {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Product product;

    private int rating;

    protected Review() {}
}
```

Each public class/enum belongs in its own file in practice; imports, setters, and business methods are omitted. `LAZY` associations are explicitly declared to emphasize that **fetching `Product` does not mean `Category`, `Supplier`, and `Reviews` were fetched**.

A query selecting only products:

```java
select p
from Product p
where p.active = true
order by p.id
```

contains no `JOIN FETCH` clause. Depending on configuration and query plan, Hibernate can materialize `Product` while leaving associations uninitialized.

## 3. What does the query cache actually store?

First, the query cache needs **query inputs** and **returned results**.

A conceptual cache key may include:

```text
Query / SQL plan:
    select p from Product p
    where p.active = :active order by p.id

Bound parameters:
    active = true

Row selection:
    firstResult = 0
    maxResults = 20

Other execution context:
    relevant filters / tenant / query options
```

Exact internal query key components vary across Hibernate versions. Do not use this illustrative list to write custom cache key logic replacing Hibernate.

The stored result can be:

- Selected scalar/tuple values.
- Values of a projection supported for caching by Hibernate.
- For entity/collection results: **IDs or fetched data**, depending on the query cache layout and Hibernate release.

The crucial rule is that **the query cache stores what the query defined as its result/fetched data**, without walking every `LAZY` association getter to expand it into an entire graph.

### 3.1. Caching the query and caching the entity are two separate steps

A query:

```java
select p
from Product p
where p.active = true
```

returns matching `Product` entities. Caching the query helps Hibernate avoid re-running that filter query. When materializing `Product` from a cached result, Hibernate can:

- Reuse an instance already in L1.
- Read entity state from L2 if the layout/reference applies.
- Restore `Product` data already contained in a `FULL` query result.
- Read the database by ID if the cache holds only IDs and state is absent from L1/L2.

At the same time, `product.getReviews()` can remain an uninitialized lazy collection.

### 3.2. Caching a list of IDs is not caching a full list of objects

Imagine the query cache holds:

```text
Query key: active=true, page=0, size=3
Result references: [Product#10, Product#20, Product#30]
```

This is an example of the `SHALLOW` format. It tells Hibernate **which three products matched the query**, without providing their names, prices, categories, or review text unless those details exist in their respective caches.

Hibernate needs a **materialization** step to return `Product` Java objects. In a `FULL` layout version, part or all of the state of fetched results can be stored inside the query region itself, yet it still does not automatically expand every lazy association.

## 4. Crucial point: query cache layout changed between Hibernate 5 and 6

Do not teach an absolute rule that "Hibernate query cache only stores entity IDs". That **changed across releases**.

Per the Hibernate ORM 6.5 Migration Guide:

| Hibernate release | Query cache layout for entities/collections | Consequence |
|---|---|---|
| Hibernate 5.x and earlier | Generally `SHALLOW` style | Query results use identifiers; entity state comes from L1/L2/DB |
| Hibernate 6.0–6.4 | Switched to `FULL` storage for fetched entity/collection data | Can re-materialize join-fetched data from query cache at higher memory cost |
| Hibernate 6.5+ | Configurable `AUTO`, `FULL`, `SHALLOW`, `SHALLOW_WITH_DISCRIMINATOR` | Pick trade-offs based on L2 cacheability and workload traits |

### 4.1. What does `FULL` mean?

`FULL` means the query cache stores **the full state of entities or collections fetched in the query result** in the structure Hibernate needs to re-materialize them.

Example:

```java
select p
from Product p
join fetch p.category
where p.active = true
```

Under `FULL`, the `Product` and `Category` data **fetched by the query** can reside in the cached result, helping Hibernate avoid re-reading that data from the database on a valid cache hit.

However:

```java
p.getReviews()
p.getSupplier()
```

are not guaranteed to be loaded merely because the query cache is `FULL`. If the query did not fetch `Reviews` or `Supplier` and the mapping remains `LAZY`, they do not automatically join the stored "whole graph".

**`FULL` is a layout for fetched query results, not a `deepCloneEntireObjectGraph()` directive.**

### 4.2. What does `SHALLOW` mean?

`SHALLOW` stores the entity identifier or collection owner key, along with necessary metadata where applicable. Hibernate then looks up object state in L1/L2 or reads from the database.

Advantages:

- Smaller query region footprint.
- Less duplication of data between the query region and L2 entity/collection regions.
- Fits well when entity/collection L2 cache hit rates are very high.

Disadvantages:

- When L2 lacks entries or entities are uncached, a query hit can trigger many SELECTs by ID.
- Can exhibit **query cache hits yet high total DB SELECT counts**.

### 4.3. `SHALLOW_WITH_DISCRIMINATOR`

For polymorphic queries, knowing an entity ID without its subtype/discriminator may force the ORM to query extra tables to determine the proper class/entity.

`SHALLOW_WITH_DISCRIMINATOR` stores the identifier along with the discriminator where needed, avoiding expensive subtype resolution queries on L2 misses. It does not mean caching the entire inherited graph.

### 4.4. `AUTO` since Hibernate 6.5

From Hibernate ORM 6.5 onward, the setting:

```properties
hibernate.cache.query_cache_layout=AUTO
```

selects the layout:

- `SHALLOW` for entities/collections configured as second-level-cacheable.
- `FULL` for entities/collections not second-level-cacheable.

This is a heuristic: when an entity has L2 caching, the query result only needs to keep IDs and leverage L2; without L2 caching, storing full fetched state avoids re-loading entities by ID.

You can specify explicitly:

```properties
hibernate.cache.query_cache_layout=FULL
```

or:

```properties
hibernate.cache.query_cache_layout=SHALLOW
```

Do not use this setting on Hibernate 6.4 or earlier if that release does not support it. Even on 6.5+, the configuration must align with your provider and real cache hit patterns.

### 4.5. `@QueryCacheLayout` per entity/collection

Starting in Hibernate 6.5, there is a Hibernate-specific annotation:

```java
import org.hibernate.annotations.CacheLayout;
import org.hibernate.annotations.QueryCacheLayout;

@Entity
@QueryCacheLayout(layout = CacheLayout.SHALLOW)
public class Product {
    @Id
    private Long id;
}
```

It can be applied on a class or persistent collection attribute per the API to adjust the layout used when stored in the query cache.

**Important:** `@QueryCacheLayout` only chooses *how an entity/collection is represented in the query cache*. It does not enable `hibernate.cache.use_query_cache`, does not make any query `cacheable`, does not enable L2 caching for the entity, and does not govern the fetch plan.

### 4.6. Summary on layout

A statement true across all versions:

> **Query caching does not mean caching an entire object graph.** It caches results according to the query plan/fetch plan; entity/collection data representation can be `FULL` or `SHALLOW` depending on Hibernate version and configuration.

Therefore, when debugging or tuning caches, know your exact Hibernate version before concluding whether a query hit triggers entity SELECTs by ID.

## 5. Enabling query cache: configure and mark queries

The query cache is not enabled globally by default. Basic configuration:

```properties
hibernate.cache.use_query_cache=true
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.cache.use_query_cache=true
```

You need a compatible Hibernate cache region provider. For example, with Hibernate JCache integration, add the `hibernate-jcache` dependency and an actual JCache provider, then specify the region factory for your version:

```properties
spring.jpa.properties.hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.use_query_cache=true
```

This is an **illustrative configuration**, incomplete without provider-specific caches, TTL/eviction, dependency versions, and consistency strategy. Do not deploy to production without configuring regions per data policy and measuring impact.

### 5.1. Global enablement does not cache every query

`hibernate.cache.use_query_cache=true` only activates the infrastructure. Each query intending to use the query cache must opt in.

Hibernate native:

```java
List<Product> result = session.createSelectionQuery(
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

You can specify a region:

```java
List<Product> result = session.createSelectionQuery(
        "from Product p where p.active = :active order by p.id",
        Product.class
    )
    .setParameter("active", true)
    .setCacheable(true)
    .setCacheRegion("catalog.active-products")
    .getResultList();
```

A query that does not call `setCacheable(true)` is not automatically placed into the query cache simply because `Product` has `@Cacheable`.

### 5.2. JPA query hint

Using `EntityManager`:

```java
List<Product> result = entityManager.createQuery(
        """
        select p
        from Product p
        where p.active = :active
        order by p.id
        """,
        Product.class
    )
    .setParameter("active", true)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

The `org.hibernate.cacheable` hint is **Hibernate-specific**, not a standard JPA query hint. When `HibernateHints.HINT_CACHEABLE` is available in your release, using the constant prevents typos.

### 5.3. Spring Data JPA query hints

Example:

```java
@Query("""
    select p
    from Product p
    where p.active = true
    order by p.id
    """)
@QueryHints(
    @QueryHint(
        name = "org.hibernate.cacheable",
        value = "true"
    )
)
List<Product> findActiveProductsCached();
```

This is a Spring Data JPA + Hibernate example requiring imports for `org.springframework.data.jpa.repository.Query`, `QueryHints`, and `jakarta.persistence.QueryHint`. Depending on repository infrastructure, transaction/cache modes can still affect cache reads/writes. Do not confuse Spring Cache `@Cacheable` with JPA `@Cacheable` or Hibernate query hints.

## 6. L2 entity cache: storing data by entity identity

The second-level entity cache stores entity state by identifier key, not by the original query.

Example:

```java
import jakarta.persistence.Cacheable;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Table(name = "products")
@Cacheable
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.products"
)
public class Product {
    @Id
    private Long id;

    private String name;
    private boolean active;
}
```

With a suitable provider and cache config, entity `Product` ID 10 can have a cache entry matching `Product#10`'s persistent state. Calling `session.find(Product.class, 10L)` in a new Session can obtain state from L2 rather than the DB.

Jakarta Persistence `@Cacheable` marks entity cacheability; Hibernate `@Cache` specifies usage strategy and region. Configuration details can differ based on `shared-cache-mode` and Hibernate/cache provider versions.

### 6.1. Entity cache does not cache all associations

`Product` has:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Category category;
```

`Product`'s L2 entry can store the association key/mapping value needed, yet **that does not mean the entire `Category` entity state is embedded inside `Product`'s entry**. `Category` is generally materialized as a separate entity with its own identity via L1/L2/DB.

If `Category` is also cacheable, there can be a separate L2 entry for `Category#5`. If uncached, accessing `category.getName()` may emit a SELECT.

### 6.2. Choose concurrency strategy according to data

Some Hibernate options:

- `READ_ONLY`: suitable for truly immutable data or data never updated through the ORM.
- `READ_WRITE`: suitable for mutable data needing the provider's cache consistency strategy.
- `NONSTRICT_READ_WRITE`: consider when a stale data window is tolerated and updates are infrequent.
- `TRANSACTIONAL`: requires a suitable supporting provider and environment.

Do not pick `READ_ONLY` for a frequently updated `Product` just to score pretty cache hit benchmarks. Cache consistency is a business decision, not just performance.

## 7. L2 collection cache differs from entity cache and query cache

A `Product` has a `reviews` collection:

```java
@OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
private List<Review> reviews = new ArrayList<>();
```

The `reviews` collection has a **collection role** such as `Product.reviews` and an **owner key** which is the Product ID. Hibernate can cache collection role data by owner ID if supported by the mapping and provider.

To cache the collection:

```java
@OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product-reviews"
)
private List<Review> reviews = new ArrayList<>();
```

For entity-element collections, the collection cache usually stores collection membership/element identifiers, **not the full persistent state of every `Review` entity**. If `Review` is accessed to read rating/text and the `Review` entry is absent from L1/L2, Hibernate may still have to SELECT each `Review` or use a batch plan.

### 7.1. Collection cache serves a different goal than query cache

- Query cache: "What is the list of Product IDs/rows matching `active=true`?"
- Collection cache: "Which Review identifiers belong to `Product#10`?"
- Entity cache: "What state does `Review#101` have?"
- L1: "In this Session, which managed object represents `Review#101`?"

These are four distinct questions, so combining cache regions must follow what data is actually requested.

### 7.2. Collection caching does not automatically eliminate N+1

Suppose a query returns 50 products. A screen runs:

```java
for (Product product : products) {
    for (Review review : product.getReviews()) {
        System.out.println(review.getRating());
    }
}
```

If the collection cache misses and the `Review` entity cache misses, Hibernate can emit many SELECTs. Configure `@BatchSize` or `FetchMode.SUBSELECT` for collections, use controlled query fetch plans, or use a DTO projection when only counts or aggregated ratings are needed.

Caching the `Product` query does not fix this N+1 pattern on its own.

## 8. Three scenarios: same cache hit, different SQL

Suppose the cacheable `Product` query already ran at least once, and the query result entry is still valid.

### 8.1. Case A — `SHALLOW`, no L2 entries

The query cache holds references:

```text
Active Product query result:
[Product#10, Product#20, Product#30]
```

On the next request, Hibernate finds the ID list in the query cache and **avoids re-running the SQL `where active = true`**. However, the `Product` objects are not yet in L1, and L2 holds no corresponding state.

Hibernate may need:

```sql
SELECT ... FROM products WHERE id = 10;
SELECT ... FROM products WHERE id = 20;
SELECT ... FROM products WHERE id = 30;
```

In practice it may batch-load or optimize per plan/version, yet the lesson is that **a query cache hit does not guarantee zero SQL statements**.

If the original SQL was a single query returning three rows, and the shallow result triggers multiple SELECTs by ID, total performance can be **worse than not caching the query**.

### 8.2. Case B — `SHALLOW` combined with L2 entity cache

Suppose the cache result still holds `[Product#10, Product#20, Product#30]`, and L2 holds state for `Product#10`/`#20`/`#30`.

On query hit:

1. Query cache returns the list of identities.
2. Hibernate looks up entities in L1 or L2.
3. L2 hits supply `Product` state.
4. No need to re-run the root query.
5. `category`/`reviews` associations still load per fetch plan when accessed.

This is where the shallow layout works well: small query result entries, high entity cache hit rate, and association requests optimized independently.

### 8.3. Case C — `FULL` with fetched data

Suppose the query is:

```java
select p
from Product p
join fetch p.category
where p.active = true
order by p.id
```

and the query cache layout is `FULL` for fetched entities/collections.

On a valid cache hit, Hibernate can materialize the fetched `Product` and `Category` from query result data without re-querying those parts.

However:

- `p.reviews` can still be `LAZY` and unloaded.
- `p.supplier` can still be `LAZY` and unloaded.
- Further associations on `Category` (e.g., `parentCategory`) are also not guaranteed present.
- The cached result may duplicate `Category` data when multiple products share the same category.
- Cached result size can grow substantially.

**`FULL` restores what the query fetched; it does not turn an unbounded graph into a cached snapshot.**

## 9. Query cache does not replace fetch plans

A fetch plan decides **which associations are loaded**; the query cache decides **whether that query result can be reused**. These are two independent optimization axes.

### 9.1. `JOIN FETCH`

```java
List<Product> products = session.createSelectionQuery(
        """
        select p
        from Product p
        join fetch p.category
        where p.active = true
        order by p.id
        """,
        Product.class
    )
    .setCacheable(true)
    .getResultList();
```

This query asks to fetch `Category`. `Reviews` were not requested. The query cache stores data for the fetched result per the active layout; it does not implicitly "fetch reviews too".

### 9.2. `EntityGraph`

```java
EntityGraph<Product> graph =
    entityManager.createEntityGraph(Product.class);

graph.addAttributeNodes("category");

List<Product> products = entityManager.createQuery(
        "select p from Product p where p.active = true",
        Product.class
    )
    .setHint("jakarta.persistence.fetchgraph", graph)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

`EntityGraph` specifies fetch requirements for the query. Using a graph still does not guarantee the query cache stores any association omitted from the graph. Hibernate may choose SQL JOINs or secondary SELECTs per plan/metadata rather than always emitting a single SQL statement.

### 9.3. Lazy loading and Session boundaries

```java
List<Product> products = productService.findActiveProducts();
// Session/EntityManager is now closed

String categoryName =
    products.get(0).getCategory().getName();
```

If `Category` was not initialized, accessing it can throw `LazyInitializationException`. **The query cache does not keep a Session open, re-attach detached entities, or make lazy loading work outside a persistence context**.

The fix is choosing an appropriate fetch plan inside the transaction and mapping needed DTOs, not turning on query cache as a "cure" for `LazyInitializationException`.

### 9.4. DTO projections are often better when only a few columns are needed

If a list screen only needs ID, name, and category name:

```java
public record ProductRow(
    Long id,
    String name,
    String categoryName
) {}

List<ProductRow> rows = entityManager.createQuery(
        """
        select new com.example.ProductRow(
            p.id,
            p.name,
            c.name
        )
        from Product p
        join p.category c
        where p.active = true
        order by p.id
        """,
        ProductRow.class
    )
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

The query selects only the needed fields. Query caching with scalar/DTO projections can store result values per version/provider capability, yet **a DTO is not a managed entity**, has no dirty checking, and has no `getReviews()` lazy association.

This is a key boundary: caching flat read data for UIs is usually simpler than caching an entire entity graph when domain operations on entities are unnecessary.

## 10. Query keys: same HQL with different parameters yields different results

Consider:

```java
List<Product> active = session.createSelectionQuery(
        "from Product p where p.active = :active",
        Product.class
    )
    .setParameter("active", true)
    .setCacheable(true)
    .getResultList();

List<Product> inactive = session.createSelectionQuery(
        "from Product p where p.active = :active",
        Product.class
    )
    .setParameter("active", false)
    .setCacheable(true)
    .getResultList();
```

Both queries share the same HQL text yet bind different parameters, so they cannot share the same cached result entry as if both sets of products were identical.

Similarly:

- `categoryId=5` differs from `categoryId=8`.
- `page=0, size=20` differs from `page=1, size=20`.
- Sorting by `price asc` differs from `createdAt desc`.
- Enabled filters/multi-tenancy can alter results and must be factored into Hibernate's caching mechanism.

### 10.1. Many filter variations lower the hit ratio

A search page with 20 optional filters, free-text keywords, arbitrary price ranges, and multiple sort orders can generate huge numbers of query keys. If each combination appears once and expires, the query cache only bloats memory with few hits.

Query caching generally suits queries with **stable parameters, low variation, frequent repetition, and rarely changing tables**.

### 10.2. Pagination still creates many entries

`setFirstResult(0).setMaxResults(20)` and `setFirstResult(20).setMaxResults(20)` are two distinct row selections. Caching page one does not automatically hold every page.

If many users view the first page of a stable catalog, query caching may be worth testing. If each user queries deep pages with personalized filters, hit ratios drop and the cache region balloons.

### 10.3. Do not hand-craft cache keys to bypass Hibernate

Never force two queries with different inputs onto the same key to inflate hits: returning wrong results causes business defects, tenant leaks, or bypassed access-control filters.

Multi-tenancy, access control, and filter policies must be enforced at the application and ORM layers; never assume a default cache region isolates arbitrary custom contexts.

## 11. Cache regions: query results and update timestamps

Hibernate's query cache typically uses two region types with distinct roles:

- `default-query-results-region`: stores default query results unless a named region is specified.
- `default-update-timestamps-region`: stores logical timestamps for updated tables/query spaces to determine whether cached query results remain valid or are stale.

A query can pick a custom region:

```java
session.createSelectionQuery(
        "from Product p where p.active = true",
        Product.class
    )
    .setCacheable(true)
    .setCacheRegion("catalog.active-products")
    .getResultList();
```

Region `catalog.active-products` can have a different TTL/size policy than a reporting query. **Separating regions does not change data-based invalidation rules**; it organizes and applies policies to cache entries.

### 11.1. Logical timestamps, not ordinary wall clocks

When a cached query result is created, Hibernate records a logical value representing when the result became valid. When a relevant table is modified via properly synchronized Hibernate operations, the update timestamps region records that the table changed.

When reading the query cache, Hibernate compares the result's age against the timestamps of the involved **query spaces**. If the result is too old, the ORM discards the cached result and re-executes the query.

```mermaid
sequenceDiagram
    participant App
    participant QC as Query result region
    participant TS as Update timestamps region
    participant DB
    App->>QC: Find result for Product active=true
    QC-->>App: Cached result + timestamp
    App->>TS: Check involved tables
    TS-->>App: Has products table changed?
    alt Cached result still valid
        App->>App: Materialize results per layout/L1/L2
    else Cached result stale
        App->>DB: SELECT products...
        DB-->>App: Fresh result
        App->>QC: Put new cached result
    end
```

### 11.2. Why can an unrelated update invalidate a query?

Suppose a cached query uses `where active=true`. The application updates the price of an *inactive* `Product`. Because the update touches the `products` table—an involved query space—the cached query result can be deemed stale **even though the set of active products did not change**.

This invalidation mechanism operates on **tables/query spaces**, rather than proving whether every SQL predicate matches or excludes each update. Consequently, high-write tables produce lower query cache hit rates than expected.

### 11.3. The update timestamps region is critical

Never configure the update timestamps region to expire or be evicted before live query result regions. If required timestamps disappear, the system may fail to evaluate staleness according to its expected contract.

Hibernate documentation recommends **not using time-based expiration or size-based eviction on the update timestamps region**, and not using LRU on this region.

If a provider mandates expiration, the timestamps lifetime must exceed that of all corresponding query regions; safer still is configuring the timestamps region to persist stably per provider/Hibernate release guidance.

## 12. Invalidation and data modifications outside Hibernate

A fundamental rule of any cache: **a cache is only accurate if the invalidation mechanism knows when source data changed**.

### 12.1. Hibernate-managed changes

```java
@Transactional
public void deactivateProduct(Long id) {
    Product p = entityManager.find(Product.class, id);
    p.setActive(false);
}
```

When flush/commit updates `products`, Hibernate knows which table was modified and can update timestamps/invalidation tracking per mapping/cache config.

On the next run, the cached `active=true` query is detected as stale and re-executed.

### 12.2. Direct native SQL

```sql
UPDATE products SET active = false WHERE id = 10;
```

If native SQL runs through Hibernate, query-space/cache invalidation synchronization depends on how Hibernate is informed of affected tables and query types. Never assume Hibernate infers dependencies accurately from every native SQL fragment.

On supported APIs, you can declare synchronized entity/query spaces for native queries. Use the exact methods for your Hibernate version and test invalidation effectiveness.

### 12.3. SQL from external applications or separate batch jobs

If another service, ETL job, migration script, or database admin updates `products` outside Hibernate, Hibernate's query cache **does not receive an automatic event** just because the database committed.

Consequently, the query cache or L2 entity cache may serve stale data until expiration/eviction or an out-of-ORM sync occurs.

Design options:

- Only cache rarely changing data or tolerate update lag.
- Use region TTLs aligned with the data SLA.
- Actively evict/invalidate after external writes via integration/CDC/events.
- Bypass caching for use cases needing strictly latest data.
- Define clear data ownership between services.
- Verify cache staleness in integration tests.

**Never claim the query cache provides strong consistency with arbitrary external writers.** Cache consistency must be engineered; it does not spring from `setCacheable(true)`.

## 13. Query cache is not a transactionally consistent snapshot of the whole graph

An object graph can span `Product → Category → Reviews → Authors → Profiles`. Those pieces may be loaded at **different times** via different queries and cache entries.

For example:

1. The query returning `Product` was cached at time A.
2. `Product.category` is lazy-loaded at time B.
3. The `Reviews` collection is loaded at time C.
4. `Review.author` is loaded at time D.

Caching the query in step 1 does not guarantee all data in B/C/D originates from the same database snapshot. Transaction isolation, refresh rules, L1/L2 consistency, and concurrent writes all influence the outcome.

### 13.1. Session state takes precedence

If `Product#10` is already managed in the persistence context, Hibernate may continue returning the **existing instance** of `Product#10`. A query cache hit does not mean Hibernate blindly overwrites every field on the managed object with cached state.

Likewise, unflushed pending changes in the Session interact with query flush modes and query results. **The query cache does not replace transaction/flush/refresh logic.**

### 13.2. Query cache is not a read-your-writes tool in every context

If a transaction just updated `Product`, subsequent queries must respect transactional visibility/flush rules. The ORM can flush before executing queries per flush mode and query spaces, yet the cache is not a transaction-managed copy that bypasses all those rules.

For workflows requiring guaranteed reads of just-written state, rely on proper transaction design and managed entities—not the query cache as an authoritative source.

## 14. Query result cache can store scalars and projections

Not every cached query result is an entity list.

### 14.1. Scalar

```java
List<String> names = session.createSelectionQuery(
        """
        select p.name
        from Product p
        where p.active = true
        order by p.name
        """,
        String.class
    )
    .setCacheable(true)
    .setCacheRegion("catalog.active-product-names")
    .getResultList();
```

The results are `String` values. In this form, the query cache can store selected values; there is no need to materialize managed `Product` entities just to return `name`.

Renaming a `Product` in the database causes cached names to invalidate per query-space/version behavior. No entity graph is automatically loaded just because results contain product names.

### 14.2. Count/aggregate

```java
Long activeCount = session.createSelectionQuery(
        """
        select count(p)
        from Product p
        where p.active = true
        """,
        Long.class
    )
    .setCacheable(true)
    .getSingleResult();
```

A cached count is an aggregate result, not a hidden collection of `Product` entities. If the `products` table changes frequently, the cached count will invalidate frequently, yielding poor cache efficiency.

### 14.3. DTO projection

```java
public record ProductCard(
    Long id,
    String name,
    String categoryName
) {}

List<ProductCard> cards = session.createSelectionQuery(
        """
        select new com.example.ProductCard(
            p.id, p.name, c.name
        )
        from Product p
        join p.category c
        where p.active = true
        """,
        ProductCard.class
    )
    .setCacheable(true)
    .getResultList();
```

Caching capability and reconstruction of constructor projections depend on Hibernate version and result mapping. When supported, cached results represent the values needed to instantiate DTOs, not managed `Product`/`Category` entities with full associations.

For list/search APIs, projections often cut hydration/GC overhead more effectively than tuning a query cache for a huge entity graph.

## 15. Cacheable queries with `JOIN FETCH` collections

A query:

```java
List<Product> products = session.createSelectionQuery(
        """
        select p
        from Product p
        left join fetch p.reviews
        where p.active = true
        """,
        Product.class
    )
    .setCacheable(true)
    .getResultList();
```

has important characteristics:

- SQL JOIN can return multiple rows for the same `Product` because one `Product` has multiple `Reviews`.
- Hibernate 6 deduplicates root entity results caused by collection fetch joins at the Java result level.
- The `FULL` layout can store fetched query rows/state needed to restore `Product` and `Reviews` per query semantics.
- The `SHALLOW` layout may need to consult L2 collection/entity caches or the DB to initialize fetched data, while still honoring the `JOIN FETCH` contract.
- Unfetched paths like `Product → Supplier` or `Review → Author` are not automatically cached alongside.

### 15.1. `FULL` and row multiplication

A `Product` with 500 `Reviews` yields many SQL rows repeating `Product` columns. A `FULL` query cache can consume significantly more memory than `SHALLOW`, especially with multiple fetched associations and large result sets.

Joining two collections multiplies row counts by the product of cardinalities, and Hibernate can throw `MultipleBagFetchException` when fetching multiple bag collections concurrently. The query cache **does not cure** row multiplication.

### 15.2. Paginating collection fetch joins

```java
session.createSelectionQuery(
        """
        select p
        from Product p
        left join fetch p.reviews
        order by p.id
        """,
        Product.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .setCacheable(true)
    .getResultList();
```

This is a dangerous pattern for root pagination: SQL joins multiply rows, forcing Hibernate to paginate in memory or throw an error if `fail_on_pagination_over_collection_fetch` is enabled.

Query caching does not magically convert 20 joined rows into 20 distinct Products with complete Reviews.

Instead:

1. Query a page of Product IDs with deterministic ordering.
2. Fetch Products and associations for those exact IDs.
3. Reorder per the original ID list if needed.
4. Use batch fetching/subselect for remaining collections.

Do not use caching to mask broken fetch plans.

## 16. A query cache hit does not mean zero N+1 queries

Example:

```java
List<Product> products = cachedActiveProducts();

for (Product product : products) {
    System.out.println(
        product.getCategory().getName()
    );
}
```

If root `Product` entities come from the query cache while `Category` references remain lazy proxies, each `Category` ID absent from L1/L2 can trigger a SELECT. When 100 products reference 100 distinct categories, total SELECTs can soar.

### 16.1. Batch fetching

Batching can be configured on `Category`:

```java
@Entity
@BatchSize(size = 20)
public class Category {
    @Id
    private Long id;
    private String name;
}
```

Or globally:

```properties
hibernate.default_batch_fetch_size=20
```

Hibernate can group initialization of multiple proxies/collections into `IN (...)` SELECTs instead of individual queries. This setting governs **SELECT lazy fetching**, not JDBC DML `hibernate.jdbc.batch_size`.

### 16.2. `JOIN FETCH` to-one

If a screen always needs `Category`, use:

```java
select p
from Product p
join fetch p.category
where p.active = true
```

and cache that query when appropriate. Loading `Category` within the query is a **fetch-plan decision**; the query cache merely helps reuse result data according to layout/version.

### 16.3. Aggregates instead of loading collections

If only displaying `reviewCount`, do not load 1,000 `Review` entities per `Product` just to call `size()`. Use an aggregate query/DTO:

```java
select p.id, count(r.id)
from Product p
left join p.reviews r
group by p.id
```

Then consider caching the aggregate result if the `reviews` table is fairly stable and the query repeats heavily. A continuously updated `reviews` table makes aggregate query caching ineffective due to invalidation.

## 17. Why can the query cache sometimes make a system slower?

Query caching carries costs:

- Cache key lookups.
- Serializing/deserializing cached results.
- Storing timestamps and checking query spaces.
- Memory consumed by query regions.
- Network round-trips to distributed cache providers (if used).
- GC/eviction overhead.
- Invalidation and cache repopulation on data changes.
- Materializing entities/collections from IDs or cached full state.

### 17.1. Rarely repeated queries

Free-text keyword search has thousands of parameter combinations: each request becomes a cache miss plus the overhead of writing a cache entry never read again.

### 17.2. Frequently written tables

A report querying a continuously updated `orders` table gets invalidated right after caching. High query cache miss rates make overhead outweigh benefits.

### 17.3. `SHALLOW` with high L2 misses

A query cache hit returns IDs, then every entity still needs a SELECT because L2 lacks state. This is the classic optimization trap: **raising query-cache hit ratio without reducing database work**.

### 17.4. `FULL` with large fetched graphs

A `FULL` query cache consumes heavy memory from large fetched rows/state. With a distributed cache backend, every hit also pulls a large payload over the network—potentially costing more than running a simple well-indexed DB query.

### 17.5. Missing region TTL/eviction policies

A stable catalog query caching too many pages/filter combinations can consume memory and evict actually useful entries. Define bounds per use case, measure hit ratios, and monitor evictions.

## 18. Deliberately configuring query cache layout

Since Hibernate 6.5:

```properties
# Heuristic based on L2 cacheability
hibernate.cache.query_cache_layout=AUTO
```

If choosing `FULL`:

```properties
hibernate.cache.query_cache_layout=FULL
```

This can reduce materialization SELECTs in certain queries while increasing query region size.

If choosing `SHALLOW`:

```properties
hibernate.cache.query_cache_layout=SHALLOW
```

This makes sense when related entities and collections have strong L2 caching, though verify it does not trigger excessive SELECTs by ID.

For polymorphic queries:

```properties
hibernate.cache.query_cache_layout=SHALLOW_WITH_DISCRIMINATOR
```

This helps in inheritance queries needing discriminators, without replacing entity caching. Do not pick it simply because its name sounds more "advanced".

### 18.1. Per-entity/collection considerations

Hibernate 6.5+ provides `@QueryCacheLayout` to declare a custom layout for an entity or collection attribute stored in the query cache:

```java
@Entity
@QueryCacheLayout(layout = CacheLayout.FULL)
public class Product {
    @Id
    private Long id;

    @OneToMany(mappedBy = "product")
    @QueryCacheLayout(layout = CacheLayout.SHALLOW)
    private List<Review> reviews;
}
```

This snippet illustrates the annotation mechanism, not a recommendation to set `FULL` on every `Product` and `SHALLOW` on every `Reviews`. Choose based on hit rate, data size, L2 cacheability, and query fetch plan.

### 18.2. Brief version matrix

| Version | Key behavior to know |
|---|---|
| 5.x | Traditional shallow-style query cache |
| 6.0–6.4 | Full-style query cache, capable of storing fetched state |
| 6.5+ | Provides `hibernate.cache.query_cache_layout` and `@QueryCacheLayout` |
| 6.5+ default | `AUTO` chooses `SHALLOW` for L2-cacheable, `FULL` for non-L2-cacheable |

Upgrading Hibernate can alter memory consumption and DB SELECT counts even with zero changes to HQL code. Especially when moving from 6.4 → 6.5, measure query cache payload, L2 hit rate, and SQL statement counts.

## 19. Cache consistency and data security

### 19.1. Sensitive data and multi-tenancy

Query results may contain sensitive fields. If a cache backend is shared across tenants/environments, ensure Hibernate multi-tenant identifiers, cache region config, and application access controls are sound.

Never construct custom query keys omitting tenant/user context. Never cache queries dependent on per-user permissions without controlling how permissions/filters affect keys and invalidation.

### 19.2. Caching does not automatically encrypt data

Storing data in L2 or the query cache does not guarantee the provider encrypts or masks sensitive fields. Evaluate cache backend access controls, network transport, disk persistence, backups, log traces, and retention.

### 19.3. `READ_WRITE` does not sync external writes automatically

Even when L2 uses `READ_WRITE`, a DB update from another service bypasses cache notifications. You need TTL/eviction policies or a message/CDC invalidation mechanism if multiple writers own the data.

### 19.4. Long-running transactions and cache visibility

A transaction has its own snapshot/isolation. The query cache must not be treated as a tool to let one transaction see fresh commits from another in violation of isolation semantics. Conversely, stale reads remain possible if invalidation is out of sync with external writers.

## 20. Observing the query cache via Hibernate statistics

Enable statistics in development/testing:

```properties
hibernate.generate_statistics=true
```

Spring Boot:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
logging.level.org.hibernate.SQL=DEBUG
```

API:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats =
    sessionFactory.getStatistics();

long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();

long l2Hits = stats.getSecondLevelCacheHitCount();
long l2Misses = stats.getSecondLevelCacheMissCount();

long preparedStatements =
    stats.getPrepareStatementCount();

System.out.println("Query hits: " + queryHits);
System.out.println("Query misses: " + queryMisses);
System.out.println("Query puts: " + queryPuts);
System.out.println("L2 hits: " + l2Hits);
System.out.println("L2 misses: " + l2Misses);
System.out.println("Prepared statements: " + preparedStatements);
```

Certain metrics/counters vary by Hibernate release, and `Statistics` are `SessionFactory`-scoped, reflecting concurrent requests. In integration tests, isolate the workload and reset/measure deltas appropriately.

### 20.1. Why measuring `queryHits` alone is not enough

Suppose:

```text
Query cache hits: 100
Query cache misses: 1
Second-level cache misses: 300
Additional SQL SELECT by id: many
```

The query cache hit rate is high, yet the database still does heavy work. Conversely, `FULL` layout may cut SELECTs while inflating memory and distributed cache network traffic.

The metric set to actually track includes:

- Query cache hit/miss/put counts.
- L2 entity cache hit/miss counts.
- Collection cache hit/miss counts if applicable.
- Total SQL statements, rows returned, latency.
- Query cache region size/memory/evictions.
- DB CPU, index reads, network overhead.
- End-to-end request latency.

### 20.2. SQL logging

With Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind tracing can log personal data/secrets; enable only under tight control. SQL logs do not necessarily show exact JDBC row or byte counts. Use a datasource proxy or DB metrics for deeper inspection.

## 21. Integration test: query hits yet graph remains unloaded

A well-designed test must run across **two separate persistence contexts**. Running inside the same `EntityManager` lets L1 hide all SQL and fools you into thinking the query cache is working effectively.

Pseudo-integration test example using Hibernate `Session`:

```java
@Test
void queryCacheDoesNotAutomaticallyFetchReviews() {
    // Fixture Product with Category and Reviews already committed.

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        session.createSelectionQuery(
                "from Product p where p.active = true",
                Product.class
            )
            .setCacheable(true)
            .getResultList();

        tx.commit();
    }

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        List<Product> products =
            session.createSelectionQuery(
                    "from Product p where p.active = true",
                    Product.class
                )
                .setCacheable(true)
                .getResultList();

        Product product = products.get(0);

        // A query hit can happen here.
        // Yet reviews are not necessarily initialized.
        boolean initialized =
            Hibernate.isInitialized(product.getReviews());

        System.out.println(initialized);

        // Accessing it here may trigger an extra SELECT.
        int reviewCount = product.getReviews().size();

        tx.commit();
    }
}
```

This test is a skeleton: fixtures, cache provider, data seeding, and initial state must be configured beforehand. `Hibernate.isInitialized` alone does not prove a query-cache hit; combine it with statistics.

### 21.1. Avoid false conclusions caused by L1 cache

If both calls run in the same Session:

```java
List<Product> a = queryActive(session);
List<Product> b = queryActive(session);
```

Hibernate can reuse managed instances from L1. This **does not prove** that the query cache returns full state in other Sessions.

### 21.2. Avoid false conclusions caused by a warm L2 cache

If `Product`, `Category`, and `Reviews` were read recently, L2 may already hold entries. A query cache hit combined with L2 hits might emit zero SQL; on a cold cache, the same query might need SELECTs by ID.

Benchmark all of:

- Cold query cache, cold L2.
- Warm query cache, cold L2.
- Warm query cache, warm L2.
- Warm query cache, L2 eviction/miss.
- Post-update query-space invalidation.

These are distinct cases that isolate the benefit of each cache layer.

### 21.3. Comparing `FULL` and `SHALLOW` layouts

With Hibernate 6.5+:

1. Use a query with a to-one `JOIN FETCH`.
2. Enable `FULL`, run two consecutive Sessions, measure SQL and memory.
3. Switch to `SHALLOW` with L2 enabled, measure again.
4. Evict L2 entries intentionally while keeping the query result cache, and measure extra SELECTs.
5. Switch to `AUTO`, measuring on both cacheable and non-cacheable mappings.

Comparisons are invalid if you simultaneously change fixtures, query shapes, TTLs, providers, or DB load.

## 22. When is the query cache worth using?

| Situation | Worth considering query cache? | Why |
|---|---|---|
| Relatively static catalog, many requests sharing filters | Yes | Repeated query keys, rare invalidation |
| Lookup of category groups by fixed status | Yes | Small result set, hot query |
| First page of a rarely changing catalog | Possibly | Many users run the exact same query and page |
| Summary stats updated by a daily batch job | Possibly | Expensive aggregate with a clear refresh cycle |
| Free-text keyword search with hundreds of thousands of variants | Usually no | Low hit ratio, massive key count |
| Continuously updated events/orders tables | Usually no | Frequent query-space invalidation |
| Query returning hundreds of thousands of entities + collections | Caution | `FULL` payload/hydration, L2 misses, high memory |
| Data requiring immediate visibility of external changes | Caution/no | Needs reliable multi-writer invalidation |
| API needing only a few scalar fields | Consider projection first | Less data to hydrate; query cache helps only if repeated |
| N+1 caused by accessing `Reviews` | Not the primary fix | Needs fetch plan, batching, or aggregate query |

### 22.1. Check costs first

If a well-indexed SQL query returns 10 rows in a tiny fraction of a millisecond, query caching may not justify its overhead. Conversely, a complex aggregate repeated thousands of times per minute over rarely changing data can benefit.

Measure:

\[
\text{Net benefit}
=
\text{DB cost avoided}
-
\text{cache lookup, materialization, invalidation cost}
\]

This is a qualitative model, not a complete benchmark formula. With distributed caches, network latency/serialization can dominate.

## 23. Common misconceptions

### 23.1. "The query cache stores the entire entity graph"

False. It stores **query results and fetched data per layout**; it never automatically traverses all lazy associations.

### 23.2. "The query cache always stores only IDs"

False for Hibernate 6.0–6.4 and `FULL` configurations in Hibernate 6.5+. Check your version and layout.

### 23.3. "A query cache hit means zero remaining SELECTs"

False. SELECTs may still run to materialize shallow IDs, handle L2 misses, or initialize lazy associations omitted from the fetch plan.

### 23.4. "`@Cacheable` on Product caches every HQL query on Product"

False. Entity cacheability and query cacheability are two separate policies. Queries need `setCacheable(true)` or the corresponding hint.

### 23.5. "Enabling `use_query_cache` automatically caches all queries"

False. The feature must be enabled and each query must be marked cacheable.

### 23.6. "Product's entity cache automatically includes Category and Reviews"

False. Associations typically need separate entries/caches. Collection membership caching differs from caching each Review's entity state.

### 23.7. "`FULL` materializes all lazy relationships"

False. `FULL` applies to the full state of **fetched** entities/collections, not associations the query never fetched.

### 23.8. "Query caching solves N+1"

False. N+1 can persist when accessing lazy associations or when shallow caches experience L2 misses.

### 23.9. "Evicting one query region fixes all stale entities"

Not guaranteed. Query results and entity/collection L2 caches have separate lifecycles/regions. Identify which data areas are stale and what invalidation is required.

### 23.10. "The timestamps region can also take a short TTL like query regions"

Very dangerous. Hibernate recommends never expiring/evicting the timestamps region; if a cache provider applies an inappropriate TTL/eviction policy, staleness checking can break.

### 23.11. "Hibernate knows every change from external SQL"

Not automatically. External writers need notification/eviction policies or accepted staleness.

### 23.12. "Query caching always boosts throughput"

False. Low hit ratios, heavy writes, huge `FULL` results, or high `SHALLOW` L2 misses can degrade performance.

## 24. Designing caching for a read API

Suppose `GET /products?active=true` is slow.

**Step 1 — Define the returned data.** If only ID, name, and category name are needed, prefer a DTO projection instead of hydrating the whole graph.

**Step 2 — Inspect SQL and row counts.** If N+1 occurs on `Category`, fix the fetch plan first. If the main query is slow due to a missing index, fix the query/index first.

**Step 3 — Assess stability.** Do query parameters repeat? How often does the `products` table update? Are there external writers?

**Step 4 — Choose L2 policy.** Should `Product`/`Category` be cached by ID? What are the lifecycle and write frequency of `Reviews`?

**Step 5 — Choose query cache.** If results repeat often enough, enable query caching and mark the query cacheable. Assign a named region when a custom TTL is needed.

**Step 6 — Choose layout per version.** Hibernate 6.5+ provides `AUTO`/`FULL`/`SHALLOW`; measure memory, L2 hits, and materialization SQL.

**Step 7 — Ensure invalidation.** Keep the timestamps region stable; ensure external writes have eviction/TTL strategies.

**Step 8 — Test across separate Sessions.** Tests inside a single Session let L1 mask data-loading costs.

**Step 9 — Benchmark end-to-end.** Compare latency, cache hits, SQL statements, memory, and data correctness.

**Step 10 — Monitor production.** Hit ratio is not the only KPI; watch stale responses and cache/provider resource usage.

## 25. Conclusion

**Hibernate query caching and caching an entire entity graph are two very different concepts.** Query caching optimizes **reusing the result of a query**. The persistence context manages live entity instances in a Session; second-level entity/collection caches store data by identity or collection owner/role; lazy associations are still loaded per their fetch plans and individual cache states.

Specifically, you cannot claim the query cache stores only IDs across all versions:

- Hibernate 5.x uses a shallow-style representation for entity/collection results.
- Hibernate 6.0–6.4 shifted to storing full fetched state in the query cache.
- Hibernate 6.5+ provides `AUTO`, `FULL`, `SHALLOW`, and `SHALLOW_WITH_DISCRIMINATOR`; `AUTO` bases its choice on entity/collection L2 cacheability.

Yet even `FULL` only means data **fetched by the query** can be stored in full for those result objects. It **does not automatically load the entire `Category → ParentCategory → Supplier → Reviews → ReviewAuthor...` chain** or guarantee all graph nodes reflect the exact same database snapshot.

Start with sound queries and fetch plans, configure L2 and query caches around real data characteristics, manage invalidation/update timestamps carefully, and **measure both query-cache hits and SQL/materialization costs**. Understanding these three distinct cache layers prevents both N+1 bugs masked by cache hits and bloated caches that still leave the DB doing heavy work.

### References

- [Hibernate ORM 6.5 Migration Guide — Configurable Query Cache Layout](https://docs.hibernate.org/orm/6.5/migration-guide/) — transition from shallow → full and configurable `AUTO`/`FULL`/`SHALLOW` in 6.5+.
- [Hibernate ORM 6.6 User Guide — Caching](https://docs.hibernate.org/orm/6.6/userguide/html_single/) — L1/L2, query result regions, timestamps region, query cache layout.
- [Hibernate ORM 6.6 Introduction — Caching query result sets](https://docs.hibernate.org/orm/6.6/introduction/html_single/) — enabling query cache, `setCacheable(true)`, and query regions.
- [Hibernate ORM 6.6 Javadocs — CacheLayout](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/CacheLayout.html) — `AUTO`, `FULL`, `SHALLOW`, `SHALLOW_WITH_DISCRIMINATOR`.
- [Hibernate ORM 6.6 Javadocs — QueryCacheLayout](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/QueryCacheLayout.html) — per-entity/collection layout configuration.
- [Hibernate ORM 6.6 Javadocs — Statistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html) — query cache and second-level cache metrics.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — persistence context, entity lifecycle, cacheability, and query hints.

APIs and cache layouts vary by Hibernate version, provider, Dialect, and concurrency strategy. Before changing production settings, verify documentation for your exact **artifact version** and test on your target DB and cache provider.
