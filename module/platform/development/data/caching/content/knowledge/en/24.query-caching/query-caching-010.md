# Risks of Caching Entities with Lazy-Loaded Associations

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **JPA entities**, **Hibernate proxies**, **persistent collections**, **DTO projections**, and **cache entries**, identifying which parts remain coupled to a persistence context.
- Explain why caching an entity with `LAZY` associations can cause `LazyInitializationException`, serialization failures, JSON infinite loops, N+1 queries, or inconsistent results.
- Distinguish the **JPA first-level cache** (persistence context), **Hibernate second-level cache**, **Hibernate query cache**, and **Spring Cache using Caffeine/Redis**.
- Identify how `@Transactional`, Spring AOP, self-invocation, and Open Session in View affect when associations load.
- Choose **DTO projections**, `JOIN FETCH`, `@EntityGraph`, batch loading, or bounded multi-step queries instead of pushing full entity graphs through caches.
- Design proper cache keys, TTLs, versions/generations, invalidation, and access control when multiple related tables mutate together.
- Write integration tests and measure **SQL query count, serialized value size, cache hits, lazy initializations, heap/GC, and p95/p99** to verify a strategy genuinely cuts origin load.

## 1. The Problem: An Entity Does Not Necessarily Carry Complete Data

In the **DATA_CACHING** module, caching cuts latency and origin load while keeping **correctness, freshness, and capacity** under control. In the **Query Caching** chapter, a common pattern loads data via JPA/Hibernate and stores the result in Caffeine or Redis to skip future database calls.

Trouble starts when that result is a **JPA entity with lazy-loaded associations**. Example:

```java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(nullable = false)
    private String tenantId;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    // Constructors, getters/setters omitted.
}
```

Running a `SELECT` to load `PurchaseOrder` **does not mean** Hibernate loaded `customer` or all `lines`. Depending on mapping, Hibernate attaches proxies or persistent collection wrappers to fetch data on first property access.

Caching that entity may store **an object holding references to ORM machinery** rather than a self-contained, immutable snapshot. Depending on timing and lifecycle:

- Reading associations after the persistence context closes can fail.
- Redis serializers can accidentally trigger extra SQL or choke on unserializable proxies.
- Caffeine may hold **the exact same object reference**, letting one request mutate a shared cached instance.
- Lazily loaded associations may reflect a different database snapshot than the already-cached parent fields.
- Even when the first request succeeds, later cache hits may violate permissions, tenant isolation, or updated child state.

**Core rule of this lesson:** never cache a Hibernate entity with `LAZY` associations simply because a repository returned it cleanly. First define the **exact cacheable data unit** and its consistency contract.

## 2. `LAZY` Associations Are Data-Access Mechanisms, Not Loaded Data

In JPA, `FetchType.LAZY` indicates an association can load on demand. Hibernate commonly implements this via:

- **Proxies for to-one associations**, e.g., `order.getCustomer()`.
- **Persistent collection wrappers** for to-many associations, e.g., `order.getLines()`.
- Bytecode enhancement / lazy attribute loading depending on version and setup.

```mermaid
flowchart LR
    R[Repository SELECT order] --> E[Managed PurchaseOrder]
    E --> S[id, tenantId, version]
    E --> P[customer: lazy proxy]
    E --> C[lines: persistent collection]
    P -. on access .-> DB[(Database)]
    C -. on access .-> DB
```

While the proxy remains attached to an active **persistence context/session**, touching unloaded properties can emit SQL. Once detached with no valid session, loading usually fails.

### To-one is not `LAZY` by default

In JPA, `@ManyToOne` and `@OneToOne` default to **EAGER**, whereas `@OneToMany` and `@ManyToMany` typically default to **LAZY**. This lesson explicitly specifies `fetch = FetchType.LAZY` on to-one mappings to avoid wrong defaults.

Defining `EAGER` in JPA does not guarantee the provider loads via **one SQL JOIN**; it may fire secondary `SELECT`s and N+1 queries. Switching mappings globally to `EAGER` is not a safe cache fix.

## 3. Persistence Context and Managed/Detached Lifecycles

Entity states:

| State | Meaning | Effect when caching the entity |
| --- | --- | --- |
| **Managed** | Entity belongs to a persistence context; Hibernate tracks edits | References tie to `EntityManager`/session lifecycle |
| **Detached** | No longer managed by an active persistence context | Uninitialized `LAZY` associations generally cannot load |
| **Transient** | Object never persisted/managed by a context | Not an authoritative snapshot |
| **Removed** | Marked for deletion inside context | Invalid as a cached value post-delete commit |

Common example:

```java
@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public PurchaseOrder findEntity(String tenantId, long id) {
        return repository.findByTenantIdAndId(tenantId, id)
            .orElseThrow();
    }
}
```

If a caller takes `PurchaseOrder` after the transaction/session closes and calls:

```java
PurchaseOrder order = orderQueryService.findEntity("t9", 42L);
int count = order.getLines().size();
```

Hibernate throws:

```text
org.hibernate.LazyInitializationException:
failed to lazily initialize a collection ... no Session
```

**Important caveat:** not every access fails. If the collection was initialized while the session was open, or a configured session remains active, reading works. This example specifically illustrates accessing an **unloaded** association with **no valid session**.

### Moving into a cache does not attach entities to new transactions

Fetching a detached entity from Redis inside another `@Transactional` method **does not rebind old proxies** to the new `EntityManager`. Similarly, grabbing an entity reference from Caffeine does not make it managed in the current request's persistence context.

**An active transaction does not convert an arbitrary cached object into a managed entity.** `merge`, `find`, and repository loads have specific semantics; never call `merge` just to "patch caching," as it can trigger unintended queries or writes.

## 4. Why Can a Cache Hit Still Query the Database?

Suppose a Spring service caches an entity:

```java
@Cacheable(
    cacheNames = "orderEntity",
    key = "#tenantId + ':' + #id"
)
public PurchaseOrder findOrder(String tenantId, long id) {
    return repository.findByTenantIdAndId(tenantId, id)
        .orElseThrow();
}
```

Call trace:

```text
Request A:
  Spring Cache MISS
  Repository SELECTs order
  Returns PurchaseOrder (lines uninitialized)
  Caffeine holds entity reference

Request B:
  Spring Cache HIT, skips SELECT order
  Code B calls order.getLines()
      -> Either attempts SELECT lines or throws LazyInitializationException
```

