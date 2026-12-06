# Detecting and Resolving N+1 with a Specifically Measured Fetch Plan

An endpoint retrieving the 50 most recent orders may call only one repository method, yet when constructing the response, Hibernate may emit 50 additional queries for customers and 50 queries for order lines. In total, the endpoint may execute 101 SELECT statements. This is the **N+1** problem: one query fetching the root dataset, followed by one extra query for each element or each accessed association.

N+1 rarely causes an endpoint to error out. Instead, it makes SQL count grow with data size, steadily increasing latency, connection usage, and database load as page size or data volume grows. An effective fix starts with a repeatable measurement: increase the number of input orders, count SQL executions, observe rows/time, pinpoint the association causing queries, choose a fetch plan matching cardinality, and verify with a regression test.

In this practice, we use the Customer–PurchaseOrder–OrderLine–Product model. The goal is to turn "it seems to have N+1" into an evidence-backed conclusion, then choose the right loading strategy per use case: JOIN FETCH, EntityGraph, batch fetching, subselect fetching, or DTO projection.

---

## 1. What is N+1?

Suppose an API retrieves a list of orders:

```java
@Transactional(readOnly = true)
public List<PurchaseOrder> findRecentOrders(int limit) {
    return entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        order by o.createdAt desc
        """,
        PurchaseOrder.class
    )
    .setMaxResults(limit)
    .getResultList();
}
```

The entity has lazy relationships:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    private String orderNumber;

    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    // getters
}
```

Code building the response:

```java
List<OrderSummary> summaries = orders.stream()
    .map(order -> new OrderSummary(
        order.getId(),
        order.getOrderNumber(),
        order.getCustomer().getFullName(),
        order.getLines().stream()
            .map(OrderLine::getProductNameSnapshot)
            .toList()
    ))
    .toList();
