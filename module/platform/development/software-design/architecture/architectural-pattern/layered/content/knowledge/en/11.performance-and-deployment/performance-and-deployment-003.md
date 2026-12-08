# Identifying N+1 Queries, Lazy Loading, and Overfetching

*Chapter: Performance and Deployment*

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, whose goal is **Learning Software Organization with Layered Architecture**. In Java/Spring applications, the data access layer commonly uses JPA/Hibernate to map between objects and database records. An ORM makes working with object relationships convenient, yet an unsuitable fetch strategy can generate more queries than expected or load more data than a use case actually needs.

Two common issues are **N+1 queries** and **overfetching**. N+1 occurs when an initial query fetches a list of N objects, and the application then issues additional queries for each object or relationship. Overfetching occurs when a query loads unnecessary columns, rows, or relationships. Lazy loading defers loading relationships; it helps avoid loading unneeded data, but if relationships are accessed repeatedly in a loop, it can trigger N+1.

The goal is not to load every relationship upfront or turn every query into one massive SQL statement. Data should be selected per use case, actual SQL observed, and a balance struck between query count, data transferred, memory, query complexity, and maintainability.

## 1. What is an N+1 query?

Suppose an admin page displays 20 recent orders. The application runs one query to load the list of orders, then for each order queries its order lines:

- 1 query to load 20 orders.
- 20 queries to load the lines of each order.

In total, there are 1 + 20 = 21 queries. This is the N+1 pattern: one initial query plus N additional queries triggered while iterating through the results.

If each order line then accesses its product and each product is loaded separately, the query count can climb further. In practice the flow can approach 1 + N + M, where M is the number of times a product not yet in the persistence context or cache must be loaded. The exact number depends on relationships, caching, fetch strategy, and actual data.

N+1 does not mean there are always exactly N additional queries. The name describes the problem structure: a root query returns a result set, and a per-element iteration triggers extra queries.

For example, an order model with a one-to-many relationship:

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    private UUID id;

    private Instant createdAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    // Constructors, getters, and other behavior omitted.
}

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Order order;

    @ManyToOne(fetch = FetchType.LAZY)
    private Product product;

    private int quantity;
}
```

A repository can fetch the list of orders:

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {
    List<Order> findTop20ByOrderByCreatedAtDesc();
}
```

A mapper or service accesses the relationship inside a loop:

```java
public List<OrderSummary> listRecentOrders() {
    return orders.findTop20ByOrderByCreatedAtDesc()
            .stream()
            .map(order -> new OrderSummary(
                    order.getId(),
                    order.getLines().size()
            ))
            .toList();
}
```

The first query fetches the orders. When `getLines()` is called, Hibernate may load the lazy collection separately for each order. With a list of 20 orders, the query count can be 21. One short line of code can hide many database round trips.

## 2. Why is N+1 easy to miss?

N+1 often does not show up clearly in unit tests with a single object or a tiny dataset. With only one order, one initial query and one relationship query look negligible. When production has hundreds of orders, query count grows with record count and response time degrades noticeably.

Several places commonly trigger N+1:

- Mappers converting entities to DTOs and calling getters of lazy relationships.
- Loops inside application services accessing each collection or related object.
- JSON serializers reading getters to build responses while the entity is still managed.
- Templates or views accessing relationships that the presentation layer did not eagerly request beforehand.
- A list query loading entities, followed by each entity calling a repository to fetch related information.

For example, a mapper that appears to only transform data:

```java
OrderResponse toResponse(Order order) {
    List<OrderLineResponse> lines = order.getLines().stream()
            .map(line -> new OrderLineResponse(
                    line.getProduct().getName(),
                    line.getQuantity()
            ))
            .toList();

    return new OrderResponse(order.getId(), lines);
}
```

If the list of orders was loaded without a suitable fetch plan, reading `getLines()` and `getProduct().getName()` can trigger additional queries. The mapper does not call a repository directly, yet it can still be the source of N+1.