If an active session exists, a repository cache hit **does not guarantee "zero SQL"**: subsequent lazy-association accesses still fire queries. If the session is closed, query cost turns into a runtime exception.

Measure **total SQL across the entire request/use case**, not merely SQL inside the `@Cacheable` method body. When web-layer response serializers traverse collections, measuring only inside the service misses post-service N+1 queries.

### A cache hit does not equal a complete snapshot

An entity may:

- Have scalar fields loaded while association A is unloaded.
- Have association B partially loaded through another path.
- Carry proxies referencing Hibernate metadata.
- Hold collections loaded in a different transaction/snapshot than the parent was cached under.

Checking `cache.getIfPresent(key) != null` never proves the entire object graph is ready to render a response.

## 5. `LazyInitializationException`: Symptom of a Broken Data Boundary

Common failure:

```text
org.hibernate.LazyInitializationException:
could not initialize proxy - no Session
```

Typical chain of events:

1. `@Transactional(readOnly = true)` service fetches and returns an entity.
2. Transaction ends; persistence context closes and the entity detaches.
3. Spring Cache keeps the entity, or Redis deserializes it.
4. Controller, mapper, Jackson serializer, or async task touches an unloaded association.
5. No active session remains for Hibernate to lazy-load it.

### Never default to widening transactions as a fix

Enabling Open Session in View or putting `@Transactional` on controllers hides the exception while **pushing unexpected SQL into hard-to-control places**:

- Serializers can fire dozens of post-service queries.
- API latency scales unpredictably with object graph depth and user data.
- Persistence contexts live longer, raising memory and object retention.
- DB reads happen after business services already finished.
- Entities pulled from caches remain detached; opening a new session **does not automatically reattach old proxies**.

The cleaner architectural fix: **load exactly what is needed inside an explicit read boundary, map to an immutable DTO, and cache the DTO**.

## 6. N+1 Queries: Object Caching Cannot Cure Bad Fetch Plans

Suppose a page displays 50 orders and each customer's name:

```java
List<PurchaseOrder> orders = repository.findRecentOrders("t9");

List<String> customerNames = orders.stream()
    .map(order -> order.getCustomer().getDisplayName())
    .toList();
```

If the first query fetches 50 orders and each lazy `getCustomer()` fires another `SELECT`, total queries approach:

\[
Q \approx 1 + N = 51\ \text{SQL queries}.
\]

This is the **simple worst case**. Actual SQL counts vary with distinct customer count, persistence context, Hibernate L2, batch fetching, entity graphs, and query plans—it isn't always 51.

### N+1 can hide in multiple layers

```text
Repository: 1 SELECT for 50 orders
Mapper:     up to 50 SELECTs for customers
JSON Serializer: up to 50 SELECTs for order_lines
       |
       v
One "GET /orders" request fires >100 SQL queries.
```

Caching `orders` in Caffeine alone:

- Later requests skip the list SELECT.
- Uninitialized associations still trigger SQL or throw exceptions.
- If one request happens to initialize associations on the shared cached reference, later requests observe inconsistent state depending on request arrival order.

**Entity caching does not replace fetch-plan design.** Measure the full request and load only genuinely required associations.

## 7. JSON Serialization Can Trigger SQL and Infinite Loops

A controller returning an entity directly:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder getOrder(
        @PathVariable long id,
        Authentication authentication) {
    return service.findForCurrentTenant(authentication, id);
}
```

Jackson or other serializers invoke getters while building JSON. On entities with lazy associations, building the response can:

- Fire SQL to load `customer` or `lines` if a session is still open.
- Throw `LazyInitializationException` if the session is closed.
- Recurse along bidirectional links `order → lines → order → lines ...`, causing infinite loops or bloated payloads.
- Expose sensitive fields (internal email, cost price, permission metadata) never meant for the API.
- Fail serializing `HibernateProxy` or `PersistentCollection` without matching serializer configuration.

### `@JsonIgnore` is not a complete data-boundary solution

Annotations like `@JsonIgnore`, `@JsonManagedReference`, and `@JsonBackReference` help **shape JSON graphs**, yet cannot:

- Stop other mappers from lazy-loading outside the serializer.
- Guarantee entity caches hold coherent snapshots.
- Refresh stale cached data when origin data changes.
- Enforce tenant or permission isolation.
- Handle DTO schema versioning or cache invalidation.

A Jackson Hibernate module matching your Hibernate/Jackson versions can handle proxies per configuration, yet **neither loads unloaded lazy collections magically nor replaces explicit fetch plans**.

## 8. Redis Serialization: Not Every Entity Is a Safe Cache Value

Spring Cache with Redis can use JSON, JDK, or custom codecs depending on stack; **never assume every project shares one default Redis serializer**. When the value is a Hibernate entity:

| State | Potential consequence |
| --- | --- |
| Uninitialized proxy | Serializer invokes getter and triggers SQL or crashes |
| Detached entity | Cannot lazy-load during serialization or post-deserialization |
| Persistent collection wrapper | Couples payload to ORM metadata and serializer type info |
| Bidirectional associations | JSON infinite recursion, huge payloads, depth overflow |
| Sensitive fields | Redis payloads/backups/logs expose private fields |
| Entity mapping changes across deploys | Deserialization schema mismatch |
| Provider-specific classes inside payload | Couples cache entries to Hibernate/Jackson versions and classpath |

**Security caution:** enabling unrestricted polymorphic default typing/deserialization just to reconstruct Hibernate proxies introduces severe risk; use explicit DTO allowlists/schemas on trusted payloads free of Hibernate internals.

Redis stores an app-defined byte representation, **not a live persistence context**. Deserializing an entity does not recreate identity, transactions, lazy loaders, or L1 behavior.

### Caffeine vs. Redis on object references

- **Caffeine** stores in-JVM object references by default; multiple threads/requests reading a mutable value can mutate it concurrently.
- **Redis** exchanges serialized bytes; reads deserialize new instances, while still facing schema, staleness, and payload-size concerns.

Neither should hold entities with uncontrolled lifecycles or side effects merely because they "implement `Serializable`."

## 9. Caffeine Aliasing: Shared References Mutated by Callers

Example:

```java
Cache<Long, PurchaseOrder> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

PurchaseOrder order = repository.findById(42L).orElseThrow();
cache.put(42L, order);

