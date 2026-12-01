# JPA or Hibernate: Identifying N+1 from Query Counts and Patterns

In the **Java Applications** chapter of the **DATABASE_PERFORMANCE** module, an N+1 problem occurs when an application runs one query to retrieve a set of root entities and then issues an additional query for each entity or each accessed association. A single request might return only 20 orders yet generate 21, 41, or more SQL queries. As the entity count grows, database round trips scale accordingly, increasing latency, CPU, I/O, and connection contention even though each individual SQL statement is very fast.

Therefore, detecting N+1 must rely on **query counts and repeated SQL patterns**, not merely the duration of an individual statement. Observe a complete request or transaction, count actual statements executed, group them by fingerprint, inspect bind parameters, and watch how query count scales as root records increase. Once the cause is confirmed, you can choose fetch joins, EntityGraph, batch fetching, projections, or another loading strategy matched to the output shape.

The optimization goal is to reduce database work on the Java application's read path while preserving correctness semantics, memory bounds, and pagination behavior. Pulling every association into a single SQL query is not always better; over-fetching can cause row multiplication, consume excessive memory, and slow down the query.

## 1. What Is N+1?

N+1 is a data access pattern consisting of:

1. One query fetching N root entities.
2. One additional query emitted per entity when the application accesses an uninitialized association or attribute.

For example, a page displays 30 orders and each order's customer name. The application runs:

- 1 query fetching 30 orders.
- 30 queries fetching the corresponding customers.

Total: 31 queries. If the page also displays line items for each order, another 30 queries may fire, totaling 61 queries. If each line item then accesses its product, query count keeps growing with total line items.

### 1.1. Typical SQL Pattern

Root query:

```sql
SELECT o.id, o.customer_id, o.created_at, o.status
FROM orders o
WHERE o.status = 'OPEN'
ORDER BY o.created_at DESC;
```

Then Hibernate emits the same SQL template repeatedly, substituting the key value each time:

```sql
SELECT c.id, c.name, c.email
FROM customers c
WHERE c.id = ?;
```

Logs might show:

```text
SELECT ... FROM orders WHERE status = ?          -- 1 time
SELECT ... FROM customers WHERE id = ?            -- 30 times, different bound ids
```

The key hallmark is that the second SQL shares the exact same structure yet executes repeatedly with different parameters. Each individual statement may be a fast primary-key lookup, yet total round-trip and statement-processing cost remains high.

### 1.2. Why Is It Called N+1?

Let N denote the number of root entities fetched. One root query plus N supplemental queries equals N+1. In practice, multiple associations can trigger N+1:

\[
Q(N) = 1 + N \times K
\]

Where K is the number of supplemental query patterns triggered per root entity in the simple case. This formula describes only the trend; first-level caches, second-level caches, batch fetching, shared references, and conditional access can alter actual statement counts.

What to spot is **query count growing roughly linearly with entity count**, whereas a single root query or a small number of batched queries could load the entire dataset.

## 2. Where Does N+1 Commonly Appear in JPA/Hibernate?

N+1 usually starts with lazily loaded (*lazy loading*) entity associations and gets triggered when code accesses association properties inside a loop.

### 2.1. `@ManyToOne` Associations

Example order entity:

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    private Instant createdAt;
    private String status;

    // getters
}
```

Repository fetching the list of orders:

```java
List<Order> orders = orderRepository.findByStatus("OPEN");
```

Then the service builds the response payload:

```java
List<OrderSummary> result = orders.stream()
    .map(order -> new OrderSummary(
        order.getId(),
        order.getCustomer().getName(),
        order.getCreatedAt()
    ))
    .toList();
```

If `customer` has not been loaded and each order references a distinct customer, calling `getName()` can trigger a SELECT per customer. The root query plus those SELECTs form N+1.

If many orders share the same customer, the persistence context can reuse the already-loaded entity, resulting in fewer than N queries. That does not make the access pattern safe: with production data spanning many distinct customers, query counts can still surge.

### 2.2. `@OneToMany` or `@ManyToMany` Associations

Example where one order has many order items:

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();
}
```

