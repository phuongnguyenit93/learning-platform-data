# ORM Query Caching and Its Relationship with Entity Caching

## 1. The Problem: Entities Are Cached, Yet Queries Still Hit the Database?

A catalog API typically runs:

```sql
SELECT p.id, p.sku, p.name, p.price
FROM products p
WHERE p.tenant_id = :tenantId
  AND p.category_id = :categoryId
  AND p.status = 'ACTIVE'
ORDER BY p.created_at DESC, p.id DESC
LIMIT :pageSize OFFSET :offset;
```

The application uses JPA/Hibernate with entity caching (*second-level cache*, L2) enabled for `Product`. Calling `entityManager.find(Product.class, id)` can hit L2, yet running JPQL to find "ACTIVE products in category A" still queries the database to learn **which IDs match the criteria and current ordering**. Caching an object by ID does not automatically answer a result set governed by `WHERE`, `ORDER BY`, and pagination.

Conversely, enabling a **query result cache** in the right places lets the ORM reuse result-set information for identical queries and parameters. Depending on Hibernate version, result type, and *query cache layout*, cached entries may store entity IDs, result tuples, or fuller state representations. When the query cache returns only IDs, the ORM still resolves each entity's state from the **persistence context**, **entity L2**, or the **database**. Thus:

> **Query caching and entity caching answer two different questions:** "Which result set matches this query?" and "What is the content of the entity with this ID?"

This lesson belongs to the **Query Caching** chapter of **DATA_CACHING**: designing caches to cut latency and origin load while maintaining correctness, freshness, and capacity; practicing cache keys, TTLs, eviction, invalidation, stampede prevention, and distributed caching; using Caffeine, Redis, and Spring Cache; and measuring operational effectiveness. The focus is on **ORM query caching (especially Hibernate/JPA) and its relationship with entity caching**, contrasting it with application-built Spring or Redis result caches.

After this lesson, you should be able to:

1. Distinguish **JPA persistence context (L1)**, **Hibernate second-level entity cache**, and **query result cache**.
2. Explain when query caching avoids only ID-lookup SQL, when entity L2 avoids loading entities, and version/cache-layout caveats.
3. Configure Hibernate query caching and opt into individual queries via `setHint` or Spring Data JPA `@QueryHints`.
4. Design query keys covering parameters, pagination, sorting, tenant/filters, and avoid carelessly caching permission-dependent data.
5. Understand timestamp/query-space invalidation, bulk updates, native SQL, out-of-ORM writes, and how mutations stale caches.
6. Compare ORM query caching against Spring `@Cacheable`/Caffeine/Redis, sizing TTLs, capacities, and consistency appropriately.
7. Test using SQL counts, Hibernate Statistics, independent transactions, multiple pods, and race/stampede scenarios.

## 2. Four Layers That Can Appear in One Request

```mermaid
flowchart TD
    A["API / Spring Service"] --> B["EntityManager / Hibernate Session"]
    B --> L1["Persistence Context (L1 cache, per Session)"]
    B --> QC["ORM Query Results Cache"]
    B --> L2["ORM Entity Second-Level Cache"]
    QC -. "Query results / IDs / tuples depending on layout" .-> L2
    L1 --> X["Return managed entities"]
    L2 --> X
    B --> DB["Database: SELECT / UPDATE"]
    DB --> L1
    DB -. "May populate cache per policy" .-> L2
    DB -. "May cache query result post-query" .-> QC
```

This diagram is **conceptual logic**, not an exact execution order across every code path in all Hibernate versions. Even when a query result is cached, the ORM still integrates results with the current persistence context/session, entity states, projections, and metadata; exact cached structures vary by query shape and version.

| Tier | High-level key | Content | Scope | Answers |
| --- | --- | --- | --- | --- |
| **L1: persistence context** | `(entity type, identifier)` in Session | Managed entity identity/state | One `EntityManager`/Session | "Is this entity already managed in this context?" |
| **L2: entity cache** | `(entity type/region, identifier, tenant context...)` | Cached entity state per provider | Shared across Sessions on one `SessionFactory`; clustered if provider syncs | "Can entity ID K be loaded from cache?" |
| **ORM query result cache** | Query plan/statement + bind params + paging + matching context | Query output per layout/version | Per `SessionFactory` and cache provider | "Which result set does this query return for these inputs?" |
| **Spring application cache** | `cacheName + key` via `KeyGenerator`/SpEL | DTOs, page snapshots, domain results | JVM/Redis per `CacheManager` | "Can this service method skip its entire body?" |

**Never treat Spring `@Cacheable` and Jakarta Persistence `@Cacheable` as the same thing.** They share a name yet differ in layer, keys, invalidation, and providers.

### 2.1. Why must you understand L1 first?

The JPA persistence context preserves managed entity identity within one context: reading the same ID returns the same managed instance. However:

- It is **not** a shared cache across independent requests or pods.
- It does not cache `WHERE category = X` results to skip future queries.
- L1 can hold stale state across a long transaction if the origin updates externally.
- `EntityManager.clear()` removes managed entities from the context without **clearing L2 or the query cache**.

To test L2/query caches properly, avoid running two reads inside **the same `EntityManager`** and mistaking an L1 hit for a shared cache hit.

## 3. One Example with Three Very Different Read Paths

Suppose the database holds 100,000 products, with 60 ACTIVE products in one category.

**Path A: look up one ID**

```java
Product p = entityManager.find(Product.class, productId);
```

If already in L1, the ORM returns it immediately. Otherwise, if entity L2 is enabled with a valid entry, the ORM can skip SQL for that row. **The query result cache is not the primary tool for by-ID `find`.**

**Path B: query an entity list**

```java
List<Product> items = entityManager.createQuery(
    "select p from Product p " +
    "where p.tenantId = :tenant and p.categoryId = :category " +
    "and p.status = :status order by p.createdAt desc, p.id desc",
    Product.class)
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .setParameter("status", Status.ACTIVE)
    .setMaxResults(20)
    .getResultList();
```

Without query caching, SQL executes again even when all matching `Product`s sit in entity L2. When the query cache hits, the ORM reuses result metadata, though how entities materialize depends on query cache layout and L1/L2 state.

**Path C: projection/aggregate query**

```java
Long count = entityManager.createQuery(
    "select count(p) from Product p " +
    "where p.tenantId = :tenant and p.status = :status", Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("status", Status.ACTIVE)
    .getSingleResult();
```

Entity caching by ID **cannot answer a count directly**; query result caching can help if counts rarely change or staleness is acceptable. Under continuous mutations, rapid invalidation keeps the query cache perpetually cold.

## 4. What Does the Query Cache Actually Store? Depends on Query and ORM Version

In many classic Hibernate setups, **entity-returning queries** cache **lists of identifiers** plus metadata/tuples, drawing entity states from L2 or the DB. Newer Hibernate versions support varied **query cache layouts** that may store fuller entity state to cut secondary reads, especially when entities are not L2-cached.

Therefore, both of these claims are **too absolute**:

- "The query cache always stores only IDs."
- "The query cache always stores full entities, so you never need L2."

Safer principles:

1. The query cache **remembers a query's output for specific parameters/limits/context**.
2. The entity L2 cache **remembers entity state by identifier**.
3. On reconstruction, whether the ORM touches the DB depends on **layout, entity caching, relationship fetching, L1, projections, and version**.
4. Test *query cache hits*, *entity cache hits/misses*, and **actual SQL emitted** rather than guessing from one simplified diagram.

### 4.1. Why do projections differ from entity queries?

```sql
SELECT p.category_id, COUNT(*), SUM(p.price)
FROM products p
WHERE p.tenant_id = :tenant
GROUP BY p.category_id;
```

This output is not a set of uniquely ID'd `Product` entities. Query caches store **scalar/tuple results** by query shape; entity L2 does not hold precomputed aggregates spanning tens of thousands of products.

When aggregations are expensive yet constantly invalidated by writes, consider **materialized views, incremental aggregates, CQRS read models**, or periodic snapshots instead of a query cache invalidated on every write.

### 4.2. Query cache is not the SQL execution plan cache

Similar-sounding concepts:

| Concept | What is cached? | Eliminates DB SQL execution? |
| --- | --- | --- |
| Hibernate **query plan cache** | Parsed/interpreted JPQL/HQL plan representation for reuse | **Does not** skip SQL automatically |
| Hibernate **query result cache** | Output of a specific query | **Can**, if entry hits and is valid |
| DB **execution plan cache** | Compiled SQL execution plan at the database | Still must execute the SQL |
| DB **buffer pool** | Index/data pages in database RAM | May skip disk I/O while SQL still executes |
| Spring `@Cacheable` | Service method return value | Can skip the method body and its SQL |

Never mistake a "Hibernate query plan cache hit" for an "application query result cache hit."

## 5. Query Cache Key Thinking: Syntax, Parameters, Pagination, and Context

Identifying a query cache entry requires every detail that changes results. Conceptually:

```text
QueryResultKey ≈
    normalizedQueryOrPlan
  + parameterValuesAndTypes
  + pagination (firstResult, maxResults)
  + resultTransform / projection context
  + enabledFilters and their parameters
  + tenant/session context where applicable
```

This is a **mental model**, not Hibernate's internal byte key format or a promise that the ORM tracks external security policies automatically. Internal keys and providers vary by Hibernate version.