PurchaseOrder cached = cache.getIfPresent(42L);
cached.setStatus(OrderStatus.CANCELLED);
```

Because `cached` is the exact instance stored in Caffeine, mutating its property **mutates the JVM's cached value immediately**—even though **the database has not committed that state**. Subsequent requests read `CANCELLED` when it was never persisted.

Mutable entities can also have collections modified, items appended, or fields altered by view mappers. Under concurrent requests, shared references cause data races that standard JPA entities **were never designed to handle safely**.

### Why immutable DTOs fix this

A Java `record` with immutable fields and defensively copied collections forms a clean immutable snapshot:

```java
public record OrderSummary(
    long orderId,
    long sourceVersion,
    String status,
    String customerName,
    List<OrderLineSummary> lines
) {
    public OrderSummary {
        lines = List.copyOf(lines);
    }
}

public record OrderLineSummary(
    long productId,
    int quantity,
    BigDecimal priceAtPurchase
) {}
```

`List.copyOf` returns an unmodifiable list; its elements must also be immutable (here, `record`s holding immutable value types). Note `BigDecimal` is immutable, whereas arbitrary domain types may hide nested mutable fields.

**DTO caches still require consistency, TTL, and invalidation**, yet eliminate ORM proxies and shared managed-entity lifecycles.

## 10. `equals`, `hashCode`, `toString`, and Logging Can Trigger Lazy Loads

Another hidden trap outside controllers:

```java
log.debug("Loaded order {}", order);
Set<PurchaseOrder> unique = new HashSet<>(orders);
```

If `toString()`, `equals()`, or `hashCode()` traverse `customer`, `lines`, or `product`, they can:

- Trigger unexpected SQL queries.
- Throw `LazyInitializationException`.
- Cause infinite recursion across bidirectional associations.
- Mutate hash codes as collections/entities change, corrupting `HashSet`s or cache keys.
- Accidentally leak sensitive fields into logs.

Code generators like Lombok `@Data` on entities with associations must be audited carefully because they include fields indiscriminately by default.

**Tip:** implement entity identity/equality using a stable strategy suited to your model (accounting for generated IDs, transient entities, and inheritance/proxies); keep lazy collections out of `toString`/`equals`/`hashCode`. Never use mutable entities directly as cache keys.

## 11. Hibernate L1, L2, and Query Cache Are Not Spring Cache

Since the word "cache" appears everywhere, keep mechanisms distinct:

| Mechanism | Target and scope | Primary concern |
| --- | --- | --- |
| **JPA first-level cache** | Identity map per `EntityManager`/persistence context; transaction/session-bound | Avoids reloading same managed entity identity in context; not a cross-request JPQL result cache |
| **Hibernate second-level cache** | Optional entity/collection region cache spanning sessions per provider/strategy | By-ID/collection state caching; consistency/invalidation depend on provider |
| **Hibernate query cache** | Optional cache for query results given matching params/region | Query/result metadata, query-space invalidation, L2 coordination; off by default, doesn't skip all SQL |
| **Spring Cache + Caffeine** | Arbitrary method output keyed by app in local JVM | Reference mutation/aliasing, TTL, keys, invalidation, method-level hits |
| **Spring Cache + Redis** | Serialized values keyed by app, shared across instances | Schemas, key isolation, network, TTL/versions/failover |
| **Database buffer pool** | Data/index pages inside DB engine | SQL still runs; governed by DB transaction/page management |

Hibernate L2 does not mean **serializing raw managed entity graphs with Hibernate proxies into Redis**. Provider strategies store disassembled entity state and collection entries differently; lazy associations may need their own regions/fetching and consistency rules.

### L1 always belongs to a persistence context

Within one persistence context, `find` on the same entity identity returns the existing managed instance. Another **JPQL query**, especially with joins/filters, still executes SQL to find matching rows. Never claim "JPA L1 has 99% hits so zero SQL queries ran."

### L2 does not necessarily hold the entire graph

Caching an `Order` entity region does not mean `Order.lines` is cached or initialized; lazy collections may live in separate regions and still trigger queries or proxy accesses. L2 strategies must match read-mostly/immutable data or compatible concurrency semantics.

### Query caching does not replace business versioning

Hibernate's query cache invalidates via query spaces/provider versions; it misses mutations occurring **outside Hibernate** via bulk native SQL, peer services, or triggers/CDC bypassing the provider. Test every actual write path to verify accuracy.

## 12. Preferred Strategy: Cache Projections, Not Entities

Draw three clear boundaries:

```text
JPA Entity:
  Lives inside persistence context/transaction scope for reads/writes.

Projection/DTO:
  Self-contained snapshot for one use case, carrying zero lazy proxies.

Cache value:
  Immutable DTO + sourceVersion/generation + deadline
  plus defined authorization/scope policy.
```

Instead of returning `PurchaseOrder`, query directly into a DTO containing only fields needed by the API. All associations needed to build that DTO are read **deliberately inside the query/transaction**, never left for controllers to trigger lazily.

### Scope data strictly to the use case

For instance, an "order list" screen only needs:

- Order ID, status, creation time, and total.
- Customer display name (if caller is authorized).
- Line count or a few summary fields—not every line and every full product record.

Caching `Order → lines → product → supplier → contracts` is wasteful, slow, and prone to leaking sensitive fields.

DTO projections **shrink cache entries**, simplify schema versioning, and clarify invalidation dependencies—while still requiring TTLs, scoped keys, and freshness guards. Never claim DTOs give automatic consistency.

## 13. Using JPQL Constructor Projections to Avoid Proxies on Read Paths

An endpoint needs only public product details and category name. Instead of loading `Product` entities and calling `product.getCategory().getName()` in the controller, build the DTO directly in SQL/JPQL:

```java
package com.example.catalog;

public record ProductPreview(
    Long productId,
    Long sourceVersion,
    String title,
    String categoryName
) {}
```

Repository:

```java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("""
        select new com.example.catalog.ProductPreview(
            p.id, p.version, p.title, c.name
        )
        from Product p
        left join p.category c
        where p.tenantId = :tenantId
          and p.id = :productId
          and p.published = true
        """)
    Optional<ProductPreview> findPublishedPreview(
        @Param("tenantId") String tenantId,
        @Param("productId") Long productId
    );
}
```

Service caches only the projection:

```java
@Service
public class PublicProductQueryService {
    private final ProductRepository products;

