# Fetching with SELECT, JOIN, BATCH, or SUBSELECT in Hibernate

When Hibernate loads an entity, the question is not just **which data rows to retrieve**, but also **how and when to retrieve related associations**. An order list screen may need customer names and order lines. Fetching each relationship with a separate query easily leads to N+1 queries. Joining all relationships into a single SQL statement can multiply rows, consume excessive memory, or break pagination. Using batch or subselect lets Hibernate reduce secondary queries while keeping relationship data lazy.

The four commonly referenced strategies are:

- **SELECT:** loads the related entity/collection via a separate `SELECT` query when needed or when the mapping requires eager fetching.
- **JOIN:** loads the entity/association in the same query as the root query using an SQL `JOIN`.
- **BATCH:** groups multiple uninitialized proxies or collections into one or several `SELECT` queries using `IN (...)`.
- **SUBSELECT:** when a collection is initialized, loads collections of the same role for a previously queried group of owners using a secondary query with a subquery.

For example, an application loads 30 orders and needs customer information:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        "select o from PurchaseOrder o order by o.createdAt desc",
        PurchaseOrder.class
    ).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If each `customer` is a lazy proxy and the proxies are initialized individually, Hibernate may run one query to load orders followed by many queries to load customers. With batch fetching, Hibernate can group the customers to load into a single `SELECT` with multiple IDs. If the query uses `JOIN FETCH` from the outset, customers can be loaded alongside the orders query.

No single strategy is always best. Choose how to fetch based on **the data the screen actually needs, record counts, relationship types, pagination, and SQL/database limits**. This lesson covers each strategy, configuration, illustrative SQL, N+1 scenarios, collection fetching errors, and how to combine multiple strategies in a Hibernate application.

## 1. Distinguishing FetchType and FetchMode

Before choosing SELECT/JOIN/BATCH/SUBSELECT, separate two commonly confused concepts:

- Jakarta Persistence **`FetchType`** (`LAZY`, `EAGER`) describes when / how strictly an association must be loaded.
- Hibernate **`FetchMode`** (`SELECT`, `JOIN`, `SUBSELECT`) describes how Hibernate executes the fetch in the corresponding mappings.
- **Batch fetching** is a mechanism to group multiple lazy loads into a set of batched queries; it can be configured via `@BatchSize` or a global setting.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

`LAZY` means Hibernate may defer loading `Customer` until the application needs the data. When loading is needed, the execution can be a separate `SELECT`, batch fetching, or another specific query plan.

Hibernate-specific example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@Fetch(FetchMode.SELECT)
@JoinColumn(name = "customer_id")
private Customer customer;
```

`FetchMode.SELECT` specifies loading via a secondary `SELECT`; it does not turn the association eager by itself. Initialization timing still depends on `FetchType`, persistence context state, and the running query.

| Concept | Values / configuration | Question answered |
|---|---|---|
| JPA `FetchType` | `LAZY`, `EAGER` | When should/must the association be loaded? |
| Hibernate `FetchMode` | `SELECT`, `JOIN`, `SUBSELECT` | What query shape is used to load the association? |
| Batch fetching | `@BatchSize`, `hibernate.default_batch_fetch_size` | How many proxies/collections can be grouped into one `SELECT`? |
| Query fetch plan | `JOIN FETCH`, `EntityGraph` | Which associations does a specific query use case need? |

`FetchMode` is a Hibernate-specific API, not a standard Jakarta Persistence enum. Always check the exact Hibernate version when using provider-specific annotations or settings.

### 1.1. Fetch plans should start from the use case

An entity can appear on multiple screens:

- An order list page only needs the order code and customer name.
- A detail page also needs order lines, shipping address, and payments.
- A reporting job only needs total amount and creation date.
- An update API only needs status and version.

Do not force a single huge fixed fetch plan onto an entity to serve every screen. Keep sensible defaults on the mapping, while queries/services choose the needed data per use case via `JOIN FETCH`, `EntityGraph`, projections, or batch fetching.

## 2. Data model used in examples

Suppose a sales system has `PurchaseOrder`, `Customer`, and `OrderLine`.

```mermaid
classDiagram
    class Customer {
        Long id
        String name
    }
    class PurchaseOrder {
        Long id
        Instant createdAt
        Customer customer
        List~OrderLine~ lines
    }
    class OrderLine {
        Long id
        String sku
        int quantity
        PurchaseOrder order
    }
    Customer "1" <-- "0..*" PurchaseOrder : many-to-one
    PurchaseOrder "1" --> "0..*" OrderLine : one-to-many
```

Simplified mapping:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public String getName() {
        return name;
    }
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY,
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}
}
```

This is an illustrative mapping; constructors, helper methods, imports, and business methods can be added per project. `PurchaseOrder.customer` is the owning side of the many-to-one relationship because it holds the foreign key `customer_id`. `PurchaseOrder.lines` is the inverse side of the one-to-many because it declares `mappedBy = "order"`.

