# Testing N+1 Queries and Fetch Plan SQL Counts in JPA

A JPA query can return the right results and pass business tests while the application issues hundreds or thousands of SQL statements to serve a single page of data. This is the classic **N+1 query problem**: one SQL query loads a list of root entities, followed by N SQL statements or multiple groups of extra queries when the application accesses unloaded associations.

Example:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o ORDER BY o.id",
        PurchaseOrder.class)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getName()
    );
}
~~~

With `PurchaseOrder.customer` mapped as `@ManyToOne(fetch = LAZY)` and each order pointing to a distinct Customer, this can emit:

~~~sql
SELECT * FROM purchase_orders ORDER BY id; -- 1
SELECT * FROM customers WHERE id = ?;      -- 2
SELECT * FROM customers WHERE id = ?;      -- 3
SELECT * FROM customers WHERE id = ?;      -- 4
SELECT * FROM customers WHERE id = ?;      -- ...
~~~

A page of 50 orders may require 51 SELECTs to obtain customer names. Yet the exact count **does not always equal N+1**: the first-level cache, second-level cache, number of distinct Customer identities, batch fetching, fetch graphs, and provider version all affect the total.

**The goal of this lesson** is to build **integration tests that measure real SQL**, reproduce N+1 in a controlled setup, enforce an **SQL budget** per use case, compare fetch plans such as JOIN FETCH / EntityGraph / DTO / batch fetching, and test subtle pitfalls: lazy initialization, caches hiding bugs, pagination, cartesian multiplication, count queries, flushes, transaction boundaries, and the differences between statement counts, JDBC batches, and SQL row counts.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how N+1 arises on to-one and to-many associations.
2. Distinguish the primary SQL query, secondary selects, lazy loading, and N+1.
3. Design test fixtures so the bug is exposed rather than masked by L1/L2 caches.
4. Count SQL via Hibernate Statistics, SQL interception, or JDBC DataSource instrumentation.
5. Distinguish prepared statement count, executed SQL, query execution count, entity load count, and JDBC batch count.
6. Write JUnit integration tests asserting a use case's query budget.
7. Test the impact of `JOIN FETCH`, `EntityGraph`, `DTO projection`, batch fetching, and subselect loading.
8. Avoid equating “fewer SQL statements” with “faster” when result sets and object graphs balloon.
9. Test pagination with to-many fetch joins, count queries, and two-step ID fetching.
10. Organize regression tests, metrics, and performance baselines for fetch plans.

## 2. What Is N+1?

When loading a list of root entities:

~~~text
SELECT Orders                       1 query
    |
    +-- Load Customer of Order 1    1 query
    +-- Load Customer of Order 2    1 query
    +-- Load Customer of Order 3    1 query
    ...
    +-- Load Customer of Order N    1 query
                                   --------
                           Total ~ N + 1
~~~

N+1 is not a JPQL syntax error. It occurs when the **fetch plan** fails to match the application's **data access pattern**.

For example, a screen displaying only order codes and totals might not need to fetch Customer. Yet a screen displaying Customer names beside each order dereferences the association, triggering secondary loads if the fetch plan is inadequate.

### Two Independent Steps

- The query loading Orders may be fast.
- Code mapping Orders into response DTOs may fire dozens of extra queries.

If you measure only the time and SQL of `getResultList()` while skipping mapping/serialization, tests can miss N+1 completely.

## 3. N+1 on To-One Associations

Example mapping:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

Statement:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class)
    .getResultList();
~~~

may load only Orders. When calling:

~~~java
for (PurchaseOrder o : orders) {
    String customerName =
        o.getCustomer().getName();
}
~~~

the provider must resolve the Customer name. If that Customer is not yet in the persistence context or cache and no fetching optimization applies, separate SELECTs appear.

### Why Call `getName()` Instead of Only `getId()`?

A lazy proxy may already hold the ID without initializing the entire entity. `o.getCustomer().getId()` **might emit no SQL**, so tests calling only the ID are not guaranteed to trigger lazy initialization.

Access a non-identifier attribute—or traverse an actual collection—matching the real use case.

## 4. N+1 on To-Many Associations

Mapping:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
~~~

Query:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class)
    .getResultList();
~~~

Followed by:

~~~java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        consume(line);
    }
}
~~~

The provider may execute one SELECT for Orders and one SELECT per Order for its collection:

~~~sql
SELECT ... FROM purchase_orders;
SELECT ... FROM order_lines WHERE order_id = ?;
SELECT ... FROM order_lines WHERE order_id = ?;
...
~~~

### Why Not Just Test `lines.size()`?

Some provider-specific extra-lazy optimizations may issue `COUNT(*)` instead of initializing the whole collection. When the real use case needs the lines and their fields, tests should **iterate elements or read fields** just like production code.

## 5. N+1 Does Not Literally Mean Exactly N Secondary SELECTs

Suppose 20 Orders all belong to the same Customer:

~~~text
20 Order rows
1 distinct Customer identity
~~~

Within one persistence context, the provider can load that Customer once and reuse the managed instance. Total queries may be closer to 2, not 21.

Other factors:

- Hibernate batch fetching.
- Second-level cache.
- EntityGraph or JOIN FETCH.
- Subselect collection fetching.
- Default to-one EAGER or provider fetch strategies.
- Some associations already managed earlier.

**A valuable test controls these factors** and states expectations explicitly: “one SELECT” or “does not grow linearly with N.”

## 6. Why Unit Tests With Mockito Are Insufficient

Example:

~~~java
when(repository.findAll()).thenReturn(
    List.of(order1, order2)
);
~~~

Entity mocks or hand-built Java objects bypass the ORM:

- No real proxies.
- No JDBC statements.
- No persistence context lifecycle.
- No lazy initialization.
- No generated SQL.

Mockito unit tests are good for business logic, but cannot prove whether a query plan suffers from N+1.

### Integration Tests Are Required

An N+1 regression test needs:

1. A real JPA provider.
2. Real entity mappings.
3. A real database / test datasource.
4. Data fixtures.
5. Appropriate transaction boundaries.
6. SQL measurement.
7. An access pattern that genuinely triggers associations.

## 7. Tests Must Measure the Entire Use Case, Not Just the Repository Query

Common pattern:

~~~java
public List<OrderRow> listOrders() {
    List<PurchaseOrder> orders =
        repository.findRecentOrders();

    return orders.stream()
        .map(o -> new OrderRow(
            o.getId(),
            o.getCustomer().getName(),
            o.getTotalAmount()
        ))
        .toList();
}
~~~

If the SQL counter only wraps `repository.findRecentOrders()`, the `getCustomer().getName()` step goes unmeasured. Tests should measure the **entire service invocation**, including DTO mapping.

### Instrumentation Flow

~~~text
SQL recorder START
    |
    +-- repository query
    |
    +-- association dereference
    |
    +-- DTO mapping
    |
SQL recorder STOP
    |
assert SQL budget
~~~

Exclude schema setup, fixture inserts, cleanup, or transaction commit if the SQL budget targets the read path; if measuring the whole transaction, declare that contract clearly.

## 8. Data Model Used in Examples

Suppose the system has:

~~~text
Customer
  id, name

PurchaseOrder
  id, code, totalAmount
  customer_id (FK -> Customer)

OrderLine
  id, order_id, productCode, quantity
~~~

Model:

~~~text
Customer 1  <----  N PurchaseOrder
                          |
                          | 1:N
                          v
                       OrderLine
~~~

Examples name the entity `PurchaseOrder` rather than `Order` to avoid confusion with `ORDER BY` in code and queries.

## 9. `Customer` Entity

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

To observe to-one N+1, order fixtures should reference **multiple distinct Customer identities**, not a single Customer.

## 10. `PurchaseOrder` Entity

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY,
        cascade = CascadeType.ALL,
        orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            String code,
            Customer customer,
            BigDecimal totalAmount) {
        this.code = code;
        this.customer = customer;
        this.totalAmount = totalAmount;
    }

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
~~~

Here `addLine()` keeps both sides of the association synchronized in Java; `OrderLine.order` is the owning side via `@ManyToOne`.

## 11. `OrderLine` Entity

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(String productCode, int quantity) {
        this.productCode = productCode;
        this.quantity = quantity;
    }

    public void setOrder(PurchaseOrder order) {
        this.order = order;
    }

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

Example entities use `SEQUENCE` for clean fixture setup; ID allocation can generate sequence-related SQL. **Do not count fixture creation or ID generation SQL against the read-path budget.**

## 12. Test Datasets Must Deliberately Expose N+1

Create at least:

~~~text
Customer A -> Order A -> 2 Lines
Customer B -> Order B -> 2 Lines
Customer C -> Order C -> 2 Lines
Customer D -> Order D -> 2 Lines
~~~

Distinct Customers and Orders with their own Lines.

In fixture setup:

~~~java
for (int i = 0; i < 4; i++) {
    Customer customer =
        new Customer("Customer-" + i);
    em.persist(customer);

    PurchaseOrder order = new PurchaseOrder(
        "ORDER-" + i,
        customer,
        new BigDecimal("100.00")
    );

    order.addLine(new OrderLine("SKU-A", 1));
    order.addLine(new OrderLine("SKU-B", 2));

    em.persist(order);
}
~~~

### Why Flush and Clear?

If you query in the same `EntityManager` right after persisting fixtures, entities remain managed and relationships may already be initialized from Java constructors. The test might emit zero secondary SELECTs.

**Proper flow:**

~~~text
Create fixture
    |
    v
Flush and commit
    |
    v
Fresh EntityManager / clear context
    |
    v
Reset SQL counters
    |
    v
Run measured query + access associations
~~~

For stable SQL count tests, it is best to separate the fixture transaction from the measured transaction and open a fresh EntityManager/persistence context.

## 13. Architecture of an N+1 Measurement Test

