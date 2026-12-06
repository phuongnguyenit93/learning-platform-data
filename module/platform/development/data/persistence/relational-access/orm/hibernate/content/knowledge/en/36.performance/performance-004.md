# Trade-offs Between Large Joins, Batch Fetching, and Multiple Small Queries in Hibernate ORM

## 1. Why Is One Large SQL Query Not Necessarily Faster Than Multiple Small Queries?

An admin page displays 30 orders. Each order has a `Customer`, `OrderItem`s, each item's `Product`, and `Shipment`s. One way to write the query is to JOIN all tables in a single SQL statement:

~~~sql
SELECT ...
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
LEFT JOIN order_items i ON i.order_id = o.id
LEFT JOIN products p ON p.id = i.product_id
LEFT JOIN shipments s ON s.order_id = o.id
WHERE o.organization_id = ?
ORDER BY o.created_at DESC
LIMIT 30;
~~~

At first glance, there is only one round trip to the database, so it looks optimal. However, if each Order has 5 Items and 2 Shipments, the JOIN result can contain many repeated rows for the same Order, Customer, Item, or Shipment. The database must join, sort, and transfer data; JDBC must read duplicate rows; Hibernate must resolve identities and construct the object graph.

At the other extreme, if code calls the repository inside a loop:

~~~java
List<PurchaseOrder> orders = orderRepository.findRecent();

for (PurchaseOrder order : orders) {
    order.getCustomer().getName();
    order.getItems().size();
}
~~~

the application can trigger N+1 queries: one query for the Orders list, followed by queries for each Customer and each Items collection.

Between those two extremes lie several strategies:

- JOIN FETCH or EntityGraph to retrieve required data in a controlled number of queries.
- Batch fetching to group multiple lazy loads into batched queries.
- SUBSELECT fetching to load a group of collections using a subquery.
- Multiple intentional small queries, each returning the exact data shape needed for a DTO.

No single strategy is always fastest. You must weigh **round trips, SQL rows returned, data transfer size, join/sort cost, Hibernate hydration, memory, pagination, cardinality, and actual workload**.

### Learning Objectives

After this lesson, you will be able to:

1. Identify N+1 and distinguish it from multiple intentional queries.
2. Understand when JOIN FETCH works well for to-one and when joining to-many causes row multiplication.
3. Roughly calculate JOIN row counts and duplicated data in results.
4. Use `@BatchSize` and `hibernate.default_batch_fetch_size` for lazy entities/collections.
5. Understand `FetchMode.SUBSELECT`, its advantages, and its scope of impact.
6. Choose fetch plans per use case using JPQL/HQL, EntityGraph, or DTO projections.
7. Avoid broken pagination when fetching collections.
8. Distinguish read-side batch fetching from write-side JDBC batching.
9. Measure query count, rows, bytes, latency, heap, and execution plans rather than only counting SQL statements.
10. Design integration tests and benchmarks reflecting realistic data sizes.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, and PostgreSQL. Exact property/API names should match your project's Hibernate version; numbers in this lesson are illustrative to explain trade-offs, not universal benchmarks.

## 2. Three Strategies and Questions to Answer

| Strategy | How It Works | Strengths | Costs/Risks |
|---|---|---|---|
| Large join | One query joining multiple tables/associations | Fewer round trips; good for to-one and small graphs | Row multiplication, duplicate data, heavy sort/join, hard to-many pagination |
| Batch fetch | When lazy data is needed, Hibernate groups multiple proxies/collections into a batched query | Reduces N+1 while keeping lazy loading | Still multiple queries; depends on batch size, owner count, and access pattern |
| Multiple small intentional queries | Query root, then query children by ID set or separate projections | Clean results, easy to paginate/measure; exact data control | More round trips; must assemble results or manage ordering |

### 2.1. Do Not Only Ask “How Many Queries?”

One query returning 100,000 rows can cost more than 10 queries returning 20 rows each. Conversely, 100 sequential queries over the network can be slower than a single well-indexed JOIN query.

Evaluate at minimum:

- Number of application ↔ database round trips.
- Actual rows returned by the database.
- Number of columns and bytes transferred over JDBC.
- Execution time in the database.
- Time spent reading the result set and hydrating entities.
- Number of objects/collections held in the persistence context.
- Wait time for connections, locks, and network.
- Concurrent requests and load behavior as traffic rises.

### 2.2. Strategies Can Be Combined

A well-designed use case might:

1. JOIN FETCH `Customer` (to-one) along with the `Orders` page.
2. Load `OrderItems` via batch fetching.
3. Fetch `Product` labels via a DTO query for the set of product IDs.
4. Load `Shipment` summaries via a separate paginated/aggregated query.

This is not “overcomplicating optimization”; each association has a different cardinality and data purpose.

## 3. What Are N+1 Queries?

N+1 happens when:

1. One query fetches N root entities.
2. When code accesses an association on each entity, Hibernate issues a separate query.

Example:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select o
    from PurchaseOrder o
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setMaxResults(50)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

If `Customer` is LAZY and not yet in the persistence context/cache, you may see:

~~~text
1. SELECT 50 purchase_orders
2. SELECT customer WHERE id = ?
3. SELECT customer WHERE id = ?
...
51. SELECT customer WHERE id = ?
~~~

If every Order has a different Customer, the total can approach 1 + 50. If many Orders point to the same Customer, the first-level cache may reduce loads, so it is not always strictly N+1 across all datasets.

### 3.1. Collection N+1 Usually Hurts More

~~~java
for (PurchaseOrder order : orders) {
    int itemCount = order.getItems().size();
}
~~~

With a LAZY collection, Hibernate can run:

~~~text
1 query fetching 50 Orders
50 queries fetching items for each Order
~~~

If each collection holds many rows, total rows/bytes are even larger. This is a common cause of endpoints slowing down as real data grows.

### 3.2. N+1 Does Not Always Show Up in Small Tests

With 2 Orders and 2 Customers, 3 queries may seem negligible. When production has 500 Orders per page or associations are traversed deeply by a serializer, query count escalates rapidly.

### 3.3. N+1 Can Originate in the Serializer

Service returns an entity:

~~~java
return orderRepository.findRecent();
~~~

The JSON serializer reads:

~~~text
order.customer.name
order.items[*].product.name
~~~

If the persistence context remains open (e.g., OSIV), the serializer can trigger lazy loading after the service has returned. SQL runs far from where the query code was written, making profiling confusing and driving up query count.

**Mapping to DTOs inside the service transaction** makes the fetch plan and data-access timing explicit.

### 3.4. Multiple Queries Are Not Automatically N+1

A workflow that:

1. Queries 50 Orders.
2. Queries all Items for those 50 Order IDs via an `IN` list.
3. Queries all Product summaries for the set of Product IDs.

is three intentional queries, where query count does not grow linearly with Order count. This can be a better design than one giant JOIN.

## 4. JOIN FETCH: Reducing Round Trips by Loading Associations in the Same Query

For a to-one association:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

JPQL/HQL:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.organizationId = :organizationId
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setParameter("organizationId", organizationId)
    .getResultList();
~~~

Hibernate can emit one SQL JOIN fetching `Order` and `Customer` in the same result set. When code calls `getCustomer()`, the association is already fetched.

### 4.1. To-One Is Often a Good Candidate for JOIN FETCH

Since each Order has only one Customer, joining does not multiply root rows by child count. Each Order joins to at most one Customer via a single/unique FK as appropriate. If the same Customer is loaded by multiple Orders, Customer columns still repeat in each SQL row, though row count does not grow by child collection size.

To-one is not free: a wide Customer table, joining many to-ones, or large repeated payloads still carries cost. Still, it is usually a reasonable starting point.

### 4.2. INNER JOIN or LEFT JOIN?

`join fetch o.customer` is an inner join; it excludes Orders without a Customer (or unmatched associations) from the result.

`left join fetch o.customer` retains Orders even when there is no matching Customer:

~~~hql
select o
from PurchaseOrder o
left join fetch o.customer
where o.organizationId = :organizationId
~~~

Choose according to nullability/domain semantics. Do not switch inner to left just to be “safe” if the association is mandatory; that can mask corrupted data.

### 4.3. JOIN FETCH Is Not a Projection