For `@ManyToOne`, JPA defaults to `EAGER` if unspecified; the example explicitly sets `LAZY` to avoid loading customers unnecessarily. For `@OneToMany`, the default is `LAZY`. Even when the mapping declares `LAZY`, a specific query can still request immediate loading via `JOIN FETCH` or `EntityGraph`.

## 3. SELECT fetching: loading associations with separate SELECTs

`SELECT` is the approach of loading an association with an additional query. This strategy is common when an association is set to `LAZY` and the application accesses it after the owner entity has been loaded.

### 3.1. Lazy loading with SELECT

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

Querying orders:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        "select o from PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();
```

The first SQL statement might look like:

```sql
SELECT o.id, o.created_at, o.customer_id
FROM purchase_orders o;
```

If the application accesses:

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

Hibernate may run an additional `SELECT` to load `Customer`:

```sql
SELECT c.id, c.name
FROM customers c
WHERE c.id = ?;
```

If 30 orders reference 30 different customers without appropriate batching/caching, the total query count can be 1 order query + 30 customer queries.

### 3.2. SELECT is not always N+1

If 30 orders only reference 4 distinct customers, the persistence context can reuse the same managed `Customer` for orders sharing the same `customer_id`. In that case, the number of secondary queries may be close to the number of distinct unloaded customer IDs, not necessarily 30.

The second-level cache can also reduce `SELECT`s hitting the DB. However, caching should not be used as an excuse to ignore fetch plans: cold-cache performance must still be reasonable, and cache invalidation carries its own cost.

### 3.3. EAGER does not mean JOIN

A common design mistake is thinking that:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

will always produce an SQL `JOIN`. `EAGER` requires the association to be loaded when the entity is retrieved under JPA semantics, but Hibernate may use secondary `SELECT`s to satisfy that requirement depending on the query/mapping. If a list of entities is loaded and each has an `EAGER` association, secondary `SELECT`s can still cause N+1.

Therefore, **`FetchType.EAGER` is not a general solution for N+1**. Identify which queries need the association and choose an appropriate fetch plan.

### 3.4. When is SELECT appropriate?

- The association is rarely accessed.
- Each request only needs one entity and a few relationships.
- You want to avoid loading large data if the use case does not use it.
- The number of owners is small or supported by batch fetching.
- The query needs to stay simple without multiplying rows via collection joins.

### 3.5. When does SELECT become a problem?

- Iterating over many owners and accessing the same lazy association.
- `EAGER` entity mappings forcing the ORM to load secondary relationships for a large list.
- Serialization/mappers accessing lazy fields inside a loop.
- Templates/controllers touching relationship getters unexpectedly.
- A long read transaction issuing hundreds or thousands of secondary queries.

A common symptom in logs looks like:

```text
SELECT ... FROM purchase_orders ...
SELECT ... FROM customers WHERE id = ?
SELECT ... FROM customers WHERE id = ?
SELECT ... FROM customers WHERE id = ?
...
```

This is a sign to investigate N+1, though not every repeated `SELECT` is N+1. Count queries, identify the exact call path, and measure actual cost.

## 4. JOIN fetching: loading associations in the same query

`JOIN` fetching uses an SQL `JOIN` to fetch both owner and association data in one query. At the JPQL level, the standard way is `JOIN FETCH`.

### 4.1. JOIN FETCH for to-one relationships

If a list screen needs the customer name for every order:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        join fetch o.customer
        order by o.createdAt desc
        """,
        PurchaseOrder.class
    ).getResultList();
```

Illustrative SQL:

```sql
SELECT
    o.id, o.created_at, o.customer_id,
    c.id, c.name
FROM purchase_orders o
JOIN customers c
    ON c.id = o.customer_id
ORDER BY o.created_at DESC;
```

`Customer` is loaded alongside the query. When the loop calls `order.getCustomer().getName()`, Hibernate does not need a separate `SELECT` per customer since the association is already fetched.

If the relationship is optional, use `LEFT JOIN FETCH`:

```java
select o
from PurchaseOrder o
left join fetch o.customer
```

`JOIN FETCH` (inner join) returns only owners that have a matching record on the related side. `LEFT JOIN FETCH` retains owners even when the association does not exist / is null. With `optional=false` mappings and `NOT NULL` FKs, inner join is usually suitable; with optional associations, be careful not to drop owners.

### 4.2. JOIN FETCH for collections

A detail screen needs the order lines:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        left join fetch o.lines
        where o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .getResultList();
```

SQL may resemble:

```sql
SELECT
    o.id, o.created_at,
    l.id, l.order_id, l.sku, l.quantity
FROM purchase_orders o
LEFT JOIN order_lines l
    ON l.order_id = o.id
WHERE o.id = ?;
```

One order with 5 lines produces 5 SQL rows with the order's columns repeated. Hibernate assembles them into a single `PurchaseOrder` object with its `lines` collection.

### 4.3. Why does joining a collection multiply rows?

If a query loads 20 orders and each averages 5 lines, the SQL result may contain around 100 rows instead of 20. If an order has multiple joined collections, row counts can grow as the product of element counts.

For example, an order with 4 lines and 3 payments:

```text
Order
  Lines:    4 elements
  Payments: 3 elements