    public PublicProductQueryService(ProductRepository products) {
        this.products = products;
    }

    @Transactional(readOnly = true)
    @Cacheable(
        cacheNames = "publishedProductPreview",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductPreview getPublishedPreview(
            String tenantId, Long productId) {
        return products.findPublishedPreview(tenantId, productId)
            .orElse(null);
    }
}
```

This is an **illustrative pattern**: supply `Product`, category mapping, cache/TTL configs, imports, constraints, and tenant verification. Constructor expressions must match exact parameter types/signatures, repository/provider, and schema. `null` is not cached because of `unless`; if negative caching is desired, define an explicit `NOT_FOUND` state and TTL.

### Key benefits

- No managed `Product`/`Category` entities enter Redis or Caffeine.
- Results hold only API-needed fields, making schema serialization clean.
- The to-one category join happens **deliberately** via `LEFT JOIN` in one query rather than leaving mappers to trigger hard-to-measure lazy `SELECT`s.
- Java `record` prevents mutation and aliasing.
- Tenant scope and `published` live inside the query, easier to audit than reading entities and filtering later in controllers.

### What DTOs do not solve automatically

- `@Cacheable` returns hits **before the repository/query method executes**. If authorization varies by caller, permission checks must not live only inside the skipped method body.
- `Product.sourceVersion` may not increment when **`category.name`** changes; if `ProductPreview` embeds category name, invalidate on category edits too or use an aggregate/dependency generation.
- Caffeine/Redis TTLs do not detect newly unpublished products or revoked tenant access.
- `@Transactional` does not commit/roll back Redis alongside the database; understand Spring proxy invocations and advice ordering.

**We cache DTOs to remove ORM lifecycles from the cache**, not to escape consistency obligations.

## 14. When Child Rows Are Needed: Fetch Inside the Transaction, Snapshot to DTO

An order-detail screen genuinely needs 10 order lines. Fetch inside the transaction and map to DTOs while **required associations remain authorized**:

```java
@Service
public class OrderDetailQueryService {
    private final OrderRepository repository;

    public OrderDetailQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderSummary loadSummary(String tenantId, long id) {
        PurchaseOrder order = repository.findForDetail(tenantId, id)
            .orElseThrow();

        List<OrderLineSummary> lines = order.getLines().stream()
            .map(line -> new OrderLineSummary(
                line.getProductId(),
                line.getQuantity(),
                line.getPriceAtPurchase()
            ))
            .toList();

        return new OrderSummary(
            order.getId(),
            order.getVersion(),
            order.getStatus().name(),
            order.getCustomer().getDisplayName(),
            lines
        );
    }
}
```

This is **near-production Java pseudocode** showing boundaries: getters/mappings match your project, and `findForDetail` must use a suitable fetch plan for customer/lines. Returned DTOs hold all data so controller serialization never triggers lazy loads.

### Do not mistake "fetch in transaction" for "fetch everything"

Loading 10 detail lines differs from listing **200 orders each holding 500 lines**. Iterating an entire collection just to count rows still loads hundreds of thousands of rows. Tailor queries to actual needs:

- Need `lineCount` only: use a `COUNT` query / projection.
- Need 3 latest lines only: run a bounded/ordered query directly on the `OrderLine` repository.
- Need full detail screen: bounded fetch, mapped inside the transaction.
- Need an order-list page: to-one projection or two-step fetch—never fetch all to-many associations.

If business constrains max order size, enforce it explicitly and test payload/memory footprints. Never let "DTO snapshot" become a giant entity graph under another name.

## 15. `JOIN FETCH` and `@EntityGraph`: Choose by Cardinality

Hibernate/JPA supports explicit fetch plans. Fetching just `customer` with an order:

```java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    @Query("""
        select o from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.id = :orderId
        """)
    Optional<PurchaseOrder> findForDetail(
        @Param("tenantId") String tenantId,
        @Param("orderId") long orderId
    );
}
```

`@EntityGraph(attributePaths={"customer"})` eagerly fetches `customer` in the query rather than waiting for lazy access in controllers. An equivalent JPQL **fetch intent** in many cases:

```java
@Query("""
    select o from PurchaseOrder o
    join fetch o.customer
    where o.tenantId = :tenantId
      and o.id = :orderId
    """)
Optional<PurchaseOrder> findWithCustomer(...);
```

**Note:** `JOIN FETCH` uses an `INNER JOIN` dropping orders without customers, unlike `LEFT JOIN FETCH`; choose based on real optionality. `@EntityGraph` does not guarantee identical SQL to JPQL `JOIN FETCH`; inspect generated plans and SQL.

### To-one and to-many carry different trade-offs

| Association type | Typical fetch cost | Caveats |
| --- | --- | --- |
| To-one customer/category | One join supplies fields in the same row set | Check filters, nullability, indexes, permissions |
| To-many lines | Parent repeats once per child row | Row multiplication, large payloads |
| Multiple to-many bags | Cartesian product across collections explodes rows | Hibernate may throw `MultipleBagFetchException` on certain mappings |
| To-many + pagination | Limiting joined rows ≠ limiting distinct parents | Provider may paginate in memory or fail under guard settings |

Never switch associations to `FetchType.EAGER` just to "silence lazy exceptions": you turn lightweight read paths into massive query graphs everywhere.

### The collection-fetch pagination trap

Suppose each order has 20 lines:

```sql
-- Illustrates JOIN row count, not valid standard JPQL.
SELECT o.*, l.*
FROM purchase_order o
LEFT JOIN order_line l ON l.order_id = o.id
ORDER BY o.created_at DESC
LIMIT 20;
```

Here `LIMIT 20` caps **joined rows**, not 20 **distinct orders**—potentially returning 1 order with 20 lines. When Hibernate combines collection fetch joins with `Pageable`, depending on version/config it **paginates in memory**, logs a warning, or throws when guards like `hibernate.query.fail_on_pagination_over_collection_fetch` are enabled.

Never treat that behavior as acceptable. Use **two-step pagination** with deterministic ordering/tie-breakers, or projections/bounded child reads.

## 16. Two-Step Pagination and Batch Fetching

How to avoid pulling huge object graphs while paginating:

1. Query a **page of parent IDs** using deterministic sorting with an ID tie-breaker.
2. Batch-fetch needed parent/child fields for those IDs in one or a few bounded queries.
3. Group child rows and assemble DTOs preserving original ID order.
4. Cache the DTO page if keys/filters/snapshots permit; invalidate on membership/order changes.

```text
Page query:
  SELECT order IDs for tenant t9 sorted by createdAt DESC, id DESC
  LIMIT 20
      |
      v
