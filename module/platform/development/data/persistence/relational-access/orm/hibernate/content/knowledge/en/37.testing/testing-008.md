# Testing SQL Query Counts and Detecting N+1 Per Operation in Hibernate

## 1. Why Test Query Counts Instead of Only Checking Results?

An order list endpoint can return the exact 50 expected records and still perform terribly. A typical test:

```java
List<OrderDto> result = orderService.listOrders();
assertThat(result).hasSize(50);
```

only checks output data. It fails to catch that the application executed 101 SELECT statements to build that list.

The common culprit is **N+1 selects**:

- One query loads N root entities.
- As code iterates entities and accesses a LAZY association, Hibernate loads extra data per entity.
- SQL statement count grows nearly linearly with record count or initialized associations.

A simple yet valuable performance test confirms that loading 50 orders emits a fixed number of queries—or scales in designed batches—instead of issuing one query per order.

**Query-count testing turns the fetch plan into a verifiable property of the use case.** It does not replace execution plan inspection or benchmarks, yet catches N+1 regressions early in CI.

### 1.1. Learning Objectives

After this lesson, you can:

1. Distinguish SQL statements, Hibernate query executions, JDBC prepared statements, and batch executions.
2. Use Hibernate Statistics to measure statement counts, query executions, and entity loads.
3. Use JDBC-level instrumentation to count SELECT/INSERT/UPDATE/DELETE per operation.
4. Build test data with cardinality sufficient to expose N+1.
5. Separate seed transactions, use-case transactions, and query measurement.
6. Test N+1 on to-one, to-many, nested associations, and JSON serialization.
7. Write assertions with reasonable thresholds rather than brittle exact numbers.
8. Test `JOIN FETCH`, `EntityGraph`, DTO projections, batch fetching, and pagination.
9. Avoid false negatives from L1/L2 caches, test transactions, parallel tests, or fixtures sharing associations.
10. Bring query budgets into CI and track performance per use case.

## 2. N+1 Seen from a Specific Operation

Suppose a screen needs to display a list of orders alongside customer names. Entities:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @Column(name = "order_number")
    private String orderNumber;

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public String getOrderNumber() { return orderNumber; }
}

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

Repository loads orders:

```java
List<PurchaseOrder> findAllByOrderByIdAsc();
```

Mapper:

```java
List<OrderDto> map(List<PurchaseOrder> orders) {
    return orders.stream()
        .map(order -> new OrderDto(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getName()
        ))
        .toList();
}
```

If Customer was not fetched, constructing DTOs can emit SQL:

```sql
SELECT ... FROM purchase_orders ORDER BY id;

SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
-- continues for each unloaded customer
```

With N orders referencing N distinct customers, query count approaches 1 + N. If many orders share one customer, the persistence context reuses the loaded entity and query count drops. Fixtures must therefore be crafted to exercise the realistic worst case the use case can hit.

### 2.1. Testing Correct Outputs Is Not Enough

A test can still pass even when:

- The repository runs 1 SELECT and the mapper triggers 50 more SELECTs.
- Hibernate loads 500 unneeded entities.
- A JOIN generates 20,000 duplicate SQL rows.
- A page query fetches a collection and paginates in memory.
- Serialization triggers lazy loading after the service returns.

Query-count tests catch several of these issues, though they must combine with assertions on data, pagination, rows, caches, and latency.

## 3. Define Clearly What Is Being Counted

The phrase "number of SQL queries" can refer to several distinct counters. Before setting a budget, pick the metric.

| Metric | What it counts | Used to |
|---|---|---|
| Hibernate query execution count | Query executions tracked by Hibernate | Track HQL/JPQL query activity |
| Hibernate prepared statement count | Prepared statements tracked by Hibernate | Estimate JDBC statement activity |
| JDBC statement executions | Times the driver executes a statement | Observe SQL via JDBC instrumentation |
| JDBC batch executions | `executeBatch` calls | Measure batching |
| JDBC batch entries | Parameter sets added to a batch | Count grouped DML volume |
| Entity load count | Entities loaded into persistence context | Detect over-hydrating entities |
| Entity fetch count | Entities fetched outside certain initial load paths per Statistics semantics | Observe secondary loads |
| Collection fetch count | Collections initialized by fetch operations | Detect collection loading |
| Result rows | Rows returned by database | Detect join multiplication/over-fetching |
| Request DB duration | Time spent on DB work in a request | Measure latency, not just query count |

**Never treat these counters as equivalent.** One HQL query can produce multiple SQL statements; one JDBC batch holds many DML entries yet one `executeBatch` call; one JOIN is a single statement yet can return thousands of rows.

### 3.1. Query Count Differs from Round Trips

A JDBC proxy counts statement executions, yet network round trips also depend on the driver, protocol, batching, fetch size, and database. When saying "2 SQL statements," specify whether you mean two JDBC-observed executions or two Hibernate query executions.

### 3.2. Query Count Differs from Complexity

One SELECT joining many tables, running heavy aggregates, and returning 100,000 rows can be slower than 5 small, well-indexed SELECTs. Query-count tests aim to detect unintended linear growth with cardinality, not force every use case into a single SQL statement.

## 4. Choosing Measurement Tools

Two main tool categories exist.

### 4.1. Hibernate Statistics

Pros:

- Built right into Hibernate.
- Tracks query executions, prepared statements, entity loads/fetches, collection loads/fetches, and cache activity.
- Useful in integration tests for comparing fetch plans.
- Does not require logging bind values.

Limitations:

- Statistics are usually `SessionFactory`-scoped, not automatically isolated per request.
- Counters can be polluted by parallel tests/requests.
- Not every counter corresponds to JDBC executions.
- `clear()` resets counters across the entire `SessionFactory`, potentially disrupting other monitoring.

### 4.2. JDBC-Level Instrumentation

Libraries like `datasource-proxy` or a DataSource wrapper can count statements per thread/request/test:

- Count SELECT, INSERT, UPDATE, DELETE.
- Measure execution duration per statement.
- Observe batch operations.
- Attach test/request context metadata.
- Optionally capture SQL text for classification without logging bind values.

Pros include being closer to actual JDBC execution than Hibernate query counters. Limitations include ensuring the exact DataSource Spring uses is wrapped, managing async/thread contexts, and distinguishing batches from individual statements.

### 4.3. Combining Both Layers

A useful workflow:

1. Hibernate Statistics for entity/collection/query counters.
2. JDBC proxy for real execution counts and timing.
3. SQL DEBUG on synthetic data when inspecting query shapes.
4. Database execution plans for slow queries.

Never enable bind TRACE on production data to hunt N+1.

## 5. Enabling Hibernate Statistics in Spring Boot