JOIN both collections simultaneously:
  4 × 3 = 12 SQL rows for a single order
```

This can cause:

- Owner data repeated across many result rows.
- Large network payloads.
- JDBC hydration and deduplication overhead.
- Increased memory usage.
- Complex query plans and expensive joins.

`JOIN` fetch is usually very helpful for to-one associations; for collections, limit the number of collections and result rows.

### 4.4. DISTINCT and duplicate entity results

JPQL:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
```

expresses the intent that root entity results should not be duplicated. In Hibernate 6, duplicate entity results caused by join fetches are automatically deduplicated at the entity result level per this version's behavior. In older Hibernate versions, `distinct` was commonly used to request root-level deduplication.

Note: SQL `DISTINCT` across all columns including line columns does not necessarily eliminate distinct rows of the same order, because each line has a different ID/sku/quantity. Hibernate assembling rows into root entities and collections is a separate step from SQL `DISTINCT`. Check behavior for your Hibernate version and do not treat `distinct` as a way to shrink join payload.

### 4.5. JOIN FETCH and pagination are a dangerous combination for collections

Example:

```java
entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        left join fetch o.lines
        order by o.createdAt desc
        """,
        PurchaseOrder.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

When paginating over a collection join result, SQL limits apply to joined rows rather than simply 20 root orders. That could truncate an owner's collection or force Hibernate to handle pagination in memory depending on version/configuration; it may log a warning or throw an error if configured to forbid pagination over collection fetches.

**Do not paginate directly on a collection fetch-join query.**

A common approach uses two steps:

1. Query a page of owner IDs in order.
2. Query to fetch associations for that exact list of IDs.
3. Restore ordering according to the initial ID list if needed.

```java
List<Long> ids = entityManager.createQuery(
        """
        select o.id
        from PurchaseOrder o
        order by o.createdAt desc, o.id desc
        """,
        Long.class
    )
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();

List<PurchaseOrder> fetched = ids.isEmpty()
    ? List.of()
    : entityManager.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        join fetch o.customer
        left join fetch o.lines
        where o.id in :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
```

This example needs to re-sort `fetched` by the order of `ids` if page order matters, because SQL `IN (:ids)` does not guarantee parameter order. If multiple collections exist, consider loading each collection via batch/subselect or separate queries instead of joining them all.

### 4.6. MultipleBagFetchException

Hibernate may throw `MultipleBagFetchException` when a query attempts to fetch join multiple bag collections at the same time. A bag is typically an unordered `List`-typed collection without an element distinguishing key under the corresponding mapping; exact details depend on mapping and Hibernate version.

Common example:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
```

If both `lines` and `payments` are bags, Hibernate may be unable to process the join result safely. Switching a `List` to a `Set` just to dodge the exception is not always right: `Set` has its own equality/`hashCode` semantics and can lose ordering or yield different results.

Usually better approaches:

- Fetch join one collection and batch fetch the other.
- Split into multiple controlled queries within the same persistence context.
- Use a DTO projection to fetch flat data when only display is needed.
- If the domain genuinely needs an ordered `List`, consider `@OrderColumn` with full awareness of position-storage costs.
- Limit how many collections are fetch-joined in one query.

## 5. Batch fetching: grouping multiple lazy loads into one SELECT

Batch fetching solves the scenario where the application still wants lazy associations without issuing one `SELECT` per proxy/collection. Hibernate groups multiple uninitialized objects of the same type into a query with an ID list.

### 5.1. SQL before and after batching

Without batching:

```sql
SELECT * FROM purchase_orders;

SELECT * FROM customers WHERE id = 10;
SELECT * FROM customers WHERE id = 11;
SELECT * FROM customers WHERE id = 12;
SELECT * FROM customers WHERE id = 13;
```

With batch fetching:

```sql
SELECT *
FROM customers
WHERE id IN (10, 11, 12, 13);
```

Instead of N secondary queries, Hibernate can load a group of proxies in a single `SELECT`. If the number of IDs exceeds the batch size, the ORM splits them into multiple batches.

### 5.2. @BatchSize on an entity

Placed on the target entity to batch proxies of that entity:

```java
@Entity
@BatchSize(size = 16)
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    private String name;
}
```

When the application initializes one `Customer` proxy, Hibernate can simultaneously load other pending `Customer` proxies of the same type in the persistence context, up to the appropriate batch size.

This helps when many orders reference many customers and a loop needs each customer's name. A batch will not always contain exactly 16 IDs; the actual count also depends on pending proxies, data already in the persistence context/cache, and Hibernate's batch selection.

### 5.3. @BatchSize on a collection

Collections of the same role across multiple owners can be batched:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 20)
private List<OrderLine> lines = new ArrayList<>();
```

When the application initializes `lines` on one order, Hibernate can load the `lines` collection for multiple orders present in the context using a query like `WHERE order_id IN (...)`.

### 5.4. Global batch size configuration

Hibernate has a setting:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=16
```

This setting provides a default batch fetch size for eligible mappings without an explicit size. `@BatchSize(size = ...)` allows tuning per specific entity/collection.