When code calls `order.getItems().size()` or iterates over `order.getItems()`, Hibernate may load the collection individually per order. If N orders are fetched and every collection is accessed, the pattern is typically one order SELECT plus N item SELECTs.

N+1 can also cascade across multiple levels: fetch orders, fetch items per order, then fetch product per item. Total queries can then scale with both order count and total line items, not just the root list size N.

### 2.3. `EAGER` Associations Do Not Guarantee a Single Query Either

JPA defaults `@ManyToOne` and `@OneToOne` to `EAGER`, while `@OneToMany` and `@ManyToMany` default to `LAZY`. However, `EAGER` only states that the association must be loaded when the entity is returned according to the fetch plan; it does not guarantee Hibernate will always emit a single JOIN query.

In some entity queries, Hibernate loads the root entities first and then runs supplemental SELECTs to satisfy EAGER associations. Consequently, broadly changing `LAZY` to `EAGER` can shift the problem into different extra queries or over-fetch unnecessary data. Define fetch plans per query use case.

## 3. Identifying N+1 by Query Count

Counting total SQL statements in a request is the first step. Yet a single total alone is inconclusive; tie query counts to root entity counts and group statements by pattern.

### 3.1. Compare Query Counts Across Data Sizes

Run the same use case with different root entity counts, e.g., 1, 10, 50, and 100:

| Order Count | Root Queries | Customer Queries | Expected Total if N+1 |
|---:|---:|---:|---:|
| 1 | 1 | 1 | 2 |
| 10 | 1 | 10 | 11 |
| 50 | 1 | 50 | 51 |
| 100 | 1 | 100 | 101 |

If raising orders from 10 to 100 jumps query count from 11 to 101, that is a strong indicator of N+1. If query count stays nearly flat or scales by batch count, a different fetch plan is likely active.

### 3.2. Count Queries per Request or Transaction

Query counts must be measured across the full use-case boundary. Counting only inside the repository call can miss queries fired later when a mapper, serializer, or view template accesses lazy associations.

Places to observe:

- When the service calls the repository to fetch entities.
- When a mapper converts entities to DTOs.
- When the controller builds the response.
- When a JSON serializer invokes entity getters.
- When a template or view renders data.
- When code inside the transaction accesses extra associations or collections.

In Spring applications, Open Session in View can keep the persistence context open until response rendering. Lazy queries can then fire after the service method returns, causing service-level logs to underreport the request's SQL count. Measure through response completion and define explicit transaction boundaries.

### 3.3. Group by SQL Fingerprint

A helpful technique is normalizing SQL to strip literals or bind parameters, then grouping statements sharing the same structure. For example:

```text
SELECT ... FROM orders WHERE status = ?
    count = 1

SELECT ... FROM customers WHERE id = ?
    count = 100
```

Fingerprints expose repeated SQL templates. Pair them with:

- Call count per fingerprint.
- Total database time per fingerprint.
- Mean and p95 latency.
- Total rows returned/affected.
- Number of distinct bound values.
- Trace/request ID or transaction ID.

Do not sort only by the slowest individual SQL statement. A 0.5 ms SELECT executed 2,000 times can incur higher total time and round-trip overhead than a single 100 ms query.

## 4. Identifying N+1 from Query Patterns

Common signs in logs or traces:

1. A SELECT fetching a list of root entities.
2. Immediately followed by repeated SELECTs with `WHERE id = ?` or `WHERE parent_id = ?`.
3. Bind parameters changing per entity or collection.
4. Individual repeated SELECTs are fast, yet total duration scales with entity count.
5. Request query count scales nearly linearly with page size or parent count.
6. Repeated queries appear within the same request/trace and the same mapper/serializer code path.

### 4.1. Distinguishing N+1 from Intentional Repeated Queries

Not every repeated SQL statement is an ORM N+1 bug. An application may intentionally execute per-key updates due to business logic or external APIs. Examine the relationship between root and supplemental queries:

- Do the extra queries load an association of each root entity?
- Are they triggered by getters or collection access?
- Could the data be loaded with a single join, projection, or batch query?
- Does call count grow with the number of loaded entities?
- Could multiple keys be combined into an `IN` query while preserving exact semantics?

