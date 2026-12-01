# Fixing N+1 Queries and Measuring Query Counts in Java Applications

A Java endpoint may only need to return a list of 30 orders along with customer names, yet the ORM ends up sending 31 SQL queries: one query to fetch the order list and 30 queries to fetch each customer individually. This is the N+1 problem. Each individual query may run fast, but total latency grows with record count, adds network round trips, holds connections open longer, and forces the database to process many unnecessary statements.

In DATABASE_PERFORMANCE, fixing N+1 means optimizing the data access path from the application to the database. You need to identify which relationships are being loaded repeatedly, pick a data-fetching strategy suited to the use case, measure statement counts and round trips before and after, and verify with representative-scale data. The goal is not cramming everything into a single giant SQL query. An overly wide join query can multiply row counts, load excess columns, and consume more memory than a few targeted queries.

This practical lesson uses Java, JDBC, and JPA/Hibernate as examples. The principles apply equally to any ORM or data access framework: queries must match the data that actually needs to be displayed, access counts must have clear upper bounds, and performance must be measured across the entire business operation.

## 1. What Is N+1?

N+1 happens when an application runs an initial query to retrieve N objects, then triggers an extra query for each object or accessed relationship. Total query count is typically:

\[
Q(N) = 1 + N
\]

If each object further triggers another query to load a nested relationship, query counts can multiply across several levels.

### 1.1. Orders and customers example

Suppose an API needs to return 50 orders, displaying each order's ID and customer name.

Initial query:

~~~sql
SELECT id, customer_id, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

Then, when code calls `order.getCustomer().getName()`, the ORM may issue a separate query for each customer:

~~~sql
SELECT id, name
FROM customers
WHERE id = ?;
~~~

If there are 50 orders and each customer access causes a read, statement count is 1 + 50 = 51. If multiple orders share the same customer, the persistence context's first-level cache may reduce repeated reads for the same entity within one transaction, but you must never rely on that to guarantee query counts.

### 1.2. N+1 is not limited to to-one relationships

Common scenarios:

- Order list and customers: one list query, then one query per customer.
- Post list and comments: one post query, then one comments query per post.
- Employee list and departments: query employees, then query departments during serialization.
- GraphQL resolvers: parent resolver fetches a list, child resolver calls a separate repository for each element.
- DTO mapping: loops calling services/repositories to enrich individual attributes.

Collection relationships tend to produce more obvious N+1 problems because lists can contain many elements. To-one relationships can also cause N+1 when fetch types or query plans cause the ORM to load associations entity by entity.

### 1.3. Nested N+1

Suppose a page displays 20 orders, each order has a customer, and each customer has an address. If code sequentially accesses both lazy associations, query count can approach:

\[
Q(N) = 1 + N + N
\]

If each order also loads a separate collection of line items, statement counts can grow further per order. With multiple relationship levels, examine the entire access path of the use case rather than fixing only the first query.

## 2. Why Does N+1 Slow Down Systems?

### 2.1. Increased round trips

Each statement may require sending commands over the driver and network, database parsing/checking, execution, and returning results. A primary-key SELECT may use minimal CPU, yet 100 send/receive cycles still carry network and coordination overhead.

If the database sits on a separate host or behind a proxy, round trips can be substantial relative to database processing time. Per-call latency accumulates and inflates endpoint duration.

### 2.2. Repeated parsing, planning, and execution overhead

Prepared statements and plan caches reduce preparation overhead, but do not eliminate executing multiple statements. The database still checks permissions, binds parameters, locates rows, builds results, and updates statistics on each execution.

### 2.3. Connections held longer

A request running dozens of sequential queries holds a database connection longer. Under higher traffic, the connection pool saturates quickly, forcing other requests to wait for acquisition and raising p95/p99 even on endpoints without N+1.

### 2.4. Higher database load and resource contention

N+1 increases index probes, buffer cache lookups, CPU, and I/O. Even if separate queries read identical data and cache hits reduce physical reads, the database still processes far more statements and logical reads than needed.

### 2.5. Latency scales with list size