```

The root query only fetches `PurchaseOrder`. When code reads unloaded `customer` or `lines`, Hibernate may emit additional SQL.

If there are N orders and each order has an unloaded customer/collection, the number of queries can grow with N.

### 1.1. Query count example

Suppose:

- One SELECT fetches a list of 50 orders.
- Each order has a distinct customer.
- Each order has an unloaded `lines` collection.
- No batch fetching or caching reduces queries.

Then:

```text
1 SELECT purchase_orders
50 SELECT customers WHERE id = ?
50 SELECT order_lines WHERE order_id = ?
---------------------------------------
101 SELECT statements
```

Illustrative formula:

\[
Q(N) = 1 + N + N = 1 + 2N
\]

With N = 50, Q = 101.

This is not a fixed formula for every mapping. Actual query counts depend on accessed associations, caching, fetch strategy, duplicate entity references, Hibernate version, and database driver.

### 1.2. N+1 is not limited to 1 + N

If each `OrderLine` also accesses a lazy `Product`, there can be an additional query per distinct product:

```text
1 SELECT orders
N SELECT customers
N SELECT order_lines
M SELECT products
```

M is the number of unloaded `Product`s the serializer/mapper actually accesses. If multiple lines reference the same product, the persistence context can reuse the already-loaded entity.

### 1.3. N+1 can live in multiple layers

Extra SQL can be triggered by:

- A loop in the service reading getters of lazy associations.
- A DTO mapper traversing the entity graph.
- Jackson serializing an entity returned from a controller.
- A template engine reading associations in a view.
- Logging calling `toString` on an entity.
- Debugger/watch expressions expanding proxies.
- A business rule calling collection `size()` or streaming a collection.
- A repository returning entities whose associations callers access outside the method.

Therefore, reading only the repository method is usually insufficient to find the root cause.

## 2. Distinguishing query count, row count, and time

A good fetch plan does not only reduce the number of SQL statements. Measure at least four metrics:

| Metric | Question answered |
|---|---|
| SQL executions | How many statements must the database/driver execute? |
| Rows returned | How many rows are sent back to the application? |
| JDBC/database time | What is the total time to execute and read results? |
| Object/response size | How much data must Hibernate and the application hydrate/serialize? |

A `JOIN FETCH` can collapse 101 SELECTs into one SELECT yet return thousands of joined rows. Fewer statements do not guarantee lower total cost if the query causes Cartesian multiplication or fetches excessive duplicate data.

### 2.1. SQL count

Count statement executions per request/endpoint, not just SQL log lines. One prepared statement can be executed multiple times with different parameters.

### 2.2. Row count

For example, 50 orders with an average of 20 lines each:

- The root query returns only 50 order rows.
- A collection `JOIN FETCH` can return around 1,000 joined rows.
- Joining another collection can multiply row counts further.

The database and driver still have to process all joined rows, even when Hibernate deduplicates root entities in memory.

### 2.3. Time

Measure all of:

- Total JDBC execution/fetch time.
- Connection acquisition wait.
- Entity hydration time.
- DTO mapping time.
- Serialization/response time.
- HTTP p50/p95/p99.

Slow query logs only catch individual statements exceeding a threshold. A hundred queries at 3 ms each can generate around 300 ms of DB time without a single query being flagged as slow.

### 2.4. One query does not equal fast

| Approach | SQL statements | Rows returned | Remarks |
|---|---:|---:|---|
| N+1 | 101 | Roughly 1,100 | Many round-trips |
| `JOIN FETCH` one collection | 1 | Roughly 1,000 | Fewer statements, repeats root columns |
| Batch fetching size 25 | Around 5 | Roughly 1,100 | Grouped into batches of queries |
| DTO projection | 1 or 2 | Only needed fields | Usually fits list screens |

Numbers are illustrative. Measure on your actual dataset and driver.

## 3. Building a reproducible measurement

Do not start by slapping `JOIN FETCH` onto a query as soon as an endpoint feels slow. First, build a measurement that exposes how query count grows with the number of root entities.

### 3.1. Create a sufficiently large fixture

A practice dataset:

- 100 customers.
- 100 products.
- 200 orders.
- Each order has 5 lines.
- Each order references a customer.
- Lines reference various products, with some products reused.

Include both repeated and distinct references so you can see how the first-level cache affects query count.

### 3.2. Choose test sizes

Run the same use case with:

```text
N = 1
N = 10
N = 25
N = 50
N = 100
```

Keep mappings, query shape, DBMS, driver, cache policy, and response fields unchanged. Vary only the number of root entities.

### 3.3. Build a baseline table

Record:

| N orders | SQL SELECT | Rows | JDBC time | HTTP time |
|---:|---:|---:|---:|---:|
| 1 | Measure | Measure | Measure | Measure |
| 10 | Measure | Measure | Measure | Measure |
| 25 | Measure | Measure | Measure | Measure |
| 50 | Measure | Measure | Measure | Measure |
| 100 | Measure | Measure | Measure | Measure |

If query count grows nearly linearly with N, inspect lazy associations accessed inside loops/serializers.

### 3.4. Control caching

The first-level cache can make runs behave differently:

- Within one Session, a `Customer` is loaded once and reused.
- L2 cache can reduce database SELECTs.
- Query cache can alter execution behavior.
- A warm run may differ from a cold run.

To test for N+1, create fixtures first, flush/commit, start a fresh persistence context, and specify clearly whether L2/query caches are enabled. Compare cold and warm runs when needed, without mixing both states into one baseline.

### 3.5. Measure the full HTTP request

If N+1 happens during Jackson serialization, tests calling only the service will miss the extra SQL. Measure via HTTP integration tests or trace the entire request until the response body finishes.

## 4. Observing SQL with Hibernate

Hibernate provides several levels of observability.

### 4.1. SQL logging

In dev/test environments:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

Hibernate 6 can log bind values via:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind logging shows how parameters vary by root ID. Do not enable broadly in production without redaction and PII/secret controls.

### 4.2. Identifying repeating fingerprints

Example log:

```sql
select c.id, c.full_name
from customers c
where c.id = ?;

select c.id, c.full_name
from customers c
where c.id = ?;

select c.id, c.full_name
from customers c
where c.id = ?;
```

Identical SQL shape, differing bound IDs, occurring close together in time and scaling with the number of orders is a clear sign of N+1.

You can normalize SQL into fingerprints to group statements by structure rather than literal parameters.

### 4.3. Hibernate Statistics

Enable statistics:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Access Statistics:

```java
Statistics statistics = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

long preparedStatements =
    statistics.getPrepareStatementCount();

long entityFetches =
    statistics.getEntityFetchCount();

long collectionFetches =
    statistics.getCollectionFetchCount();

long queryExecutions =
    statistics.getQueryExecutionCount();
