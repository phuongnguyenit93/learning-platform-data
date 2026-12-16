# Lazy Loading, Fetch Plans, and Unexpected Queries

## 1. Object Queries Do Not Fetch Only Root Rows

In applications using ORM (Object-Relational Mapping), queries frequently return objects related to other objects. For example, an `Order` has a `Customer` and a list of `OrderItem`s; a `Department` has many `Employee`s. When fetching an order, the application might need only its ID and status, or it might need both the customer and line items to render a detail view.

A query specification typically describes **which objects to find**, filter criteria, sorting, and pagination. Another decision is **which data graph must be loaded** to satisfy the use case. This decision is called the fetch plan.

When the fetch plan is unclear, the application can emit SQL while accessing attributes without the author realizing it. A loop that appears to merely read in-memory objects can generate dozens or hundreds of queries. Understanding lazy loading, eager loading, and fetch plans helps control when database access occurs, query counts, and loaded data volume.

## 2. Lazy Loading and Eager Loading

### Lazy Loading: Load Only When Needed

Lazy loading defers loading an association or attribute until the application actually accesses it. The ORM may return a proxy or managed collection. When the attribute is first read, the ORM checks persistence context state and may issue additional SQL to fetch the data.

Example with Jakarta Persistence:

```java
@Entity
class Order {
    @Id
    Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    List<OrderItem> items;
}
```

When querying `Order`, the application may receive order objects without `customer` and `items` yet loaded. If code later calls `order.getCustomer().getName()`, the ORM may load the customer; if it calls `order.getItems().size()`, the ORM may load the collection or issue a provider-appropriate query.

Lazy loading is beneficial when many use cases need only the root object. It avoids reading unused relational data and reduces initial data transfer. On the other hand, query timing depends on program execution paths. A getter, loop, mapper, or serializer can trigger SQL.

### Eager Loading: Data Needed Immediately Upon Load

Eager loading requires the relationship to be loaded when the object is fetched or before the load operation completes under ORM semantics. This does not mean the provider is forced to use a single SQL `JOIN` statement. The provider may use a join, secondary queries, or another strategy as long as the fetch contract is met.

In Jakarta Persistence, `@ManyToOne` and `@OneToOne` default to `EAGER`; `@OneToMany` and `@ManyToMany` default to `LAZY`. `FetchType.LAZY` is a hint to the provider in some mappings, so exact support may depend on the ORM and configuration. Verify the behavior of the provider in use.

Eager loading can suit relationships always required in every use case. However, marking too many relationships eager at the mapping level causes even simple queries to drag along substantial data and extra SQL. A single global eager mapping is rarely optimal across all screens, reports, and APIs.

### Lazy and Eager Are Fetch Timing; Fetch Strategy Is How Data Is Loaded

Two concepts are frequently confused:

- **Fetch timing:** whether data is loaded eagerly or lazily.
- **Fetch strategy:** whether data is fetched via `JOIN`, separate `SELECT`, batching, subselect, or another method.

For example, an eager relationship may be loaded via a separate `SELECT` rather than a `JOIN`. Conversely, a lazily mapped relationship can still be loaded immediately in a specific query if the fetch plan specifies `JOIN FETCH` or an entity graph.

## 3. Persistence Context and Lazy Initialization

The persistence context manages tracked entities within a unit of work. In Jakarta Persistence, `EntityManager` is tied to a persistence context; in Hibernate, `Session` plays an analogous role.

A persistence context typically handles:

- Maintaining entity identity: the same identifier within the same context is typically represented by the same managed instance.
- Tracking modifications for synchronization at flush time.
- Managing relationships and entity lifecycle states.
- Supplying data already in the context to avoid redundant reloads.
- Initializing proxies or lazy collections while sufficient context remains to access the database.

A detached entity or proxy (no longer attached to that context) is no longer managed by that context. If the application attempts to access an uninitialized lazy relationship after the context closes, Hibernate typically throws `LazyInitializationException`. Other providers may exhibit different behaviors and error messages.

