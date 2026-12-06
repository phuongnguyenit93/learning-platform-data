# Reducing N+1 Queries with Intentional Fetch Plans in Hibernate

## 1. What Is N+1 and Why Can One Java Loop Trigger Hundreds of Queries?

An admin page needs to display 50 orders along with the customer name and product names for each line item. The repository loads the order list using one query. Then the mapper reads LAZY associations to construct DTOs:

```java
List<PurchaseOrder> orders = orderRepository.findRecentOrders();

return orders.stream()
    .map(order -> new OrderRowDto(
        order.getId(),
        order.getCustomer().getName(),
        order.getLines().stream()
            .map(line -> line.getProduct().getName())
            .toList()
    ))
    .toList();
```

The code looks concise, yet the getters can trigger database queries. If Hibernate has to load each `Customer`, each `OrderLine` collection, and each `Product` individually, the number of SQL statements grows with the number of records.

That is the **N+1 selects** problem:

- One initial query fetches N root entities.
- Then N additional queries (or multiple groups of queries) fetch related data.
- When associations are nested, query count can scale with both parent and child counts, not just N.

Simple example:

```text
SELECT ... FROM purchase_orders;                 -- 1 query

SELECT ... FROM customers WHERE id = ?;          -- query for Order 1
SELECT ... FROM customers WHERE id = ?;          -- query for Order 2
SELECT ... FROM customers WHERE id = ?;          -- query for Order 3
...
SELECT ... FROM customers WHERE id = ?;          -- query for Order N

Total: 1 + N SELECTs
```

N+1 is not a syntax error or transaction failure. The application still returns the right data, but it may have to execute many round trips to the database. Network latency, connection pool contention, database CPU, and record counts make the cost noticeably higher as data grows.

**The solution is designing an intentional fetch plan per use case.** Before querying, identify which attributes and associations the screen/API needs; then choose JOIN FETCH, EntityGraph, DTO projection, batch fetching, subselect fetching, or multiple controlled queries.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Identify N+1 in to-one, to-many, and nested associations.
2. Distinguish LAZY/EAGER fetch types from how Hibernate executes SQL.
3. Design separate fetch plans for list pages, detail pages, and reports.
4. Use HQL/JPQL JOIN FETCH and Spring Data JPA `@EntityGraph`.
5. Use DTO projections when an entity graph is not needed.
6. Use `@BatchSize`, `hibernate.default_batch_fetch_size`, and `FetchMode.SUBSELECT` in the right scenarios.
7. Avoid Cartesian products, `MultipleBagFetchException`, and broken pagination when fetching collections.
8. Use two-phase queries to paginate parents and then load children.
9. Measure query count using Hibernate Statistics and integration tests.
10. Avoid relying on OSIV, global EAGER fetching, or caches to mask N+1.

## 2. Where Does N+1 Commonly Arise?

### 2.1. To-One LAZY: Many Parents, One Association Each

Entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
}
```

Root query:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    )
    .getResultList();
```

When calling only `order.getId()`, Hibernate does not need to load `Customer`. However, when calling `order.getCustomer().getName()`, the proxy may be initialized and require a SELECT to fetch `Customer` state.

If 50 Orders reference 50 distinct Customers, 1 query for Orders plus 50 queries for Customers may appear. If many Orders reference the same Customer, the persistence context may reuse the already-loaded entity, resulting in fewer queries. Even so, you should not rely on data duplication levels for stable performance.

### 2.2. To-Many LAZY: One Collection per Parent

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
```

When accessed:

```java
for (PurchaseOrder order : orders) {
    int lineCount = order.getLines().size();
}
```

Hibernate may run a SELECT for each Order's collection. With 50 orders, that can be 1 root query + 50 collection queries.

Even without iterating every element, operations like `size()`, `iterator()`, `stream()`, or logging the collection can initialize the collection depending on usage and provider.

### 2.3. Nested Associations

Example Order → OrderLine → Product:

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getProduct().getName());
    }
}
```

This can trigger:

- 1 query for Orders.
- N queries for OrderLine collections.
- M queries for the lines' Products, where M is the number of Product proxies that need initialization and are not yet in the persistence context/cache.

With 50 orders and 10 lines each, the SQL count can far exceed 51. That is why you must look at the entire graph consumed by the response, not just the first association.

### 2.4. EAGER Can Also Cause N+1

A common misconception: switching an association to `FetchType.EAGER` eliminates N+1.

EAGER means the provider must supply the association when the entity is retrieved according to mapping semantics. It **does not force Hibernate to use a JOIN in the same SQL statement**. For a root query without a fetch join, Hibernate may load EAGER associations via secondary SELECTs.

Thus EAGER can cause the root query plus N secondary queries, or load more data than the use case needs. EAGER is not a reliable N+1 optimization strategy.

## 3. FetchType LAZY/EAGER and Fetch Plan Are Different Concepts

### 3.1. FetchType Describes Mapping Defaults

Common JPA defaults:

| Association | Default FetchType |
|---|---|
| `@OneToMany` | LAZY |
| `@ManyToMany` | LAZY |
| `@ManyToOne` | EAGER |
| `@OneToOne` | EAGER |

You can declare explicitly:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

For to-one, JPA allows LAZY as a hint; Hibernate supports lazy proxies/bytecode enhancement depending on mapping and specific cases. Check actual behavior for your version and association type, especially for inverse one-to-one.

### 3.2. Fetch Plan Describes the Data a Use Case Needs

For example:

- List page: order ID, number, customer name, line count.
- Detail page: order header, customer, lines, and each line's product.
- Report page: totals by month and status.
- Edit page: managed entity plus specific associations to modify.

A mapping can default to LAZY, while each use case selects its own fetch plan. That way, a page that does not need `Product` descriptions will not pull in the entire `Product` graph just because an association was marked EAGER.

### 3.3. Do Not Switch Every Association to EAGER to “Fix” N+1

Example:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;