```

Distinguish their meanings:

- **`getPrepareStatementCount()`** counts prepared statements per Hibernate's counter; not automatically equal to network round-trips.
- **`getEntityFetchCount()`** signals entity fetches.
- **`getCollectionFetchCount()`** signals collection fetches.
- **`getQueryExecutionCount()`** relates to query executions tracked by Hibernate Statistics; should not be treated as the total of all JDBC statements in the application.

Statistics are `SessionFactory`-scoped and can be affected by concurrent requests. In production, do not call `statistics.clear()` per request because it resets shared counters. Use tracing/JDBC instrumentation for per-request metrics.

### 4.4. JDBC instrumentation

DataSource proxy, P6Spy, or OpenTelemetry JDBC instrumentation can record:

- SQL fingerprints.
- Execution counts.
- Execute/fetch durations.
- Error counts.
- Batch sizes if the workload uses JDBC batching.
- Connection acquisition and usage when supported by the instrumentation.

Correlate JDBC spans with HTTP trace IDs to see whether queries occur inside the service, mapper, or response serialization.

### 4.5. HikariCP metrics

Observe:

- Active connections.
- Idle connections.
- Pending threads.
- Connection acquisition time.
- Connection usage duration.
- Connection timeout count.

N+1 typically increases total connection usages and DB workload. However, do not assume every request holds a connection throughout serialization; Session lifecycle and JDBC connection lifecycle are two separate things.

## 5. Pinpointing the exact association causing N+1

A root query returning entities does not cause N+1 by itself. N+1 happens when code touches an unloaded association.

Example:

```java
for (PurchaseOrder order : orders) {
    String customerName = order.getCustomer().getFullName();

    for (OrderLine line : order.getLines()) {
        String sku = line.getProduct().getSku();
    }
}
```

Three fetch layers can occur:

1. `PurchaseOrder.customer`.
2. `PurchaseOrder.lines`.
3. `OrderLine.product`.

### 5.1. Using SQL logs and bind values

Record SQL following the root query. If statements repeat by `customer_id`, `order_id`, or `product_id`, map them back to the corresponding association.

### 5.2. Temporarily isolating mapper steps

In test/dev, try:

```java
orders.forEach(order -> order.getId());
```

Then:

```java
orders.forEach(order -> order.getCustomer().getFullName());
```

Finally:

```java
orders.forEach(order -> order.getLines().size());
```

Measure query counts at each step. This identifies which association triggers queries.

Do not leave such diagnostic snippets in production code if they alter fetch behavior or hydrate large collections.

### 5.3. Using Hibernate.isInitialized for debugging

```java
boolean initialized =
    Hibernate.isInitialized(order.getLines());
```

Can be used to observe whether a proxy/collection is already loaded. Do not call `Hibernate.initialize` merely to mask N+1 before understanding your query budget.

### 5.4. Inspecting serialization

If the service span finishes yet JDBC SELECTs still appear within the same HTTP request, inspect Jackson, custom serializers, getters, `toString`, and response mappers. An endpoint may be returning entities directly and unintentionally handing the fetch plan over to the serializer.

## 6. Choosing a fetch plan per use case

No single fetch strategy is optimal for every query. Choose based on root entity count, association cardinality, required response fields, and pagination needs.

| Use case | Usually suitable strategy |
|---|---|
| Single order detail, one customer, few lines | `JOIN FETCH` or `EntityGraph` |
| List of many orders, needs customer name | To-one `JOIN FETCH` or DTO projection |
| List of orders, needs individual lines | Batch fetching or page IDs then fetch collections |
| Only needs total line count | Aggregate projection |
| Large export, many rows | DTO/scalar streaming with clear lifecycle |
| Multiple large collections | Split queries; avoid joining all at once |

Fetch plans belong to queries/use cases; do not turn every association EAGER.

## 7. Strategy 1 — JOIN FETCH

`JOIN FETCH` loads an association alongside the root query.

### 7.1. Single order detail

```java
@Query("""
    select distinct o
    from PurchaseOrder o
    join fetch o.customer
    left join fetch o.lines line
    join fetch line.product
    where o.id = :id
    """)
Optional<PurchaseOrder> findDetailsById(
    @Param("id") Long id
);
```

This query loads:

- `PurchaseOrder`.
- `Customer`.
- `OrderLine` collection.
- `Product` for each line.

For a single order with a bounded number of lines, one query can be suitable.

### 7.2. Conceptual SQL

```sql
SELECT o.*, c.*, l.*, p.*
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
LEFT JOIN order_lines l ON l.order_id = o.id
JOIN products p ON p.id = l.product_id
WHERE o.id = ?;
```

Hibernate hydrates the object graph from joined rows and wires entities together by identifiers.

### 7.3. To-one JOIN FETCH

To-one associations like `customer` have cardinality of at most one row per order. A to-one join normally does not multiply root rows:

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.status = :status
    """)
List<PurchaseOrder> findWithCustomer(
    @Param("status") OrderStatus status
);
```

If a list endpoint only needs the customer, this is usually a simple fetch plan.

### 7.4. Collection JOIN FETCH

Collection joins multiply rows by the number of elements in the collection. With 50 orders averaging 20 lines each, the database can return around 1,000 joined rows.

Hibernate may deduplicate root entity instances, but the database and driver still process all rows and repeated root columns.

### 7.5. Why not JOIN every collection?

Suppose each order has:

- 10 lines.
- 4 payments.
- 3 tags.

Joining all three collections at once can produce roughly:

\[
10 \times 4 \times 3 = 120
\]

joined rows for a single order, before multiplying by the number of orders. This is Cartesian multiplication from multiple collection joins.

Beyond data cost, multiple bag collections can cause `MultipleBagFetchException`. Fetch one suitable collection and load other collections via separate queries/batches.