~~~text
Arrange:
  - Create dataset, commit
  - Ensure first-level cache is empty
  - Disable or isolate second-level cache
  - Reset counters

Act:
  - Run query under test
  - Access fields required by API
  - Force lazy associations to initialize

Assert:
  - Business results are correct
  - SQL SELECT/statement count is within budget
  - No unexpected extra loads

Cleanup:
  - Finish transaction
  - Close EntityManager
  - Reset capture / clean fixtures
~~~

Never assert SQL counts while forgetting to verify data correctness: a method can achieve “1 SQL” simply by omitting Customer access or returning missing OrderLines.

## 14. Instrumentation: Different Counts Measure Different Things

| Metric | What It Measures | Limitations |
| --- | --- | --- |
| Hibernate `getPrepareStatementCount()` | Number of JDBC prepared statements prepared by the provider | Not row counts or round trips; global statistics |
| Hibernate `getEntityLoadCount()` | Entity loads per statistics semantics | Not equal to SQL statement count |
| Hibernate `getQueryExecutionCount()` | Executions of Hibernate-tracked queries | Does not cover all secondary SQL |
| Hibernate `getCollectionFetchCount()` | Collection fetch activity | Provider-specific, not total SQL |
| `StatementInspector` | SQL strings prepared by Hibernate | Does not necessarily match physical DB executions or batches |
| DataSource/JDBC proxy | Calls to JDBC connection/statement/execute | Must filter fixture/metadata/setup statements |
| DB query log / tracing | Statements actually received by the DB | May aggregate multiple requests/sessions |
| SQL row count | Number of rows read/returned | Not equal to SQL statement count |
| JDBC batch count | Batch executions | One batch can carry multiple DML statements |

**Name metrics accurately.** “`QueryExecutionCount == 1`” does not imply only 1 JDBC SELECT occurred if lazy loads fired.

## 15. Hibernate Statistics: How to Enable

Hibernate ORM configuration:

~~~properties
hibernate.generate_statistics=true
~~~

In a Spring Boot integration test, pass the Hibernate property via:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

This is **Hibernate-specific instrumentation**, not a standard JPA API.

Retrieving statistics:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();
~~~

Key methods:

~~~java
long prepared = statistics.getPrepareStatementCount();
long loaded = statistics.getEntityLoadCount();
long fetched = statistics.getEntityFetchCount();
long collections =
    statistics.getCollectionFetchCount();
~~~

Exact semantics may vary by Hibernate version and mapping; select counters appropriate for the target rather than treating them as a SQL parser.

## 16. Hibernate Statistics: Measure Deltas, Not Historical Totals

Example:

~~~java
long before =
    statistics.getPrepareStatementCount();

List<PurchaseOrder> orders = queryOrders();
for (PurchaseOrder o : orders) {
    consume(o.getCustomer().getName());
}

long after =
    statistics.getPrepareStatementCount();

long preparedStatements = after - before;
~~~

When no unrelated SQL runs concurrently on the same `SessionFactory`, the delta cleanly exposes N+1.

### The Global Counter Problem

Hibernate Statistics are typically scoped to the **SessionFactory**, meaning multiple threads/requests increment the same counters.

In parallel tests:

~~~text
Test A reads before=100
Test B executes 30 statements
Test A executes 5 statements
Test A reads after=135
~~~

Test A thinks it ran 35 statements. Therefore, SQL budget tests relying on global statistics must **run isolated**, or use per-connection / per-thread / per-request instrumentation.

### Do Not Reset Global Statistics Recklessly

`statistics.clear()` works in an isolated test, yet corrupts counts if another test sharing the `SessionFactory` is running concurrently. In parallel suites, use resource locking/isolation or per-connection SQL capture.

## 17. Testing To-One N+1 With Hibernate Statistics

JUnit 5 integration test example (with fixtures committed, Hibernate statistics enabled, and L2 cache not masking results):

~~~java
@Test
void lazyCustomerAccessMayCauseNPlusOne() {
    EntityManager em = emf.createEntityManager();
    try {
        SessionFactory sf =
            emf.unwrap(SessionFactory.class);
        Statistics statistics = sf.getStatistics();

        long before =
            statistics.getPrepareStatementCount();

        List<PurchaseOrder> orders = em.createQuery(
                "SELECT o FROM PurchaseOrder o " +
                "ORDER BY o.id",
                PurchaseOrder.class)
            .getResultList();

        List<String> names = new ArrayList<>();
        for (PurchaseOrder order : orders) {
            names.add(
                order.getCustomer().getName()
            );
        }

        long statements =
            statistics.getPrepareStatementCount() -
            before;

        assertEquals(4, orders.size());
        assertEquals(4, names.size());
        assertEquals(5L, statements);
    } finally {
        em.close();
    }
}
~~~

The number **5** reflects **expectations for this fixture and experiment config**: 1 Orders SELECT + 4 Customer SELECTs. It is not a universal JPA guarantee across every DB/provider/cache setup.

### Transaction Note

This snippet observes lazy loads inside an open `EntityManager`. In Spring/JTA production code, services should declare a read-only transaction when consistency is required and ensure all DTO mapping stays inside the transaction boundary.

### This Is a Reproduction Test, Not a Permanent Pass-Forever Regression Test

This test proves the naive read path triggers N+1 in a specific environment. Once fixed, you can keep it as a demonstration test; the more important regression test is verifying the **optimized fetch plan** stays within budget.

## 18. Regression Test Using JOIN FETCH for To-One

When the use case needs Order and Customer name, you can write:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "JOIN FETCH o.customer " +
        "ORDER BY o.id",
        PurchaseOrder.class)
    .getResultList();
~~~

When accessed:

~~~java
for (PurchaseOrder o : orders) {
    consume(o.getCustomer().getName());
}
~~~

Customer is already loaded by the fetch plan, so no secondary Customer SELECT is needed for this mapping and query.

### SQL Budget Test

~~~java
@Test
void fetchJoinCustomerUsesOneSelect() {
    EntityManager em = emf.createEntityManager();
    try {
        Statistics stats =
            emf.unwrap(SessionFactory.class)
                .getStatistics();

        long before =
            stats.getPrepareStatementCount();

        List<PurchaseOrder> orders = em.createQuery(
                "SELECT o FROM PurchaseOrder o " +
                "JOIN FETCH o.customer ORDER BY o.id",
                PurchaseOrder.class)
            .getResultList();

        List<String> names = orders.stream()
            .map(o -> o.getCustomer().getName())
            .toList();

        long sqlCount =
            stats.getPrepareStatementCount() - before;

        assertEquals(4, names.size());
        assertEquals(1L, sqlCount);
    } finally {
        em.close();
    }
}
~~~

**Expecting one prepared statement** is reasonable for a simple fixture, single query, and no extra SQL. If the provider/DB emits additional statements outside the read plan, inspect SQL capture to classify them rather than deleting the assertion.

## 19. `JOIN FETCH` Differs From Regular `JOIN`

Two queries:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.name LIKE :prefix
~~~

and:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.code LIKE :prefix
~~~

do not serve the same purpose.

Regular `JOIN` is typically used for filtering/query conditions across a relationship; it **does not necessarily instruct the provider to materialize the association as initialized state**.

`JOIN FETCH` instructs the provider to load the association as part of the fetch plan.

### In Tests

Do not just assert the JPQL contains `JOIN`. Always access `o.getCustomer().getName()` after querying and measure whether secondary SELECTs fire.

## 20. When `LEFT JOIN FETCH` Is Necessary

If `PurchaseOrder.customer` is optional:

~~~jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.customer
ORDER BY o.id
~~~

`LEFT JOIN FETCH` preserves Orders without a Customer. `INNER JOIN FETCH` drops Orders that do not match the relationship.

### Correctness Before SQL Count

A test achieving “1 SELECT” while silently dropping Orders with null optional associations is **functionally broken**. Assert root counts/identities and nullability behavior, not merely query counts.

In the earlier entity model, `customer` has `optional=false`, so INNER JOIN fits. In another domain permitting nulls, use LEFT JOIN and test with null fixtures.

## 21. EntityGraph as a Way to Configure Fetch Plans

JPA supports entity graphs:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o ORDER BY o.id",
        PurchaseOrder.class)
    .setHint(
        "jakarta.persistence.fetchgraph",
        graph
    )
    .getResultList();
~~~

### Does EntityGraph Always Generate One SQL JOIN?

Do not assume so across all providers, queries, and databases. An EntityGraph declares **which attributes must be fetched**, while the provider decides how to execute it—using a JOIN or secondary selects depending on strategy.

### What Should Tests Assert?

- Needed associations are usable inside the open context without exceeding the N+1 SQL budget.
- Returned data is complete and accurate.
- SQL budget satisfies SLA targets.

Asserting “exactly one SQL JOIN syntax” is not a portable EntityGraph contract.

## 22. Comparing `fetchgraph` and `loadgraph`

JPA defines:

~~~text
jakarta.persistence.fetchgraph
jakarta.persistence.loadgraph
~~~

Intended semantics:

- `fetchgraph`: specified attributes follow graph fetch semantics; attributes omitted from the graph are treated as lazy per spec/provider constraints.
- `loadgraph`: attributes in the graph are fetched, while omitted attributes keep their mapping defaults.

### Measure When Other EAGER Relationships Exist

If Order has Customer, SalesRep, and ShippingAddress with varied mappings, an unchecked EntityGraph can still pull extra associations or emit secondary selects.

In tests, inspect **all SQL generated by the use case**, not only the single association currently being tuned.

## 23. Default JPA `EAGER` Does Not Guarantee No N+1

A mapping:

~~~java
@ManyToOne
private Customer customer;
~~~

defaults to **EAGER**. Yet “EAGER” specifies *when* data must be ready—it **does not mandate a single SQL JOIN**.

For a JPQL query selecting Orders, a provider may issue secondary selects to satisfy EAGER mappings, producing multiple SQL statements.