Example:

```java
EntityManager em = entityManagerFactory.createEntityManager();
Order order;
try {
    order = em.find(Order.class, orderId);
} finally {
    em.close();
}

// Context is closed; if customer was not loaded,
// this access may fail.
String customerName = order.getCustomer().getName();
```

The solution is not keeping the context open indefinitely. Determine the data required for the use case, load it inside appropriate transaction/service boundaries, and transform it into DTOs or structures independent of the persistence context.

## 4. N+1 Queries: Queries Multiplying with Object Count

An N+1 query occurs when an application runs one query to retrieve N root objects and then issues an additional query for each object when accessing a lazy relationship.

Example:

```java
List<Order> orders = entityManager.createQuery(
    "select o from Order o where o.status = :status", Order.class)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

One execution might produce SQL like:

```sql
SELECT * FROM orders WHERE status = 'PAID';

SELECT * FROM customers WHERE id = ?; -- first order
SELECT * FROM customers WHERE id = ?; -- second order
SELECT * FROM customers WHERE id = ?; -- third order
-- ...
```

The total query count can be one query for orders plus N queries for customers. If N grows from 10 to 500, database round trips can grow nearly proportionally. Returned data may remain accurate, yet latency and database load spike dramatically.

### Why Is N+1 Easy to Miss?

- With only a few rows in development, the query count is small and slowness goes unnoticed.
- Getters look like in-memory property reads yet can trigger SQL.
- Entity-to-DTO mappers can traverse relationships unnoticed by the query author.
- JSON serializers may invoke getters while building responses.
- Templates, logs, debuggers, or `toString()` may access lazy collections.
- One query may run in the service layer while secondary queries trigger in the presentation layer.

N+1 is not limited to `@OneToMany`. Lazy `@ManyToOne` associations can also trigger one extra query per entity if related objects are not already in the persistence context or batch-fetched.

## 5. Regular JOIN Is Not Fetch Join

In JPQL, `JOIN` can be used to filter or reference an association in query criteria. It does not necessarily instruct the ORM to initialize that association in the entity result. `JOIN FETCH` specifies that the association must be loaded alongside the query result.

Example using `JOIN` for filtering:

```jpql
select o
from Order o
join o.customer c
where c.region = :region
```

The query uses `customer` to filter orders. If `customer` is mapped lazily, joining on it in criteria does not automatically mean full customer details are loaded in the fetch plan.

Example using fetch join:

```jpql
select distinct o
from Order o
left join fetch o.customer
where o.status = :status
```

`left join fetch` instructs loading `customer` together with `order`, including orders without a linked customer. This usually avoids a separate customer query per order.

`distinct` in JPQL requests deduplicating root entity results according to query semantics. Joining a collection can generate multiple SQL rows per root entity; deduplicating entity results does not necessarily reduce the intermediate rows the database must process.

## 6. Collection Fetch Joins and Row Multiplication Risk

Fetch-joining a to-one association is usually easier to control than fetch-joining a collection. When joining a collection, each child element adds an SQL result row for the root entity.

Suppose an order has 5 items:

```jpql
select o
from Order o
left join fetch o.items
where o.id = :id
```

SQL may return 5 rows repeating the order details alongside each item. The ORM merges those rows into a single `Order` entity with its `items` collection.

Fetch-joining two collections simultaneously, such as `items` and `payments`, can multiply row counts by the product of both collection sizes. An order with 5 items and 3 payments can produce 15 intermediate row combinations. This increases data transfer, memory usage, and entity hydration overhead.

Some ORMs or mappings also restrict fetching multiple bag collections simultaneously; Hibernate may throw `MultipleBagFetchException` in certain scenarios. Do not blindly solve problems by joining every collection. Consider batch fetching, separate grouped queries, DTO projections, or loading parts as needed.

## 7. Choosing a Fetch Plan per Use Case

A fetch plan describes the data graph required for a business operation. For the same `Order` entity, different use cases need different data:

| Use Case | Data Typically Needed |
| --- | --- |
| Order list | ID, creation date, status, total amount |
| List with customer name | List fields plus customer name |
| Order detail page | Customer, items, products, and shipping info |
| Summary report | Aggregated columns; full entities not necessarily required |
| Status update job | Entity and only relationships needed by update rules |

Do not mark all relationships eager just because one detail page needs rich data. Specify fetch plans at the query or repository method level per use case.

## 8. Using EntityGraph to Describe Graphs to Load

Jakarta Persistence supports entity graphs to specify attributes to fetch for an operation. This separates fetch plans from JPQL and base mappings.

Example graph declaration:

```java
@Entity
@NamedEntityGraph(
    name = "Order.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
class Order {
    // fields and mappings
}
```

Applying the graph to a query:

```java
EntityGraph<?> graph = entityManager.getEntityGraph("Order.withCustomer");

List<Order> orders = entityManager.createQuery(
        "select o from Order o where o.status = :status", Order.class)
    .setParameter("status", OrderStatus.PAID)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

Two common hints:

- `jakarta.persistence.fetchgraph`: attributes included in the graph are treated as eager for the operation; attributes absent from the graph are treated as lazy.
- `jakarta.persistence.loadgraph`: attributes included in the graph are treated as eager; attributes absent from the graph retain their mapping's fetch configuration.

An entity graph describes which data must be fetched; it does not force the provider to use a single SQL `JOIN`. The provider still picks a suitable execution strategy and may load extra state beyond the graph as permitted by the implementation. Inspect actual SQL and query counts after adding graphs.

For nested relationships, subgraphs can describe deeper paths, e.g., `Order → items → product`. Avoid creating overly deep or broad graphs when the use case does not need all of that data.

## 9. Batch Fetching: Grouping Multiple Lazy Loads

Batch fetching mitigates N+1 by combining multiple identifiers awaiting load into a single query with an `IN` predicate or equivalent strategy.

Instead of:

```sql
SELECT * FROM customers WHERE id = ?;
SELECT * FROM customers WHERE id = ?;
SELECT * FROM customers WHERE id = ?;
```

the ORM can fetch in batches:

```sql
SELECT * FROM customers WHERE id IN (?, ?, ?, ...);
```

In Hibernate, batch size can be configured at the mapping or default configuration level, for example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@BatchSize(size = 32)
Customer customer;
```

Or configure `hibernate.default_batch_fetch_size` according to the active Hibernate version and setup. For collections, batch fetching can similarly group collections needing initialization.

Batch fetching is helpful when many lazy associations must be accessed without letting `JOIN`s multiply rows. It cuts round trips from roughly N down to roughly the number of batches. However, it does not guarantee a constant query count in every scenario; batch size, entities already in the context, and access paths affect the outcome.

Batch fetching is a Hibernate or provider feature/strategy, not a universal guarantee that every ORM groups queries identically.

## 10. Subselect Fetching

Another Hibernate strategy is subselect fetching. When a group of entities is loaded by a query, the ORM can reuse that query as the basis to load the corresponding collection for the whole group when needed, rather than issuing one query per entity.

Hibernate configuration example:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
List<Employee> employees;
```

When the collection of one department in the batch is accessed, Hibernate can load collections for all departments from the prior query result using a single subselect query. This can work well when collections are routinely accessed across an entire batch of entities.

Subselect fetching may load more data than needed if only a few collections are actually accessed. It also depends on how Hibernate tracks the preceding query and version. Measure data volume and query counts in realistic cases.

## 11. DTO Projections: Fetching Only What Is Returned

If an API or screen needs only a handful of fields, a DTO projection query is usually preferable to loading entities plus multiple relationships and converting later.

JPQL constructor expression example:

```java
public record OrderSummary(
    Long id,
    String customerName,
    BigDecimal totalAmount
) {}

List<OrderSummary> summaries = entityManager.createQuery(
    "select new com.example.OrderSummary(o.id, c.name, o.totalAmount) " +
    "from Order o join o.customer c " +
    "where o.status = :status",
    OrderSummary.class)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

The query selects only required columns and returns DTOs. It avoids constructing an unnecessary entity graph and reduces the risk of getters or serializers triggering lazy loading.

Projections are especially suited for lists, reports, and read-only APIs. For entity updates, weigh keeping managed entities and change-synchronization rules. DTOs do not replace entities everywhere; they are read models suited when output shapes are well defined.

## 12. Pagination Alongside Collection Fetch Joins

Paginating on a collection fetch-join query demands special care. One root entity can occupy multiple SQL rows because of its collection. Applying `LIMIT/OFFSET` directly to SQL rows can cut across child items and leave collections incomplete.

Depending on provider and version, the ORM may warn, reject, or load many rows and paginate in memory. Specific handling varies; in-memory pagination can load massive datasets even when the response asks for a small page.

A generally safer approach:

1. Query a page of root entity IDs using stable filtering and ordering.
2. Query the entities with required collections using those IDs.
3. Re-sort results to match the first page's ID order if the second query does not preserve that order.

Conceptual example:

```java
List<Long> pageIds = entityManager.createQuery(
        "select o.id from Order o " +
        "where o.status = :status order by o.createdAt desc, o.id desc",
        Long.class)
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();

List<Order> page = entityManager.createQuery(
        "select distinct o from Order o " +
        "left join fetch o.items " +
        "where o.id in :ids", Order.class)
    .setParameter("ids", pageIds)
    .getResultList();
```

The second query may return rows in an order different from `pageIds`, so restore ordering if page ordering is part of the API contract. Also handle empty pages and DBMS limits on `IN` parameter counts.

If only display data is needed, a paginated DTO projection is usually simpler and more economical.

## 13. Unexpected Generated Queries

SQL does not originate solely on lines invoking repository queries. Many operations that appear not to hit the database can trigger lazy loading:

### Entity-to-DTO Mappers

```java
OrderResponse toResponse(Order order) {
    return new OrderResponse(
        order.getId(),
        order.getCustomer().getName(),
        order.getItems().stream().map(this::toItem).toList()
    );
}
```

The mapper accesses `customer` and `items`, potentially issuing SQL per order. Treat mappers as part of the fetch plan rather than assuming they are pure transformations.

### JSON Serialization

Serializers can invoke getters to build JSON. Returning entities directly from endpoints lets serialization trigger multiple lazy relationships, causing N+1 queries or errors if the persistence context has closed. Entities may also contain bidirectional references leading to reference cycles or infinite recursion.

Response DTOs make public API data explicit and prevent serializers from deciding which entity graph gets loaded.

### `toString`, `equals`, and `hashCode`

If these methods access lazy collections or associations, logging, debuggers, or inserting entities into a `Set` can emit unexpected SQL. `equals`/`hashCode` must also be designed carefully around entity identity and pre-/post-persist lifecycles. Avoid automatically including entire associations in these methods.

### Templates, Debuggers, and Logging

A template rendering `order.customer.name` can trigger a query. Debugger tools expanding object trees or loggers invoking `toString()` can also access attributes. When investigating unexpected SQL, trace every property read path, not just repository queries.

## 14. Open Session in View Can Mask Issues

Some applications keep the persistence context open throughout the HTTP request lifecycle (commonly called Open Session in View, OSIV). This lets views or serializers access lazy associations after a service method finishes.

While it prevents immediate lazy initialization exceptions, it shifts query execution into the presentation layer. An endpoint may return a successful response while issuing numerous SQL queries during serialization, outside the transaction boundaries the team believed it controlled.

OSIV does not solve N+1. It merely extends the window during which lazy loading can occur. Decide intentionally based on architecture, transaction consistency, and observability. For APIs needing clear data contracts, loading required data in the service/repository per use case, mapping to DTOs, and closing the context before serialization is usually easier to control.

## 15. Flushes and Extra Queries Not Caused by Lazy Loading

In an ORM, a query may trigger a flush beforehand so the query observes pending changes under persistence context synchronization rules. Thus, when inspecting SQL, distinguish between:

- `SELECT` caused by lazy association initialization.
- `SELECT` from the application's own query.
- `INSERT`/`UPDATE`/`DELETE` flushed prior to a query or at transaction commit.
- Queries supporting version checks, locking, or provider strategies.

For example, an application mutates an entity's status and then runs a JPQL query. Under suitable flush modes, the ORM may issue an `UPDATE` before the `SELECT`. This is not N+1, yet it is still generated SQL that someone looking only at the query line might not expect.

Do not tweak flush modes to hide performance symptoms without understanding impacts on consistency and query accuracy.

## 16. Observing Fetch Plans and Actual Query Counts

Fetch plans must be verified against actual SQL rather than inferred from annotations or JPQL alone.

Ways to observe:

- Enable SQL logging in development or test environments.
- Enable bind-parameter logging when inspecting parameter values, while avoiding sensitive data leaks in logs.
- Use Hibernate statistics or datasource metrics to count statements and measure timings.
- Use a datasource proxy or query observability tool to capture call counts, durations, and stack traces.
- Run `EXPLAIN` on representative SQL to inspect database plans.

When checking for N+1, test with varying counts of root entities. If query counts grow roughly linearly with entity count when accessing the same association, evaluate fetch joins, entity graphs, or batch fetching.

Do not judge solely by runtime on a small dataset. A single query with an overly wide `JOIN` can be slower than a few small batched queries; low SQL count does not automatically mean better performance. Measure round trips, returned row counts, data volume, duration, and memory consumption.

## 17. Testing Fetch Plans per Use Case

A thorough test verifies both data correctness and query behavior:

1. Populate data with multiple root entities, present and missing associations, and collections of varying sizes.
2. Execute the repository/service method within a controlled transaction and persistence context.
3. Read the exact fields required by the API or use case.
4. Record SQL counts before and after reading those fields.
5. Verify no unexpected extra queries occur while converting entities to DTOs or serializing responses.
6. Repeat with larger entity counts to catch query counts scaling with N.
7. Verify returned data remains complete without duplicates or omissions caused by `JOIN`s and pagination.

Avoid writing tests brittlely tied to exact SQL alias names or provider formatting. Assert statement counts, result correctness, and meaningful performance properties. If tests count queries, use Hibernate statistics or datasource instrumentation suited to your environment.

## 18. Workflow for Choosing a Fetch Strategy

When designing an object query, follow this sequence:

1. **Determine output data:** Does the use case need root entities, to-one associations, collections, or only a few columns?
2. **Trace access paths:** Which mappers, serializers, templates, `toString` calls, and getters will execute?
3. **Choose a fetch plan:** Use fetch joins for suitable relationships, entity graphs for use-case-specific graphs, batch/subselect when loading multiple relationships without wide joins, or DTO projections for read models.
4. **Account for pagination:** Avoid directly fetch-joining collections alongside pagination if the provider would load all rows into memory.
5. **Set transaction boundaries:** Load necessary data while the context is open, then return DTOs or detached-safe results.
6. **Measure actual SQL:** Check query counts, row counts, data transfer, timing, and database plans.
7. **Test as data scales:** Confirm no N+1 and no Cartesian explosion occur.

## Conclusion

Lazy loading defers relational data until accessed; eager loading requires data to be available during load operations. Fetch plans determine the data graph per use case, and execution strategies can use `JOIN`, `SELECT`, batching, or subselects. When these decisions are left implicit, getters, mappers, serializers, or logging can emit unexpected SQL.

To keep object queries under control, design fetch plans around real use cases, watch for N+1 queries and row multiplication, apply entity graphs, fetch joins, batch fetching, or DTO projections appropriately, and verify with actual SQL and runtime metrics. The goal is loading the right data, within clear work boundaries, at predictable and testable cost.