Do not confuse this with:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
```

- `hibernate.default_batch_fetch_size` batches `SELECT`s to initialize lazy proxies/collections.
- `hibernate.jdbc.batch_size` batches `INSERT`/`UPDATE`/`DELETE` over JDBC.

These two settings serve two different directions: one batches **association reads**, and the other batches **DML execution**.

### 5.5. Batch fetching entity proxies

Example:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        "select o from PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If `Customer` is configured with `@BatchSize(size = 16)`, Hibernate can load a group of `Customer` proxies when the first proxy is initialized. Remaining proxies in the batch are populated from that shared result.

### 5.6. Batch fetching collections

If a query loads a page of orders and then needs the lines of each order:

```java
List<PurchaseOrder> orders = loadOrderPage();

for (PurchaseOrder order : orders) {
    int count = order.getLines().size();
    System.out.println(count);
}
```

With a batch size of 16 on the collection role, Hibernate can load lines for one batch of orders in a secondary `SELECT`, then continue with the next batch. This is still lazy fetching: collections are only loaded when the application touches a collection needing initialization.

### 5.7. When is batching appropriate?

- The query loads a set of owners, but not all owners need the same collection.
- The application wants to retain lazy loading to avoid fetching unused data.
- N+1 occurs from accessing many proxies/collections of the same role.
- Joining collections multiplies rows or interferes with pagination.
- You have a bounded page/batch of owners.

### 5.8. Limits and choosing a size

A batch size that is too small leaves many round-trips; too large can create long `IN` lists, bind too many parameters, and increase data loaded at once. Databases also have limits on bind parameters or statement sizes.

Start with a moderate value (such as 16 or 32), then measure on real workloads. Do not treat an illustrative number as a universal recommendation for every DBMS.

Batch fetching does not guarantee running only one query for all data. With 1000 proxies and batch size 16, Hibernate still needs multiple `SELECT` batches; if some proxies are already cached, the query count may drop.

## 6. SUBSELECT fetching: loading collections of an owner group via a subquery

Hibernate has `FetchMode.SUBSELECT` for collections. When one owner's collection is initialized, Hibernate can load collections of the same role for owners loaded by the preceding query within the same persistence context, using a secondary query with a subselect.

### 6.1. Configuration

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @Fetch(FetchMode.SUBSELECT)
    private List<OrderLine> lines = new ArrayList<>();
}
```

`@Fetch(FetchMode.SUBSELECT)` is a Hibernate-specific annotation. It applies to collection fetching; it is not meant for `@ManyToOne` to-one associations.

### 6.2. Conceptual behavior

Suppose a query loads 20 orders:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.id
        """,
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .getResultList();
```

Initially, each order's `lines` can remain uninitialized. When the application accesses:

```java
orders.get(0).getLines().size();
```

Hibernate can load `lines` for the previously queried owner group using a `SELECT` shaped conceptually like:

```sql
SELECT l.*
FROM order_lines l
WHERE l.order_id IN (
    SELECT o.id
    FROM purchase_orders o
    WHERE o.status = ?
);
```

Actual SQL may vary by Hibernate version, dialect, and how the original owner query was expressed. Key point: instead of one `SELECT` per collection, Hibernate uses a secondary query to load collections of the same role for the related group of owners.

### 6.3. How SUBSELECT differs from BATCH

| Criterion | BATCH | SUBSELECT |
|---|---|---|
| How owners are grouped | Groups a set of IDs per batch size | Relies on the owner set from the prior query |
| Typical SQL | `WHERE owner_id IN (?, ...)` | `WHERE owner_id IN (subquery...)` or equivalent secondary SQL |
| Owner limit per query | Bounded by batch size and pending proxies/collections | Can apply to the previously queried owner set |
| Best suited for | Large owner sets needing bounded batches | Loading an owner group together and usually needing the same collection role |
| Over-fetching risk | May load extra owners in the batch | May load collections for many owners even if only the first is touched |
| Configuration | `@BatchSize` / global setting | `@Fetch(FetchMode.SUBSELECT)` |

### 6.4. When is SUBSELECT useful?

- One query loads a clearly scoped group of owners.
- The screen then needs the same collection role for most or many owners in that group.
- You want to avoid N+1 without multiplying owner rows in the root query.
- Collection sizes are moderate and the owner set is not huge.
- The initial owner query is stable, making subselect scope predictable.

### 6.5. When can SUBSELECT load too much?

If the initial query returns 5000 orders yet code only needs lines for the first order, initializing one collection can cause Hibernate to load collections for many owners in that set. That is wasted work relative to actual demand.

When only a few collections are needed, bounded batch fetching may make more sense. If only total line count is needed, a `count(...)` DTO query can be much more efficient than loading full `OrderLine` entities.

### 6.6. SUBSELECT is not a JPQL SQL subquery

Distinguish three concepts:

- `@Fetch(FetchMode.SUBSELECT)`: Hibernate's collection fetching mechanism.
- JPQL `where x.id in (select ...)`: a subquery written explicitly by the developer inside a query.
- `@Subselect`: another Hibernate annotation for mapping an entity from a fixed SQL `SELECT`.

Their names look similar, yet their purposes are completely different. `FetchMode.SUBSELECT` does not map an entity from an SQL query, nor is it a substitute for DTOs.

## 7. Combining strategies per association

An entity graph may need multiple loading mechanisms. You do not have to pick one strategy for the entire entity.

Example order list screen:

- `Customer` is to-one and must be shown for every order: `JOIN FETCH`.
- `Lines` is a collection, only opened for details on some orders: `LAZY` + `BATCH`.
- A report loads a group of orders and needs all lines for that group: `SUBSELECT` or a separate query.
- Some screens only need total line count: DTO projection.

### 7.1. Default mapping and query-specific overrides

Mapping:

```java
@ManyToOne(fetch = FetchType.LAZY)
@BatchSize(size = 32)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<OrderLine> lines = new ArrayList<>();
```

List query:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        join fetch o.customer
        order by o.createdAt desc
        """,
        PurchaseOrder.class
    ).getResultList();