### Tests Should Observe Actual Behavior

Do not infer:

~~~text
EAGER => 1 SQL
LAZY  => N+1
~~~

That assumption is false. `LAZY` + use-case-specific `JOIN FETCH` can be highly efficient, whereas multiple `EAGER` mappings can inflate SQL counts or object graphs.

## 24. Reproducing To-Many N+1

With two Lines per Order:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o ORDER BY o.id",
        PurchaseOrder.class)
    .getResultList();

List<String> productCodes = new ArrayList<>();
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        productCodes.add(line.getProductCode());
    }
}
~~~

In a 4-Order fixture with LAZY collections and no batch fetching, intuitive expectation is:

~~~text
SELECT Orders              1
SELECT Lines of Order A    1
SELECT Lines of Order B    1
SELECT Lines of Order C    1
SELECT Lines of Order D    1
----------------------------
Total                      5
~~~

### Count and Data Verification Test

~~~java
@Test
void lazyLinesCanTriggerNPlusOne() {
    EntityManager em = emf.createEntityManager();
    try {
        Statistics stats =
            emf.unwrap(SessionFactory.class)
                .getStatistics();

        long before =
            stats.getPrepareStatementCount();

        List<PurchaseOrder> orders = em.createQuery(
                "SELECT o FROM PurchaseOrder o " +
                "ORDER BY o.id",
                PurchaseOrder.class)
            .getResultList();

        int lineCount = 0;
        for (PurchaseOrder o : orders) {
            for (OrderLine line : o.getLines()) {
                assertNotNull(line.getProductCode());
                lineCount++;
            }
        }

        long count =
            stats.getPrepareStatementCount() - before;

        assertEquals(8, lineCount);
        assertEquals(5L, count);
    } finally {
        em.close();
    }
}
~~~

Like the to-one example, this is a fixture-specific baseline, not a portable guarantee. Batching, SUBSELECT, L2 cache, or provider optimizations can reduce the statement count.

## 25. To-Many `JOIN FETCH`: Fewer SELECTs, Different Costs

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT DISTINCT o FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "ORDER BY o.id",
        PurchaseOrder.class)
    .getResultList();
~~~

In a fixture of 4 Orders and 8 Lines:

~~~text
SQL statements: likely 1
SQL rows:       likely 8 or more depending on JOIN
Managed:        4 Orders + 8 Lines
~~~

If one Order has 10,000 Lines, a single SQL JOIN FETCH returns 10,000 rows for that single Order.

### Why Assert Root Order Count?

A to-many join multiplies physical rows; depending on provider and version, duplicate root handling varies. `DISTINCT` is commonly written to express unique roots; verify actual SQL/provider effects in tests.

### SQL Count Alone Is Not Enough

A 1-SQL test can stay within query budget while transferring millions of rows over the network and causing JVM OOM. Measure **statement count, returned rows, peak heap, and latency** together in performance tests.

## 26. Do Not Unconditionally Fetch-Join Multiple To-Many Collections

Suppose:

~~~text
Order
   10 Lines
   20 Events
~~~

A single JOIN FETCH on both Lines and Events can produce:

~~~text
10 × 20 = 200 SQL rows for a single Order
~~~

This is cartesian multiplication over collections. Some Hibernate mappings with multiple bags will even reject concurrent fetch joins with an exception.

### Alternative Plans

- Fetch to-one associations with the root query.
- Fetch one to-many collection when truly required and results are bounded.
- Use secondary batched collection queries.
- Use DTO projections/aggregations.
- Run two or more narrowly scoped queries.

**The goal is not cramming all data into one SELECT**; the goal is meeting overall latency, memory, and SQL budgets while preserving correctness.

## 27. Query Count Must Be Paired With Row Count

Two plans:

~~~text
Plan A:
  6 SQL statements
  6 × 50 rows
  bounded DTOs

Plan B:
  1 SQL JOIN
  100,000 rows
  huge managed graph
~~~

You cannot claim Plan B is always better merely because `1 < 6`.

Metrics to track:

- Number of statements.
- Total result rows transferred.
- Selected columns/bytes.
- Time spent in JDBC/materialization.
- Heap retained by the persistence context.
- Database locks, sorts, and temporary memory.

Use SQL budget as a **regression guardrail**, alongside dedicated performance benchmarks for large workloads.

## 28. Batch Fetching for To-One / To-Many

Hibernate provides provider-specific batch fetching, for example:

~~~java
@BatchSize(size = 16)
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

or collections depending on mapping/provider:

~~~java
@BatchSize(size = 16)
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
~~~

When accessing a lazy association, the provider can batch IDs of multiple uninitialized proxies or collections into an `IN (...)` SELECT or equivalent mechanism.

### Model

~~~text
Without batching:
  1 + N selects

With batch size B:
  root SELECT + a smaller number of batched SELECTs
  SELECT count usually drops significantly
~~~

Do not assert strictly `1 + ceil(N/B)` across every scenario because L1/L2 caches, collection groups, fetch strategies, and provider internals vary.

## 29. Testing Batch Fetching

A regression test can:

1. Seed a fixture of `N=40` Orders across 40 Customers.
2. Enable batch fetching via provider configuration.
3. Clear context and reset counters in an isolated test.
4. Load Orders via one root query.
5. Access Customer names for all Orders.
6. Assert SQL count stays below a threshold measured on the actual stack.

### Assertion Example

~~~java
assertTrue(
    statements <= 6,
    "Expected bounded batched fetching"
);
~~~

The value `6` **is illustrative only**. Pick thresholds after measuring on your actual provider, driver, and mapping rather than copying blindly across environments.

### Why `N=4` May Be Insufficient

With batch size 16 and `N=4`, one batch already covers everything. With `N=40`, the contrast between N+1 and batched fetching becomes unmistakable.

## 30. Hibernate Subselect Fetching

For collections, Hibernate supports subselect fetching via mapping or config:

~~~text
SELECT orders WHERE ...
  |
  v
When accessing a collection:
  SELECT lines WHERE order_id IN (
    SELECT id FROM ... original order query ...
  )
~~~

Exact generated SQL depends on provider, version, and database.

### Not Portable Standard JPA

Subselect fetching is a provider-specific optimization. It can load collections for many Orders at once to reduce secondary SQL, yet may fetch more rows than a single request actually needs.

### How to Test

Measure both SQL count and rows/heap, rather than only asserting N+1 disappeared.

## 31. DTO Projections: Skip the Entity Graph for List Views

If a screen only needs Order code, Customer name, and total:

~~~java
public record OrderRow(
    Long id,
    String code,
    String customerName,
    BigDecimal totalAmount
) {}
~~~

JPQL:

~~~java
List<OrderRow> rows = em.createQuery(
        "SELECT NEW com.example.dto.OrderRow(" +
        "o.id, o.code, c.name, o.totalAmount) " +
        "FROM PurchaseOrder o " +
        "JOIN o.customer c " +
        "ORDER BY o.id",
        OrderRow.class)
    .getResultList();
~~~

This is a single projection SELECT returning DTOs, avoiding managed Customer entities just to read names.

### Regression Test

Measure statements for the whole query and assert DTO fields are populated accurately. There is no need to verify initialized Customer state since no entity graph is needed.

### Data Security

DTOs also limit exposed fields; nevertheless, queries must still include production tenant/authorization predicates.

## 32. Testing DTO Projection SQL Budget

~~~java
@Test
void orderSummaryProjectionUsesBoundedSql() {
    EntityManager em = emf.createEntityManager();
    try {
        Statistics stats =
            emf.unwrap(SessionFactory.class)
                .getStatistics();

        long before =
            stats.getPrepareStatementCount();

        List<OrderRow> rows = em.createQuery(
                "SELECT NEW com.example.dto.OrderRow(" +
                "o.id, o.code, c.name, o.totalAmount) " +
                "FROM PurchaseOrder o " +
                "JOIN o.customer c ORDER BY o.id",
                OrderRow.class)
            .getResultList();

        long count =
            stats.getPrepareStatementCount() - before;

        assertEquals(4, rows.size());
        assertEquals(1L, count);
        assertTrue(
            rows.stream()
                .allMatch(row -> row.customerName() != null)
        );
    } finally {
        em.close();
    }
}
~~~

Expecting 1 prepared statement fits this simple fixture and query. When projections add calculations, joins, or extra server-generated SQL, inspect SQL logs and refine **query design** instead of blindly raising the budget.

## 33. Lazy Access After the EntityManager Closes

Example:

~~~java
List<PurchaseOrder> orders;
EntityManager em = emf.createEntityManager();
try {
    orders = em.createQuery(
            "SELECT o FROM PurchaseOrder o",
            PurchaseOrder.class)
        .getResultList();
} finally {
    em.close();
}

for (PurchaseOrder order : orders) {
    consume(order.getCustomer().getName());
}
~~~

If Customer was not initialized, Hibernate can throw `LazyInitializationException` or a provider-specific error.

### N+1 and `LazyInitializationException` Are Two Separate Symptoms

- Context still open → lazy loads execute and can cause N+1.
- Context closed → lazy loads cannot run on some providers → exception.

Do not “fix” `LazyInitializationException` by leaving the EntityManager open across every layer and serialization without measuring SQL counts—that converts the crash into a hidden N+1.

## 34. Open EntityManager in View Can Hide N+1

In some Spring web applications, Open EntityManager in View (OSIV) keeps the persistence context alive through controller and JSON serialization.

~~~text
Service queries Orders
        |
        v
Service transaction ends
        |
        v
Controller serializes Orders
        |
        v
Lazy Customer loads -> many SELECTs
~~~

If tests only run the service method and then stop the SQL counter, they miss SQL emitted during Jackson getter traversal in the view phase.

### Better Approach

Return DTOs constructed inside the transactional service and measure the mapping too. For endpoints intentionally serializing lazy graphs, write HTTP integration tests measuring SQL across the full request and verifying response payloads.

