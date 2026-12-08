# Choosing Projections and Avoiding Unnecessary Implicit Data Loading

> Chapter: **Data Access Layer**

In the module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED**, we learn how to organize software with layered architecture. This lesson focuses on how the data access layer fetches exactly the data a use case needs: using projections for appropriate read queries, explicitly defining which relationships need to be loaded, and preventing property access from accidentally triggering multiple queries.

The goal is not to always load the fewest columns at all costs. The goal is to make data requirements explicit, keep query costs under control, and prevent the Application/Presentation layers from depending on how the ORM loads entities.

## 1. Why Care About Which Data Is Loaded?

Consider an order list screen. Each row only displays the order ID, creation date, total amount, and customer name. If the repository loads the full `Order` entity along with all associations, the application might also read shipping addresses, status history, individual order lines, products, and plenty of data the screen never uses.

Over-fetching can cause:

- Queries selecting more columns and rows than necessary, increasing I/O and data transfer between database and application.
- The ORM instantiating extra objects and keeping them in the persistence context, increasing memory usage and dirty-checking overhead.
- Lazy associations being accessed inside a loop, causing each order to trigger extra queries and creating the N+1 problem.
- Controllers or serializers accidentally touching associations after the service finishes, triggering queries at hard-to-observe times or throwing errors when the persistence context is closed.
- Queries joining multiple collections producing multiplied rows, complicating pagination and result handling.

The data access layer should provide queries tailored to their purpose: lists, reports, detail screens, or loading aggregates for business mutations. Not every scenario needs to return a full entity.

## 2. What Is a Projection?

A **projection** is a way of querying and representing a subset of data from a data store containing just the fields a use case needs. Instead of fetching the whole `Order` entity, the query can select only `id`, `createdAt`, `total`, and `customerName` to construct a summary row.

Projections typically fit read queries such as:

- Paginated order lists.
- Daily or per-customer revenue summary tables.
- Product lists showing only name, price, and availability status.
- Reports aggregating data across multiple tables.
- Search screens requiring a small, stable set of fields.

A projection is not a replacement for entities in every scenario. When a use case must mutate state and enforce invariants, Application usually needs to load an appropriate aggregate or entity to invoke Domain behavior. Projections are most useful on read paths.

## 3. Using Interface Projections with Spring Data JPA

Spring Data JPA supports interface projections. You define getters corresponding to the fields to return:

```java
public interface OrderSummaryView {
    UUID getId();
    Instant getCreatedAt();
    BigDecimal getTotal();
    String getCustomerName();
}
```

The repository can use JPQL to select the exact fields with aliases matching the projection property names:

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {
    @Query("""
        select o.id as id,
               o.createdAt as createdAt,
               o.total as total,
               c.name as customerName
        from Order o
        join o.customer c
        where c.id = :customerId
        order by o.createdAt desc
        """)
    Page<OrderSummaryView> findSummariesByCustomerId(
        UUID customerId, Pageable pageable);
}
```

Application can return the projection or map it to a response DTO depending on project boundaries:

```java
@Service
public class ListCustomerOrdersService {
    private final OrderRepository orders;

    public ListCustomerOrdersService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public Page<OrderSummaryView> execute(UUID customerId, Pageable pageable) {
        return orders.findSummariesByCustomerId(customerId, pageable);
    }
}
```

In this example, the query selects only the four values needed for the list. There is no need to load `Order` with its `lines` collection or the entire `Customer` just to read the name. JPQL aliases allow Spring Data to map results into the projection interface getters.

Closed interface projections are a clean choice when getters correspond to known attributes. If you use SpEL expressions or nested projections, how Spring Data fetches data can become more complex; nested projections may cause entire related properties to be materialized. Inspect the actual generated SQL instead of assuming every interface projection only selects one column per getter.

## 4. Using DTO Projections for Explicit Result Types

With a DTO projection, the query directly constructs an object containing only the needed data. A Java record is a concise option for an immutable read model:

```java
public record OrderSummaryDto(
    UUID id,
    Instant createdAt,
    BigDecimal total,
    String customerName
) {}
```

JPQL can use a constructor expression to instantiate the record:

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {
    @Query("""
        select new com.example.shop.orders.OrderSummaryDto(
            o.id, o.createdAt, o.total, c.name)
        from Order o
        join o.customer c
        where c.id = :customerId
        order by o.createdAt desc
        """)
    Page<OrderSummaryDto> findSummaryDtosByCustomerId(
        UUID customerId, Pageable pageable);
}
```

Constructor expressions require the fully qualified class name and matching parameter order and types. When using Spring Data JPA class-based projections without `@Query`, declare an appropriate constructor so the framework knows which attributes to select.