If query count grows linearly with N, endpoint duration can grow linearly or worse as the database saturates. An endpoint that feels fine with 5 records can become visibly slow with 100 or 500 records.

## 3. Detecting N+1 in Java Applications

### 3.1. Enabling SQL logging in appropriate environments

Hibernate can log generated SQL. With Spring Boot, illustrative configuration:

~~~properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Do not enable broad bind-parameter logging in production because logs may capture emails, tokens, personal data, or sensitive business values. Use development/test environments or time-boxed diagnostics with proper masking and access controls.

Look for repeating patterns:

~~~sql
SELECT ... FROM orders WHERE status = ?;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
...
~~~

A query with identical SQL structure executed repeatedly with varying bind values is a signal to investigate. However, repeated queries are not always N+1; they could be intentional independent operations. Correlate SQL with the use case and call stack.

### 3.2. Inspecting queries per request

Application-wide SQL logs make it hard to tell which statements belong to the same request. Attach trace IDs or request IDs to logs and traces, and record:

- Endpoint or operation.
- Total statements per request.
- Execution time per statement.
- Query fingerprint rather than storing raw sensitive literals.
- Connection pool wait time and connection hold duration.
- Rows returned, if supported by tooling.

OpenTelemetry or APMs can generate database spans per statement. When a single request shows dozens of SQL spans with the same fingerprint, that is a strong signal to check for N+1.

### 3.3. Using Hibernate Statistics

Hibernate provides a Statistics API to observe prepared statement counts, entity loads/fetches, collection fetches, and other ORM operations. Enable via:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

In code with access to `SessionFactory`:

~~~java
Statistics statistics = sessionFactory.getStatistics();

long before = statistics.getPrepareStatementCount();
// Execute the target use case to measure in a test environment.
long after = statistics.getPrepareStatementCount();

long preparedStatements = after - before;
~~~

This example only illustrates taking a counter delta. Statistics are typically `SessionFactory`-scoped cumulative counters; concurrent requests can contaminate the delta with other requests' activity. Never reset global statistics in production just to measure one request. Use isolated tests, request-scoped instrumentation, or a datasource proxy for accurate counts.

Prepared statement count does not always equal actual network round trips. Drivers may reuse prepared statements, batch operations, or execute multiple times on the same statement. Understand the exact metrics of your tooling.

## 4. Measuring Statement Counts and Round Trips at the JDBC Layer

Measuring at the datasource or JDBC proxy lets you observe what the application sends via JDBC, even when ORMs or repositories obscure details.

### 4.1. Datasource proxy

Libraries like `datasource-proxy` can wrap a `DataSource` to count and log query executions. Conceptual example:

~~~java
DataSource monitoredDataSource =
    ProxyDataSourceBuilder.create(realDataSource)
        .name("application-db")
        .countQuery()
        .build();
~~~

After a use case completes in an isolated test, read query counts from `QueryCountHolder` using the API of your library version. Verify exact dependency and API versions; do not treat this snippet as a complete configuration for every version.

Advantages:

- Counts statements executed through JDBC.
- Captures query timing and statement types.
- Can integrate listeners to detect repeated queries.
- Well-suited for enforcing query budgets in integration tests.

Limitations:

- Does not necessarily count internal driver or protocol round trips.
- Batch executions may be recorded differently from updated row counts.
- Queries bypassing the wrapped datasource are not counted.
- Instrumentation adds overhead and requires safe logging configuration.

### 4.2. P6Spy

P6Spy intercepts SQL passing through JDBC and records execution durations. It is helpful for spotting repeating query patterns, though logs may contain bind values. Configure masking, activation windows, and retention appropriately.

### 4.3. StatementInspector

Hibernate's `StatementInspector` allows observing or modifying SQL before Hibernate dispatches a statement. It can be used to tag, count, or detect repeated SQL patterns in test environments.

This observes SQL generated by Hibernate, not a universal round-trip counter for all JDBC access. If the application uses multiple datasources or direct JDBC, instrument every access path.

## 5. Strategies for Fixing N+1

