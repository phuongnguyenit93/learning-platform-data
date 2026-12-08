# Reading Data for Display Needs and Avoiding Redundant Queries

In a web application following the **MODEL_VIEW_CONTROLLER (MVC)** architecture, a read request typically starts at the Controller, passes through the application layer or a query service, accesses a repository and database, and then maps the data into a ViewModel for the View to render. This structure separates business logic, delivery, and UI. However, if every screen loads full entities along with all of their relationships, the application may execute many unnecessary queries, fetch too many columns, or allocate far more data than needed for display.

**Reading data for display needs** means identifying exactly what data a screen or use case requires, then designing queries and projections to fetch only that portion. The goal is not to reduce query counts at all costs. The goal is to minimize total read cost: number of round trips, bytes transferred, ORM hydration work, memory, CPU, and View rendering time, while preserving application semantics and consistency.

This lesson covers designing queries per MVC use case, using projections/DTOs, recognizing N+1 issues, choosing suitable fetch plans, safe pagination, controlling lazy loading, and measuring redundant queries. Examples use Java and Spring Data JPA/Hibernate for illustration; the principles apply equally to other ORMs and repositories.

## 1. Start from the Screen's Needs

Before writing repository queries, identify what the View must display and what users can do with that data.

For example, an order list page may only need:

- Order number.
- Customer name.
- Creation date.
- Status.
- Total amount and currency.
- Allowed visible actions.

An order details page, by contrast, needs the shipping address, order lines, products, quantities, and history. A revenue report page may need daily or monthly aggregates without loading individual order entities.

These three screens use the same underlying business data but have different read shapes. If repositories always return the full `Order` along with `Customer`, `OrderLine`, `Product`, `Payment`, and `AuditLog`, the order list ends up reading a great deal of data that is never displayed.

### Define the Read Contract

List the required fields for each use case:

| Use Case | Data Needed | Data Usually Not Needed |
|---|---|---|
| Order list | Number, creation date, customer, status, total | Full order lines, payment history, audit logs |
| Order details | Order info, address, order lines, product names | Other orders belonging to the customer |
| Pending orders badge | A single count value | Full order entities |
| Monthly revenue report | Month, order count, total revenue | Individual order entities and all child associations |
| Customer picker form | ID and display name of eligible customers | Addresses, transaction history, other private details |

The read contract can be a DTO or ViewModel. It clarifies data needs before deciding on queries.

## 2. Reading Entities or Reading Projections?

There are two common approaches:

1. **Reading entities:** the ORM loads one or more entities, and the application uses the required attributes and associations.
2. **Reading projections:** the query selects only the columns or values needed for the use case and returns a dedicated data structure.

Neither approach is universally right. Entities fit use cases that need domain behavior or object mutations. Projections fit read pages, lists, reports, and queries needing only presentation data.

### Entities Fit Business Operations

For example, when confirming an order, the application service can load the `Order` entity to invoke `confirm()` and enforce invariants. In this case, loading the entity and data needed for business rules is appropriate.

### Projections Fit Read-Only Screens

For the order list, the View only needs a few fields. Rather than loading entities and converting them, you can use a projection:

```java
public record OrderListItemView(
        String orderNumber,
        String customerName,
        Instant createdAt,
        String status,
        BigDecimal total,
        String currency
) {}
```

A projection is not a Domain Object. It is a read result tailored to a specific need. Projections can be built using JPQL constructor expressions, interface projections, native queries, or other query mechanisms.

## 3. Query by Use Case Instead of Loading Everything

A repository can provide specialized read methods:

```java
public interface OrderRepository extends JpaRepository<Order, OrderId> {

    Page<OrderListItemView> findOrderListItems(
            OrderStatus status,
            Pageable pageable);

    Optional<OrderDetailView> findOrderDetail(OrderId id);

    long countByStatus(OrderStatus status);
}
```

These names and signatures illustrate the contract; concrete queries are implemented using `@Query`, projections, or custom repositories. What matters is that each method represents a bounded read need.

Avoid a method like `findAllWithEverything()` and letting each View pick fields itself. That pattern easily forces every screen to pay the cost of loading large datasets while making fetch plans hard to control.

### Query Services for Screens

In applications with many complex read screens, a dedicated query service can be organized:

```java
@Service
class OrderQueryService {

    private final OrderReadRepository readRepository;

    OrderQueryService(OrderReadRepository readRepository) {
        this.readRepository = readRepository;
    }

    Page<OrderListItemView> search(
            OrderSearchCriteria criteria,
            Pageable pageable) {
        return readRepository.search(criteria, pageable);
    }

    OrderDetailView getDetail(OrderId id) {
        return readRepository.findDetail(id)
                .orElseThrow(OrderNotFoundException::new);
    }
}
```

The query service coordinates read queries and delivers results shaped to the View contract. It can call one repository or combine multiple data sources. Do not create a separate query service for every trivial CRUD screen; use it when it clarifies the use case and helps manage queries.

## 4. Select Only Needed Columns

If a table has 40 columns but a screen only needs 6, querying `SELECT *` fetches excess data. This increases network transfer from the database, ORM conversion overhead, and object memory usage.

Example JPQL constructor projection:

```java
public record OrderListItemView(
        Long id,
        String orderNumber,
        String customerName,
        Instant createdAt,
        OrderStatus status,
        BigDecimal total
) {}
```

```java
@Query("""
    select new com.example.orders.OrderListItemView(
        o.id,
        o.orderNumber,
        c.name,
        o.createdAt,
        o.status,
        o.total
    )
    from Order o
    join o.customer c
    where (:status is null or o.status = :status)
    order by o.createdAt desc
    """)
Page<OrderListItemView> findListItems(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

This is an illustrative example; constructor expressions require the fully qualified class name and parameter types matching the projection. Writing optional filters in JPQL also calls for evaluating performance and database query planning; for complex filters, a custom query builder or `Specification` may be better.

### Interface Projections

Spring Data JPA supports interface projections for certain query styles:

```java
public interface OrderSummaryProjection {
    Long getId();
    String getOrderNumber();
    String getCustomerName();
    BigDecimal getTotal();
}
```

```java
@Query("""
    select o.id as id,
           o.orderNumber as orderNumber,
           c.name as customerName,
           o.total as total
    from Order o
    join o.customer c
    where o.status = :status
    """)
List<OrderSummaryProjection> findSummaries(
        @Param("status") OrderStatus status);
```

Aliases in the query must match property getter names. Nested or open projections can cause the ORM to access additional attributes; inspect actual generated SQL rather than assuming every interface projection selects only the expected columns.

### When Should You Avoid Projections?

If a use case needs to mutate entities, apply multiple domain behaviors, or synchronize an aggregate within a transaction, load the appropriate entity instead. Read-only projections should not be repurposed as write objects solely because they are lighter.

## 5. What Is an N+1 Query?

The **N+1 query** problem occurs when an application executes one query to fetch a list of N objects, and then executes a separate query for each object to fetch a related association or data.

For example, fetching 100 orders and reading each order's customer name. If the ORM lazily loads customers and each order points to an unloaded customer, this can trigger:

- 1 query fetching 100 orders.
- N queries fetching corresponding customers.
- Totaling N+1 queries—101 in this case.

The code can look deceptively simple:

```java
List<Order> orders = orderRepository.findAll();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If `customer` is lazy-loaded and not yet in the persistence context, each call to `getCustomer().getName()` can trigger a separate query. Actual behavior also depends on first-level cache, second-level cache, fetch mode, batch size, and previously loaded data.

### Spotting It in SQL Logs

In SQL logs, the classic symptom is one query loading a list, followed repeatedly by the same association query with different ID parameters:

```sql
select ... from orders where ...;
select ... from customers where id = ?;
select ... from customers where id = ?;
select ... from customers where id = ?;
-- repeated for many orders
```

Not every multi-query sequence is N+1. N+1 is a repetitive query pattern caused by accessing associations element by element. Inspect SQL and round trips in actual use cases.

## 6. How to Resolve N+1

No single fix fits every situation. Choose a strategy based on data shape and screen needs.

### Approach 1: DTO Projection with JOIN

If the list only needs the customer name, select the customer name directly in the query:

```java
@Query("""
    select new com.example.orders.OrderListItemView(
        o.id,
        o.orderNumber,
        c.name,
        o.createdAt,
        o.status,
        o.total
    )
    from Order o
    join o.customer c
    where o.status = :status
    """)
List<OrderListItemView> findListItems(
        @Param("status") OrderStatus status);
```

A single query returns the exact list data without hydrating customer entities per row. This is often the cleanest choice for read screens.

### Approach 2: Fetch Join

If you need entities along with the `customer` association, a JPQL fetch join loads the association in the same query:

```java
@Query("""
    select o
    from Order o
    join fetch o.customer
    where o.status = :status
    """)
List<Order> findWithCustomer(
        @Param("status") OrderStatus status);
```

`join fetch` instructs the ORM to load the association in this query. It works well for to-one associations such as `ManyToOne` or `OneToOne` in many cases. For `OneToMany` or `ManyToMany` collections, fetch joins can multiply SQL result rows and cause issues with pagination.

### Approach 3: EntityGraph

Spring Data JPA allows declaring fetch graphs per repository method:

```java
@EntityGraph(attributePaths = {"customer"})
@Query("select o from Order o where o.status = :status")
List<Order> findWithCustomerGraph(
        @Param("status") OrderStatus status);
```

`EntityGraph` describes which associations to load for a use case without writing `join fetch` directly in JPQL. The exact SQL is decided by the provider; inspect it to confirm the fetch plan meets needs without pulling extra unneeded associations.

### Approach 4: Batch Fetching

Batch fetching lets the ORM group multiple missing keys into fewer queries instead of running one query per object. Hibernate supports configuring batch size at the mapping or session level.

Example placing Hibernate's annotation on a batch-loaded entity:

```java
@Entity
@BatchSize(size = 50)
class Customer {
    // Customer properties.
}
```

When multiple `Customer` proxies need initialization, Hibernate can batch keys into queries of the form `where id in (...)`. For collections, `@BatchSize` can also be placed on the collection mapping. Batch fetching reduces round trips, though it may still load unneeded entities/associations. It is a fetch optimization tool, not a substitute for defining what data a screen actually needs.

## 7. Fetch Type Is Not a Universal Query Strategy

JPA provides `FetchType.LAZY` and `FetchType.EAGER`. Setting `EAGER` globally to avoid N+1 typically causes over-fetching: screens that do not need an association still load it. Choosing `LAZY` defers loading, but if a View accesses associations in a loop, N+1 can occur.

A helpful rule of thumb:

- Entity mappings describe relationships and model-appropriate default fetching.
- Queries/use cases determine what data must be loaded for a specific read.
- ViewModels/projections determine what data actually needs to be presented.

Do not switch all relationships to `EAGER` just to fix one screen. Design per-use-case fetch plans using projections, fetch joins, `EntityGraph`, or batch fetching as appropriate.

## 8. Avoid Lazy Loading Inside the View

A common issue in server-rendered MVC apps is templates accessing entities and inadvertently triggering queries:

```html
<span th:text="${order.customer.name}"></span>
<li th:each="line : ${order.lines}">
  <span th:text="${line.product.name}"></span>
</li>
```

If the Controller passes entities directly into the View, template rendering can trigger lazy loading. When the list has many orders, every association access may fire extra queries; or if the persistence context has closed, the application can throw `LazyInitializationException`.

Prepare a ViewModel in the query/application layer before rendering:

```java
public record OrderListItemViewModel(
        String orderNumber,
        String customerName,
        String statusLabel,
        String totalText
) {}
```

The Controller puts the ViewModel into the MVC `Model`. The View only reads pre-populated fields and never calls entity getters that trigger queries.

### Open Session in View

Some Spring Boot applications enable Open Session in View (OSIV), keeping the persistence context open throughout View rendering. This allows lazy loading inside templates, but hides late-firing queries and makes query counts unpredictable.

OSIV does not solve N+1. If a template accesses associations in a loop, extra queries still execute. Prefer explicit query and ViewModel design; if OSIV is disabled, ensure all needed data is loaded or projected before the transaction ends.

## 9. Querying Collections and the Risk of Row Multiplication

Fetch-joining a collection can generate multiple SQL rows per parent entity. For instance, if an order has 4 lines, a join query returns 4 rows sharing the same order columns with different line columns. The ORM deduplicates parent entities by identity, yet SQL result sets and transfer sizes still exceed the number of parent entities.

If an order has multiple collections such as `lines`, `payments`, and `events`, joining them simultaneously produces a Cartesian product. For example, 4 lines × 3 payments × 5 events can produce 60 rows for a single order.

Consider:

- Projections selecting only fields needed for display.
- Splitting queries for independent collections.
- Batch fetching to reduce round trips.
- Loading collections only on detail pages when genuinely needed.
- Avoiding fetch-joining multiple bag collections simultaneously when the ORM/provider does not support it or risks heavy row multiplication.

Fewer queries is not automatically faster if a single query returns thousands of duplicate rows. Measure both query count and row/byte volume.