DTO projections fit well when you want an output contract independent of entities, strict control over returned data types, or fields combined from multiple entities. They also prevent upper layers from accidentally calling entity getters and triggering lazy loading.

Both interface projections and DTO projections are useful. Choose interfaces when getter structure is simple and Spring Data can map directly; choose DTOs/records when you need an explicit result type easily passed across Application or API boundaries. For complex queries, native SQL, or aggregate reports, dedicated mapping tailored to the underlying tool may be needed.

## 5. When Should You Load Entities Instead of Projections?

A projection contains only selected fields. It typically lacks the full behavior and state required to perform business mutations. For instance, if a use case cancels an order, loading `OrderSummaryDto` with just an ID and total amount is not enough to check the current status, cancellation reason, permissions, or update related invariants.

For business mutations, load the entity or aggregate through the repository:

```java
@Transactional
public void cancelOrder(UUID orderId, String reason) {
    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    order.cancel(reason);
}
```

Here `Order.cancel(...)` can verify whether the status allows cancellation and record the reason. The persistence provider can automatically synchronize managed entities when the transaction flushes. If using another storage mechanism, the repository adapter executes the corresponding update.

Do not fetch a partial projection, turn it into an entity with remaining fields defaulted to `null`, and pass it to `save`. That can lose data, bypass invariants, or create invalid state. Projections for reads and entities/aggregates for mutations is a useful convention, though not an absolute rule for every system.

## 6. Lazy Associations and Implicit Data Loading

ORMs like Hibernate can defer loading relationships until the application accesses that property. For example:

```java
@Entity
public class Order {
    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}
```

When the repository loads `Order`, Hibernate might not yet load `customer` or `lines`. If code calls `order.getCustomer().getName()` or iterates over `order.getLines()`, the ORM may issue additional queries. This is lazy loading; it is convenient when only some flows need an association, but can cause implicit data loading if developers lose track of when properties are accessed.

In JPA, the default fetch type for `@ManyToOne` and `@OneToOne` is `EAGER`, whereas `@OneToMany` and `@ManyToMany` default to `LAZY`. With `EAGER`, the provider must supply the association when the entity is accessed, which does not guarantee it will be loaded via a single SQL join; the provider may still issue secondary queries. Therefore, marking associations `EAGER` everywhere is not a reliable solution to N+1.

## 7. Recognizing and Avoiding N+1

The **N+1** problem occurs when an initial query loads a list of N objects, and then accessing an association on each object triggers around N additional queries. For example:

```java
List<Order> orders = orderRepository.findRecentOrders();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If `customer` has not been loaded, the loop may execute one query to fetch the order list plus one query per customer. With 100 orders, query count can jump to 101. The exact number depends on caching, relationships, and ORM optimizations, but this access pattern is a signal worth checking.

Several fixes exist depending on the query's goal:

1. Use a projection if you only need a few fields such as order ID and customer name.
2. Use a fetch join or entity graph if you need the entity together with specific associations for a particular operation.
3. Use batch fetching when keeping the entity model and grouping lazy loads into batches; this is a provider-level optimization, not a substitute for picking the right fetch plan.
4. Avoid traversing unnecessary associations inside mappers, serializers, or list loops.

## 8. Specifying an Explicit Fetch Plan

When a use case needs an entity along with specific associations, declare an explicit fetch plan for that query. One option is a JPQL fetch join:

```java
@Query("""
    select distinct o
    from Order o
    join fetch o.customer
    where o.id = :orderId
    """)