JOIN FETCH still hydrates the entity graph and places associations into the persistence context. If the API only needs `orderNumber`, `customerName`, and `totalAmount`, a DTO projection can transfer fewer columns and avoid unnecessary entity management.

## 5. Row Multiplication When Joining To-Many

Suppose a page has 20 Orders. Each Order has an average of 8 Items. JOIN FETCHing Items produces roughly:

[
20 \times 8 = 160
\]

rows in the result set (assuming 8 Items per Order and no other multiplying joins).

Each row repeats the Order's columns; Hibernate must match the same root ID to build one Order entity and its Items collection.

### 5.1. One To-Many Collection

~~~hql
select o
from PurchaseOrder o
left join fetch o.items
where o.organizationId = :organizationId
~~~

This can be a reasonable choice if:

- Root count is small.
- Child count per root is bounded.
- No complex root pagination is needed.
- Actual results are not overly wide.

### 5.2. Two To-Many Collections Multiply Together

Suppose each Order has:

- 8 Items.
- 3 Shipments.

JOINing both collections can generate:

[
8 \times 3 = 24
\]

rows for one Order, because each Item pairs with each Shipment in the result set. For 20 Orders:

[
20 \times 8 \times 3 = 480
\]

rows, even though the object graph contains only 20 Orders, 160 Items, and 60 Shipments.

If each Order has 20 Items and 10 Payments, the result set can reach 200 rows per Order. This is **Cartesian multiplication by cardinality**, not duplicated data stored in the database.

### 5.3. Visual Illustration

~~~mermaid
flowchart TD
    O[Order 101] --> I1[Item A]
    O --> I2[Item B]
    O --> S1[Shipment X]
    O --> S2[Shipment Y]
    I1 -. join result .-> R1[Item A + Shipment X]
    I1 -. join result .-> R2[Item A + Shipment Y]
    I2 -. join result .-> R3[Item B + Shipment X]
    I2 -. join result .-> R4[Item B + Shipment Y]
~~~

Two Items and two Shipments create four row combinations. Hibernate can deduplicate entities by identity while building the graph, yet the database/JDBC still has to process and transfer those rows.

### 5.4. DISTINCT Can Deduplicate Roots, Not Eliminate Database Row Cost

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.items
~~~

`distinct` can help ensure root entity results do not repeat; Hibernate 6 also handles root entity deduplication for fetch joins. However, it does not shrink a 160-row result set down to 20 rows if 160 Items still need to be hydrated. SQL `DISTINCT` can also force the database to sort/hash to eliminate duplicates, adding cost.

Do not add `DISTINCT` mechanically and assume row multiplication is solved.

## 6. MultipleBagFetchException and Multiple Collections

In Hibernate, a bag is typically a collection without explicit index/unique semantics, such as a `List` without `@OrderColumn` or a matching bag mapping. Simultaneously fetch-joining multiple bag collections can cause:

~~~text
MultipleBagFetchException:
cannot simultaneously fetch multiple bags
~~~

The reason is that Hibernate cannot reliably disambiguate duplicate row combinations to construct multiple bags, aside from the Cartesian multiplication cost.

### 6.1. Switching List to Set Is Not a General Performance Fix

Some guides suggest changing `List` to `Set` to avoid the exception. However:

- `Set` requires correct, stable `equals`/`hashCode`.
- It does not remove Cartesian row multiplication.
- Ordering is not guaranteed as with `List`.
- Duplicate semantics might be part of the domain.

Changing a collection type just to make a query run can alter domain semantics and introduce other bugs.

### 6.2. @OrderColumn Does Not Make the Join Cheaper Either

An indexed List mapped with `@OrderColumn` has different semantics from a bag. Hibernate may handle the fetch differently, yet two to-many joins still multiply rows by cardinality. Do not use `@OrderColumn` as a trick to force one giant query.

### 6.3. Usually Split Collections into Multiple Queries

Example:

1. Query Orders with Customer (to-one).
2. Query Items for the Order ID set.
3. Query Shipments for the Order ID set.

Three round trips total, without generating 8 × 3 rows per Order. When the root page has a fixed size, this is often a good trade-off.

## 7. Pagination and Collection Fetch Joins

A query that looks reasonable:

~~~java
Page<PurchaseOrder> page =
    repository.findOrdersWithItems(
        organizationId, PageRequest.of(0, 20));
~~~

with:

~~~hql
select o
from PurchaseOrder o
left join fetch o.items
where o.organizationId = :organizationId
~~~

When combining pagination with a collection fetch, the database paginates **rows after the JOIN**, whereas the application wants to paginate **root Orders**. An Order with 10 Items occupies 10 rows; `LIMIT 20` can cut mid-Order or fail to represent 20 roots accurately.

Hibernate may warn and execute pagination in memory in certain cases, causing the application to load too many rows before slicing the results. Configuration:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

can be used to fail fast instead of silently accepting hazardous collection-fetch pagination, depending on the Hibernate version.

### 7.1. Two-Step Approach: Page IDs Then Fetch Graph

Step 1: fetch IDs with exact conditions and ordering:

~~~java
List<Long> ids = entityManager.createQuery("""
    select o.id
    from PurchaseOrder o
    where o.organizationId = :organizationId
      and o.deletedAt is null
    order by o.createdAt desc, o.id desc
    """, Long.class)
    .setParameter("organizationId", organizationId)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

Step 2: fetch to-one or a small graph:

~~~java
List<PurchaseOrder> loaded = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.customer
    where o.id in :ids
      and o.organizationId = :organizationId
    """, PurchaseOrder.class)
    .setParameter("ids", ids)
    .setParameter("organizationId", organizationId)
    .getResultList();
~~~

SQL `IN` does not preserve the order of the ID list. If the original page order is needed, build a map by ID and re-order according to `ids`:

~~~java
Map<Long, PurchaseOrder> byId = loaded.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
~~~

### 7.2. Step Three: Fetch Items by Batch IDs

~~~hql
select i
from OrderItem i
join fetch i.product
where i.order.id in :orderIds
order by i.order.id, i.lineNumber
~~~

Results are attached to collections by Hibernate if entity/collection state and query mapping match; or you can map directly to DTOs by `orderId`. Test that this does not create duplicate collection state or lose ordering.

### 7.3. Independent Count Query

Spring Data `Page` typically needs a count query. With a collection fetch join, the count query must be written separately without fetching the association:

~~~hql
select count(o)
from PurchaseOrder o
where o.organizationId = :organizationId
  and o.deletedAt is null
~~~

Do not count over a to-many join while forgetting `DISTINCT`, because an Order with multiple Items inflates the count.

### 7.4. Keyset Pagination for Large Datasets

Large `OFFSET` values can be expensive because the database must skip many rows. With stable sorting `created_at DESC, id DESC`, keyset pagination:

~~~sql
SELECT id, created_at
FROM purchase_orders
WHERE organization_id = :orgId
  AND deleted_at IS NULL
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND id < :lastId
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

Indexes must match the organization filter and sort. Keyset does not automatically handle all data mutations between pages; define snapshot/consistency semantics.

## 8. Batch Fetching: Reducing N+1 While Keeping LAZY

Batch fetching is a different strategy from JOIN FETCH. Hibernate keeps the association lazy, yet when one proxy or collection is initialized, it can load **a group of proxies/collections of the same type** in one query.

For example, 50 Orders have 50 uninitialized `Customer` proxies. When code accesses the first Customer, Hibernate can emit:

~~~sql
SELECT *
FROM customers
WHERE id IN (?, ?, ..., ?);
~~~

instead of 50 separate SELECTs.

### 8.1. @BatchSize on an Entity

~~~java
import org.hibernate.annotations.BatchSize;

@Entity
@BatchSize(size = 32)
public class Customer {
    @Id
    private Long id;

    private String name;
}
~~~

When multiple `Customer` proxies in the same persistence context are uninitialized, Hibernate can group up to the configured batch size to load.

### 8.2. @BatchSize on a Collection

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> items;
~~~

When a collection is initialized, Hibernate can load items for a group of Order owners whose same-role collection is awaiting loading, instead of one query per Order.

### 8.3. Global Configuration

~~~properties
hibernate.default_batch_fetch_size=32
~~~

In Spring Boot:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        default_batch_fetch_size: 32
~~~

This value is illustrative. Batch size must be measured based on ID counts, database/driver bind parameter limits, row width, and workload. Do not set 1000 just to achieve “fewest queries”.

### 8.4. Batch Fetching Is Not Full Eager Loading

Hibernate only loads proxies/collections as needed per batch-fetch behavior. If code accesses only 2 out of 50 collections, the batch query may load additional collections in the same batch; it does not necessarily load every association of every entity in the context as soon as the root query runs.

### 8.5. Batch Fetch Size Is a Maximum per Batch, Not a Fixed Query Count

If there are 100 proxies and batch size 32, the number of load queries may be roughly 4, though it depends on:

- How many proxies actually need initialization.
- Whether entities are already in L1/L2.
- The order of access.
- Whether associations share the same entity type/collection role.
- Database parameter limits and provider strategy.

Do not write tests asserting strictly 4 queries unless caches and fixtures are tightly controlled.

## 9. Batch Fetching for To-One Proxies

Mapping:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

You can place `@BatchSize` on `Customer` or use the global default:

~~~java
@Entity
@BatchSize(size = 32)
public class Customer {
    // ...
}
~~~

When accessing an Order's Customer, Hibernate can load a group of pending Customer IDs. This reduces N+1 while still letting the application load the association only when needed.

### 9.1. Conditions for Batching to Be Useful

- Multiple proxies of the same entity type exist in the same persistence context.
- Code accesses several proxies giving Hibernate a chance to group them.
- Batch size is large enough relative to the proxies used.
- Proxies were not already loaded by JOIN FETCH or cache.

If each request uses only one Order and one Customer, a batch size of 32 yields no noticeable benefit.

### 9.2. Many Orders Sharing One Customer

If 50 Orders point to the same Customer ID, the first-level cache usually needs only one managed `Customer` instance/query load (if not already cached). Batch fetching cannot reduce below one necessary query in this situation; the benefit is greater when there are many distinct IDs.

### 9.3. Lazy To-One Requires Proxy-Compatible Mapping

Hibernate may use proxies/subclasses or bytecode enhancement to support lazy loading. Final classes/methods, incompatible mappings, or bytecode enhancement configuration can affect laziness. Do not assume every `FetchType.LAZY` on to-one behaves as expected without verifying provider and enhancement behavior.

## 10. Batch Fetching for Collections

With 50 Orders, each Order having an `Items` collection:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<OrderItem> items;
~~~

When code accesses:

~~~java
for (PurchaseOrder order : orders) {
    process(order.getItems().size());
}
~~~

Hibernate can load Items for a group of Order IDs using SQL like:

~~~sql
SELECT *
FROM order_items
WHERE order_id IN (?, ?, ..., ?);
~~~

With 50 Orders and batch size 16, about 4 collection-loading queries are typically needed instead of 50, assuming all collections initialize with no cache hits/other conditions.

### 10.1. Batch Fetching Does Not Automatically Reduce Child Row Count

If 50 Orders have 400 Items in total, batch fetching still loads about 400 required Item rows. It reduces round trips, not child data volume.

### 10.2. Do Not Access Collections If Unneeded

If the API only needs `itemCount`, loading all Items just to call `size()` can be very expensive. A DTO query:

~~~hql
select o.id, count(i.id)
from PurchaseOrder o
left join o.items i
where o.organizationId = :orgId
group by o.id
~~~

can return just one count per Order. This is usually a better choice than batch-fetching 400 child rows just to get counts.

### 10.3. Collection Filters/Soft Delete

If the collection has a filter or restriction, the batch-load SQL must apply matching mapping conditions per Hibernate version and association path. Test batch fetching with your active soft-delete/tenant filters; do not assume `IN` queries automatically preserve every visibility policy if config/load paths differ.

## 11. FetchMode.SUBSELECT for Collections

Hibernate provides:

~~~java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderItem> items;
~~~

The idea: after a group of Orders has been loaded in the same persistence context via a suitable query, when one `Items` collection is initialized, Hibernate can load the same-role collection for owners in that group using a subselect query.

Illustrative SQL:

~~~sql
SELECT i.*
FROM order_items i
WHERE i.order_id IN (
    SELECT o.id
    FROM purchase_orders o
    WHERE o.organization_id = ?
      AND o.status = ?
);
~~~

Actual SQL depends on the root query, dialect, and Hibernate version.

### 11.1. When SUBSELECT Fits

- A root query loads a relatively compact set of Orders.
- Most Orders in the set will need the same-role collection.
- You want to avoid one query per collection.
- You do not want a JOIN multiplying rows in the root query.

### 11.2. Costs and Limitations

- Can load collections for more owners than the code actually needs.
- Secondary query may repeat a complex root subquery.
- Affected owner set depends on how root entities were loaded/persistence context.
- An overly broad root query can make the subselect very heavy.
- Does not solve pagination/fetch-graph issues in all cases.

### 11.3. SUBSELECT vs. Batch IN

| Characteristic | Batch Fetch | SUBSELECT |
|---|---|---|
| Owner selection | A group of pending IDs/proxies | Group of owners tied to query/load context per Hibernate semantics |
| Typical SQL | `WHERE owner_id IN (?, ?, ...)` | `WHERE owner_id IN (subquery)` |
| Size control | Batch size | Depends on root result/subselect |
| Best fit | Many proxies, moderate sets, partial access | Single root query and most collections used |
| Risk | Multiple batch queries for large sets | Overly broad subquery/root scope |

### 11.4. Do Not Use SUBSELECT for Every Collection

If a page shows 20 Orders and the user opens only one Order, SUBSELECT may load Items for far more Orders than necessary. A small batch size or a DTO query for the opened Order can be much more economical.

## 12. Multiple Intentional Small Queries

A strategy that is often very effective for read APIs:

1. Query a page of Orders + to-one Customer.
2. Query Item DTOs for all Order IDs on the page.
3. Query Shipment summaries for the same IDs.
4. Assemble by `orderId` in memory.

### 12.1. Root Query

~~~java
List<OrderHeaderRow> headers = entityManager.createQuery("""
    select new com.example.app.dto.OrderHeaderRow(
        o.id,
        o.orderNumber,
        o.createdAt,
        c.name
    )
    from PurchaseOrder o
    join o.customer c
    where o.organizationId = :organizationId
    order by o.createdAt desc, o.id desc
    """, OrderHeaderRow.class)
    .setParameter("organizationId", organizationId)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

### 12.2. Query Items for the Set of IDs

~~~java
List<OrderItemRow> itemRows = entityManager.createQuery("""
    select new com.example.app.dto.OrderItemRow(
        i.order.id,
        i.id,
        i.sku,
        i.quantity
    )
    from OrderItem i
    where i.organizationId = :organizationId
      and i.order.id in :orderIds
    order by i.order.id, i.id
    """, OrderItemRow.class)
    .setParameter("organizationId", organizationId)
    .setParameter("orderIds", orderIds)
    .getResultList();
~~~

If `orderIds` is empty, skip the Items query and return an empty list; do not send `IN ()` or substitute an unconditional query. The tenant condition is explicitly passed to the child query.

### 12.3. Assemble DTOs

~~~java
Map<Long, List<OrderItemRow>> itemsByOrder =
    itemRows.stream().collect(Collectors.groupingBy(
        OrderItemRow::orderId
    ));

List<OrderDetailRow> result = headers.stream()
    .map(h -> new OrderDetailRow(
        h.id(),
        h.orderNumber(),
        h.createdAt(),
        h.customerName(),
        itemsByOrder.getOrDefault(h.id(), List.of())
    ))
    .toList();
~~~

Example DTO records:

~~~java
public record OrderHeaderRow(
    Long id, String orderNumber,
    Instant createdAt, String customerName
) {}

public record OrderItemRow(
    Long orderId, Long itemId,
    String sku, int quantity
) {}

public record OrderDetailRow(
    Long id, String orderNumber,
    Instant createdAt, String customerName,
    List<OrderItemRow> items
) {}
~~~

### 12.4. Why Can This Be Faster Than One Large JOIN?

- Root page is paginated accurately.
- Customer to-one is joined once.
- Item query returns only needed DTO columns.
- Order columns are not repeated for every Item.
- Items × Shipments do not multiply because each child type has its own query.
- Data is assembled in memory by ID without Hibernate managing the entire graph.

The cost is extra round trips and mapping code. With 3 fixed queries for a page of 20 Orders, this can be a better choice than 1 query producing thousands of rows.

### 12.5. IN List Limits

If a batch has tens of thousands of IDs, an `IN` list can exceed bind parameter/SQL size limits or yield poor plans. Split into chunks, use array/table-valued parameters per DB, or join with an appropriate temporary/staging table. For a page of 20–100 IDs, an `IN` list is usually straightforward.

## 13. DTO Projections vs. Entity Fetching

Entity fetch:

~~~hql
select o
from PurchaseOrder o
left join fetch o.customer
~~~

DTO projection:

~~~hql
select new com.example.OrderRow(
    o.id, o.orderNumber, c.name, o.totalAmount
)
from PurchaseOrder o
join o.customer c
where o.organizationId = :orgId
~~~

### 13.1. Entity Fetch Fits When

- Mutating the aggregate inside a transaction.
- Needing dirty checking/cascades.
- Needing domain methods and invariants.
- Graph is small and the fetch plan is controlled.
- Needing entity identity/persistence context.

### 13.2. DTO Projection Fits When

- Read-only APIs/reporting.
- Needing only a specific subset of columns.
- Needing stable root pagination.
- Not needing dirty checking or cascades.
- Avoiding lazy loads outside the service.
- Returning results decoupled from EntityManager lifecycle.

### 13.3. Projections Do Not Automatically Guarantee Fast Queries

DTO queries can still JOIN too many tables, perform heavy aggregations, or lack indexes. They only control columns/object graphs and typically avoid unnecessary entity hydration. Always inspect the execution plan and row counts.

### 13.4. Spring Data Interface Projections

~~~java
public interface OrderHeaderView {
    Long getId();
    String getOrderNumber();
    BigDecimal getTotalAmount();
}
~~~

~~~java
Page<OrderHeaderView> findByOrganizationId(
    Long organizationId, Pageable pageable);
~~~

Projection behavior depends on how Spring Data builds queries/projections. For complex queries, explicit JPQL constructor projections or native DTO mappings can be more predictable.

## 14. EntityGraph: Declaring Fetch Plans per Use Case

JPA EntityGraph lets you request required associations without writing fetch joins directly in the query:

~~~java
@EntityGraph(attributePaths = {"customer"})
Page<PurchaseOrder> findByOrganizationId(
    Long organizationId, Pageable pageable);
~~~

### 14.1. EntityGraph Is Not a Promise of One SQL Statement

The provider decides how to execute the fetch plan; it may use JOINs or secondary selects depending on mapping/provider. Do not infer that an EntityGraph always equals a JOIN FETCH or always prevents N+1.

### 14.2. To-Many Graphs Still Carry Pagination/Cardinality Risks

~~~java
@EntityGraph(attributePaths = {"items"})
Page<PurchaseOrder> findByOrganizationId(...);
~~~

If the graph fetches a collection, row multiplication and collection-fetch pagination issues still apply. EntityGraph does not solve them automatically.

### 14.3. Small Graphs per Screen

An Order detail page may need customer, items, and payment summary. An Order list page only needs customer name and total amount. Defining two separate fetch plans/use cases is usually better than one default entity graph loading every association.

## 15. Comparing with a Numerical Example

Suppose a page has 30 Orders, each Order has 6 Items and 2 Shipments. Each Item belongs to a distinct Product.

### 15.1. One Query JOINing Everything

Estimated rows:

[
30 \times 6 \times 2 = 360
\]

Across 360 rows:

- Order columns repeat about 12 times per Order.
- Customer can repeat many times.
- Each Item repeats per Shipment count.
- Each Shipment repeats per Item count.

If Product is also joined, it repeats per Item × Shipment row.

### 15.2. Join Root + Customer, Then 2 Child Queries

| Query | Estimated Rows |
|---|---:|
| Orders + Customer | 30 |
| Items + Product for page | 180 |
| Shipments | 60 |
| Total | 270 |

There are 3 round trips, lower total rows, and far less repeated Order/Customer data. Depending on column widths, transferred bytes can drop substantially.

### 15.3. Batch Fetch

Assuming batch size 16:

| Query | Estimated Query Count |
|---|---:|
| Root Orders | 1 |
| Customers (if 30 distinct proxies) | 2 |
| Items collections (30 owners) | 2 |
| Shipments collections (30 owners) | 2 |
| Total | 7 |

Batch fetch may issue more queries than the 3-query DTO approach, yet keeps the entity graph and lazy semantics. If only 5 Orders need items, it may avoid loading all child collections depending on access/queue state.

### 15.4. Many Small Queries per Entity

If code runs:

~~~java
for (PurchaseOrder o : orders) {
    loadItems(o.getId());
    loadShipments(o.getId());
}
~~~

then query count is 1 + 30 + 30 = 61, before even counting Product/Customer. This is N+1 across two associations.

### 15.5. Do Not Conclude Based Only on Row Count

A 360-row query may still beat 7 queries if:

- Database and app are in the same network zone with very low round-trip latency.
- Rows are narrow and well indexed.
- The DB optimizes the join efficiently.
- Hibernate graph hydration is not too heavy.

Conversely, 360 very wide rows can be much slower. Measure bytes, DB time, app time, and concurrent load.

## 16. Row Width and Repeated Data

Suppose each Order has 20 columns totaling 500 bytes, each Item has 8 columns/150 bytes, and each Shipment has 6 columns/120 bytes.

For an Order with 10 Items and 4 Shipments, joining both collections yields 40 rows. Repeated Order columns alone:

[
40 \times 500 = 20{,}000\text{ bytes}
\]

whereas the Order object only needs about 500 bytes of scalar data for hydration.

This is an approximate calculation excluding protocol overhead, NULL bitmaps, type encodings, and network framing. It illustrates why **one SQL statement can transfer a lot of redundant bytes**.

### 16.1. Select Only Required Columns

If the API only needs `orderNumber` and `customerName`, a DTO projection avoids pulling 20 Order columns, full Item state, or other lazy fields.

### 16.2. Large Columns Make Repeating JOINs Even Costlier

If an entity contains large JSON/text/blob columns, a to-many join can repeat the payload across many rows depending on the query/result. Avoid fetching large columns when the use case does not need them; consider separating attachments/content or using projections.

### 16.3. The Database May Have to Sort/Hash Large Rowsets

Joining multiple collections followed by `DISTINCT`/`ORDER BY` can consume sort/hash memory and cause temporary disk spills. Inspect `EXPLAIN ANALYZE`, buffers, sort methods, and actual rows, not just whether SQL has `LIMIT`.

## 17. Database Execution Plans and Indexes

A good ORM fetch strategy can still be slow due to a poor database plan.

Query:

~~~sql
SELECT id, order_number, created_at
FROM purchase_orders
WHERE organization_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

A candidate index:

~~~sql
CREATE INDEX idx_orders_org_status_created
ON purchase_orders(
    organization_id,
    status,
    created_at DESC,
    id DESC
);
~~~

### 17.1. Indexes for Child Batch Fetches

~~~sql
CREATE INDEX idx_items_order
ON order_items(order_id);

CREATE INDEX idx_shipments_order
ON shipments(order_id);
~~~

Batch queries using `WHERE order_id IN (...)` need supporting indexes on child FKs. PostgreSQL does not automatically create indexes on referencing FK columns just because a `FOREIGN KEY` exists.

### 17.2. Composite Indexes Matching Predicate/Sort Order

If a query filters by organization and sorts by `created_at`, an index `(organization_id, created_at)` can help. If it also filters `status` by equality, `(organization_id, status, created_at)` may fit better. Indexing is not a checklist of “index every WHERE column”; cardinality, selectivity, sort order, and write workload all matter.

### 17.3. EXPLAIN ANALYZE

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.organization_id = 7;
~~~

Observe:

- Estimated rows vs. actual rows.
- Join type (Nested Loop, Hash Join, Merge Join).
- Scan type (Index Scan, Bitmap Heap Scan, Seq Scan).
- Rows removed by filter.
- Sort/hash memory and spill.
- Shared hit/read blocks.
- Execution time and planning time.

Do not run `EXPLAIN ANALYZE` on DML statements with side effects in production without strict controls; it executes the statement.

## 18. Round Trips and Network Latency

If each application ↔ DB round trip averages 2 ms:

- 1 query: ~2 ms network overhead.
- 50 sequential queries: ~100 ms overhead.
- 5 queries: ~10 ms overhead.

This is purely illustrative; actual time includes execution, queueing, pooling, TLS, packet size, and concurrency.

### 18.1. Parallel Queries Can Lower Wall-Clock Time but Increase Load

Some applications run independent queries in parallel across multiple connections. That can reduce single-request latency, but:

- Increases connections and DB concurrency.
- Increases CPU/I/O pressure.
- Complicates transaction consistency.
- Can cause pool starvation as traffic increases.

Do not “solve” N+1 by firing 100 parallel queries inside one request.

### 18.2. Batch Fetching Reduces Sequential Round Trips

Batch fetching typically keeps a single persistence context and groups proxy/collection IDs into `IN` queries. It does not necessarily parallelize queries; the goal is reducing how often the app waits on the DB.

### 18.3. Colocated vs. Distant Database Networks

When the app and DB are in the same datacenter, round-trip latency may be tiny; large joins can perform well. With a managed DB across a higher-latency network, each round trip is costlier and batching/joining shows clearer gains. Measure real latency from the application runtime.

## 19. Hibernate Persistence Context and Hydration Cost

When querying entities, Hibernate does more than receive bytes:

1. Reads each row.
2. Resolves entity type/identifier.
3. Checks the first-level cache/identity map.
4. Creates or reuses a managed instance.
5. Hydrates scalar fields and association keys.
6. Manages collection snapshots/proxies.
7. Tracks dirty checking and lifecycle state.

A large join query can force Hibernate to process hundreds or thousands of rows to construct a much smaller object graph.

### 19.1. Bloated Persistence Context

A transaction reading 50,000 Orders and fetching Items can retain hundreds of thousands of entities/collection entries in L1. Heap grows, and garbage collection plus dirty checking/flush snapshots consume time.

### 19.2. Read-Only Use Cases Do Not Necessarily Need Entities

DTO projections avoid putting every row into the persistence context. For reporting/list pages, this can be a bigger win than saving round trips.

### 19.3. readOnly Transactions

`@Transactional(readOnly = true)` can allow Spring/providers to apply read-only/flush-mode optimizations depending on configuration. It does not automatically reduce row counts or improve join queries. Fetch plans and projections still matter.

### 19.4. Clearing During Batch Reads

If a job streams hundreds of thousands of entities, you can use `StatelessSession`, cursors/streams, or split transactions/contexts. With a stateful Session, `flush`/`clear` affects all managed entities; do not clear while callers still rely on dirty checking.

## 20. Write-Side JDBC Batching Differs from Read-Side Batch Fetching

Two similarly named concepts:

| Concept | Direction | Purpose |
|---|---|---|
| Batch fetching | Read | Group lazy proxy/collection loads into fewer SELECTs |
| JDBC statement batching | Write | Send multiple INSERT/UPDATE/DELETEs via JDBC batch |

Property:

~~~properties
hibernate.default_batch_fetch_size=32
~~~

relates to batch fetching.

Property:

~~~properties
hibernate.jdbc.batch_size=50
~~~

relates to JDBC batching.

Do not set one property and expect both kinds of batching to activate.

### 20.1. JDBC Insert Batching

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

This is a candidate configuration for write workloads. `IDENTITY` generation can restrict insert batching because Hibernate needs the `INSERT` to get the ID; `SEQUENCE`/pooled generators are usually more favorable depending on DB/provider.

### 20.2. Batch Fetch Does Not Group UPDATEs

If 50 Orders are modified, `@BatchSize` on the entity does not automatically batch 50 UPDATEs into a JDBC batch. Proper JDBC batch settings, generators, and transactions are required.

### 20.3. saveAll Does Not Mean One JDBC Batch

Spring Data `saveAll` usually loops and invokes save for each entity. Hibernate can batch the SQL if configuration/conditions permit, yet `saveAll` is not a single multi-row INSERT statement and does not guarantee batching by itself.

## 21. EntityGraph and Default Fetch Types

Jakarta Persistence defaults:

- `@ManyToOne` and `@OneToOne`: EAGER by default.
- `@OneToMany` and `@ManyToMany`: LAZY by default.

### 21.1. EAGER Does Not Mean One JOIN

An EAGER to-one may be loaded by Hibernate via a secondary SELECT rather than joined in the root query, depending on query path/provider. This can cause N+1 when loading many root entities without fetch-joining the association.

### 21.2. Prefer LAZY Mappings and Query-Specific Fetch Plans

Explicitly set to-one associations to LAZY:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

then pick JOIN FETCH/EntityGraph/batch fetch per query. This prevents every use case from accidentally pulling the entire graph.

### 21.3. EAGER Graphs Can Cascade Deeply

An EAGER association pointing to another entity with multiple EAGER associations can load a surprisingly broad graph. Do not use EAGER as a cure for lazy exceptions or N+1.

### 21.4. Fetch Type Is Part of Mapping, Query Fetch Plan Still Matters

LAZY is a request/provider hint depending on association and enhancement; EAGER requires eager semantics but does not mandate a single SQL query. Measure actual SQL rather than only reading annotations.

## 22. Multiple Small Queries Can Encounter Consistency Issues

Suppose the DTO approach runs:

1. Query Orders page.
2. Query Items by Order IDs.
3. Query Shipments by Order IDs.

Between query 1 and query 2, another transaction may add an Item or delete a Shipment.

### 22.1. READ COMMITTED

PostgreSQL `READ COMMITTED` creates a new snapshot per statement. The three queries can observe three different committed points in time. The DTO might combine an Order header from T1 with Items from T2.

### 22.2. REPEATABLE READ

`REPEATABLE READ` inside a single transaction can provide a consistent snapshot across SELECTs (per PostgreSQL semantics). That improves consistency, though longer transactions can affect MVCC/vacuum and conflict behavior.

### 22.3. When Does Consistency Matter?

- Reports requiring a consistent point-in-time snapshot.
- Invoices/totals that must match line items exactly.
- Payment/fulfillment statuses changing concurrently.
- UI dashboards that can tolerate slightly skewed point-in-time data.

Choose isolation/business semantics first, then decide the number of queries. Do not sacrifice consistency just to save one round trip.

### 22.4. Snapshot Read Models

For complex reporting, you can maintain an independently updated projection/materialized view/read model. That is an eventual-consistency architectural decision, not merely a Hibernate fetch trick.

## 23. One Large Join Query Can Be Well Optimized by the Database

Do not conclude JOINs are always bad. A query:

~~~sql
SELECT o.id, o.order_number, c.name
FROM purchase_orders o
JOIN customers c
  ON c.id = o.customer_id
WHERE o.organization_id = ?
ORDER BY o.created_at DESC
LIMIT 50;
~~~

can be very efficient:

- One round trip.
- Joins on PK/FK.
- Returns only 50 rows.
- Appropriate index.
- Bounded to-one cardinality.

A DTO query joining a few to-one associations is usually good design.

### 23.1. Do Not Split Small Queries Just Because “JOIN Is Expensive”

If one query fetching Orders and Customer returns only 50 rows, splitting into 1 Orders query + 50 Customer queries creates unnecessary N+1. JOIN/DTO projection can be much better.

### 23.2. Split When To-Many Cardinality Expands the Rowset

When joining multiple collections, rows can grow by the product of cardinalities. Splitting collections into batched/projection queries is often beneficial.

### 23.3. Measure Queries on Production-Like Datasets

A JOIN running nicely on 20 dev rows proves nothing for 2 million Orders. Data distribution, statistics, and caches drive the execution plan.

## 24. Combining JOIN FETCH and Batch Fetching

A frequently useful strategy:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.organizationId = :organizationId
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setParameter("organizationId", organizationId)
    .getResultList();
~~~

`Customer` is JOIN FETCHed. `Items` remains LAZY with:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderItem> items;
~~~

When the service actually accesses `Items`, Hibernate batch-loads collections. Result:

- One root + customer query.
- One or a few batched Items queries.
- No simultaneous JOIN across Customer, Items, Shipments, and Payments.

This is a good example of a **hybrid fetch plan tailored by cardinality**.

## 25. SUBSELECT Combined with Pagination and Query Scope

SUBSELECT can use the root query to load collections for a group of owners. When the root query is paginated, only the owners in the relevant set should be loaded according to Hibernate/session semantics.

Test:

1. Create 100 Orders.
2. Query a page of 20 Orders.
3. Initialize Items for one Order.
4. Inspect the subselect SQL to ensure it scopes to the right owners and does not accidentally load all 100 Orders.
5. Measure row counts and bytes.

Do not assume every Hibernate version produces identical subselects across all query forms. Where scope/pagination must be strict, querying children by an explicit ID list is usually more predictable.

## 26. Tenant and Soft-Delete Filters Must Hold Across Every Fetch Strategy

A query:

~~~hql
select o
from PurchaseOrder o
left join fetch o.items
where o.organizationId = :orgId
  and o.deletedAt is null
~~~

scopes the root `Order`, yet **is not necessarily sufficient** to guarantee `Items` also belong to the right organization/are active unless mapping and database enforce the relationship. Child queries, filters, and composite FKs must be designed explicitly.

### 26.1. JOIN Does Not Replace Authorization

Fetch-joining `Customer` does not verify the caller has permission to read a Customer from another organization if the schema/association permits cross-org links. Query predicates, service authorization, and composite FKs still matter.

### 26.2. Batch Fetching Must Also Maintain Proper Filter Scope

Session filters can apply to eligible collection/entity loads during batch fetching. However, already-initialized entities/collections or direct load-by-key paths have different rules. Do not switch tenant filters mid-Session across many managed objects.

### 26.3. DTO Child Queries Must Include Organization Predicates

~~~hql
select new com.example.OrderItemRow(
    i.order.id, i.id, i.sku
)
from OrderItem i
where i.organizationId = :trustedOrgId
  and i.order.id in :orderIds
~~~

Do not omit the organization predicate just because `orderIds` came from an already-scoped query; enforce it on child paths and database integrity as well.

## 27. Fetch Plans for List and Detail Screens Should Differ

### 27.1. List Page

Only needs:

- Order ID/number.
- CreatedAt/status/total.
- Customer name.
- Item count.

A DTO projection with a to-one JOIN and COUNT/SUBQUERY can outperform loading the full entity graph of all Items.

~~~hql
select new com.example.OrderListRow(
    o.id, o.orderNumber, o.status,
    c.name, count(i.id)
)
from PurchaseOrder o
join o.customer c
left join o.items i
where o.organizationId = :orgId
group by o.id, o.orderNumber, o.status, c.name
order by o.id desc
~~~

The illustrative query needs sorting/pagination and real predicates added; if multiple collections are joined simultaneously, aggregates can be inflated. `COUNT(DISTINCT i.id)` or separate subqueries/projections may be needed depending on join shape.

### 27.2. Detail Page

A single Order may have:

- Customer.
- Items and Product names.
- Shipments.
- Payment summary.

Because there is only one root Order, fetch-joining one small collection can be fine. If each association has many rows or the graph is deep, splitting into 2–4 clear queries is easier to control.

### 27.3. Export

Exporting 100,000 Orders should usually not hydrate all entities and graphs in one persistence context. Consider DTO projections/streaming/cursors, chunking, short transactions, and backpressure.

### 27.4. Dashboard

Dashboards usually need aggregate counts/sums, not every entity. Projection/aggregate queries or read models fit better than batch-fetching collections just to count elements.

## 28. How Should Batch Size Be Chosen?

There is no universal number. Values like 16, 32, and 64 are starting points for benchmarking, not rules.

### 28.1. Batch Too Small

- Many round trips.
- N+1 is not reduced enough.
- High per-query/statement overhead remains.

### 28.2. Batch Too Large

- Long `IN` lists and many bind parameters.
- Higher query plan/parse overhead.
- Each query returns more rows than necessary.
- Driver/database limits may be exceeded.
- One lazy access may load unused data.

### 28.3. Batch Size Depends on How Many Proxies Are Accessed

If a request only needs 5 Customers, a batch size of 64 may pull in extra proxies in the context. If 100 collections are always needed, batch size 32 may be reasonable. Measure against actual access patterns.

### 28.4. Tune Batching per Database

Databases vary in bind parameter limits and SQL statement size limits. Hibernate can split batches by dialect/provider, yet you should not configure huge batch sizes without testing. With composite IDs or filter parameters, each entity ID can consume multiple bind parameters.

## 29. Notes on Query Cache and Second-Level Cache

Caches can reduce SQL count, but do not fix a bad fetch plan.

### 29.1. First-Level Cache

Within a persistence context, the same entity ID can be reused. Testing N+1 with repeated Customer IDs allows L1 to make query counts look lower than in production where each request has a fresh context.

### 29.2. Second-Level Cache

Entity/collection caches can avoid some SELECTs on cache hits. However:

- Cache misses still require queries.
- Cache invalidation and concurrency need careful design.
- Warm caches can make benchmarks overly optimistic.
- Do not use caches to mask an N+1 query pattern.

### 29.3. Query Cache

Query cache typically caches result identifiers/keys per provider semantics, not always full row data. It carries invalidation overhead and depends on query/region settings. For high-cardinality queries or frequently changing data, query caching may hurt rather than help.

### 29.4. Benchmark Both Cold and Warm

Measure at least:

- Cold L1/L2/query caches.
- Warm cache after several iterations.
- Cache invalidation under writes.
- Multiple tenants/organizations.
- Concurrent traffic.

Do not report only a warm-cache number and conclude the fetch strategy is optimal.

## 30. Streaming and Processing Large Datasets

A Spring Data repository can return a `Stream` for certain queries:

~~~java
@Query("""
    select o
    from PurchaseOrder o
    where o.organizationId = :orgId
    order by o.id
    """)
Stream<PurchaseOrder> streamForExport(
    @Param("orgId") Long organizationId);
~~~

Usage:

~~~java
@Transactional(readOnly = true)
public void export(Long organizationId) {
    try (Stream<PurchaseOrder> stream =
             repository.streamForExport(organizationId)) {
        stream.forEach(this::writeRow);
    }
}
~~~

### 30.1. Streaming Does Not Mean Zero Memory Usage

Providers/drivers may buffer result sets, the persistence context still retains managed entities, and serializers can load associations. Inspect fetch size, cursor behavior, driver/database settings, and transaction lifecycle.

### 30.2. Do Not Stream Entities and Arbitrarily Touch Lazy Collections

If each streamed row loads Items individually, N+1 still occurs. Batch fetching can reduce this, though persistence context and stream iteration order affect batching. DTO queries or chunked exports can be easier to control.

### 30.3. Clear per Chunk

If processing read-only entities in chunks, you can periodically clear the persistence context once old entities are no longer needed. However, `clear` detaches all entities; do not do it while callers hold references needing lazy loading.

## 31. Query Plans and Join Order Are Not Decided Entirely by Hibernate

Hibernate generates SQL based on query/mapping/dialect; the database optimizer chooses the execution plan.

A JOIN can:

- Start from a small table with a good index.
- Hash join against a large table.
- Nested loop over an index.
- Choose a sequential scan when most rows are needed.

Short SQL does not guarantee a cheap plan. Conversely, longer SQL may be executed efficiently by the optimizer.

### 31.1. Estimated vs. Actual Rows

If the optimizer estimates 10 rows while actual is 100,000, the join order may be poor. Update statistics and examine data skew/tenant cardinality.

### 31.2. Filter Selectivity

Tenant 7 has 50 rows; tenant 8 has 5 million rows. The same SQL shape can have a good plan for one tenant and be slow for another. Benchmark against the largest/representative tenants.

### 31.3. Bind Parameters and Generic Plans

Prepared statements/drivers/databases can use custom or generic plans depending on configuration. Queries with skewed parameter selectivity can end up with different plans. Do not only run `EXPLAIN` with fixed literals; observe behavior with application prepared statements when issues appear.

## 32. Complete Read Strategy for an Order List

Requirements:

- Page of 30 Orders belonging to the current organization.
- Display `customerName`.
- Display `itemCount`.
- Display `shipmentCount`.
- Individual Item/Shipment objects are not needed.

### 32.1. Do Not Fetch the Full Graph

Avoid:

~~~hql
select o
from PurchaseOrder o
left join fetch o.customer
left join fetch o.items
left join fetch o.shipments
~~~

because the API only needs two counts.

### 32.2. An Aggregate DTO Query

Scalar subqueries can be used:

~~~hql
select new com.example.OrderSummaryRow(
    o.id,
    o.orderNumber,
    c.name,
    (select count(i.id)
       from OrderItem i
      where i.order.id = o.id),
    (select count(s.id)
       from Shipment s
      where s.order.id = o.id)
)
from PurchaseOrder o
join o.customer c
where o.organizationId = :orgId
order by o.createdAt desc, o.id desc
~~~

Scalar subqueries can be optimized well if FK indexes fit; they can also be costly if the planner loops per root. Run `EXPLAIN` on the real database.

### 32.3. Or Three Queries: Page + Grouped Counts

1. Page root Orders + Customer.
2. Query `SELECT order_id, COUNT(*) FROM order_items WHERE order_id IN (...) GROUP BY order_id`.
3. Query grouped shipment counts.

This takes 3 round trips, yet each child query processes the whole page ID set and returns at most 30 rows. With small page sizes, it is often easy to measure.

### 32.4. Default Missing Map Counts to 0

When assembling DTOs, an Order with no Items/Shipments will not appear in grouped results. Map missing keys to 0; do not drop the Order from the page.

## 33. Detail Page Strategy for a Single Order

For a single Order ID:

1. Query Order + Customer.
2. Query Items + Product.
3. Query Shipments.
4. Query Payment summary.

If each collection is small and always needed, fetch-joining Items can be a good option; keep Shipments/Payments as separate queries to avoid multiplying cardinalities.

### 33.1. If Detail Needs Only One Collection

A `JOIN FETCH` for Order + Items can be simple and fast. Because there is only one root Order, root pagination is not an issue.

### 33.2. If One Order Has 10,000 Items

Do not fetch the entire collection just to display the first 20 rows. Query Items separately by `orderId` with pagination/keyset:

~~~sql
SELECT id, line_number, sku, quantity
FROM order_items
WHERE organization_id = :orgId
  AND order_id = :orderId
  AND (
      line_number > :lastLine
      OR (line_number = :lastLine AND id > :lastId)
  )
ORDER BY line_number, id
LIMIT 50;
~~~

This is child-resource pagination; there is no need to initialize the Order's full entity collection.

## 34. Testing N+1 and Fetch Plans

### 34.1. Test Data Must Be Sufficiently Large

Seed at least:

- 30–100 Orders.
- Multiple Items per Order.
- Many distinct Customers.
- Some Orders sharing a Customer to observe L1 reuse.
- Varying Shipment cardinalities.
- Appropriate active/deleted/tenant records.

Two Orders are not enough to expose row explosion or batch-size behavior.

### 34.2. SQL Statement Count

Hibernate Statistics:

~~~java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics statistics = sf.getStatistics();
statistics.clear();

// Invoke isolated use case.

long queryCount = statistics.getPrepareStatementCount();
~~~

Statistics is a SessionFactory-level counter; tests must avoid queries from other threads and reset/capture at exact boundaries. It may count prepared statements broader than SELECTs depending on operations; use a datasource proxy/SQL capture when statement classification is needed.

### 34.3. Assert No N+1 Using Reasonable Thresholds

You do not necessarily have to assert exactly 3 queries if provider versions or count queries can vary. You can:

- Assert query count is below a threshold relative to page size.
- Assert query count does not grow linearly from 10 to 50 Orders.
- Assert SQL patterns contain `IN` batches.
- Assert no repeated `SELECT` per Order ID occurs.

### 34.4. Measure Rows and Bytes

Statement count does not reveal row counts or bytes. Use:

- PostgreSQL `EXPLAIN ANALYZE`/`BUFFERS`.
- Driver/database metrics.
- Datasource proxy or JDBC instrumentation.
- APM spans.
- Network/response size metrics.

### 34.5. Test Collection Pagination Warnings

Enable:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

Then run collection-fetch queries with `Pageable`. Tests should fail if code accidentally uses collection-fetch pagination instead of silently loading the whole result set and slicing in memory.

### 34.6. Test with a Cold Persistence Context

Each fetch-strategy test should open a fresh transaction/EntityManager or clear the context before measuring, preventing L1 cache from making query counts artificially low. Control L2/query caches when measuring the cold path.

## 35. Benchmarking: Comparing Three Strategies Fairly

Assume the same API, dataset, organization, and response DTO.

### 35.1. Strategy A — Large JOIN

Measure:

- Single SQL query.
- Actual rows.
- Bytes/result width.
- DB execution time.
- Hibernate hydration time.
- Heap allocations.

### 35.2. Strategy B — Batch Fetch

Measure:

- Root query + number of batched child queries.
- Total child rows.
- Number of proxies/collections initialized.
- Persistence context size.
- Lazy traversal duration.

### 35.3. Strategy C — Multiple DTO Queries

Measure:

- Fixed number of round trips.
- Total rows and bytes.
- CPU/heap for grouping.
- DTO assembly time.
- Consistency/isolation across statements.

### 35.4. Run Cold and Warm

Run multiple iterations after JVM/JIT warm-up while resetting database/cache state appropriately. Record p50, p95, and p99 instead of a single run. Do not use overly small random data as representative.

### 35.5. Increase Concurrency

A query that is fast for a single request can cause contention under 100 concurrent requests. Measure:

- DB CPU/I/O.
- Active/idle pool connections.
- Lock waits.
- Queue time.
- Request latency distribution.
- Throughput and error rate.

## 36. Commonly Related Hibernate Settings

Illustrative properties:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        default_batch_fetch_size: 32
        jdbc:
          batch_size: 50
        order_inserts: true
        order_updates: true
        query:
          fail_on_pagination_over_collection_fetch: true
~~~

Notes:

- `default_batch_fetch_size`: batch fetching for lazy entity/collection loads.
- `jdbc.batch_size`: JDBC statement batching for writes.
- `order_inserts`, `order_updates`: can help group statements by entity/table for batching.
- `fail_on_pagination_over_collection_fetch`: blocks hazardous collection-fetch pagination on supported versions.

This is an example configuration, not a universal optimal setup. Check Hibernate property names and support for your running version.

## 37. Common Mistakes and Resolutions

| Symptom | Common Cause | Resolution |
|---|---|---|
| 1 root query then many identical SELECTs | N+1 from lazy to-one/to-many | JOIN FETCH to-one, batch fetch, or query children by IDs |
| Single SQL query yet endpoint is still slow | Row multiplication, wide rows, heavy sort/hash | Measure actual rows/bytes; split to-many collections |
| Hibernate throws `MultipleBagFetchException` | Simultaneously fetching multiple bag collections | Split queries/batch; do not swap List to Set just to dodge it |
| Page of 20 Orders loads thousands of rows | Pagination over collection fetch | Page IDs first, fetch graph/query children afterward |
| Page query warns of in-memory pagination | Hibernate must slice roots after collection fetch | Enable `fail_on_pagination_over_collection_fetch` |
| Added `DISTINCT` yet still slow | Database still joins and processes duplicate rows | Reduce collection joins, DTO/multi-query |
| Larger batch size yields no speedup | Few proxies accessed or heavy IN query | Measure batch hit rate and batch size |
| Batch fetch still emits many queries | Different association role/type, small batch queue, context/cache | Analyze each association and SQL |
| SUBSELECT loads too many collections | Broad root set; every owner in group affected | Batch fetch or query children by IDs |
| EntityGraph still has N+1 | Provider uses secondary selects or wrong graph | SQL logging and batch fetch/query plan |
| EAGER causes N+1 | EAGER does not imply JOIN | LAZY + use-case-specific fetch plans |
| DTO query still slow | Poor joins/aggregates/indexes | EXPLAIN ANALYZE, selectivity, indexes |
| Stream still consumes high heap | Persistence context/driver buffering retains data | Cursor/fetch size/chunk/clear/DTO |
| `saveAll` does not batch INSERTs | JDBC batching unconfigured or IDENTITY | `jdbc.batch_size`, generator, transaction |
| Test query count lower than production | Warm L1/L2 cache, small fixture | Fresh context, cold cache, large dataset |
| Low query count but high network traffic | Overly wide result set | Projections, drop unnecessary columns/collections |
| Batch fetch exceeds bind limit | Batch size/composite ID too large | Reduce size, chunk, or DB-specific strategy |
| Join query slow only for large tenants | Data skew/cardinality/plan | Benchmark large tenant, statistics, and plan |
| DTO child query returns missing rows | Empty IN list/wrong scope/filter | Handle empty IDs and explicit predicates |
| Multiple queries inconsistent | Different `READ COMMITTED` snapshots | Define isolation/business consistency |

## 38. Practice Exercises

### Exercise A — Intentionally Trigger N+1

1. Create 50 Orders and 50 Customers.
2. Load Orders with one query.
3. Iterate `getCustomer().getName()`.
4. Enable SQL logging and Hibernate Statistics.
5. Determine SELECT count and L1 cache reuse.
6. Explain why query count varies with distinct Customer count.

### Exercise B — JOIN FETCH To-One

1. Write a query fetch-joining Customer.
2. Re-run with the same fixture in a new persistence context.
3. Compare query count and rows.
4. Test inner join vs. left join with a null Customer.
5. Verify SQL does not load unrequested associations.

### Exercise C — Joining To-Many and Row Multiplication

1. Create 8 Items and 3 Shipments per Order.
2. Fetch-join both collections.
3. Calculate expected 24 rows per Order.
4. Compare SQL rows against actual entity/collection counts.
5. Try `DISTINCT` and inspect the execution plan.
6. Try multiple bag collections and observe `MultipleBagFetchException` if applicable to the mapping.

### Exercise D — Batch Fetching

1. Put `@BatchSize(16)` on `Customer`.
2. Put `@BatchSize(16)` on `Order.items`.
3. Load 50 Orders.
4. Access Customer and Items.
5. Observe SQL `IN` queries and batch counts.
6. Vary batch sizes 8, 16, 32, 64 and measure.
7. Test cold/warm caches.

### Exercise E — SUBSELECT

1. Put `@Fetch(FetchMode.SUBSELECT)` on `Items`.
2. Load a page of Orders.
3. Initialize Items for one Order.
4. Observe subselect scope.
5. Compare with batch fetching.
6. Test a large page size while accessing only one collection.

### Exercise F — Safe Pagination

1. Fetch page IDs ordered by `createdAt`/`id`.
2. Fetch Customer for those IDs.
3. Query Items by `orderIds`.
4. Query Shipments by `orderIds`.
5. Assemble DTOs preserving page ID order.
6. Verify count query and empty page handling.
7. Enable `fail_on_pagination_over_collection_fetch`.

### Exercise G — DTO Projections and Aggregates

1. Write an `OrderListRow` projection containing only required API columns.
2. Add `itemCount`/`shipmentCount` via grouped queries or scalar subqueries.
3. Compare against the full entity graph.
4. Measure bytes, rows, heap, and latency.
5. Use `EXPLAIN ANALYZE` to inspect indexes/plans.

### Exercise H — Consistency and Concurrency

1. Query root page in transaction T1.
2. Transaction T2 adds an Item and commits.
3. T1 queries Items.
4. Compare `READ COMMITTED` and `REPEATABLE READ` on PostgreSQL.
5. Decide consistency contracts for list/detail/report views.

### Exercise I — Production-Like Benchmark

1. Seed 100,000 Orders with skewed Item/Shipment cardinalities.
2. Run the three strategies: JOIN, batch fetch, multiple DTO queries.
3. Measure cold/warm caches.
4. Ramp up concurrency.
5. Record p50/p95/p99, DB time, rows, bytes, heap, and pool waits.
6. Select a strategy based on workload and SLAs.

## 39. Fetch Strategy Selection Checklist

1. Does the use case need **entities to mutate** or only **DTOs to read**?
2. How many root rows/pages does the root query return?
3. Are associations to-one or to-many?
4. What are the average and p95/p99 cardinalities of child collections?
5. Will joining multiple collections multiply rows?
6. Will fetching multiple bag collections throw `MultipleBagFetchException`?
7. Is root pagination combined with a collection fetch?
8. Can to-one be JOIN FETCHed while to-many is batch-fetched?
9. Does batch fetch size fit bind limits and access patterns?
10. Does SUBSELECT load collections for too many owners?
11. Does a DTO projection reduce columns/heap better than an entity graph?
12. Do multiple small queries make round trips too expensive?
13. Do root/child queries have proper indexes for `WHERE`/`JOIN`/`ORDER BY`?
14. Does the SQL execution plan show large estimate/actual row mismatches?
15. Are there large payloads, tenant skew, or high row widths?
16. Does the persistence context retain too many managed entities?
17. Do L1/L2/query/application caches skew the benchmark?
18. Are there consistency requirements across statements in a multi-query flow?
19. Must filters/soft-delete/tenant scopes be applied to child queries?
20. Are there native SQL/bulk DML/cache paths bypassing entity fetch plans/filters?
21. Does query count grow linearly with root entity count?
22. Have rows/bytes/latency/heap and DB plans been measured?
23. Have cold/warm caches and concurrent workloads been tested?
24. Has SQL emitted during JSON serialization outside the service been checked?
25. Is the fetch strategy explainable and maintainable per screen/use case?

## 40. Summary: Optimize by Cardinality and Real Data

~~~mermaid
flowchart TD
    A[Identify data needed for use case] --> B{Small to-one needed immediately?}
    B -->|Yes| C[JOIN FETCH / EntityGraph]
    B -->|No| D{Full to-many needed?}
    D -->|No| E[DTO/projection/aggregate query]
    D -->|Yes| F{Small root set, small collection?}
    F -->|Yes| G[Controlled fetch join of one collection]
    F -->|No| H{Many lazy owners with same role?}
    H -->|Yes| I[Batch fetch or SUBSELECT]
    H -->|No| J[Query children separately by root ID set]
    C --> K[Measure rows, bytes, latency, heap, plan]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

Key principles to remember:

1. **N+1 is a problem of round trips growing with root row count**, commonly arising when lazy associations are accessed in loops or serializers.
2. **JOIN FETCH for to-one is usually a good option** when the association is needed immediately and cardinality is bounded.
3. **Joining to-many multiplies rows**; joining two collections multiplies cardinalities together even if Hibernate eventually constructs a single object graph.
4. **DISTINCT does not eliminate join/result-row cost**; it primarily handles root deduplication semantics and may add sort/hash overhead.
5. **Do not paginate directly on a collection fetch join** if accurate root pagination is required. Page IDs first, then fetch associations/DTOs.
6. **Batch fetching reduces N+1 by grouping lazy loads**, yet does not eliminate child rows and still requires tuning batch size per workload.
7. **SUBSELECT fits when many owners from a root query all need the same-role collection**, though it can over-fetch beyond what is needed.
8. **Multiple intentional small queries can outperform one giant JOIN**, especially when fetching multiple to-many associations or DTO lists/reports.
9. **DTO projections reduce entity hydration and excess columns**, yet queries/aggregates still need good plans and indexes.
10. **Read-side batch fetching differs from write-side JDBC batching**; the two mechanisms have separate properties and goals.
11. **Query count alone is insufficient for evaluation**: measure actual rows, bytes, DB execution, hydration, heap, latency, and concurrency.
12. **L1/L2 caches can mask N+1 in tests**; benchmarks must include cold/warm scenarios and controlled persistence contexts.
13. **Multiple queries carry consistency trade-offs**; determine business isolation/snapshot requirements upfront.
14. **Fetch plans should be per use case**: list, detail, export, and dashboard views typically need different datasets.

Bottom line: optimizing Hibernate is not a contest to reduce SQL statements to one. Choose the data retrieval approach that yields **a reasonable number of round trips, minimal redundant rows and bytes, no unnecessary object graphs, accurate pagination, and the right business consistency**. Large JOINs, batch fetching, and multiple small queries are all tools; the best strategy is the one measured on data and load close to production.