## 35. Flush SQL Is Not N+1

A test:

~~~java
em.persist(new Customer("New"));

List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class)
    .getResultList();
~~~

In `FlushModeType.AUTO`, the provider may flush before the query if required; other fixture or transaction operations can also emit INSERT, UPDATE, or sequence statements.

### Consequence for Assertions

If the SQL counter captures every statement since fixture creation, `1+N` expectations get skewed by INSERTs, sequence SELECTs, UPDATEs, and DDL.

**Set an exact measurement window**:

~~~text
fixture setup -> flush/commit
new context -> start SQL recorder
root SELECT + association access
stop recorder -> assert SELECT count
~~~

When testing full write use cases, budget INSERT/UPDATE work separately rather than calling it an N+1 SELECT problem.

## 36. Do Not Confuse Query Execution Count With Statement Count

Example:

~~~java
List<PurchaseOrder> orders =
    em.createQuery("SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class)
      .getResultList();

for (PurchaseOrder o : orders) {
    consume(o.getCustomer().getName());
}
~~~

Hibernate may record 1 HQL/JPQL query execution while secondary SELECTs initializing proxies still prepare and run separate JDBC statements.

### Use the Right Counter

For “how many SQL statements were prepared/executed?”, `getPrepareStatementCount()` or JDBC interception relates far more directly than `getQueryExecutionCount()`.

For “how many entity objects were loaded?”, inspect entity load/fetch counters and heap metrics.

Never rename metrics in reports just to make numbers look cleaner.

## 37. A Single SELECT Can Still Fetch Huge Row Counts

To-many JOIN FETCH:

~~~sql
SELECT o.*, l.*
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id;
~~~

One statement can return tens of thousands of rows. The JPA provider must materialize and deduplicate entities by identity inside the context.

### Tests Should Verify

- SQL statement count.
- Root entity counts and IDs.
- Child collection sizes.
- Duplicate root handling per API contract.
- Rows transferred and query latency in performance tests.
- Peak heap/GC on Orders with large collections.

**SQL count tests are necessary, yet insufficient on their own to declare a fetch plan optimal.**

## 38. Pagination With Collection Fetch Joins: A Distinct Problem

A seemingly reasonable query:

~~~java
List<PurchaseOrder> page = em.createQuery(
        "SELECT DISTINCT o FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines ORDER BY o.id",
        PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

With a to-many join, one Order spans multiple SQL rows. Applying `LIMIT`/`OFFSET` directly to physical rows risks truncated collections or pages missing root entities. Depending on provider/version, paginating over collection fetches triggers warnings, falls back to **in-memory pagination**, or is rejected outright.

### What Does a Test Counting Only “1 SELECT” Miss?

- The provider loads all Orders and Lines before slicing the first 20 roots in memory.
- Response has 20 Orders while SQL transferred hundreds of thousands of rows.
- The query consumes heavy heap and CPU.
- Page latency degrades severely as the dataset grows.

### Hibernate Guardrail

Some Hibernate versions support:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

When supported and enabled, it turns silent in-memory pagination into an explicit failure. Note this is **Hibernate-specific behavior**, not a portable JPA API.

## 39. Two-Step ID Pagination Followed by Fetching Associations

**Step 1 — fetch page IDs** using a stable sort order:

~~~java
List<Long> ids = em.createQuery(
        "SELECT o.id FROM PurchaseOrder o " +
        "WHERE o.createdAt >= :from " +
        "ORDER BY o.createdAt DESC, o.id DESC",
        Long.class)
    .setParameter("from", from)
    .setMaxResults(pageSize)
    .getResultList();
~~~

**Step 2 — fetch collections for those IDs**:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT DISTINCT o FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines WHERE o.id IN :ids",
        PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
~~~

This snippet assumes `PurchaseOrder.createdAt` is mapped in the real domain and `pageSize` is bounded.

### Additional Safeguards

- If `ids` is empty, skip Step 2.
- Apply tenant/authorization predicates in **both steps** when needed rather than trusting IDs blindly.
- Bound the ID list size to stay within parameter limits.
- Step 2 does not guarantee preserving the sort order of `ids`; restore Step 1 ordering.
- Consider isolation/snapshot consistency between the two queries.
- Run a separate COUNT query if the API requires exact `totalElements`.

### SQL Budget

Not every screen must fit in one SQL statement. **Two or three fixed SQL queries** often outperform one giant JOIN FETCH that inflates the result set.

## 40. Testing Two-Step Pagination

Fixture:

~~~text
30 Orders, each Order having multiple Lines
Page size = 10
~~~

Regression test:

~~~text
Expect:
  10 distinct root Orders in the right sort order
  all OrderLines present for each root
  no extra lazy SELECTs during DTO mapping
  1 SELECT ids
  1 SELECT fetch page data
  0 or 1 COUNT depending on API
  no in-memory pagination over collection fetch
~~~

Example:

~~~java
assertEquals(10, orderDtos.size());
assertEquals(2L, preparedStatements);
~~~

`2` fits when strictly two queries run without a COUNT. If a deliberate third SQL query runs, document the budget rather than discarding the test.

## 41. A `COUNT` Query Is Deliberate SQL

A pageable API may require:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.createdAt >= :from
~~~

A realistic plan:

~~~text
1 SELECT root ids
1 SELECT fetch page
1 SELECT COUNT (if total is needed)
~~~

These three queries are **not N+1**. They are a fixed query count that does not scale linearly with the number of root entities.

### Counting With Joins

A to-many JOIN can multiply rows; use `COUNT(DISTINCT o.id)` or an equivalent `EXISTS`/predicate count when appropriate. Test `totalElements` on a dataset where Orders have varying numbers of Lines, not only 1 Line per Order.

### `Slice` Instead of `Page`

If the UI only needs `hasNext`, fetching `pageSize + 1` results avoids needing an exact count. Where Spring Data supports it, `Slice` is a helpful abstraction. Still, do not drop COUNT if the business contract genuinely requires the total.

## 42. Testing Increasing N to Reveal Query Scaling

A strong SQL budget test measures across two scales:

~~~text
Small fixture:  5 Orders, 5 Customers
Large fixture: 50 Orders, 50 Customers

Naive lazy:
  ~6 and ~51 SELECTs

JOIN FETCH to-one:
  ~1 and ~1 SELECT
~~~

These counts are expected for fixtures/providers without caches or batch fetching—not universal JPA laws.

### Growth-Based Assertions

~~~java
assertTrue(
    largeSqlCount <= smallSqlCount + 1
);
~~~

When batch fetching thresholds apply, allow bounded growth proportional to batch count rather than forcing `1`. The key is preventing linear growth approaching N as N associations load.

### Fair Comparison

Both runs must start from equivalent context/cache state; if the large run benefits from a warm cache left by the small run, measurements mislead.

## 43. L1 Cache Can Mask N+1

Within the same `EntityManager`:

~~~java
Customer cached = em.find(Customer.class, customerId);
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

consume(order.getCustomer().getName());
~~~

Because `Customer` is already managed, no secondary SELECT may occur.

### With Fixtures

Never measure on the same EntityManager that persisted Customers/Orders. Run:

~~~java
em.flush();
em.clear();
~~~

or, better yet, commit fixtures, open a fresh EntityManager/persistence context, and then start measurement.

## 44. L2 Cache Can Also Mask N+1

With L2 enabled, subsequent queries may behave like:

~~~text
Cold run: 1 + N SELECTs
Warm run: 1 SELECT and many L2 cache hits
~~~

In a **cold fetch-plan** integration test, disable L2/query caching or evict explicitly before measuring:

~~~java
emf.getCache().evictAll();
~~~

This API acts on the shared cache and **does not replace `em.clear()` for L1**. Never evict global L2 in production or across parallel tests without isolation.

### Do Not Treat Caching as the Sole Fix

Cache misses, freshly booted instances, and newly created data still hit N+1. The query plan itself must stay SQL-bounded.

## 45. Query Cache Also Varies Statement Counts

Some providers maintain a query cache separate from the entity cache:

~~~text
N+1 baseline test:
  L1 fresh
  L2 off
  query cache off

Caching benchmark:
  explicit warm-up
  clear eviction policy
  separate performance expectations
~~~

Define the test cache profile clearly before measuring. Do not declare a fetch plan healthy merely because repeated warm queries emit few JDBC statements.

## 46. `@DataJpaTest` and Test Transactions

In Spring Boot, `@DataJpaTest` normally opens a transaction per test and rolls it back afterward. That works well for repository/mapping checks yet carries pitfalls for N+1 tests:

- Fixtures remain managed after `persist`.
- The test transaction outlives production service transactions.
- Lazy access succeeds in the test because the context stays open.
- The test DB may differ from production.

### How to Improve It

After creating fixtures:

~~~java
em.flush();
em.clear();
// Reset/start SQL measurement here.
~~~

When you must genuinely test transaction boundaries, commits, or cross-request behavior, write integration tests with a real transaction manager and production-like DB instead of relying solely on a single rollback-only test transaction.

## 47. H2 and Production Databases Can Differ

In-memory H2 can catch many N+1 query patterns, yet differs from production in:

- SQL dialect and pagination syntax.
- Query optimizer and statistics.
- Locking and isolation.
- JDBC driver fetch/batch behavior.
- Statement timeouts and cancellation.

For testing SQL query plans, pagination performance, DB-specific fetching, and locking, keep a suite targeting a production-like DB engine/version (e.g., containerized test databases).

**SQL count tests** run quickly; **load/performance benchmarks** can run on a separate schedule to keep standard CI fast and reliable.

## 48. Hibernate `StatementInspector` for Observing SQL Text

Hibernate provides `StatementInspector` to observe or modify SQL before JDBC preparation. Test-only implementation:

~~~java
import org.hibernate.resource.jdbc.spi.StatementInspector;
import java.util.ArrayList;
import java.util.List;

public final class TestSqlInspector
        implements StatementInspector {

    private static final ThreadLocal<List<String>> SQL =
        ThreadLocal.withInitial(ArrayList::new);

    @Override
    public String inspect(String sql) {
        SQL.get().add(sql);
        return sql;
    }

    public static void beginCapture() {
        SQL.get().clear();
    }

    public static List<String> endCapture() {
        try {
            return List.copyOf(SQL.get());
        } finally {
            SQL.remove();
        }
    }
}
~~~

Hibernate configuration:

~~~properties
hibernate.session_factory.statement_inspector=com.example.test.TestSqlInspector
~~~

With Spring Boot:

~~~properties
spring.jpa.properties.hibernate.session_factory.statement_inspector=com.example.test.TestSqlInspector
~~~

### Limitations

- Hibernate-specific.
- Observes SQL strings prepared by Hibernate, **not an exact audit of physical executions or JDBC batch counts**.
- `ThreadLocal` capture only covers work running on the **same thread**.
- SQL dispatched on async worker threads will be missed.
- Capturing global logs does not automatically tie SQL back to individual requests.

## 49. Testing With an SQL Inspector

~~~java
@Test
void fetchJoinCustomerAvoidsSecondarySelects() {
    EntityManager em = emf.createEntityManager();
    try {
        List<String> statements;

        TestSqlInspector.beginCapture();
        try {
            List<PurchaseOrder> orders = em.createQuery(
                    "SELECT o FROM PurchaseOrder o " +
                    "JOIN FETCH o.customer ORDER BY o.id",
                    PurchaseOrder.class)
                .getResultList();

            for (PurchaseOrder o : orders) {
                assertNotNull(
                    o.getCustomer().getName()
                );
            }

            assertEquals(4, orders.size());
        } finally {
            statements = TestSqlInspector.endCapture();
        }

        assertEquals(1, statements.size());
    } finally {
        em.close();
    }
}
~~~

This test assumes the inspector was registered when `SessionFactory` initialized, fixtures are committed, no extra SQL ran inside the window, the provider/query plan matches, and the test executes on one thread.

### Why `finally`?

If the query or an assertion throws, the `ThreadLocal` must be cleaned up so it does not pollute the next test reusing that thread.

### Do Not Brittle-Assert Exact Raw SQL Strings

Aliases, parameter placeholders, column ordering, formatting, and schema prefixes vary across dialects and provider versions. When counting SQL, assert counts; when classifying `SELECT`s from `customers`, use resilient parsing/patterns rather than exact full-string matching.

## 50. JDBC `DataSource` Proxy: Observing the Execution Boundary

A DataSource proxy or tracing library sits between the ORM and JDBC driver:

~~~text
Application
    |
    v
JPA Provider
    |
    v
Instrumented DataSource
    |
    v
JDBC Driver -> Database
~~~

Tools like datasource-proxy or P6Spy can observe SQL statements and timings depending on integration.

### When Is This Better Than `StatementInspector`?

- Need to observe real JDBC execute calls.
- Need to distinguish batch operations.
- Need to test JPA providers beyond Hibernate.
- Need to scope SQL metrics to traces or test scopes.

### Define What You Count

Tools may count prepared statements, execute calls, batch executions, or SQL strings differently. One prepared statement can be executed multiple times; one JDBC batch can carry multiple DML statements. Never lump different counters together and call them all “SQL count.”

## 51. SQL Text Does Not Reflect All Database Work

In one SQL statement:

~~~sql
SELECT o.id, l.id
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
ORDER BY o.id;
~~~

the database may scan, sort, filter, and return vast row counts. Conversely, a batched query can use fewer round trips than many individual executions.

### What Do SQL Count Tests Measure?

They act as a **guardrail against runaway statement counts**, not a measurement of total DB CPU, IO, memory, or latency.

Pair them with DB slow-query tracing, EXPLAIN, row counts, and JVM memory profiling for heavy workloads.

## 52. Separating `SELECT` From DML

Inside one transaction, you may observe:

~~~sql
INSERT INTO customers (...) VALUES (...);
SELECT ... FROM purchase_orders;
SELECT ... FROM customers WHERE id = ?;
UPDATE ...;
~~~

When testing N+1, focus on fetch-plan SELECTs. Watch out for caveats:

- Sequence allocation may use `SELECT`.
- CTEs can start with `WITH`.
- Native SQL or stored procedures are not simple `SELECT` strings.
- A SQL statement may fire DB triggers invisible to JDBC instrumentation as separate calls.
- `FlushModeType.AUTO` can trigger DML before read queries.

### Report Metrics With Explicit Names

~~~text
preparedStatementsTotal
jdbcSelectExecutions
entityLoads
entityFetches
collectionFetches
jdbcBatchExecutions
~~~

Do not rename `getQueryExecutionCount()` to “JDBC SELECT count” merely because it sounds convenient.

## 53. Exact Count vs. Upper Bound?

**Exact assertion**:

~~~java
assertEquals(1L, preparedStatements);
~~~

Appropriate when a query path is simple, fixtures are fixed, caching is disabled, provider/dialect is pinned, and no extra SQL intervenes.

**Upper-bound assertion**:

~~~java
assertTrue(
    preparedStatements <= 3L,
    "Fetch plan exceeds expected SQL budget"
);
~~~

Appropriate when a small fixed number of secondary selects or a COUNT query is allowed.

### Do Not Set the Budget Too Loose

If `pageSize` is at most 20 and the threshold is `100`, the test will never catch a 21-SELECT N+1 bug. Budgets must sit **well below** naive N+1 on the expected fixture.

### Provider-Independent Tests

When targeting multiple providers or DBMSs, prefer assertions on **scaling growth** and correctness, keeping provider-specific metrics in provider-specific profiles.

## 54. Test Correctness and SQL Count Together

If a method returns an empty list, an SQL count of 0 looks “great” while the logic is broken.

Tests should assert:

~~~java
assertEquals(expectedOrderIds, actualOrderIds);
assertEquals(expectedNames, customerNames);
assertEquals(expectedLineCount, lineCount);
assertTrue(sqlCount <= budget);
~~~

When paginating:

- Correct root count.
- Stable ordering.
- No dropped roots from an inappropriate INNER JOIN.
- No unexpected duplicate Orders beyond contract.
- Complete collections, not truncated ones.
- Accurate `totalElements` if required by the API.
- Preserved tenant/ACL scoping.

**An N+1 regression test is only valuable when it guarantees both data correctness and resource budgets.**

## 55. SQL Budgets by Use Case

One repository/entity model can serve multiple use cases:

~~~text
Order list:
  code, totalAmount, customerName

Order details:
  customer, lines, shipping, payment

Order export:
  millions of rows, scalar fields
~~~

Different use cases call for different fetch plans.

| Use Case | Data Needed | Plan | Illustrative SQL Budget |
| --- | --- | --- | --- |
| Order list page 20 | Order + Customer name | DTO / to-one JOIN FETCH | 1–2 |
| Order detail | Bounded aggregate | Fetch graph | 1–3 |
| Order list + Lines | Page roots + to-many | 2-step IDs then fetch | 2–3 |
| Order export | Many scalar rows | DTO chunks | Per chunk |
| Update single Order | Managed aggregate | Dirty checking | Per mapping |

These are **illustrative figures**—calibrate them to your architecture, schema, requirements, and provider behavior.

### Do Not Force Every Endpoint Down to 1 SQL

Sometimes 2–3 bounded queries beat 1 cartesian-exploding JOIN. Measure result set bytes, heap, and latency too.

## 56. Spring Data JPA `@EntityGraph`

Spring Data JPA supports:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    @Query(
        "SELECT o FROM PurchaseOrder o " +
        "ORDER BY o.id")
    List<PurchaseOrder> findAllForSummary();
}
~~~

This annotation adjusts the fetch graph within the framework, yet **does not guarantee `SQL = 1` across every provider and version**.

### Regression Test

Invoke the repository through the real service, dereference Customer names, and measure statements. Never simply check that the annotation exists on the repository method.

### Multiple Associations

Adding `lines` to `attributePaths` can sharply expand rows and object graphs and introduce pagination pitfalls. A tiny SQL-budget test alone does not confirm performance at scale.

## 57. Spring Data Derived Queries and Projections

A repository can return an interface projection:

~~~java
public interface OrderSummaryView {
    Long getId();
    String getCode();
}
~~~

With nested association projections, however, the provider/framework may perform joins or materialize data differently depending on implementation.

### What to Verify

- Selected SQL columns.
- Statement count.
- Actual DTO/projection fields returned.
- No lazy access outside the transaction.
- Peak heap on large results.

**Never assume N+1 disappeared merely because a return type is called a Projection.** Measure the SQL of the production mapping path.

## 58. Testing an HTTP Endpoint Differs From Testing a Repository

A repository test may pass:

~~~text
repository.findAllForSummary() -> 1 SELECT
~~~

yet the controller:

~~~java
return orders.stream()
    .map(o -> new OrderResponse(
        o.getCode(),
        o.getCustomer().getName(),
        o.getLines().size()
    ))
    .toList();
~~~

triggers Line loading and causes N+1.

### Layers to Measure

- Repository integration test: SQL plan of the method itself.
- Service integration test: query + DTO mapping + authorization.
- HTTP integration test: end-to-end including serialization if entity graphs are exposed.

Each layer has a clear purpose; a passing repository test does not prove the whole endpoint is N+1-free.

## 59. OSIV and Serialization Queries

If Open EntityManager in View keeps the context open through JSON rendering, a serializer can touch associations outside the service transaction:

~~~text
Service query:    1 SQL
JSON serializers: N SQL
Total endpoint:   N+1
~~~

Turning off OSIV exposes the mistake as a `LazyInitializationException`, though it does not automatically design the right fetch plan.

**Durable solution:** map response DTOs inside the transactional application service or use explicit query projections, and test the entire mapping path.

## 60. Query Budgets Across Multiple Transaction/Repository Calls

One use case may invoke:

~~~text
Service @Transactional
  -> Repository A: load Orders
  -> Repository B: load Customers
  -> Repository C: load Payments
  -> Map DTO
~~~

Measuring each repository in isolation can hide a large total statement count. Measure the whole service for the **business operation**, then inspect sub-spans to locate the SQL-heavy step.

### Avoid Polluted Global Stats

In parallel/concurrent suites, never use an unisolated `SessionFactory`-wide before/after counter. Use JDBC correlation or test-scoped capture for per-request scoping.

## 61. `EntityManager.clear()` in Tests Differs From Production

Calling `em.clear()` after fixtures produces cold L1 state, whereas in production `clear()` can detach managed entities still used by another service step.

### Do Not Blindly Move Test Optimizations Into Repositories

In test setup:

~~~java
em.flush();
em.clear();
~~~

serves to **control the measurement environment**.

In production code:

~~~java
em.clear();
~~~

is a lifecycle decision that can discard unflushed changes and hand detached objects to callers.

Keep those two rationales cleanly separated.

## 62. `FlushMode.AUTO` Can Skew Statement Counts

A query under `FlushModeType.AUTO` can trigger SQL DML prior to a SELECT. Thus, querying right after persisting fixtures can inflate counts with:

- INSERTs.
- UPDATEs.
- Sequence allocation SELECTs.
- Constraint checking SQL.
- The fetch plan's actual SELECT.

### Eliminating Noise

Flush and commit the fixture transaction, then open a fresh EntityManager. Start SQL capture only after setup finishes. If the measured use case itself performs writes, budget DML separately from the read fetch plan.

## 63. Do Not Confuse N+1 With Polling or Repeated Loop Queries

A service may run the same JPQL query 20 times inside a loop:

~~~java
for (Long id : ids) {
    em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.id = :id",
        PurchaseOrder.class)
      .setParameter("id", id)
      .getSingleResult();
}
~~~