## 10. Pagination and Collection Fetching

Pagination limits returned data for large lists. However, combining `Pageable` with collection fetch joins requires care.

If a query fetch-joins a `OneToMany` association and paginates in SQL, the database paginates joined rows rather than parent entities. Some ORMs must load the entire result set and paginate in memory while logging warnings, defeating pagination and consuming memory.

### Two-Step Strategy

A common approach for list pages needing child details is:

1. Query a page of parent entity IDs using filters and a stable sort order.
2. Query details/collections for the IDs on that page.
3. Reassemble results in the original ID order to preserve pagination order.

Example:

```java
@Query("""
    select o.id
    from Order o
    where (:status is null or o.status = :status)
    order by o.createdAt desc, o.id desc
    """)
Page<OrderId> findPageIds(
        @Param("status") OrderStatus status,
        Pageable pageable);

@Query("""
    select distinct o
    from Order o
    left join fetch o.lines
    where o.id in :ids
    """)
List<Order> findWithLines(@Param("ids") Collection<OrderId> ids);
```

The service fetches the page of IDs and then queries the orders with their lines. Because `IN (:ids)` does not guarantee input ordering, the service indexes loaded orders by ID and rebuilds the list in `idPage.getContent()` order.

```java
Page<OrderId> idPage = repository.findPageIds(status, pageable);
List<Order> loaded = repository.findWithLines(idPage.getContent());

Map<OrderId, Order> byId = loaded.stream()
        .collect(Collectors.toMap(Order::getId, Function.identity()));

List<Order> ordered = idPage.getContent().stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .toList();
```

Examples must adapt ID types and handle records modified between the two queries. If a consistent snapshot is required, wrap both queries in an appropriate transaction/isolation level. Another option is using DTO projections for lists and querying collections separately when opening details.

### Count Queries

Spring Data's `Page<T>` typically needs a count query to calculate total pages. With complex join queries, auto-derived count queries can be inaccurate or expensive. You can declare a separate `countQuery`:

```java
@Query(
    value = """
        select new com.example.orders.OrderListItemView(
            o.id, o.orderNumber, c.name, o.createdAt,
            o.status, o.total)
        from Order o join o.customer c
        where (:status is null or o.status = :status)
        """,
    countQuery = """
        select count(o.id)
        from Order o
        where (:status is null or o.status = :status)
        """
)
Page<OrderListItemView> searchPage(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

This is a simplified example; the count query must accurately reflect filter predicates and any joins that alter row counts. If a join produces multiple rows per order, `count(distinct o.id)` may be required.

If the UI only needs a "Load more" button without total page counts, `Slice<T>` or keyset pagination can avoid the total count query depending on framework and implementation.

## 11. Offset Pagination vs. Keyset Pagination

### Offset Pagination

Offset pagination typically uses `page` and `size`:

```sql
select id, order_number, created_at
from orders
where status = ?
order by created_at desc, id desc
limit 25 offset 5000;
```

Its advantages are simplicity, jumping to any arbitrary page, and fitting many admin screens. Its drawbacks are that large offsets force the database to scan/skip many rows, and inserts/deletes while a user navigates pages can cause items to repeat or be skipped.

### Keyset/Seek Pagination

Keyset pagination uses values from the last row of the previous page as a cursor for the next page. With ordering `created_at DESC, id DESC`, the query might be:

```sql
select id, order_number, created_at
from orders
where status = ?
  and (created_at, id) < (?, ?)
order by created_at desc, id desc
limit 25;
```

Tuple comparison syntax varies by database; an equivalent predicate like `created_at < ? OR (created_at = ? AND id < ?)` may be needed. Keyset suits large lists, infinite scrolling, or "load more," though it makes jumping to arbitrary page numbers difficult and requires a stable sort key with a unique tie-breaker.

### Choosing Based on User Experience

| UI Requirement | Typically Suitable Choice |
|---|---|
| Jump to pages 1, 2, 3... and show total pages | Offset + `Page` |
| "Load more" button or infinite scroll | Keyset or `Slice` |
| Small/medium admin tables | Offset pagination usually suffices |
| Very large datasets, sequential traversal | Keyset pagination worth considering |

Do not adopt keyset pagination simply because it sounds faster; measure queries, inspect indexes, and verify real navigation requirements.

## 12. Avoiding Redundant Queries for Aggregated Data

Not every screen needs entities loaded. For counts, sums, or statistics, let the database perform the aggregation instead of loading all records and summing in Java.

Example counting pending orders:

```java
@Query("select count(o) from Order o where o.status = :status")
long countByStatus(@Param("status") OrderStatus status);
```

Example revenue summary by status:

```java
@Query("""
    select new com.example.reports.RevenueSummary(
        count(o), sum(o.total))
    from Order o
    where o.status = :status
    """)