In test configuration:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
spring.jpa.open-in-view=false
```

Or in a dedicated test profile:

```yaml
spring:
  jpa:
    open-in-view: false
    properties:
      hibernate:
        generate_statistics: true
```

`hibernate.generate_statistics` turns on `SessionFactory` statistics. Depending on Hibernate version, this carries overhead; typically enable it only in test/diagnostic profiles unless continuous production metrics are intended.

### 5.1. Accessing Statistics from EntityManagerFactory

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.springframework.stereotype.Component;

@Component
public class HibernateStatisticsAccess {

    private final Statistics statistics;

    public HibernateStatisticsAccess(EntityManagerFactory emf) {
        SessionFactory sessionFactory =
            emf.unwrap(SessionFactory.class);
        this.statistics = sessionFactory.getStatistics();
    }

    public Statistics get() {
        return statistics;
    }
}
```

In tests, you can inject `EntityManagerFactory` directly and unwrap `SessionFactory` to measure. Avoid adding production components if only needed for tests.

### 5.2. Common Counters

```java
Statistics stats = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

long preparedStatements = stats.getPrepareStatementCount();
long queryExecutions = stats.getQueryExecutionCount();
long entityLoads = stats.getEntityLoadCount();
long entityFetches = stats.getEntityFetchCount();
long collectionLoads = stats.getCollectionLoadCount();
long collectionFetches = stats.getCollectionFetchCount();
long secondLevelCacheHits = stats.getSecondLevelCacheHitCount();
```

Exact counter names and semantics should be checked against your Hibernate version. These numbers are cumulative across the `SessionFactory`, not scoped by default to the most recent method call.

### 5.3. Resetting and Reading Counters

```java
stats.setStatisticsEnabled(true);
stats.clear();

OrderDetailDto dto = orderQueryService.getDetail(orderId);

long statements = stats.getPrepareStatementCount();
long loads = stats.getEntityLoadCount();
```

Read immediately after the operation to keep extra assertion queries from inflating measurements. If tests run in parallel or multiple requests share the `SessionFactory`, `stats.clear()` is unsafe for per-test attribution.

### 5.4. Statistics Work Without SQL Loggers Enabled

This is a key advantage: you can measure query counts without printing every SQL string or parameter value. On failure, log only counters and approved query keys; then reproduce on synthetic data to inspect SQL shape.

## 6. Testing Per Operation: Defining the Operation Boundary

An "operation" should align with a user-facing use case, such as:

- `GET /orders`: fetch list page.
- `GET /orders/{id}`: fetch detail.
- `POST /orders`: create order.
- `PATCH /orders/{id}/status`: update status.
- `DELETE /orders/{id}`: soft or physical delete per policy.

Each use case gets its own query budget. Never sum query counts across an entire test suite and conclude an endpoint has N+1.

### 6.1. Measure at the Right Entry Point

When testing a Spring service's transaction boundary, call the Spring-injected bean through its proxy:

```java
@Autowired
private OrderQueryService orderQueryService;

@Test
void measuresDetailUseCase() {
    OrderDetailDto dto = orderQueryService.getDetail(orderId);
}
```

Never instantiate `new OrderQueryService(...)` in tests; doing so bypasses Spring proxies, transaction management, and interceptors.

### 6.2. Avoid Outer Test Transactions When Measuring Commit Behavior

If a test method is annotated with `@Transactional`, the service method may join the open test transaction. When the service returns, the transaction has not committed yet, and flush/commit SQL may fire after you read counters.

To test a realistic use case via Spring proxy:

- Omit outer `@Transactional` on the test method.
- Seed data in a separate committed transaction.
- Call the service bean.
- Read counters immediately after the transactional method finishes.
- If raw database assertions are needed, run them in a new transaction after capturing measurements.

With `@DataJpaTest`, Spring normally wraps tests in a transaction and rolls back at the end. Use `TestTransaction` to commit/end intentionally, or use `@SpringBootTest` with `TransactionTemplate` for clear boundaries.

### 6.3. Flush Does Not Mean Commit

In repository tests, `entityManager.flush()` forces Hibernate to send pending SQL to the database; it does not commit the transaction. If measuring a write inside a test transaction, decide whether you are measuring up to flush or up to commit. With a service proxy called outside any outer transaction, the transaction interceptor normally commits/rolls back before the method returns.

## 7. Preparing Fixtures So N+1 Is Not Masked

Test data determines whether the test catches bugs.

### 7.1. Use Distinct Association Targets

If 100 orders all reference the same Customer, Hibernate loads that Customer once and reuses it from L1. The test might see only 2 statements even though the mapper accesses the lazy association per order.

To test to-one N+1, give each Order a distinct Customer.

### 7.2. Use Collections with Clear Cardinality

To test to-many N+1:

- Create 10 orders.
- Give each order 2–5 lines.
- Ensure every order's collection is accessed.
- Avoid empty collections that cause mappers to skip getters.
- Do not rely on warm L2 cache from seeding.

### 7.3. Create Sufficiently Diverse Nested Data

For Order → Lines → Product:

- Create multiple orders.
- Give each order multiple lines.
- Have each line reference a distinct Product to expose lazy loads.
- If testing shared products, write a separate test.

### 7.4. Avoid Single-Record Fixtures

A test with 1 Order often cannot distinguish:

- 1 query loading root + 1 query loading association.
- 1 query loading root and association via JOIN.

Both can produce 2 statements. With 50 records, the difference between a sound fetch plan and N+1 becomes unmistakable.

### 7.5. Seed Data Before Resetting Counters

Seeding emits INSERTs, fetches sequence values, flushes, and may run extra SELECTs. Resetting Statistics before seeding folds fixture work into the use case's query count and breaks assertions.

The order should be:

1. Seed/commit fixture.
2. Clear L1 context and evict L2 if needed.
3. Reset counters.
4. Invoke the exact use case.
5. Capture counters.
6. Assert results and budget.

## 8. Separating Seed Transactions and Measured Transactions

Example using `TransactionTemplate`:

```java
@SpringBootTest
class OrderQueryCountIT {

    @Autowired
    private TransactionTemplate transactionTemplate;

    @PersistenceContext
    private EntityManager entityManager;

    private Long seedOrders(int count) {
        return transactionTemplate.execute(status -> {
            for (int i = 0; i < count; i++) {
                Customer customer = new Customer("Customer " + i);
                entityManager.persist(customer);

                PurchaseOrder order = new PurchaseOrder(
                    customer, "ORDER-" + i
                );
                entityManager.persist(order);
            }

            entityManager.flush();
            entityManager.clear();

            return findFirstOrderId();
        });
    }
}
```

