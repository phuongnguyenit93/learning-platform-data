# Choosing Result Shapes Based on Need Instead of Always Loading Full Entities

A screen only needs the order number, status, and total amount, yet the repository loads the entire `Order`, `Customer`, `OrderLine`, shipping address, and related collections. The service then reads only three properties and returns JSON. This approach may still be functionally correct, but it forces Hibernate to process far more data and ORM state than actually needed.

When an entity is loaded, Hibernate typically creates or manages an object in the Persistence Context, tracking identity, state, and changes that may require dirty checking. If a query returns thousands of entities, the application pays the cost of hydration, managing the object graph, holding references, and potentially triggering additional lazy loads. Meanwhile, if the use case only needs a few columns or an aggregation, a **scalar projection or DTO projection** usually expresses the requirement more accurately.

This lesson helps select the result shape based on intended usage: **managed entity when working with domain state; DTO/projection when reading specific data; scalar/aggregate when only a value is needed; entity graph/fetch join when a controlled object graph is needed**.

~~~text
Use case
   |
   +-- Need to mutate domain entity?
   |       |
   |       +-- Yes -> Managed entity / aggregate
   |       |           +-- Fetch exact associations needed
   |       |
   |       +-- No
   |            |
   |            +-- Need a few fields -> DTO / projection
   |            |
   |            +-- Need a single value -> Scalar
   |            |
   |            +-- Need statistics -> Aggregate / GROUP BY
   |
   +-- Very large dataset -> Pagination / keyset / streaming
~~~

**Core principle:** Choose the smallest result shape that still satisfies the use case contract. Not every query needs an entity; nor does every entity query need to be converted into a DTO. The right choice depends on whether the code needs to read, update, serialize, aggregate, or traverse a large dataset.

> **Scope:** Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, and relational SQL form the illustrative context. Constructor projections, record DTOs, interface projections, fetch plans, and query APIs vary slightly across versions. JPQL/JPA examples are distinguished from Hibernate-specific APIs where necessary.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between entity results, scalar results, DTO projections, interface projections, and aggregate results.
2. Explain why an entity query can consume more memory and CPU than a projection.
3. Choose a query result shape based on whether data is being read or updated.
4. Write JPQL constructor projections and projections using Java records.
5. Use Spring Data JPA interface/class projections for the right purpose.
6. Know when to use `Tuple`, `Object[]`, native SQL, or `@SqlResultSetMapping`.
7. Design fetch plans to avoid N+1 and over-fetching.
8. Understand the impact of to-many joins, duplicate rows, and pagination.
9. Use scalar/aggregate queries for count, sum, min, max, and reporting.
10. Choose offset/keyset pagination or streaming for large datasets.
11. Verify managed state, dirty checking, L1/L2 cache, and read-only behavior.
12. Measure SQL, statement count, row count, heap, and latency to validate your choice.

## 2. What Does an Entity Query Do?

Example:

~~~java
List<Order> orders = entityManager.createQuery(
    "select o from Order o where o.status = :status",
    Order.class
)
.setParameter("status", OrderStatus.PENDING)
.getResultList();
~~~

Hibernate does not merely fetch a few columns to construct a simple object. It must perform work dictated by the entity mapping:

- Read the columns required to hydrate the entity.
- Determine entity identity.
- Check whether the Persistence Context already contains a corresponding instance.
- Create or reuse a managed instance.
- Set up loaded state/snapshots for the dirty-checking mechanism.
- Resolve associations/proxies according to the mapping.
- Manage collection state if the query fetches relationships.
- Apply relevant cache/provider behavior.

Entity results are very useful when the use case needs domain behavior or state mutation. But if only 3 columns are displayed, much of that work adds no value.

## 3. When Is a Managed Entity Valuable?

Use entities when the use case genuinely needs to:

- Call domain methods to mutate state.
- Enforce invariants within an aggregate.
- Modify multiple properties and let dirty checking detect changes.
- Use cascade/orphan removal per the mapping.
- Work with associations within the same unit of work.
- Execute lifecycle callbacks/auditing according to ORM semantics.
- Use optimistic locking via `@Version`.

Example:

~~~java
@Transactional
public void confirmOrder(Long orderId) {
    Order order = entityManager.find(Order.class, orderId);

    if (order == null) {
        throw new OrderNotFoundException(orderId);
    }

    order.confirm();
    // Dirty checking will write changes upon flush/commit.
}
~~~

Here `Order` is a domain object that needs to be managed. A DTO holding only state cannot naturally replace all aggregate behaviors.

## 4. Entities Are Not the Default API Return Format

A controller returning an entity directly:

~~~java
@GetMapping("/{id}")
public Order get(@PathVariable Long id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

can run into:

- The serializer accessing lazy associations.
- N+1 queries during serialization.
- Infinite recursion across bidirectional relationships.
- Exposing internal fields.
- API JSON shape changing whenever the mapping changes.
- The session closing before a lazy association is accessed.
- The API contract coupling to the entity graph and Hibernate proxies.

A DTO response establishes a clear boundary:

~~~java
public record OrderResponse(
    Long id,
    String orderNumber,
    String status,
    BigDecimal total
) {}
~~~

The controller returns a DTO instead of a managed entity. The DTO contains only the data the API is permitted to expose; the fetch query is designed to retrieve the exact fields required.

## 5. What Is a Projection?

A projection is a way of asking the database to return **a specific set of properties or values** instead of hydrating an entire entity graph.

Example:

~~~java
select o.id, o.orderNumber, o.status
from Order o
where o.status = :status
~~~

Projections can be:

- Scalar: a single value such as `Long`, `BigDecimal`, `String`.
- Multi-select: multiple values such as `Object[]` or `Tuple`.
- DTO constructor projection: instantiates a result class/record.
- Spring Data interface projection: creates a projection view from selected properties.
- Aggregate projection: `COUNT`, `SUM`, `AVG`, `GROUP BY`.
- Native result mapping: maps custom SQL into DTO/entity/scalar results.

Projections help reduce columns, object hydration, and managed state when appropriate. They do not automatically guarantee a fast query if WHERE/JOIN/indexes are still poor; SQL and query plans still need to be measured.

## 6. Scalar Projection for a Single Value

If only the total count of pending orders is needed:

~~~java
Long count = entityManager.createQuery(
    """
    select count(o)
    from Order o
    where o.status = :status
    """,
    Long.class
)
.setParameter("status", OrderStatus.PENDING)
.getSingleResult();
~~~

There is no need to load `List<Order>` and call `.size()`.

Another example:

~~~java
BigDecimal total = entityManager.createQuery(
    """
    select sum(o.total)
    from Order o
    where o.customer.id = :customerId
    """,
    BigDecimal.class
)
.setParameter("customerId", customerId)
.getSingleResult();
~~~

Note: `SUM` can return `null` if there are no input values (depending on aggregate/query semantics); decide whether the service contract converts null to zero. `COUNT` returns a numeric value and usually returns 0 when there are no rows.

## 7. COUNT Differs from Loading Entities

Avoid:

~~~java
List<Order> orders = repository.findByStatus(PENDING);
long count = orders.size();
~~~

if only the count is needed.

Prefer:

~~~java
long count = repository.countByStatus(PENDING);
~~~

or JPQL `select count(o)`.

The database can perform the count without turning every row into a Java entity. The specific execution plan depends on indexes, predicates, MVCC, and the DBMS; do not assume `COUNT(*)` is always constant-time.

## 8. DTO Projection via JPQL Constructor Expression

Define the DTO:

~~~java
public record OrderSummary(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal total
) {}
~~~

JPQL:

~~~java
List<OrderSummary> summaries = entityManager.createQuery(
    """
    select new com.example.orders.OrderSummary(
        o.id,
        o.orderNumber,
        o.status,
        o.total
    )
    from Order o
    where o.customer.id = :customerId
    order by o.createdAt desc
    """,
    OrderSummary.class
)
.setParameter("customerId", customerId)
.getResultList();
~~~

`select new fully.qualified.ClassName(...)` is a JPQL constructor expression. Hibernate invokes the matching constructor to create the result objects.

Advantages:

- Explicitly selects only the necessary columns.
- Results are not managed entities.
- Readable API/query contract.
- Easy to serialize.
- Does not retain an entity graph just for display.

The constructor and argument types/order must match the select list. A record's canonical constructor can be used with compatible Hibernate/JPA versions; verify on your project's version.

## 9. Traditional DTO Classes

If not using records:

~~~java
public class OrderSummaryDto {

    private final Long id;
    private final String orderNumber;
    private final OrderStatus status;
    private final BigDecimal total;

    public OrderSummaryDto(
            Long id,
            String orderNumber,
            OrderStatus status,
            BigDecimal total) {
        this.id = id;
        this.orderNumber = orderNumber;
        this.status = status;
        this.total = total;
    }

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotal() { return total; }
}
~~~

JPQL constructor expressions still use the fully qualified class name:

~~~java
select new com.example.orders.OrderSummaryDto(
    o.id, o.orderNumber, o.status, o.total
)
from Order o
~~~

Immutable DTOs prevent accidental modification of display data and clearly express the query output. For classes with multiple constructors, ensure Hibernate selects the right constructor; more explicit mapping may be needed.

## 10. DTO Projections Do Not Live in the Persistence Context Like Entities

When a query returns `OrderSummary`, this object is not a managed `Order` entity. Therefore:

- Changing `summary.status` does not automatically generate an `UPDATE` for the orders table.
- There is no entity dirty checking for the DTO.
- The DTO has no Hibernate entity lazy associations.
- You cannot call `entityManager.remove(summary)`.
- You cannot merge a DTO like a regular entity.
- The query hydrates only the selected values.

This is usually desirable for a read model. If you need to update the order, load the entity in a command/use case or use an explicit update query with appropriate semantics.

## 11. Constructor Projections with Computations

DTOs can include expressions:

~~~java
public record CustomerSpend(
    Long customerId,
    String customerName,
    Long orderCount,
    BigDecimal totalSpend
) {}
~~~

~~~java
List<CustomerSpend> result = entityManager.createQuery(
    """
    select new com.example.CustomerSpend(
        c.id,
        c.name,
        count(o),
        sum(o.total)
    )
    from Customer c
    left join c.orders o
    group by c.id, c.name
    order by sum(o.total) desc
    """,
    CustomerSpend.class
).getResultList();
~~~

The query returns one summary row per customer. There is no need to load all orders into Java just to sum them.

Handle `sum(o.total)` potentially being null when a customer has no orders. The DTO field must accept null or the query must use `coalesce(sum(o.total), 0)` with a literal type compatible with your dialect/JPA.

## 12. Interface Projections in Spring Data JPA

Spring Data can create interface-based projections:

~~~java
public interface OrderListView {
    Long getId();
    String getOrderNumber();
    OrderStatus getStatus();
    BigDecimal getTotal();
}
~~~

Repository:

~~~java
List<OrderListView> findByCustomerId(Long customerId);
~~~

Spring Data can generate a proxy projection and select only the corresponding properties when it can determine that the projection is closed. This is a concise approach for simple read views.

However, inspect the generated SQL to confirm the provider selects only the required columns; nested projections, open projections, or computed expressions may cause the query to select more than expected.

## 13. Closed and Open Projections

A **closed projection** declares getters matching properties of the entity:

~~~java
public interface CustomerNameView {
    String getName();
    String getEmail();
}
~~~

Spring Data knows the required properties and can optimize the selection.

An **open projection** can use SpEL:

~~~java
public interface CustomerLabel {
    @Value("#{target.firstName + ' ' + target.lastName}")
    String getDisplayName();
}
~~~

With open projections, the framework may have to fetch broader entity/target state because the expression could access any property. Do not assume an open projection always reduces SQL columns.

If you only need to concatenate `firstName`/`lastName`, consider a JPQL constructor projection or a database expression with an explicit select list.

## 14. Nested Interface Projections and Associations

Example:

~~~java
public interface OrderView {
    Long getId();
    String getOrderNumber();
    CustomerView getCustomer();

    interface CustomerView {
        String getName();
    }
}
~~~

Nested projections are convenient for API/read models, but traversing associations can cause Spring Data/Hibernate to create joins or fetch more data than intended. Proxy structure and nested property resolution depend on the query/mapping.

Do not look at an interface alone and conclude an optimal SQL join is generated. Enable SQL logging, count statements, and inspect the actual rows/columns.

If a query needs a complex shape with multiple aggregates/joins, a constructor DTO usually gives you clearer control.

## 15. Spring Data Class-Based Projections

Records can be used:

~~~java
public record OrderListItem(
    Long id,
    String orderNumber,
    BigDecimal total
) {}
~~~

~~~java
List<OrderListItem> findByCustomerId(Long customerId);
~~~

Spring Data can use constructor parameter names to identify properties for class-based projections. For classes with multiple constructors, a constructor must be marked/recognized according to the Spring Data version's contract.

When a specific query is needed, use `@Query` with a JPQL constructor expression:

~~~java
@Query("""
    select new com.example.OrderListItem(
        o.id, o.orderNumber, o.total
    )
    from Order o
    where o.customer.id = :customerId
    """)
List<OrderListItem> findItems(Long customerId);
~~~

This is explicit and makes SQL intent easy to review.

## 16. Dynamic Projections

Spring Data can accept a projection type as a parameter:

~~~java
<T> Collection<T> findByCustomerId(
    Long customerId,
    Class<T> type
);
~~~

The caller selects the projection type:

~~~java
Collection<OrderListView> views =
    repository.findByCustomerId(customerId, OrderListView.class);

Collection<Order> entities =
    repository.findByCustomerId(customerId, Order.class);
~~~

Dynamic projections are useful when multiple use cases need different read shapes. However, do not turn a repository into an ambiguous API letting callers arbitrarily select unrestricted entity graphs. Keep projection types purposeful and check the SQL for each case.

## 17. Tuple Projection

JPA `Tuple` allows accessing results by alias:

~~~java
List<Tuple> rows = entityManager.createQuery(
    """
    select
        o.id as id,
        o.orderNumber as number,
        o.total as total
    from Order o
    where o.status = :status
    """,
    Tuple.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
~~~

Reading values:

~~~java
for (Tuple row : rows) {
    Long id = row.get("id", Long.class);
    String number = row.get("number", String.class);
    BigDecimal total = row.get("total", BigDecimal.class);
}
~~~

`Tuple` is convenient for dynamic queries or results with varying structures. The drawback is that alias/type mismatches are usually caught only at runtime; DTO constructors/records provide a clearer compile-time contract.

## 18. Object[] Projection and Why to Limit Its Use

~~~java
List<Object[]> rows = entityManager.createQuery(
    "select o.id, o.orderNumber, o.total from Order o"
).getResultList();
~~~

Accessing elements:

~~~java
Long id = (Long) rows.get(0)[0];
String number = (String) rows.get(0)[1];
BigDecimal total = (BigDecimal) rows.get(0)[2];
~~~

Problems:

- Indexes depend on select order.
- Casts are error-prone.
- Code does not self-document field names.
- Refactoring the query can cause runtime failures.
- Difficult to share the contract with APIs/services.

`Object[]` can still be useful for small scripts or ad-hoc queries, but for long-lived production code, prefer DTOs, records, or aliased `Tuple`s.

## 19. Native SQL Projections

When SQL-specific features, window functions, CTEs, vendor functions, or specially tuned query plans are needed, native SQL can be appropriate.

Spring Data example:

~~~java
@Query(
    value = """
        select
            o.id as id,
            o.order_number as orderNumber,
            o.total as total
        from orders o
        where o.customer_id = :customerId
        order by o.created_at desc
        """,
    nativeQuery = true
)
List<Map<String, Object>> findNativeSummary(Long customerId);
~~~

Map result types and alias handling depend on Spring Data/provider/driver. For complex native DTO results, consider `@SqlResultSetMapping`, `ConstructorResult`, `ColumnResult`, or custom repository JDBC mapping.

Native SQL carries clearer responsibility for table/column names, dialect, and tenant/security predicates; do not assume ORM filters/soft-delete restrictions are automatically appended to raw SQL.

## 20. @SqlResultSetMapping for Native DTOs

JPA allows declaring:

~~~java
@SqlResultSetMapping(
    name = "OrderSummaryMapping",
    classes = @ConstructorResult(
        targetClass = OrderSummaryDto.class,
        columns = {
            @ColumnResult(name = "id", type = Long.class),
            @ColumnResult(name = "order_number", type = String.class),
            @ColumnResult(name = "total", type = BigDecimal.class)
        }
    )
)
~~~

The native query can then reference the mapping name via the appropriate API.

The benefit is clearly defining conversion into the DTO constructor. However, you must test aliases, numeric types, and driver output on the actual DB; some databases return numeric types different from Java expectations unless explicitly cast.

For simple queries, JPQL DTO projections are generally more portable and require less mapping metadata.

## 21. Selecting Specific Fields Instead of SELECT *

A projection query:

~~~java
select new com.example.OrderListItem(
    o.id, o.orderNumber, o.total
)
from Order o
~~~

can select three columns. An entity query may need many mapped columns to hydrate the full entity state, depending on mapping and bytecode enhancement/provider optimization.

Reducing columns helps achieve:

- Fewer bytes transferred from the DB.
- Less conversion/hydration work.
- Fewer Java allocations.
- Lower risk of accidentally loading sensitive columns.
- A clearer read model/API contract.

However, if the query filters/orders/joins on another index, the DB may still read many pages. Projection does not replace index/query plan design.

## 22. Fetch Plan: Projection or Entity Graph?

There are two distinct needs:

**A. Need a fixed read shape:** use a DTO/projection.

~~~java
select new com.example.OrderDetail(
    o.id, o.orderNumber, c.name, o.total
)
from Order o
join o.customer c
where o.id = :id
~~~

**B. Need the domain entity and part of its associations for further processing:** use an entity query with a fetch plan.

~~~java
@EntityGraph(attributePaths = {"customer", "lines"})
Optional<Order> findWithCustomerAndLinesById(Long id);
~~~

EntityGraph controls the fetch plan; it does not turn an entity result into a DTO. Fetched associations remain managed objects in the Persistence Context.

Do not use EntityGraph merely to return JSON when a DTO is the more appropriate contract.

## 23. N+1 Queries Caused by Lazy Associations

Example:

~~~java
List<Order> orders = repository.findAll();

for (Order order : orders) {
    String customerName = order.getCustomer().getName();
}
~~~

If `customer` is LAZY, this can emit:

~~~text
SELECT orders ...                     1 query
SELECT customer WHERE id = ?         N queries
~~~

Each individual query may be fast, but total latency and connection usage increase.

Options:

- DTO projection joining customer name.
- Fetch join for the needed entity graph.
- Repository use-case-specific EntityGraph.
- Batch fetching for multiple proxies/collections.
- Adjust the use case to fetch only needed data.

Choose a solution based on expected cardinality and SQL shape; do not switch every association to EAGER just to hide N+1.

## 24. DTO Joins Avoid Hydrating Associated Entities

If a list view only needs the customer's name:

~~~java
public record OrderRow(
    Long id,
    String number,
    String customerName,
    BigDecimal total
) {}
~~~

~~~java
select new com.example.OrderRow(
    o.id,
    o.orderNumber,
    c.name,
    o.total
)
from Order o
join o.customer c
where o.status = :status
~~~

Hibernate joins the customer table to fetch `c.name`, without necessarily hydrating a managed `Customer` entity for every row.

This is a suitable read model for list tables. If customer is optional, use `left join` and a nullable DTO field to preserve orders without a customer.

## 25. To-Many Joins Create Duplicate Parent Rows

Query:

~~~java
select o
from Order o
join o.lines l
where l.sku = :sku
~~~

An Order with multiple matching lines can appear multiple times in the SQL result. `select distinct o` can help eliminate duplicate entity results depending on query semantics/provider.

However, SQL `DISTINCT` across many selected columns does not always reduce database work; Hibernate handles entity identity/deduplication depending on the query type.

If you only want to check whether an order has a matching line, `exists` can be suitable:

~~~java
select o
from Order o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.sku = :sku
)
~~~

Choose a query shape that expresses the condition rather than joining to-many unnecessarily.

## 26. Fetch-Joining One Collection

~~~java
select distinct o
from Order o
left join fetch o.lines
where o.id = :id
~~~

Useful when both `Order` and `lines` are needed in the same unit of work. However, SQL rows are multiplied by the number of lines. If multiple to-many collections are fetched simultaneously, row multiplication can become very large.

For example, 100 Orders × 10 Lines × 5 Discounts can produce around 5,000 joined rows, even though there are only 100 root entities.

Do not fetch every collection just because you “want to avoid N+1”. Measure cardinality, bytes, and hydration cost.

## 27. Multiple Bag Fetch and Collection Explosion

Mapping multiple `List` collections (bag semantics) and fetch-joining them simultaneously can trigger `MultipleBagFetchException` in Hibernate, or cause Cartesian multiplication if the mapping/collection types allow it.

Instead of fetching all collections simultaneously:

- Fetch one collection and batch-fetch the other.
- Use multiple controlled queries within the same persistence context.
- Use DTO projections with aggregations/subqueries.
- Split the read model into separate endpoints/queries.
- Consider Set/list semantics only when domain ordering/duplicates allow.

Changing `List` to `Set` solely to dodge an exception can alter domain semantics and equality requirements; do not do this mechanically.

## 28. EntityGraph Does Not Guarantee a Single SQL Statement

~~~java
@EntityGraph(attributePaths = {"customer", "lines"})
Optional<Order> findById(Long id);
~~~

EntityGraph describes the associations to fetch. The provider may execute joins or secondary selects depending on mapping, query, and version.

Therefore:

- Inspect SQL statements.
- Check collection cardinality.
- Confirm no lazy SQL occurs after the service returns.
- Check pagination if the graph contains to-many associations.
- Check cache interactions.

EntityGraph is a tool to specify fetch requirements, not a contract guaranteeing “always exactly one SELECT”.

## 29. Aggregate Queries for Dashboards

Do not load all payments to calculate revenue:

~~~java
List<Payment> payments = paymentRepository.findByDateBetween(from, to);
BigDecimal total = payments.stream()
    .map(Payment::getAmount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Consider aggregating in the DB instead:

~~~java
BigDecimal total = entityManager.createQuery(
    """
    select sum(p.amount)
    from Payment p
    where p.paidAt >= :from
      and p.paidAt < :to
      and p.status = :status
    """,
    BigDecimal.class
)
.setParameter("from", from)
.setParameter("to", to)
.setParameter("status", PaymentStatus.PAID)
.getSingleResult();
~~~

The database can use indexes and aggregate execution without turning every `Payment` into Java objects. Null results when no rows match must be handled explicitly.

## 30. GROUP BY Returning Summary Rows

~~~java
public record DailySales(
    LocalDate date,
    Long orderCount,
    BigDecimal total
) {}
~~~

~~~java
List<DailySales> daily = entityManager.createQuery(
    """
    select new com.example.DailySales(
        o.businessDate,
        count(o),
        sum(o.total)
    )
    from Order o
    where o.businessDate >= :from
      and o.businessDate < :to
    group by o.businessDate
    order by o.businessDate
    """,
    DailySales.class
)
.setParameter("from", from)
.setParameter("to", to)
.getResultList();
~~~

One row per day instead of one entity per order. This is a suitable choice for dashboards/reporting.

Consider DB grouping semantics, timezone/business date definitions, null amounts, and indexes on filter/group columns.

## 31. EXISTS and Scalar Subqueries

If you only need to know whether a customer has an overdue order:

~~~java
select c.id
from Customer c
where exists (
    select 1
    from Order o
    where o.customer = c
      and o.dueDate < :today
      and o.status <> :paid
)
~~~

There is no need to load `Customer` and the `Orders` collection. `EXISTS` expresses an existence condition; the optimizer can use semi-join/index strategies.

If an order count is needed, use a `count` subquery/aggregate instead of loading the collection and calling `.size()`. With lazy collections, `.size()` may emit a count SQL or load the collection depending on mapping/provider; do not rely on unmeasured behavior.

## 32. Pagination with DTO Projections

Spring Data example:

~~~java
@Query("""
    select new com.example.OrderListItem(
        o.id, o.orderNumber, o.total
    )
    from Order o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<OrderListItem> findItems(
    OrderStatus status,
    Pageable pageable
);
~~~

The projection reduces hydrated data per row. `Page` typically requires an additional count query to compute total pages; with complex queries, the count query can be expensive.

If the UI only needs “is there a next page”, `Slice` or `Window` (depending on Spring Data version) can avoid a full count. Inspect the generated count query and actual SQL.

## 33. Offset Pagination and the Cost of Large Offsets

~~~java
query.setFirstResult(100000);
query.setMaxResults(50);
~~~

Large offsets can require the database to scan/skip many rows before returning 50 rows. When the table changes while users browse, rows can repeat or be skipped depending on sort order.

Use offset pagination when:

- The dataset is moderate.
- Users need to jump to page number N.
- Sorting is stable.
- The query plan is adequate.

For batch processing or large infinite scrolling, consider keyset pagination.

## 34. Keyset Pagination for Large Lists

~~~java
List<OrderListItem> page = entityManager.createQuery(
    """
    select new com.example.OrderListItem(
        o.id, o.orderNumber, o.total
    )
    from Order o
    where o.status = :status
      and (
          o.createdAt < :lastCreatedAt
          or (
              o.createdAt = :lastCreatedAt
              and o.id < :lastId
          )
      )
    order by o.createdAt desc, o.id desc
    """,
    OrderListItem.class
)
.setParameter("status", status)
.setParameter("lastCreatedAt", cursor.createdAt())
.setParameter("lastId", cursor.id())
.setMaxResults(pageSize)
.getResultList();
~~~

The cursor contains all sort keys needed for deterministic ordering. Add a unique tie-breaker like ID to avoid skipping/duplicating rows with identical timestamps.

Keyset pagination suits next/previous scrolling; it does not inherently support jumping to page 500 without storing cursor history.

## 35. Projections Do Not Automatically Solve Pagination over To-Many Fetch Joins

An entity query:

~~~java
select distinct o
from Order o
left join fetch o.lines
order by o.createdAt desc
~~~

combined with pagination can hit limitations because database pagination operates on joined rows rather than root entities. Hibernate may warn, execute pagination in memory, or behave differently depending on config/version.

Common solutions:

1. Query page root IDs/DTOs first.
2. Query the entity graph/children for those page IDs if genuinely needed.
3. Preserve explicit page order when assembling results.
4. Or use direct DTO projection/grouping.

Do not suppress collection-fetch pagination warnings without understanding the memory impact; it can turn a 50-row query into loading the entire result set and slicing in the JVM.

## 36. Two-Step Loading: Page IDs Then Load Graph

Step 1:

~~~java
List<Long> ids = entityManager.createQuery(
    """
    select o.id
    from Order o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("status", status)
.setMaxResults(50)
.getResultList();
~~~

Step 2:

~~~java
List<Order> orders = entityManager.createQuery(
    """
    select distinct o
    from Order o
    left join fetch o.customer
    left join fetch o.lines
    where o.id in :ids
    """,
    Order.class
)
.setParameter("ids", ids)
.getResultList();
~~~

An `IN` query does not guarantee returning results in the order of the input IDs. If order matters, re-sort according to the ID list or use an appropriate order expression.

With two queries in the same transaction, data may change between step 1 and step 2 depending on isolation. Determine the required snapshot/consistency semantics.

## 37. Streaming and Cursors When Reading Many Rows

Avoid:

~~~java
List<Order> all = repository.findAll();
~~~

when there are millions of rows.

Options:

- Page/chunk.
- Keyset pagination.
- Hibernate scroll/cursor.
- Spring Data `Stream<T>` when supported by query/driver/transaction.
- DTO/scalar projection.
- Database export/bulk tools.

Streaming does not mean data automatically consumes zero memory. Driver fetch size, persistence context, transaction, and consumer code all affect buffering.

## 38. Spring Data Stream<T> Requires Closing the Resource

Example:

~~~java
@Query("select o from Order o where o.status = :status")
Stream<Order> streamByStatus(OrderStatus status);
~~~

Usage:

~~~java
@Transactional(readOnly = true)
public void processPending() {
    try (Stream<Order> stream =
             repository.streamByStatus(OrderStatus.PENDING)) {
        stream.forEach(this::process);
    }
}
~~~

The stream must be closed to release the JDBC ResultSet/statement/connection. The transaction must remain active during consumption if required by the provider.

If the stream returns entities, the Persistence Context can still accumulate managed entities. Combine clear/detach in a cursor-compatible way, or use a DTO/scalar stream. Do not clear mid-cursor without testing driver/provider behavior and entity references.

## 39. Read-Only Queries and Projections Are Two Different Choices

Hibernate/Spring can optimize read-only behavior:

~~~java
@Transactional(readOnly = true)
public List<Order> listOrders() {
    return repository.findAll();
}
~~~

Read-only transactions/hints can reduce some dirty-checking work depending on integration, but the results are still entity objects and can still occupy the Persistence Context.

DTO projections change the **result shape** and do not hydrate an entity graph. The two techniques can be combined where appropriate, but they do not replace each other.

If data is only needed for display, a projection usually expresses the intent more clearly than loading entities and marking them read-only.

## 40. Entity Queries Can Leverage L1/L2 Cache

Entity loads can benefit from the first-level identity map and L2 entity cache. If a use case needs entities that are already cached, loading entities can be faster and cheaper than a DTO query that must re-query columns.

Therefore, projections are not always faster:

- An L2 hit can avoid a DB round trip for an entity.
- Projections usually need SQL to fetch selected fields.
- DTO queries may not use entity caches the way entity loads do.
- Query cache is a separate mechanism.
- Cache invalidation/consistency also has a cost.

Measure the actual workload; choose projections to reduce data/managed state, not based on a slogan that “DTOs are always fast”.

## 41. Entity Projections vs. Update Semantics

A query returning an entity:

~~~java
Order order = entityManager.createQuery(
    "select o from Order o where o.id = :id",
    Order.class
)
.setParameter("id", id)
.getSingleResult();

order.changeShippingAddress(address);
~~~

The entity is managed; changes can be written by dirty checking on flush.

DTO projection:

~~~java
OrderEditView view = ...;
~~~

Modifying a DTO does not update the entity. To write changes, the service must:

- Load the entity and apply a command/domain method; or
- Execute an explicit update query with appropriate optimistic locking/audit semantics.

Do not treat a read-model DTO as a pseudo-entity and `merge()` all client fields; doing so easily overwrites unloaded or non-editable fields.

## 42. Partial Entity Selection Is Not a DTO

A query selecting only a few properties while declaring the result type as an entity:

~~~java
select new Order(o.id, o.orderNumber)
from Order o
~~~

is not a portable way to create a managed partial entity. JPA entities have a full identity/state contract; a partial constructor object may not be a managed entity with the semantics you expect.

Avoid constructing incomplete entity objects to serve as read DTOs. Use a dedicated DTO class/record to prevent confusion and unintended dirty checking.

## 43. Lazy Basic Entity Fields

Hibernate can support lazy basic attributes with bytecode enhancement in certain configurations. This does not automatically turn an entity query into a projection query:

- The entity is still a managed object.
- Lazy basic fields may be loaded upon access.
- Enhancement/build configuration must be correct.
- Serialization can trigger field loads.
- SQL count/columns depend on mapping/provider.

If a use case only needs a few stable columns, a DTO projection is usually simpler and easier to control than relying on lazy basic field enhancement.

## 44. One Query for Many Use Cases or Multiple Projections?

A repository can provide:

~~~java
Optional<Order> findById(Long id);

Optional<OrderDetailView> findDetailViewById(Long id);

Page<OrderListItem> findListItems(
    OrderStatus status,
    Pageable pageable
);

Long countByStatus(OrderStatus status);
~~~

Each method has a clear contract:

- Command/update paths fetch entities.
- Detail APIs fetch DTOs with exact fields.
- List pages fetch lightweight projections.
- Dashboards fetch aggregates.

Avoid a single “load everything” repository method where every caller picks a few properties. Also avoid creating hundreds of duplicate projection types; group by API/use-case boundary and reuse when contracts genuinely match.

## 45. Query Projections and Authorization

A projection only selects fields; it does not automatically verify whether the caller is allowed to view a row.

~~~java
select new com.example.CustomerSummary(c.id, c.name)
from Customer c
where c.tenantId = :tenantId
  and c.id = :id
~~~

Tenant/ownership/ACL predicates must still be applied according to the security model. Native SQL and bulk queries require the same policy.

Do not omit security predicates just because the DTO contains few fields. A small `CustomerSummary` returned for the wrong tenant is still a data leak.

## 46. Projections and Soft Delete/Filters

Entity-level filters or SQL restrictions can apply to ORM query paths depending on mapping/version, whereas native SQL projections do not automatically inherit every ORM restriction.

For JPQL DTOs, verify Hibernate generates the appropriate predicates. For native DTO queries, write explicit tenant/soft-delete/visibility predicates or rely on DB RLS/views with clear contracts.

Do not assume “not hydrating entities” means the query needs no security/visibility rules.

## 47. Grouping and SQL Aggregate Types

Aggregate queries have return types governed by JPQL/database semantics:

- `COUNT` usually returns `Long`.
- `SUM` returns a numeric type matching the expression per JPA rules.
- `AVG` has a return type per the expression/JPA.
- `MIN`/`MAX` return the type of the expression.
- Empty inputs can produce null for many aggregates except count.

DTO constructor parameter types must match query results. For `SUM(BigDecimal)`, use `BigDecimal`; do not coerce monetary values to `Double`.

If the DB returns unexpected numeric precision, run integration tests against the real DB.

## 48. DISTINCT and Duplicate Elimination

A projection query:

~~~java
select distinct o.customer.id
from Order o
~~~

can return distinct customer IDs in the DB.

An entity query with a fetch join:

~~~java
select distinct o
from Order o
left join fetch o.lines
~~~

may need to deduplicate root entity results. How Hibernate handles SQL `DISTINCT` and entity identity can vary by query shape/version.

If you only need unique scalar values, let the DB run `DISTINCT` on a scalar projection rather than loading entities and building a `Set` in Java.

## 49. Sorting and Computed Columns

When sorting a DTO by an expression:

~~~java
select new com.example.OrderListItem(
    o.id, o.orderNumber, o.total
)
from Order o
order by o.createdAt desc, o.id desc
~~~

`createdAt` does not necessarily have to be inside the DTO to be used in `ORDER BY`, depending on JPQL/provider semantics. However, when using Spring Data dynamic `Pageable`/sort, the property must be compatible with the query/projection mapping.

If sorting by a computed aggregate, check the database execution plan and stable ordering. Always add a unique tie-breaker when pagination needs deterministic order.

## 50. DTO Projections for Command Validation Can Be Stale

A summary DTO loaded at time T1 does not guarantee data is still valid at update time T2.

For example, a client receives `OrderEditView(status=PENDING)`, while another process confirms the order. When the client submits a command, the service should load the current managed entity and check state/version, or execute an update with an optimistic version predicate.

Do not use a stale projection as the source of truth to decide transitions when concurrency can modify the row.

## 51. Optimistic Locking with Projections

If the API needs to send the version to the client:

~~~java
public record OrderEditView(
    Long id,
    String status,
    long version
) {}
~~~

Query:

~~~java
select new com.example.OrderEditView(
    o.id, o.status, o.version
)
from Order o
where o.id = :id
~~~

Commands can send back the expected version. When updating, load the entity and compare versions or use an update query:

~~~sql
UPDATE orders
SET status = ?, version = version + 1
WHERE id = ? AND version = ?;
~~~

Check the affected row count. Using `@Version` on the entity is usually more convenient when using the managed entity path. The projection only supplies the version value; it does not automatically enable optimistic locking.

## 52. Native SQL Projections and Type Conversion

Native queries can return JDBC types such as:

- `BigInteger` or `BigDecimal` for numeric expressions depending on the driver.
- `Timestamp` for temporal columns.
- `String` for enum codes.
- `Object[]`/Tuple-like rows depending on the API.

Casting directly:

~~~java
Long count = (Long) query.getSingleResult();
~~~

can fail on drivers that return `BigInteger`. Use appropriate mapping/explicit SQL casts and integration tests against the DB driver.

For native DTOs, `@SqlResultSetMapping` or a custom row mapper provides more controlled conversion.

## 53. Query Count and Performance Testing

A projection query can still trigger N+1 if subsequent code accesses associations through proxies. Since DTOs usually lack proxy associations, this is easier to control, though the main query can still have many joins/rows.

Test:

- SQL statement count.
- Number of rows returned.
- Columns selected (SQL log/DB driver instrumentation).
- Query duration.
- Heap allocation/GC.
- Connection pool usage.
- DB execution plan.

Do not only assert “query runs once”; a single join query can return millions of rows due to Cartesian multiplication.

## 54. Integration Tests Comparing Entities and DTOs

Tests can exercise the same use case in both ways:

~~~java
@Test
void listProjectionReturnsRequiredData() {
    List<OrderListItem> items = repository.findListItems(
        OrderStatus.PENDING
    );

    assertThat(items)
        .extracting(OrderListItem::orderNumber)
        .contains("ORD-100");
}
~~~

For an entity query:

~~~java
@Test
void entityQueryReturnsManagedInstances() {
    Order order = entityManager.find(Order.class, orderId);

    assertTrue(entityManager.contains(order));
}
~~~

For a DTO:

~~~java
OrderListItem item = repository.findListItem(orderId);
assertFalse(entityManager.contains(item)); // DTO is not an entity.
~~~

Assertions must match actual methods; `EntityManager.contains()` expects an entity object, so DTO tests can check class/managed status as permitted by the API. The goal is to demonstrate that result shapes and state semantics differ.

## 55. Testing to Prevent Lazy SQL Beyond the Service Boundary

A regression test can:

1. Call the service returning the DTO.
2. Close the transaction/EntityManager.
3. Serialize the DTO to JSON.
4. Confirm no additional SQL is emitted.
5. Verify the response contains only permitted fields.

Contrast this with returning an entity directly, which might serialize and trigger lazy queries if OSIV is enabled. Do not let tests rely on an OSIV configuration that accidentally masks lazy-loading bugs.

## 56. Testing N+1 with a Query Counter

Use a datasource proxy, Hibernate statistics, or test instrumentation to count SQL statements.

Scenario:

- Create N orders and N customers.
- Load the list.
- Access the customer name.
- Measure statement count.
- Switch to a DTO projection join.
- Measure again.

If increasing N from 10 to 100 causes statement count to rise linearly, N+1 is likely present. However, some batch-fetch strategies generate queries in batches; inspect the SQL shape and correctness, not just a single number.

Hibernate Statistics are SessionFactory-wide; parallel tests can cause interference. Isolate the test workload.

## 57. Testing Pagination Against In-Memory Collection Fetching

Set up test data with many child rows and a small page size. Observe:

- Hibernate warnings/logs regarding collection-fetch pagination.
- Whether SQL contains `LIMIT`/`OFFSET`.
- Number of root entities and joined rows.
- Peak heap.
- Query count.
- Page boundaries without duplicates/missing rows.

If Hibernate handles pagination in memory, the test may pass, but a large production dataset will consume excessive memory. Prefer paging IDs/DTOs first and then fetching bounded associations.

## 58. Testing Projection Types and Null Values

DTO constructors must accept nulls when using LEFT JOIN:

~~~java
public record OrderCustomerView(
    Long orderId,
    String customerName
) {}
~~~

~~~java
select new com.example.OrderCustomerView(
    o.id,
    c.name
)
from Order o
left join o.customer c
~~~

If customer is null, `customerName` is null. Primitive constructors `long`/`int` cannot represent null; use wrappers `Long`/`Integer` or handle intentionally with `coalesce`.

Test empty aggregates, nullable fields, and numeric conversions on a real database.

## 59. Read Models and Write Models

An application can use:

- **Write model:** Domain entities/aggregates loaded and mutated within transactions.
- **Read model:** DTO/projections tuned per screen/report/API.
- **Reporting model:** Aggregates/materialized views or native queries.
- **Export model:** Streaming DTO/scalar rows via keyset pagination.

This is a separation by concern, not a requirement to adopt a CQRS framework. A single database can still support multiple query shapes.

Do not arbitrarily duplicate business rules across read/write models; read projections present data, while command paths still enforce domain invariants.

## 60. Result-Shape Selection Flow

~~~mermaid
flowchart TD
    A["Use case needs data"] --> B{"Mutate domain state?"}
    B -- "Yes" --> C["Load managed entity/aggregate"]
    C --> D["Fetch exact associations"]
    B -- "No" --> E{"Need full entity behavior?"}
    E -- "Yes" --> C
    E -- "No" --> F{"Single value or computation?"}
    F -- "Single value / aggregate" --> G["Scalar / COUNT / SUM / GROUP BY"]
    F -- "Multiple fields" --> H["DTO / record / interface projection"]
    G --> I{"Large dataset?"}
    H --> I
    I -- "Yes" --> J["Keyset / page / stream / cursor"]
    I -- "No" --> K["Limit rows and inspect SQL"]
    D --> K
    J --> L["Measure queries, rows, heap, latency"]
    K --> L
~~~

## 61. Checklist Before Writing a Repository Query

**Use Case Needs**

- [ ] Is it necessary to call domain methods or update the entity?
- [ ] Are all mapped fields needed, or only a few properties?
- [ ] Which associations are truly required?
- [ ] Can a scalar/aggregate be used instead of loading a collection?
- [ ] Is a DTO a clearer API/read contract than an entity?

**SQL and Fetch Plan**

- [ ] Does the select list contain only needed fields?
- [ ] Is there any N+1 or to-many Cartesian multiplication?
- [ ] Does `LEFT JOIN` vs `INNER JOIN` match semantics?
- [ ] Is pagination compatible with the fetch plan?
- [ ] Does sorting have a stable tie-breaker?
- [ ] Is a count query actually needed?
- [ ] Do native queries include tenant/soft-delete/security predicates?

**Lifecycle**

- [ ] Does the entity result need managed state?
- [ ] Is a DTO being mistaken for an entity?
- [ ] Could lazy loads happen outside the transaction?
- [ ] Are read-only hints being confused with projections?
- [ ] Has cache behavior been accounted for?
- [ ] Could a stale projection precede a command update?

**Testing and Measurement**

- [ ] Has the generated SQL been inspected?
- [ ] Are statement counts and row counts reasonable?
- [ ] Have heap/allocations been measured with a large dataset?
- [ ] Have null/type conversions been tested?
- [ ] Are pagination boundaries free of duplicates/misses?
- [ ] Does the DB query plan have suitable indexes?

## 62. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Always returning entities for list APIs | Hydrates unnecessary fields/state | DTO/interface projection |
| Loading a list then calling `.size()` | Fetches all rows just to count | `COUNT` |
| Loading a collection to sum values | Too many entities/heap | `SUM`/aggregate |
| DTO projection still accessing another entity proxy | N+1 still occurs elsewhere | Select required joined fields |
| Arbitrary SpEL in open projections | Framework may have to load broadly | Closed projection/DTO query |
| Long-term use of `Object[]` | Runtime cast/index errors | Record/DTO/Tuple |
| Fetch-joining multiple collections | Row multiplication/`MultipleBagFetch` | Multiple queries or projection |
| Paging with collection fetch join | In-memory pagination/large heap | Page IDs then load graph |
| Serializing entities directly | Lazy SQL/N+1/API coupling | DTO response |
| Merging DTOs as if entities | Unsafe state updates | Load entity + command |
| Assuming projections always beat caches | Ignores L2 hits and workload | Benchmark in practice |
| Native query omitting tenant predicate | Data leak | Explicit policy/DB RLS |
| Unclosed stream | Holds connection/resultset | try-with-resources + transaction |
| Keyset missing tie-breaker | Duplicate/missing page rows | Composite stable cursor |
| Nullable projection into primitive | Null conversion failure | Wrapper/coalesce |

## 63. Practice Exercises

1. Write a list endpoint returning full entities; measure SQL columns, statement count, and heap.
2. Switch to a 4-field Java record DTO; compare SQL and allocations.
3. Write a closed interface projection and an open projection; observe the select lists.
4. Create a `COUNT` query instead of `findAll().size()`.
5. Create a dashboard `SUM`/`GROUP BY` query instead of aggregating in Java.
6. Compare `Tuple`, `Object[]`, and DTO constructor projection for readability/type safety.
7. Trigger N+1 when accessing `Order.customer`; fix using a DTO join and EntityGraph, and re-measure.
8. Fetch two to-many collections and observe row multiplication/`MultipleBagFetch`.
9. Test pagination with a collection fetch join; inspect warnings and SQL limits.
10. Implement two-step loading: page IDs then fetch graph, preserving order.
11. Use keyset pagination with `(createdAt, id)` and test colliding timestamps.
12. Stream DTO rows, close the `Stream`, and verify connection release.
13. Return DTOs from a controller after transaction close; serialize without emitting SQL.
14. Test DTO null values from `LEFT JOIN` and empty aggregate results.
15. Compare entity L2 cache hits against DTO queries on the same workload.
16. Add `@Version` to a DTO read model, send an update command with expected version, and test conflict handling.
17. Write a native DTO mapping and test numeric/temporal types on PostgreSQL Testcontainers.
18. Use a query counter to enforce a regression limit on SQL statement count in a use case.

## 64. References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — JPQL, constructor expressions, Tuple, EntityManager, entity lifecycle, and query semantics.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — fetching, projections, HQL, pagination, batching, and Session behavior.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — interface/class projections, repository query methods, pagination, and streaming.
- [Spring Data Commons Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html) — closed/open/nested/dynamic projections.
- [Hibernate ORM Query Language](https://docs.hibernate.org/orm/current/querylanguage/html_single/Hibernate_Query_Language.html) — select lists, constructor expressions, aggregates, joins, and subqueries.

`current` documentation pages may describe versions newer than your project. Cross-check record projection APIs, `Window`/keyset pagination, native result mapping, and Hibernate query behavior against the exact Spring Data/Hibernate minor version you are running.

## 65. Summary

**Result shape is a query and lifecycle design decision, not just a Java return type.**

- Use **managed entities** when domain behavior, state mutation, cascade, dirty checking, or optimistic locking is needed.
- Use **DTO/record/interface projections** when a specific read shape is needed for lists/details/APIs.
- Use **scalars and aggregates** when only a single value, count, or summary is needed; do not load thousands of entities to compute in Java.
- Use **EntityGraph/fetch joins** when a controlled entity graph is required; monitor N+1, to-many cardinality, and pagination.
- Use **keyset/paging/streaming** to bound rows and resource lifetimes for large datasets.
- Use **native SQL/result mapping** when queries require DB-specific capabilities, while taking explicit responsibility for types, tenant/security predicates, and dialect.
- Inspect **SQL, row count, statement count, heap, cache, and transaction lifecycle**; do not infer performance solely from column counts or annotation names.

Before writing each repository method, ask: **which fields does the use case need to read, does it mutate domain state, how many rows does it need, and which associations?** Choose entities, DTOs, scalars, or aggregates based on those answers. When the result shape reflects the real requirement, Hibernate does less unnecessary work and the code expresses the use case's data contract more clearly.
