# Pagination with Collection Fetch Joins and the Risk of In-Memory Processing

## 1. Why can a 20-order page load hundreds of thousands of rows?

An admin screen often needs to display the latest orders, each with a few order items. In Hibernate ORM, a developer might naturally write a query:

~~~java
select distinct o
from PurchaseOrder o
left join fetch o.items
order by o.createdAt desc
~~~

Then add pagination via **`setFirstResult()`**, **`setMaxResults()`**, or **`Pageable`**. The intent is to retrieve 20 orders and their items in a single query.

The problem is that **a collection fetch join makes one order appear across multiple SQL rows**. If an order has 5 items, the join result can contain 5 rows for that single order. **`LIMIT 20`** in SQL then limits to 20 joined rows, not 20 complete orders.

If Hibernate applied the limit directly at the database, a page could contain fewer than 20 orders and the last order's collection would be truncated. To avoid returning incomplete collections, Hibernate may **fetch all matching joined rows and apply pagination in memory**. The Java result still has 20 orders, yet the database may have sent hundreds of thousands of rows to the application.

This is an easy-to-miss ORM performance bug: the code looks like it loads one small page, yet actual work is no longer bounded by page size.

### Learning objectives

After this lesson, you will be able to:

1. Explain the difference between paginating **root entities** and paginating **post-join SQL rows**.
2. Recognize how collection fetch joins multiply row counts.
3. Understand Hibernate's warning on pagination over collection fetch and the configuration to turn warnings into early errors.
4. Use the two-step strategy: paginate IDs first, then fetch data for that exact ID set.
5. Choose DTO projections, batch fetching, or subselect fetching when appropriate.
6. Handle count queries, result ordering, large collections, and multiple collections.
7. Avoid pitfalls with `DISTINCT`, `Pageable`, `EntityGraph`, `JOIN FETCH`, and collection filter conditions.
8. Measure SQL row counts, memory, duration, and execution plans to verify pagination is genuinely efficient.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, and PostgreSQL. Warnings, logger names, and detailed behaviors may vary by Hibernate version; verify on your application's exact version.

## 2. What does database pagination mean?

Standard pagination limits the number of rows returned by the database:

~~~sql
SELECT id, created_at, status
FROM purchase_orders
WHERE status = 'CONFIRMED'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;
~~~

With an appropriate index, the database can read rows in the required order and stop once it finds 20 rows. On the next page, `OFFSET 20` skips the first 20 rows and returns the next 20.

In JPA:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select o
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.CONFIRMED)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

For a query that does not multiply root rows, Hibernate can translate the limit into dialect pagination syntax, such as `LIMIT`/`OFFSET` in PostgreSQL.

**Core point:** the rows limited by the database must correspond to the unit the application intends to paginate. When a query selects only `PurchaseOrder`, one SQL row usually corresponds to one order. When a query joins a collection, one order can span multiple SQL rows.

### 2.1. Ordering must be deterministic

Do not paginate using only:

~~~sql
ORDER BY created_at DESC
~~~

if multiple orders share the same timestamp. Add a unique key as a tie-breaker:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Stable ordering reduces duplicate or skipped records across pages when sort values tie. It does not by itself solve concurrent mutations between requests; if the dataset changes while users flip pages, pick suitable consistency semantics.

## 3. Collection fetch joins multiply SQL rows

Suppose there are three orders:

| Order ID | OrderItem count |
|---:|---:|
| 101 | 3 |
| 102 | 1 |
| 103 | 4 |

Query:

~~~sql
SELECT o.id, o.status, i.id, i.product_id, i.quantity
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
ORDER BY o.id;
~~~

can return:

| order_id | item_id | quantity |
|---:|---:|---:|
| 101 | 1 | 2 |
| 101 | 2 | 1 |
| 101 | 3 | 4 |
| 102 | 4 | 1 |
| 103 | 5 | 1 |
| 103 | 6 | 2 |
| 103 | 7 | 1 |
| 103 | 8 | 3 |

Eight SQL rows correspond to three `PurchaseOrder` entities and eight `OrderItem` entities.

Hibernate reads these rows and builds the object graph:

~~~text
PurchaseOrder 101
  items: [1, 2, 3]

PurchaseOrder 102
  items: [4]

PurchaseOrder 103
  items: [5, 6, 7, 8]
~~~

A collection fetch join retrieves both parent and collection in the same query. However, **one root entity can repeat across multiple SQL result rows**.

### 3.1. LIMIT 5 limits joined rows, not parents

If the database executes:

~~~sql
SELECT ...
FROM purchase_orders o
LEFT JOIN order_items i ON i.order_id = o.id
ORDER BY o.id
LIMIT 5;
~~~

the result can be:

| order_id | item_id |
|---:|---:|
| 101 | 1 |
| 101 | 2 |
| 101 | 3 |
| 102 | 4 |
| 103 | 5 |

The application receives three orders, yet Order 103 has only one of its four order items. If Hibernate marked the `items` collection as initialized, code would mistakenly treat it as the complete collection.

This is why an ORM cannot simply push `LIMIT` down into every collection fetch join and treat the result as a valid entity page.

### 3.2. SQL row count can far exceed page size

With one `items` collection, the joined row count is approximately:

~~~text
R = sum over each order of max(1, order's item count)
~~~

`max(1, ...)` reflects `LEFT JOIN`: an order with no items still produces one row with `NULL` item columns.

If a logical page has 20 orders averaging 30 items each, the query can return about 600 SQL rows. If one order contains 5,000 items, even a small page pulls thousands of rows.

Page size limits the number of parents; it **does not limit the number of children per parent**. That is another reason never to fetch an unbounded collection on a list screen.

## 4. What Hibernate does on pagination over a collection fetch join

Consider:

~~~java
List<PurchaseOrder> page = entityManager.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.items
    order by o.createdAt desc, o.id desc
    """, PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

In Hibernate ORM, combining a collection fetch join with `setFirstResult`/`setMaxResults` is a special case. To avoid truncating collections, Hibernate can:

1. Send the join query **with no page limit at the database**.
2. Read and hydrate all matching rows, constructing entities/collections in the persistence context.
3. Deduplicate root entities according to Hibernate's mechanism.
4. Apply offset/limit in memory on the root entity list.

The result may have the right parent count and complete collections, yet query cost is no longer bounded by page size.

### 4.1. Common warning

Hibernate may log a warning like:

~~~text
HHH90003004: firstResult/maxResults specified with collection fetch;
applying in memory
~~~

This is a signal requiring immediate attention. If this log appears on a production endpoint with significant data, the database may be sending huge joined result sets for the application to slice in memory.

### 4.2. Why doesn't Hibernate always apply LIMIT at the DB?

If Hibernate applied `LIMIT` directly to joined rows, a parent's collection could be incomplete. The ORM must protect the semantics of the entity graph the query requested.

Think of the trade-off:

- **Paginating SQL rows:** easy for the database, yet risks dropping children from a parent.
- **Paginating root entities after hydration:** guarantees complete collections, yet can read far too much data.

Hibernate chooses to protect collection completeness by performing pagination in memory in this scenario. This behavior should be caught and avoided on large queries.

### 4.3. Fail-fast configuration

In Spring Boot:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        query:
          fail_on_pagination_over_collection_fetch: true
~~~

Or equivalent property configuration:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

When enabled, Hibernate throws an exception instead of silently paginating collection fetch joins in memory (for cases detected by this check). This is valuable in dev/test environments and is often worth enabling in production so broken queries surface early instead of silently generating heavy load.

The setting name is Hibernate-specific, not a portable JPA property. Verify against the Hibernate version your application runs.

**Fail-fast configuration does not fix the query.** It turns a hidden performance hazard into an explicit error so developers replace it with an appropriate fetch/pagination strategy.

## 5. Common Spring Data JPA example

A repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.items
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """)
    Page<PurchaseOrder> findPageWithItems(
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
~~~

This method looks reasonable yet has a flaw: `Pageable` requests root pagination while the collection fetch join multiplies SQL rows. Hibernate may have to paginate in memory.

Adding `distinct` does not fix this. `DISTINCT` can clarify JPQL result semantics and deduplicate root entities along certain execution paths, yet rows with different `item_id` values remain distinct at the SQL level. The database cannot collapse them into a single parent row while still returning every item's columns.

### 5.1. Page also has a count query

Spring Data `Page` normally needs:

1. A query fetching page content.
2. A query counting total matching elements to compute `totalElements` and `totalPages`, unless the framework can infer it from the content.

Never put a collection fetch join inside the count query. Counts must count parents, not joined rows:

~~~java
@Query(
    value = """
        select o from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
    countQuery = """
        select count(o) from PurchaseOrder o
        where o.status = :status
        """
)
Page<PurchaseOrder> findPage(
    @Param("status") OrderStatus status,
    Pageable pageable
);
~~~

This query safely paginates at the root because it does not fetch collections. You can load `items` afterwards via batch fetching or a detail query by ID list.

### 5.2. Slice when total page count is unneeded

If the UI only needs a "Next page" or "Load more" button, `Slice` can avoid the total count query. However, `Slice` **does not make collection fetch joins safe**: row multiplication still remains. Pair `Slice` with root queries or DTO projections, rather than using it to hide warnings.

## 6. Recommended strategy: paginate IDs first, fetch collections afterwards

A common way to retrieve a page of parents with collections is using **two queries**:

1. The first query fetches only the IDs for the exact page of `PurchaseOrder`s, applying `LIMIT`/`OFFSET` at the database.
2. The second query fetches the `PurchaseOrder`s whose IDs belong to that page and fetch-joins the `items` collection, **with no pagination on the second query**.

Because the second query is bounded strictly to the page's ID set, Hibernate can fully load collections without scanning all matching orders.

~~~mermaid
flowchart TD
    A[Receive Pageable] --> B[Query 1: select 20 Order IDs + sort order]
    B --> C[Database applies LIMIT/OFFSET]
    C --> D{Any IDs?}
    D -->|No| E[Return empty page]
    D -->|Yes| F[Query 2: fetch Orders + Items by IDs]
    F --> G[Map results by ID]
    G --> H[Restore Query 1 ordering]
    H --> I[Return Page / DTO]
~~~

### 6.1. Repository with ID query

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o.id
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """)
    List<Long> findPageIds(
        @Param("status") OrderStatus status,
        Pageable pageable
    );

    @Query("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.items
        where o.id in :ids
        """)
    List<PurchaseOrder> findWithItemsByIdIn(
        @Param("ids") Collection<Long> ids
    );

    @Query("""
        select count(o)
        from PurchaseOrder o
        where o.status = :status
        """)
    long countByStatus(@Param("status") OrderStatus status);
}
~~~

These are methods in the same repository; import `Collection`, `List`, `Long`, `Pageable`, `Query`, and `Param`. The second query takes no `Pageable`. Because the ID list is already bounded, the number of fetched parents is bounded to the page.

### 6.2. Service executing the two steps

~~~java
@Service
public class PurchaseOrderQueryService {
    private final PurchaseOrderRepository orders;

    public PurchaseOrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public Page<PurchaseOrder> findPageWithItems(
            OrderStatus status, Pageable pageable) {

        List<Long> ids = orders.findPageIds(status, pageable);
        if (ids.isEmpty()) {
            return new PageImpl<>(
                List.of(), pageable, orders.countByStatus(status));
        }

        List<PurchaseOrder> fetched = orders.findWithItemsByIdIn(ids);
        Map<Long, PurchaseOrder> byId = fetched.stream()
            .collect(Collectors.toMap(
                PurchaseOrder::getId,
                Function.identity()
            ));

        List<PurchaseOrder> ordered = ids.stream()
            .map(byId::get)
            .filter(Objects::nonNull)
            .toList();

        long total = orders.countByStatus(status);
        return new PageImpl<>(ordered, pageable, total);
    }
}
~~~

This example requires importing `Page`, `PageImpl`, `Pageable`, `Map`, `Collectors`, `Function`, `Objects`, and `List`. It highlights three points:

- The ID query paginates at the database.
- The fetch query has no pagination and retrieves only selected parents.
- The `IN` query result does not guarantee preserving the input ID order, so the service restores ordering via a map.

**In real applications**, decide whether a separate count query is needed; `PageableExecutionUtils` or `Slice` can avoid counting when unnecessary. Additionally, if a parent is deleted between the two queries, the fetch query can return fewer IDs. `READ COMMITTED` isolation allows data to change between two statements; choose appropriate semantics and handle missing IDs per business rules.

### 6.3. Why should both run in the same transaction?

Both queries should generally run in the same service transaction for a consistent persistence context and to avoid detached entity graphs between reads. However, **being in the same transaction does not automatically provide the same snapshot at every isolation level**:

- PostgreSQL `READ COMMITTED` creates a snapshot per statement; data can change between the ID query and the fetch query.
- `REPEATABLE READ` maintains a more consistent transaction snapshot, trading off concurrency/MVCC behavior.
- Pessimistic locking may be needed if business rules require parents not be modified/deleted during the read.

For standard list screens, tolerating slight concurrent drift between two queries is usually acceptable. For reports requiring a consistent snapshot, clearly define requirements and choose the appropriate isolation/read strategy.

### 6.4. Do not fetch unnecessary collections

If the list only needs item count and total amount, use a projection/aggregate instead of fetching all `OrderItem`s:

~~~java
public record OrderListRow(
    Long id,
    Instant createdAt,
    OrderStatus status,
    Long itemCount,
    BigDecimal totalAmount
) {}
~~~

Aggregate queries can use `GROUP BY` or correlated subqueries depending on schema. Example:

~~~java
@Query("""
    select new com.example.shop.dto.OrderListRow(
        o.id,
        o.createdAt,
        o.status,
        count(i.id),
        coalesce(sum(i.quantity * i.unitPrice), 0)
    )
    from PurchaseOrder o
    left join o.items i
    where o.status = :status
    group by o.id, o.createdAt, o.status
    order by o.createdAt desc, o.id desc
    """)
Page<OrderListRow> findOrderRows(
    @Param("status") OrderStatus status,
    Pageable pageable
);
~~~

This is a JPQL DTO example; depending on database/provider, the `coalesce` expression / `sum` return type may need adjustment to match the record constructor. Because the query uses `GROUP BY` on parent, inspect the SQL pagination and count query generated by Spring Data; supply an explicit `countQuery` if needed. If you only need a list, do not construct a full entity graph.

## 7. Another alternative: batch fetching for LAZY collections

You do not always need a fetch join. One option is loading a page of `PurchaseOrder`s first, then letting Hibernate load collections in batches as the application accesses them.

### 7.1. @BatchSize on collections

~~~java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 25)
private List<OrderItem> items = new ArrayList<>();
~~~

When code accesses `getItems()` on managed parents, Hibernate can combine uninitialized collection owners into one or more batched `SELECT`s rather than a separate `SELECT` per parent.

### 7.2. Application-wide default configuration

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        default_batch_fetch_size: 25
~~~

Or:

~~~properties
hibernate.default_batch_fetch_size=25
~~~

Batch fetching eliminates N+1 in many cases, though it does not guarantee strictly one query. Hibernate may issue multiple batches depending on parent count, pending IDs, and database/driver bind parameter limits.

### 7.3. Batch fetching does not multiply parent rows like fetch joins

Page query:

~~~sql
SELECT id, created_at, status
FROM purchase_orders
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Then Hibernate can load items:

~~~sql
SELECT *
FROM order_items
WHERE order_id IN (?, ?, ..., ?);
~~~

The parent page stays bounded at the database; child rows are fetched in one or a few batched queries. There is no `parent × child` multiplication inside the root query's result set.

### 7.4. Batch size does not limit child count per parent

If one of the 20 orders has 50,000 items, batch fetching still loads all 50,000 items for that parent when its collection is accessed. Batch size bounds **how many owners are grouped in a single collection fetch**, not how many elements live inside each collection.

For extremely large collections, paginate `OrderItem` in a dedicated query:

~~~java
Page<OrderItem> findByOrderIdOrderById(
    Long orderId, Pageable pageable);
~~~

Do not force an order list screen to load all lines of an order containing tens of thousands of details.

## 8. SUBSELECT fetching: loading collections for already-loaded parents

Hibernate supports `FetchMode.SUBSELECT` for certain collection relationships:

~~~java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderItem> items = new ArrayList<>();
~~~

When one collection in a parent group initializes, Hibernate can use a subselect based on the query that loaded those owners in the persistence context to load collections for that group. Exact SQL shape depends on the query and Hibernate version.

**Benefit:** reduces individual `SELECT`s per collection owner.

**Limitations:**

- Does not replace parent pagination at the database.
- Can load collections for the entire previously queried parent group, depending on subselect scope.
- Unsuitable if collections are huge or the parent set is unbounded.
- Requires inspecting actual SQL, especially if the persistence context already holds parents from prior queries.

Batch fetching and subselect fetching are distinct strategies. Choose based on access patterns, group size, and collection element counts.

## 9. EntityGraph does not make pagination issues disappear

Spring Data JPA allows:

~~~java
@EntityGraph(attributePaths = "items")
Page<PurchaseOrder> findByStatus(
    OrderStatus status, Pageable pageable);
~~~

`EntityGraph` is a way to describe a fetch plan. If an attribute path is a collection, the provider may implement it using a join fetch or corresponding load strategy. When a query paginates roots while fetching a collection via join, row multiplication and in-memory pagination risks can still arise.

Therefore:

- `EntityGraph` with only to-one associations is much less prone to row multiplication.
- `EntityGraph` with collections requires checking SQL and pagination warnings.
- Do not treat `EntityGraph` as a bypass for collection fetch join rules.
- Enable `fail_on_pagination_over_collection_fetch` to catch cases Hibernate detects.

## 10. To-one fetch joins are generally safer than collection fetch joins

Relationship:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

In terms of cardinality, each `PurchaseOrder` references at most one `Customer`. A fetch join:

~~~java
select o
from PurchaseOrder o
join fetch o.customer
order by o.createdAt desc, o.id desc
~~~

does not multiply parent rows like a collection join, provided mappings/constraints ensure the to-one relationship is genuinely many-to-one or one-to-one in the schema. Thus, root pagination with a to-one fetch join can usually execute at the database.

Be cautious, however, if a `OneToOne` mapping lacks expected uniqueness/FKs or the query also adds a collection fetch join. Even one collection fetch join in a query can push it into pagination-over-collection-fetch territory.

### 10.1. Combining to-one and collections

~~~java
select distinct o
from PurchaseOrder o
join fetch o.customer
left join fetch o.items
~~~

Fetching `customer` causes no extra duplication since it is to-one, yet `items` still makes an order span multiple SQL rows. A to-one fetch join does not "rescue" collection pagination.

## 11. Fetching multiple collections simultaneously: Cartesian multiplication

Suppose `PurchaseOrder` has:

- `items`: averaging 5 elements.
- `payments`: averaging 2 elements.
- `shipments`: averaging 1 element.

Query:

~~~java
select distinct o
from PurchaseOrder o
left join fetch o.items
left join fetch o.payments
left join fetch o.shipments
~~~

For each parent, SQL row count can approximate:

~~~text
max(1, itemCount)
× max(1, paymentCount)
× max(1, shipmentCount)
~~~

For example, an order with 5 items, 2 payments, and 1 shipment can produce **10 SQL rows** for one order. With 20 similar orders, the query returns roughly 200 joined rows; with larger collections, row counts grow as a product, not a sum.

### 11.1. MultipleBagFetchException

Hibernate may throw **`MultipleBagFetchException`** when fetching multiple bag collections in one query. A bag is typically a `List`-typed collection without an order column and with semantics allowing duplicates. This signals that the mapping/query requests a join prone to severe data multiplication.

Switching `List` to `Set` just to dodge the exception **is not a general solution**:

- Cartesian multiplication still occurs in SQL.
- `Set` has different semantics from `List`/bag.
- Entity `equals()`/`hashCode()` can break if poorly designed.
- Duplicate data or meaningful ordering may be mishandled.

### 11.2. Splitting fetches into multiple queries

A typically manageable strategy:

1. Fetch a page of `PurchaseOrder` IDs.
2. Fetch `items` for those IDs.
3. Fetch `payments` for those IDs in another query or batch.
4. Fetch `shipments` when the use case needs them.
5. Map DTOs inside the transaction.

Multiple queries can outperform one massive join query by avoiding row products and cutting repeated parent data. Measure total round-trips and bytes transferred; do not optimize purely on SQL statement count.

## 12. Filtering collections during fetch joins can create incomplete collections

A deceptive query:

~~~java
select distinct o
from PurchaseOrder o
join fetch o.items i
where i.status = :itemStatus
~~~

The intent may be "find orders having at least one item in status X". Yet the join fetch is also applying a filter on items. The `o.items` collection may be initialized with only items matching the filter, even while the application assumes the collection represents all items.

If you need to filter parents by child conditions while still fetching **the complete collection**, use `EXISTS` to filter parents and fetch the collection separately:

~~~java
select distinct o
from PurchaseOrder o
left join fetch o.items
where exists (
    select 1
    from OrderItem i
    where i.order = o
      and i.status = :itemStatus
)
~~~

This query still has a collection fetch join and therefore still should not be combined directly with large pagination. It only illustrates the difference between parent selection predicates and the fetched collection. For paginated lists, place `EXISTS` in the ID query, then fetch collections in step two.

## 13. Two phases in detail: Page IDs and fetch graph

For an admin screen, we can define a DTO:

~~~java
public record OrderListItem(
    Long id,
    Instant createdAt,
    OrderStatus status,
    String customerName,
    long itemCount
) {}
~~~

### 13.1. Phase 1: fetching IDs and count

~~~java
@Query("""
    select o.id
    from PurchaseOrder o
    where o.status = :status
      and exists (
          select 1
          from OrderItem i
          where i.order = o
            and i.quantity >= :minimumQuantity
      )
    order by o.createdAt desc, o.id desc
    """)
List<Long> findMatchingIds(
    @Param("status") OrderStatus status,
    @Param("minimumQuantity") int minimumQuantity,
    Pageable pageable
);

@Query("""
    select count(o)
    from PurchaseOrder o
    where o.status = :status
      and exists (
          select 1
          from OrderItem i
          where i.order = o
            and i.quantity >= :minimumQuantity
      )
    """)
long countMatching(
    @Param("status") OrderStatus status,
    @Param("minimumQuantity") int minimumQuantity
);
~~~

This phase paginates parent IDs without joining children into multiple result rows. `EXISTS` only checks whether a matching child exists, so it does not multiply parent rows in the result set.

### 13.2. Phase 2: fetching the needed data slice

~~~java
@Query("""
    select distinct o
    from PurchaseOrder o
    join fetch o.customer
    left join fetch o.items
    where o.id in :ids
    """)
List<PurchaseOrder> fetchPageGraph(
    @Param("ids") Collection<Long> ids
);
~~~

Do not pass `Pageable` to this query. It takes only the IDs of the current page. If an order has too many items, consider not fetching `items` here and querying an aggregate or child page separately instead.

### 13.3. Mapping to DTO instead of returning entities

~~~java
@Transactional(readOnly = true)
public Page<OrderListItem> search(
        OrderStatus status, int minimumQuantity, Pageable pageable) {

    List<Long> ids = repository.findMatchingIds(
        status, minimumQuantity, pageable);
    long total = repository.countMatching(status, minimumQuantity);

    if (ids.isEmpty()) {
        return new PageImpl<>(List.of(), pageable, total);
    }

    List<PurchaseOrder> graph = repository.fetchPageGraph(ids);
    Map<Long, PurchaseOrder> byId = graph.stream()
        .collect(Collectors.toMap(
            PurchaseOrder::getId, Function.identity()));

    List<OrderListItem> content = ids.stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .map(order -> new OrderListItem(
            order.getId(),
            order.getCreatedAt(),
            order.getStatus(),
            order.getCustomer().getName(),
            order.getItems().size()
        ))
        .toList();

    return new PageImpl<>(content, pageable, total);
}
~~~

Code requires importing the DTO, `Page`/`PageImpl`/`Pageable`, `Map`, `Collectors`, `Function`, and `Objects`. This illustrates a read-only transaction; handle parents disappearing between the two queries according to chosen semantics.

If only `itemCount` is needed, **fetching all items is wasteful**. Replace the second query with an aggregate projection retrieving counts, or store a consistently updated summary value if workload requires it. DTOs prevent leaking entity graphs out of services and prevent lazy SQL during JSON serialization.

## 14. When collections are very large: paginate children independently

An order can have tens of thousands of lines from imports or detailed history. In that case, do not load all items simply because the parent is displayed.

APIs can be split:

~~~text
GET /orders?page=0&size=20
GET /orders/9001/items?page=0&size=50
~~~

Repository:

~~~java
public interface OrderItemRepository
        extends JpaRepository<OrderItem, Long> {

    Page<OrderItem> findByOrderIdOrderById(
        Long orderId, Pageable pageable);
}
~~~

The service only verifies order existence/access permissions and returns the item page. This puts independent limits on both parent and child.

If the UI needs counts/total amounts, use an aggregate query instead of loading the entire collection:

~~~java
@Query("""
    select count(i)
    from OrderItem i
    where i.order.id = :orderId
    """)
long countItems(@Param("orderId") Long orderId);
~~~

A collection is a domain relationship; that does not mean every use case must load all of its elements into memory.

## 15. Offset pagination vs. keyset pagination

Even after removing collection fetch joins, large `OFFSET`s can be expensive:

~~~sql
SELECT id, created_at, status
FROM purchase_orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 200000;
~~~

The database may have to scan/skip many rows before returning a deep page, depending on indexes and execution plans.

### 15.1. Keyset by ID

If ordering is strictly by ID:

~~~sql
SELECT id, created_at, status
FROM purchase_orders
WHERE id < :lastSeenId
ORDER BY id DESC
LIMIT 20;
~~~

This is keyset/cursor pagination. Each request supplies the last key from the prior page. The query does not have to skip all rows from previous pages.

### 15.2. Keyset by timestamp and ID

With `created_at DESC, id DESC` ordering, the next-page predicate:

~~~sql
SELECT id, created_at, status
FROM purchase_orders
WHERE (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

PostgreSQL supports row-value comparisons for matching types. JPQL can express the equivalent using:

~~~java
where o.createdAt < :lastCreatedAt
   or (o.createdAt = :lastCreatedAt and o.id < :lastId)
~~~

### 15.3. Combining keyset with collection fetches

Keyset fixes `OFFSET` cost in the parent-selection query; it **does not make collection fetch joins safe if the final query still paginates over the join**.

Right combination:

1. Keyset query retrieves IDs for the next 20 parents.
2. Second query fetches the graph by IDs, without pagination.
3. Restore order from the ID query.
4. Build the next-page cursor from the last element.

With continuously changing data, keyset is generally more stable than `OFFSET`, though you must define how records inserted/updated with sort keys before or after the cursor are handled.

## 16. Count queries must not count joined rows instead of parents

Suppose you have:

| Order | Item count |
|---|---:|
| A | 3 |
| B | 2 |
| C | 1 |

`COUNT(*)` over a join with `order_items` can return 6, while the order count is 3.

If a query filters using a join:

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id
WHERE i.quantity > 0;
~~~

this counts joined rows, not unique orders. To count parents:

~~~sql
SELECT COUNT(DISTINCT o.id)
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id
WHERE i.quantity > 0;
~~~

Or use `EXISTS`:

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
WHERE EXISTS (
    SELECT 1
    FROM order_items i
    WHERE i.order_id = o.id
      AND i.quantity > 0
);
~~~

With Spring Data `Page`, `countQuery` should be defined explicitly for complex queries. Never copy collection fetch joins into count queries. `COUNT(DISTINCT ...)` can be correct yet still carry high sort/hash cost; `EXISTS` is often clearer when checking mere existence.

## 17. DISTINCT in JPQL is not a free data-reduction trick

In the query:

~~~java
select distinct o
from PurchaseOrder o
left join fetch o.items
~~~

`DISTINCT` expresses that JPQL results should not contain duplicate root entities. However:

- SQL rows containing differing `OrderItem` columns remain distinct.
- The database may perform `DISTINCT`/unique processing across full rows if SQL `DISTINCT` is rendered.
- Hibernate ORM 6 automatically removes duplicate root entities from collection fetch join results via Hibernate's mechanism; in many cases `distinct` is unnecessary solely to deduplicate root objects.
- JPQL portability and provider behavior must be weighed if code runs across multiple JPA providers/versions.

`DISTINCT` **does not turn a collection join into one row per parent**, does not reduce children needing hydration, and does not fix in-memory pagination. Use it for required result semantics, not as a performance fix.

## 18. EntityGraph, fetch profiles, and query methods must be checked with SQL

There are multiple ways to ask Hibernate to load associations:

- JPQL/HQL `JOIN FETCH`.
- JPA `EntityGraph`.
- Hibernate fetch profiles.
- `@BatchSize` / default batch fetch size.
- `FetchMode.SUBSELECT`.
- `EAGER` mappings (avoid enabling indiscriminately).

They describe or influence the fetch plan, yet resulting SQL depends on provider, dialect, association, and query. For a collection, if the final fetch plan creates a join multiplying parents, pagination issues can still occur.

### 18.1. To-one and to-many differ

| Association | Cardinality | Typical effect on join fetch |
|---|---|---|
| `ManyToOne` | At most one target per parent | Does not multiply parents if FK/mapping valid |
| `OneToOne` | At most one target per parent | Usually does not multiply parents if uniqueness holds |
| `OneToMany` | Many children per parent | Multiplies parents by child count |
| `ManyToMany` | Many targets per parent | Multiplies parents by link count |

### 18.2. Do not set EAGER to dodge LazyInitializationException

If a collection is accessed after `EntityManager` closes, `LazyInitializationException` can appear. Turning all collections `EAGER` just to avoid this error forces every query to load unneeded collections and creates more N+1 / Cartesian multiplication.

Pick fetch plans at the use case:

- Lists: DTOs/projections and aggregates.
- Single order detail: targeted fetch graph.
- Multi-order parent page: query IDs then fetch bounded graph or batch fetch.
- Extremely large collections: separate child page.

## 19. Indexes supporting parent pagination queries

Example query:

~~~sql
SELECT id
FROM purchase_orders
WHERE status = 'CONFIRMED'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

A potentially suitable index:

~~~sql
CREATE INDEX idx_orders_status_created_id
ON purchase_orders(status, created_at DESC, id DESC);
~~~

Second collection fetch query:

~~~sql
SELECT *
FROM order_items
WHERE order_id IN (...);
~~~

can benefit from:

~~~sql
CREATE INDEX idx_order_items_order_id
ON order_items(order_id);
~~~

Indexes should be chosen based on cardinality, query frequency, write ratio, and execution plans. Indexes do not reduce the number of items that must be returned; if a page contains an order with 50,000 items, the child query still must read 50,000 rows when all are requested.

## 20. Measuring whether pagination actually runs at the database

### 20.1. Enable Hibernate SQL logging

In dev/test environments:

~~~yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Bind parameter loggers can expose sensitive data; enable only in safe environments and briefly.

When inspecting paginated queries, look for:

- Does the first SQL query contain `LIMIT`/`OFFSET` or dialect-equivalent pagination syntax?
- If there is a collection fetch join, does Hibernate emit warning `HHH90003004`?
- Is a query retrieving all joined rows with no database limit?
- Is there an extra count query?
- Are many lazy N+1 queries firing after returning the list?

### 20.2. Hibernate Statistics

~~~java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics statistics = sessionFactory.getStatistics();

long statementsBefore = statistics.getPrepareStatementCount();
long loadsBefore = statistics.getEntityLoadCount();

// Run a single pagination use case.

long statementDelta =
    statistics.getPrepareStatementCount() - statementsBefore;
long entityLoadDelta =
    statistics.getEntityLoadCount() - loadsBefore;
~~~

Statistics are cumulative counters on `SessionFactory`. Before/after subtraction is meaningful only in isolated tests where no concurrent requests increment counters. `entityLoadCount` and statement count do not replace measuring actual SQL row counts.

### 20.3. PostgreSQL EXPLAIN ANALYZE

Grab Hibernate-generated SQL and matching parameters, then inspect the plan:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, o.created_at, o.status
FROM purchase_orders o
WHERE o.status = 'CONFIRMED'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

Inspect:

- Index Scan vs. Seq Scan.
- Actual rows and loops.
- Whether sorting occurs and spills to disk.
- Shared hit/read buffers.
- Execution time.

`EXPLAIN ANALYZE` actually executes the `SELECT`; run only in appropriate environments and datasets. For collection join queries, compare actual join rows against final parent count. If a 20-parent page causes the DB to return 40,000 joined rows, that is a clear sign to revise the fetch plan.

### 20.4. Measuring heap and hydrated entity count

A query may be a single prepared statement yet hydrate tens of thousands of entities. Track:

- Heap before/after query and after GC.
- Entity load count.
- Number of `OrderItem`s initialized.
- Query duration and mapping/serialization time.
- Bytes returned from database/driver if observability tools support it.

Do not assume "one SQL query is fast" or "20 root entities means only 20 objects". Collection fetches can create huge numbers of child objects and metadata in the persistence context.

## 21. Regression testing for collection pagination

A useful integration test should create data with uneven child distributions:

| Order | Item count |
|---|---:|
| A | 1 |
| B | 2 |
| C | 30 |
| D | 0 |
| E | 100 |

Then:

1. Query a page of 2 parents with a collection fetch join.
2. Observe warning logs or the fail-fast exception when configured.
3. Run the ID-first then fetch-by-IDs strategy.
4. Assert parent count matches page size (when enough data exists).
5. Assert each collection contains its exact DB child count.
6. Assert parent ordering matches the initial ID query.
7. Count hydrated rows/entities to see the cost difference.

### 21.1. Test skeleton

~~~java
@SpringBootTest
class PurchaseOrderPaginationTest {
    @Autowired PurchaseOrderQueryService queryService;
    @Autowired TestEntityManager testEntityManager;

    @Test
    void idFirstPaginationReturnsCompleteCollections() {
        // Arrange:
        // - Create multiple Orders with varying item counts, including one Order with a large collection.
        // - Flush fixture data.
        // Act:
        // - Fetch page IDs then fetch graph by IDs.
        // Assert:
        // - Parent count matches page size.
        // - Item counts per parent match DB.
        // - Parent ordering matches createdAt DESC, id DESC.
    }
}
~~~

This is a guiding skeleton; add fixture setup, imports, and real data. For Hibernate fail-fast, add a dedicated test expecting an exception for paginated collection fetch queries. Depending on how Spring Data executes it, the exception may be wrapped in a data access exception.

### 21.2. Tests must observe the database / a fresh context

After setting up fixtures or running queries, call `flush()` and `clear()` as needed, or open a new transaction to verify data. If a test reads collections still sitting in the first-level cache, it may inspect objects already in memory rather than proving the query loaded full data from the database.

## 22. Common errors and fixes

| Symptom | Cause | Solution |
|---|---|---|
| Page 20 yet SQL returns tens of thousands of rows | Collection fetch join causes in-memory pagination | Page IDs first, fetch collections by ID |
| Hibernate warns `HHH90003004` | Pagination combined with collection fetch | Enable `fail_on_pagination_over_collection_fetch` and fix query |
| `distinct` still fails to shrink data noticeably | Child rows have differing values so SQL rows stay distinct | Change fetch strategy; do not rely on `DISTINCT` |
| Page returns fewer parents than expected when `LIMIT` applies on join | `LIMIT` slices child rows before reaching enough parents | Never paginate directly over collection joins |
| Last parent's collection is truncated | SQL row-level pagination | Fetch complete collections in a second query |
| `Page` runs two queries, count query is wrong | Count join counts child rows or complex count query | Write parent `countQuery` using `EXISTS` or `count(distinct ...)` |
| `MultipleBagFetchException` | Fetching multiple bag collections at once | Split fetches into multiple queries or use batch fetching |
| Switched `List` to `Set` yet query stays slow | Cartesian multiplication remains | Reduce joined collections, split queries |
| `EntityGraph` still triggers warning | `EntityGraph` requests collection fetch | Inspect SQL; use ID-first / DTO / batching |
| N+1 after fetching root page | Accessing `LAZY` collection per parent | `@BatchSize` / default batch or `SUBSELECT` |
| One parent with a giant collection causes OOM | Batch fetch still loads all children of that parent | Paginate children separately or aggregate |
| ID query and fetch graph produce different order | `IN` does not preserve input order | Restore order using a map by ID |
| Two queries in ID-first see different data | Data mutated between statements / isolation | Choose suitable semantics, snapshot/locks |
| Deep `OFFSET` pages are slow | Database skips many rows | Keyset pagination |
| One SQL query yet heap spikes sharply | Many entities/collections hydrated | DTO/projection; measure entity loads and row counts |

## 23. Strategy guide by screen

| Use case | Usually suitable strategy |
|---|---|
| Order list showing only ID, date, status, total amount | DTO projection on root, aggregated if needed |
| Order list needing customer name (to-one) | Customer fetch join or DTO projection |
| Order page needing all items, moderately sized collections | Two-phase: page IDs then fetch items by ID |
| Order page needing a few aggregate attributes of items | Aggregate DTO without loading entire collections |
| Detail of a single order with moderate items | Collection fetch join in an unpaginated query |
| Detail of a single order with tens of thousands of items | Separate child page; never fetch all |
| Parent page where code accesses collections across many parents | Batch fetching or `SUBSELECT`; measure queries |
| List with multiple independent collections | Separate queries per collection or separate DTOs |
| History of millions of records with very deep pages | Keyset/cursor pagination |
| Report needing a consistent snapshot | Define isolation/read model and query projection |

## 24. Process for designing a paginated query with collections

When writing a repository method, follow this order:

1. **Define the pagination unit:** parent or child? Page of 20 `PurchaseOrder`s differs from Page of 20 `OrderItem`s.
2. **List data actually needed for display:** root fields, to-one, child counts, or full collections?
3. **Estimate cardinality:** how many children per parent; are there outlier parents with huge collections?
4. **Choose the first query:** page root IDs or DTO, with stable ordering and accurate count.
5. **Choose fetching for related data:** to-one join, ID-first collection fetch, batch/subselect, or separate child query.
6. **Preserve page order:** `IN` queries do not guarantee ordering; map by ID.
7. **Set transaction boundaries:** decide whether data drift between queries is acceptable or snapshot/locks are needed.
8. **Enable fail-fast:** prevent pagination over collection fetches from silently reaching production.
9. **Measure SQL and heap:** confirm the database applies `LIMIT` on the parent query and joined rows stay bounded.
10. **Test complete collections:** use skewed cardinality data, not tests where every parent has one child.

## 25. Comprehensive practice exercise

Build a Spring Boot + Hibernate + PostgreSQL application with entities:

- `PurchaseOrder` with `createdAt`, `status`, `customer`.
- `OrderItem` with `order`, `product`, `quantity`, `unitPrice`.
- `Payment` and `Shipment` as two other collections on `PurchaseOrder`.

### Exercise A — Observing in-memory pagination

1. Create 100 orders with varied `OrderItem` counts: orders with 0, 1, 5, 30, and 1,000 items.
2. Write a `Page<PurchaseOrder>` query with `left join fetch o.items`.
3. Observe warning `HHH90003004`, SQL, and returned row counts.
4. Enable `hibernate.query.fail_on_pagination_over_collection_fetch=true` and verify the query is rejected.
5. Record heap and entity load count for page sizes 10 and 20.

### Exercise B — Fixing with two phases

1. Write a query fetching IDs filtered by `status` and ordered by `createdAt DESC, id DESC`.
2. Write a query fetching items by ID, with no pagination.
3. Restore ID order from the first query.
4. Write a count query counting parents, not items.
5. Verify every parent's collection in the page is complete.

### Exercise C — Comparing fetch strategies

Run the same page using:

- ID-first + collection fetch.
- Root page + `@BatchSize`.
- Root page + `FetchMode.SUBSELECT`.
- DTO projection retrieving only item count and total amount.

Record statement counts, SQL rows, entity loads, heap, and p95 query time. Never judge by statement count alone; one giant join query can cost more than three small queries.

### Exercise D — Multiple collections

1. Try fetching `items` and `payments` simultaneously.
2. Observe Cartesian multiplication or `MultipleBagFetchException`.
3. Split into two queries by ID.
4. Compare total rows and bytes transferred.
5. Do not convert `List` collections to `Set` without verifying semantics and equality.

### Exercise E — Keyset and changing data

1. Create thousands of orders with duplicate timestamps.
2. Paginate using `OFFSET` and using keyset `(createdAt, id)`.
3. While flipping pages, insert a new order and update an old order.
4. Observe duplicate/skipped records under each semantics.
5. Pick the cursor contract fitting the screen.

## 26. Principles to remember

Collection fetch joins are useful for loading parents and children in a single query, especially on single-entity detail pages. Yet when combined with pagination, remember:

1. **One parent has multiple SQL rows** after a collection join.
2. `LIMIT`/`OFFSET` on joined rows does not equal limiting complete parents.
3. Hibernate may paginate in memory to avoid truncated collections, loading excessive rows and entities.
4. `DISTINCT` does not eliminate row multiplication when child columns differ.
5. `Pageable`, `Slice`, or `EntityGraph` do not automatically make collection fetch joins safe.
6. **Page IDs first, fetch the graph by IDs afterwards** is a controllable strategy; the second query applies no pagination.
7. Batch fetching, `SUBSELECT`, and DTO projections may fit better depending on data to load.
8. Joining multiple collections can cause Cartesian multiplication or `MultipleBagFetchException`.
9. Extremely large collections need separate pagination or aggregate queries.
10. Verify with SQL logs, actual rows, execution plans, heap, and integration tests with realistic cardinality.

A small page is only truly small when **the database limits the exact parent set before loading collections**. Let the page query decide which root entities to display, then load only the related data needed for that set. This keeps collections complete, avoids in-memory processing of entire results, and keeps query costs predictable as data grows.