Load details:
  SELECT needed parent/customer fields WHERE order_id IN (...)
  SELECT needed order line fields WHERE order_id IN (...)
      |
      v
Group by order ID, preserve original page order
      |
      v
Immutable List<OrderCard> with collectionGeneration
```

Avoid combining multiple collection fetch joins with `Pageable`. When fetching to-many collections by parent IDs, bound batch sizes to avoid gigantic `IN` clauses and monitor row counts.

### Batch loading helps without replacing design

In Hibernate, batch fetch size configs or `@BatchSize` collapse multiple lazy loads into fewer than N queries:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
```

Across 64 orders, batching cuts `SELECT` counts sharply compared to 64 individual queries, **yet does not guarantee exactly 2 queries**: actual counts depend on session state, associations, parameter limits, ORM version, and access patterns.

`@BatchSize` does not turn lazy collections into Redis-serializable snapshots; it merely optimizes on-demand loading. Once DTOs are constructed, controllers and caches should never trigger SQL.

## 17. Open Session in View: Hides Errors Without Fixing the Problem

Spring web apps may enable **Open Session/EntityManager in View** (OSIV), keeping the persistence context available throughout HTTP request processing, including response rendering/serialization. Defaults differ by Spring Boot version and config, so **check your actual configuration**.

When OSIV is on:

```text
Controller calls service
  -> service @Transactional SELECTs order
  -> method returns
  -> JSON serializer accesses order.lines (LAZY)
  -> ORM may fire extra SELECTs after service transaction ended
```

`LazyInitializationException` vanishes temporarily, yet:

- SQL escapes the transaction boundary reviewers thought was controlled.
- Serializers can trigger N+1, making API p99 scale with associations.
- Delayed lazy loads can observe different origin snapshots per DB isolation/transactions.
- OSIV **does not grant detached entities pulled from Redis/Caffeine** a session to lazy-load.
- Holding connections/sessions longer creates pressure under load.

A Spring Boot test/config setting to surface hidden lazy dependencies:

```properties
spring.jpa.open-in-view=false
```

This is a **design choice requiring testing**, not "flip one flag and everything works." Fix services to construct complete DTOs inside transactions with explicit fetch plans, verified with OSIV off.

### Never enable `lazy_load_no_trans` as a quick patch

Some Hibernate settings allow lazy loading outside transactions via temporary sessions. That creates hidden queries, N+1s, and snapshot skew—unsuitable as a default production entity-caching strategy. Understand version/provider behavior thoroughly before ever touching it.

## 18. Spring AOP, `@Cacheable`, and `@Transactional` Boundaries

A service carrying both annotations:

```java
@Transactional(readOnly = true)
@Cacheable(cacheNames = "orderEntity", key = "#tenantId + ':' + #id")
public PurchaseOrder read(String tenantId, long id) {
    return repository.findByTenantIdAndId(tenantId, id)
        .orElseThrow();
}
```

These annotations execute via separate **Spring AOP advices**. Depending on interceptor order:

- Cache advice may return a hit **before transaction advice opens a transaction**.
- Or transaction advice opens a transaction, cache advice returns a hit, yet the cached entity remains detached with lazy proxies still lacking a valid session.
- Cache puts may run before or after transaction commit depending on advice ordering and transaction-aware cache managers.
- Redis/Caffeine never join SQL rollbacks just because `@Transactional` sits on the method.

**Never guess behavior from source-code annotation ordering.** Test against a real Spring context to verify advice order, proxy type, and cache manager.

### Self-invocation bypasses both cache and transaction advice

```java
@Service
class ExampleService {
    public OrderSummary outer(String tenantId, long id) {
        return this.cachedSummary(tenantId, id);
    }

    @Cacheable("orderSummary")
    public OrderSummary cachedSummary(String tenantId, long id) {
        return loadSummary(tenantId, id);
    }
}
```

In standard Spring AOP proxy mode, internal calls `this.cachedSummary(...)` **bypass the proxy**, skipping `@Cacheable`. The exact same bypass affects `@Transactional` under self-invocation.

Separate responsibilities across distinct beans/services invoked via public proxies, or configure weaving intentionally. Never debug by stacking annotations without tracing real call paths.

## 19. Child/Association Changes Do Not Always Bump the Parent's Version

This consistency issue persists even after switching to DTO caching.

Suppose cached `OrderSummary` contains:

```text
orderId = 42
orderVersion = 8
customerName = "An"
lines = [{sku=desk, qty=1}, {sku=lamp, qty=2}]
```

Later:

1. One transaction renames the customer from "An" to "An Nguyen."
2. Another transaction edits an `OrderLine.quantity`.
3. Neither transaction touches the `purchase_order` row or its version under current mappings.
4. Cache key uses only `orderId`, and metadata holds `orderVersion=8`.
5. The cached DTO keeps serving old name/quantity while version 8 stays unchanged.

### Never assume parent `@Version` covers all children

Hibernate/JPA `@Version` on a parent increments only for edits the provider/mapping attributes to that entity. **Never assume** independent updates to child lines or related customers automatically increment the parent's version.

When a DTO combines fields from multiple tables, design an **aggregate generation / dependency version** covering every mutation that changes the response:

| Dependency | Change requiring invalidation |
| --- | --- |
| `purchase_order` | Status, total, owner, delete |
| `order_line` | Add/remove, quantity, price snapshot |
| `customer` | Display name if allowed in cache |
| `product` | If DTO displays **current** catalog name rather than purchase-time name |
| Permission/tenant mapping | Revoked role/access, ownership transfer |

You can choose **purchase-time snapshots** to eliminate dependencies: e.g., store `productNameAtPurchase` on `OrderLine` so catalog renames don't invalidate orders. That is a domain modeling choice, not a caching trick.

### Caching by composite version?

If using composite versions, ensure monotonicity and authoritative **in-transaction updates**. Embedding every table's version in cache keys gives exact invalidation while potentially forcing origin reads just to fetch current versions, eroding cache savings. Balance against SLOs, write rates, and cost.