If a repeated statement is a required per-item business write, it is not automatically an ORM N+1 defect—though you should still evaluate batch updates or bulk DML where semantics allow.

### 4.2. N+1 Masked by Caching

Hibernate's persistence context (first-level cache) holds one instance per entity identity within a session. If many root entities reference an already-loaded entity, Hibernate may omit extra SELECTs. A second-level cache can also serve entities or collections without querying the database.

Consequently, a test with small data or a warm cache may fail to reproduce production query counts. When testing, use data with enough distinct keys, control cache state, and measure cache-miss runs. Never disable production caches just to prove N+1; control caches in test environments.

## 5. Enabling Hibernate Logging and Statistics

### 5.1. SQL Logging

With Spring Boot and Hibernate 6, you can enable SQL logging in dev/test environments:

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
```

Using the logger instead of `show-sql` routes SQL through the logging system with timestamps and correlation context. `show-sql` prints directly to stdout and is hard to format or route.

To inspect bind parameters in Hibernate 6:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

In Hibernate 5, the bind logger is typically:

```properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
```

Bind logging can produce huge log volumes containing personal data, tokens, emails, or business details. Enable it only under controlled conditions in suitable environments, mask sensitive data, and turn it off after investigation.

### 5.2. Hibernate Statistics

You can enable Hibernate statistics:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Retrieve statistics from `SessionFactory`:

```java
Statistics statistics = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

statistics.clear();

// Execute the exact use case to measure here.

long preparedStatements = statistics.getPrepareStatementCount();
long entityFetches = statistics.getEntityFetchCount();
long collectionFetches = statistics.getCollectionFetchCount();
long queryExecutions = statistics.getQueryExecutionCount();

log.info("preparedStatements={}, entityFetches={}, collectionFetches={}, queryExecutions={}",
    preparedStatements, entityFetches, collectionFetches, queryExecutions);
```

These counters are scoped to the `SessionFactory`, not automatically isolated per request. In concurrent applications, calling `clear()` and reading metrics can wipe counters from other requests and produce unreliable numbers. Use these statistics in integration tests or low-concurrency test environments; in production, use per-request/transaction instrumentation or a datasource proxy with proper correlation.

`getPrepareStatementCount()` counts prepared statements recorded by Hibernate statistics, which does not always equal physical round trips or completed queries. Driver batching, caching, and execution mechanics can cause these numbers to diverge. Treat it as a signal, then verify with SQL logs or datasource instrumentation.

### 5.3. Counting SQL via Datasource Instrumentation

A datasource proxy or JDBC observability tool can record statement counts, SQL fingerprints, execution times, and request context. Common options include datasource-proxy, P6Spy, or APM instrumentation. When choosing one, check:

- Does it count prepared statements and batch executions?
- Can it group SQL by fingerprint without storing sensitive bind values?
- Does it attach trace IDs, endpoints, or transactions?
- Does it distinguish connection wait time, JDBC time, and database time?
- Is instrumentation overhead acceptable for the target environment?

An APM might show one request emitting 101 database spans, 100 of which share the fingerprint `SELECT ... FROM customers WHERE id = ?`. That is direct visual evidence of an N+1 pattern.

## 6. Reproducing N+1 in Integration Tests

N+1 should be caught with representative data in tests rather than discovered in production logs after users complain. A solid test creates multiple parent entities with distinct associations, runs the use case, and asserts statement counts.

Conceptual Spring Boot test example:

```java
@DataJpaTest
class OrderQueryTest {
    @Autowired EntityManager entityManager;
    @Autowired OrderRepository orderRepository;
    @Autowired EntityManagerFactory entityManagerFactory;