No single fetch strategy suits every relationship. Choose based on row counts, to-one vs. to-many cardinality, pagination, result size, and endpoint goals.

Common options:

1. `JOIN FETCH` or fetch join for relationships needed at the same time.
2. `EntityGraph` to declare per-use-case fetch plans.
3. Batch fetching to group multiple lazy loads into `IN` queries.
4. DTO projections to fetch only needed columns.
5. Intentional two-step fetching: fetch a page of IDs first, then load related data for those IDs.
6. `DataLoader` or batching at the resolver/service layer when looking up by keys.

## 6. JOIN FETCH for To-One Relationships

If an endpoint always needs the customer alongside each order, load both in one query:

~~~java
public interface OrderRepository extends JpaRepository<Order, Long> {

    @Query("""
        select o
        from Order o
        join fetch o.customer
        where o.status = :status
        order by o.createdAt desc
        """)
    List<Order> findWithCustomerByStatus(
        @Param("status") OrderStatus status
    );
}
~~~

When calling the repository, the ORM retrieves `Order` and `Customer` in the same join result. Accessing `order.getCustomer().getName()` no longer triggers a separate query because the association is already fetched.

### 6.1. INNER JOIN or LEFT JOIN?

`INNER JOIN` returns only orders with matching customers. If the association is optional and orders without customers must be preserved, use `LEFT JOIN FETCH`. Choose join types based on data semantics, not performance alone.

### 6.2. JOIN FETCH is not always optimal

Joins can multiply rows when loading collections. If an order has 10 order lines and 5 tags, joining both collections simultaneously produces a 10 x 5 = 50 row Cartesian product for a single order. The ORM must deduplicate entities and process a bloated result set.

For to-one relationships, fetch joins carry far less risk of row multiplication. For collections, evaluate sizes, number of relationships, and pagination behavior.

## 7. EntityGraph per Use Case

`EntityGraph` lets you specify associations to fetch on a repository method instead of marking associations `EAGER` on the entity itself.

~~~java
public interface OrderRepository extends JpaRepository<Order, Long> {

    @EntityGraph(attributePaths = {"customer"})
    List<Order> findByStatusOrderByCreatedAtDesc(
        OrderStatus status
    );
}
~~~

`EntityGraph` declares the fetch plan, while how the ORM executes it can depend on the provider and relationship type. After adding `@EntityGraph`, still inspect generated SQL and query counts to confirm N+1 is gone.

Never flip all relationships to `EAGER` to "fix" N+1. That causes unrelated use cases to load unnecessary data, generating wide joins or unexpected secondary queries. Pick fetch plans per screen or operation.

## 8. Batch Fetching for Lazy Relationships

Batch fetching consolidates lazy loads into `IN`-clause queries instead of firing one query per entity.

Hibernate configuration example:

~~~java
@Entity
@BatchSize(size = 32)
class Customer {
    // fields and mappings
}
~~~

Or a global default setting:

~~~properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
~~~

When code accesses customers across many orders, Hibernate can load a group of customers in one SQL statement with multiple IDs:

~~~sql
SELECT id, name
FROM customers
WHERE id IN (?, ?, ?, ...);
~~~

If 100 customers need loading and batch size is 32, relationship loads drop to roughly 4 queries instead of 100, in addition to the initial query. Exact counts depend on unique IDs, caches, provider, and access patterns.

### 8.1. Choosing batch size

Too small a batch size still generates many queries. Too large a batch size produces huge parameter lists, long SQL strings, memory pressure, or exceeds engine/driver bind parameter limits.

Pick the value by benchmarking on representative data. Check bind parameter limits, packet sizes, and execution plans of `IN` queries on your target DBMS.

### 8.2. Batch fetching is not JDBC batch writing

Batch fetching groups entity/collection reads to reduce `SELECT` counts. JDBC batching typically groups `INSERT`/`UPDATE`/`DELETE` statements to cut write round trips. The two techniques solve different problems.

## 9. DTO Projections: Fetching Only Displayed Data

If an endpoint only needs order ID, customer name, and total amount, there is no need to load full entities and all associations. DTO projections select only the required columns:

~~~java
public record OrderSummary(
    Long orderId,
    String customerName,
    BigDecimal totalAmount
) {}
~~~

~~~java
public interface OrderRepository extends JpaRepository<Order, Long> {

    @Query("""
        select new com.example.api.OrderSummary(
            o.id,
            c.name,
            o.totalAmount
        )
        from Order o
        join o.customer c
        where o.status = :status
        order by o.createdAt desc
        """)
    List<OrderSummary> findSummaries(
        @Param("status") OrderStatus status
    );
}
~~~

Projections avoid loading unnecessary entities and associations, reducing bytes transferred from the database and ORM hydration work. Use the exact DTO package name matching your project.

If the customer association is optional, replace `join` with `left join` and handle a potentially null `customerName` per business rules.

## 10. Intentional Two-Step Fetching for Large Collections

When paginating orders where each order has many lines, fetch-joining a collection directly with `Pageable` can explode joined row counts and break entity-level page limits.

A common approach:

1. Fetch the page of order IDs matching filters and sort order.
2. Load orders along with needed customers or collections in one query for that ID list.
3. Restore the order from the initial ID list if the `IN` query does not guarantee ordering.

Example:

~~~java
@Query("""
    select o.id
    from Order o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<Long> findPageIds(
    @Param("status") OrderStatus status,
    Pageable pageable
);

@Query("""
    select distinct o
    from Order o
    left join fetch o.customer
    left join fetch o.lines
    where o.id in :ids
    """)
List<Order> findGraphByIds(@Param("ids") Collection<Long> ids);
~~~

A `Page` query may execute an additional `COUNT` query to compute total pages. That `COUNT` is an intentional pagination cost, not N+1. If the client does not need total pages, use `Slice` or keyset pagination to avoid counting the whole dataset.

Do not join-fetch multiple large collections simultaneously if they create a Cartesian product. Load individual collections in batches or separate queries by ID list.

### 10.1. Restoring sort order

SQL with an `IN` condition does not guarantee returning rows in the order of the ID list. If the API requires `createdAt` order, add an appropriate `ORDER BY` or re-sort in the application using the fetched ID sequence.

### 10.2. Keyset pagination

On large datasets, high `OFFSET` values can force the database to read and skip many rows. Keyset pagination uses the last keys of the previous page:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Support for row comparison syntax varies by engine; it can be rewritten as an equivalent `OR` condition. Appropriate indexes typically cover `status`, `created_at`, and `id` in access order. Inspect the actual execution plan.

## 11. Handling N+1 in GraphQL or the Service Layer

N+1 does not come solely from ORM lazy loading. In GraphQL, each order's resolver may call `CustomerService.findById` individually. In the service layer, a loop may call a repository repeatedly:

~~~java
for (Order order : orders) {
    Customer customer = customerService.findById(order.getCustomerId());
    summaries.add(toSummary(order, customer));
}
~~~

Replace with a batch lookup:

~~~java
Set<Long> customerIds = orders.stream()
    .map(Order::getCustomerId)
    .collect(Collectors.toSet());

Map<Long, Customer> customers =
    customerRepository.findAllById(customerIds).stream()
        .collect(Collectors.toMap(Customer::getId, Function.identity()));

List<OrderSummary> summaries = orders.stream()
    .map(order -> toSummary(
        order,
        customers.get(order.getCustomerId())
    ))
    .toList();
~~~

Customer lookups drop to a single query for the ID set instead of one per order. For very large lists, split into appropriately sized batches.

In GraphQL, `DataLoader` batches keys requested by resolvers within the same execution window. Ensure loaders are request-scoped to prevent data leaks across users or tenants.

## 12. Measuring Query Counts Before and After Fixing

You cannot confirm N+1 is fixed merely by reading code. Measure statement counts for a use case with a sufficiently large record set.

### 12.1. Setting up an isolated measurement

A reliable measurement needs:

1. Creating a fixture with a known number of records.
2. Flushing seed data to the database.
3. Clearing the persistence context so entities are not already sitting in the first-level cache.
4. Clearing query counters after setup completes.
5. Executing the exact use case under test.
6. Reading query counts and timings.
7. Comparing query counts against input item counts.

If using second-level or query caches, explicitly decide whether to measure a warm cache or the real database path. For N+1 checks, caches usually must be controlled so every test runs under consistent conditions.

### 12.2. Testing example with Hibernate Statistics

~~~java
@SpringBootTest
class OrderQueryCountTest {

    @Autowired
    private EntityManager entityManager;

    @Autowired
    private OrderService orderService;

    @Autowired
    private EntityManagerFactory entityManagerFactory;

    @Test
    void loadsOrderSummariesWithinQueryBudget() {
        entityManager.flush();
        entityManager.clear();

        SessionFactory sessionFactory =
            entityManagerFactory.unwrap(SessionFactory.class);
        Statistics statistics = sessionFactory.getStatistics();
        statistics.clear();

        List<OrderSummary> result =
            orderService.findPaidOrderSummaries();

        long statementCount =
            statistics.getPrepareStatementCount();

        assertThat(result).hasSize(50);
        assertThat(statementCount).isLessThanOrEqualTo(2);
    }
}
~~~

This example is for an isolated test with no concurrent requests sharing the same `SessionFactory` during measurement. If the use case paginates, a `COUNT` query can bring the total to 2. If intentional auxiliary queries exist, adjust the budget to match the use case contract.

`Statistics` is a `SessionFactory`-wide counter. Under parallel tests or concurrent application traffic, counts can be polluted. Disable parallel execution for this test group or use a datasource proxy with an isolated measurement context.

### 12.3. Verifying query counts do not scale with N

A stronger check runs the same use case at two dataset sizes:

| Orders | Unfixed N+1 | Batched Fetch Plan |
|---:|---:|---:|
| 10 | 11 queries | 1-2 queries |
| 50 | 51 queries | 1-3 queries |
| 100 | 101 queries | 1-5 queries |

Numbers in the batch column are illustrative only. What matters is that query counts do not grow by one per entity. With a fixed batch size, queries may grow with batch count, but slowly and with a clear bound.

## 13. Enforcing Query Budgets in Integration Tests

A query budget caps the statement count for a use case. For example:

- Fetching 50 order summaries: at most 2 statements if running a page query and a count query.
- Fetching details of one order with customer and lines: at most 2-3 statements per fetch plan.
- Loading 100 customers by ID: at most one query for a small-enough batch or a defined batch count.

Do not enforce one universal number across every endpoint. Budgets must reflect functional requirements, pagination, consistency, and data-loading strategy.

### 13.1. Avoiding brittle assertions

If a test asserts exact equality to 1 query, a valid change such as adding an authorization check or `COUNT` query breaks the test even without N+1. Choose between:

- Exact counts when query shape is an explicit part of the contract.
- Upper bounds when legitimate extra queries may exist.
- Verifying query counts do not grow linearly as N increases.
- Checking for query fingerprints repeating excessively.

Query budgets must still remain tight enough to catch regressions. Setting an overly loose cap renders the test useless.

### 13.2. Separating setup from measurement

Do not count fixture creation, cleanup, or test transaction queries toward the use case query budget. Reset counters after setup or use a scoped listener. With auto-rolling-back test transactions, confirm `flush` and `clear` occurred prior to measurement.

## 14. Measuring Timing and Database Metrics Together

Reducing query count does not automatically guarantee a faster endpoint. A `JOIN FETCH` can return many duplicate rows, a giant `IN` query can yield a poor plan, and a DTO projection can scan too much data without an index.

After cutting statement counts, measure:

- Total endpoint duration and p50/p95/p99.
- Statement count and observed round trips.
- Total SQL time, not just per-statement duration.
- Logical reads and physical reads.
- Rows read and returned.
- Database and application CPU.
- Result set size and hydration memory.
- Connection acquisition time and hold duration.
- Lock waits or transaction duration if writes occur.

### 14.1. Distinguishing statement count from physical I/O

A `SELECT` may be served from the buffer cache, incurring zero physical reads yet still counting as a statement with logical reads. Conversely, a single wide-scan statement can read thousands of pages.

Query count measures how often the application issues commands; database I/O measures pages/blocks accessed. Both metrics complement each other.

### 14.2. Using execution plans

For queries rewritten with `JOIN` or `IN`, check:

- Does the selected index match predicates and join keys?
- Are estimated rows close to actual rows?
- Are there overly wide scans or high-loop nested loops?
- Are there sort/hash spills or large memory grants?
- Are there duplicate rows from collection joins?
- Does partition pruning trigger when filtering by partition keys?

In test environments, use `EXPLAIN ANALYZE` or equivalent tools to inspect actual behavior. In production, choose safe plan collection methods and avoid re-executing heavy queries just for metrics.

## 15. Practical Example: Fixing an Order Listing Endpoint

### 15.1. Version with N+1

~~~java
public List<OrderSummary> findPaidOrders() {
    List<Order> orders = orderRepository.findByStatus(
        OrderStatus.PAID
    );

    return orders.stream()
        .map(order -> new OrderSummary(
            order.getId(),
            order.getCustomer().getName(),
            order.getTotalAmount()
        ))
        .toList();
}
~~~

If `customer` is `LAZY`, the `map` loop can trigger an additional `SELECT` for every unloaded customer.

### 15.2. Projection version

~~~java
@Query("""
    select new com.example.api.OrderSummary(
        o.id,
        c.name,
        o.totalAmount
    )
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """)
List<OrderSummary> findSummariesByStatus(
    @Param("status") OrderStatus status
);
~~~

Service calls the projection repository:

~~~java
public List<OrderSummary> findPaidOrders() {
    return orderRepository.findSummariesByStatus(
        OrderStatus.PAID
    );
}
~~~

The query directly returns the data needed by the API without loading separate customer entities. If the endpoint needs pagination, use `Pageable` or keyset pagination and include pagination query counts in your budget.

### 15.3. Expected results

| Characteristic | Before | After |
|---|---|---|
| Queries fetching orders | 1 | 1 |
| Queries fetching customers | Potentially N | 0 separate queries |
| Total statements | 1 + N | Usually 1, plus count if paginated |
| ORM hydrated data | Entities and lazy associations | DTO projection |
| Risk | Queries scale with order count | Must verify join, filter, and indexes |

Actual results must be confirmed via SQL logs, query counters, and execution plans. If joining inflates row counts or large collections are needed, a two-step approach may fit better.

## 16. Considerations for Transactions, Caches, and Serialization

### 16.1. First-level cache can mask N+1

JPA's persistence context maintains an identity map. If multiple orders reference an already-loaded customer, the ORM may skip firing another `SELECT` for that customer within the same context.

A test repeating just a few customers may report lower query counts than production data. Build fixtures with many distinct foreign keys and clear the persistence context before measuring.

### 16.2. Second-level cache

A second-level cache can cut database queries, yet does not eliminate the underlying N+1 access pattern. Cache misses, evictions, or fresh deployments can cause a flood of queries to reappear. Measure both cache hits/misses and cold-cache scenarios.

Do not use caching to mask bad query patterns when data mutates frequently or strict consistency is required.

### 16.3. Lazy loading during JSON serialization

If a controller returns entities directly, the JSON serializer may invoke getters on `LAZY` associations after the service method finishes. SQL then executes during serialization or via Open Session in View.

Consequences:

- SQL executes outside where developers expect in the code.
- N+1 can trigger while iterating over collections.
- Transactions or sessions remain open longer.
- APIs accidentally expose internal entity data or structure not intended as a contract.

Prefer returning DTOs assembled inside the service/repository with an explicit fetch plan. Do not rely on Open Session in View to auto-load associations.

### 16.4. Batch size and IN-list limits

When loading many IDs via `IN`, split into batches respecting bind parameter limits and engine SQL size limits. For tens of thousands of IDs, avoid generating a massive `IN` clause; use temporary tables, table-valued parameters, staging tables, or DBMS-appropriate bulk mechanisms.

## 17. Anti-Patterns When Fixing N+1

- **Switching all associations to EAGER:** loads unnecessary data across unrelated use cases.
- **JOIN FETCHing all collections:** multiplies rows, duplicates entities, and spikes memory.
- **Using DISTINCT blindly:** can force expensive sorts/hashes to deduplicate, making queries heavier.
- **Increasing batch size arbitrarily:** creates huge parameter lists or hits driver limits.
- **Measuring only with a warm cache:** hides query costs on cache misses.
- **Testing with lists of 2-3 elements:** fails to reveal growth with N.
- **Counting application-wide queries with a global counter under concurrent traffic:** yields noisy data.
- **Ignoring pagination COUNT queries:** mistakes an intentional query for N+1.
- **Using SELECT \*:** fetches unneeded columns and entities.
- **Optimizing query count alone:** one full-table-scan SQL statement can still be slower than several small lookups.
- **Returning entities directly to serializers:** lazy loading triggers SQL outside services.
- **Skipping correctness checks:** joins can alter cardinality or drop rows if `INNER`/`LEFT JOIN` is chosen incorrectly.

## 18. Workflow for Fixing N+1

1. **Select the use case:** identify the slow endpoint, service method, or GraphQL operation.
2. **Create representative data:** enough entities and relationships to reflect real scale.
3. **Measure baseline:** query count, query fingerprints, endpoint latency, and database reads.
4. **Find repeating patterns:** trace SQL back to loops, lazy getters, mappers, or resolvers.
5. **Identify actually needed data:** columns, relationships, collections, and pagination.
6. **Pick a fetch strategy:** `JOIN FETCH`, `EntityGraph`, batch fetching, DTO projection, or two-step by ID.
7. **Verify semantics:** optional relations, duplicates, ordering, pagination, and transactions.
8. **Re-measure query counts:** confirm statement count does not scale linearly with N.
9. **Inspect execution plans:** verify indexes, rows, logical/physical reads, sorts/hashes, and spills.
10. **Benchmark the endpoint:** compare p50/p95/p99, CPU, memory, connection hold time, and throughput.
11. **Add a query budget:** write integration tests to prevent regressions.
12. **Monitor post-release:** track query fingerprints and statement counts in live traffic.

Change only one primary fetch strategy per measurement round if you want clear attribution. Simultaneously adding indexes, rewriting queries, enabling caches, and resizing pools makes it hard to identify what caused the improvement.

## 19. Checklist for Measuring and Fixing N+1

- [ ] Identified the use case and relationship causing repeated queries.
- [ ] Observed SQL per request or trace ID.
- [ ] Distinguished statement count, prepared statement count, and network round trips.
- [ ] Test data contains sufficient entities and diverse foreign keys.
- [ ] Flushed/cleared persistence context before measurement where needed.
- [ ] Controlled second-level cache and query cache.
- [ ] Selected fetch strategies per use case without global `EAGER` defaults.
- [ ] Evaluated `JOIN FETCH`, `EntityGraph`, batch fetching, and DTO projections.
- [ ] Checked collection joins, duplicate rows, and pagination.
- [ ] Measured query counts before/after and confirmed non-linear scaling with N.
- [ ] Measured endpoint latency, logical/physical reads, and execution plans.
- [ ] Checked connection hold duration and pool waits.
- [ ] Added query budgets in integration tests.
- [ ] Isolated count tests from setup queries and concurrent requests.
- [ ] Verified DTOs/responses do not trigger unexpected lazy loading.
- [ ] Verified business outcomes, access controls, and returned data.
- [ ] Monitored query fingerprints after deployment.

N+1 is an application data-access pattern issue: fetching a collection of objects triggers repeated queries proportional to element count. Fixing it properly requires choosing a fetch plan tailored to the use case, measuring statement counts at the JDBC/ORM layer, inspecting execution plans, and comparing latencies on representative data. DTO projections, fetch joins, `EntityGraph`, batch fetching, or batched ID queries are all useful in the right context. Enforce query budgets in integration tests so access counts do not grow linearly with list size, and continue monitoring p95/p99, reads, and connection hold times after shipping changes.