@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
```

This can:

- Load excess data in use cases that do not need it.
- Emit many secondary selects.
- Create large, hard-to-control graphs.
- Cause Cartesian products if multiple collections are joined together.
- Cause query counts to change whenever a new association is added.

Usually, you should keep associations LAZY in mappings and fetch only what a use case needs via specific queries or graphs.

### 3.4. Lazy Does Not Mean “Never Load”

LAZY means the association is not loaded immediately when the entity is loaded. When code accesses it inside a persistence context, Hibernate can load it. If the Session has closed, accessing it can throw `LazyInitializationException`. If the Session is still open, repeated access can cause N+1.

Thus, lazy loading is a tool for managing *when* data is loaded; it does not automatically choose the optimal loading strategy for an entire use case.

## 4. First Determine the Data the Response Needs

Suppose the order list API returns:

```java
public record OrderListDto(
    Long id,
    String orderNumber,
    String customerName,
    long lineCount
) {}
```

It only needs:

- Scalar fields from `PurchaseOrder`.
- One scalar from `Customer`.
- An aggregate count of `OrderLine`.

There is no need to load every `OrderLine` entity and count in Java. A DTO projection with JOIN and COUNT is usually a better choice.

Conversely, a detail API returns the list of individual lines:

```java
public record OrderLineDto(
    Long id,
    String productSku,
    String productName,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDetailDto(
    Long id,
    String orderNumber,
    String customerName,
    List<OrderLineDto> lines
) {}
```

It needs child data; you can use one query for the header and one query for lines/product, or a fetch join for a single order if collection size is reasonable.

**Do not pick JOIN FETCH just because you can.** Choose based on the response shape and association cardinality.

## 5. Approach 1 — JOIN FETCH for Associations Needed Immediately

### 5.1. To-One Associations

HQL:

```hql
select o
from PurchaseOrder o
join fetch o.customer
where o.createdAt >= :fromTime
order by o.createdAt desc
```

Repository:

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.createdAt >= :fromTime
    order by o.createdAt desc
    """)
List<PurchaseOrder> findRecentWithCustomer(
    @Param("fromTime") Instant fromTime
);
```

`join fetch o.customer` both joins to retrieve data and instructs Hibernate to initialize the `Customer` association alongside the `Order` results. When the mapper calls `o.getCustomer().getName()`, no separate SELECT per Order is needed.

If the association can be null and you still want to retain Orders without a Customer, use `left join fetch`:

```hql
select o
from PurchaseOrder o
left join fetch o.customer
order by o.id
```

### 5.2. Distinguish JOIN and JOIN FETCH

```hql
select o
from PurchaseOrder o
join o.customer c
where c.active = true
```

The query above JOINs `Customer` to filter `Order`, but does not necessarily initialize `o.customer` in the entity result. If subsequent code reads `o.getCustomer().getName()`, Hibernate may still load the association separately.

Whereas:

```hql
select o
from PurchaseOrder o
join fetch o.customer
where o.customer.active = true
```

expresses the intent to fetch the association. Join aliases can be used depending on HQL/JPQL syntax, though portable JPQL restricts aliases on fetch joins; the simple example here avoids depending on non-portable alias syntax.

### 5.3. To-Many Collections

For a detail page of **a single order** with a moderate number of lines:

```hql
select o
from PurchaseOrder o
left join fetch o.lines
where o.id = :id
```

This can load the Order and its OrderLines in one SQL statement. If each line also needs its `Product`:

```hql
select o
from PurchaseOrder o
left join fetch o.lines l
left join fetch l.product
where o.id = :id
```

This is HQL syntax supported by Hibernate for nested fetch joins. If JPQL portability across providers is required, check the JPA grammar and consider separate queries.

### 5.4. Duplicate Root Entity Rows

JOINing a collection causes an Order to appear across multiple SQL rows: one combined row per line. When materializing entity results, Hibernate 6 automatically deduplicates root entities in certain fetch-join entity queries; the SQL result set still contains multiple rows and data transfer costs still exist.

Do not confuse “the Java list has only one Order” with “the database returned only one row”. Inspect row counts, bytes, and the execution plan.

### 5.5. Do Not Fetch Multiple Large Collections in One JOIN

If an Order has:

- `lines`: 10 rows.
- `payments`: 3 rows.
- `shipments`: 4 rows.

JOINing all three collections can produce a Cartesian product of up to 10 × 3 × 4 = 120 rows for a single Order, even before other relationships are considered. Root and collection data are repeated across many rows, increasing memory, network traffic, and hydration CPU.

If multiple collections have bag semantics (e.g., `List`s without an appropriate index/order column), Hibernate may throw `MultipleBagFetchException` when attempting to fetch multiple bags simultaneously.

**Do not convert List to Set merely to avoid the exception.** A Set can still produce a Cartesian product and alters domain ordering/duplicate semantics. Use multiple controlled queries, batch fetching, or DTO projections.

## 6. Approach 2 — @EntityGraph in JPA and Spring Data

EntityGraph lets you specify associations to fetch for a single load operation without changing `FetchType` globally.

### 6.1. @EntityGraph Annotation on Spring Data Repositories

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    Optional<PurchaseOrder> findWithCustomerById(Long id);
}
```

When the method is called, Spring Data JPA instructs the provider to load the graph including `Customer`. Hibernate decides how to execute it based on mapping/query/dialect; it may use a JOIN or secondary selects depending on graph and query shape.

### 6.2. Nested Paths

For an Order detail needing `Customer`, `Lines`, and each `Line`'s `Product`:

```java
@EntityGraph(attributePaths = {
    "customer",
    "lines",
    "lines.product"
})
Optional<PurchaseOrder> findDetailById(Long id);
```

This is a readable way to declare a graph for a use case. However, a large graph can produce wide SQL and many rows. EntityGraph **does not guarantee exactly one SELECT** and is not free.

### 6.3. NamedEntityGraph

Graphs can be defined on the entity:

```java
@Entity
@NamedEntityGraph(
    name = "PurchaseOrder.detail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "lines-with-product"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "lines-with-product",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
public class PurchaseOrder {
    // ...
}
```

Repository using the named graph:

```java
@EntityGraph(
    value = "PurchaseOrder.detail",
    type = EntityGraph.EntityGraphType.FETCH
)
Optional<PurchaseOrder> findById(Long id);
```

Actual method names must avoid colliding with inherited `JpaRepository` methods; for example, you can name it `findDetailById`. This illustrates the graph definition; adjust the method to match your repository.

### 6.4. FETCH Graph and LOAD Graph

JPA defines two types:

- **FETCH graph:** attributes specified in the graph are treated as eager for that operation; unspecified attributes are treated as lazy per graph semantics.
- **LOAD graph:** specified attributes are eager; unspecified attributes keep their default fetch behavior from the mapping.

Hibernate may choose different SQL execution strategies. Do not infer that a FETCH graph always uses JOINs, or that a LOAD graph always uses SELECTs. Read the SQL and measure.

### 6.5. When to Use EntityGraph?

- A repository method has a relatively stable fetch shape.
- You want to reuse a named graph.
- You want to keep query methods simple.
- You want to avoid global EAGER mapping changes.

For complex aggregations/reporting, DTO queries or separate queries can be clearer and more efficient.

## 7. Approach 3 — DTO Projection: Fetch Only the Columns Needed

If the use case only reads data and does not mutate entities, DTO projections can avoid hydrating an entire graph.

### 7.1. Constructor Expressions in JPQL

DTO:

```java
public record OrderListDto(
    Long id,
    String orderNumber,
    String customerName,
    long lineCount
) {}
```

Repository:

```java
@Query("""
    select new com.example.orders.api.OrderListDto(
        o.id,
        o.orderNumber,
        c.name,
        count(l.id)
    )
    from PurchaseOrder o
    join o.customer c
    left join o.lines l
    where o.createdAt >= :fromTime
    group by o.id, o.orderNumber, c.name
    order by o.createdAt desc, o.id desc
    """)
List<OrderListDto> findOrderSummaries(
    @Param("fromTime") Instant fromTime
);
```

Hibernate only needs to select the fields and aggregate needed for the DTO. It does not need to build the `PurchaseOrder → Customer → OrderLine` entity graph.

### 7.2. Page<DTO> Needs an Accurate Count Query

With pagination:

```java
@Query(
    value = """
        select new com.example.orders.api.OrderListDto(
            o.id,
            o.orderNumber,
            c.name,
            count(l.id)
        )
        from PurchaseOrder o
        join o.customer c
        left join o.lines l
        where o.createdAt >= :fromTime
        group by o.id, o.orderNumber, c.name
        """,
    countQuery = """
        select count(o.id)
        from PurchaseOrder o
        where o.createdAt >= :fromTime
        """
)
Page<OrderListDto> findSummaryPage(
    @Param("fromTime") Instant fromTime,
    Pageable pageable
);
```

The count query here fits assuming `Customer` is mandatory and there are no filters on children. If filters on lines or `HAVING` are added, the count query must count the matching root groups accurately. Do not copy a simple count query to a query with different semantics.

### 7.3. DTO Projections Do Not Automatically Build Nested Collections

A constructor expression typically produces one DTO per SQL row. It does not automatically collect multiple `OrderLine` rows into a nested `List<OrderLineDto>` inside `OrderDetailDto`.

For nested DTOs, you can:

1. Fetch header DTOs/IDs in one query.
2. Fetch all line DTOs for that set of IDs in one query.
3. Group lines by order ID in Java.
4. Compose parent DTOs in the original fetched order.

This is usually a simple plan that avoids N+1 and does not hydrate an entity graph.

### 7.4. Spring Data Interface Projections

```java
public interface OrderSummaryView {
    Long getId();
    String getOrderNumber();
    String getCustomerName();
}
```

Query:

```java
@Query("""
    select o.id as id,
           o.orderNumber as orderNumber,
           c.name as customerName
    from PurchaseOrder o
    join o.customer c
    where o.id = :id
    """)
Optional<OrderSummaryView> findSummary(@Param("id") Long id);
```

Interface projections are convenient for scalar fields and explicit aliases. Nested projections or open projections using SpEL can pull in extra associations; check actual SQL and avoid assuming every projection selects only a few columns.

### 7.5. Projections Suit Read Models, Not Write Models

A DTO projection is not a managed entity. Modifying a field on a DTO does not update the database. For update use cases, usually load the managed entity, validate/mutate inside a transaction, and then build the DTO response with the required fetch plan.

## 8. Approach 4 — Batch Fetching: Grouping Multiple Lazy Loads into One Query

JOIN FETCH is not always suitable, especially when multiple root entities have collections. Hibernate supports batch fetching so that when one lazy proxy/collection is initialized, the provider can load **a group** of keys instead of a single key.

### 8.1. SessionFactory-Wide Default Configuration

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

When multiple lazy associations of the same type are accessed within a persistence context, Hibernate can group keys into SELECT statements using `IN (...)`. The value 32 is only an example; benchmark according to your database, row counts, and workload.

### 8.2. @BatchSize on an Entity

```java
import org.hibernate.annotations.BatchSize;

@Entity
@BatchSize(size = 32)
public class Customer {
    @Id
    private Long id;
    // ...
}
```

When several `Customer` proxies are awaiting initialization in the Session, Hibernate can load multiple Customers in the same batch.

### 8.3. @BatchSize on a Collection

```java
@OneToMany(mappedBy = "order")
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
```

When initializing one collection, Hibernate can load the collection for a batch of owner IDs, reducing query count compared to loading one collection at a time.

### 8.4. Example of Query Count Reduction

Without batching:

```text
1 query: SELECT orders
50 queries: SELECT customer WHERE id = ?
Total about 51 queries
```

Batch size 16:

```text
1 query: SELECT orders
4 queries: SELECT customer WHERE id IN (...)
Total about 5 queries
```

Exact numbers depend on keys already in the persistence context, caches, dialect, batch queue, and access pattern. Batch fetching reduces N+1 from linear per entity down to groups, though it does not turn every use case into a single SELECT.

### 8.5. When Is Batch Fetching Suitable?

- A list of parents has been loaded and code needs to access multiple to-one proxies.
- Multiple collections of the same role need to be loaded in groups.
- Collection JOINs cause row explosion or do not fit the query shape.
- You prefer not to write a custom query per use case while still accepting lazy access inside a transaction.

### 8.6. Batch Size Limits

Too large a batch can cause:

- SQL with many bind parameters.
- Exceeding database/dialect bind variable limits.
- Poor query plans or large packets.
- Memory pressure from loading too many entities/collections at once.
- Over-fetching if code accesses only a few associations.

Choose batch size via benchmarks; 16, 32, or 64 are merely common starting points, not universal optimal values.

## 9. Approach 5 — SUBSELECT Fetching for Collections

Hibernate provides the `SUBSELECT` fetch mode, useful when a query loads a set of parent entities and subsequently needs the same-role collection for many parents.

Example:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    @Fetch(FetchMode.SUBSELECT)
    private List<OrderLine> lines = new ArrayList<>();
}
```

When the collection of one parent in the result set is initialized, Hibernate can use a subselect based on the query that loaded the owners to load the collection for many owners in that set.

### 9.1. Conceptual SQL Model

Root query:

```sql
SELECT o.id, o.order_number
FROM purchase_orders o
WHERE o.status = ?;
```

When lines are needed, instead of N SELECTs per order, Hibernate can issue a collection query whose owner IDs come from the root query:

```sql
SELECT l.id, l.order_id, l.product_id, l.quantity
FROM order_lines l
WHERE l.order_id IN (
    SELECT o.id
    FROM purchase_orders o
    WHERE o.status = ?
);
```

Actual SQL depends on Hibernate version, dialect, and query shape; the example above illustrates the concept.

### 9.2. When to Use SUBSELECT?

- A use case loads a set of parents from the same query.
- The same-role collection is typically needed for many parents.
- You want to reduce SELECT count without joining the collection in the root query.
- The parent set has a controlled size.

### 9.3. Limitations

- It may load collections for all parents in the initial query set even when only a subset is needed.
- If the root query returns very many parents, the subselect collection can be huge.
- Not suitable for every pagination pattern or every query.
- Can cause over-fetching when collections are large or only a few parents are accessed.
- Does not replace DTO projections for reports needing only aggregates.

Compare `@BatchSize` and `FetchMode.SUBSELECT` using real workloads, not just SQL statement counts.

## 10. Fetch Profiles and Contextual Fetch Plans

Hibernate supports fetch profiles to define which associations are fetched in a profile, then enable that profile on a Session.

Illustrative example:

```java
@Entity
@FetchProfile(
    name = "order.withCustomer",
    fetchOverrides = {
        @FetchProfile.FetchOverride(
            entity = PurchaseOrder.class,
            association = "customer",
            mode = FetchMode.JOIN
        )
    }
)
public class PurchaseOrder {
    // ...
}
```

Enabling in a Session:

```java
Session session = entityManager.unwrap(Session.class);
session.enableFetchProfile("order.withCustomer");

PurchaseOrder order = session.find(PurchaseOrder.class, orderId);
```

Fetch profiles are Hibernate-specific. Verify the annotation/API and semantics for your Hibernate version. For simple Spring Data repositories, `@EntityGraph` or query-specific JOIN FETCH is usually more visible; fetch profiles are useful when you have a reusable fetch policy across appropriate Session operations.

**Do not enable a profile globally** and forget that other queries are also affected. Scope profiles to the use case and inspect generated SQL.

## 11. Fetch Plans by Use Case

### 11.1. Flat List Page

Response needs order ID, number, customer name, and line count.

**Prefer:** DTO projection + JOIN/COUNT/GROUP BY.

Reason: no entity graph or collection is needed. The database performs the aggregation, and the application receives the exact shape.

### 11.2. Single Order Detail Page

Response needs order header, customer, and 5–20 lines with Product.

**Options:** one query for header + Customer, one query for lines + Product; or a controlled JOIN FETCH if line count is small and there are no other collections.

Reason: avoids N+1 while keeping result set size under control.

### 11.3. Paginated List of Many Orders, Each with Lines

**Prefer:** paginate root IDs first, then load headers and children for that set of IDs. Batch fetching can be an alternative when appropriate.

Avoid JOIN FETCH on a collection together with `Pageable` on the root query because SQL rows get multiplied by child counts.

### 11.4. Summary Reports

**Prefer:** DTO projections with COUNT/SUM/AVG/GROUP BY or an appropriate read model/materialized view. Do not load thousands of entities and iterate collections in Java to sum values when the database can do it more efficiently.

### 11.5. Update Use Cases

Load the managed entity along with only the associations actually needed to validate/mutate. Do not fetch the entire graph just to change a scalar field. When building the response, fetch only additional needed data or use a projection after the write if needed.

## 12. JOIN FETCH on Collections and Pagination: Why Is It Dangerous?

Suppose there are 20 orders with 10 lines each. The SQL join returns about 200 rows. When the database applies `LIMIT 20`, it limits **rows after the JOIN**, not 20 `Order` objects.

The result may contain only the first few orders with incomplete collections. Hibernate may have to drop the SQL limit and paginate in memory to preserve semantics, causing the entire result set to be loaded before slicing the page.

### 12.1. Fail-Fast Configuration/Warning

In Hibernate 6, you can enable:

```properties
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
```

This setting helps fail when pagination over a collection fetch is detected in cases Hibernate supports detecting, instead of silently performing in-memory pagination.

### 12.2. Two-Phase: Page Parent IDs Then Load Related Data

Phase 1 fetches IDs in a stable order:

```java
@Query("""
    select o.id
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<Long> findPageIds(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

Phase 2 fetches headers with Customer:

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.id in :ids
    """)
List<PurchaseOrder> findHeadersWithCustomer(
    @Param("ids") Collection<Long> ids
);
```

Phase 3 fetches lines with Product:

```java
@Query("""
    select l
    from OrderLine l
    join fetch l.product
    where l.order.id in :ids
    order by l.order.id, l.id
    """)
List<OrderLine> findLinesWithProduct(
    @Param("ids") Collection<Long> ids
);
```

The service groups child DTOs by order ID and builds the response following the ID order from phase 1.

### 12.3. Why Must Order Be Restored?

SQL `WHERE id IN (...)` does not guarantee returning records in the order of the bound ID list. Keep the paginated ID list and map results in that order so page output remains stable.

### 12.4. Handling Empty Pages

If `ids` is empty, return an empty page immediately; do not invoke an `IN :ids` query with an empty collection and rely on provider/dialect handling.

### 12.5. Overly Large ID Lists

With normal page sizes, the ID set is small. If you ever need to load tens of thousands of IDs, split into chunks respecting database bind parameter limits or use a temporary table/array parameter/DB-specific technique.

### 12.6. Count Query and Consistency

Paged IDs usually involve a data query and a count query. If the query has complex filters, the count query must count root entities accurately. Phase 1/2/3 queries run within a transaction, though snapshot consistency depends on isolation level/database. If strong snapshot consistency is required, define the appropriate isolation.

## 13. Cartesian Products and MultipleBagFetchException

### 13.1. Cartesian Product from Multiple Collections

An Order has:

- 8 OrderLines.
- 3 Payments.
- 2 Shipments.

If you JOIN FETCH all three collections, the row count can be 8 × 3 × 2 = 48 rows for a single order. Across many orders, the result set grows very quickly.

### 13.2. MultipleBagFetchException

Hibernate may refuse to simultaneously fetch multiple bag collections and throw `MultipleBagFetchException`. A bag is typically a `List` without an index column/positional semantics distinguishing elements.

Common example:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@OneToMany(mappedBy = "order")
private List<Payment> payments;
```

If you fetch-join both bag collections in one query, Hibernate may not be able to safely distinguish duplicates.

### 13.3. Do Not Mechanically Change List to Set as a Fix

`Set` alters collection semantics:

- No longer preserves list ordering as `List` does.
- Depends on `equals`/`hashCode`.
- Disallows duplicates by equality.
- SQL can still generate a Cartesian product.
- Does not reduce row counts caused by combined JOINs.

Use `Set` only when the domain genuinely requires set semantics. The usual query fix is splitting collections into controlled queries or using DTO/read models.

### 13.4. Multiple Queries Can Be Faster Than One Large Query

Example:

1. Query Order + Customer.
2. Query OrderLine + Product for the order IDs.
3. Query Payments for the same IDs.

The statement count is fixed per page, and result sets do not cross-multiply across three collections. This is often a better trade-off than a giant JOIN.

## 14. Filtering a Collection and the Risk of Incomplete Collections

A fetch join that both fetches and filters a child can cause the association to be initialized with only a subset of data:

```hql
select o
from PurchaseOrder o
join fetch o.lines l
where l.status = :status
```

If `o.lines` is marked initialized with only lines matching the predicate, subsequent code may mistake it for **all lines of the order**.

For an aggregate entity, this is a correctness hazard. If a filtered list of lines is needed, return a dedicated DTO or query the child repository independently; do not attach a partial collection to the entity graph as if it were complete.

You can use a root query with `EXISTS` to filter Orders without fetching a partial collection:

```hql
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.status = :status
)
```

Then fetch the full collection separately if the use case truly needs it.

## 15. Batch Fetching and SUBSELECT vs. JOIN FETCH

| Criterion | JOIN FETCH | @BatchSize | SUBSELECT | DTO Projection |
|---|---|---|---|---|
| Loading mechanism | JOIN in a specific query | Multiple IDs in one batch | Loads collection for owner set via subselect | SELECT exact scalar/aggregate fields |
| Fit for to-one | Very good | Good when many proxies | Not the primary choice | Very good for read models |
| Fit for to-many | One small/controlled collection | Multiple collections needing grouped init | One collection role of an owner set | Nested DTOs across queries |
| Parent pagination | To-many fetch is dangerous | Can fit well | Measure per query shape | Great fit for DTO pages |
| Excess data | Can have many duplicate rows | May load unused proxies | May load all collections in set | Usually minimal |
| N+1 | Avoided if right association fetched | Reduces SELECT groups | Reduces collection SELECTs | Avoided via proper query design |
| Complexity | Query-specific, visible | Mapping/provider config | Hibernate-specific | DTO/query/count must align |

No single technique wins in every case. Choose based on cardinality, number of associations, pagination, and response shape.

## 16. @Transactional and Open Session in View Do Not Fix N+1

### 16.1. Transactions Keep the Persistence Context Active

A service:

```java
@Transactional(readOnly = true)
public List<OrderDto> listOrders() {
    List<PurchaseOrder> orders = repository.findAll();

    return orders.stream()
        .map(order -> new OrderDto(
            order.getId(),
            order.getCustomer().getName()
        ))
        .toList();
}
```

Lazy associations can be loaded within the transaction. Yet without a fetch plan, each Customer may still require a separate SELECT. `@Transactional` manages lifecycle/transaction boundaries; it does not automatically reduce query count.

### 16.2. OSIV Can Hide LazyInitializationException

Spring Boot may keep the EntityManager open across the web request. When the controller or JSON serializer touches a lazy association after the service transaction ends, SQL still runs.

This can mask lifecycle bugs while causing queries outside the intended repository/service boundary, making N+1 harder to spot. Consider:

```properties
spring.jpa.open-in-view=false
```

after migrating endpoints to return complete DTOs and testing with OSIV disabled.

### 16.3. Complete DTOs Before Leaving the Service Boundary

Controllers should receive DTOs:

```java
@GetMapping("/{id}")
public OrderDetailDto detail(@PathVariable Long id) {
    return queryService.getDetail(id);
}
```

Do not return entities for the serializer to traverse associations. Whether OSIV is on or off, plain DTO responses keep query boundaries clear.

## 17. L1/L2 Cache Does Not Replace a Fetch Plan

### 17.1. First-Level Cache

The persistence context ensures the same entity identity within a Session is managed consistently. If many Orders reference the same Customer, the first access may load the Customer, and subsequent accesses reuse the L1 object without extra SELECTs.

This can make N+1 less obvious in tests if fixtures reuse many references. Also test cases where each parent references a distinct target.

### 17.2. Second-Level Cache

L2 cache can reduce SELECTs for cached entities/collections, but:

- Caches can be cold, expired, or evicted.
- Many cache misses still emit many queries.
- Caches do not eliminate JOIN row explosion.
- Query result caching has its own semantics.
- Cache hits are not a guarantee across all nodes.

Do not design fetch plans relying solely on a warm cache.

### 17.3. Measure Both Cold Cache and Warm Cache

Integration/performance tests should include scenarios with a fresh context and cleared cache or L2 disabled in fixture tests, to expose the true query count. Warm-cache behavior can then be measured separately as its own workload.

## 18. Special Considerations for @OneToOne

`@OneToOne` can be harder to keep lazy than to-many/to-one proxies in some mappings, especially on the inverse side that lacks the FK in the current entity's table. Hibernate may need to know whether a target exists before deciding to create a proxy.

Options:

- Inspect actual SQL with your mapping/version.
- Consider bytecode enhancement if the application already supports it and has a good reason.
- Use EntityGraph or JOIN FETCH for use cases needing the target.
- Design a DTO projection if only a few fields are needed.

Do not assume writing `fetch = LAZY` on every `@OneToOne` always defers every SELECT across all providers/versions.

## 19. Query-Specific Fetch Plans Instead of Global Mapping

An entity can be used by many use cases:

```text
PurchaseOrder
  ├── Order list: id, number, customer name, line count
  ├── Order detail: customer, lines, product
  ├── Finance report: totals grouped by month
  └── Update status: status + version