    @Test
    void queryCountShouldNotGrowPerOrder() {
        for (long i = 1; i <= 20; i++) {
            Customer customer = new Customer("Customer " + i);
            entityManager.persist(customer);

            Order order = new Order(customer, "OPEN");
            entityManager.persist(order);
        }
        entityManager.flush();
        entityManager.clear();

        Statistics statistics = entityManagerFactory
            .unwrap(SessionFactory.class)
            .getStatistics();
        statistics.clear();

        List<Order> orders = orderRepository.findByStatus("OPEN");
        List<String> names = orders.stream()
            .map(order -> order.getCustomer().getName())
            .toList();

        assertThat(names).hasSize(20);
        assertThat(statistics.getPrepareStatementCount())
            .isLessThanOrEqualTo(2);
    }
}
```

This test is an illustrative skeleton; add constructors, repository methods, transactions, and assertion imports per your project. The `<= 2` threshold only passes after the query is optimized to load customers with a proper fetch plan. On the initial N+1 code, statement count would be close to 21.

Notes:

- Calling `flush()` and `clear()` after setup prevents reusing newly persisted entities from the persistence context.
- Setup data should reference distinct customers so the first-level cache does not mask queries.
- Keep setup queries or setup lazy loads out of the measured window.
- Measure the exact flow that accesses the association; calling the repository without touching the association may not trigger N+1.
- Do not rely on a single rigid magic number across all Hibernate versions or queries; inspect fingerprints and growth trends as N increases.

## 7. Choosing an N+1 Fix Based on Data Needs

No single fetch strategy fits all use cases. Identify which data is genuinely needed, parent count, association cardinality, and whether pagination applies.

| Approach | Mechanism | Best Suited When | Risks to Check |
|---|---|---|---|
| `JOIN FETCH` | Joins association in the entity query | Association is needed for a specific use case | Row multiplication, duplicate roots, collection pagination |
| `@EntityGraph` | Declares fetch graph per repository method | Reusing entity while tailoring graph per query | Provider may generate unexpected SQL; inspect plan |
| Batch fetching | Groups multiple lazy loads into an `IN` query | Wanting to keep lazy loading while cutting query count | Still issues multiple batches; `IN` limits and memory |
| DTO projection | Selects only required columns | API/report only needs read-only data | Must define custom result types and mappings |
| Subselect fetching | Loads collections for a parent group via subquery | Use case loads the same collection for many parents | Can read wide datasets; Hibernate-specific |
| Second-level cache | Reuses entities/collections across sessions | Rarely changing data suited for caching | Invalidation, stale data, and does not replace fetch plans |

## 8. Using JOIN FETCH When Associations Are Needed Together

For a `ManyToOne` customer association, you can use a fetch join:

```java
@Query("""
    select o
    from Order o
    join fetch o.customer
    where o.status = :status
    order by o.createdAt desc
    """)
List<Order> findWithCustomerByStatus(@Param("status") String status);
```

Hibernate can generate one SQL join fetching orders and customers in the same query. When the service calls `order.getCustomer().getName()`, the association is already initialized and fires no extra SELECT per order.

### 8.1. JOIN FETCH on Collections

For collections, fetch joins can multiply SQL result rows. For example, an order with 5 line items appears 5 times in the SQL join output. The ORM must deduplicate and reconstruct the entity graph from those rows.

```java
@Query("""
    select distinct o
    from Order o
    left join fetch o.items
    where o.id = :id
    """)
Optional<Order> findWithItemsById(@Param("id") Long id);
```

`distinct` tells JPQL semantics to avoid duplicate root entities; how Hibernate handles distinct versus SQL DISTINCT varies by version. Even so, joined SQL rows still multiply and transfer more bytes. Joining multiple large collections in one query can trigger an expensive Cartesian multiplication.

### 8.2. Do Not Arbitrarily Fetch Join Multiple Bags

Hibernate can throw `MultipleBagFetchException` when fetch-joining multiple bag collections in one query. Even if you change collections to `Set` or another structure to sidestep the exception, joining multiple collections still multiplies rows by the product of their cardinalities.

For example, an order with 4 items and 3 payments yields 12 rows when both collections are joined. Usually it is better to fetch-join one collection and load the other via batch/subselect fetching or a separate query by key list.

### 8.3. JOIN FETCH and Pagination

Fetch-joining a collection combined with `LIMIT/OFFSET` can prevent pagination from working cleanly at the SQL level. Hibernate may load many rows and paginate in memory, or emit warnings depending on version and settings. That can cause the query to read far more data than the page size.

Ways to handle this:

1. Paginate root entities first, selecting only IDs and sort columns.
2. Run a second query to fetch associations for that page's ID list.
3. Use a DTO projection to fetch exact page data in a controlled query.
4. Use batch fetching for collections when retaining an entity graph.

Two-step example:

```java
Page<Long> pageIds = orderRepository.findPageIds(status, pageable);