`Customer`, `PurchaseOrder` constructors, and `findFirstOrderId()` are assumed fixture helpers. In real code, avoid querying for the first ID by storing generated IDs in a list before clearing or querying after commit.

### 8.1. Why Clear?

`EntityManager.clear()` detaches all entities in the current persistence context. When the measured operation runs in a fresh persistence context, Hibernate cannot reuse the managed objects created during seeding.

If the test method itself sits inside a different transaction, ensure the measured context is truly fresh; clearing one context does not clear another transaction's/service's context.

### 8.2. Evict Second-Level Cache for Cold-Cache Tests

```java
entityManagerFactory.getCache().evictAll();
```

This evicts entity/collection cache regions via the JPA Cache API at persistence-unit scope. Query caches are a separate mechanism with Hibernate-specific APIs to evict query regions. Consider parallel tests because global cache eviction can interfere with other tests.

Simpler still, disable L2 cache in the test profile if the goal is measuring cache-independent fetch plans.

### 8.3. L1 and L2 Serve Different Roles

- **L1/persistence context:** single EntityManager/Session; often causes tests to reuse already-loaded entities.
- **L2 cache:** shared across `SessionFactory`; can hide secondary SELECTs on a second run.
- **Query cache:** caches query results; can vary SQL counts between cold/warm runs.

Fetch-plan tests should include a cold-context scenario; cache behavior can be tested separately.

## 9. Example Test Detecting N+1 on a To-One Association

Suppose the current service loads orders then maps `Customer.name`:

```java
@Service
public class OrderQueryService {

    private final PurchaseOrderRepository orders;

    public OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public List<OrderRowDto> list() {
        return orders.findAllByOrderByIdAsc().stream()
            .map(order -> new OrderRowDto(
                order.getId(),
                order.getCustomer().getName()
            ))
            .toList();
    }
}
```

DTO:

```java
public record OrderRowDto(Long id, String customerName) {}
```

Test with Hibernate Statistics:

```java
@SpringBootTest(properties = {
    "spring.jpa.open-in-view=false",
    "spring.jpa.properties.hibernate.generate_statistics=true"
})
class OrderQueryCountIT {

    @Autowired
    private OrderQueryService service;

    @Autowired
    private EntityManagerFactory emf;

    @Test
    void listShouldNotIssueOneCustomerQueryPerOrder() {
        seedOrdersWithDistinctCustomers(50);

        Statistics stats = emf.unwrap(SessionFactory.class)
            .getStatistics();

        stats.clear();

        List<OrderRowDto> result = service.list();

        long statements = stats.getPrepareStatementCount();

        assertThat(result).hasSize(50);
        assertThat(statements).isLessThanOrEqualTo(2);
    }
}
```

Threshold 2 reflects expectations for the root query plus one additional fetch in a given mapping; if repositories, filters, or count logic validly emit extra queries, adjust the budget to match the design. While N+1 remains, statement count will approach 51 and the assertion fails.

### 9.1. Fixing with JOIN FETCH