| Query component | Why it can change results | What to test |
| --- | --- | --- |
| `tenantId` | Same SKU/category across tenants | Never leak cross-tenant |
| `categoryId` | Different category | Different category misses |
| `status` | ACTIVE vs. DRAFT | Never mix lifecycle states |
| `language/locale` | Translated content differs | Never mix languages |
| `ORDER BY` | Ordering and sliced subset under pagination | Stable ordering |
| `firstResult/maxResults` | Page 1 vs. Page 2 | Never share pages |
| Filters / soft delete | Hidden or excluded rows | Never serve soft-deleted entities |
| Time / current user | Can alter data policies | Never cache user-scoped rights without scope |

If authorization checks happen **after querying** in Java while the query cache shares entries across users, enforce authorization at the right boundary and never treat query result caches as access-control mechanisms.

### 5.1. Pagination and nondeterministic ordering

```sql
SELECT * FROM products
WHERE category_id = :category
LIMIT 20 OFFSET 20;
```

Without a deterministic `ORDER BY`, databases return unstable row orders, especially across inserts/deletes. Query caching merely freezes an observed result; **it never makes a nondeterministic query deterministic**.

Good pagination practice:

```sql
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset
```

Adding an `id` tie-breaker stabilizes ties on timestamps. Even so, offset pagination can still drift across concurrent inserts/deletes; query caching does not grant cross-request snapshot consistency.

### 5.2. Queries relying on `now()` or current time

Queries like "promotions active right now" change output **as the clock ticks**, even with **zero row UPDATEs**:

```sql
SELECT * FROM promotions
WHERE starts_at <= CURRENT_TIMESTAMP
  AND ends_at > CURRENT_TIMESTAMP;
```

Unless the cache encodes time windows or expirations properly, cached results silently go stale as time passes without any table invalidations firing.

Options:

- Skip query-caching time-dependent queries;
- Pass bucketed `effectiveAt` timestamps in the query key alongside bounded lifetimes;
- Schedule invalidation/refresh across business time boundaries;
- Use precomputed read models with explicit version/expiry.

**Never assume write-timestamp invalidation handles time-dependent predicates.**

## 6. Enabling Hibernate L2/Entity Caching Does Not Enable Query Caching

L2 caches entities by ID; the query result cache is an **independent option** typically enabled explicitly to avoid unwanted overhead. Conceptual Spring Boot YAML:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        cache:
          use_second_level_cache: true
          use_query_cache: true
        generate_statistics: true
```

**Not yet production-ready:** Hibernate still needs a version-compatible **region factory / cache provider** (`JCache`, supported Hibernate providers, etc.). Verify provider configs, dependencies, region factories, region TTLs/sizes, serialization, and cluster coherence against your stack.

Property names follow Hibernate conventions; never assume "adding Caffeine and Redis to Spring Boot makes Hibernate use Redis for L2." **Spring `CacheManager` is not a Hibernate `RegionFactory`**, and `RedisCacheManager` is not automatically Hibernate's L2/query cache provider.

### 6.1. Does `hibernate.cache.use_query_cache` cache every query?

Normally it **enables the query-cache capability on `SessionFactory`**, without caching all JPQL automatically. Individual queries opt in via hints/APIs. Selectivity matters because high-cardinality or rapidly updated queries rarely benefit from caching.

### 6.2. Hibernate Statistics

`hibernate.generate_statistics=true` helps in tests and diagnostics. In production, weigh overhead, metrics integration versions, and limits. More importantly, **establish baselines and count actual SQL**: high entity L2 hits do not guarantee `SELECT WHERE ...` queries dropped.

## 7. Jakarta Entity `@Cacheable` and Hibernate `@Cache`

An entity opting into provider-backed second-level caching:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import jakarta.persistence.Cacheable;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Cacheable
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "product.entity.v1"
)
public class Product {
    @Id
    private Long id;

    @Version
    private long version;

    private String tenantId;
    private String sku;
    private String name;
    // getters/setters per domain; associations omitted from snippet.
}
```

Distinguish clearly:

- `jakarta.persistence.Cacheable`: flags entity per JPA shared-cache model; honored per `SharedCacheMode` and provider.
- `org.hibernate.annotations.Cache`: specifies **Hibernate-specific** concurrency strategy and cache region.
- `org.springframework.cache.annotation.Cacheable`: caches **Spring method return values**, unrelated to both above.
- `@Version`: entity optimistic locking; does not make external SQL or cache invalidations flawless automatically.

**Concurrency strategies must match data and providers.** `READ_ONLY` fits immutable data; `READ_WRITE` coordinates updates per Hibernate/provider without forming distributed ACID transactions across Redis, DB, and other caches. On multi-node clusters, test region factories and real invalidation.

### 7.1. Entity caches vs. association/collection caches

Caching `Product` by ID does not cache `Category.products`. Collections/associations have their own regions and invalidation risks; cached collection IDs may still trigger entity state loads. Never confuse collection caching with caching **arbitrary JPQL queries** carrying filters, sorts, and pages.

## 8. Enabling Query Result Caching for a JPQL/Criteria Query

Standard JPA `Query.setHint(...)` accepts **provider-specific hints**. In Hibernate, the standard cacheable hint is `"org.hibernate.cacheable"`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.List;

public List<Product> findActive(
        EntityManager entityManager,
        String tenantId, Long categoryId, int limit) {

    TypedQuery<Product> query = entityManager.createQuery(
        "select p from Product p " +
        "where p.tenantId = :tenant and p.categoryId = :category " +
        "and p.status = :status " +
        "order by p.createdAt desc, p.id desc",
        Product.class);

    return query.setParameter("tenant", tenantId)
        .setParameter("category", categoryId)
        .setParameter("status", Status.ACTIVE)
        .setMaxResults(limit)
        .setHint("org.hibernate.cacheable", true)
        .getResultList();
}
```

Fields `categoryId`, `status`, `createdAt`, and enum `Status` are assumed domain members. This illustrates hint usage; running it requires matching entity mappings and L2/query cache provider configuration. The hint is **Hibernate-specific**, not guaranteed portable to EclipseLink or other JPA providers.

### 8.1. Native Hibernate API

```java
import org.hibernate.Session;
import org.hibernate.query.Query;

Session session = entityManager.unwrap(Session.class);

Query<Product> query = session.createQuery(
    "select p from Product p where p.tenantId = :tenant " +
    "and p.categoryId = :category order by p.id",
    Product.class);

List<Product> items = query
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .setCacheable(true)
    .setCacheRegion("product.query.activeByCategory.v1")
    .getResultList();
```

`setCacheRegion` targets a dedicated query-results region for isolated policies and metrics. Exact APIs vary by Hibernate version; verify against your version instead of altering package names casually.

### 8.2. Why not cache every query?

Every cacheable query adds **result-write overhead, invalidation metadata, memory, and lookups**. Queries with millions of filter combinations get poor hit rates; high-write tables constantly invalidate results. You end up running DB SQL nearly every request while paying cache overhead on top.

## 9. Spring Data JPA `@QueryHints` vs. Spring `@Cacheable`

In a Spring Data JPA repository:

```java
import jakarta.persistence.QueryHint;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.QueryHints;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("""
        select p from Product p
        where p.tenantId = :tenant and p.categoryId = :category
          and p.status = :status
        order by p.createdAt desc, p.id desc
        """)
    @QueryHints(value = {
        @QueryHint(name = "org.hibernate.cacheable", value = "true")
    })
    List<Product> findByTenantAndCategory(
        @Param("tenant") String tenant,
        @Param("category") Long categoryId,
        @Param("status") Status status);
}
```

This uses **Java text blocks** and modern Jakarta Persistence APIs; ensure your Java version and entity mappings match.

`@QueryHints` passes hints down to the JPA/Hibernate query; it **does not turn the repository method into a Spring method-result cache**. Contrast the two:

```text
Repository @QueryHints(org.hibernate.cacheable = true):
  Hibernate manages the query result cache + query-space invalidation.

Service @org.springframework.cache.annotation.Cacheable:
  Spring CacheManager caches the method return value.
  Has no automatic awareness of entity dependencies or query-space invalidation.
```

### 9.1. When combining both causes trouble

You might have a service caching DTO pages in Redis while the underlying repository turns on Hibernate query caching. Storing similar results twice leads to:

- Extra memory consumption;
- Divergent TTL and invalidation policies;
- Harder SQL/latency debugging because Spring hits **skip the ORM entirely**;
- Hibernate invalidation post-write failing to clear Spring Redis caches;
- Uncoordinated stampede and version-rollback risks.

**Prefer one clear owner per result cache**, unless benchmarks prove multi-tier benefits under a well-defined consistency contract.

## 10. How Query Result Caches and Entity L2 Coordinate on Cache Hits

Two independent transactions running the same cacheable query:

```mermaid
sequenceDiagram
    participant S1 as Session A
    participant Q as ORM Query Cache
    participant E as Entity L2 Cache
    participant DB as Database
    participant S2 as Session B
    S1->>Q: lookup query key K
    Q-->>S1: MISS
    S1->>DB: SELECT WHERE ... ORDER BY ...
    DB-->>S1: Query results
    S1->>Q: Store query result K
    Note over S1,E: Entity states may be cached per policy
    S2->>Q: lookup same K
    Q-->>S2: HIT result info
    S2->>E: Resolve entities if layout needs state
    alt Entity L2 hit
        E-->>S2: Entity state
    else Entity L2 miss
        S2->>DB: SELECT entity by ID
        DB-->>S2: Entity state
    end