List<Order> orders = orderRepository.findWithCustomerAndItemsByIdIn(
    pageIds.getContent()
);
```

The second query should preserve the page's ID order if the API relies on ordering; SQL `IN (...)` does not guarantee input ordering. Re-sort in the application using an ID map or encode ordering in the query. Also account for data changing between the two queries per transaction isolation semantics.

## 9. Using EntityGraph per Use Case

EntityGraph lets you specify which associations to load for a repository method without altering the entity's default fetch types.

Example:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @EntityGraph(attributePaths = {"customer"})
    List<Order> findByStatus(String status);
}
```

When a detail screen also needs `items`, declare a dedicated graph:

```java
@EntityGraph(attributePaths = {"customer", "items"})
@Query("select o from Order o where o.id = :id")
Optional<Order> findDetailById(@Param("id") Long id);
```

EntityGraph describes the desired fetch graph to the provider. It does not guarantee a single SQL JOIN; Hibernate may emit joins or secondary selects depending on mappings, queries, and limits. Always verify SQL logs and query counts after applying it.

Using per-use-case graphs avoids marking every association EAGER on the entity. A list view needing only customer names does not have to load payments, audit history, and item collections.

## 10. Batch Fetching to Reduce N+1

Batch fetching keeps associations lazy, yet when one association is accessed, Hibernate loads multiple uninitialized proxies or collections together in a single `IN` query.

### 10.1. Configuring Batch Size

You can configure a global default:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

Or configure per entity/collection using Hibernate annotations:

```java
@Entity
@BatchSize(size = 32)
public class Customer {
    // fields
}
```

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderItem> items = new ArrayList<>();
```

Annotation names and packages depend on Hibernate version; `@BatchSize` is a Hibernate extension, not a standard JPA annotation.

### 10.2. Query Count After Batch Fetching

If associations must be loaded for 100 parents with a batch size of 32, ideal supplemental queries drop to roughly:

\[
\left\lceil \frac{100}{32} \right\rceil = 4
\]

Total queries become roughly 1 root query plus 4 batch queries instead of 101 queries. Multiple queries still execute, yet the count scales by batch count rather than one per parent.

Actual results depend on which proxies/collections are accessed, what entities are already in the session, database parameter limits, dialect, and Hibernate's batching algorithm. Measure query counts and `IN` sizes in realistic environments.

### 10.3. When Does Batch Fetching Fit?

- The use case needs an entity graph without collection joins multiplying rows.
- Many parent entities need the same association loaded.
- Associations are accessed lazily within a well-bounded transaction.
- Several batched queries are acceptable instead of a single query.

Batch fetching fits poorly if only a small fraction of associations are accessed while batching loads unused data, or if oversized `IN` lists degrade execution plans. Test different batch sizes and inspect both latency and rows returned.

## 11. Using DTO Projections to Avoid Unnecessary Entity Loading

If an API needs only a subset of fields, a DTO projection is often the most direct and predictable approach. It avoids loading an entity graph only to accidentally trigger lazy associations in a mapper.

JPQL constructor projection example:

```java
public record OrderSummary(
    Long orderId,
    String customerName,
    Instant createdAt,
    BigDecimal totalAmount
) {}
```

```java
@Query("""
    select new com.example.api.OrderSummary(
        o.id,
        c.name,
        o.createdAt,
        o.totalAmount
    )
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """)
List<OrderSummary> findSummariesByStatus(@Param("status") String status);
```

The query selects only required columns and joins customer directly in SQL. Because the result is a DTO, code cannot trigger lazy proxy loads after the query finishes.

When aggregating collections, use `COUNT`, `SUM`, or subqueries at the right grain. Check for duplicates and `GROUP BY` correctness to ensure each DTO represents exactly one order. When pagination is required, projections are usually much easier to control than collection fetch joins.

## 12. N+1 Triggered in Mappers, Serializers, and Open Session in View

A query can look clean in the repository and still produce N+1 after returning entities to another layer.

### 12.1. Mappers Accessing Lazy Associations

Example mapper:

```java
OrderResponse toResponse(Order order) {
    return new OrderResponse(
        order.getId(),
        order.getCustomer().getName(),
        order.getItems().stream()
            .map(item -> new ItemResponse(
                item.getProduct().getName(),
                item.getQuantity()
            ))
            .toList()
    );
}
```

The mapper can trigger lazy loads for customer, items, and product. When called for every order, those associations can fire many SELECTs. Moving the mapper inside the same transaction does not fix N+1; it merely allows lazy loading to keep executing.

### 12.2. JSON Serialization

If a controller returns entities directly, Jackson or another serializer can invoke getters and trigger lazy loading. SQL then runs during response serialization, making query origins harder to trace and potentially causing N+1 outside the service transaction.

Prefer returning DTOs constructed within the service/transaction boundary. DTOs make API data requirements explicit and avoid relying on the persistence context during serialization.

### 12.3. Open Session in View

Open Session in View keeps the EntityManager/Session open across most of the HTTP request lifecycle. This allows lazy loading to continue firing after the service transaction commits. While convenient in some apps, it easily hides queries triggered in views or serializers.

Do not rely on OSIV to lazily pull in arbitrary associations. Define fetch plans in the service/repository, map to DTOs, and track total request query counts. If disabling OSIV, ensure all needed data is loaded before the transaction ends; otherwise, the application may throw `LazyInitializationException`.

## 13. Distinguishing N+1 from Other Query Problems

| Symptom | N+1 | Single Slow Query | Over-Fetching Query |
|---|---|---|---|
| Statement count | One root plus many identical-template statements | Often just one statement | One or a few statements |
| SQL pattern | Same fingerprint repeated with different binds | One expensive plan | Simple SQL yet huge rows/bytes |
| Correlation with N | Query count scales with entity count | Duration depends on data/plan | Rows and payload grow with data |
| Fix direction | Fetch plan, batching, projection | Indexes, SQL, stats, plans | Fewer columns/rows, pagination, streaming |

An endpoint can suffer from multiple issues at once. For instance, N+1 can emit many point lookups where each lookup also misses an index. Separate call count from per-call cost, then address both if needed.

## 14. Workflow for Investigating N+1 from Counts and Patterns

1. **Pick a concrete use case:** the slow endpoint, job, or service operation.
2. **Prepare representative data:** sufficient parents, distinct associations, and production-like cardinality.
3. **Measure total request queries:** use SQL logs, Hibernate statistics, a datasource proxy, or APM.
4. **Group by fingerprint:** spot repeated SELECTs sharing structure with varying bound keys.
5. **Trace to code:** identify the getter, collection, mapper, or serializer triggering lazy loading.
6. **Vary N:** run with 1, 10, 50, and 100 parents to verify whether query count scales linearly.
7. **Check caching:** verify whether first-level or second-level caches are masking queries.
8. **Choose a fetch strategy:** JOIN FETCH, EntityGraph, batch fetching, or DTO projection as needed.
9. **Re-measure:** compare query count, rows returned, bytes, DB time, app time, and p95/p99.
10. **Check side effects:** pagination, duplicate roots, memory, locks, and other queries.
11. **Add regression tests:** ensure query counts do not unexpectedly grow with entity count.

## 15. Complete Example: Optimizing an Order List

Suppose a screen displays 50 orders, customer name, and line item count. The entity has `ManyToOne customer` and `OneToMany items`.

### 15.1. Before Optimization

```java
List<Order> orders = orderRepository.findByStatus("OPEN");

return orders.stream()
    .map(order -> new OrderListItem(
        order.getId(),
        order.getCustomer().getName(),
        order.getItems().size()
    ))
    .toList();
```

Logs show:

```text
SELECT ... FROM orders WHERE status = ?                 -- 1
SELECT ... FROM customers WHERE id = ?                  -- 50
SELECT ... FROM order_items WHERE order_id = ?          -- 50
```

Total: 101 statements. If some orders share customers, customer queries may be fewer than 50; collection queries can still fire for every order.

### 15.2. DTO Projection Option

If the screen only needs those three fields, use an aggregate projection:

```java
public record OrderListItem(
    Long orderId,
    String customerName,
    Long itemCount
) {}
```

```java
@Query("""
    select new com.example.api.OrderListItem(
        o.id,
        c.name,
        count(i.id)
    )
    from Order o
    join o.customer c
    left join o.items i
    where o.status = :status
    group by o.id, c.name
    order by o.id desc
    """)