Repository:

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    order by o.id
    """)
List<PurchaseOrder> findAllWithCustomer();
```

The service then switches to this method. The test keeps the exact same fixture and query budget assertion. The test guards behavior at the use-case level without coupling to one implementation detail.

### 9.2. Fixing with DTO Projection

If the list needs only ID and customer name, the query can project directly to the DTO:

```java
@Query("""
    select new com.example.orders.api.OrderRowDto(
        o.id, c.name
    )
    from PurchaseOrder o
    join o.customer c
    order by o.id
    """)
List<OrderRowDto> findRows();
```

Projections can need just one SELECT while avoiding hydrating entities/proxies. Query-count tests protect the use case if someone accidentally reverts the repository to entity loading with lazy mapping.

## 10. Example Test for To-Many Collection N+1

Service:

```java
@Transactional(readOnly = true)
public List<OrderLineCountDto> lineCounts() {
    return orders.findAllByOrderByIdAsc().stream()
        .map(order -> new OrderLineCountDto(
            order.getId(),
            order.getLines().size()
        ))
        .toList();
}
```

If each collection is unloaded, SQL may consist of one orders query plus one collection query per order.

### 10.1. Fixture

Create 20 orders, each with at least one line. If only 3 orders have lines, code can generate different query counts depending on collection initialization.

### 10.2. Test

```java
@Test
void collectionAccessShouldNotGrowLinearly() {
    seedOrdersWithLines(20, 3);

    Statistics stats = sessionFactory.getStatistics();
    stats.clear();

    List<OrderLineCountDto> result = service.lineCounts();

    long statements = stats.getPrepareStatementCount();

    assertThat(result).hasSize(20);
    assertThat(result).allMatch(row -> row.lineCount() == 3);
    assertThat(statements).isLessThanOrEqualTo(3);
}
```

A budget of 3 can fit a root query plus batch/collection queries. For other fetch plans, set the threshold based on actual SQL.

### 10.3. Fixing with Batch Fetching

Mapping:

```java
@OneToMany(mappedBy = "order")
@BatchSize(size = 16)
private List<OrderLine> lines = new ArrayList<>();
```

With 20 owners and batch size 16, Hibernate can load collections in two batches instead of 20 individual queries, depending on access patterns and provider state. Query-count tests should set thresholds aligned with expected batch counts rather than assuming every version emits the exact same statement count.

## 11. Detecting Nested N+1: Order → Lines → Product

One query loads Orders, then loads Lines per Order, then loads Product per Line, creating multi-level N+1.

### 11.1. Test Data Must Avoid Accidental Target Reuse

If 100 lines all reference one Product, L1 cache keeps Product loads artificially low. To expose worst-case behavior, assign a distinct Product per line. Another test can exercise the shared-Product scenario.

### 11.2. Testing Output and Query Count

```java
@Test
void orderDetailsShouldLoadLinesAndProductsInBoundedQueries() {
    Long orderId = seedOneOrderWithLinesAndDistinctProducts(40);

    Statistics stats = sessionFactory.getStatistics();
    stats.clear();

    OrderDetailDto dto = service.getDetail(orderId);

    long statements = stats.getPrepareStatementCount();

    assertThat(dto.lines()).hasSize(40);
    assertThat(dto.lines())
        .allMatch(line -> line.productName() != null);
    assertThat(statements).isLessThanOrEqualTo(3);
}
```

In an implementation running one header+customer query and one lines+product query, two primary SELECTs usually occur. A budget of 3 leaves deliberate room for filters; never set thresholds so wide they mask N+1.

### 11.3. Query Count Does Not Grow with Line Count

Run the same logic with 5, 20, and 100 lines. If query count jumps from 2 to 21 to 101, Product is likely being loaded per line. If statement count holds near 2 while result rows grow with lines, that reflects natural data growth for the use case.

## 12. Testing Across Cardinalities: 1, 10, 100

An absolute assertion can occasionally be sensitive to count queries, sequence lookups, filters, or Hibernate versions. Testing **growth across cardinalities** exposes N+1 trends.

| Order count | Good fetch plan | Typical to-one N+1 |
|---:|---:|---:|
| 1 | 1–2 statements | 2 |
| 10 | 1–2 statements | 11 |
| 100 | 1–2 statements | 101 |

### 12.1. How to Compare

1. Seed 1 order with a distinct customer, reset counters, run use case, record count.
2. Seed 10 orders with 10 distinct customers, reset counters, run again.
3. Seed 100 orders with 100 distinct customers, reset counters, run again.
4. Compare counts and outputs.
5. With batch fetching, expect counts to grow by batch count, e.g., `ceil(N / batchSize)`, not by `N`.

### 12.2. Do Not Require Every Count to Be Identical

With batch fetching, queries grow with batch count. With `Page`, a count query may run depending on page size. With empty results, Hibernate may run a single query and skip secondary queries.

What to catch is **unintended linear growth**. Set an upper bound based on batch size or compare the delta between two cardinalities.

### 12.3. Growth-Based Assertion Example

Pseudocode:

```java
long countFor10 = measureListOperation(10);
long countFor100 = measureListOperation(100);

assertThat(countFor100 - countFor10)
    .isLessThanOrEqualTo(4);
```

This illustrates a fetch plan expecting nearly constant queries. If batch size is 32, the difference grows by a few batches and the threshold must match the design. Do not blindly copy 4 if the real query plan has different count/child queries.

## 13. Using datasource-proxy to Count JDBC Statements

Hibernate Statistics is convenient yet `SessionFactory`-global. To count statements closer to JDBC execution and categorize SELECT/DML, use `datasource-proxy` or an equivalent tool.

### 13.1. QueryCountHolder Concept

Some versions of `datasource-proxy` provide `QueryCountHolder` and `QueryCount` to retrieve counts:

```java
QueryCountHolder.clear();

OrderDetailDto dto = service.getDetail(orderId);

QueryCount count = QueryCountHolder.getGrandTotal();

long selects = count.getSelect();
long inserts = count.getInsert();
long updates = count.getUpdate();
long deletes = count.getDelete();
```

Exact imports/APIs depend on the `datasource-proxy` version and configuration. The snippet assumes Spring Boot's DataSource is wrapped by a proxy with a query-count listener.

### 13.2. Wrapping the Right DataSource

Merely adding the dependency does not count queries automatically. Ensure:

- `EntityManagerFactory` receives the wrapped DataSource.
- Spring's transaction manager and Hibernate use that same DataSource.
- No second DataSource bypasses the proxy.
- The listener does not log parameter values.
- The test collector resets on the right thread/context.
- Async work is counted separately or uses explicit context propagation.

### 13.3. Counting Per Operation/Thread

Synchronous requests usually run on one thread; thread-local query counts work nicely. With `@Async`, schedulers, reactive pipelines, or executor pools, query work may run on different threads and miss the counter. Use a trace/request-scoped listener or explicit test context propagation when measuring the full operation.

### 13.4. QueryCountHolder Is Not a Hibernate API

Do not import `QueryCountHolder` from Hibernate. It belongs to the `datasource-proxy` library. Pin versions and consult the library's official documentation before copying code into a project.

### 13.5. Counting Batches Separately

A batch of 50 INSERT entries can be reported by a proxy by query entries, batch executions, or both depending on the listener. When testing write paths, decide whether you are measuring:

- Distinct SQL statement types.
- Parameter sets.
- `executeBatch` calls.
- Affected rows.

Never compare batch counts with Hibernate prepared statement counts as if they were the same metric.

## 14. Separating SELECTs from DML Per Operation

An order-creation use case may legitimately perform:

- SELECT to verify Customer.
- SELECT to load Product IDs or inventory.
- INSERT Order.
- INSERT OrderLines.
- UPDATE inventory or related tables.

Asserting only total prepared statement count makes it hard to tell whether a regression added an N+1 SELECT or expected child INSERTs.

| Category | Example | Test question |
|---|---|---|
| SELECT | Load Customer/Product | Is there N+1? |
| INSERT | Create Order/Lines | Is it batched? Any extra inserts? |
| UPDATE | Dirty checking/version | Any repeated updates? |
| DELETE | Physical/cascade delete | Any unexpected operations? |
| BATCH | `executeBatch` | Is DML grouped properly? |

### 14.1. Query Budget for a Write Operation

Example creating an Order with 5 lines:

- 1 SELECT verifying Customer.
- 1 SELECT loading Products or inventory, per query design.
- 1 INSERT Order.
- N line INSERTs, potentially batched.
- Domain inventory UPDATEs.

Do not impose "at most 3 SQL statements" on this operation if the domain requires writing 5 lines. Check SELECT budgets and batching behavior separately.

### 14.2. Flush Can Emit DML at Transaction End

Hibernate dirty checking normally flushes before commit or when a query requires auto-flush. Measuring counters before the transaction finishes can miss trailing DML. Invoke services through proxies and measure after the transactional method finishes, or flush explicitly when testing repository-level units of work.

## 15. Testing DTO Projections to Avoid Unneeded Entity Loading

A list page needs only order ID, number, customer name, and line count. DTO:

```java
public record OrderSummaryDto(
    Long id,
    String orderNumber,
    String customerName,
    long lineCount
) {}
```

JPQL:

```java
@Query("""
    select new com.example.orders.api.OrderSummaryDto(
        o.id,
        o.orderNumber,
        c.name,
        count(l.id)
    )
    from PurchaseOrder o
    join o.customer c
    left join o.lines l
    group by o.id, o.orderNumber, c.name
    order by o.id
    """)
List<OrderSummaryDto> findSummaries();
```

Tests can verify:

- Result has the expected row count.
- Each DTO has exact customer name and count.
- Query executions/statement counts fit the budget.
- Entity load count is low or negligible compared to an entity-based implementation (per provider/projection).
- No extra queries fire when serializing the DTO.

### 15.1. Projection Does Not Mean Every Query Uses One SQL Statement

A Page projection can run a data query and a count query. Queries with filters/joins or differing provider behavior can emit extra statements. Test against the real use case instead of mechanically enforcing "one SELECT."

### 15.2. Verify Count Queries Are Correct

If a page query uses GROUP BY, HAVING, or filters on a child association, the count query must count root groups accurately. A count query with low SQL count yet wrong `totalElements` is still a bug.

## 16. Testing JOIN FETCH and EntityGraph

### 16.1. JOIN FETCH

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.id = :id
    """)