Therefore, you must inspect the actual SQL emitted across the entire processing flow, not only the initial repository query. Enabling SQL logging in development or using query observation tools helps uncover hidden queries caused by lazy loading.

## 3. How does lazy loading work?

Lazy loading defers loading a relationship until the application actually accesses it. With JPA, you can declare:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

When querying orders, the ORM can load only the data from the `orders` table. The `lines` collection is represented by a proxy or an ORM-managed collection. When `order.getLines()` is called, the ORM loads the order lines if they have not been fetched yet.

The benefit is that a screen displaying only the order ID and creation date does not need to load all order lines, products, images, or shipping details. Lazy loading can reduce transferred data and memory if the relationship is unused.

However, lazy loading has conditions:

- The entity or proxy must still be attached to an active persistence context when the relationship is accessed.
- Accessing the relationship can emit a database query, even though the calling code is just a getter.
- Accessing the same relationship multiple times on the same entity typically does not emit repeated queries once the collection is loaded in the persistence context.
- Accessing the relationship across many different entities can emit many separate queries, leading to N+1.

If a lazy relationship is accessed after the persistence context has closed, the application can throw `LazyInitializationException`. This error indicates the needed data is no longer loaded within the current managed scope. Do not fix it by switching all relationships to EAGER; that can cause overfetching and does not guarantee eliminating N+1.

### Lazy and eager are not global choices

JPA has common fetch types:

| Fetch type | Meaning | Points to note |
|---|---|---|
| LAZY | Defer loading relationship until accessed | Can cause N+1 if accessed repeatedly per entity |
| EAGER | Ask the provider to load the relationship early according to mapping semantics | Provider may use a join or separate queries; does not guarantee a single SQL statement |

For to-one relationships, the JPA default is usually EAGER; for to-many, the default is usually LAZY. You can explicitly declare the fetch type to express intent. However, EAGER does not mean always joining in a single query. The provider may issue extra queries to satisfy eager requirements, especially when loading multiple entities in one query.

A generally useful practice is keeping mappings LAZY for relationships that can be large, then defining fetch plans per use case. For to-one relationships, evaluate size and usage needs before choosing. Do not flip everything to EAGER just to avoid a lazy loading error.

## 4. Identifying overfetching

Overfetching is loading more data than actually needed. It can happen even with a single SQL query.

For example, a list page only needs the order ID, creation date, customer name, and total amount, yet the query loads the full order entity, all order lines, products, images, shipping addresses, and payment history. Excess data increases:

- Bytes read from the database and transferred over the network.
- Objects allocated on the JVM heap.
- Mapping, serialization, and garbage collection overhead.
- Likelihood of holding locks or persistence contexts longer than necessary.
- Complexity of join queries and risk of multiplying result rows.

Overfetching can appear in two dimensions:

1. **Overfetching in width:** loading unused columns or fields, such as fetching long product descriptions and binary images for a table displaying only product names.
2. **Overfetching in depth:** loading too many relationships or object levels, such as loading order lines, products, inventory, suppliers, and change history from an order when the screen only needs the total line count.

N+1 and overfetching can happen together. N+1 creates too many round trips; an overly broad fetch join can reduce query count while loading far too much data or creating duplicate result rows. Proper optimization examines both query count and data volume.

## 5. Diagnosing via SQL and query counts

Start by observing queries in a specific flow:

- Count SQL statements per request or per use case.
- Check whether a query pattern repeats with different parameters.
- Compare query counts when there are 1, 10, 50, or 100 entities.
- Check the number of result rows and columns loaded.
- Inspect database time, connection pool wait time, and application mapping time.

An N+1 example can produce logs like:

```sql
select o.id, o.created_at
from orders o
order by o.created_at desc
fetch first 20 rows only;

select l.id, l.order_id, l.product_id, l.quantity
from order_lines l
where l.order_id = ?;

select l.id, l.order_id, l.product_id, l.quantity
from order_lines l
where l.order_id = ?;

-- Repeat similar queries for the remaining orders.
```