### 7.6. DISTINCT and Hibernate 6

`select distinct o` is often used to express unique root entities in JPQL/HQL and keep queries readable. Hibernate 6 has mechanisms to deduplicate root entity results from fetch joins in some cases; do not assume the `DISTINCT` keyword always reduces the number of rows returned by the database. Verify SQL and behavior for your exact release.

## 8. Strategy 2 — EntityGraph

`EntityGraph` declares which associations should be fetched for a repository method.

```java
@EntityGraph(attributePaths = {
    "customer",
    "lines",
    "lines.product"
})
Optional<PurchaseOrder> findWithDetailsById(Long id);
```

Or define a graph on the entity:

```java
@NamedEntityGraph(
    name = "PurchaseOrder.details",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "line-details"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "line-details",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
@Entity
public class PurchaseOrder {
    // fields and mappings
}
```

Using the graph:

```java
EntityGraph<?> graph = entityManager.getEntityGraph(
    "PurchaseOrder.details"
);

PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

### 8.1. Does EntityGraph guarantee a single JOIN?

No. `EntityGraph` describes fetch requirements. The provider may use a JOIN or secondary SELECTs depending on mapping, Dialect, query, and Hibernate version.

Verify the actual SQL and query budget. Do not conclude N+1 is gone merely because an annotation was added.

### 8.2. FETCH graph and LOAD graph

- **`jakarta.persistence.fetchgraph`:** specified attributes are fetched; other attributes are treated according to fetch graph semantics.
- **`jakarta.persistence.loadgraph`:** specified attributes are fetched in addition; other attributes retain their mapping/default fetch behavior.

Provider details and association defaults should be verified against your JPA/Hibernate release.

### 8.3. When to use EntityGraph?

`EntityGraph` is useful when the same entity serves multiple use cases with different fetch needs. A list query needs only `customer`; a detail query needs `customer`, `lines`, and `product`. Instead of turning mappings EAGER, define separate graphs per use case.

## 9. Strategy 3 — Batch fetching

Batch fetching keeps associations lazy while loading multiple proxies/collections in a single SELECT with multiple identifiers.

### 9.1. Default configuration

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

Or Hibernate property:

```properties
hibernate.default_batch_fetch_size=32
```

### 9.2. Placing @BatchSize on a collection

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
```

Hibernate can group uninitialized collections of the same role in the persistence context into a single query:

```sql
SELECT l.*
FROM order_lines l
WHERE l.order_id IN (?, ?, ?, ...);
```

### 9.3. Placing @BatchSize on an entity

```java
@Entity
@BatchSize(size = 32)
public class Customer {
    // fields
}
```

When multiple `Customer` proxies exist and are accessed, Hibernate can load them in batches.

### 9.4. How does query count decrease?

With 100 orders and batch size 25:

```text
Without batching:
  100 SELECT order_lines WHERE order_id = ?

Batch size 25:
  4 SELECT order_lines WHERE order_id IN (...)
```

Approximate number of collection-fetch statements:

\[
Q_{\text{collection}} \approx \left\lceil \frac{N}{B} \right\rceil
\]

where B is the batch size. This is an estimate; Hibernate may split batches based on present proxies, dialect parameter limits, and persistence context state.

### 9.5. Advantages and limitations

Advantages:

- Keeps mappings lazy.
- Does not multiply root rows like collection `JOIN FETCH`.
- Fits when collections of many root entities must be read.
- Reduces round-trips from N to bounded batches.

Limitations:

- Can still load large collections if callers iterate through all of them.
- Too large a batch size creates many bind parameters/rows.
- Does not help if proxies are not in the same persistence context or not accessed at the right time.
- Does not replace DTO projections when only a few scalar fields are needed.

## 10. Strategy 4 — Subselect fetching

Hibernate can load collections for a group of parent entities using a subselect.

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines = new ArrayList<>();
```

When a query loads a group of `PurchaseOrder`s and code accesses the collection role, Hibernate can use a subselect based on the parent query to load collections for that group.

Conceptual SQL:

```sql
SELECT l.*
FROM order_lines l
WHERE l.order_id IN (
    SELECT o.id
    FROM purchase_orders o
    WHERE o.status = ?
);
```

### 10.1. When is it appropriate?

- A use case loads a relatively stable set of parents.
- The same collection role is needed for most parents.
- Avoiding collection joins that multiply root rows.
- One secondary query loading collections for the parent set is acceptable.

### 10.2. When to be cautious?

- The persistence context contains many parent entities from other queries.
- Collections are very large.
- The parent query is complex or its result set is large.
- Callers only need a small fraction of collections.
- The use case uses pagination and only wants to load collections for the current page.

Subselect fetching is a Hibernate-specific strategy. Measure SQL and row counts instead of assuming it is always cheaper than batch fetching.

## 11. Strategy 5 — DTO projection

If an endpoint needs only a few fields, there is no need to hydrate an entity graph. DTO projection is usually an effective choice for list/search screens.

### 11.1. DTO for order list

```java
public record OrderListItem(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    Instant createdAt,
    long lineCount
) {}
```

Query:

```java
@Query("""
    select new com.example.shop.web.dto.OrderListItem(
        o.id,
        o.orderNumber,
        c.fullName,
        o.status,
        o.createdAt,
        count(line)
    )
    from PurchaseOrder o
    join o.customer c
    left join o.lines line
    where c.id = :customerId
    group by
        o.id,
        o.orderNumber,
        c.fullName,
        o.status,
        o.createdAt
    order by o.createdAt desc, o.id desc
    """)