Optional<PurchaseOrder> findWithCustomer(@Param("id") Long id);
```

Measurement test:

```java
@Test
void detailFetchesCustomerWithoutSecondarySelect() {
    Long id = seedOrderWithCustomer();

    stats.clear();

    OrderDetailDto dto = service.getDetail(id);

    assertThat(dto.customerName()).isNotBlank();
    assertThat(stats.getPrepareStatementCount())
        .isLessThanOrEqualTo(2);
}
```

### 16.2. EntityGraph

```java
@EntityGraph(attributePaths = {"customer"})
Optional<PurchaseOrder> findDetailById(Long id);
```

The same use-case test protects the query budget. Do not assert generated SQL must contain one specific JOIN unless that is an intentional technical contract; providers may use secondary selects while still meeting the budget.

### 16.3. Measure Both Row Count and Query Count

An `EntityGraph` containing to-many associations can reduce statement count yet trigger row multiplication. When performance-critical, add datasource/database instrumentation to check rows returned, query plans, or response timing.

## 17. Testing Batch Fetching

Mapping:

```java
@Entity
@BatchSize(size = 32)
public class Customer {
    @Id
    private Long id;
    private String name;
}
```

Or configuration:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

Fixture test with 100 orders and 100 distinct customers:

1. Query orders.
2. Access each order's customer name within the same Session.
3. Count SELECT statements.
4. Compare batch size 1 vs. 32.
5. Confirm query counts drop roughly with batch count.

Do not assert exact `ceil(100/32)` if extra queries, pre-loaded IDs, caches, dialect bind limits, or Hibernate version differences apply. Use a reasoned upper bound and inspect generated SQL in local synthetic tests when needed.

### 17.1. Batch Fetch Is Not JDBC DML Batching

`hibernate.default_batch_fetch_size` optimizes **reading lazy associations**. `hibernate.jdbc.batch_size` groups INSERT/UPDATE/DELETE statements. Though similarly named, their purposes differ.

## 18. Testing FetchMode.SUBSELECT

```java
@OneToMany(mappedBy = "order")
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines;
```

Test:

- Load a set of Orders with the same query.
- Access one Order's collection.
- Measure statement count.
- Inspect which collections initialized and total OrderLines loaded.
- Compare against `@BatchSize` and bulk child queries.

SUBSELECT can load collections for many owners from the initial query set even when code accesses only a subset. Do not assert only statement counts; verify hydrated data volume stays within use-case needs.

## 19. Pagination: Testing N+1 and In-Memory Pagination

A query:

```java
@Query("""
    select o from PurchaseOrder o
    left join fetch o.lines
    order by o.createdAt desc
    """)