List<OrderListItem> findOrderListItems(@Param("status") String status);
```

This query joins and counts per order in a single statement. Verify your JPQL provider's support for record constructors, `count` return type, sort order, and execution plan. If another join multiplies `items`, adjust the aggregate or use a subquery to avoid double counting.

### 15.3. Entity Fetch Plan Option

If the use case needs managed entities and collections, fetch customer with the root and batch-fetch the collection:

```java
@EntityGraph(attributePaths = {"customer"})
List<Order> findByStatus(String status);
```

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

When the mapper accesses `items`, Hibernate loads the collections in groups. For 50 orders, collection queries can drop to roughly two batches instead of 50, depending on session and provider. Confirm via SQL logs.

### 15.4. Before and After Comparison

| Metric | Before | After Projection (Measurement Target) |
|---|---:|---:|
| Statement count | 101 | 1 |
| Root rows | 50 | Aggregated at order grain |
| Association fetches | 100 | No lazy fetches |
| Data transferred | Potential repeated customer/order columns | Only required DTO columns |
| Mapping | Traverses entity graph | Receives DTO directly |

These are example targets, not performance guarantees. A projection query may require sort/hash aggregation and process intermediate joined rows. Measure elapsed time, CPU, logical reads, and actual execution plans to verify the change truly improves performance.

## 16. Common Mistakes

- **Looking only at single-SQL duration:** overlooking total round trips per request.
- **Looking only at total query count:** failing to group fingerprints to spot per-entity repeats.
- **Switching every association to EAGER:** can over-fetch or still trigger secondary selects.
- **Fetch-joining every collection:** causes row multiplication, Cartesian products, or multiple-bag errors.
- **Fetch-joining collections with pagination:** can force Hibernate to paginate in memory or read excessive rows.
- **Enabling batch size without measuring:** batch fetching cuts query count yet can still load excess associations.
- **Using second-level cache to hide N+1:** cache hits mask queries without fixing fetch plans, and invalidation still carries cost.
- **Measuring when the persistence context already holds entities:** first-level cache makes query counts look artificially low.
- **Omitting serialization from measurement:** lazy queries can fire after the service/repository returns.
- **Treating global Hibernate Statistics as per-request metrics:** concurrency mixes counters across requests.
- **Leaving bind logging enabled in production:** can leak sensitive data and generate massive logs.
- **Optimizing query count alone:** one huge query can be slower than several batched queries; measure rows, bytes, CPU, and latency together.

## 17. Checklist for Identifying and Fixing N+1

- [ ] Selected the target request/use case and measured through response completion.
- [ ] Counted actual statements executed, not just repository method calls.
- [ ] Grouped SQL by fingerprint and spotted repeated templates with differing bind keys.
- [ ] Compared query counts as root entity count scaled from small to large.
- [ ] Pinpointed the association or getter triggering lazy loading.
- [ ] Checked mappers, serializers, and Open Session in View.
- [ ] Controlled first-level and second-level caches during measurement.
- [ ] Selected JOIN FETCH, EntityGraph, batch fetching, or DTO projection based on actual data needs.
- [ ] Checked for duplicate roots, joined row multiplication, and collection cardinality.
- [ ] Verified pagination, sorting, and memory bounds.
- [ ] Re-measured query count, DB time, app time, rows, bytes, and p95/p99.
- [ ] Added integration or query-count regression tests.
- [ ] Restricted SQL/bind logging and protected sensitive data.

N+1 in JPA/Hibernate is best diagnosed by pairing statement counts with repeated SQL patterns keyed off root entities and their associations. Measure across the entire request, test across varying dataset sizes, and pinpoint exactly where lazy loading fires. Then choose fetch joins, EntityGraph, batch fetching, or DTO projections matched to the required output—and verify query counts alongside data volume and execution time so you do not trade N+1 for an oversized join query.