## 20. Loading Associations at Different Times Causes Snapshot Skew

An `Order` entity is cached when the origin is at version 8 with `lines` uninitialized. Later the DB commits edits to `lines`. If another request has an active session and lazily initializes `lines` later:

```text
T0: Parent Order v8 queried/cached.
T1: Another transaction COMMITs child line updates.
T2: Lazy association initializes from DB using T2 snapshot.
T3: DTO/JSON mixes T0 parent with T2 lines.
```

The assembled graph may **fail to match any single consistent snapshot**; exact visibility depends on isolation, persistence contexts, transaction boundaries, and replicas. OSIV makes this even harder to reason about when associations load post-service-transaction.

When an API truly needs a consistent aggregate:

- Load all needed fields inside one transaction using isolation/snapshots matching requirements.
- Use projections or DTO mapping inside that boundary.
- Attach an authoritative aggregate/`sourceVersion` or commit generation.
- Never load additional associations after publishing the DTO.
- When strict current-state guarantees are required, read from the authoritative source instead of stitching multi-timestamp cache hits.

**DTOs freeze representations**, without proving snapshot consistency on their own. Transaction read consistency must pair with fetch plans.

## 21. Cache Keys and Access Control When Entities Link to Users

Data may depend on more than `orderId`:

```text
tenantId = t9
orderId = 42
viewerRole = CUSTOMER
viewerUserId = u17
locale = vi
currency = VND
schemaVersion = 3
```

If responses include customer email, shipping address, discounts, or internal notes, **never cache one all-fields DTO under shared key `order:42`**.

Mandatory questions:

1. Does `tenantId` come from a trusted principal/authorization context, or an arbitrary client header?
2. Is the caller still authorized to view this order right now?
3. Do `CUSTOMER` and `ADMIN` roles receive different projections?
4. Can permissions be revoked while DTOs sit in cache?
5. Which keys must invalidate if a customer switches tenant or ownership?
6. Are PII fields excluded from Redis/shared-cache serialization?

### Separate authorization from shareable data

If the same `OrderSummary` is cached per tenant/order yet only certain callers may read it, **check authorization before serving any cache hit** against fresh permission state. Never place authorization **solely inside a `@Cacheable` method body**, since cache hits skip the body.

If projections vary by role/user, use **distinct cache namespaces/keys** or avoid shared-caching personalized data. Never rely on `@JsonIgnore` to protect one user's data from another.

### Hibernate filters / row-level security do not run on cache hits

Hibernate tenant filters or DB row-level security protect reads **when SQL runs**. On a Spring Cache hit, SQL and filters **do not run**; keys missing the right scope reuse entries illegally.

When roles/tenants change, version/bump permission generations or bypass caching on permission-critical paths; never rely on long TTLs as a substitute for effective revocation.

## 22. TTLs and Invalidation of Relational Snapshots

An `OrderSummary` valid when built becomes stale when:

- Order status or amount changes.
- `OrderLine`s are added, deleted, or modified.
- Customer renames or is erased under retention policies.
- Product renames, if DTO displays **live** catalog names.
- Permissions/ownership are revoked or transferred.

Cache-aside normally writes the DB then invalidates caches **post-commit**, leaving two windows:

1. **Commit → invalidation:** readers can hit stale cached results.
2. **Stale loader → post-invalidation put:** a reader started pre-commit can write back stale snapshots.

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Database
    participant W as Writer W
    participant C as OrderSummary Cache
    R->>C: GET key
    C-->>R: MISS
    R->>DB: Load Order+Lines version 8
    DB-->>R: Candidate DTO v8
    Note over R: Pauses before put
    W->>DB: COMMIT child change / aggregate gen9
    W->>C: Evict or bump generation 9
    R->>C: Put candidate generation 8
    Note over C: Stale refill without guard
```

### Blocking stale refills

Options:

- **Version floor/tombstone:** cache sink stores the minimum accepted version and rejects older candidates.
- **Aggregate generation:** bumped inside the authoritative transaction whenever any critical dependency changes; embedded in keys or guards.
- **Atomic sink CAS:** compare candidate version/generation against the floor atomically. In Redis Cluster, keys in multi-key Lua scripts must share a hash slot.
- **Read-your-writes:** clients supply `minimumVersion` to reject older cached snapshots and fall back to fresh origin reads.
- **Hard deadline:** never serve past expiry even if Caffeine still retains the value in RAM.

`DEL` wipes the payload and can erase the version baseline too. Comparing candidates only against **existing cached values** fails after `DEL`; store floors/generations independently with durable lifecycles.

### Does invalidation need an outbox?

When business permits eventual consistency and TTL heals failures, `@TransactionalEventListener(phase = AFTER_COMMIT)` works in-process. When **losing invalidation intent** on post-commit crashes is unacceptable, use a durable transactional outbox/CDC with idempotent/replayable consumers. Even an outbox does not create atomic SQL+Redis/Caffeine transactions.

Multi-JVM Caffeine L1 caches need fan-out or reconciliation; a Redis `DEL` from instance A **never deletes** Caffeine entries on instance B.

## 23. Preventing N+1 and Stampedes on List Screens

An API returning 100 orders of 15 lines each—**hypothetical** operational profiles across strategies:

| Strategy | Likely SQL/work | Downsides |
| --- | --- | --- |
| Load 100 orders + lazy-load lines per order | ~101 SELECTs, plus customer/product | N+1 and poor p99 |
| Cache entity orders and let serializer traverse lines | Unpredictable lazy SQL or exceptions | Uncontrolled fetching/serialization |
| Direct to-many fetch join on paginated query | Rows multiply per child; broken pagination | Row explosion, memory, paging errors |
| Two-step IDs + batched child projections | Bounded few SQL calls | Needs grouping/sorting, IN limits, snapshot care |
| Cache properly constructed DTO pages | App hits skip SQL/mappers | Key cardinality, dependency invalidation, stale guards |

No option is free. When caching DTO pages, an expiring hot key can send thousands of concurrent queries to the DB. Safeguards:

1. Per-key **single-flight within the JVM**.
2. Bounded executors/queues and origin semaphores to protect DB connections.
3. TTL jitter so hot keys do not expire in unison.
4. Best-effort Redis leases if instances share expensive misses, remembering leases alone do not block stale workers post-TTL.
5. Stale serving strictly within soft–hard TTLs and valid permissions.
6. Backoff/jitter/retry budgets on origin errors; never let lock-losers immediately stampede the DB.

`@Cacheable(sync = true)` helps coalesce same-key computations **where supported by the Cache provider**, without granting cluster-wide single-flight, transaction isolation, `sourceVersion` guards, or access control.

## 24. Performance Observability: Query Count Matters More Than "Cache Hit" Impressions

| Metric or trace | Question answered |
| --- | --- |
| `sql_statements_per_request` | How many SELECTs actually run per request/hit, including mapper/serializer? |
| `lazy_initialization_error_total` | Where are detached-association session errors happening? |
| `orm_collection_fetch_count` | How many collections are lazy-loading? |
| `orm_entity_fetch_count` | Are relationship traversals triggering excess entity loads? |
| `db_query_latency_p95/p99` | Are N+1s or heavy queries dominating latency? |
| `cache_valid_hit_ratio` | Do hits pass deadline/version/tenant checks? |
| `cache_value_serialized_bytes` | How big are Redis payloads / JSON graphs? |
| `cache_key_cardinality/eviction` | Are we storing too many query variants? |
| `jvm_heap_used/gc_pause_p99` | Is Caffeine retaining excessive object graphs? |
| `redis_latency_p99/network_bytes` | Does serialization/network outweigh DB queries? |
| `source_generation_mismatch` | Which dependencies are missing from DTO versions? |
| `stale_write_rejected_total` | How many stale loaders are guards catching? |
| `invalidation_commit_to_apply_lag` | How long after commit do L1/L2 keep serving old versions? |
| `api_latency_p95/p99/error_rate` | What latency/errors do real users experience? |

### Measurement tools in Hibernate/Spring

- Hibernate Statistics tracks prepared statements, entity/collection fetches/loads, and cache counters when `hibernate.generate_statistics` is on; check version overhead under heavy load.
- Datasource proxies, JDBC instrumentation, or query monitors count SQL across **the entire request**, including JSON serialization when ORM sessions remain open.
- PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` diagnoses DB plans/page accesses without measuring Spring cache hits or recursive JSON traversal.
- Micrometer/Caffeine stats, Redis metrics, JVM GC/heap, and per-request traces reveal whether caching truly cuts CPU/DB QPS or shifts costs into network/serialization.