Page<PurchaseOrder> findPageWithLines(Pageable pageable);
```

risks paginating over joined rows rather than root orders. It may emit one SELECT yet return excessive rows or force Hibernate to paginate in memory.

### 19.1. Fail Fast

In Hibernate 6, you can enable:

```properties
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
```

This fails when Hibernate detects pagination combined with a collection fetch in supported cases, rather than silently performing in-memory pagination.

### 19.2. Testing a Two-Phase Strategy

- Phase 1: `Page<Long>` IDs in a stable order.
- Phase 2: load headers/customers for that ID set.
- Phase 3: load lines/products for that ID set.
- Group child DTOs and return in ID order.

Query count becomes a small constant per page, independent of parent count. Also assert the page contains all parents, complete child collections, and exact ordering.

### 19.3. Empty Pages and Empty ID Sets

If page IDs are empty, the service must return an empty page without issuing an IN query with an empty collection. Write a dedicated test for the last page or filters matching zero rows.

### 19.4. Count Queries and Concurrent Data

The page query, count query, and phase-2 queries may observe data at different points depending on transaction isolation. Query-count tests do not prove snapshot consistency; write separate tests if the use case demands it.

## 20. Testing OSIV and Serialization

N+1 sometimes surfaces only when a JSON serializer touches entity associations.

### 20.1. Disable OSIV in Integration Tests

```properties
spring.jpa.open-in-view=false
```

Call HTTP endpoints using MockMvc or WebTestClient (depending on stack). The test method should not hold an outer transaction wrapping the request when simulating a real request.

### 20.2. Measure Query Count Across the Entire Request

With a JDBC proxy and a request-scoped listener, measure from request start until response serialization completes. With `SessionFactory`-wide Hibernate Statistics, isolate the test so no concurrent requests interfere.

### 20.3. Confirm DTOs Trigger No SQL After the Service

The service returns a materialized `OrderDetailDto`; the JSON serializer reads only DTO fields. Capture query counts after the service and after serialization, confirming serialization adds zero queries.

### 20.4. Do Not Let OSIV Hide Bugs

With OSIV enabled, an endpoint may avoid throwing `LazyInitializationException` yet still emit N+1 in the controller/serializer. A test checking only HTTP 200 is insufficient.

## 21. Testing Query Counts Per Write Operation

N+1 is not confined to SELECTs. Cascades, validation, and lazy associations in write services can also emit excessive queries.

### 21.1. Create Operation

A service creating an Order and multiple OrderLines may need to:

- Load Customer.
- Load Products or check inventory.
- Insert Order.
- Insert Lines.
- Update inventory.

Measure SELECTs separately from DML. INSERT counts scaling with line counts is expected; N+1 SELECTs loading one Product at a time usually is not.

### 21.2. Update Operation

Example updating an Order's status:

- SELECT Order.
- Possibly SELECT an association to validate the transition.
- UPDATE Order with version.
- Possibly UPDATE audit/outbox rows.

Tests should assert accurate status and version alongside query budgets. Do not force one query if business rules require database validation.

### 21.3. Delete Operation

Deleting an entity with cascades can cause Hibernate to load collections or emit many DELETE/UPDATE statements. With soft delete, query paths and DML differ from physical delete. Tests must measure the chosen policy and verify child rows.

### 21.4. Flush and Commit

With a `@Transactional` method invoked through a Spring proxy, final SQL can fire at commit before the caller receives the return value. Measuring right after the service method returns normally captures the separate transaction's flush/commit. An outer test transaction breaks that boundary.

## 22. Avoiding Skewed Tests from Caches and Persistence Contexts

### 22.1. L1 Cache Reduces Query Counts

Within one Session, the same entity ID has only one managed instance. If the fixture loaded Customer before measurement, the mapper issues no extra SELECT. Resetting Statistics does not clear the persistence context.

Use a fresh EntityManager or explicitly clear the context before the operation.

### 22.2. L2 Cache Reduces Secondary Selects

If Customer is cached, a lazy proxy can initialize from L2 with zero SQL. Tests may pass the query budget even though the fetch plan remains unfixed.

Disable L2 in fetch-plan tests or evict regions before each run.

### 22.3. Query Cache Masks SELECTs

If query cache is enabled and results are cached, queries emit less SQL than on a cold run. Check cache hits/misses and separate cold/warm scenarios.

### 22.4. Do Not Clear Global Caches During Parallel Tests

`Cache.evictAll()` and `Statistics.clear()` affect the entire persistence unit/`SessionFactory`. Under parallel execution, they can corrupt measurements in sibling tests. Disable parallelism for suites measuring global counters or use scoped JDBC listeners.

## 23. Designing Non-Brittle Assertions

A solid query-count test catches regressions without failing whenever Hibernate alters internal implementation details unrelated to the use case.

### 23.1. Prefer Reasoned Upper Bounds

Good:

```java
assertThat(statementCount).isLessThanOrEqualTo(3);
```

when backed by a clear rationale: 1 header query, 1 lines query, and potentially 1 count/filter query.

Brittle:

```java
assertThat(statementCount).isEqualTo(2);
```

when the system uses filters, interceptors, or valid count queries and `2` is merely an incidental detail of the current version.

Still, upper bounds must not be too loose. If N+1 emits 101 statements and the limit is 150, the test protects nothing.

### 23.2. Assert Growth Across Cardinality

A constant fetch plan uses 2–3 queries for either 10 or 100 records. Batch fetching scales with batch count. Tests should mirror expected complexity:

- Constant: `count(100) <= count(10) + smallAllowance`.
- Batched: `count(N)` does not exceed `root queries + ceil(N/batchSize) + allowance`.
- Per-parent: grows close to `N`, typically an unintended regression.

### 23.3. Separate Budgets by SQL Type

Example:
- `SELECT <= 3`.
- `INSERT <= created entity count (or batch entries)`.
- `UPDATE <= aggregate transitions`.
- `DELETE <= child rows per policy`.

This lets test failures pinpoint which query category spiked.

### 23.4. Do Not Assert Full SQL Strings Unless Necessary

SQL aliases, whitespace, column order, dialects, and Hibernate versions change. Query-count tests should assert behavior/metrics. Assert specific SQL shapes only when they are critical contracts (e.g., no pagination over collection fetch, tenant predicate present, or index-friendly condition), keeping assertions resilient to aliases/formatting.

### 23.5. Do Not Neglect Output Correctness

A fetch plan can lower query counts by dropping associations or filtering incorrectly. Always assert DTO fields, collection sizes, ordering, totals, and authorization alongside the query budget.

## 24. Parallel Execution and Isolation

Hibernate Statistics are global per `SessionFactory`. If JUnit runs two tests concurrently:

- Test A calls `stats.clear()`.
- Test B is measuring a use case.
- Test A reads counters before B finishes.

Counts no longer belong to either test alone.

Options:

1. Run query-count suites sequentially.
2. Dedicate a separate application context/`SessionFactory` to measured test classes.
3. Use `datasource-proxy` with request/test-scoped listeners.
4. Seed and measure in an isolated test process.
5. Avoid resetting global counters while other traffic runs.

Do not sprinkle `@DirtiesContext` on every test solely to reset statistics if Spring context startup cost is prohibitive; design better instrumentation scoping.

## 25. Testing with Testcontainers and Production-Like Databases

H2 helps keep tests fast yet can diverge from production databases on:

- SQL dialects and syntax.
- Pagination/limit behavior.
- JDBC driver batching.
- Type mappings, UUID, JSON, timestamps.
- Query planner and index usage.
- Constraints/locking/isolation.
- Generated SQL and execution plans.

For query-count tests, H2 often suffices to expose basic N+1, yet performance-sensitive fetch plans deserve integration tests using Testcontainers or a production-compatible database engine/version.

### 25.1. Count Tests Do Not Replace Benchmarks

Testcontainers verifies behavior against a real DB, yet does not create production workloads/latency. Benchmarks require realistic cardinality/selectivity, concurrency, warm/cold caches, and matching network conditions.

### 25.2. Fixture Data Considerations

Use synthetic datasets with clear counts and relationships. Never copy production PII to test N+1. Synthetic data must be diverse enough to prevent L1/L2 reuse from hiding queries.

## 26. Integrating Query Budgets into CI

A practical strategy:

- Unit tests: mapper/domain logic, no SQL counting.
- Repository integration tests: verify query semantics, projections, and fetch plans.
- Service integration tests: measure query counts per use case.
- API integration tests: verify serialization with OSIV off.
- Performance tests: measure latency/rows/throughput on a production-like DB.
- CI: run query-count suites stably, sequentially or with isolated instrumentation.

### 26.1. Setting Budgets Near the Use Case

| Use case | Fixture | Illustrative budget |
|---|---|---|
| Order list DTO | 100 orders | Data + count query `<= 2` |
| Order detail | 1 order, 100 lines | `<= 3` SELECT |
| Order page with lines | 20 orders | Root page + headers + lines + count `<= 4` |
| Customer list | 100 customers | `<= 2` SELECT |
| Create order | 1 order, 5 lines | Separate SELECT budget; DML/batch matching 5 lines |
| Update order status | 1 order | `<= 3` SELECT, `<= 2` UPDATE |

Numbers are examples. Real budgets depend on fetch plans, count queries, filters, interceptors, and database dialects.

### 26.2. Failure Messages Must Be Helpful

When a test fails, print:

- Operation/query key.
- Expected upper bound.
- Actual SELECT/DML/statement count.
- Fixture cardinality.
- Hibernate version/test profile.
- Whether L2/query cache was enabled.

Never print raw bind values or entity data into test failure messages. If SQL text is needed, capture it only against synthetic fixtures.

### 26.3. Adding Fields to a DTO

A change like adding `customer.address.city` can cause a mapper to touch another lazy association. The endpoint's query-count test should re-run and catch the regression. Tie budget tests to use cases, not merely repository methods.

## 27. Investigation Workflow When a Query-Count Test Fails

1. Identify which operation exceeded the budget.
2. Inspect SELECT, INSERT, UPDATE, and DELETE counts separately.
3. Check whether the test had an outer transaction or warm cache.
4. Confirm the fixture had distinct associations and enough cardinality.
5. Enable SQL DEBUG on synthetic data inside an isolated test.
6. Group SQL by shape: root query, collection query, to-one query.
7. Find which mapper/getter/serializer triggers lazy loading.
8. Pick the right fetch plan: DTO projection, `JOIN FETCH`, `EntityGraph`, batching, or two-phase queries.
9. Re-run at small and large cardinalities.
10. Verify rows returned, ordering, counts, authorization, and response correctness.
11. Turn off verbose debug logging and keep the regression test.
12. If query count is low yet latency stays high, inspect execution plans, indexes, locks, and the connection pool.

### 27.1. Do Not Fix by Blindly Raising the Budget

If a test reports 51 statements, bumping the threshold from 5 to 60 just destroys the signal. Determine whether each extra query is intentional. If it is N+1, fix the fetch plan; if it is an intentional batched query, document the rationale and test complexity scaling.

### 27.2. Do Not Fix by Making Every Relationship EAGER

EAGER can convert N+1 into secondary selects or load excessive data. Query-count tests may still fail, or pass while blowing up result rows/memory. Design per use case rather than changing globals.

## 28. Example Helper Measuring Hibernate Statistics

A small test helper can be built:

```java
public final class HibernateQueryCounter {