RevenueSummary summarize(@Param("status") OrderStatus status);
```

Aggregation reduces data transferred to the application. However, understand `NULL` semantics, return types, currencies, and timezone grouping. Never sum amounts in different currencies into a single total without explicit conversion rules.

## 13. Optimizing Queries While Preserving Semantics

A fast query returning wrong data is not a good optimization. When changing projections or fetch plans, preserve filters, authorization checks, and sort rules.

### Authorization in Read Queries

If users may only view orders belonging to their tenant, the query must apply that scope. Never load all orders and filter in Java after retrieving rows from the database—this wastes resources and risks data leaks through logs or error paths.

### Sorting Must Have a Stable Order

When paginating, add a unique tie-breaker such as `id` so two rows sharing the same `createdAt` keep a deterministic order. Otherwise, items can shift across pages.

### Filters and JOINs

A `JOIN` may be required to filter on an association, but check cardinality and duplicates. Using `exists` can be cleaner when you only need to confirm an association exists.

### Choose Indexes Based on Actual Queries

Indexes should support frequent filter predicates and sort orders. Do not index every column; indexes add write overhead and storage cost. Use database execution plans to identify bottlenecks.

## 14. Measure Instead of Guessing

Do not optimize solely by counting Java lines or repository calls. Observe actual SQL and full request timing.

Useful metrics:

- SQL statement count per request.
- Round trips to the database.
- Individual query latency and total database wait time.
- Rows returned and bytes transferred.
- Number of entities hydrated by the ORM.
- Lazy relationship trigger counts.
- Mapping and View rendering time.
- Cache hit/miss ratio if caching is used.

With Hibernate, SQL logging or statistics can be enabled in dev/test environments. Avoid verbose SQL logging in production if it exposes sensitive data or adds overhead. Use a datasource proxy, APM, or tracing to observe per-request query counts.

### Execution Plans

When a query is slow, inspect its execution plan using database tools such as `EXPLAIN` or `EXPLAIN ANALYZE` where appropriate. Check whether the database uses indexes, scans excessive rows, performs expensive sorts, or executes inefficient joins. Add indexes only after understanding query patterns and write costs.

### Before-and-After Comparisons

Measure the same use case against realistic data sizes. Record query count, p50/p95 latency, row count, and memory. Reducing 101 queries down to 2 queries is notable, but still verify the 2 new queries do not load tens of thousands of rows or return incorrect results.

## 15. Caching Does Not Replace Good Queries

Caching can reduce repeated queries, but should not be used to paper over poorly designed, wasteful queries.

Caching fits when:

- Data is read frequently and changes infrequently.
- Keys, user/tenant scope, and TTLs are clearly defined.
- An invalidation policy exists when data changes.
- Some data staleness is acceptable or consistency mechanisms are in place.

Caching can leak data if keys omit tenant or authorization scope. Caching a ViewModel containing private data without partitioning by user is a security risk. For paginated lists with multi-dimensional filters, cache key cardinality can also explode quickly.

Optimize projections, fetch plans, and indexes first; then evaluate caching if measurements show repeated queries are a real bottleneck.

## 16. Complete Read Flow Example in MVC

Suppose a user opens the paid orders list page. The Controller receives filters and pagination, the query service calls a repository projection, and a mapper enriches labels/formatting for the ViewModel.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as OrderController
    participant Query as OrderQueryService
    participant Repository as OrderReadRepository
    participant DB as Database
    participant View as View

    User->>Browser: Open paid orders list
    Browser->>Controller: GET /orders?status=PAID&page=0
    Controller->>Controller: Parse and validate query parameters
    Controller->>Query: search(criteria, currentUser)
    Query->>Repository: Query projection + pageable
    Repository->>DB: SELECT required columns
    DB-->>Repository: One page of results
    Repository-->>Query: Projection page
    Query->>Query: Map to ViewModel
    Query-->>Controller: Page<OrderListItemViewModel>
    Controller->>View: Populate model
    View-->>Browser: List HTML
    Browser-->>User: Display results
```

In this flow, the View accesses no lazy entities. Queries fetch only displayed fields, enforce page limits, and apply authorization filters. When the user opens a specific order, the details use case uses its own fetch plan to load order lines and needed data.