**A test asserting only "`repository.findById` ran once" is insufficient.** Lazy loading can fire later via the session without invoking the repository method again.

### Use-case query-count testing

```text
Given:
    100 orders, 15 lines each
    Caffeine/Redis cache cold
When:
    GET /orders and full JSON serialization
Then:
    Zero LazyInitializationException
    Total SQL stays within request SQL budget
    Serialized body includes only allowed public fields
    Memory/value bytes stay within limits

When:
    Second GET on same page with valid DTO cache hit
Then:
    Zero SQL executed for that use case's data retrieval
    Zero lazy loads during serialization
    Response retains valid schema/tenant/version
```

Set the SQL "budget" after inspecting fetch plans (e.g., 2–5 queries for a small page) and enforce it; no single constant suits every mapping.

## 25. Mandatory Failure and Concurrency Tests

| Scenario | Setup | Pass condition |
| --- | --- | --- |
| **Detached lazy collection** | Load entity, close persistence context, access `lines` | Exposes broken entity design; DTOs stay session-free |
| **Caffeine reference aliasing** | Two callers read same key; caller A mutates object | Immutable cached DTO cannot be mutated |
| **Redis proxy serialization** | Cache entity with lazy to-one/to-many | Exposes errors/extra SQL; DTOs serialize/deserialize cleanly |
| **JSON recursion** | Bidirectional `Order` ↔ `OrderLine` | Non-recursive response; no leaked entity graph |
| **OSIV on/off** | Run same API under each setting | Intentional SQL count/behavior, not leaning on OSIV |
| **N+1** | 100 orders, 100 customer/line sets | SQL count does not grow linearly uncontrolled |
| **Batch fetch** | Configure appropriate batch size | Query and row counts measured; never assume zero SQL |
| **Two-step pagination** | To-many collection, page size 20 | Exact 20 parent IDs, proper sort and children |
| **EntityGraph to-many** | Combine with pageable query | No unintended wrong/in-memory pagination |
| **Child-only change** | UPDATE `OrderLine` without updating `Order` | Dependency/generation still invalidates cache |
| **Customer change** | Customer edits `displayName` | Cached `OrderSummary` does not serve old name past bound |
| **Read-fill race** | R reads gen8, W commits gen9 & evicts, R puts late | Stale candidate rejected |
| **Multi-instance L1** | A evicts Redis, B keeps Caffeine | B never violates `requiredVersion` or hard deadline |
| **Replica lag** | Primary gen9, read replica gen8 | Request requiring gen9 rejects gen8 |
| **Tenant/role isolation** | Two tenants with same order ID, differing roles | No shared entry or skipped authorization |
| **Permission revocation** | Cache holds DTO while permission revoked | Caller is denied access |
| **Cache outage** | Redis timeout / cold L1 | Bounded fallback, zero DB stampede |
| **Schema rollout** | Old and new DTO/serializer versions co-running | No broken deserialization or exposed fields |
| **Memory pressure** | Depth and child counts grow large | Value size/heap/GC stay within budget |

### The transaction-bound integration test trap

If a Spring test method carries `@Transactional` and rolls back at completion, `@TransactionalEventListener(AFTER_COMMIT)` callbacks **never fire** on uncommitted tests. To test post-commit invalidation, commit genuinely inside a service or use `TestTransaction` appropriately.

Test against a real Spring context (proxies, transaction managers, cache providers, serializers) rather than mocking `@Cacheable`. For JPA, use a database/fixture matching real mappings and SQL behavior; H2 or mocks miss PostgreSQL/MySQL query plans, locks, and driver semantics.

## 26. Practice Lab: Order API with `LAZY` Associations and Two Cache Tiers

An e-commerce system runs **8 Spring Boot instances**, per-instance Caffeine L1, shared Redis L2, and PostgreSQL Order DB as source of truth. Entities:

```text
PurchaseOrder
  id, tenantId, status, version, total
  customer: @ManyToOne(fetch=LAZY)
  lines: @OneToMany(fetch=LAZY)

OrderLine
  id, order, productId, quantity, priceAtPurchase

Customer
  id, tenantId, displayName, email
```