    private final Statistics statistics;

    public HibernateQueryCounter(EntityManagerFactory emf) {
        this.statistics = emf
            .unwrap(SessionFactory.class)
            .getStatistics();
        this.statistics.setStatisticsEnabled(true);
    }

    public void reset() {
        statistics.clear();
    }

    public Snapshot snapshot() {
        return new Snapshot(
            statistics.getPrepareStatementCount(),
            statistics.getQueryExecutionCount(),
            statistics.getEntityLoadCount(),
            statistics.getEntityFetchCount(),
            statistics.getCollectionLoadCount(),
            statistics.getCollectionFetchCount()
        );
    }

    public record Snapshot(
        long preparedStatements,
        long queryExecutions,
        long entityLoads,
        long entityFetches,
        long collectionLoads,
        long collectionFetches
    ) {}
}
```

Usage:

```java
counter.reset();

OrderDetailDto dto = service.getDetail(orderId);

HibernateQueryCounter.Snapshot snapshot = counter.snapshot();

assertThat(snapshot.preparedStatements())
    .isLessThanOrEqualTo(3);
assertThat(snapshot.collectionFetches())
    .isLessThanOrEqualTo(1);
```

This helper is not thread-safe across concurrent tests because counters are global. Use in sequential suites or switch to JDBC-scoped instrumentation if parallel tests are needed.

## 29. Example Helper Measuring datasource-proxy Query Categories

Some versions of `datasource-proxy` support `QueryCountHolder`:

```java
QueryCountHolder.clear();

OrderDetailDto dto = service.getDetail(orderId);

QueryCount count = QueryCountHolder.getGrandTotal();