```

The diagram depicts a **query cache storing IDs/result metadata**; in versions/layouts storing fuller state, resolution paths differ. Interpret metrics properly:

| Metric / question | What it proves |
| --- | --- |
| Query cache hit | ORM found a matching cached query result |
| Entity L2 hit | An entity state was served from L2 |
| SQL statement count | How much SQL actually reached the DB on the read path |
| Query latency p95/p99 | Net request-level benefit |
| DB QPS/CPU | Whether origin load actually dropped |
| Heap/Redis memory | Storage cost of query/entity entries |

### 10.1. Caching query results without caching entities

A query cache hit **can still emit per-entity SQL** depending on layout and entity cache state. If a page returns 30 IDs and triggers 30 separate SQL queries, latency can be **worse** than a single optimized SQL query. Measure SQL counts and check query cache layout for your Hibernate version.

### 10.2. Caching entity L2 without caching queries

The ORM still runs `SELECT ... WHERE ... ORDER BY ...` to find matching IDs; hydrating individual entity states may then hit L2 along certain paths. **Entity L2 does not know which IDs match arbitrary filters** without a corresponding query index or cache.

### 10.3. Entity queries with `JOIN FETCH` or entity graphs

Fetch joins and `@EntityGraph` shape association loading and can produce multiplied SQL rows prior to entity hydration. Caching never fixes **N+1**, Cartesian row multiplication, or collection-fetch pagination. Tune queries, batch fetching, DTO projections, and pagination before considering query caching.

## 11. Query-Space Invalidation: How Does the ORM Know a Query Result Is Stale?

Query caching carries a central hazard: `SELECT ACTIVE products WHERE category=A` caches at `t0`. At `t1`, a writer inserts, deletes, or edits a product so it enters or leaves the result set. Returning the old ID list serves wrong data **even when every entity holds fresh state in L2**.

Hibernate tracks **modification timestamps for query spaces** (typically corresponding to table/entity dependencies) and associated metadata to decide whether a cached query entry remains valid or is invalidated. Conceptual flow:

```text
Query K:
  SELECT p FROM Product p
  WHERE p.categoryId = 9 AND p.status = ACTIVE

Related query spaces:
  products (+ any joined/filtered tables/spaces)

Timeline:
  t0: execute K, cache [p1, p2, p3]
  t1: transaction changes p4 DRAFT -> ACTIVE, commits
  t2: Hibernate records products space updated
  t3: next request K sees query entry is stale
      -> re-executes query, gets [p1, p2, p3, p4]
```

The ORM does not need to evaluate every SQL predicate per row to stay safe. In fact, updating a single row invalidates all cached queries touching that table/space, even if the edited row fell outside a query's filter. This is **coarse invalidation**, trading precision for safety.

### 11.1. Why fresh entity state cannot fix a stale query result

Suppose the old result had IDs `[1,2,3]` and post-commit should be `[1,2,3,4]`. Even if L2 holds entity 4's newest revision, the stale query cache **lacks ID 4** in its list. Conversely, if record 2 was soft-deleted and became ineligible, the stale query result still lists ID 2 unless invalidated or revalidated.

**Entity cache updates and query cache invalidation must coordinate.** Evicting entity ID 2 does not replace invalidating the query result list.

### 11.2. The update-timestamps region is not an ordinary cache you can evict arbitrarily

Hibernate's query cache relies on metadata tracking **recently modified query spaces**. Misconfiguring expiration or eviction on the **update-timestamps** region wipes invalidation markers while stale query results survive. Depending on implementation/version, this causes stale reads or unexpected misses.

Operational rules:

1. Verify the exact **update-timestamps region name** for your Hibernate version (defaults change across versions).
2. Never let invalidation markers **expire or evict sooner** than dependent cached query results.
3. Configure timestamps regions for long retention / no eviction per provider guidance, sizing cluster memory appropriately.
4. Test queries after entity updates on the real provider and across multiple JVMs/`SessionFactory` instances in clusters.

Never borrow TTLs from Caffeine/Redis `@Cacheable` for the timestamps region: they are **two completely separate caching systems**.

## 12. Which Changes Typically Invalidate the Query Cache?

| Data mutation path | ORM awareness of dependency change | Risk if missed |
| --- | --- | --- |
| `EntityManager.persist`, `merge`, `remove` via Hibernate | ORM knows affected entities/query spaces at flush | Check commit timing and visibility |
| HQL/JPQL bulk update/delete via Hibernate | ORM applies corresponding broad space invalidation | Bypasses persistence context; managed entities go stale |
| Native SQL executed via Hibernate | Depends on query-space sync and API/metadata; may over- or under-invalidate | Stale query cache or excessive eviction |
| Raw JDBC outside Hibernate | Hibernate receives no automatic notification | Query results cache goes stale |
| Another microservice writing directly to DB | No automatic cross-service ORM invalidation | Stale query results post-write |
| Database triggers / jobs / ETL | Modifies tables unseen by Hibernate | Update timestamps stay unchanged |
| Redis/Spring cache updates | Does not signal Hibernate query spaces | Separate query cache stays stale |

Invalidation varies by Hibernate version, query spaces, JDBC/native SQL sync, and cache strategy. **Never claim all native queries skip invalidation**, nor assume the ORM automatically infers every table touched by complex native SQL.

### 12.1. Out-of-ORM SQL updates are a classic trap

```text
t0: Hibernate query cache holds activeProductIds=[1,2,3]
t1: another service runs raw JDBC:
    UPDATE products SET status='ACTIVE' WHERE id=4
t2: current Hibernate SessionFactory receives no table-change signal
t3: query cache keeps returning [1,2,3] until another policy invalidates it
```

This is a **real risk**, not a claim that all configurations fail: some systems publish out-of-ORM invalidations. Whenever multiple independent writers mutate the database, **establish a durable invalidation source** rather than relying solely on one `SessionFactory`'s local query-space timestamps.

### 12.2. Query caches do not read database redo logs

Using CDC/outbox requires application-level event pipelines; Hibernate query caches do not consume arbitrary DB change streams automatically. For reliable invalidation:

- Route writes through the owning service/Hibernate when feasible;
- Emit post-commit invalidations via outbox with replay and idempotency;
- Evict/refresh affected query regions;
- Use hard-bounded TTLs or switch to precomputed read models;
- Skip query-caching results that cannot be invalidated reliably enough.

## 13. Bulk Updates/Deletes and Stale Persistence Contexts

A bulk update bypasses hydrating and invoking lifecycle hooks on individual managed entities:

```java
int changed = entityManager.createQuery(
    "update Product p set p.status = :newStatus " +
    "where p.tenantId = :tenant and p.categoryId = :category")
    .setParameter("newStatus", Status.INACTIVE)
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .executeUpdate();
```

After a bulk update, `Product` entities **already loaded in the current persistence context** keep old fields. Hibernate/JPA cannot update every managed Java object in L1 from an arbitrary SQL bulk statement. Therefore:

1. Consider `flush`ing pending edits before bulk operations when needed.
2. `clear` or `refresh` affected managed entities per policy to avoid stale state.
3. Verify Hibernate/provider L2 and query-cache invalidation; do not equate that with L1 clearing.
4. Never re-cache stale L1 state into Spring/Redis after a bulk write.

In Spring Data JPA, `@Modifying(clearAutomatically = true)` and `flushAutomatically` assist update methods, provided you know exact flush/clear timing and transaction boundaries. Never enable clearing casually when entities hold unflushed edits.

### 13.1. Entity `@Version` does not enforce optimistic checks on bulk SQL

JPQL bulk updates and raw SQL can bypass standard managed-entity version checks. If caching relies on `dataRevision`/`@Version`, ensure bulk updates explicitly increment versions or trigger invalidation. Never assume every `UPDATE products` bumps revisions automatically just because `@Version` is declared.

## 14. Native SQL and "Synchronized Query Spaces"

Hibernate lets native queries declare touched query spaces for cache synchronization. Depending on version/API, call methods like `addSynchronizedEntityClass` or `addSynchronizedQuerySpace` on `NativeQuery`.

Illustrative API pattern:

```java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = entityManager.unwrap(Session.class);

NativeQuery<Long> q = session.createNativeQuery(
    "select p.id from products p " +
    "where p.tenant_id = :tenant and p.category_id = :category " +
    "order by p.id",
    Long.class);

q.addSynchronizedEntityClass(Product.class);
q.setParameter("tenant", tenantId);
q.setParameter("category", categoryId);
q.setCacheable(true);
q.setCacheRegion("product.query.nativeByCategory.v1");