```

This query fetches `Customer` immediately; `lines` remains lazy and can be batched when a screen/flow actually accesses multiple collections.

### 7.2. EntityGraph as a declarative fetch plan

Jakarta Persistence provides `EntityGraph` to specify associations to load for a query without writing `JOIN FETCH` directly:

```java
@EntityGraph(attributePaths = {"customer"})
@Query("select o from PurchaseOrder o order by o.createdAt desc")
List<PurchaseOrder> findRecentOrders();
```

This is a Spring Data JPA example. `EntityGraph` expresses the fetch plan; the provider decides how to execute it based on mapping/query. It does not guarantee a single simple `JOIN`, and if the graph contains large collections, row multiplication/pagination must still be evaluated.

### 7.3. Projections instead of loading an entity graph

If a screen only needs order code and customer name:

```java
public record OrderListRow(
    Long orderId,
    Instant createdAt,
    String customerName
) {}

List<OrderListRow> rows =
    entityManager.createQuery(
        """
        select new com.example.OrderListRow(
            o.id,
            o.createdAt,
            c.name
        )
        from PurchaseOrder o
        join o.customer c
        order by o.createdAt desc
        """,
        OrderListRow.class
    ).getResultList();
```

A projection retrieves only needed data without hydrating the `lines` collection or holding a large managed graph in the persistence context. This is often a strong choice for read APIs, lists, and reports.

## 8. N+1 queries: identification and choosing a fix

N+1 is the situation where one query fetches a set of owners, and then an additional query is issued for each owner/association when the application accesses related data.

### 8.1. N+1 example with a collection

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        "select o from PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

If there are N orders and the lazy `lines` collection is selected separately, the query count can be:

\[
Q = 1 + N
\]

With 100 orders, there can be 101 `SELECT`s. If an appropriate query join-fetches the collection, the query count can drop to one while SQL row count increases with line count. Batch/subselect can lower secondary queries without multiplying owner rows in the initial query.

### 8.2. N+1 with a to-one association

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If `Customer` proxies are uninitialized and not batched/cached, Hibernate may issue one `SELECT` per distinct customer ID. `@BatchSize` on `Customer` or querying with `JOIN FETCH o.customer` are common solutions.

### 8.3. Reducing query count does not always reduce total time

A massive `JOIN` can return hundreds of thousands of repeated rows. A single very expensive query is sometimes slower than a few small well-indexed `SELECT`s. Examine:

- Total SQL statement count.
- Total rows returned from the DB.
- Payload bytes and repeated data.
- Execution plans and indexes.
- Hydration time and memory.
- Cache hits/misses.
- How many collections are actually used.

Measure both **query count and total query cost**, rather than optimizing a single metric.

## 9. JOIN FETCH with to-one and collections: practical rules

### 9.1. To-one is usually a good candidate for JOIN FETCH

A `ManyToOne` or `OneToOne` usually adds at most one related row per owner (assuming valid keys and mapping). Joining a few to-one associations is usually manageable:

```java
select o
from PurchaseOrder o
join fetch o.customer
left join fetch o.shippingAddress
where o.status = :status
```

However, joining many to-one relationships can still produce wide SQL across many tables. Only fetch associations the use case genuinely needs.

### 9.2. One collection can fit if the set is small

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
where o.id = :id
```

When querying a single order by ID with a moderate line count, `JOIN FETCH` on the collection is convenient and avoids pagination issues.

### 9.3. Multiple collections should split strategies

If a screen needs `lines`, `payments`, and `shipments`, you do not have to fetch-join all three. One plan might be:

1. Query orders + customer via `JOIN FETCH`.
2. Load `lines` via batch fetching.
3. Load `payments` via a separate query/DTO.
4. Load `shipments` only for orders where details are expanded.

Each query can run within the same transaction/persistence context if identity consistency is required, though memory and transaction duration must be considered.

## 10. Pagination: data-loading strategies for list pages

### 10.1. Safer with to-one fetches

Fetch-joining a to-one association typically does not multiply owner rows like collections do, so it can be used with pagination if the query and mapping fit:

```java
select o
from PurchaseOrder o
join fetch o.customer
order by o.createdAt desc, o.id desc
```