## 17. Testing Queries and Catching N+1

Query testing should not only verify returned data is accurate. It needs ways to detect redundant queries and performance regressions.

| Test Type | What to Verify | How to Execute |
|---|---|---|
| Repository test | Projections and filters return expected fields | Use test database and assert results |
| Integration test | Fetch plan causes no lazy loading failures | Read data within real transaction/use case |
| Query count test | Query count does not grow linearly with row count | Measure SQL count with 1, 10, and 50 records |
| Pagination test | Pages and counts are accurate, order is deterministic | Fixture containing rows with identical timestamps |
| Authorization test | Queries return only authorized records | Multiple tenants/users in fixture |
| Performance test | Latency and data volume stay within bounds | Near-production dataset scale |

One way to catch N+1 is running the same query with varying entity counts and comparing SQL statement counts. If SQL counts scale roughly linearly with entity count, inspect lazy associations accessed in loops.

### Avoid Brittle Tests

Do not hardcode every test to an exact SQL string when the ORM/provider may change query generation without breaking the contract. Assert query counts or round trips on critical use cases alongside data correctness, latency, and execution plans. When a query count cap is a performance requirement, document the reason in the test.

## 18. Common Design Mistakes

### Loading Full Entities for List Screens

The View needs only a few fields, yet the repository loads all associations. Use projections or use-case-scoped fetch plans.

### Switching All Relationships to EAGER

One screen stops throwing lazy loading errors while other screens suffer over-fetching. Choose per-query fetch plans instead of altering global mappings to patch a single query.

### Using LAZY and Iterating in the View

Templates trigger N+1 or fail once the persistence context closes. Build ViewModels before rendering.

### Fetch-Joining Multiple Collections at Once

SQL results can multiply dramatically or hit ORM limits. Split queries, use projections, or apply batch fetching as appropriate.

### Paginating Directly Over Collection Fetch Joins

The database paginates joined rows rather than parent entities; the ORM may paginate in memory. Use projections or a two-step query strategy.

### Fetching Everything and Filtering in Java

The application transfers and hydrates unnecessary rows. Push filters, sorts, and aggregations down to the database where appropriate while preserving authorization conditions.

### Running Unnecessary Count Queries

The UI only needs a "Load more" button, yet the query service always requests a total record count. Consider `Slice`, cursor, or keyset pagination.

### Optimizing Query Count While Ignoring Payload Size

One massive join query can be costlier than several controlled small queries. Measure query counts, row counts, bytes, and latency.

### Using Caching to Mask N+1

Caching can hide the issue during hits while leaving the problem intact on misses or data changes. Fix queries and fetch plans first before evaluating caching.

## 19. Workflow for Designing a Read Query

When adding a read screen or use case, follow these steps:

1. **List display fields:** identify the exact data the View needs rather than starting by loading full entities.
2. **Identify permission context:** which users/tenants can see which data; push that scope into the query or authoritative policy.
3. **Choose the read contract:** entity, DTO projection, interface projection, aggregation, or ViewModel depending on purpose.
4. **Design the fetch plan:** which associations need loading; use projection, `join fetch`, `EntityGraph`, or batch fetching?
5. **Check cardinality:** will JOINs multiply rows, are there multiple collections, does data exceed needs?
6. **Design pagination:** `Page`, `Slice`, offset, or keyset; is ordering stable with a tie-breaker?
7. **Prepare ViewModel:** format and assemble data before rendering; avoid lazy loading in the View.
8. **Measure SQL:** query count, round trips, row count, latency, and execution plans.
9. **Test at scale:** run with increasing row counts to spot N+1 and over-fetching.
10. **Add caching only when needed:** define keys, authorization scope, invalidation, and acceptable staleness.

## Conclusion

Reading data for display needs allows each MVC use case to retrieve the exact fields, relationships, and data volume required. Projections/DTOs fit read screens; entities fit business behavior and mutations. N+1 issues should be spotted via real SQL logs and solved with projections, fetch joins, `EntityGraph`, or batch fetching depending on relationship structure.

In particular, be cautious when combining collection fetching with pagination, prevent Views from triggering lazy loading, and measure both query counts and transferred data volume. Good queries preserve access control, ordering, and data semantics. In MVC, query services/repositories prepare data for ViewModels prior to rendering, keeping the UI decoupled from persistence structures and making performance predictable, measurable, and testable.