List<Long> ids = q.getResultList();
```

This is a **Hibernate API illustration**, not portable JPA; exact signatures for native typed mapping, generics, and methods vary by Hibernate version. Check your version's API and test against real SQL in development.

**Key meaning:** declaring affected query spaces tells the ORM **what the query depends on** for freshness/invalidation. Native queries touching views, CTEs, functions, or multi-table joins depend on **multiple spaces**; synchronizing only `Product.class` when the query also reads inventory/pricing misses updates.

### 14.1. Never guess query spaces solely from the return type

A query:

```sql
SELECT p.id
FROM products p
JOIN product_prices x ON x.product_id = p.id
WHERE x.currency = :currency AND x.amount <= :maxPrice;
```

returns `Product` IDs yet depends on **`product_prices`**. If prices change while the query cache tracks only `products`, results stay stale. Declare dependencies matching the real SQL, or skip caching the query if invalidation cannot be tracked cleanly.

## 15. Cache Consistency Depends on Transactions, Flushing, and Isolation

In a transactional service:

```text
T1: BEGIN
T2: EntityManager persists Product(id=4, ACTIVE)
T3: query active products before flush/commit
T4: COMMIT
T5: another transaction reads query cache
```

Outcomes depend on Hibernate flush mode, transaction isolation, query execution, cache write ordering, and invalidation. Never assume "query caching is enabled" guarantees uncommitted or cross-transaction visibility per custom contracts.

### 15.1. Query caches do not replace snapshot isolation

Transactions under `READ_COMMITTED` or `REPEATABLE_READ` follow database visibility rules. ORM query caching sits above that; test how caching interacts with your isolation levels. Caching **never upgrades** a system to serializable or linearizable reads.

### 15.2. Spring `@Transactional` does not combine all caches into one transaction

Database transactions, Hibernate L2, query-results regions, and Spring Redis caches often span separate backends. Spring's `@Transactional` never merges them into **one atomic commit across DB + Redis + Caffeine**.

For critical data consistency:

- Invalidate after **successful commit**, not before the DB decides;
- Use outboxes with bounded retries when lost invalidations are unacceptable;
- Block late loaders from writing older versions;
- Use read-your-writes watermarks or authoritative DB reads where strict guarantees apply;
- Consider skipping query caching for ultra-freshness-sensitive queries.

### 15.3. Spring `@Cacheable` outside transactions can mask ORM logic

When service `@Cacheable` returns a cached DTO, the method body never runs, so `@Transactional` and `EntityManager` inside it **are bypassed**. That makes sense for read-only service caches, provided validation, authorization, and auditing **execute before the cache hit** when required per request.

## 16. Multi-Tenancy, Security Filters, and Soft Deletes

Query caching in multi-tenant applications requires extreme care. SQL/HQL outputs can depend on:

```text
tenantId
currentRole / permission scope
locale
softDelete flag
businessDate / effectiveTime
featureFlags / priceTier
enabled Hibernate filters
database-level row-level security context
```

Not all of these enter the ORM cache key automatically; predicates enforced **outside the ORM** (DB row-level security, session variables, interceptor security predicates) require explicit design and verification.

### 16.1. Cross-tenant leaks from under-scoped query cache keys

```text
Tenant A: SELECT * FROM products WHERE category='books'
Tenant B: SELECT * FROM products WHERE category='books'
```

If an app relies on PostgreSQL RLS set outside ORM bind parameters without differentiating context in the query key, cached results risk leaking across tenants. Never assume Hibernate automatically knows your thread-local security context.

Safeguards:

1. Bind verified tenant IDs in query predicates/parameters or use Hibernate's verified multi-tenancy integration.
2. Isolate cache namespaces/regions/`SessionFactory` instances per tenant if architecture requires.
3. Test two tenants sharing identical IDs/categories with distinct data.
4. Avoid caching queries governed by dynamic permission policies lacking proper versioning/invalidation.
5. **Enforce authorization separately**; a query cache hit does not prove caller permission.

### 16.2. Soft deletes and filter mutations

`@Where`, `@Filter`, or soft-delete logic alters result sets. Moving an entity from `ACTIVE` to `DELETED` must invalidate query result lists regardless of L2 entity updates. Whenever filter predicates depend on request params, test that cache keys distinguish them.

### 16.3. Time-dependent data or out-of-DB policies

If permissions update in an external IdP without mutating DB entities, Hibernate query spaces emit zero timestamp updates. Never query-cache an "authorized items" list driven solely by DB entity timestamps if permission truth lives outside the ORM.

## 17. Region Sizing: Query Results and Update Timestamps Have Different Lifecycles

When configuring a Hibernate cache provider, typical regions are:

- **Entity region:** caches state per entity ID; domain-matched strategy and expiry.
- **Collection region:** caches associations if opted in.
- **Query results region:** caches opt-in query outputs; split by query family if needed.
- **Update timestamps region:** metadata verifying whether query cache entries remain valid.

Never apply a uniform `5-minute` TTL to every region just because "cache TTL is 5 minutes." Keep **invalidation markers alive long enough to catch stale query results**. Default Hibernate region names vary by version; use your stack's **actual region names and provider configs** rather than blindly copying old guides.

### 17.1. Query cache TTL and update timestamp TTL are not the same value

Suppose the query result cache retains entries for 10 minutes. If the `products` update marker evicts after 1 minute, the system forgets "`products` updated" while old cached query results linger. Even if results were valid at creation time, **timestamp-based invalidation breaks once markers disappear**.

That is why Hibernate guidance warns **never to let the update-timestamps region expire or evict lightly**. Check provider eviction/TTL behavior and missing-timestamp semantics—never extrapolate from Spring Redis/Caffeine configs.

### 17.2. Region TTL does not replace invalidation events

Short TTLs cap stale age under out-of-ORM writers, yet **do not replace** synchronized updates/query-space invalidation. For transactional prices or permissions, even 1 minute of staleness is unacceptable—a business contract problem, not just shrinking TTL.

## 18. Query Region Invalidation: Which Region and When?

If one query-results region serves many categories or tenants, wiping all of it triggers load spikes. If a query depends on multiple tables, evicting only one entity's L2 region is **insufficient**.

Model:

```mermaid
flowchart TD
    W["Writer commits products change"] --> U["ORM records query-space update"]
    U --> T["Update timestamps metadata"]
    Q["Repeated JPQL request"] --> R["Query result cache lookup"]
    R --> V{"Result still valid per timestamps?"}
    V -->|No| DB["SQL database: recompute result"]
    V -->|Yes| C["Reuse query result"]
    DB --> P["Publish new query result"]
```

With external writers, design deliberate invalidation paths (evict targeted query regions, invalidate affected query spaces via appropriate APIs, version namespaces, or disable query caching there). `SessionFactory.getCache()` exposes region-eviction methods per Hibernate version; **evicting a query region does not evict all entity L2 entries, and vice versa**.

### 18.1. Never purge all caches on a single row edit

A "safe" yet performance-destructive anti-pattern:

```text
On every UPDATE products:
  evict all query regions
  evict all entity regions
  clear Spring Redis DTO cache
```

Under high write QPS, caches stay cold, causing stampedes and DB overload. Better:

- Scope query result regions by **dependency domain**;
- Opt in only high-reuse query shapes;
- Rely on Hibernate query-space invalidation for ORM writes;
- For high-churn data, prefer read models/aggregate snapshots over query caches;
- Measure evictions and resulting SQL after every commit.

### 18.2. Query cache metadata does not purge CDNs

When API responses pass through a CDN, updating Hibernate query-space timestamps invalidates ORM query caches without **purging cached HTTP responses at the CDN** or **clearing Caffeine L1 in Spring Cache services**. Design end-to-end invalidation contracts.

## 19. Query Caching and the N+1 Problem

Query:

```java
List<Product> products = repository.findByCategory(categoryId);

for (Product p : products) {
    // p.getBrand() may be LAZY and fire individual queries
    log.info("Brand: {}", p.getBrand().getName());
}
```

If each product lazy-loads `Brand` via its own `SELECT`, a query result cache hit **does not eliminate N+1**. Even with the `Product` list cached, `Brand` associations still fire separate loads unless covered by L1/L2 hits.

Optimizations to consider **before** query caching:

| Issue | Technique to consider |
| --- | --- |
| N+1 to-one | `JOIN FETCH`/`EntityGraph`, batch fetching, projections |
| N+1 to-many | Batch fetching, dedicated queries, DTO aggregations |
| Row explosion from collection fetch joins | Tune fetch plans, split queries, avoid broken pagination |
| Slow filter/sort query | Indexes, sargable predicates, query plans, DB statistics |
| Expensive count query | Read models/precomputed counts, properly invalidated caches |
| Low-repeat query | Skip query caching; optimize SQL/indexes |
| High-churn dataset | CQRS / materialized views / event-driven snapshots |

### 19.1. Measure SQL, not just JPA repository method calls

A single repository call can emit **1 + 100 SQL** statements via N+1; a query cache hit cuts the initial query while still emitting lazy-association SQL afterward. Use SQL instrumentation or Hibernate Statistics to count actual SQL rather than method invocations.

## 20. When to Cache Projections/DTOs Instead of Entities

Projections fit better when APIs need only a few fields:

```java
public record ProductCard(
    Long id,
    String sku,
    String name,
    java.math.BigDecimal displayPrice
) {}
```

```java
List<ProductCard> cards = entityManager.createQuery(
    "select new com.example.ProductCard(" +
    "p.id, p.sku, p.name, p.displayPrice) " +
    "from Product p where p.tenantId = :tenant " +
    "and p.categoryId = :category " +
    "order by p.createdAt desc, p.id desc",
    ProductCard.class)
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .setMaxResults(20)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

Class/package/fields are illustrative and must match project constructors/mappings. Projections skip entity/association hydration, yet Hibernate query caching over scalar/constructor results still incurs storage and invalidation overhead. Never assume DTO projections + query cache automatically beat entity L2; benchmark both.

### 20.1. How does Spring DTO service caching differ from query-cache projections?

```java
@org.springframework.cache.annotation.Cacheable(
    cacheNames = "productCardsV2",
    key = "#tenantId + ':' + #categoryId + ':' + #page"
)
public List<ProductCard> cards(
        String tenantId, Long categoryId, int page) {
    return repository.findCards(tenantId, categoryId, page);
}
```

Spring caching skips the entire method body on hits, yet **Hibernate query-space invalidation does not evict this DTO cache** when `products` changes. You need TTLs, post-commit invalidation, versioned namespaces, and protection against mutable DTOs or cross-tenant leaks. Raw string keys above illustrate the idea only; use collision-free encoding including page size and sort if outputs depend on them.

### 20.2. Never query-cache oversized result sets

An unpaginated query returning 50,000 IDs/tuples creates massive entries, eating memory, network, and serialization time. Combined with frequent invalidation, caching it is **pure waste**. Enforce limits, pick hot queries, and inspect result-size distributions.

## 21. How to Pick Queries Worth Query-Caching

A cacheable query pays off when:

- **Many requests repeat identical predicates/parameters/paging**, yielding strong reuse.
- SQL to compute the result set burns significant DB CPU/IO saved on hits.
- Result sets **do not churn constantly**, avoiding nonstop query-space invalidation.
- Result cardinality is moderate, keeping memory and serialization reasonable.
- Queries lack hidden dynamic inputs (`now()`, out-of-ORM roles, unscoped DB RLS).
- The L2/query cache provider offers **matching topology and invalidation** across pods.

**Never enable query caching on every repository method.** Search queries with 20 free-form filters spawn millions of key combinations with near-zero per-key reuse despite high overall QPS.

### 21.1. Selection matrix

| Sample query | Reuse | Update rate | Initial assessment |
| --- | --- | --- | --- |
| Popular category product listing, page 0 | High | Low/moderate | Strong query-cache candidate |
| Immutable config list by version | High | Very low | Good fit; sometimes entity L2 or Spring DTO suffices |
| Per-tenant product count | Moderate | High | Caution; constant invalidation may keep cold |
| Free-text search with arbitrary queries | Low per key | High | Prefer search engine/indexes over ORM query cache |
| Arbitrary page 9,999 with deep offset | Very low | Moderate | Minimal benefit, key churn |
| Prices "effective right now" | Moderate | Time/rule-dependent | Caution; needs expiration/time buckets |
| User's current permissions list | Possibly high | Sensitive | Skip caching without strict revocation/scope control |
| Nightly report aggregate | High intraday | Periodic | Cache versioned snapshot or materialized view |

**Every assessment is a hypothesis to benchmark**, not an absolute ban. Table size, indexes, result sizes, and real write rates decide.

### 21.2. Hit rate is not the whole story

A 95% hit rate on a 0.1 ms query delivers negligible savings while adding metadata/invalidation overhead. A 60% hit rate on a 200 ms query can be well worth it if freshness and overhead check out.

Judge by **DB CPU/IO saved, API p95/p99 gains, and post-write correctness**.

## 22. Cost Model: A Query Hit Is Not Always a Fast Request

Consider an entity-returning query yielding 20 products:

```text
Without query cache:
  Indexed SELECT query          =  8 ms
  Entity hydration              =  2 ms
  Total                         ≈ 10 ms

Query cache hit, layout needing entity resolution:
  Query cache lookup            =  1 ms
  20 entity L2 lookups          =  2 ms
  5 entity L2 misses × 2 ms     = 10 ms
  Total                         ≈ 13 ms
```

Figures are **purely illustrative** to show a query cache hit can run **slower than good SQL** when entity L2 misses or serialization/remote-cache RTTs dominate. In versions/layouts storing fuller state, resolution paths and costs shift.

### 22.1. Component break-even

```text
T_no_cache ≈
    querySQL + DB_rows_transfer + ORM_hydration

T_query_cache_hit ≈
    queryCacheLookup
  + resultDeserialization
  + entityStateResolution (if needed)
  + lazyAssociationsSQL (if any)

Benefit ≈ T_no_cache - T_query_cache_hit
```

When `Benefit < 0`, query caching worsens latency despite reporting "hits." Measure **p95/p99**—not averages—because cache networks, GC, and DB pools drive tail latency.

### 22.2. Invalidation carries hidden costs

Suppose a hot query sees 100 req/s and gets invalidated 20 times/s by writes. Even with hits between invalidations, each invalidation can spark concurrent reloads (stampede). Unless the provider coalesces identical query keys, the DB catches multiple `SELECT` bursts after every invalidation.

**Net benefit** must subtract:

- Cache writes, reads, and serialization;
- Memory for query results and update timestamps;
- Invalidation fan-out and replication network;
- Origin DB work on expiries and evictions;
- Secondary entity loads / lazy associations;
- Operational/debugging consistency overhead.

## 23. Query Key Cardinality and Cache Stampedes

A parameterized query:

```text
tenantId × categoryId × status × locale × page × pageSize × sort
```

spawns vast variants, even though a tiny slice dominates traffic.

### 23.1. Skewed key distribution example

```text
Total query requests: 10,000 requests/minute
80% hit 20 hot combinations
20% hit 8,000 unique combinations
```

Hot combinations are worth caching; the long tail creates **churn** and evictions. Mitigations:

1. Opt in only a few fixed, high-reuse queries.
2. Canonicalize parameters by domain to collapse synonymous variants.
3. Cap cached page/size/query variants if providers and policies permit.
4. Separate hot-result regions from long-tail regions.
5. Size TTLs/entry counts and track put-to-hit ratios.

### 23.2. Concurrent misses post-invalidation

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant Q as Query cache
    participant DB as Database
    A->>Q: GET same query K
    B->>Q: GET same query K
    C->>Q: GET same query K
    Q-->>A: STALE / MISS
    Q-->>B: STALE / MISS
    Q-->>C: STALE / MISS
    A->>DB: SELECT...
    B->>DB: SELECT...
    C->>DB: SELECT...
```

Never assume Hibernate's query cache provides **cross-session/cross-pod single-flight** on matching keys. Some providers offer locking/coordination depending on implementation.

**Limit bursts via:**

- Small hot query/result sets with quota-bounded post-commit refreshes.
- Connection pools and origin concurrency caps.
- Application-layer coalescing on ultra-expensive, permissible paths.
- Moving aggregates to periodically updated read models under heavy writes.
- Avoiding clearing the entire query cache per transaction.

### 23.3. Do not treat Redis distributed locks as a universal cure

Cross-pod locking so one instance recomputes query K needs timeouts, fencing, owner tokens, crash handling, and key versioning. Overly broad locks inflate latency; locks expiring mid-load allow duplicate loaders. Before building distributed locks, verify whether ORM query caching **actually** triggers harmful stampedes or if read models/optimized SQL are simpler.

## 24. Caffeine, Redis, and JCache: Picking a Provider for Hibernate

One Spring Boot app can simultaneously wire:

```text
Spring CacheManager:        RedisCacheManager / CaffeineCacheManager
Hibernate RegionFactory:    JCache provider or compatible Hibernate provider
Hibernate Query Cache:      uses RegionFactory regions
Hibernate Entity L2 Cache:  also uses RegionFactory regions
```

These components **do not automatically connect just by sharing dependencies**. If Spring Cache uses Redis while Hibernate L2 uses an in-JVM JCache provider, **ORM query/entity caches remain JVM-local**, unshared with Spring's `RedisCacheManager`.

### 24.1. Caffeine in Hibernate vs. Caffeine in Spring

Native Caffeine / `CaffeineCacheManager` is an ultra-fast JVM-level cache. A **compatible JCache provider** can back Hibernate with Caffeine via Hibernate JCache integration when dependencies/versions align. Still:

- Distinct cache managers do not automatically share entries.
- Query/result region TTL/eviction must obey Hibernate provider contracts.
- Multi-pod local caches get no automatic global invalidation just because every pod runs Caffeine.

When independent JVMs share a database, **local Hibernate query cache metadata** misses updates committed on peer JVMs unless the provider/invalidation topology bridges them.

### 24.2. Does Redis become Hibernate L2 automatically?

**No.** Redis is a general storage backend; backing Hibernate L2/query caches with Redis requires a **RegionFactory/adapter/provider** supporting Hibernate region, concurrency, and timestamp semantics. Never instinctively swap in `RedisTemplate`/`RedisCacheManager` as a Hibernate query cache.

To keep complexity down:

- Skip Hibernate query caching; keep entity L2 local where safe and sufficient.
- Cache DTO results in Spring Redis with app-managed invalidation.
- Or adopt an officially supported, thoroughly tested distributed Hibernate cache provider.

Each choice defines a different **invalidation owner**. Mixing them carelessly creates hard-to-trace staleness.

### 24.3. Cluster timing, replication, and metadata durability

Distributed providers expose query cache metadata and entity regions to network lag, replica lag, and failovers. Serving stale query results after failover is a real risk if **update-timestamp markers** lack matching durability/replication. Never assume asynchronous Redis replication yields a strongly consistent distributed Hibernate query cache.

## 25. Multi-Pod: Does One Write Invalidate Everywhere?

Three Spring Boot pods:

```mermaid
flowchart LR
    A["Pod A: Hibernate SessionFactory + query cache"] --> DB["Database"]
    B["Pod B: Hibernate SessionFactory + query cache"] --> DB
    C["Pod C: Hibernate SessionFactory + query cache"] --> DB
    A -. "Event/region coherence if configured" .-> B
    B -. "Event/region coherence if configured" .-> C
```

If A updates the DB and invalidates **only A's local query-results region**, B and C keep serving stale results. Cluster query-cache consistency depends on:

- Whether timestamp/result regions are shared or local;
- Whether the cache provider runs notification/coherence protocols;
- Post-commit invalidation triggers and network-retry handling;
- Event/version ordering and offline-pod recovery;
- Correct tenant/filter/query-space metadata.

### 25.1. What if you lack distributed invalidation?

Options per contract:

1. **Disable ORM query caching** when pods write continuously without coherence.
2. Adopt a supported distributed cache provider and test cross-pod invalidations after commits.
3. Cap staleness with short TTLs while accepting no strong freshness inside the window.
4. Add custom outbox/pubsub invalidation **with durable replay** when events cannot be lost, guarding against version regression.
5. Cache results/read models at the application layer using versioned snapshots and single-owner updates.

**TTLs never replace authorization or revocation.** Without guaranteed coherence, sensitive queries must read the DB directly.

## 26. Hands-On Measurement with Hibernate Statistics

Hibernate's `Statistics` exposes **query cache hits/misses/puts**, entity L2 stats, and prepared SQL counts (API names vary by version). Read-only diagnostic snippet:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics stats = sessionFactory.getStatistics();

long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();
long entityL2Hits = stats.getSecondLevelCacheHitCount();
long entityL2Misses = stats.getSecondLevelCacheMissCount();
long preparedStatements = stats.getPrepareStatementCount();
```