Optional<Order> findWithCustomerById(UUID orderId);
```

This query instructs the ORM to load `customer` alongside `Order`. The `distinct` keyword deduplicates root entity results when a join produces multiple rows per order; exact behavior also depends on the provider and type of association joined.

Spring Data JPA also supports `@EntityGraph`:

```java
@EntityGraph(attributePaths = {"customer", "lines", "lines.product"})
Optional<Order> findDetailsById(UUID id);
```

An entity graph declares which attributes must be loaded for that query without forcing changes to default fetch types on the entity. The provider decides the SQL strategy to satisfy the graph; inspect the generated queries and returned row counts.

Do not add fetch joins for every association onto every query. Joining multiple collections can multiply row counts combinatorially, blowing up result size and complicating pagination. In particular, paginating on a query that fetch-joins a collection may not behave as expected or may force the provider to load many rows and paginate in memory. For paginated lists, projections are usually cleaner; if entities and collections are both required, consider a two-step query: fetch the page of IDs first, then load details for those IDs.

## 9. Preventing Presentation from Accidentally Triggering Queries

A common mistake is returning a JPA entity directly from a controller:

```java
@GetMapping("/orders/{id}")
Order get(@PathVariable UUID id) {
    return orderRepository.findById(id).orElseThrow();
}
```

The JSON serializer may call entity getters and touch lazy associations. When Open Session in View is enabled, additional queries can fire during response serialization, outside the code the team thinks finished data access. When the persistence context is closed, accessing an unloaded lazy association can throw `LazyInitializationException`.

Map to a response DTO inside the service boundary while the required data is validly loaded:

```java
@Transactional(readOnly = true)
public OrderDetailResponse getOrder(UUID id) {
    Order order = orders.findDetailsById(id)
        .orElseThrow(OrderNotFoundException::new);

    return new OrderDetailResponse(
        order.getId(),
        order.getCustomer().getName(),
        order.getLines().stream()
            .map(line -> new OrderLineResponse(
                line.getProduct().getName(), line.getQuantity()))
            .toList()
    );
}
```

Here the repository uses a fetch plan tailored to the detail screen, and the service converts the entity into a DTO while the transaction and persistence context are still active. The controller receives only the DTO and knows nothing about JPA associations.

Some applications set `spring.jpa.open-in-view=false` to prevent persistence queries from being triggered implicitly in the web layer. When disabled, required associations must be loaded and mapped within an appropriate transaction boundary; do not just disable the setting while leaving controllers accessing lazy associations.

## 10. Pagination, Sorting, and Query Inspection

Projections are very useful for large lists because they can select a small column set combined with `Pageable`:

```java
Page<OrderSummaryDto> page = orderRepository
    .findSummaryDtosByCustomerId(customerId, PageRequest.of(
        0, 20, Sort.by(Sort.Direction.DESC, "createdAt")));
```

With `Page<T>`, Spring Data may execute an extra count query to calculate total elements and pages. If only knowing whether a next page exists is necessary, `Slice<T>` avoids requesting total record counts. Count queries should be reviewed carefully when JPQL includes joins or complex conditions; an explicit `countQuery` can be declared if needed.

When using projections, verify the following:

- SQL selects only required columns instead of silently loading the whole entity.
- Joins do not produce unexpectedly large row counts.
- Filter and sort predicates have indexes suited to data volume.
- Count queries are not unnecessarily expensive.
- Paginated results are deterministic when records share sort values; a unique key can be added as a tie-breaker.

Do not deduce performance merely from words like `projection`, `LAZY`, or `fetch join`. Enable SQL logging in development, inspect database execution plans, and measure query counts and latency with realistic data. Checking query counts helps spot N+1 and repeated queries in mappers or serializers.

## 11. Choosing a Strategy by Use Case Type

| Use case | Usually suitable strategy | Reason |
|---|---|---|
| Paginated order list | Interface or DTO projection | Only a few fields needed for display |
| Total revenue report | Projection with aggregates like `SUM`, `COUNT` | Database can aggregate without loading individual entities |
| Order detail screen | Entity graph or explicit fetch plan, then map to DTO | Specific associations are needed |
| Cancel order or change status | Load aggregate/entity to invoke Domain behavior | Need to check and protect invariants |
| Free-form multi-criteria search | Specialized projection or read model | Can be optimized specifically for read queries |

A single system can use multiple strategies side by side. The same `orders` table can be queried with projections for list pages, entity graphs for detail screens, and full aggregates for order cancellation. Choosing per query purpose avoids forcing a single repository method to serve every scenario.

## 12. Query Design Checklist

Before writing a repository method, answer:

1. Which fields does the use case need to display or process?
2. Is it only reading data, or does it mutate state and protect invariants?
3. Is a full entity needed, or is a projection/DTO sufficient?
4. Which associations must be loaded immediately in the query? Which ones never need to be accessed?
5. Could any loop or serializer trigger lazy loading and N+1?
6. Does the query involve pagination, counts, sorting, and collection joins?
7. Have actual SQL and query counts been checked with appropriately scaled data?

If a list only needs four fields, start with a four-field projection. If an operation needs an aggregate and behavior, load the entity with an appropriate fetch plan. Then inspect actual SQL to ensure data selection satisfies both correctness and performance.

## Key Takeaways

- Projections retrieve a subset of data matching query needs, usually fitting lists, reports, and read models.
- Interface projections and DTO/record projections bound returned data; inspect SQL, especially with nested projections.
- When business mutations and invariant protection are required, load the appropriate entity/aggregate rather than updating from a partial projection.
- Lazy loading can trigger queries when getters are called; accessing associations in loops easily causes N+1.
- Fetch joins and `@EntityGraph` define explicit fetch plans, but joining multiple collections can inflate row counts and cause pagination issues.
- Mapping entities to DTOs inside the service boundary prevents Presentation from triggering implicit queries during serialization.
- Measure SQL, query counts, and execution plans to verify efficiency; annotations or technique names alone do not guarantee good queries.