Current service:

```java
@Transactional(readOnly = true)
@Cacheable(cacheNames = "orderEntity", key = "#tenantId + ':' + #id")
public PurchaseOrder getOrder(String tenantId, long id) {
    return orderRepository.findByTenantIdAndId(tenantId, id)
        .orElseThrow();
}
```

The controller returns the entity directly to Jackson. On the listing screen, the service loads 100 orders and calls `getCustomer().getDisplayName()` and `getLines().size()` per order.

**Hypothetical events:**

1. Request 1 hits instance A for order 42; customer/lines stay `LAZY`.
2. Transaction closes before controller serialization; OSIV is off.
3. A developer turns OSIV on to silence the exception, yet SQL per request skyrockets.
4. The Redis serializer fails on uninitialized proxies or fires extra SQL.
5. Caffeine on instance B holds an entity reference; one caller accidentally mutates `status` on the cached object.
6. A writer updates an `OrderLine` and COMMITs, leaving `PurchaseOrder.version` unchanged under current mappings.
7. A reader loads gen8, writer commits gen9 and invalidates, reader puts gen8 late.
8. A user from tenant t10 requests the same order ID; role permissions were also just revoked.

**Tasks:**

1. Explain why a `@Cacheable` hit does not prove customer/lines loaded or guarantee zero SQL.
2. Reproduce `LazyInitializationException` after session close on an uninitialized association.
3. Compare enabling OSIV vs. building DTOs inside `@Transactional(readOnly=true)`; measure mapper and serializer SQL.
4. Estimate N+1 across 100 orders if each customer/line set fires separate `SELECT`s; note factors that alter the count.
5. Explain the difference between Caffeine object references and Redis serialized values when caching entities.
6. Why can `@Data` or `toString()` touching lazy collections hurt performance and logs?
7. Write immutable `OrderSummary` with allowed fields and an immutable `OrderLineSummary` list holding zero entities/proxies.
8. Use JPQL projections or `@EntityGraph`/two-step fetches to load only needed fields.
9. Why is `JOIN FETCH` to-many + `Pageable` buggy or costly? Design two-step parent IDs + child fetching.
10. When `Customer` renames or `OrderLine` edits quantity without bumping parent version, how should dependency versioning/invalidation work?
11. Design defenses against gen8 stale refills post-gen9 and stale L1 across 8 JVMs post-Redis eviction.
12. Place tenant/authorization checks cleanly when Spring Cache skips the service body on hits.
13. Write tests for serializer behavior, OSIV off, N+1, cache mutation, read-fill races, permission revocation, and Redis outages.
14. Propose metrics covering SQL counts, entity/collection fetches, serialized bytes, heap/GC, cache hits, stale-write rejects, and API p99.

**Hint:** If the initial list query is 1 SQL and each of 100 orders triggers 1 customer SELECT and 1 lines SELECT, the hypothetical total is ~**201 SELECTs**, before Product or other lookups. With DTO projections and bounded fetch plans, SQL drops sharply and cache hits need no session. Permissions, TTLs, child dependencies, and versions still require explicit handling.

## 27. Pre-Production Entity/Query Cache Checklist

- [ ] Identified whether entities are managed or detached, and which `LAZY` associations are uninitialized.
- [ ] Never cached JPA entities holding proxies/unloaded collections as if they were self-contained DTOs.
- [ ] Accounted for `@ManyToOne` defaulting to `EAGER` and `@OneToMany` to `LAZY`, rather than assuming defaults match.
- [ ] Measured Spring method cache hits alongside **full-request SQL counts**, including mappers/serializers.
- [ ] Never turned on OSIV/`lazy_load_no_trans` to hide lifecycle bugs without measuring N+1.
- [ ] JSON responses and Redis values never serialize whole entity graphs or sensitive fields.
- [ ] Mutable JPA entities are never shared across threads as references in Caffeine.
- [ ] Cache values use immutable DTOs with schemas, `sourceVersion`/generation, and explicit deadlines.
- [ ] Entity `equals`/`hashCode`/`toString` never touch lazy collections or leak PII.
- [ ] Separated JPA L1, Hibernate L2, Hibernate query cache, and Spring Cache rather than merging hit ratios.
- [ ] Fetch plans are explicit via projections, to-one joins/`@EntityGraph`, or bounded batching.
- [ ] Never combined uncontrolled to-many fetch joins with `Pageable`; row counts and cardinality measured.
- [ ] To-many graphs bound child counts, value bytes, heap, and API payload sizes.
- [ ] Tenant/role/permissions are never bypassed on `@Cacheable` hits; keys are collision-free.
- [ ] Multi-table queries invalidate when either parent **or child** mutates.
- [ ] Never assumed parent `@Version` increments on child or customer edits.
- [ ] `sourceVersion`/generation/CAS blocks post-commit stale refills; metadata survives `DEL payload`.
- [ ] Multi-instance Caffeine L1 uses fan-out/TTLs/reconciliation, not just writer-side Redis eviction.
- [ ] Cache hits never extend hard deadlines inherited from lower tiers.
- [ ] Single-flight, bounded concurrency, timeouts, and retry/backoff protect hot-key misses.
- [ ] Integration tests use real Spring proxies, JPA providers, serializers, and matching databases.
- [ ] Tests cover rollbacks/commits, OSIV off, stale races, multi-tenancy, permission revocation, and Redis failovers.
- [ ] Dashboards track SQL per request, lazy loads/exceptions, N+1, serialized sizes, origin QPS, p99, heap, and staleness.

## Conclusion

**A JPA entity with lazy-loaded associations is not a self-contained cache value.** It can carry proxies and persistent collections coupled to a persistence context, causing `LazyInitializationException` post-detachment, N+1 queries, or unintended JSON serialization; in Caffeine, shared references can even be mutated without DB commits. Hibernate L1/L2/query caches follow distinct semantics and are not equivalent to dropping entity graphs into Spring Cache/Redis. A far more durable pattern is **reading exactly the required data inside clear transaction and fetch boundaries, building immutable DTOs, and caching only snapshots with explicit scopes, permissions, versions, and TTLs**. Pair that with parent–child invalidation, stale-refill guards, multi-JVM L1 sync, stampede limits, and post-write freshness checks. Only declare optimization successful once end-to-end SQL counts, payloads, memory, latency, and result correctness are all verified.