`entityManagerFactory` is injected by Spring/JPA, with Hibernate statistics enabled so counters increment. This snippet reads counters only; it includes no timers and does not replace SQL tracing.

### 26.1. Never query twice inside one persistence context and claim L2 hit

Common faulty test:

```java
@Transactional
void testSomething() {
    Product a = entityManager.find(Product.class, id);
    Product b = entityManager.find(Product.class, id);
    // Second call may return from L1; proves nothing about entity L2.
}
```

To isolate L1/L2/query:

1. **Seed data** and commit before starting measurements.
2. Run the cacheable query inside one transaction/`EntityManager`.
3. End that transaction and open **another transaction/`EntityManager`** with identical query parameters.
4. Compare `query cache hit/miss` and **SQL count**; separately test `find` by ID for entity L2.
5. Mutate an entity/table in another transaction; confirm query results recompute.
6. For cross-node invalidation, write on Node A and read on Node B—never assume one Spring `TestContext` simulates a cluster.

### 26.2. Integration test example with `TransactionTemplate`

Assuming `ProductRepository.cachedIdsByCategory(...)` is a JPA query method annotated with `@QueryHints` for Hibernate query caching returning `List<Long>`, sharing `EntityManagerFactory` with `TransactionTemplate` and `SessionFactory`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class QueryCacheIntegrationTest {
    @Autowired
    TransactionTemplate tx;

    @Autowired
    ProductRepository repository;

    @Autowired
    SessionFactory sessionFactory;

    @Test
    void sameQueryAcrossTransactionsCanHitQueryCache() {
        Statistics stats = sessionFactory.getStatistics();
        stats.setStatisticsEnabled(true);

        // Must seed test data and commit before clearing counters.
        // Setup must also ensure region/query keys aren't pre-populated
        // by another parallel test.
        stats.clear();

        List<Long> first = tx.execute(status ->
            repository.cachedIdsByCategory("tenant-A", 9L));
        long hitsAfterFirst = stats.getQueryCacheHitCount();

        List<Long> second = tx.execute(status ->
            repository.cachedIdsByCategory("tenant-A", 9L));
        long hitsAfterSecond = stats.getQueryCacheHitCount();

        assertNotNull(first);
        assertEquals(first, second);
        assertTrue(hitsAfterSecond > hitsAfterFirst,
            "Expected query cache hit across distinct transactions");
    }
}
```

**Illustrative skeleton:** repository method, cache provider, and fixtures must be wired, query caching enabled, and regions/data isolated. Not guaranteed under JTA or differing `EntityManager` lifecycles. In multi-test/concurrent processes, `stats.clear()` and global counters introduce flakiness; isolate suites or inspect per-region metrics using version-appropriate APIs.

**What does the assertion prove?** That query result cache hits rose on the second call. It **does not guarantee SQL count = 0**, since the cached layout might still hydrate entity states or associations.

### 26.3. Testing invalidation after updates

```text
Setup:
  Seed Product p4 as DRAFT, commit.
  Run cached ACTIVE query -> [p1,p2,p3].

Act:
  In another transaction via Hibernate,
  set p4.status = ACTIVE, flush and commit.

Assert:
  A fresh transaction running the same cacheable query
  observes p4 in the result set.
  The old query cache entry is no longer valid.

Extension:
  Test a native SQL/JDBC writer outside Hibernate.
  Without an invalidation event, the test may expose staleness.
```

Compare both contents and ordering on query sets—never count length alone. An update can change ordering while leaving count unchanged.

## 27. Fair Benchmarking: Cut SQL Without Increasing Data Errors

A reliable benchmark compares three configurations across identical datasets, request distributions, and write rates:

| Scenario | L1 | Entity L2 | Query result cache |
| --- | --- | --- | --- |
| Baseline A | Standard persistence context | Off | Off |
| Baseline B | Standard persistence context | On for suitable entities | Off |
| Candidate C | Standard persistence context | Selectively on | On for fixed queries |

Optionally add Candidate D: Spring Redis/Caffeine DTO caching **instead of** Hibernate query caching, holding both to identical consistency contracts. Never pit `TTL=10m, stale allowed` against `always fresh DB read` and declare caching faster while ignoring correctness.

### 27.1. Workload modeling real traffic

```text
Dataset:
  2M Products across 100 tenants, 1,000 categories
  20 hot categories take 70% of traffic
  30% requests on page 0, 70% on deeper pages

Read workload:
  ACTIVE queries by tenant/category/page
  mixed count / projection queries

Write workload:
  inserts/deletes/status or category updates
  parallel native SQL jobs if production runs them

Ratio:
  80% reads / 20% writes (illustrative example only)
```

80/20 is not universal. Derive ratios from real access logs/metrics; avoid 100%-read benchmarks when production mutates tables continuously.

### 27.2. Metrics to record

| Metric | Measured via | Criterion |
| --- | --- | --- |
| SQL statements/request | Hibernate stats, SQL tracer | Did it genuinely drop? |
| DB CPU/IO/locks | Database metrics | Did origin resource cost drop? |
| ORM query cache hit/miss/put | Hibernate Statistics | Reused or churning? |
| Entity L2 hit/miss/put | Hibernate Statistics | Do entity states hit or fall back to DB? |
| Result size / key count | Cache provider metrics | Within RAM budget? |
| API p50/p95/p99 | Load test/APM | Did end-user latency improve? |
| GC pauses/heap | JVM profiler/metrics | Does serialization/retention hurt GC? |
| Update-to-visible latency | Consistency tests | Do readers see commits within SLA? |
| Wrong tenant/permission responses | Contract tests / security alerts | Must be zero per contract |
| Failure recovery | Fault injection | Can origin survive cache outages? |

**Never benchmark on one pod** if production runs multi-pod with local providers. For distributed caches, network RTT, replication/failover, and query-region invalidation can completely flip net gains.

### 27.3. Spotting "great hit rate yet origin still hammered"

Illustrative example:

```text
Query cache hits:           98%
Entity L2 misses/query:    15
DB lazy selects/query:      8
Total SQL per request:     23
```

Looking only at 98% hits suggests victory. Yet firing 23 SQL statements for materialization/associations means tuning fetch plans beats enlarging the query cache.

## 28. When Strong Freshness Is Needed: Bypass Caches Deliberately

Not every query can read unverified cached copies:

- Inventory / stock reservation decisions;
- Balance checks or payment statuses;
- Checking recently revoked permissions/keys;
- Read-after-write requiring a specific revision;
- Row-locking queries (`SELECT FOR UPDATE` / pessimistic locks).

### 28.1. Bypassing the ORM query cache

Do not mark sensitive queries `cacheable=true`; Hibernate query caching is **opt-in per query**. If a shared abstraction enables it by default, override explicitly on sensitive paths:

```java
// This query deliberately avoids opting into the query-result cache.
List<Product> items = entityManager.createQuery(
    "select p from Product p where p.tenantId = :tenant",
    Product.class)
    .setParameter("tenant", tenantId)
    .setHint("org.hibernate.cacheable", false)
    .getResultList();
```

**Warning:** turning off query result caching does not disable entity L2 or the persistence context. To guarantee "read freshest DB state per isolation," also control `CacheRetrieveMode`/`CacheMode`, flush/clear/refresh, and transaction isolation per policy. Never equate "`cacheable=false` = SQL always returns globally newest state" when L1 holds old entities or read replicas lag.

### 28.2. JPA shared cache mode affects entity L2, not query cache semantics

JPA provides `CacheRetrieveMode` and `CacheStoreMode` to control shared entity cache interactions on supported APIs; they do not replace `org.hibernate.cacheable` for query results. For strict consistency, confirm exactly **which caches** are bypassed and test SQL/entity state in real transactions.

### 28.3. Never infer pessimistic locking from cached results

A `PESSIMISTIC_WRITE` query requires database row locks per isolation/provider. Never treat a cached query ID list as proof that rows are locked in the DB. Review Hibernate's cache-and-lock interactions and test locking queries against the real DB rather than checking cache hits.

## 29. Runbook When Query Caching Causes Staleness or Higher Latency

### Phase A — Pinpoint the stale source

1. Is the result set wrong or entity state wrong? Missing/extra IDs, wrong order, stale fields?
2. Is the request inside **the same L1 `EntityManager`** or a fresh Session?
3. Was there a query result cache hit? What were entity L2 hits/misses?
4. Is an outer Spring `@Cacheable`/Redis DTO cache hitting and skipping the ORM?
5. Did writes go through Hibernate or JDBC/jobs/triggers/other services?
6. Does the query use soft deletes, tenants, RLS, `now()`, or permissions absent from the cache key?
7. Did the update-timestamps region evict/expire too early, misconfigure provider, or fail to sync across pods?

### Phase B — Mitigate blast radius while investigating

1. On correctness-critical endpoints, **bypass the query cache** or route reads to the origin per contract.
2. If one query region clearly holds corrupt data, evict/invalidate **that specific region** after assessing DB load impact.
3. Protect the DB with admission control, bounded query concurrency, timeouts, and circuit breakers.
4. Never run `FLUSHALL` on shared Redis or evict every ORM region for one bad key without checking blast radius.
5. On cross-tenant/security leaks, prioritize blocking/restoring correctness over hit rate or latency.

### Phase C — Fix the root cause

- Stale L1 entity state: adjust transaction scope, clear/refresh appropriately.
- Stale entity L2: fix updates/evictions and concurrency strategy/provider.
- Stale query results: fix query-space dependencies, timestamps, external writes, and query cache key context.
- High SQL despite query cache hits: inspect entity L2 misses, N+1s, fetch plans, projections, and layout.
- Cache churn: reduce cached query variants, optimize SQL/indexes, or move to read models.
- Multi-node incoherence: fix provider/invalidation topology or turn off query caching for that path.

### Phase D — Verify recovery

```text
Recovered when:
  Queries return accurate post-commit result sets per contract
  Zero cross-tenant/role leaks
  DB query rate/p99 back below threshold
  Query cache hits look healthy without triggering N+1
  L1/L2/query results conform to current schema/version
  No retry/cold-cache storms post-eviction