This still creates **queries scaling with N**, even though it didn't originate from lazy association traversal. Inspect the access pattern: replace it with a bounded `IN` query, batching, or domain-specific bulk lookup.

### Look Beyond the Word `LAZY`

Query-count regression tests catch both repeated explicit repository calls in loops and classic ORM lazy N+1s.

## 64. Do Not Confuse Batched Statements With Row Write Counts

A batch insert of 100 `OrderLine`s can:

- Insert 100 rows.
- Execute a handful of JDBC batches.
- Prepare only one SQL template / `PreparedStatement`.

Saying “1 SQL” here can obscure that the application wrote 100 rows.

### When Measuring N+1

Focus on read-association SELECT patterns; when measuring write performance, track entity insert/update counts, JDBC batch efficiency, and DB execution timing as well.

## 65. Even One SQL Statement Can Trigger a Cartesian Explosion

Example:

~~~text
100 Orders
  × 20 Lines/order
  × 10 Events/order
= 20,000 SQL rows
~~~

One query has 1 JDBC statement yet transfers and allocates massive amounts of data.

Separate tests into:

- SQL budget guardrails in the integration suite.
- Large-fixture benchmarks measuring rows/bytes, heap, GC, latency, and DB execution plans.

Do not optimize blindly toward “1 SELECT at all costs.”