assertThat(count.getSelect()).isLessThanOrEqualTo(3);
assertThat(count.getInsert()).isZero();
assertThat(count.getUpdate()).isZero();
assertThat(count.getDelete()).isZero();
```

Assumptions in this snippet:

- Spring's DataSource is wrapped by `datasource-proxy`.
- A query count listener is registered.
- The test runs in the scope used by `QueryCountHolder`.
- No extra test-framework queries intrude into the same scope.
- API methods match the library version.

Never call `QueryCountHolder.clear()` in shared production traffic if it resets global/thread-local counters being read by another consumer.

### 29.1. Counting Query Categories Alone May Not Suffice

An operation can run 1 very heavy SELECT. Alongside counts, measure duration and rows if tooling supports it. Do not log parameter values solely to categorize queries.

## 30. Special Cases to Test Separately

### 30.1. Empty Results

With no Orders, mappers do not touch associations. Query counts are usually lower. Test empty results to confirm outputs and ensure no unnecessary secondary queries execute.

### 30.2. Nullable To-One

With `left join fetch`, an Order lacking a Customer must still appear if business rules allow it. Test null associations and response shapes.

### 30.3. Shared Targets

Multiple Orders sharing a Customer can lower SELECT counts due to L1 reuse. Test separately to understand typical workloads, yet do not rely solely on this fixture to catch worst-case N+1.

### 30.4. Large Collections

An Order with 10,000 lines may emit just 2 queries yet consume huge memory/time. Test pagination/chunking of child collections and response limits.

### 30.5. Lazy Basic Fields / Bytecode Enhancement

If using lazy basic attributes or bytecode enhancement, accessing a field can trigger a secondary select. Use-case query-count tests catch this form of extra fetching as well.

### 30.6. Inheritance and Secondary Tables

Entity inheritance, `@SecondaryTable`, formulas, or generated attributes can cause one entity load to emit multiple SQL statements. Budgets must reflect real mappings instead of assuming every entity equals one row/one SELECT.

### 30.7. Stored Procedures and Native Queries

A stored procedure can execute many database statements internally while a JDBC proxy observes only one CALL. Application-side query counts do not reflect internal DB statements; use DB-side telemetry when needed.

### 30.8. Cache Hits

A warm-cache run may emit zero SQL for cached entities/collections. Test cold-cache and warm-cache as two distinct scenarios without letting outcomes depend on test order.

## 31. Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Test always reports 0 statements | Statistics disabled or wrong `SessionFactory` unwrapped | Check `generate_statistics`, unwrap EMF properly |
| Query count includes seed INSERTs | Counters reset before seeding finished | Seed/commit first, reset afterward |
| Test fails to catch N+1 | Fixture shares a single target entity | Create distinct customers/products |
| Test passes first time, fails next | L2/query cache changes measurements | Separate cold/warm scenarios and evict/disable cache |
| Statistics polluted | Tests run in parallel or other requests execute | Run sequentially or use scoped JDBC listener |
| Missing trailing UPDATE at transaction end | Counters read before flush/commit | Measure after service proxy transaction or explicit flush |
| `@Transactional` test masks boundary | Service joins outer test transaction | Omit outer transaction or use `TestTransaction` |
| Low statement count yet slow query | Huge JOIN/result set | Measure rows, bytes, plans, and latency |
| Batch count differs from statement count | `executeBatch` vs. batch entries differ | Define separate metrics |
| Count query breaks budget | `Page` requires a count query | Budget data + count, consider `Slice` |
| JSON endpoint emits many queries | Serializer touches lazy entities | Complete DTO, OSIV off |
| Batch fetching still grows queries | Small batch size or different access pattern | Calculate batches and inspect SQL |
| DTO projection still emits 2 queries | Page count query | Adjust budget, use `Slice` when total is unneeded |
| H2 test passes yet PostgreSQL fails | Dialect/driver/pagination differences | Testcontainers with production-like DB |
| Query-count test passes yet data wrong | Fetch plan misses children or duplicates joins | Assert content, counts, ordering, and semantics |
| Test depends on execution order | Shared cache/global Statistics | Isolated resets or dedicated contexts |
| SQL DEBUG slows tests down | Logging IO/formatting overhead | Disable SQL logs in normal suites |
| Enabling bind TRACE to find N+1 | Confusing query shape with parameter values | Use SQL DEBUG/statistics; synthetic data if truly needed |
| Raising threshold to make test pass | Masking regressions instead of fixing | Investigate slope/query pattern |
| `clear()` does not reset query cache | Hibernate Statistics vs. cache regions | Reset/evict right cache type, or disable in tests |

## 32. Hands-On Exercises

**Exercise 1 — Measure baseline.** Enable Hibernate Statistics, seed 10 Orders, and record `prepareStatementCount`, `queryExecutionCount`, `entityLoadCount`.

**Exercise 2 — Trigger to-one N+1.** Give each Order a distinct Customer; map `Customer.name` after loading Orders. Compare counts for 1, 10, and 100 Orders.

**Exercise 3 — Fix with JOIN FETCH.** Add fetch join Customer, re-run the same fixture, and confirm query count does not grow linearly.

**Exercise 4 — Trigger collection N+1.** Iterate `order.getLines()` for each Order. Observe collection fetches and statements.

**Exercise 5 — Batch fetching.** Set batch size 16, measure 100 owners. Explain query count scaling by batches rather than per owner.

**Exercise 6 — Nested associations.** Create Order → Lines → Product with distinct Products per line. Measure each fetch level.

**Exercise 7 — DTO projection.** Create `Page<OrderSummaryDto>` with customer name and line count; test query budget and total count.

**Exercise 8 — Collection pagination.** Enable `fail_on_pagination_over_collection_fetch`, write a page query with fetch join lines and confirm it fails; fix with page IDs.

**Exercise 9 — Two-phase loading.** Load IDs, headers, and children; test page order, complete children, and statement counts.

**Exercise 10 — L1 cache.** Load Customer in the same EntityManager before measuring. Observe why N+1 can be masked.

**Exercise 11 — L2 cache.** Enable cache, run twice. Separate cold-cache and warm-cache tests.

**Exercise 12 — OSIV.** Disable `spring.jpa.open-in-view`, call an endpoint returning DTOs. Confirm the serializer emits no SQL past the service boundary.

**Exercise 13 — Write operation.** Create an Order with 10 lines; measure SELECTs separately from INSERTs/batch entries.

**Exercise 14 — JDBC proxy.** Wrap DataSource with `datasource-proxy`, count SELECT/INSERT/UPDATE/DELETE for a test operation.

**Exercise 15 — Parallel tests.** Run two tests concurrently resetting Statistics to observe contamination; then serialize the suite or use scoped listeners.

**Exercise 16 — Testcontainers.** Run query-count tests against a database engine/version matching production and compare against H2.

**Exercise 17 — Regression.** Add `customer.address.city` to the DTO, confirm the query-budget test catches the new fetch if the mapper causes N+1.

**Exercise 18 — Query budget.** Document budgets for list, detail, create, update, and delete; state the metric and rationale for each threshold.

## 33. Self-Check Questions

**1. Why does asserting DTO count fail to detect N+1?**

Because the output can be accurate even while Hibernate fires numerous secondary queries as the mapper touches lazy associations.

**2. Is `getPrepareStatementCount()` equal to network round trips?**

Not necessarily; it is Hibernate's prepared statement counter, distinct from JDBC executions and batch calls.

**3. Why seed data before resetting Statistics?**

So fixture INSERTs/SELECTs are not counted against the measured operation.

**4. Why should fixtures create distinct Customers/Products?**

So the L1 cache does not reuse the same entity and mask per-parent lazy loads.

**5. Why should test methods omit outer `@Transactional` when measuring service transaction commits?**

The service can join the test transaction, causing actual commit/flush to occur after the method returns.

**6. Are Hibernate Statistics request-scoped?**

Not by default; counters are normally `SessionFactory`-wide and can be skewed by concurrent activity.

**7. When should `datasource-proxy` be used?**

When better observation of JDBC executions, DML/SELECT categorization, or per-thread/request attribution is needed.

**8. Does batch fetching always keep query counts constant?**

No; counts can grow with batch count, yet avoid growing by one query per entity.

**9. Can a JOIN FETCH still be slow with just one statement?**

Yes; joining multiple collections can produce a Cartesian product and return thousands of duplicate rows.

**10. Why must query-count tests assert DTO contents?**

To prevent a fast fetch plan that omits fields, drops child rows, or breaks ordering.

**11. Why disable OSIV in certain integration tests?**

To catch mappers/serializers depending on lazy access outside the service transaction.

**12. Should bind TRACE be enabled to detect N+1?**

Usually no; SQL shapes and query counters suffice to expose query counts. Bind TRACE is only for synthetic data when investigating parameter binding.

**13. Do query-count tests replace performance benchmarks?**

No; benchmarks also measure latency, throughput, rows, memory, locks, and database plans.

**14. Why can a DTO `Page` emit two SELECTs without N+1?**

Spring Data may execute both a data query and a count query to calculate total elements.

**15. Why is `Statistics.clear()` dangerous in parallel tests?**

It resets `SessionFactory`-wide shared counters, skewing sibling test measurements.

## 34. Key Takeaways

- **Test N+1 per use case** using query budgets, not merely output assertions.
- Distinguish Hibernate query executions, prepared statements, JDBC executions, batch executions, and rows returned.
- Hibernate Statistics offers a quick way to measure ORM counters; `datasource-proxy`/JDBC instrumentation helps count executions and classify SQL.
- Seed and commit fixtures first, reset counters afterward, call services through Spring proxies, and capture counters at the right boundary.
- Build 1/10/100-record fixtures with distinct association targets to expose lazy N+1; test shared targets and caches separately.
- Test to-one, to-many, nested associations, pagination, DTO projections, and serialization.
- Batch fetching scales query counts by batches; assert complexity rather than forcing every test to a single magic number.
- Collection fetch joins reduce statement counts yet risk Cartesian products or in-memory pagination; verify row counts and correctness too.
- Never let L1/L2/query caches, outer test transactions, or parallel tests hide or pollute results.
- For write operations, measure SELECTs separately from INSERT/UPDATE/DELETE and batch entries; flush/commit may emit trailing SQL.
- Use reasoned upper bounds and growth assertions, while always verifying data, ordering, authorization, and count queries.
- Query-count tests serve as regression guards; performance tests and database execution plans remain necessary for critical use cases.

### References

- [Hibernate ORM 6.6 User Guide — Statistics](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#statistics)
- [Hibernate ORM 6.6 JavaDoc — Statistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html)
- [Hibernate ORM 6.6 JavaDoc — SessionFactory](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/SessionFactory.html)
- [Hibernate ORM 6.6 User Guide — Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM 6.6 User Guide — Batch fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching-batch)
- [Spring Boot Reference — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Data JPA Reference — Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [datasource-proxy documentation](https://github.com/jdbc-observations/datasource-proxy)
- [Testcontainers for Java](https://java.testcontainers.org/)