```

Seeing Redis/Caffeine/Hibernate report "healthy" or "rising hit rate" does not prove query results are accurate.

## 30. Practice Scenario: Caching Product Lists by Category

### 30.1. Context

Application characteristics:

- `Product`: `tenantId`, `categoryId`, `status`, `createdAt`, `price`, `version`.
- Hot categories repeat `tenant/category` on page 0 under heavy traffic.
- Workers update product statuses via Hibernate, while a nightly import runs raw JDBC.
- API returns public product pages while strictly isolating tenants.

### 30.2. Experimental design

```mermaid
flowchart TD
    A["GET /tenants/{tenant}/categories/{id}/products?page=0"] --> B["Authorize tenant + normalize params"]
    B --> C["Spring service"]
    C --> D["Hibernate query cacheable?"]
    D -->|Valid HIT| E["Resolve projection/entities + associations"]
    D -->|MISS/STALE| F["Database indexed SELECT"]
    F --> G["Populate query result cache"]
    G --> E
    E --> H["Build public ProductCard response"]
    H --> I["HTTP Cache-Control/ETag if policy permits"]
    W["Product writer commits"] --> J["ORM query-space invalidation"]
    J --> D
    X["Nightly JDBC import"] --> K["Required outbox/change notification"]
    K --> D
```

**Not yet full production design:** external import event paths must be wired reliably, pagination/tenant predicates normalized, and providers must support multi-node coherence.

### 30.3. Scope of cached keys

```text
tenant = "A"
category = 9
status = ACTIVE
page = 0
size = 20
sort = createdAt DESC, id DESC
locale = "vi-VN" added only if query/result actually depends on locale
```

Never key solely by SKU or category if output depends on tenant, page, size, sort, and filters. If locale is applied post-query in the service from a separate translation table, align ORM query dependencies with outer caches; never inject arbitrary raw HTTP headers into query keys.

### 30.4. Experiment plan

1. **Baseline:** add proper indexes on `(tenant_id, category_id, status, created_at, id)` matching real workloads, caching off.
2. Enable **entity L2** for `Product` if by-ID reuse is high; measure `find` vs. list query SQL separately.
3. Opt into **query caching solely for page 0 of hot categories** where the chosen query enforces clean predicates (in service or repository).
4. Run mixed read/write load; record query cache hits/misses and prepared SQL statements.
5. Commit `DRAFT -> ACTIVE` via Hibernate; confirm new queries pick up the added ID.
6. Run the nightly JDBC import; verify invalidation events—or fix/disable query caching on that path if gaps appear.
7. Test multi-pod: write on A, read on B, verifying result sets and field states agree.
8. Record provider RAM/GC/network costs and recovery time after cache clear.

### 30.5. "Do not use Hibernate query cache" can be the right answer

If `products` mutates constantly so query caches invalidate nonstop, yet hot page 0 needs speed, a better option may be a **precomputed `ProductCard` read model** updated via events and keyed with a generation/revision. Pick the architecture backed by benchmarks and correctness—**not merely because Hibernate includes the feature**.

## 31. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Once Hibernate entity L2 is on, all `WHERE` queries hit cache." | Entity caches key by ID; predicate-based result sets require a query/result mechanism. |
| "Query caches always store only entity IDs." | Stored layout/state varies by Hibernate version, query shape, and config. |
| "Query caches always store full entities." | Not true across versions/layouts; state may still resolve from L1/L2/DB. |
| "JPA L1 caches across all HTTP requests." | Persistence contexts bind to `EntityManager`/Session, not shared cross-request by default. |
| "Two `find` calls in one transaction prove L2 hits." | Both can return the same managed entity from L1. |
| "Spring `@Cacheable` and JPA `@Cacheable` are the same." | Spring method-result cache vs. JPA entity shared cache are completely different. |
| "Enabling `hibernate.cache.use_query_cache` caches every query." | Queries usually opt in individually via Hibernate hints/APIs. |
| "Configuring `RedisCacheManager` makes Hibernate use Redis for query caching." | Hibernate needs its own `RegionFactory`/provider; it does not bind Spring caches. |
| "A query cache hit guarantees zero SQL." | Entity resolution, associations, and layout can still hit the DB. |
| "Query caching fixes N+1." | N+1 stems from fetch plans/associations; query caching doesn't cure it. |
| "Caching count queries is always fast." | Under frequent writes, invalidation keeps them nearly always missing. |
| "Query plan cache hit = query result cache hit." | Plan parsing reuse and result reuse are separate mechanisms. |
| "Updating entity cache ID X automatically fixes query lists." | ID lists and ordering must be invalidated/recomputed when predicates change. |
| "Bulk JPQL updates immediately fix all managed Java entities." | L1 stays stale; flush/clear/refresh manually. |
| "External JDBC writes are always spotted by Hibernate's timestamp cache." | Not automatically; use events/invalidations or skip query caching. |
| "Native SQL queries infer all involved tables automatically." | Query-space synchronization/dependencies must be verified explicitly. |
| "The update-timestamps region TTL can be arbitrarily short." | Early marker eviction breaks staleness detection. |
| "Keys don't need tenant when the DB enforces RLS." | ORM query keys may omit out-of-ORM RLS context, risking cross-tenant leaks. |
| "`ORDER BY` without a tie-breaker is fine for pagination." | Ties can reorder nondeterministically across runs. |
| "Nothing changes if the DB sees no UPDATEs." | Queries using current time change results without writes. |
| "In a cluster, per-pod local caches invalidate each other automatically." | Requires explicit provider coherence or cross-node invalidation. |
| "High query cache hit rates guarantee lower latency." | Query lookups, entity L2 misses, and deserialization can be slower than indexed SQL. |
| "DTO schema changes affect only Spring Redis caches." | Distributed Hibernate providers also face region serialization/version compatibility. |
| "Evicting all regions after every write is free." | Causes cold misses/stampedes and spikes DB QPS. |
| "`@Transactional` commits Hibernate caches, Spring Redis, and DB atomically." | Separate systems have no automatic cross-system atomic commit. |

## 32. Concurrency and Failure Test Scenarios

### 32.1. Reuse across two independent transactions

```text
Given:
  Query Q with tenant-A/category-9/status=ACTIVE.
  Seed data committed.

When:
  Transaction T1 runs cacheable Q.
  T1 ends, fresh T2 runs identical Q.

Then:
  Query returns accurate result and query cache hits increase on reuse.
  Count actual SQL to see if entity L2/lazy loads still fire queries.
```

### 32.2. Entity addition changing membership

```text
Given:
  Query cached ACTIVE IDs = [1,2,3].

When:
  New transaction persists Product 4 in same category,
  status ACTIVE, flushes and commits.

Then:
  Post-commit Q observes ID=4 per contract.
  Query cache does not retain [1,2,3] indefinitely.
```

### 32.3. Updating a sort-affecting field

```text
Given:
  Q = order by createdAt desc, id desc, page 0 size 20.

When:
  An entity edits its sort field or a new record is inserted.

Then:
  Fresh page has accurate membership and ordering.
  Do not assert result count alone.
```

### 32.4. Bulk JPQL update

```text
Given:
  Session S loaded Product 2 ACTIVE.

When:
  JPQL bulk update sets Product 2 to INACTIVE.

Then:
  Inspect managed entity inside S post-bulk-update.
  After clear/new Session, query result is accurate.
  Region invalidation works per provider/system design.
```

### 32.5. Native SQL and external JDBC writer

```text
Given:
  Query cache holds results spanning products + product_prices.

When:
  Native SQL/Hibernate updates product_prices,
  or an ETL service writes directly to that table.

Then:
  Subsequent queries must not serve stale results.
  If query-space invalidation/outbox is missing, tests must FAIL,
  prompting architecture fixes or disabling query caching here.
```

### 32.6. Two tenants sharing the same category ID

```text
Given:
  Tenants A and B both have categoryId=9.

When:
  A queries first; B queries the same categoryId.

Then:
  B must never receive A's Product IDs or fields.
  Test Hibernate filters, native queries, and DB RLS contexts too.
```

### 32.7. Alternating updates across multiple pods

```text
Given:
  Pods A and B share a DB; query regions have configured provider.

When:
  Pod A COMMITs update to Product 4.
  Pod B queries previously cached Q.

Then:
  B sees valid results per consistency contract.
  If local caches lack coherence, the test catches it.
```

### 32.8. Provider eviction vs. timestamp metadata

```text
Given:
  Query results held for 10 minutes.

When:
  Memory pressure hits timestamps and query regions.

Then:
  Stale results must never pass as valid due to evicted update markers.
  Observe eviction/TTL/provider behavior per version.
```

### 32.9. Post-invalidation stampede

```text
Given:
  Hot query Q with 500 concurrent requests.

When:
  Writer COMMIT invalidates the query result entry.

Then:
  DB load/QPS and p99 remain within budget.
  If 500 origin queries fire concurrently, adopt coalescing/quotas/read models.