The notable sign is the same SQL statement executed repeatedly with only the foreign key value changing. You can use Hibernate SQL logs, a datasource proxy, APM, or database metrics to observe this. When optimizing a specific query, inspect the execution plan and indexes; counting queries alone does not reveal the full cost.

A join query may run faster than many small queries, yet it can also return millions of intermediate rows if joining multiple collections. Measure with realistic data sizes.

## 6. Solving N+1 with fetch join

In JPQL, a fetch join loads relationships in the same query:

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {
    @Query("""
           select distinct o
           from Order o
           left join fetch o.lines l
           left join fetch l.product
           where o.createdAt >= :from
           order by o.createdAt desc
           """)
    List<Order> findWithLinesAndProductsSince(
            @Param("from") Instant from);
}
```

`join fetch` instructs the ORM to load the relationship alongside the root entity. `left join` retains orders even when they have no lines yet. `distinct` expresses non-duplicated root entities when joining a to-many relationship; deduplication behavior on entity results also depends on the provider version, though the query should state the intent clearly.

This approach fits when the screen or use case genuinely needs the fetched relationships' data. Do not fetch-join every relationship just to be sure there are no extra queries.

An important caveat: joining a collection multiplies SQL rows by the number of collection elements. If an order has 10 lines, the order columns can repeat across 10 result rows. Joining multiple to-many collections at once can create a Cartesian product, bloating returned data or causing Hibernate to error on certain collection types such as multiple bag fetches. Select only the relationships to fetch and measure actual row counts.

## 7. Using EntityGraph to declare a fetch plan

Spring Data JPA supports declaring relationships to load via `@EntityGraph`:

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {

    @EntityGraph(attributePaths = {
            "lines",
            "lines.product"
    })
    List<Order> findByStatusOrderByCreatedAtDesc(
            OrderStatus status);
}
```

EntityGraph describes the attributes to load for this query without writing `join fetch` directly in JPQL. The provider decides how to execute it based on mappings and capabilities. EntityGraph can help repository methods express use-case-specific fetch plans and keep queries readable.

You can use named entity graphs in mappings or dynamic entity graphs on repository methods. Either way, verify the generated SQL; declaring a graph is not a guarantee that the provider always produces a single SQL statement or always loads minimal data.

## 8. Batch fetching when joins are unsuitable

In some cases, fetch-joining a collection is unsuitable, such as when pagination is required or you do not want to multiply result rows. Hibernate supports batch fetching to load lazy relationships of multiple entities using a single query with a list of keys.

You can configure it on a collection:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
```

Or configure a default batch fetch size for Hibernate via the corresponding property, such as `hibernate.default_batch_fetch_size`.

Instead of issuing one query per order, Hibernate can group order IDs into batches and run a query like:

```sql
select l.id, l.order_id, l.product_id, l.quantity
from order_lines l
where l.order_id in (?, ?, ?, ...);
```

With 100 orders and a batch size of 32, collection-loading queries can drop to around 4 instead of 100, depending on the provider, which relationships are actually accessed, and database limits. Batch fetching reduces round trips while still loading each requested collection completely; it is not a way to eliminate overfetching if each collection holds excessive data.

Choose batch size based on data size, database bind parameter limits, and measured results. Too large a value can produce long SQL statements or load large volumes of data at once.

## 9. Using DTO projections when only partial data is needed

If a screen only needs a few fields, there is no need to load the full entity and then traverse relationships. Projections can fetch the needed data directly.

For example, an order list showing only order ID, creation timestamp, and customer name:

```java
public record OrderListItem(
        UUID id,
        Instant createdAt,
        String customerName) {
}
```

Repository using a JPQL constructor expression:

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {

    @Query("""
           select new com.example.orders.OrderListItem(
               o.id,
               o.createdAt,
               c.name
           )
           from Order o
           join o.customer c
           where o.status = :status
           order by o.createdAt desc
           """)
    Page<OrderListItem> findListItems(
            @Param("status") OrderStatus status,
            Pageable pageable);
}
```