List<OrderListItem> findOrderListItems(
    @Param("customerId") Long customerId
);
```

This query fetches the customer name and line count in one statement. It does not load `Customer`/`OrderLine`/`Product` entities into the persistence context.

### 11.2. DTO for order detail

```java
public record OrderLineView(
    Long lineId,
    String sku,
    String productName,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDetailView(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    List<OrderLineView> lines
) {}
```

You can query flat rows and group them into the response DTO in the service. For small order details, a `JOIN FETCH` entity graph is also reasonable; projections are useful when only specific columns are needed.

### 11.3. DTO projections reduce overfetching

If the UI only needs order number, customer name, status, creation time, and line count, there is no reason to load all lines, products, addresses, and payment entities. An aggregate query returns only the needed scalar values.

### 11.4. DTOs do not guarantee a single SQL statement always

A response DTO can be assembled from multiple intentionally designed queries. What must be avoided is query count growing unexpectedly per root. Two or three queries with bounded counts are sometimes better than one giant JOIN.

## 12. Pagination and collection fetch joins

This is one of the easiest places to fix N+1 incorrectly.

Example:

```java
@Query("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    order by o.createdAt desc
    """)
Page<PurchaseOrder> findPageWithLines(Pageable pageable);
```

Collection joins multiply rows. Database pagination applies to joined rows, which does not automatically yield a page containing the exact number of root orders with all their lines.

Hibernate may have to paginate in memory, log a warning, or fail depending on version/configuration.

### 12.1. Detecting pagination over collection fetch

In Hibernate, you can enable:

```properties
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
```

This property turns pagination over collection fetch joins into an early error instead of silently performing in-memory pagination in supported configurations.

### 12.2. Two-phase strategy: page IDs then fetch graph

Phase 1: fetch page IDs in a stable order.

```java
List<Long> ids = entityManager.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.customer.id = :customerId
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("customerId", customerId)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
```

Phase 2: fetch details for the retrieved IDs.

```java
List<PurchaseOrder> loaded = entityManager.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    join fetch o.customer
    left join fetch o.lines line
    join fetch line.product
    where o.id in :ids
    """,
    PurchaseOrder.class
)
.setParameter("ids", ids)
.getResultList();
```

`IN (:ids)` does not guarantee preserving the original order. Restore order using a map:

```java
Map<Long, PurchaseOrder> byId = loaded.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

These are two queries bounded by page size, not one query per order.

### 12.3. Separate count query

Page APIs usually need an extra count query to compute total pages. That is an intentional query, not N+1. When evaluating your query budget, include the root query, count query, and association fetch queries.

### 12.4. Large collections should be paginated separately

If an order has tens of thousands of lines, do not fetch the entire collection just because a detail page shows part of it. Provide a dedicated endpoint/query for order lines with pagination and sorting.

## 13. Mapping DTOs inside the transaction

The service should complete data access and mapping before the transaction ends.

```java
@Service
public class OrderQueryService {

    private final PurchaseOrderRepository repository;

    public OrderQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderDetailView getDetails(Long id) {
        PurchaseOrder order = repository.findDetailsById(id)
            .orElseThrow(() ->
                new OrderNotFoundException(id)
            );

        List<OrderLineView> lines = order.getLines()
            .stream()
            .map(line -> new OrderLineView(
                line.getId(),
                line.getSkuSnapshot(),
                line.getProductNameSnapshot(),
                line.getQuantity(),
                line.getUnitPrice()
            ))
            .toList();

        return new OrderDetailView(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getFullName(),
            order.getStatus(),
            List.copyOf(lines)
        );
    }
}
```

The controller returns only the DTO:

```java
@GetMapping("/{id}")
public OrderDetailView getDetails(@PathVariable Long id) {
    return orderQueryService.getDetails(id);
}
```

With OSIV disabled, Jackson cannot accidentally initialize Hibernate collections from an entity graph after the service transaction ends, because the response contains only materialized DTOs.

## 14. Before-and-after measurement process

Use a consistent process for comparisons.

### 14.1. Baseline

1. Seed a representative dataset.
2. Create a fresh persistence context.
3. Run the exact endpoint/use case.
4. Record SQL fingerprints and execution counts.
5. Record rows, JDBC time, HTTP latency, and response size.
6. Repeat with N = 1, 10, 25, 50, 100.

### 14.2. Identify the association causing query growth

Use bind parameters, traces, and mapper inspection to find repeating query fingerprints. Try reading each association individually in a test to identify the trigger.

### 14.3. Choose the fetch plan

- Single root detail, small collection: `JOIN FETCH`.
- Many roots needing to-one: to-one join or DTO projection.
- Many roots needing collections: batch fetching or page IDs then fetch.
- Need counts/totals: aggregate projection.
- Need multiple collections: split queries; avoid Cartesian multiplication.

### 14.4. Rerun on the same dataset

Keep constant:

- DBMS and version.
- JDBC driver and options.
- Input data.
- Page size.
- Transaction boundaries.
- Cache state.
- Concurrency.
- JVM/heap.
- Response fields.

Change only the fetch plan for a fair comparison.

### 14.5. Comparison table

| Metric | Baseline | After fix | Target |
|---|---:|---:|---|
| SQL SELECT executions | Measure | Measure | Does not grow linearly with N |
| Rows returned | Measure | Measure | Does not grow excessively |
| JDBC total time | Measure | Measure | Reduced or within budget |
| Entity/collection fetches | Measure | Measure | Matches fetch plan |
| HTTP p95 | Measure | Measure | Improved |
| Heap/GC | Measure | Measure | No abnormal spikes |
| Response correctness | Verify | Verify | Unchanged per contract |

A good fetch plan makes query counts grow slowly or stay bounded as N increases, without ballooning row counts or payloads.

## 15. Writing regression tests so N+1 does not return

Tests should verify the use case's query budget using a fixture with multiple root entities. Do not test only a single order.

### 15.1. Testing via HTTP when serializers can trigger lazy loads

For REST APIs:

- Disable OSIV in tests.
- Seed fixtures and commit before the request.
- Call the endpoint via MockMvc/HTTP.
- Let the service transaction finish normally.
- Let Jackson serialize the response.
- Measure SQL across the entire request.

Do not place an outer test transaction wrapping the entire request if that keeps the persistence context alive longer than in production and masks lazy loading.

### 15.2. Hibernate Statistics in isolated tests

Conceptual example:

```java
Statistics statistics = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

statistics.setStatisticsEnabled(true);

// Fixtures are already committed; request/use case starts with a fresh context.
statistics.clear();

mockMvc.perform(get("/api/orders/recent"))
    .andExpect(status().isOk());

long prepared =
    statistics.getPrepareStatementCount();

assertThat(prepared)
    .isLessThanOrEqualTo(4);
```

The threshold of 4 is only an example for a specific endpoint with a bounded query plan. Account for expected queries including root, count, association loads, and any needed framework queries.

Statistics is a shared `SessionFactory`-level counter. Do not run this test in parallel with other tests sharing the same factory if asserting exact counts; or use JDBC instrumentation tied to the request context.

### 15.3. Query budgets instead of brittle exact counts

A test can allow a reasonable query range:

- 1 root query.
- 1 count query if using `Page`.
- At most 1–2 fetch queries per strategy.

Do not assert a single exact number if valid query plans can differ across DBMSs/Hibernate versions. Assert an upper bound tight enough to catch N+1.

### 15.4. Checking trends across N

An advanced regression test can run the same use case with 5 and 50 roots and record SELECT counts. If 50 roots increases query count roughly 45-fold, N+1 is likely present.

With batch fetching size 25, collection queries should rise from 1 batch to 2 batches rather than from 5 to 50. Set criteria based on the expected strategy.

### 15.5. Using a DataSource proxy for request-level counts

A JDBC datasource proxy can count statement executions per thread/request. This fits better than `SessionFactory`-wide Statistics when testing concurrent requests, provided correlation context is propagated properly.

### 15.6. Using a production-like database

H2 can differ from PostgreSQL/MySQL/Oracle/SQL Server in SQL dialect, query planner, pagination, parameter limits, locking, and driver behavior. Use Testcontainers or a production-compatible staging DBMS for final verification.

## 16. Complete walkthrough: from N+1 to batch fetching

Suppose a list endpoint needs:

- Order number.
- Customer name.
- List of SKUs/product names for each order.

Mapping:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @BatchSize(size = 25)
    private List<OrderLine> lines = new ArrayList<>();
}
```

Initial service:

```java
@Transactional(readOnly = true)
public List<OrderDetailView> recent(int limit) {
    List<PurchaseOrder> orders = repository.findRecent(limit);

    return orders.stream()
        .map(order -> new OrderDetailView(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getFullName(),
            order.getLines().stream()
                .map(line -> line.getProductNameSnapshot())
                .toList()
        ))
        .toList();
}
```

Suppose N = 100, each customer is distinct, and the `lines` collections are unloaded:

```text
1 SELECT purchase_orders
100 SELECT customers
100 SELECT order_lines
-----------------------
201 SELECT statements
```

After setting batch fetching on the collection, collection queries can drop to roughly:

```text
1 SELECT purchase_orders
100 SELECT customers
4 SELECT order_lines WHERE order_id IN (...)
-----------------------------------------------
105 SELECT statements
```

N+1 still remains on `Customer`. You can join fetch the to-one or project the customer:

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.createdAt >= :from
    order by o.createdAt desc
    """)
List<PurchaseOrder> findRecentWithCustomer(
    @Param("from") Instant from,
    Pageable pageable
);
```