```

### 32.10. Impact of service-tier `@Cacheable`

```text
Given:
  Spring service caches DTO result of repository Q.
  Hibernate query cache is also enabled on Q.

When:
  First call warms both caches.
  Next call hits Spring method cache.

Then:
  Hibernate query result cache hits may stay flat
  because the repository isn't invoked.
  Post-DB-write, all needed cache layers must invalidate.
```

## 33. Self-Check Questions

**Q1.** How do L1 persistence contexts and L2 entity caches differ in scope and stored items?

**Q2.** Why can JPQL `WHERE status='ACTIVE' ORDER BY createdAt` still run SQL even after Hibernate L2 caches all 100 `Product`s by ID?

**Q3.** Does Hibernate's query cache always store only entity ID lists?

**Q4.** A cached query result holds 20 IDs, while entity L2 holds state for only 5 IDs. What happens on a cache hit?

**Q5.** Does `hibernate.cache.use_query_cache=true` automatically cache all JPQL queries?

**Q6.** Distinguish `jakarta.persistence.Cacheable`, `org.hibernate.annotations.Cache`, and Spring `@Cacheable`.

**Q7.** How does Spring Data JPA `@QueryHints(name="org.hibernate.cacheable")` differ from service `@Cacheable`?

**Q8.** Which details must query cache result keys separate across tenants, filters, pagination, and sorting?

**Q9.** Why can a query using `CURRENT_TIMESTAMP` go stale with zero table writes?

**Q10.** Product 4 moves from DRAFT to ACTIVE while the query cache holds `[1,2,3]`. Does having Product 4's new revision in entity L2 fix the list automatically?

**Q11.** What do query-space update timestamps do, and why must the timestamps region never evict prematurely?

**Q12.** Another service updates the DB via raw JDBC. Does the current pod's Hibernate cache automatically know?

**Q13.** After a JPQL bulk update, are entities already loaded in the same `EntityManager` guaranteed to reflect updated fields immediately?

**Q14.** A native SQL query joins `products` and `product_prices` yet declares synchronization only for `Product`. What is the risk?

**Q15.** Can query caching eliminate N+1 caused by lazy associations?

**Q16.** Query cache hit rate is 98%, yet SQL/request remains high. What must you measure?

**Q17.** Why does running a query twice inside one transaction fail to prove shared entity L2 works?

**Q18.** A Spring Boot app configures `RedisCacheManager`; does Hibernate automatically use Redis for query caching?

**Q19.** Multiple pods use local query caching without coherence. Pod A commits while B reads. What can happen?

**Q20.** When data changes rapidly, aggregate queries are costly, and strong freshness is required, what should you consider beyond query caching?

**Q21.** Does `@Transactional` update the DB and all cache regions/Redis in one atomic commit?

**Q22.** Why is a query lacking a deterministic `ORDER BY` a poor candidate for paginated caching?

**Q23.** Should you enable query caching for requests carrying 20 arbitrary filters with rare key repetition?

**Q24.** If authorization lives in DB RLS context omitted from query keys, what is the worst risk?

### Suggested Answers

1. L1 holds managed entities per `EntityManager`/Session; L2 holds entity state by ID across Sessions on a factory/provider.
2. L2 knows state by ID yet lacks the list of IDs matching arbitrary predicates/sorts/pages.
3. **No.** Layout varies by Hibernate version, result type, and config; it can hold more than IDs.
4. Missing entity state may load from DB, or hydration paths differ by layout/version; query hits don't guarantee zero SQL.
5. **No.** Individual queries opt in via hints/APIs.
6. Jakarta controls entity shared caching; Hibernate defines region/concurrency; Spring caches method outputs.
7. Query hints control Hibernate's ORM query cache/invalidation; Spring caches store service outputs without query-space invalidation.
8. Query/predicates, bind values/types, paging, sort, filters, and tenant/security context per contract.
9. Passing time alters membership without any UPDATEs, making write-timestamp invalidation insufficient.
10. **No.** Query membership/ordering must be invalidated and recomputed.
11. They determine whether cached query results remain valid after writes; premature marker loss breaks staleness detection.
12. **Not necessarily.** Requires external invalidation/events or skipping query caching on that path.
13. **No.** Bulk updates bypass managed L1 objects; flush/clear/refresh appropriately.
14. Price edits change results without invalidating if the `product_prices` dependency is omitted.
15. **Not automatically.** Tune fetch plans, batch fetching, projections, and SQL.
16. Prepared SQL statements, entity L2 misses, lazy loads, p95/p99, DB CPU/work, and query cache layout.
17. L1 serves repeated calls; use multiple independent Sessions/transactions.
18. **No.** Hibernate needs its own `RegionFactory`/provider; it ignores Spring `CacheManager`.
19. B can serve stale query results after A commits; needs coherence/provider/invalidation or disabling query cache.
20. Read models / materialized views / incremental aggregates, indexes, or authoritative reads with explicit update policies.
21. **No.** DB and caches have separate transaction contracts; use after-commit/outbox and versioning/fencing if required.
22. Page ordering can shift unpredictably with plans/inserts; caching cannot synthesize determinism.
23. Usually no: low key reuse and high cardinality cause cache churn; measure first.
24. **Cross-tenant/permission data leaks** from reusing cached results across contexts; enforce auth and isolate keys/regions.

## 34. Pre-Production Query Cache Checklist

- [ ] Distinguished **L1 persistence context**, **entity L2**, **collection cache**, **ORM query result cache**, and **Spring method cache**.
- [ ] Verified exact Hibernate version, query cache layout, `RegionFactory`/provider, and region semantics.
- [ ] Query caching is **selectively opt-in**, never blanket-enabled across all JPQL.
- [ ] Selected queries have high key reuse, moderate result sizes, genuinely costly SQL, and manageable write rates.
- [ ] Queries/paging/sorting are deterministic; cache keys distinguish tenant, filters, page, size, and business context.
- [ ] Queries using `now()`, dynamic permissions/RLS, or external data are uncached unless freshness/invalidation is proven.
- [ ] Entity `@Cacheable`/`@Cache`, query `cacheable`, and Spring `@Cacheable` sit at the right layers without annotation mix-ups.
- [ ] Hibernate query result cache and entity L2 use a supporting provider/region factory, not assumed from `RedisCacheManager`.
- [ ] Update-timestamps metadata has safe lifecycles/eviction relative to query result regions.
- [ ] Query-space dependencies across JPQL/HQL and native SQL are verified, especially multi-table JOINs.
- [ ] Hibernate bulk updates, JDBC jobs, triggers, and external writer services have matching invalidation/coherence paths.
- [ ] Bulk DML includes flush/clear/refresh strategies to keep persistence contexts in sync.
- [ ] Multi-tenant/permission contexts never bleed through under-scoped keys; authorization still runs.
- [ ] Multi-pod providers support coherence, or local/uncached choices match requirements.
- [ ] Spring Caffeine TTLs/sizes are never guessed onto Hibernate update-timestamps regions.
- [ ] Query caching is not masking N+1, collection-fetch pagination, or poor SQL/indexes; those paths were benchmarked.
- [ ] Tests verify **two independent transactions/`EntityManager`s** for L1/L2/query without confusing L1 hits.
- [ ] Integration tests cover commit membership, reordering, bulk JPQL, native SQL, external JDBC, and soft deletes.
- [ ] Tests cover multi-tenancy, revision-checked read-after-write, multi-pod read/write, and timestamp metadata eviction.
- [ ] Load tests cover post-invalidation stampedes, cache timeouts/errors, and origin DB quotas.
- [ ] Dashboards track **query result hit/miss/put, entity L2 hit/miss, SQL statements, DB CPU, p95/p99, and cache memory**.
- [ ] Rollback/bypass toggles exist if staleness appears or query-cache overhead exceeds gains.
- [ ] If Spring DTO caches coexist, independent invalidation, TTLs, and version/fencing are defined.
- [ ] Avoid `FLUSHALL` or clearing all regions for single stale queries without assessing origin load.
- [ ] Caching decisions rest on **measured correctness, freshness, and net benefit**, never hit rate alone.

## 35. Conclusion: Match the Cache to the Question

```text
Ask: "What state does Entity ID=42 hold?"
  → Persistence context (L1) or entity L2 usually helps.

Ask: "Which IDs belong to category A, ACTIVE, page 0?"
  → ORM query result cache can help if queries are stable with high reuse.

Ask: "Top 10 categories by constantly updating sales?"
  → Consider materialized views / read models, not default ORM query cache.

Ask: "API DTO rendered per tenant, locale, currency?"
  → Cache method output in Spring Caffeine/Redis with explicit invalidation,
    TTL, and serialization policies rather than relying on ORM timestamps.
```

**Conclusion:** In **DATA_CACHING**, ORM query caching does not replace entity caching, and entity caching does not replace query result caching. **L1** holds managed entities inside one persistence context; **L2** reuses entity state by identifier; **query result caching** reuses outputs of identical queries while valid. Cached layouts, entity hydration paths, and real gains depend on **Hibernate version, query shape, and provider**—so measure actual SQL rather than hit counters alone.

The make-or-break factor in query caching is **whether invalidation is accurate and complete**: update timestamps/query spaces must capture Hibernate writes, native SQL, and out-of-ORM writers; multi-tenancy, permissions, time-dependent queries, and multi-pod clusters must stay properly partitioned and coherent. When a query has low reuse, frequent writes, huge results, or fragile consistency, **skipping the query cache** is often better engineering. Only when measurements show **lower DB load, improved API p95/p99, and zero stale/cross-tenant results** does query caching fulfill its goal of cutting latency and origin load while keeping data accurate.