The query fetches exactly the three displayed fields and returns the DTO directly. It does not need to load the order lines collection or product entities. Projections are particularly useful for list pages, reports, and read-only queries.

DTO projections have a trade-off: the query is tied to the shape of data for a screen, and another use case requiring different fields may need another query. This is normal if queries are named clearly for their purpose. Do not force every use case onto one overly broad DTO just to reduce class count.

For summary queries, aggregates like `count`, `sum`, or `group by` can let the database compute totals instead of loading every entity into the JVM and summing in Java. Ensure SQL calculations match business rules for rounding, nulls, and units.

## 10. N+1 and collection pagination

A common mistake is combining pagination with fetch-joining a to-many collection:

```java
@Query("""
       select distinct o
       from Order o
       left join fetch o.lines
       where o.status = :status
       order by o.createdAt desc
       """)
Page<Order> findPageWithLines(
        @Param("status") OrderStatus status,
        Pageable pageable);
```

When an order has multiple lines, SQL-level pagination can slice the joined rows rather than slicing the exact number of orders. Some Hibernate versions warn and perform in-memory pagination when collection fetching is combined with pagination. That risks loading huge amounts of data and negating pagination benefits. Do not rely on this behavior for large datasets.

A common strategy uses two steps:

1. Query a page of order IDs matching the filter and a stable sort order.
2. Use that list of IDs to load entities along with required relationships via fetch join or EntityGraph.
3. Preserve the original page order of IDs when assembling results, because an `IN` query does not guarantee order without an `ORDER BY`.

For example:

```java
@Query("""
       select o.id
       from Order o
       where o.status = :status
       order by o.createdAt desc, o.id desc
       """)
Page<UUID> findPageIds(
        @Param("status") OrderStatus status,
        Pageable pageable);

@Query("""
       select distinct o
       from Order o
       left join fetch o.lines
       where o.id in :ids
       """)
List<Order> findWithLinesByIdIn(
        @Param("ids") Collection<UUID> ids);
```

The application service fetches the page of IDs, invokes the second query, and sorts the results to match the original ID order. If total page count is needed, the count query for the ID page must accurately reflect the filter criteria. For read-only pages, a paginated DTO projection is usually simpler and more efficient.

## 11. Preventing serialization and mappers from accidentally loading data

In a Spring MVC application, if a controller returns a JPA entity directly, Jackson can invoke getters to serialize relationships. If the persistence context is still open, this can trigger lazy queries during JSON generation. Queries then originate in the presentation layer and are hard to spot from controller code.

Open Session in View (OSIV) keeps the persistence context open throughout the web request, avoiding some lazy initialization errors. Yet it also allows database queries to run late during response rendering, blurring data access boundaries and potentially holding resources longer. OSIV does not solve N+1 on its own.

A good way to keep control:

- Controllers return response DTOs rather than JPA entities.
- Application services or query services load data according to a suitable fetch plan.
- Mappers read only fields already loaded under the use case's contract.
- Do not let the presentation layer access repositories or navigate ORM relationships on its own.
- If a project uses OSIV, understand where queries occur and consider disabling or limiting it according to the application's architecture.

Disabling OSIV can expose places relying on lazy loading outside transactions via `LazyInitializationException`. Treat this as a signal to identify which data needs to be loaded inside the use case and mapped to DTOs before the persistence context closes. Do not leave OSIV enabled merely to hide errors without checking queries.

## 12. Testing and measuring to prevent N+1 regressions

An optimization is only meaningful when verified against realistic data and queries. Write integration tests with multiple entities and relationships, because single-record data rarely exposes N+1.

Example repository test using `@DataJpaTest`:

```java
@DataJpaTest
class OrderRepositoryQueryTest {
    @Autowired
    private OrderRepository orders;

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void loadsLinesForPageWithoutOneQueryPerOrder() {
        for (int i = 0; i < 5; i++) {
            Order order = OrderTestData.orderWithLines(2);
            entityManager.persist(order);
        }
        entityManager.flush();
        entityManager.clear();

        List<Order> result =
                orders.findWithLinesForTest();

        assertEquals(5, result.size());
        assertTrue(result.stream()
                .allMatch(order -> order.getLines().size() == 2));
    }
}
```

The snippet shows how to set up data and force the persistence context to reload from the database. To verify SQL counts, you can use Hibernate Statistics, a datasource proxy, or a query-counting test utility. Enable appropriate statistics, reset counters before running the use case, and account for setup queries if not reset.

Do not claim the test above proves the absence of N+1 if it only asserts the returned result. Add assertions on the number of prepared/executed queries or inspect the query count in traces. When asserting, account for auxiliary queries such as sequence generation, count queries, cache behavior, and transaction statements. The goal is to confirm query count remains reasonably bounded as entity count grows, rather than hardcoding a brittle exact number against harmless changes.

In development and production, monitor:

- Number of SQL queries per request or use case.
- Repeated SQL statements sharing the same pattern with different parameters.
- Query duration and returned row count.
- Active connections, pool wait time, and transaction duration.
- Response size and serialization time.

APM can help tie SQL statements to specific requests. Slow query logs and execution plans help find expensive queries. Query count and query duration are distinct metrics: N+1 typically increases round trips; a single query can still be slow due to missing indexes or poor joins.

## 13. Choosing a strategy per use case

No single fetching technique fits every situation. You can use the following table as an initial guide:

| Need | Potentially suitable approach | What to verify |
|---|---|---|
| Details of one order and its lines | Fetch join or EntityGraph | Join row count, multi-level relationships |
| List of many orders, displaying only a few fields | DTO projection | Generated query and returned data types |
| Multiple entities needing lazy collection access | Batch fetching | Batch size and data volume per collection |
| Paginating a list with to-many relationships | DTO query or load IDs then batch fetch | Ordering, count query, no pagination on collection join |
| Screen needing only totals or statistics | Aggregate query | Nulls, rounding, units, and grouping conditions |
| Loading an entity without using relationships | Keep lazy and do not access relationships | Mapper/serializer must not accidentally read relationships |

A practical optimization workflow:

1. Identify the exact data the use case needs to return.
2. Create large enough data to reproduce the usage flow.
3. Observe actual SQL and query counts.
4. Choose fetch join, EntityGraph, batch fetching, or projection as appropriate.
5. Re-measure query count, row count, duration, and memory.
6. Write tests or set up monitoring to catch regressions.

Do not optimize solely to minimize SQL statement count. One massive join can cost more than a few targeted queries if it produces many duplicate rows and loads wide columns. Conversely, cutting transferred data via projections can yield major gains even with a couple of queries. Evaluate based on the total cost of the use case.

## 14. Principles to maintain

N+1 and overfetching typically arise when fetch strategies are not designed for use-case needs or when relationship traversal is hidden inside mappers and serializers. Lazy loading is a useful tool to defer loading data, provided you remember that getters can trigger queries. Eager loading also needs discipline because it can overfetch or emit extra queries.

When working with the data access layer in layered architecture, uphold these principles:

- Treat executed SQL as evidence; do not guess solely from annotations or repository method names.
- Define fetch plans per use case instead of making every relationship EAGER.
- Use projections when only a subset of data is needed.
- Use fetch joins or EntityGraph when a defined group of relationships must be loaded.
- Consider batch fetching when accessing multiple lazy collections where joins are unsuitable.
- Avoid fetch-joining collections directly with pagination if the provider cannot paginate accurately in the database.
- Convert entities into DTOs before the presentation layer serializes responses.
- Test and observe query counts with realistic data scale.

An effective data design is not one that loads all data at once. It loads the right subset of data the use case needs, with reasonable access counts and clear boundaries between application, domain, presentation, and data access layers. Combining suitable fetch strategies with measurement and testing lets the team reduce latency and database load while keeping the codebase easy to understand and modify.