## 66. Observing N+1 in Production

Key signals:

- JDBC statement count per request scales with root result count.
- Numerous SELECTs sharing the same SQL fingerprint with differing bind IDs.
- Endpoint p95 latency spikes sharply as page size increases.
- Database QPS climbs while application CPU barely changes.
- Long serialization durations after repository queries finish.
- Climbing association fetch counters.

### How to Log Metrics

~~~text
operation = order.list
pageSize = 50
jdbcPrepared = 51
entityLoads = 100
collectionFetches = 0
durationMs = ...
~~~

Never log raw customer names, bind parameters, or SQL containing sensitive payloads. Log SQL fingerprints/traces with privacy controls correlated by request ID.

## 67. SQL Budgets Should Bind to a Behavior Contract

A CI regression test should state clearly:

~~~text
Operation: listOrderSummaries
Fixture: 30 Orders, 30 distinct Customers
Access: code, total, customerName
Cache: cold L1, L2 disabled
Transaction: read-only, same thread
Budget: <= 2 SELECT-related statements
Correctness: 30 summaries with exact values
~~~

Under this contract, if a developer accidentally drops `JOIN FETCH` or switches from a DTO projection to lazy entities triggering one SELECT per Order, the test fails immediately.

### Why Document Fixture Distribution?

If all 30 Orders belong to the same Customer, to-one N+1 might emit only 1 extra SELECT thanks to the identity map. Without **distinct customers**, tests miss regressions.

### When Business Requirements Change

If the response adds `OrderLine`s, the SQL budget may intentionally increase. Do not lazily relax `assertEquals(1, ...)` into `assertTrue(count <= 100)`; redesign the fetch plan and re-measure.

## 68. Fixtures Need Adversarial Edge Cases

A solid test suite covers at least:

| Fixture | Purpose |
| --- | --- |
| 1 Order, 1 Customer | Baseline sanity check |
| 20 Orders, 20 Customers | Expose to-one N+1 |
| 20 Orders, 1 Customer | Verify identity-map reuse |
| 20 Orders, 20 non-empty Line collections | Expose to-many N+1 |
| Orders with 0 Lines | Verify LEFT JOIN semantics |
| Order with 100+ Lines | Observe row multiplication / memory |
| 2 to-many collections | Detect cartesian explosion |
| Mixed null/optional relationships | Ensure INNER JOIN does not drop roots |
| Multiple tenants | Verify tenant query scoping |
| Two pages of data | Verify pagination and deterministic order |

**Every test does not need every fixture.** Keep fast focused SQL-count tests separate from heavy performance benchmarks, while ensuring every fetch-plan change exercises its relevant edge cases.

## 69. Testing SQL Budgets With a Clearly Scoped Helper

A helper for Hibernate Statistics in sequential tests:

~~~java
static long countPreparedStatements(
        Statistics stats,
        Runnable action) {

    long before =
        stats.getPrepareStatementCount();

    action.run();

    return stats.getPrepareStatementCount() -
        before;
}
~~~

Usage example:

~~~java
long statements = countPreparedStatements(
    statistics,
    () -> {
        List<PurchaseOrder> orders =
            repository.findAllForSummary();

        for (PurchaseOrder order : orders) {
            assertNotNull(
                order.getCustomer().getName()
            );
        }
    }
);

assertTrue(statements <= 2);
~~~

### Unignorable Limitation

This helper reads **SessionFactory-wide counters**; if parallel tests or background jobs share that SessionFactory, deltas get noisy. Use it only in isolated runs. For accurate per-test counts in concurrent suites, use an instrumented DataSource or reliably correlated test-scoped recorder.

### On Transaction Rollback or Exceptions

Tests must still clean up EntityManagers and transactions in `finally`. Never let a measurement helper mask errors, alter transaction state, or swallow exceptions.

## 70. Comparing Small N vs. Large N in Isolated Tests

Instead of only asserting:

~~~java
assertEquals(1, queryCount);
~~~

create two fixture sets, each executed in a fresh context:

~~~text
Group A: 10 Orders
Group B: 100 Orders

Measured query:
  SELECT Orders within group
  Convert each to DTO using Customer name

Expected optimized plan:
  Statement count remains nearly constant
~~~

### When Is Strict Constant Count Not Required?

With Hibernate batch fetching, statement count grows slightly by batch count. Assert a small growth ratio and upper bound rather than strictly `= 1`.

### Check Latency Too?

Millisecond-level latency assertions on CI tend to flake. Reserve latency checks for controlled performance benchmarks analyzing distributions rather than substituting one-off wall-clock timers for deterministic SQL-count assertions.

## 71. To-One LAZY Query Where `getId()` Misses N+1

Misguided test:

~~~java
for (PurchaseOrder order : orders) {
    consume(order.getCustomer().getId());
}
~~~

When the proxy already knows the identifier, code may emit zero Customer SELECTs.

Accurate screen-matching test:

~~~java
for (PurchaseOrder order : orders) {
    consume(order.getCustomer().getName());
}
~~~

Access the exact fields production code consumes.

### For To-Many

If production renders line details, the test must iterate `OrderLine` elements rather than merely reading the collection reference. Without triggering association initialization, budgets pass falsely.

## 72. Pagination Correctness Alongside SQL Count

A paginated query with a to-many JOIN should test:

~~~text
Given:
  Order A has 20 Lines
  Order B has 1 Line
  Order C has 0 Lines

When:
  Page size = 2

Then:
  Root IDs match page accurately
  Order B/C are not missing from subsequent pages
  No partial Line collections
  SQL count stays within budget
  No unintended in-memory pagination
~~~

### Why Give Order A Many Lines?

It exposes the mismatch between “2 SQL rows” and “2 root Orders.” With collection fetch joins, row-level `LIMIT` breaks root paging unless the provider applies a sound strategy.

### Assert Exact Root IDs

Do not check only `orders.size() == 2`. Assert exact Order IDs, ordering, and child collection sizes.

## 73. Zero / Optional Association Cases

An `optional=true` to-one or an empty to-many collection requires dedicated tests:

~~~text
Order X -> Customer null
Order Y -> Customer present

Order Z -> 0 Lines
~~~

Switching from `LEFT JOIN FETCH` to `INNER JOIN FETCH` to trim SQL while dropping Order X yields nice SQL counts and broken business output.

In our current fixture `PurchaseOrder.customer` is non-nullable, so testing optional associations belongs to a mapping/use case that explicitly permits nulls—never break constraints just to craft a fixture.

## 74. Testing Service Transaction Boundaries

Service:

~~~java
@Transactional(readOnly = true)
public List<OrderRow> listSummaries() {
    List<PurchaseOrder> orders =
        repository.findAllForSummary();

    return orders.stream()
        .map(o -> new OrderRow(
            o.getId(),
            o.getCode(),
            o.getCustomer().getName(),
            o.getTotalAmount()
        ))
        .toList();
}
~~~

Mapping executes **before the transaction/context closes**. Integration test SQL counters should wrap the full `listSummaries()` invocation.

### Avoid Returning Managed Entities to Map Elsewhere

If the controller maps after the transaction ends, you risk `LazyInitializationException` or OSIV-induced N+1. Testing DTO-returning services keeps fetch plans and output scope under control.

### Spring Proxy Caveat

With proxy-based transaction management, self-invocation within the same bean may skip `@Transactional`. Integration tests must invoke the managed service bean through the Spring context.

## 75. Supplement SQL-Count Regressions With DB `EXPLAIN`

If a `JOIN FETCH` cuts 51 queries down to 1 yet runs slower:

1. Capture the real SQL.
2. Run `EXPLAIN` / `EXPLAIN ANALYZE` on an appropriate test database.
3. Inspect row estimates, actual rows, join strategies, index usage, sorts, and temp spills.
4. Measure JDBC transfer time and Java allocations.
5. Check for collection cartesian multiplication.

### Do Not Run Heavy `EXPLAIN ANALYZE` Carelessly in Production

On several DBMSs, `EXPLAIN ANALYZE` executes the query and creates load. Run it in staging or controlled tooling with representative datasets.

## 76. N+1 Diagnostic Workflow

~~~text
Endpoint slows down as page size grows
                |
                v
    Query count scales with N?
          /            \
        Yes             No
         |               |
         v               v
   SQL fingerprint    Inspect query plan, result rows,
   secondary selects? sorts/locks/serialization
       /    \
     Yes     No
      |       |
      v       v
  Lazy/other  Repeated explicit
  association repository queries?
   accesses       |
      |           v
      v        Refactor to batching/IN
Fetch DTO / JOIN FETCH
EntityGraph / Batch fetch
      |
      v
Test correctness + SQL budget
      |
      v
Benchmark heap/rows/latency
~~~

If query count stays flat while latency spikes, N+1 is likely not the bottleneck—examine total rows, query plans, serialization, contention, and caches.

## 77. Common Troubleshooting Table

| Symptom | Likely Cause | Fix / Test |
| --- | --- | --- |
| N Orders trigger N Customer SELECTs | Lazy to-one access | `JOIN FETCH` / DTO / `EntityGraph`, SQL budget |
| Each Order emits a Lines SELECT | Lazy to-many | Fetch / batch / 2-step |
| Test shows 1 SELECT despite prod N+1 | L1 cache still holds fixtures | Flush/clear/fresh EM |
| Test passes second time, fails first | Warm L2/query cache | Pin cache profile |
| `getQueryExecutionCount()=1` yet DB sees many SELECTs | Counter omits secondary JDBC SELECTs | Statement/JDBC instrumentation |
| Stats count flakes on parallel CI | Global SessionFactory counter | Run isolated or use per-request recorder |
| `JOIN FETCH` still emits extra queries | Incomplete fetch plan or other association | Capture full service SQL |
| `@EntityGraph` didn't cut SQL as expected | Provider strategy chose secondary selects | Inspect SQL and enforce budget |
| Paginated collection fetch is slow | In-memory pagination / cartesian rows | Two-step ID pagination |
| 1 SELECT causes OOM | To-many graph too large | DTO / partitioning / batched query |
| Root Orders disappear | `INNER JOIN` on optional relation | `LEFT JOIN`, correctness test |
| Root Orders duplicated | To-many row multiplication | Distinct / grouping / DTO verification |
| N+1 only on HTTP response | OSIV / serializer lazy access | DTO in service, HTTP SQL test |
| Exception after EM closes | Uninitialized lazy relation | Fetch before context closes |
| SELECT count skewed by sequence/INSERT | Fixture setup inside measurement window | Separate Arrange and Act |
| COUNT query multiplies rows | To-many JOIN inside COUNT | `COUNT(DISTINCT)` / `EXISTS` |
| Batch fetch SQL budget != 1 | Bounded `IN` batches | Set provider-calibrated upper bound |
| N+1 hidden at `N=1` | Fixture too small | Test larger N with distinct IDs |
| Mock tests emit no SQL | No ORM runtime | JPA integration test |
| Low SQL count yet poor p99 | Locks/IO/missing index/huge result | EXPLAIN + performance metrics |
| Query breaks after mapping flips to EAGER | Hidden secondary loads | Fetch-plan regression suite |

## 78. Anti-Patterns to Avoid

- **Testing only `repository.findAll()`** without executing association dereference code.
- **Using mocked repositories** to claim SQL query counts.
- **Skipping flush/clear after fixtures**, letting L1 cache hide N+1.
- **Resetting global Hibernate Statistics across parallel tests**, corrupting other tests' counts.
- **Treating `getQueryExecutionCount()` as total JDBC statements**.
- **Hardcoding raw SQL aliases/strings verbatim**, breaking across dialect upgrades.
- **Blindly raising SQL budgets when a test fails** instead of investigating the query plan.
- **Flipping every `LAZY` mapping to `EAGER`** expecting 1 SQL.
- **Fetch-joining multiple to-many collections at once**, triggering cartesian explosions.
- **Paginating collection fetch joins directly** without checking provider behavior.
- **Relying on L2 cache to hide N+1** instead of fixing the fetch plan.
- **Counting SQL without asserting data correctness**.
- **Measuring only SQL count while ignoring heap, rows, and latency**.
- **Benchmarking only `N=1`**, missing linear query growth.
- **Leaving DTO mapping outside the measured transaction window**.
- **Forgetting authorization/tenant predicates** while rewriting JPQL for performance.
- **Labeling every extra query N+1** even when fixed COUNT/ID/fetch queries are intentional.
- **Mixing setup/DDL/sequence SQL into read-path counts**.
- **Using a `ThreadLocal` SQL inspector across async threads** expecting complete capture.
- **Using in-memory DB benchmarks as proof of production query plans**.

## 79. Hands-On Exercises

### Exercise 1 — Recognizing N+1

A query loads 20 Orders, then a `for` loop reads Customer names. SQL logs show 1 Orders SELECT and 20 Customer SELECTs. What pattern is this?

**Hint:** To-one association access N+1.

### Exercise 2 — Why `getId()` Is Not Enough

A test only calls `order.getCustomer().getId()` and sees zero secondary SELECTs. Does that prove the UI showing Customer names has no N+1?

**Hint:** No. Proxies may know the identifier; access the actual fields the UI reads.

### Exercise 3 — To-Many N+1

You query 30 Orders and iterate `order.getLines()` for each Order. When would you observe roughly 31 SELECTs?

**Hint:** Lazy collection without batching/caching where each collection initializes individually.

### Exercise 4 — Identity Map

All 50 Orders belong to the same Customer. Why might lazy to-one produce far fewer than 51 SELECTs?

**Hint:** Customer is managed after the first load, so subsequent Orders reuse the same managed identity.

### Exercise 5 — Fixture Distribution

To expose to-one N+1 clearly, should you seed 20 Orders under 1 Customer or 20 distinct Customers?

**Hint:** Many distinct identities, not just more Orders.

### Exercise 6 — Mocks

A Mockito repository returns 100 Order POJOs and emits zero SQL. Is that proof of a clean ORM fetch plan?

**Hint:** No; you need an integration test with a real JPA provider.

### Exercise 7 — Measurement Window

Why create and commit fixtures **before** starting the read-path SQL counter?

**Hint:** Avoids skew from INSERTs, sequence queries, flushes, and setup SQL.

### Exercise 8 — Context Lifecycle

Why should a test open a fresh EntityManager or run `flush()/clear()` after setup?

**Hint:** Prevents L1 cache and pre-initialized Java associations from masking secondary queries.

### Exercise 9 — L2 Cache

Run 1 logs 31 SELECTs; Run 2 logs 1 SELECT. What must you inspect before declaring N+1 fixed?

**Hint:** Warm L2/query cache state and fixture/EM lifecycle.

### Exercise 10 — Choosing the Right Counter

`Statistics.getQueryExecutionCount()` returns `1`, yet SQL logs show 21 SELECTs. Is that contradictory?

**Hint:** No; HQL/JPQL execution count does not equate to every secondary JDBC SELECT.

### Exercise 11 — `PrepareStatementCount`

Is Hibernate's `getPrepareStatementCount()` scoped to a single request?

**Hint:** It is normally SessionFactory-wide; isolate runs or use a scoped recorder.

### Exercise 12 — Parallel Tests

Two tests sharing a SessionFactory measure delta counters and interfere with each other. What are the fixes?

**Hint:** Test isolation, resource locks, or per-connection/per-request JDBC instrumentation.

### Exercise 13 — `JOIN` vs. `JOIN FETCH`

A JPQL query uses `JOIN o.customer c` solely to filter by `c.name`. Is the Customer association guaranteed to be initialized?

**Hint:** No; regular `JOIN` does not mean `FETCH`.

### Exercise 14 — To-One Fetch Join

Why can `JOIN FETCH o.customer` eliminate secondary SELECTs when the screen displays Customer names?

**Hint:** Customer is loaded as part of the root query's fetch plan instead of per-Order lazy proxy resolution.

### Exercise 15 — `EAGER`

Why doesn't `FetchType.EAGER` guarantee a query runs only a single SQL JOIN?

**Hint:** The provider may use secondary selects to fulfill eager semantics.

### Exercise 16 — `EntityGraph`

If an `EntityGraph` specifies fetching `customer`, must every provider generate exactly one SQL statement?

**Hint:** No; test actual effects and SQL budgets rather than assuming SQL syntax.