Once the to-one is fetched and collections are batched:

```text
1 SELECT purchase_orders JOIN customers
4 SELECT order_lines WHERE order_id IN (...)
------------------------------------------------
5 SELECT statements (illustrative)
```

Actual numbers depend on page size, collection state, and how Hibernate splits batches. The next step is measuring rows/time to verify the joined query and collection batches are not overfetching.

## 17. A DTO projection example for a list screen

If a list screen does not need full `OrderLine`s, do not load lines just to count them.

DTO:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    long lineCount
) {}
```

Query:

```java
@Query("""
    select new com.example.shop.dto.OrderSummary(
        o.id,
        o.orderNumber,
        c.fullName,
        o.status,
        count(line)
    )
    from PurchaseOrder o
    join o.customer c
    left join o.lines line
    where o.status = :status
    group by o.id, o.orderNumber, c.fullName, o.status
    order by o.id desc
    """)
Page<OrderSummary> findSummaries(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

The database computes `count(line)` and returns scalar data. No need to load collections into Java merely to call `size()`.

When using pageable projections with grouping, inspect the count query Spring Data generates; for complex queries, declare an explicit count query if needed.

## 18. Pitfalls when choosing a fetch plan

### 18.1. Changing every association to EAGER

EAGER does not guarantee a single SQL JOIN. Hibernate may use secondary SELECTs and still cause N+1. In addition, use cases that do not need the association still have to load the data.

Keep mappings deliberately lazy and pick fetch plans per query.

### 18.2. JOIN FETCH on every collection

Can cause row multiplication, Cartesian products, high memory usage, and pagination bugs. Only fetch collections when cardinality and use cases warrant it.

### 18.3. Excessively large batch sizes

Large batches reduce query counts while increasing bind parameters, rows, and memory. Pick size via benchmarking; do not assume 1000 is always better than 32.

### 18.4. Treating size() as a free aggregate

Calling `size()` on a lazy collection can initialize the collection or run a query depending on provider/mapping. When you need a count, use an aggregate query.

### 18.5. Running the DTO mapper outside the transaction

A mapper touching lazy properties after the service transaction can emit SQL if OSIV is enabled or throw `LazyInitializationException` if the Session closed. Map inside the service transaction or use projections.

### 18.6. Treating Hibernate Statistics as per-request query count

Statistics are `SessionFactory`-scoped, distorted by concurrency, and contain counters not synonymous with JDBC round-trips. Use request-level tracing/proxies to measure per request.

### 18.7. Caches making tests appear N+1-free

Tests rerunning against warm persistence contexts/caches can emit less SQL. Reset/control caches and open a fresh Session between fixtures and use-case execution.

### 18.8. Measuring only statement count

A single JOIN can still return far too many rows. Measure rows, bytes, DB time, hydration, heap, and response latency.

### 18.9. Forgetting Page's count query

`Page` can execute an extra count query. That is an intentional query, not N+1. Include it in the query budget.

### 18.10. Losing order when fetching with IN

`WHERE id IN (...)` does not guarantee returning rows in the ID list's order. Restore ordering in Java or use an appropriate order expression.

### 18.11. Fetching multiple bag collections

Can trigger `MultipleBagFetchException` or massive row multiplication. Split fetch plans or use DTO queries.

### 18.12. Testing only a single root entity

N+1 only reveals itself with multiple root entities. Testing with N=1 is insufficient.

## 19. Strategy selection checklist

Before modifying a query, answer these questions:

| Question | Approach |
|---|---|
| How many root entities are needed? | Set page size and limits |
| Which associations are needed in the response? | Avoid loading unneeded graph parts |
| Is the association to-one or a collection? | To-one is usually easier to join |
| What is the collection cardinality? | Small: fetch join possible; large: batch/paginate separately |
| Is root pagination needed? | Avoid direct collection fetch joins |
| Only counts/summaries needed? | Use aggregate projections |
| Are there multiple collections? | Split queries, avoid Cartesian multiplication |
| Does SQL count grow with N? | Find lazy associations and pick batch/join/projection |
| Did rows spike sharply after JOIN? | Switch to batching or projections |
| Do mappers/serializers emit SQL? | Return DTOs materialized inside the transaction |

## 20. Operational workflow to keep N+1 out

A practical workflow per endpoint:

1. **Define the response contract.** List fields/nested data the client genuinely needs.
2. **Create a representative dataset.** Multiple root entities, repeated associations, and realistic collection cardinalities.
3. **Measure baseline.** SQL fingerprints, executions, rows, JDBC time, HTTP latency, and heap.
4. **Test increasing N.** Compare query growth at N=1/10/50/100.
5. **Identify triggers.** Trace service, mapper, and serializer; map SQL bind IDs back to associations.
6. **Pick a fetch plan.** `JOIN FETCH`, `EntityGraph`, batch, subselect, or projection per use case.
7. **Check pagination.** Especially collection joins and page count queries.
8. **Remeasure.** Same DB, driver, data, cache state, and concurrency.
9. **Write regression tests.** Query budgets/upper bounds with multi-root fixtures and OSIV disabled where appropriate.
10. **Monitor production.** JDBC executions per request, rows/time, Hikari metrics, and HTTP p95/p99.

```mermaid
flowchart TD
    A["Endpoint slow or SQL increasing"] --> B["Build dataset N = 1, 10, 50, 100"]
    B --> C["Measure SQL executions, rows, JDBC time"]
    C --> D{"Query count grows with N?"}
    D -- "No" --> E["Investigate rows, DB plan, CPU, pool"]
    D -- "Yes" --> F["Find lazy association causing queries"]
    F --> G{"Collection needed in response?"}
    G -- "No" --> H["DTO/aggregate projection"]
    G -- "Yes" --> I{"Small collection and unpaginated?"}
    I -- "Yes" --> J["JOIN FETCH or EntityGraph"]
    I -- "No" --> K["Batch/subselect or page IDs then fetch"]
    H --> L["Remeasure on same dataset"]
    J --> L
    K --> L
    E --> L
    L --> M["Regression query budget + monitoring"]
```

## 21. Conclusion

N+1 is a fetch-plan issue: the application loads a set of root entities and then accesses lazy associations, causing Hibernate to emit extra queries per root. Solving it durably requires measuring query growth and choosing a loading strategy suited to real data.

- **`JOIN FETCH`** fits to-one associations and one small collection in a detail use case; collection joins can multiply rows.
- **`EntityGraph`** lets you declare fetch requirements per use case; always verify the SQL the provider actually generates.
- **Batch fetching** groups lazy entity/collection loads into batches, reducing queries from N down to bounded batches.
- **Subselect fetching** can load collections for a parent set in a secondary query, fitting certain read patterns.
- **DTO projection** avoids hydrating entity graphs when screens only need scalar fields, counts, or summaries.
- **Pagination** requires dedicated design; paging IDs and then fetching associations is usually safer than direct collection fetch joins.
- **Regression tests** should use multi-root fixtures, controlled cache state, and bounded query budgets.
- **Measure rows/time alongside SQL count** to avoid trading N+1 for a massive JOIN.

A practical criterion: when increasing page size from 10 to 100, SQL executions should not jump nearly 10x simply because the application reads one more lazy association per order. If query counts increase, there should be a bounded, measured reason. A good fetch plan satisfies the response contract while keeping query count, rows, and latency within the defined budget.

### References

- [Hibernate ORM 6.6 User Guide — Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#fetching) — fetch strategies, batch fetching, subselect, and fetch joins.
- [Hibernate ORM 6.6 User Guide — Batch fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#fetching-batch) — entity/collection batch fetching.
- [Hibernate ORM 6.6 User Guide — Statistics](https://docs.hibernate.org/orm/6.6/userguide/html_single/#statistics) — SessionFactory statistics.
- [Hibernate ORM Javadocs — BatchSize](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/BatchSize.html) — batch size on entities/collections.
- [Hibernate ORM Javadocs — Fetch](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Fetch.html) — Hibernate fetch mode annotations.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — EntityGraph, fetch joins, persistence context, and query semantics.
- [Spring Data JPA Reference — Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html) — DTO/interface projections.
- [Spring Data JPA Reference — EntityGraph](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html) — query methods and fetch configuration.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/) — metrics and timers.
- [OpenTelemetry Java Instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/) — JDBC and HTTP tracing.
- [Testcontainers Documentation](https://java.testcontainers.org/) — integration tests with real databases.

SQL generation, statistics counters, pagination behavior, and fetch optimizers can vary by **Hibernate ORM version, Jakarta Persistence provider, Dialect, JDBC driver, and DBMS**. Record exact versions in benchmarks, verify with SQL/JDBC instrumentation, and measure on representative datasets before deploying.