A stable ordering is required, usually adding the primary key as a tie-breaker. The database and query plan must still be measured.

### 10.2. Do not paginate directly over collection fetch joins

With collections, pagination limits joined rows rather than root entities straightforwardly. Hibernate may warn or be forced to paginate in memory depending on version/settings.

Some Hibernate configurations can enable fail-fast behavior for this scenario (the setting for failing on pagination over collection fetch); check the exact setting name and behavior for your version.

### 10.3. Two queries: page IDs then fetch data

First query retrieves the page of IDs:

```java
List<Long> ids = entityManager.createQuery(
        """
        select o.id
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        Long.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

Second query loads the required graph:

```java
List<PurchaseOrder> page = ids.isEmpty()
    ? List.of()
    : entityManager.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        join fetch o.customer
        left join fetch o.lines
        where o.id in :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
```

Then re-sort according to `ids` if needed, since SQL `IN` does not preserve order. If the page involves multiple collections, avoid fetch-joining all of them; batch/subselect or separate queries may fit better.

Both queries should run under an appropriate transaction/isolation level if the ID page and detail data must reflect the same snapshot. Under concurrent modifications, an owner could be deleted or updated between the two queries depending on isolation.

## 11. Subselect and batch for large collections

### 11.1. Choose BATCH when you want bounded loading groups

Suppose a page has 100 orders, yet the screen only opens details for 5 orders. A batch size of 16 loads collections for the needed owners in groups, rather than loading collections for all 100 owners the moment one collection initializes.

### 11.2. Choose SUBSELECT when most owners need the collection

If a report always displays line totals for an entire page of 30 orders, subselect fetching can load collections of the same role for the queried owner set via one secondary query. This avoids joins that repeat owner rows while loading all required collections.

### 11.3. Use aggregate projections if only counts/sums are needed

If only `lineCount` is needed, there is no need to load every `OrderLine`:

```java
public record OrderLineCount(Long orderId, Long lineCount) {}

List<OrderLineCount> counts =
    entityManager.createQuery(
        """
        select new com.example.OrderLineCount(
            o.id,
            count(l.id)
        )
        from PurchaseOrder o
        left join o.lines l
        group by o.id
        """,
        OrderLineCount.class
    ).getResultList();
```

This is an aggregate query, usually much cheaper than loading a collection just to call `size()` when element counts are large. Note that calling `Collection.size()` on a lazy collection often initializes the entire collection; certain mappings/query patterns may support a separate count query, but do not assume every case runs only a `COUNT`.

## 12. Common configurations and annotations

### 12.1. FetchType.LAZY

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

`LAZY` defers loading until the association is accessed or a query fetch plan requests it. For to-one, actual laziness can depend on proxies/bytecode enhancement, class types, and Hibernate version. JPA treats `LAZY` as a hint on some associations; the provider may load eagerly in certain cases.

### 12.2. FetchType.EAGER

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

`EAGER` requires the provider to load the association per JPA semantics, without forcing it to use `JOIN`. Broad `EAGER` mappings can make simple queries load excessive data and trigger secondary `SELECT`s. Generally avoid turning every association `EAGER` to fix a lazy initialization exception.

### 12.3. Hibernate @Fetch

```java
@Fetch(FetchMode.SELECT)
private List<OrderLine> lines;

@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines;
```

`@Fetch` is Hibernate-specific. `FetchMode.SELECT` uses separate `SELECT`s; `FetchMode.SUBSELECT` uses subselect fetching for collections. `FetchMode.JOIN` requests join fetching and typically makes the association eager at the mapping level; it is not an option to keep an association lazy and wait for a getter to join later.

### 12.4. @BatchSize

```java
@BatchSize(size = 24)
@Entity
public class Customer {
    @Id
    private Long id;
}
```

Or on a collection:

```java
@OneToMany(mappedBy = "order")
@BatchSize(size = 24)
private List<OrderLine> lines;
```

Choose the size based on how many owners are typically loaded together and database bind parameter limits.

### 12.5. Global setting

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=16
```

This setting applies a default for eligible batch fetching. Do not confuse it with:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
```

`hibernate.jdbc.batch_size` is for JDBC batching of DML statements, not grouping lazy association `SELECT`s. `hibernate.default_batch_fetch_size` is the `SELECT` batch-fetching setting.

## 13. LazyInitializationException and data-loading boundaries

If a `LAZY` association is accessed after the persistence context has closed:

```java
PurchaseOrder order = orderService.findOrder(orderId);
// Transaction / persistence context has ended.