### Exercise 17 — Optional Relationships

An Order has a nullable Customer. Changing `LEFT JOIN FETCH` to `INNER JOIN FETCH` drops that Order. Is an `SQL count == 1` test still passing in spirit?

**Hint:** No—functional correctness failed.

### Exercise 18 — To-Many

A `JOIN FETCH order.lines` lowers SQL count from 31 to 1. What else must you measure?

**Hint:** SQL row count, heap, latency, collection completeness, and duplicate root handling.

### Exercise 19 — Cartesian Explosion

An Order has 10 Lines and 20 Events. Roughly how many physical rows can fetch-joining both collections return for that single Order?

**Hint:** Roughly `10 × 20 = 200` rows in the straightforward case.

### Exercise 20 — Pagination

Why can `setMaxResults(20)` combined with a collection fetch join trigger in-memory pagination?

**Hint:** Limiting physical joined rows does not correspond cleanly to 20 complete root collections.

### Exercise 21 — Two-Step Pagination

Describe the two SQL queries fetching 20 Order roots and the Lines belonging strictly to those 20 Orders.

**Hint:** Query page IDs first, then fetch roots/collections with `IN (:ids)`, restoring Step 1 order.

### Exercise 22 — `COUNT`

A `Page` API requires `totalElements`. Why can 3 fixed queries be clean and not N+1?

**Hint:** Page IDs, fetch associations, and COUNT are fixed—not growing by 1 SELECT per root.

### Exercise 23 — To-Many `COUNT`

A COUNT query joining Order and Lines over-counts duplicates. How do you fix the total?

**Hint:** `COUNT(DISTINCT root.id)` or an equivalent `EXISTS` predicate.

### Exercise 24 — Batch Fetching

Does `@BatchSize(size = 16)` guarantee strictly `1 + ceil(N/16)` statements on every Hibernate version?

**Hint:** No; provider strategies, caches, and batch groups affect exact counts.

### Exercise 25 — DTO Projection

A view only needs Order code, Customer name, and total. Why can a constructor DTO projection be cleaner than an entity graph?

**Hint:** Selects only needed columns and avoids unnecessary managed entity loading and dirty tracking.

### Exercise 26 — Lazy Exception

Accessing lazy Customer names after the EntityManager closes throws `LazyInitializationException`. Does enabling OSIV solve performance?

**Hint:** No; it often turns the exception into hidden N+1 during serialization.

### Exercise 27 — `StatementInspector`

Can a `ThreadLocal` SQL recorder capture SQL run on an async worker thread?

**Hint:** No; multi-threaded flows require thread/trace-correlated instrumentation.

### Exercise 28 — SQL Batching

Is a JDBC batch INSERT of 100 rows equivalent to writing 1 row?

**Hint:** No; batch execution count differs from logical operation/row count.

### Exercise 29 — Result Size

Fetch Plan A uses 4 SQL queries totaling 200 rows; Plan B uses 1 SQL query returning 100,000 rows. Which is guaranteed faster?

**Hint:** You cannot decide from SQL count alone; measure latency, heap, DB IO, and data transfer.

### Exercise 30 — Complete Test Suite

Design a regression suite for `OrderListService.listSummaries(pageSize=50)`:

1. Fixtures of 50 Orders across 50 distinct Customers.
2. Fetch plan to use.
3. Exact point to reset SQL counters.
4. How to trigger association accesses.
5. Expected business assertions.
6. SQL budget.
7. Tests with L2 cache enabled/disabled.
8. How the suite adapts if to-many `lines` is added.

**Hint:** Isolate the measured context, use DTO/`JOIN FETCH`, measure the full service call, and keep cache profiles explicit.

### Exercise 31 — N+1 Outside ORM Lazy Loading

A service calls `repository.findById()` inside a loop over 50 IDs. What performance pattern is this?

**Hint:** N repeated explicit queries; refactor to batch/`IN` lookup where appropriate.

### Exercise 32 — HTTP Integration

The repository query runs 1 SELECT, yet the API endpoint emits 100 more SELECTs. Which layer needs measurement?

**Hint:** Full endpoint/serialization or DTO mapping inside the service.

### Exercise 33 — SQL Aliases

Why is asserting verbatim alias names like `o1_0` in generated SQL brittle?

**Hint:** Provider, dialect, and version updates alter generated alias conventions.

### Exercise 34 — Timing Assertions

Why does `assertTrue(durationMs < 10)` flake more often in CI than SQL-count assertions?

**Hint:** JVM warm-up, OS scheduling, DB load, GC pauses, and latency jitter.

### Exercise 35 — Correctness and Security

You optimize a JPQL query to `JOIN FETCH` yet forget the tenant predicate. The SQL count test passes—does the code meet requirements?

**Hint:** No; authorization and cross-tenant isolation must be verified independently.

### Exercise 36 — `@DataJpaTest`

Why can `@DataJpaTest`'s broad test transaction mask a `LazyInitializationException` that happens in a production controller?

**Hint:** The persistence context stays open throughout the test, unlike production response rendering boundaries.

### Exercise 37 — Large Datasets

When do you need Testcontainers or a production-equivalent DB engine instead of H2 alone?

**Hint:** Query plans, locking, pagination SQL, driver behavior, and large-fixture performance.

### Exercise 38 — SQL Count Thresholds

A page size of 20 has an SQL budget of 100. Will the test catch a 21-SELECT N+1?

**Hint:** No; the budget is far too loose and must reflect the intended fetch plan.

### Exercise 39 — Query Cache

Why is a warm query cache hit count invalid proof that a query shape lacks N+1?

**Hint:** Cold reads and cache misses still trigger association fetching.

### Exercise 40 — Responsible Optimization

If two-step pagination uses 2 SELECTs while collection `JOIN FETCH` uses 1 SELECT with multiples of heap usage, what criteria guide the choice?

**Hint:** Correctness, SQL/row counts, heap, latency, locks/concurrency, and production workload characteristics.

## 80. Quick Reference Table

| Topic | Key Point |
| --- | --- |
| N+1 | One root query plus secondary queries scaling with N |
| To-one LAZY | Dereferencing a non-ID field can trigger SELECT |
| To-many LAZY | Initializing each collection can trigger SELECT |
| Entity identity | L1 reuse can reduce actual SQL emitted |
| L2 / query cache | Can hide cold-path N+1 |
| Good fixtures | Multiple distinct association identities |
| Unit mocks | Cannot prove SQL or fetch plans |
| Integration tests | Real provider, DB, and transactions |
| Measurement window | Include DTO mapping and association dereferencing |
| Setup SQL | Never mix fixture inserts/DDL with read-path counts |
| `getPrepareStatementCount()` | Hibernate prepared JDBC statement counter |
| `getQueryExecutionCount()` | Does not equal total JDBC SELECTs |
| Hibernate Statistics | Often SessionFactory-wide |
| `StatementInspector` | Hibernate SQL capture before JDBC prepare |
| DataSource proxy | JDBC-level instrumentation |
| Exact SQL count | Fits fixed fixtures and pinned providers |
| Upper SQL budget | Fits fixed bounded secondary queries |
| To-one `JOIN FETCH` | Avoids secondary association SELECTs |
| Plain `JOIN` | Does not automatically initialize the association |
| `EAGER` | Does not guarantee a single SQL JOIN |
| `EntityGraph` | Declares fetch plan; exact SQL shape is provider-dependent |
| To-many `JOIN FETCH` | Can multiply SQL rows |
| Multiple to-many fetches | Risk cartesian explosion / multiple-bag errors |
| Collection fetch + pagination | Risk in-memory paging / truncation; must verify |
| Two-step pagination | Fetch page IDs, then fetch associations |
| `COUNT` query | Deliberate fixed SQL statement |
| Batch fetching | Reduces N secondary queries in batches |
| Subselect fetching | Provider-specific collection fetch optimization |
| DTO projection | Selects needed columns, avoids lazy graphs |
| OSIV | Can hide N+1 inside serialization |
| `LazyInitializationException` | Distinct from N+1, shares fetch-boundary root |
| SQL statement count | Not equal to row count or latency |
| Regression tests | Must assert both correctness and SQL budget |
| Performance benchmarks | Track rows, bytes, heap, GC, p95 |
| Ideal outcome | Accurate data, bounded SQL, reasonable resource cost |

## Conclusion

**N+1 is a fetch-plan and data-access-path problem, not merely a single line of JPQL.** A repository query returning 50 Orders may execute one SQL statement, yet accessing Customer names or OrderLines inside the service or serializer fires dozens of separate SELECTs. Consequently, an effective N+1 test executes **both the query and the use case's actual dereferencing/mapping**, using a real JPA provider and database with fixtures containing distinct association identities.

To measure accurately, understand the differences among **Hibernate query execution count, prepared statement count, entity/collection fetch counters, SQL inspectors, and JDBC execution instrumentation**. L1/L2 caches, setup INSERT/flush statements, test transactions, and concurrent SessionFactory-wide statistics can skew numbers. Define clear measurement windows, isolate caches and transactions, and set SQL budgets tied to the **use-case contract**.

When N+1 surfaces, apply **to-one `JOIN FETCH`, `EntityGraph`, DTO projections, batch/subselect fetching, or two-step pagination** as appropriate. Do not force every use case into a single SQL statement: collection fetch joins can multiply rows into the thousands, trigger in-memory pagination, and spike heap usage; 2–3 bounded queries often outperform one massive query. Every optimization must continue passing checks for **complete root entities, complete collections, stable paging, authorization, and transaction behavior**.

A durable regression suite combines **stable SQL-count assertions**, scaling checks with growing N, cold-cache runs, and edge cases like nulls and large collections, alongside production-like DB benchmarks tracking **rows transferred, latency, heap, GC, and query plans**. Final principle: **do not merely minimize SQL statement counts—fetch the right data with controlled SQL and resource cost suited to real demand.**