```

A single global EAGER mapping cannot optimize all four use cases. Separate query methods or read services:

```java
Page<OrderListDto> findOrderList(...);

Optional<PurchaseOrder> findDetailWithCustomer(...);

List<OrderLine> findLinesWithProduct(...);

List<MonthlyOrderTotalDto> findMonthlyTotals(...);
```

Method names clearly express the fetch shape, helping reviewers see which screen a query was designed for.

## 20. Complete Example: N+1-Free Order Detail Using Two Queries

Simplified entities:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY)
    private Product product;

    private int quantity;
    private BigDecimal unitPrice;
}
```

Repositories:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        join fetch o.customer
        where o.id = :id
        """)
    Optional<PurchaseOrder> findDetailHeader(@Param("id") Long id);
}

public interface OrderLineRepository
        extends JpaRepository<OrderLine, Long> {

    @Query("""
        select l
        from OrderLine l
        join fetch l.product
        where l.order.id = :orderId
        order by l.id
        """)
    List<OrderLine> findDetailLines(@Param("orderId") Long orderId);
}
```

DTOs:

```java
public record OrderLineDto(
    Long id,
    String sku,
    String productName,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDetailDto(
    Long id,
    String orderNumber,
    String customerName,
    List<OrderLineDto> lines
) {}
```

Service:

```java
@Service
public class OrderQueryService {
    private final PurchaseOrderRepository orders;
    private final OrderLineRepository lines;

    public OrderQueryService(
            PurchaseOrderRepository orders,
            OrderLineRepository lines) {
        this.orders = orders;
        this.lines = lines;
    }

    @Transactional(readOnly = true)
    public OrderDetailDto getDetail(Long orderId) {
        PurchaseOrder order = orders.findDetailHeader(orderId)
            .orElseThrow(() -> new EntityNotFoundException(
                "Order not found"
            ));

        List<OrderLineDto> lineDtos =
            lines.findDetailLines(orderId).stream()
                .map(line -> new OrderLineDto(
                    line.getId(),
                    line.getProduct().getSku(),
                    line.getProduct().getName(),
                    line.getQuantity(),
                    line.getUnitPrice()
                ))
                .toList();

        return new OrderDetailDto(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getName(),
            lineDtos
        );
    }
}
```

In this simple mapping and use case, two main queries suffice to fetch header/customer and all lines/product without growing SELECT count with line count. The mapper runs inside the transaction without causing N+1 because associations were intentionally fetched.

If this query is needed for many orders at once, use page IDs + bulk lines instead of calling `getDetail` N times in a loop.

## 21. Example: Paginating Parents Then Loading Children

DTO:

```java
public record OrderListItemDto(
    Long id,
    String orderNumber,
    String customerName,
    List<OrderLineDto> lines
) {}
```

Phase 1:

```java
@Query("""
    select o.id
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<Long> findIds(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

Phase 2:

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.id in :ids
    """)
List<PurchaseOrder> findHeaders(@Param("ids") Collection<Long> ids);
```

Phase 3:

```java
@Query("""
    select l
    from OrderLine l
    join fetch l.product
    where l.order.id in :ids
    order by l.order.id, l.id
    """)
List<OrderLine> findLines(@Param("ids") Collection<Long> ids);
```

Service grouping:

```java
@Transactional(readOnly = true)
public Page<OrderListItemDto> listWithLines(
        OrderStatus status, Pageable pageable) {

    Page<Long> idPage = orders.findIds(status, pageable);
    List<Long> ids = idPage.getContent();

    if (ids.isEmpty()) {
        return new PageImpl<>(
            List.of(), pageable, idPage.getTotalElements()
        );
    }

    Map<Long, PurchaseOrder> headerById =
        orders.findHeaders(ids).stream()
            .collect(Collectors.toMap(
                PurchaseOrder::getId,
                Function.identity()
            ));

    Map<Long, List<OrderLineDto>> linesByOrder =
        lines.findLines(ids).stream()
            .collect(Collectors.groupingBy(
                line -> line.getOrder().getId(),
                LinkedHashMap::new,
                Collectors.mapping(
                    line -> new OrderLineDto(
                        line.getId(),
                        line.getProduct().getSku(),
                        line.getProduct().getName(),
                        line.getQuantity(),
                        line.getUnitPrice()
                    ),
                    Collectors.toList()
                )
            ));

    List<OrderListItemDto> content = ids.stream()
        .map(id -> {
            PurchaseOrder order = headerById.get(id);
            return new OrderListItemDto(
                id,
                order.getOrderNumber(),
                order.getCustomer().getName(),
                linesByOrder.getOrDefault(id, List.of())
            );
        })
        .toList();

    return new PageImpl<>(
        content, pageable, idPage.getTotalElements()
    );
}
```

Required imports include `Map`, `List`, `Collection`, `Collectors`, `Function`, `LinkedHashMap`, and `PageImpl`. The example assumes every ID in the page still exists across queries; if concurrent deletes can happen and strict consistency is required, determine isolation/snapshot behavior and handle missing headers.

This executes a fixed number of queries per page instead of a collection fetch-join query that risks broken pagination or per-parent N+1.

## 22. Inspecting SQL and Detecting N+1

### 22.1. SQL Logging

In development/test environments:

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
```

SQL logs reveal query shapes and statement counts. Only enable bind-value TRACE when there is a specific reason and with synthetic data; real values are not needed to detect N+1.

### 22.2. Hibernate Statistics

Enable:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Capture statistics:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.setStatisticsEnabled(true);
statistics.clear();

OrderDetailDto dto = queryService.getDetail(orderId);

long statements = statistics.getPrepareStatementCount();
long entityLoads = statistics.getEntityLoadCount();
long queryExecutions = statistics.getQueryExecutionCount();
```

Metrics measure different aspects:

- Prepared statement count: number of prepared statements recorded.
- Entity load count: number of entities loaded.
- Query execution count: number of query executions recorded by Hibernate.

Do not equate these directly with network round trips under every driver/batch/cache configuration. SessionFactory-level statistics can suffer interference if tests run in parallel.

### 22.3. Measure on a Cold Persistence Context

Before measuring:

- Seed data in a separate transaction and commit.
- Use a fresh EntityManager/Session.
- Clear Statistics right before the use case.
- Avoid test methods having an outer transaction keeping a warm persistence context.
- If L2 cache is enabled, consider testing separately with cache disabled/cold and with warm cache.
- Use fixtures with many distinct target entities so L1 reuse does not hide N+1.

### 22.4. Query Count Is Not the Only Metric

A JOIN FETCH can reduce statements from 51 down to 1 while returning 20,000 duplicated rows. Therefore monitor:

- SQL statement count.
- Rows returned.
- Bytes transferred.
- Execution plan and DB time.
- Hibernate hydration/CPU.
- Memory allocation.
- Request latency p95/p99.
- Connection pool wait time.

The goal is reducing total system cost, not achieving “one query” at any price.

## 23. Integration Tests Proving the Fetch Plan

Spring Boot test example:

```java
@SpringBootTest(properties = {
    "spring.jpa.open-in-view=false",
    "spring.jpa.properties.hibernate.generate_statistics=true"
})
class OrderQueryServiceIT {

    @Autowired
    private OrderQueryService queryService;

    @Autowired
    private EntityManagerFactory emf;

    @Test
    void detailQueryCountDoesNotGrowWithLineCount() {
        Long orderId = seedOrderInCommittedTransaction(50);

        SessionFactory sf = emf.unwrap(SessionFactory.class);
        Statistics stats = sf.getStatistics();
        stats.clear();

        OrderDetailDto dto = queryService.getDetail(orderId);

        assertThat(dto.lines()).hasSize(50);
        assertThat(stats.getPrepareStatementCount())
            .isLessThanOrEqualTo(3);
    }
}
```

`seedOrderInCommittedTransaction` is a test-implemented helper. The threshold of 3 is an illustrative target for two main queries plus possible overhead, not a guarantee across all configurations.

### 23.1. Test Different Cardinalities

Run the same use case with:

- An Order with 1 line.
- An Order with 50 lines.
- An Order with 500 lines.

If prepared statements grow from 2 to 51 and 501, N+1 is present. If statements remain nearly constant while rows/latency grow, that reflects real data cost rather than N+1.

### 23.2. Test Paginated Lists with Children

Create 20 orders with varying numbers of lines; invoke the page endpoint. Verify:

- Exactly 20 parent IDs on the page.
- Order matches the sort key.
- Every parent has all its lines.
- No duplicate parent DTOs.
- Count query is accurate.
- Query count does not grow with parent/child count.
- No in-memory pagination over collection fetch occurs.

### 23.3. Do Not Only Mock Repositories

Unit testing mappers with plain Java entities cannot reproduce lazy proxies and SQL. Integration tests with Hibernate and a compatible database are required to prove the fetch plan.

## 24. Common Anti-Patterns

### 24.1. Making Every Relationship EAGER

Increases data loaded in use cases that do not need it and does not guarantee JOINs. Use LAZY as a sensible default and specify fetch plans per query.

### 24.2. One Giant JOIN FETCH

Multiple collections cross-multiply rows and can trigger `MultipleBagFetchException`. Split into a few controlled queries.

### 24.3. Collection JOIN FETCH with Pageable

Limiting SQL rows is not equivalent to limiting parent entities. Page root IDs first, then load children for that ID set.

### 24.4. Mapper Touching Lazy Associations in the Controller

Can cause `LazyInitializationException` when OSIV is off or N+1 when OSIV is on. Materialize DTOs inside the read service or use projections.

### 24.5. Treating @Transactional as a Cure for N+1

Transactions keep the Session open but do not change the fetch plan. Measure statement counts and design the loading strategy.

### 24.6. Relying on L2 Cache

Cache misses/evictions/cold starts can cause N+1 to reappear. The fetch plan must perform well even without cache assistance.

### 24.7. Fetching a Partial Collection and Treating It as Complete

Filtering a child inside a fetch join can produce an initialized collection containing only a subset. Use a separate DTO query for filtered lists.

### 24.8. Switching List to Set to Avoid MultipleBagFetchException

Alters domain semantics while the Cartesian product remains. Split queries per collection.

### 24.9. Overly Large @BatchSize

SQL `IN` can become too wide, over-fetch data, and increase memory. Benchmark batch sizes against the database and workload.

### 24.10. Not Re-Measuring Query Count When Adding New Associations

A single new DTO field like `customer.address.city` can trigger an extra chain of lazy loads. Every response shape change requires reviewing the fetch plan and query budget.

## 25. Checklist for Designing Use-Case Fetch Plans

Before implementing a read endpoint, answer:

1. What is the root entity? How many records at most?
2. Which scalar fields does the DTO need?
3. Which associations are to-one, and which are to-many?
4. Are there nested associations?
5. Is a managed entity needed to mutate, or only a read DTO?
6. Can a constructor/interface projection be used?
7. If using entities, which query fetches to-one?
8. Which collections will be loaded via JOIN, batch, or subselect?
9. Is there pagination on the root?
10. Is there a risk of Cartesian products or multiple bags?
11. Does collection filtering make the entity graph partial?
12. Does the mapper run inside the transaction?
13. Is OSIV enabled? Does the endpoint work with OSIV off?
14. Does L2 cache skew query count tests?
15. What is the query budget for 1/10/100 parents?
16. Is snapshot consistency needed across multiple queries?
17. Are authorization/tenant filters included in all queries?
18. Have query plans/indexes been measured on a production-like database?

This checklist is a design tool; it does not replace integration/performance tests.

## 26. Quick Strategy Selection Table

| Need | First Option to Consider | Reason |
|---|---|---|
| One Order + Customer | JOIN FETCH to-one or EntityGraph | Compact data, avoids secondary SELECTs |
| One Order + one small collection | JOIN FETCH collection | Single detail entity, no parent pagination |
| Page of Orders + customer name | DTO projection | Fetches only required fields |
| Page of Orders + line counts | Aggregate DTO projection | COUNT in DB, avoids loading collections |
| Page of Orders + all lines | Page IDs then bulk query lines | Avoids pagination over collection fetch |
| Many to-one proxies in a Session | `@BatchSize`/default batch fetch size | Groups keys in batches |
| Multiple collections of same role for parent set | SUBSELECT or batch fetching | Reduces collection N+1 |
| Multiple large collections | Separate queries/DTO projections | Avoids Cartesian products |
| Large summary reports | SQL/JPQL aggregate projection or read model | Avoids hydrating entity graphs |
| Dynamic read graph | Intentional Criteria/EntityGraph/fetch plan | Adapts per use case |
| Use case needing a reusable graph | NamedEntityGraph/fetch profile | Controlled reuse |

## 27. Common Symptoms and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| 1 orders query + N customer queries | Lazy to-one accessed per parent | JOIN FETCH, EntityGraph, DTO projection, or batch |
| 1 orders query + N collection queries | Lazy to-many initialized per owner | BatchSize, SUBSELECT, or bulk child query |
| EAGER still emits many SELECTs | EAGER does not require JOIN | Query-specific fetch plan |
| JOIN FETCH one collection is fast yet response is slow | Row duplication/overly large collection | Measure rows/bytes, split queries |
| `MultipleBagFetchException` | Fetching multiple bag collections | Do not fetch multiple bags in one query |
| Page has few parents or memory-pagination warning | Collection fetch combined with Pageable | Page IDs first |
| DTO mapper emits SQL | Mapper accesses lazy getter | Fetch beforehand, map inside boundary |
| Fast only when L2 is warm | Fetch plan relies on cache | Test cold cache, fix N+1 |
| `@EntityGraph` does not reduce SELECTs as expected | Provider chooses secondary fetch or wrong path | Read SQL and check nested paths |
| BatchSize has no effect | No pending same-role proxies/collections or context closed | Check access pattern/Session and generated SQL |
| SUBSELECT loads too many rows | Root parent set is large | BatchSize/chunking or DTO query |
| Collection missing elements | Fetch join filtered child | Separate child DTO query |
| Wrong count query | Data query groups/filters differently from count query | Write count query matching root semantics |
| Tests miss N+1 | Fixture reuses entities/L2 cache/outer transaction | Cold context, unique targets, statistics |
| Low query count but high latency | Overly wide join or poor DB plan | Measure rows, plan, DB time, and memory |
| N+1 in JSON serialization | Entity returned outside service, OSIV open | Materialize DTO, OSIV off |
| `LazyInitializationException` | Mapper outside Session | Define read boundary and fetch plan |
| Two-phase read misses consistent snapshot | Insufficient isolation for requirement | Define consistency and transaction isolation |

## 28. Practice Exercises

**Exercise 1 — Reproduce to-one N+1.** Create 30 Orders referencing 30 distinct Customers. Load Orders and read `Customer.name`. Use SQL logs or Statistics to count statements.

**Exercise 2 — Fix with JOIN FETCH.** Add a query fetch-joining Customer. Compare statement counts and response data.

**Exercise 3 — Reproduce collection N+1.** Load 30 Orders then call `getLines().size()` for each Order. Observe SQL.

**Exercise 4 — Fix with @BatchSize.** Test batch sizes 8, 16, and 32. Compare statement counts, SQL parameter counts, and duration.

**Exercise 5 — SUBSELECT.** Put `@Fetch(FetchMode.SUBSELECT)` on the collection; load a set of parents and initialize the collection of a few parents. Observe the scope of collections loaded.

**Exercise 6 — EntityGraph.** Create a named graph for Order detail including Customer, Lines, and Product. Compare SQL with JOIN FETCH.

**Exercise 7 — DTO projection.** Write `Page<OrderListDto>` containing Customer name and line count. Ensure the count query is accurate.

**Exercise 8 — Multiple bags.** Create an Order with two List collections and try fetch-joining both simultaneously. Observe the error or row explosion; fix with multiple queries.

**Exercise 9 — Pagination.** Create 20 Orders with 10 lines each; try `Pageable` + collection fetch join. Enable `fail-on-pagination-over-collection-fetch` and fix with two-phase IDs/children.

**Exercise 10 — Collection filtering.** Fetch-join only lines with status OPEN; check whether the initialized collection has all lines. Replace with a separate DTO query.

**Exercise 11 — Cache.** Run the use case with L2 disabled, cold, and warm; analyze why cache hits do not replace a fetch plan.

**Exercise 12 — OSIV.** Disable `spring.jpa.open-in-view` and call an endpoint returning an entity. Switch to a DTO and confirm serialization emits no extra SQL.

**Exercise 13 — Query budget.** Write an integration test measuring prepared statement count for 1, 10, and 100 parent records.

**Exercise 14 — Cartesian product.** Try JOINing two collections with cardinalities 8 and 5; estimate rows and measure the actual result set.

**Exercise 15 — Consistency.** In a two-phase read, update a child from another transaction between queries. Analyze isolation level and API snapshot requirements.

**Exercise 16 — Authorization.** Add tenant filters to parent and child queries; prove the child-loading phase cannot retrieve records from another tenant.

## 29. Self-Check Questions

**1. What is N+1?**

One query fetches a set of root entities, then multiple secondary queries are emitted when accessing an association/collection on each root or child.

**2. Why does EAGER not guarantee eliminating N+1?**

EAGER requires fetching state, not forcing the provider to JOIN every association into a single SQL statement; Hibernate may use secondary selects.

**3. How do JOIN and JOIN FETCH differ?**

JOIN participates in query/filtering/join conditions; JOIN FETCH additionally instructs the association to be initialized alongside the entity result.

**4. When should a DTO projection be used?**

When the use case needs only scalar fields/aggregates and does not need a managed entity graph.

**5. Why avoid fetching multiple large collections at once?**

JOIN multiplies rows by the product of cardinalities, increases duplicate data, and can trigger `MultipleBagFetchException` with bags.

**6. What does @BatchSize do?**

It groups initialization of proxies/collections of the same type into batched SELECTs, reducing per-key queries.

**7. How does SUBSELECT differ from batch fetching?**

SUBSELECT can load collections for the set of owners from the initial query; batch fetching groups a batch of pending owner keys by batch size.

**8. Does @EntityGraph guarantee a single SELECT?**

No. It describes the graph to fetch; the provider decides how to execute it.

**9. Why is collection fetch join dangerous with Pageable?**

The database limits SQL rows after the JOIN rather than root entities; Hibernate may have to paginate in memory.

**10. Why is changing List to Set not the default fix for MultipleBagFetchException?**

Set alters semantics without eliminating the Cartesian product.

**11. Does @Transactional automatically fix N+1?**

No. It provides transaction/persistence context boundaries; the fetch plan determines query count.

**12. What issues can OSIV mask?**

Lazy access in the controller/serializer can execute SQL after the service transaction, hiding `LazyInitializationException` while still causing N+1.

**13. Does Hibernate Statistics measure exact network round trips?**

Not necessarily; it measures ORM counters and should be combined with JDBC/database instrumentation.

**14. Does L2 cache replace a fetch plan?**

No. Cache misses, cold starts, and evictions can bring N+1 back.

**15. When is paging IDs and then loading children appropriate?**

When you need to paginate root entities while the response also includes to-many collections, avoiding a collection fetch join directly on the paged query.

## 30. Takeaways

- **N+1 is a fetch-plan problem**, commonly occurring when code accesses lazy associations per entity.
- LAZY/EAGER describes mapping fetch behavior; **it does not equate** to a specific JOIN or a single SELECT.
- Keep associations LAZY as a sensible default and choose fetch plans per use case.
- Use **JOIN FETCH** for associations needed immediately, especially to-one and small/unpaginated collections.
- Use **@EntityGraph** to declare graphs per repository operation; graphs do not guarantee SELECT count.
- Use **DTO projections** for scalar list/report data, aggregates, and flat pages; avoid hydrating unnecessary entity graphs.
- **@BatchSize/`default_batch_fetch_size`** reduces lazy loads in groups; **FetchMode.SUBSELECT** can load collections for a parent set. Both require measuring batch sizes and data volume.
- Do not JOIN FETCH multiple large collections due to Cartesian products and `MultipleBagFetchException`.
- Do not paginate a collection fetch-join query directly; page root IDs first and load headers/children for that ID set.
- Never filter a collection inside a fetch join and treat the result as the aggregate's complete collection.
- `@Transactional` and OSIV only govern persistence context/lifecycle; they do not fix N+1 on their own.
- L2 cache does not replace a fetch plan. Test both cold context/cache and warm cache.
- Measure **query count, rows, bytes, execution plan, memory, and latency**; one giant SQL query is not inherently better than a few small SQL queries.
- Use integration tests with cardinalities 1/10/100 to ensure query count does not grow linearly with parent count.

### References

- [Hibernate ORM 6.6 User Guide — Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM 6.6 User Guide — Batch fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching-batch)
- [Hibernate ORM 6.6 User Guide — Fetch profiles](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching-profiles)
- [Hibernate ORM 6.6 JavaDoc — @BatchSize](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/BatchSize.html)
- [Hibernate ORM 6.6 JavaDoc — @Fetch](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Fetch.html)
- [Hibernate ORM 6.6 JavaDoc — FetchMode](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/FetchMode.html)
- [Jakarta Persistence 3.1 Specification — Entity Graphs](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Spring Data JPA Reference — Entity Graphs](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [Spring Data JPA Reference — Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