String customerName = order.getCustomer().getName();
// May throw LazyInitializationException.
```

This indicates the application is accessing an unloaded association after the entity became detached. The right solution is to choose a fetch plan inside the service transaction or return a DTO containing the needed data, not enabling `EAGER` by default for all relationships.

Example service returning a DTO:

```java
@Transactional(readOnly = true)
public OrderDetailsDto getDetails(Long id) {
    PurchaseOrder order = entityManager.createQuery(
            """
            select distinct o
            from PurchaseOrder o
            join fetch o.customer
            left join fetch o.lines
            where o.id = :id
            """,
            PurchaseOrder.class
        )
        .setParameter("id", id)
        .getSingleResult();

    return toDetailsDto(order);
}
```

The DTO is built while associations are still accessible. Controllers/serializers never need to open lazy collections outside a transaction.

## 14. Fetching and second-level cache

The second-level cache can reduce `SELECT`s if entities/collections are cached and cache entries are valid. However, it does not replace a fetch plan:

- Cold caches still hit the DB.
- Cache hits have lookup/deserialization and consistency costs.
- `JOIN` queries can still return many repeated rows.
- Batch fetching can help group proxy cache misses.
- Caching a collection does not automatically mean its element entities are cached.
- Native SQL / external writers require proper invalidation mechanisms.

Measure performance with realistic cache states (cold/warm) and invalidation policies. Do not optimize a query solely on benchmark numbers when all data sits in cache.

## 15. Common design mistakes

### 15.1. Turning every association EAGER to avoid LazyInitializationException

This can cause queries to over-fetch data, emit secondary `SELECT`s, and trigger N+1. Instead, define the use case and use `JOIN FETCH`, `EntityGraph`, batching, or DTOs.

### 15.2. Fetch-joining multiple collections in the same query

This can multiply rows by the product of collection sizes or throw `MultipleBagFetchException`. Fetch one collection, batch/subselect the others, or split queries.

### 15.3. Paginating over collection fetch joins

This can truncate collections or force Hibernate to paginate in memory. Page IDs first and fetch by ID, or use DTOs/projections.

### 15.4. Assuming JOIN is always faster than SELECT

`JOIN` can cause row multiplication and heavy execution plans. Useful for to-one; for large collections, batch/subselect or separate queries can be better.

### 15.5. Thinking BATCH is JDBC batching

`@BatchSize` groups lazy load `SELECT`s. `hibernate.jdbc.batch_size` groups DML executions. They are separate mechanisms.

### 15.6. Using SUBSELECT for a huge owner set

Initializing one collection can make Hibernate load the same collection role for many previously queried owners. If only a few owners are needed, a bounded batch size can be more appropriate.

### 15.7. Calling collection.size() in a loop without knowing the fetch plan

This can trigger N+1 or load the entire collection. If only a count is needed, use an aggregate query.

### 15.8. Serializing entities directly

Serializers invoke lazy getters, causing unexpected queries or `LazyInitializationException`. Return DTOs/projections with explicit fetch plans.

### 15.9. Relying on second-level cache to mask N+1

Caches can reduce queries in a warm environment, but do not protect cold starts or cache misses. Fetch plans still must be sound.

### 15.10. Picking batch sizes by intuition

Overly large batches increase bind parameters and payload; overly small ones leave many round-trips. Measure typical owner counts in the persistence context, DB parameter limits, and actual latency.

## 16. Examples of choosing a strategy per screen

| Use case | Data needed | Strategy to consider |
|---|---|---|
| List of 50 orders with customer name | To-one customer | To-one `JOIN FETCH` or DTO projection |
| Detail page of one order with all lines | One owner, one collection | Collection `JOIN FETCH` |
| Order list page, only expanding some lines | Selectively accessed lazy collection | `BATCH` |
| Report loading a group of orders and showing lines for most owners | Same collection role across an owner group | `SUBSELECT` or separate query |
| Report needing only line count and total quantity | Aggregate | DTO projection + `COUNT`/`SUM` |
| Page with multiple large collections | Multiple collections | Split queries, `BATCH`/`SUBSELECT`, avoid joining all |
| Update API changing only status | Few fields, no graph needed | Load managed entity, avoid extra association fetches |
| Exporting hundreds of thousands of records | Flat data, large volume | DTO/native query, cursor/streaming, and batched transactions |

### 16.1. A concrete fetch plan for a list

Goal: display order code, creation date, and customer name; lines are not needed.

Projection:

```java
public record OrderSummary(
    Long id,
    Instant createdAt,
    String customerName
) {}

public List<OrderSummary> listSummaries() {
    return entityManager.createQuery(
        """
        select new com.example.OrderSummary(
            o.id,
            o.createdAt,
            c.name
        )
        from PurchaseOrder o
        join o.customer c
        order by o.createdAt desc, o.id desc
        """,
        OrderSummary.class
    ).getResultList();
}
```

No need to load the `lines` collection or manage an entire entity graph just to render a list.

### 16.2. A fetch plan for a detail page

```java
public OrderDetailsDto getDetails(Long id) {
    PurchaseOrder order = entityManager.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        join fetch o.customer
        left join fetch o.lines
        where o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", id)
    .getSingleResult();

    return toDetailsDto(order);
}
```

A single specific order should limit row multiplication; if the collection is very large, query lines separately with pagination instead of loading all of them.

### 16.3. A fetch plan for a multi-owner page

- Query page IDs and columns needed for sorting.
- Query owners + to-one via `JOIN FETCH`.
- Collections needed for many owners: use batch or subselect.
- Collections needing only counts: aggregate DTO.
- Map to DTOs inside the transaction and return outside.

This ensures each association is loaded according to need rather than via one giant query.

## 17. Inspecting SQL and performance

Do not choose SELECT/JOIN/BATCH/SUBSELECT by gut feel. Inspect the SQL Hibernate executes.

### 17.1. Enable SQL logging in development

Spring Boot / Hibernate 6 example:

```properties
logging.level.org.hibernate.SQL=DEBUG
spring.jpa.properties.hibernate.generate_statistics=true
```

If bind values are needed, the Hibernate 6 logger is typically:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind logs can expose personal data or secrets, so enable them only under controlled environments.

### 17.2. Count queries

With the same fixture:

1. Load a list of 30 orders.
2. Access customer for each order.
3. Record the `SELECT` count.
4. Add `@BatchSize` or `JOIN FETCH`.
5. Re-run with persistence context/caches appropriately reset.
6. Compare query count, returned rows, and duration.

Do not benchmark in a context that already holds all entities or a warm cache if the goal is evaluating cold loads.

### 17.3. Measure row count and payload

For example, `JOIN FETCH` may drop 31 queries down to 1 query yet return 150 repeated rows. Batching may issue 3 secondary queries returning 16 customers each. Compare total payload, execution plans, CPU, memory, and hydration time.

### 17.4. Test with realistic data distributions

If dev only has 2 orders and 1 line per order, every strategy looks fast. Production might have an order with 10,000 lines, or 1000 orders across many customers. Benchmarks need data representing realistic cardinality and skew.

## 18. Decision process

Choose strategies in sequence:

1. **Identify the data the use case needs.** Entity, full collection, a few columns, or aggregate?
2. **Identify cardinality.** To-one or collection? How large can the collection grow?
3. **Identify owner count loaded.** One entity, one page, or thousands of owners?
4. **If to-one is needed immediately:** consider `JOIN FETCH` or `EntityGraph`.
5. **If one collection of one owner is needed immediately:** consider `JOIN FETCH`.
6. **If multiple collections or pagination:** avoid joining all; check `BATCH`, `SUBSELECT`, or separate queries.
7. **If lazy SELECTs create N+1:** consider `@BatchSize`, `hibernate.default_batch_fetch_size`, or query-specific fetch plans.
8. **If only counts/totals are needed:** use projections/aggregates instead of loading the entire collection.
9. **If returning data from an API:** map DTOs inside the transaction; do not let serializers trigger lazy loads.
10. **Measure SQL and execution plans** on near-realistic data before finalizing.

```mermaid
flowchart TD
    A["Use case needs to load data"] --> B{"Only a few fields / aggregates?"}
    B -- "Yes" --> C["DTO / projection / aggregate query"]
    B -- "No" --> D{"To-one association needed now?"}
    D -- "Yes" --> E["JOIN FETCH / EntityGraph"]
    D -- "No" --> F{"Single collection of one owner?"}
    F -- "Yes" --> G["JOIN FETCH if size is reasonable"]
    F -- "No" --> H{"Multiple owners and collections?"}
    H -- "Selective / bounded groups" --> I["BATCH"]
    H -- "Most owners in same query" --> J["SUBSELECT"]
    H -- "Multiple collections / paged" --> K["Split queries / DTO"]
    C --> L["Measure SQL, row count, latency"]
    E --> L
    G --> L
    I --> L
    J --> L
    K --> L
```

## 19. Conclusion

Hibernate offers multiple association-fetching strategies because **no single loading method can be optimal for every cardinality and every use case**.

- **SELECT** is simple and supports lazy loading, but can cause N+1 if many associations are accessed individually.
- **JOIN** fetches data in the same query, great for to-one and a single small collection; joining large or multiple collections multiplies rows, complicates pagination, and increases memory.
- **BATCH** groups multiple lazy proxies/collections into `SELECT`s with ID lists, reducing round-trips while keeping lazy loading.
- **SUBSELECT** loads collections of the same role for a previously queried group of owners, useful when most owners in the group need the collection, though it can over-fetch if only a few owners are used.

Separate `FetchType` (loading timing/requirement) from `FetchMode` (how to fetch), and do not confuse `SELECT` batch fetching with JDBC DML batching. For list screens, DTO projections are often efficient; for detail pages, `JOIN FETCH` can fit; for multi-owner pages, batch or subselect is often worth considering.

Final decisions must rest on **actual SQL, returned row counts, cardinality, execution plans, memory, pagination, and the data required by the use case**. Turning `EAGER` or `JOIN` on for every association just to silence an N+1 warning often creates larger problems elsewhere.

### References

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — fetching strategies, lazy/eager associations, join fetching, batch fetching, subselect fetching, entity graphs, and pagination.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — `@Fetch`, `FetchMode`, `@BatchSize`, and release-specific Hibernate APIs.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `FetchType`, entity associations, JPQL fetch joins, and `EntityGraph`.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — query methods, projections, and `@EntityGraph`.

Details such as automatic duplicate entity result elimination, collection fetch pagination, `MultipleBagFetchException`, batch selection, and SQL subselect rendering can vary by Hibernate version and mapping. Verify against your project's exact ORM version, Dialect, and DBMS before relying on a specific behavior.
