# Observing Transactions and Queries Generated from Declarations in Spring

In Spring, we commonly describe data operations using repository methods, JPQL, the Criteria API, or Specifications. We also declare transaction boundaries using annotations such as `@Transactional`. Spring Data, the JPA provider, and the transaction manager collaborate to turn these declarations into SQL, bind parameters, open transactions, flush changes, and commit or roll back.

To understand what a declaration actually does, observe the entire path:

1. A repository method or domain operation is invoked.
2. Spring applies proxies and transaction metadata.
3. The JPA provider builds queries or tracks entity changes.
4. Hibernate emits SQL and binds parameters via JDBC.
5. The database executes statements inside the transaction.
6. The transaction manager finishes by committing or rolling back.

This hands-on exercise uses Spring Boot 3, Spring Data JPA, Hibernate 6, and H2 to observe that path. The steps focus on declarative queries, transactions, flushing, rollback, and reading logs. Illustrative SQL may differ in aliases, column types, or syntax among H2, PostgreSQL, and other dialects.

## 1. Objectives and Expected Outcomes

After this exercise, you will be able to:

- Enable and disable SQL, bind parameter, and transaction logs purposefully.
- Observe SQL generated from derived queries, JPQL, and Specifications.
- Distinguish declared queries from actual SQL sent over JDBC.
- Recognize transaction start, participation, flush, commit, and rollback.
- Explain why SQL UPDATEs may appear at flush or commit time rather than immediately at a setter call.
- Detect repeated queries and N+1 issues.
- Use `EXPLAIN` to inspect database execution plans.
- Gather enough evidence for debugging without leaking sensitive data.

## 2. The Picture to Observe

~~~mermaid
flowchart TD
    A[Application service] --> B[Spring transaction proxy]
    B --> C[Repository declaration]
    C --> D[JPA / Hibernate]
    D --> E[JDBC statement and bind values]
    E --> F[Database]
    B --> G[Transaction manager]
    G --> H[Begin / Commit / Rollback]
    F --> I[Rows and execution plan]
~~~

Each layer answers a different question:

| Layer | What to observe | Tool or signal |
|---|---|---|
| Application | Which method did the use case call? | Application logs, breakpoints |
| Transaction | Is there a transaction; when does it start/end? | Spring transaction logs |
| Repository | Which query or specification was declared? | Source code, tests |
| ORM | What SQL did Hibernate generate? | Hibernate SQL logger |
| JDBC | Which parameters were bound to placeholders? | Hibernate bind logger or JDBC proxy |
| Database | Query plan, indexes, locks, and duration? | EXPLAIN, database monitoring |

SQL logs do not show the full query plan. Transaction logs do not show whether a `SELECT` used an index. Match the right kind of evidence to the question you are investigating.

## 3. Setting Up the Spring Boot Project

Create a Spring Boot 3.x application with these dependencies:

- Spring Web if you want to invoke endpoints over HTTP.
- Spring Data JPA.
- H2 Database to run the lab locally.
- Spring Boot Test.

Spring Boot 3.x uses Hibernate 6 by default. If a project uses Spring Boot 2.x/Hibernate 5, the bind-parameter logger name differs; see the dedicated note below.

Example Maven dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

No separate Hibernate version needs to be specified when Spring Boot dependency management manages compatible versions.

## 4. Configuring Database and Logging

Create `application.yml`:

~~~yaml
spring:
  datasource:
    url: jdbc:h2:mem:declarative_lab;DB_CLOSE_DELAY=-1
    username: sa
    password:
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: create-drop
    properties:
      hibernate:
        format_sql: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
    org.springframework.transaction.interceptor: TRACE
    org.springframework.orm.jpa.JpaTransactionManager: DEBUG
~~~

In the lab, the bind logger is enabled so you can see parameter values. When running on real data, never leave `TRACE` on long-term because bound values can include emails, tokens, customer details, or secrets.

There is no need to enable `spring.jpa.show-sql` when using the `org.hibernate.SQL` logger. Enabling both typically duplicates SQL logs and hurts readability.

### Loggers by Hibernate Version

| Version | SQL | Bind parameters |
|---|---|---|
| Hibernate 6 | org.hibernate.SQL | org.hibernate.orm.jdbc.bind |
| Hibernate 5 | org.hibernate.SQL | org.hibernate.type.descriptor.sql.BasicBinder |

Category names can change across releases. If logs do not appear, check the actual Hibernate version in the dependency tree and its documentation.

### Enabling Logs on Demand

View SQL only:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
~~~

View SQL and bind parameters in a lab environment:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

View transaction boundaries:

~~~yaml
logging:
  level:
    org.springframework.transaction.interceptor: TRACE
    org.springframework.orm.jpa.JpaTransactionManager: DEBUG
~~~

Categories can be toggled temporarily through logging configuration or protected management endpoints if configured. Never expose log-level mutation endpoints to public networks.

## 5. Creating a Minimal Data Model

Use two entities, `Customer` and `PurchaseOrder`. A many-to-one relationship lets us observe both relational queries and N+1 issues.

~~~java
@Entity
@Table(name = "customer")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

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

Order uses the table name `purchase_order` to avoid clashing with common SQL keywords:

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal total;

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            Customer customer,
            OrderStatus status,
            BigDecimal total) {
        this.customer = customer;
        this.status = status;
        this.total = total;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void markPaid() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException("Order is not pending");
        }
        status = OrderStatus.PAID;
    }
}
~~~

Enum:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

The `version` field is used by Hibernate for optimistic locking. When updating an entity with `@Version`, the SQL `UPDATE` typically checks the old version and increments to the new version. Exact SQL details depend on dialect and mapping.

## 6. Declaring Repositories Three Ways

Repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {

    List<PurchaseOrder>
    findByCustomer_IdAndStatusOrderByIdDesc(
        Long customerId,
        OrderStatus status
    );

    List<PurchaseOrder> findByStatusOrderByIdDesc(OrderStatus status);

    @Query("""
        select p
        from PurchaseOrder p
        where p.customer.id = :customerId
          and p.total >= :minimum
        order by p.id
        """)
    List<PurchaseOrder> findLargeOrders(
        @Param("customerId") Long customerId,
        @Param("minimum") BigDecimal minimum
    );

    @EntityGraph(attributePaths = "customer")
    List<PurchaseOrder> findWithCustomerByStatus(OrderStatus status);
}
~~~

Repository for `Customer`:

~~~java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

Three ways to express queries:

| Approach | Example | Who builds the predicate? |
|---|---|---|
| Derived query | findByCustomer_IdAndStatus... | Spring Data parses the method name |
| JPQL @Query | findLargeOrders | Author writes JPQL; Hibernate translates to SQL |
| Specification | Predicate from CriteriaBuilder | Code builds expression tree via Criteria API |

Derived queries and JPQL are both declarative. We describe conditions and desired results; Spring Data and the JPA provider generate the corresponding SQL.

### Specification for Dynamic Queries

~~~java
public final class PurchaseOrderSpecs {
    private PurchaseOrderSpecs() {}

    public static Specification<PurchaseOrder> forCustomer(Long customerId) {
        return (root, query, cb) ->
            cb.equal(root.get("customer").get("id"), customerId);
    }

    public static Specification<PurchaseOrder> minimumTotal(
            BigDecimal minimum) {
        return (root, query, cb) ->
            cb.greaterThanOrEqualTo(root.get("total"), minimum);
    }
}
~~~

Composing conditions:

~~~java
Specification<PurchaseOrder> spec =
    PurchaseOrderSpecs.forCustomer(customerId)
        .and(PurchaseOrderSpecs.minimumTotal(new BigDecimal("100.00")));

List<PurchaseOrder> result = repository.findAll(spec);
~~~

Hibernate receives the Criteria tree and generates SQL. Observe how the two conditions combine with `AND` and how parameters are bound.

## 7. Seeding Data for the Lab

Create data through repositories so Hibernate generates `INSERT` statements:

~~~java
@Component
class LabDataLoader implements CommandLineRunner {
    private final CustomerRepository customers;
    private final PurchaseOrderRepository orders;

    LabDataLoader(
            CustomerRepository customers,
            PurchaseOrderRepository orders) {
        this.customers = customers;
        this.orders = orders;
    }

    @Override
    public void run(String... args) {
        Customer lan = customers.save(new Customer("Lan"));
        Customer minh = customers.save(new Customer("Minh"));

        orders.saveAll(List.of(
            new PurchaseOrder(lan, OrderStatus.PENDING,
                new BigDecimal("120.00")),
            new PurchaseOrder(lan, OrderStatus.PAID,
                new BigDecimal("250.00")),
            new PurchaseOrder(lan, OrderStatus.PENDING,
                new BigDecimal("80.00")),
            new PurchaseOrder(minh, OrderStatus.PENDING,
                new BigDecimal("175.00"))
        ));
    }
}
~~~

To keep the lab repeatable, use an in-memory database and `create-drop`. Every application start recreates the schema and seeds fresh data.

Watch startup logs: Hibernate emits DDL, followed by `INSERT`s. `IDENTITY` generation may cause `INSERT`s to run immediately to obtain generated IDs; batching and flush timing depend on ID strategy and provider.

## 8. Invoking Derived Queries and Reading Generated SQL

Create an application service:

~~~java
@Service
class OrderQueryService {
    private final PurchaseOrderRepository orders;

    OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public List<PurchaseOrder> pendingOrders(Long customerId) {
        return orders.findByCustomer_IdAndStatusOrderByIdDesc(
            customerId, OrderStatus.PENDING);
    }
}
~~~

`readOnly=true` is a hint allowing the transaction manager/provider to optimize certain read operations; it is not a security boundary or absolute guarantee that all writes are blocked. When writes must be strictly prevented, enforce database privileges, API checks, and explicit guards.

Call the method with Lan's `customerId`. SQL logs may resemble:

~~~sql
select
    p1_0.id,
    p1_0.customer_id,
    p1_0.status,
    p1_0.total,
    p1_0.version
from purchase_order p1_0
where p1_0.customer_id = ?
  and p1_0.status = ?
order by p1_0.id desc
~~~

Alias names, column order, and syntax vary by Hibernate version and dialect. What to verify:

- There is a predicate on `customer_id`.
- There is a predicate on `status`.
- `ORDER BY` sorts by `id` descending.
- Parameters are bound with the expected values.

In Hibernate 6, the bind logger displays lines similar to:

~~~text
binding parameter (1:BIGINT) <- [1]
binding parameter (2:VARCHAR) <- [PENDING]
~~~

This is illustrative. Parameter order depends on the generated query.

### Observation Exercise 1

1. Run the query with Lan's `customerId`.
2. Re-run with Minh's `customerId`.
3. Change status from `PENDING` to `PAID`.
4. Check whether the SQL changes.
5. Check whether bound parameters change while the SQL structure stays identical.

Record the method declaration, SQL, parameters, and returned row count. If the SQL structure differs from expectations, inspect the property path in the method name and relationship mappings.

## 9. Observing JPQL @Query

Invoke `findLargeOrders` with Lan's `customerId` and minimum `100.00`.

JPQL declares entities and properties:

~~~sql
select p
from PurchaseOrder p
where p.customer.id = :customerId
  and p.total >= :minimum
order by p.id
~~~

Hibernate translates it into SQL using physical tables and columns. Illustrative SQL:

~~~sql
select
    p1_0.id,
    p1_0.customer_id,
    p1_0.status,
    p1_0.total,
    p1_0.version
from purchase_order p1_0
where p1_0.customer_id = ?
  and p1_0.total >= ?
order by p1_0.id
~~~

JPQL is not SQL. It references entity `PurchaseOrder` and property `customer.id`; Hibernate maps them to `purchase_order` and `customer_id`.

### Observation Exercise 2

- Change `minimum` from `100.00` to `200.00`.
- Verify query structure stays unchanged while bound values change.
- Remove `ORDER BY` from JPQL in an experimental branch.
- Observe whether SQL contains `ORDER BY`.
- Explain why you must never rely on row order when a query omits `ORDER BY`.

## 10. Observing Specifications and Criteria API

Invoke `findAll` with the composite Specification from Section 6. The expected SQL has two predicates:

~~~sql
select
    p1_0.id,
    p1_0.customer_id,
    p1_0.status,
    p1_0.total,
    p1_0.version
from purchase_order p1_0
where p1_0.customer_id = ?
  and p1_0.total >= ?
~~~

What to observe:

- Specification produces Criteria predicates.
- `.and(...)` becomes an `AND` condition.
- Field paths map to SQL columns.
- Input literals/values are bound via parameters.

Never concatenate user input directly into SQL strings. The Criteria API and parameter binding separate query structure from data values.

### Observation Exercise 3

1. Use only `forCustomer`.
2. Use only `minimumTotal`.
3. Combine two Specifications with `and`.
4. Try combining with `or`.
5. Compare generated SQL and results.

Ask yourself: when adding an `AND` predicate, can the result set ever become larger than the original set? Use the lab data to verify this property.

## 11. Enabling Transaction Logs and Identifying Boundaries

Create a service that updates state:

~~~java
@Service
class OrderCommandService {
    private final PurchaseOrderRepository orders;

    OrderCommandService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void markPaid(Long id) {
        PurchaseOrder order = orders.findById(id)
            .orElseThrow();
        order.markPaid();
        orders.flush();
    }
}
~~~

Call `markPaid` from another bean or via an HTTP controller. Do not invoke a transactional method via self-invocation on the same instance when inspecting proxy behavior.

Transaction logs may show entries similar to:

~~~text
Getting transaction for [OrderCommandService.markPaid]
Creating new transaction with name [OrderCommandService.markPaid]
Opened new EntityManager
Initiating transaction commit
Committing JPA transaction
Closing JPA EntityManager
~~~

These log lines are illustrative, not fixed strings. Logger names and wording depend on Spring version, transaction manager, and log level.
If the method joins an existing transaction, logs may report participating in it rather than creating a new one.

### Observation Exercise 4

- Call `markPaid` on a `PENDING` order.
- Identify the log opening the transaction.
- Locate the `SELECT` loading the entity.
- Locate the `UPDATE` emitted on flush.
- Locate the commit log.
- Call it again on an already `PAID` order and observe the domain error.

`@Transactional` is typically applied via a Spring proxy. When called from another bean, the proxy can open a transaction before entering the method. Direct calls to another method within the same object bypass the proxy, so annotations on internally invoked methods may not open a new transaction.

## 12. Flush Does Not Mean Commit

JPA uses a persistence context to track entities. When a setter or state-mutating method runs, Hibernate usually just marks the entity dirty. The SQL `UPDATE` may be sent later when:

- `EntityManager.flush` is called.
- Transaction commit triggers a flush.
- A query runs under `FlushMode.AUTO` and the provider must synchronize changes so the query reflects current state.

Calling `orders.flush()` in the example forces Hibernate to send SQL before the method finishes. However, flushing does not commit the transaction.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant EM as EntityManager
    participant DB as Database
    App->>EM: Load order
    EM->>DB: SELECT
    DB-->>EM: Row
    App->>EM: markPaid()
    Note over EM: Entity becomes dirty
    App->>EM: flush()
    EM->>DB: UPDATE
    Note over DB: Still inside transaction
    App->>EM: commit()
    EM->>DB: COMMIT
~~~

If an `UPDATE` appears in logs yet the transaction rolls back, the database still restores the previous state. SQL logs only prove a statement was sent; check transaction logs or query state after rollback to confirm whether the change committed.

## 13. Practicing Rollback

Add an experimental method:

~~~java
@Transactional
public void markPaidThenFail(Long id) {
    PurchaseOrder order = orders.findById(id).orElseThrow();
    order.markPaid();
    orders.flush();
    throw new IllegalStateException("rollback demonstration");
}
~~~

Call this method from another bean and catch the exception in the caller. Then open a new transaction to read the order:

~~~java
@Transactional(readOnly = true)
public OrderStatus statusOf(Long id) {
    return orders.findById(id).orElseThrow().getStatus();
}
~~~

Expected outcome: the SQL `UPDATE` was flushed inside the first transaction, yet because the exception went unhandled inside the transaction and is a `RuntimeException`, Spring rolls back by default. Reading in a new transaction shows status is still `PENDING`.

Notes:

- Spring rolls back by default on `RuntimeException` and `Error`.
- Checked exceptions do not trigger automatic rollback by default; configure `rollbackFor` if needed.
- If code catches an exception inside a transactional method without marking rollback-only, the transaction may still commit.
- If a database constraint or SQL error marks the transaction rollback-only, the final commit can fail even if code caught the exception.

### Observation Exercise 5

1. Call `markPaidThenFail`.
2. Confirm `UPDATE` appears.
3. Confirm rollback occurs.
4. Re-read status in a fresh transaction.
5. Try replacing `IllegalStateException` with a declared checked exception and observe the difference.
6. Add `rollbackFor` for that checked exception and re-run.

## 14. REQUIRED and REQUIRES_NEW in Nested Calls

Propagation determines how a new method interacts with an existing transaction.

| Propagation | Common behavior |
|---|---|
| REQUIRED | Join existing transaction; create a new one if none exists |
| REQUIRES_NEW | Suspend existing transaction and open an independent transaction |
| SUPPORTS | Join if present; otherwise run non-transactionally |
| MANDATORY | Require an active transaction |
| NOT_SUPPORTED | Suspend existing transaction and run non-transactionally |
| NEVER | Fail if a transaction is currently active |

Exercise:

1. Create an outer service annotated with `@Transactional`.
2. Create an audit-logging service annotated with `@Transactional(propagation = REQUIRES_NEW)`.
3. Call the audit service, then make the outer service throw a `RuntimeException`.
4. Read back both business data and the audit record.

When both transactions behave as designed, the outer transaction rolls back while the independent audit transaction may have committed. Put the audit service in a separate bean so calls pass through the proxy. Do not call a `REQUIRES_NEW` method via self-invocation and conclude propagation does not work.

`REQUIRES_NEW` can hold a second database connection while the outer transaction stays suspended. Use it deliberately, since small connection pools or deeply nested transactions can exhaust connections.

## 15. Observing N+1 Queries with LAZY Associations

`findByStatusOrderByIdDesc` returns `PurchaseOrder` rows across multiple customers. The `customer` association is declared `LAZY`. If code iterates over results and calls `getCustomer().getName()` for each order, Hibernate may emit a separate `SELECT customer` for each unloaded customer.

Example:

~~~java
@Service
class CustomerNameQueryService {
    private final PurchaseOrderRepository repository;

    CustomerNameQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<String> namesWithLazyLoading() {
        List<PurchaseOrder> result =
            repository.findByStatusOrderByIdDesc(OrderStatus.PENDING);
        return result.stream()
            .map(order -> order.getCustomer().getName())
            .toList();
    }

    @Transactional(readOnly = true)
    public List<String> namesWithEntityGraph() {
        return repository.findWithCustomerByStatus(OrderStatus.PENDING)
            .stream()
            .map(order -> order.getCustomer().getName())
            .toList();
    }

    @Transactional(readOnly = true)
    public List<String> namesWithFetchJoin() {
        return repository.findWithCustomerByStatusFetchJoin(OrderStatus.PENDING)
            .stream()
            .map(order -> order.getCustomer().getName())
            .toList();
    }
}
~~~

With the seeded data, results include orders from both Lan and Minh. The first query loads orders; accessing the `LAZY` customer may trigger extra `SELECT`s for each uninitialized customer. Exact query counts also depend on persistence context and caching.

You can use `@EntityGraph`:

~~~java
@EntityGraph(attributePaths = "customer")
List<PurchaseOrder> findWithCustomerByStatus(OrderStatus status);
~~~

Or use a fetch join in JPQL when appropriate:

~~~java
@Query("""
    select p
    from PurchaseOrder p
    join fetch p.customer
    where p.status = :status
    """)
List<PurchaseOrder> findWithCustomerByStatusFetchJoin(
    @Param("status") OrderStatus status);
~~~

These are two alternatives for the same goal; you can place them under distinct method names to compare within one repository. Run lazy loading, `EntityGraph`, and fetch join inside separate single-transaction calls and count `SELECT` statements. `EntityGraph` or fetch joins may produce SQL joins; exact outcomes depend on mapping, pagination, and provider. With collection fetch joins combined with pagination, test carefully because they can cause duplicate rows or incorrect/inefficient pagination.

## 16. From SQL Logs to Query Plans

SQL logs show which statements were sent. They do not prove which index the database picked, how many rows it estimated, or in what order it executed joins.

To view a query plan, take the corresponding `SELECT` and run `EXPLAIN` on the database:

~~~sql
EXPLAIN
SELECT id, customer_id, status, total
FROM purchase_order
WHERE customer_id = 1
  AND status = 'PENDING'
ORDER BY id DESC;
~~~

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` can be used for read queries on lab data to see actual execution metrics. `ANALYZE` actually runs the statement; never apply it carelessly to DML or queries with side effects.

Inspect details such as:

- Scan type: sequential scan, index scan, or bitmap scan.
- Selected index and indexed columns.
- Estimated rows versus actual rows.
- Rows removed by filter.
- Join algorithm.
- Sort operations.
- Execution time and buffer reads.

A suitable index for the filter might be a composite index on `customer_id` and `status`, though column order depends on workload, selectivity, and `ORDER BY`. Do not create indexes just because a lab query seems slow on a handful of rows.

## 17. Distinguishing Query Time from Transaction Time

A single transaction may include:

- Multiple `SELECT`/`UPDATE` statements.
- CPU processing between statements.
- Waiting on locks or connections.
- Remote service calls if boundaries are misplaced.
- Flush and commit.

The duration of one SQL statement does not equal total transaction duration. When transactions run long, examine gaps between queries and non-database work as well.

Never hold a transaction open while waiting on user input or slow network calls without clear justification. Long transactions hold locks, connections, and snapshots longer than necessary.

## 18. Using a JDBC Proxy When Observing at the JDBC Boundary

Hibernate SQL loggers are helpful, yet sometimes you need to observe statements right at the JDBC boundary—for instance when multiple libraries access the database or when measuring execution times across the `DataSource`.

Libraries like `datasource-proxy` or `P6Spy` can be used in a lab profile to:

- Capture `PreparedStatement`s.
- Capture parameter bindings.
- Measure execution durations.
- Correlate queries with connection or transaction context if configured.

A JDBC proxy does not replace database query plans. It observes JDBC calls; the database still parses, optimizes, caches plans, or executes in its own way.

Enable parameter values only in lab environments with synthetic data. If logs record final SQL with literals substituted inline, the risk of leaking PII/secrets increases even further.

## 19. Tests Can Alter How Transactions Are Observed

Spring Boot test slices such as `@DataJpaTest` normally run each test inside a transaction and roll back afterward. While convenient for test isolation, this can hide real commits seen in production.

If you need to observe commits:

- Use tests without an automatic enclosing test transaction.
- Or explicitly commit/end the test transaction using test transaction APIs.
- Or invoke the use case via its transactional proxy from a test context with no outer test transaction.

Do not rely solely on commit logs from repository calls while the test itself sits inside a framework-managed transaction. The service transaction may simply join the test transaction and skip committing at method end.

### Example Checking a Transaction via Integration Test

~~~java
@SpringBootTest
class OrderTransactionTest {
    @Autowired
    OrderCommandService commands;

    @Autowired
    PurchaseOrderRepository orders;

    @Test
    void commitsPaidStatus() {
        Long id = createPendingOrder();

        commands.markPaid(id);

        assertThat(orders.findById(id).orElseThrow().getStatus())
            .isEqualTo(OrderStatus.PAID);
    }
}
~~~

This test illustrates calling a service through the Spring context. In a real project, prepare independent fixtures and ensure no outer test-level transaction wraps the call if observing real commits.

## 20. Reading Logs as an Event Timeline

When debugging, filter logs by timestamp, thread, and request/correlation ID if the application uses MDC. Then piece together:

1. Request or message initiating the use case.
2. Application service invoked.
3. Transaction proxy opening or joining a transaction.
4. Repository method invoked.
5. Hibernate emitting SQL.
6. JDBC binding parameters.
7. Database returning results or update count.
8. Transaction committing or rolling back.
9. Response returned or event emitted.

SQL logs do not always carry correlation IDs. You can add application logs before and after repository calls; if deeper correlation is needed, use a configured datasource proxy or tracing instrumentation.

Avoid logging inside every getter/setter or every lambda. Log only at meaningful boundaries and avoid altering timing enough to mask race conditions.

## 21. Troubleshooting: Symptoms and Checks

| Symptom | Possible causes | What to check |
|---|---|---|
| No SQL visible | Wrong logger category, query never ran, log level too high | Check Hibernate version and repository invocation |
| SQL visible, parameters missing | Wrong bind logger for Hibernate version or wrong level | Hibernate 6/5 logger category |
| UPDATE appears late | Dirty checking and flushing on commit/query | Find flush or commit boundary |
| UPDATE appears, data unchanged | Transaction rolled back | Check rollback logs and re-read in a new transaction |
| Many similar SELECTs | N+1, repository calls in loops, lazy loading | Count queries per request and inspect relation access |
| Transaction does not open | Bypassed proxy, missing/wrong transaction manager | Check public entry points, bean boundaries, and wiring |
| Transaction opens, never commits | Outer transaction still active or rollback-only | Trace propagation and exceptions |
| Fast locally, slow in production | Data volume, indexes, statistics, locks, or plan differences | EXPLAIN and database metrics |
| Unexpected parameters | Wrong mapping, converter, timezone, or input | Bind logs in lab and inspect value sources |
| Logs leak sensitive data | Bind TRACE or proxy logging inline literals | Disable bind logging, mask values, restrict access |

## 22. Protecting Data While Observing SQL

Bound parameters may contain:

- Emails, phone numbers, addresses.
- Customer IDs or payment details.
- Access tokens, passwords, or secrets.
- Personal or sensitive business data.

Operational rules:

- Enable bind `TRACE` only in lab environments or controlled investigations.
- Prefer seeded synthetic data.
- Never paste raw logs containing secrets into tickets/chat.
- Time-box diagnostic logging and turn it off after investigating.
- Restrict log read permissions and retention windows.
- Apply masking/redaction at the logging layer if needed.
- Avoid logging whole entities via `toString` when they hold sensitive fields.

In production, prefer query counts, latency, error rates, transaction durations, and trace metadata over raw bind values.

## 23. Comprehensive Hands-On Lab

Proceed in order:

### Part A — Declarative Queries

1. Run the derived query for customer Lan and status `PENDING`.
2. Record SQL, bound parameters, and results.
3. Run the JPQL query with a minimum total.
4. Run a Specification with only the customer predicate.
5. Combine Specifications with `AND`, then with `OR`.
6. Compare predicate counts and result sets.

### Part B — Transactions

1. Call `markPaid` for a `PENDING` order.
2. Identify transaction begin and commit.
3. Identify when `UPDATE` is emitted.
4. Call `markPaidThenFail`.
5. Confirm `UPDATE` flushed yet the transaction rolled back.
6. Read status in a new transaction.

### Part C — Performance

1. Run a query fetching multiple orders.
2. Access customer names inside a loop.
3. Count emitted `SELECT`s.
4. Add `@EntityGraph` or a fetch join.
5. Compare query counts and results.
6. Run `EXPLAIN` on the query filtering by customer and status.

### Part D — Recording Evidence

Build a results table:

| Experiment | Declaration | Observed SQL | Transaction | Conclusion |
|---|---|---|---|---|
| Derived query | Method name | Record predicates | Read-only | ... |
| JPQL | @Query | Record joins/filters | Read-only | ... |
| Specification | Criteria tree | Record AND/OR | Read-only | ... |
| Update | Entity transition | UPDATE on flush | Commit | ... |
| Forced failure | Entity transition | UPDATE then rollback | Rollback | ... |
| N+1 | Lazy relationship | Multiple SELECTs | Read-only | ... |

No need to copy entire logs. Pick representative excerpts containing timestamps, SQL, sanitized parameters, and transaction outcomes.

## 24. Post-Lab Analysis Questions

Answer these questions:

1. How do derived queries, JPQL, and Specifications differ?
2. Why is JPQL not SQL?
3. Where does Hibernate obtain metadata to map properties to tables/columns?
4. Why can query structure stay constant while bound parameters vary?
5. When does Hibernate flush dirty entities?
6. Why does flushing not mean committing?
7. Why can an `UPDATE` appearing in logs still be rolled back?
8. Through what mechanism does Spring apply `@Transactional`?
9. Why can self-invocation stop a transaction annotation from behaving as expected?
10. How do `REQUIRED` and `REQUIRES_NEW` differ?
11. Why is `readOnly=true` not an absolute guarantee against writes?
12. How do you distinguish N+1 from a single query with multiple joins?
13. What does an SQL log reveal, and what does it hide about a query plan?
14. When should `EXPLAIN ANALYZE` be used?
15. Why is leaving bind-parameter `TRACE` always on unsuitable for production?

## 25. Extension: Comparing Declarative Queries with Hand-Written SQL

Pick the same query filtering orders by customer, status, and minimum total. Write one version in JPQL/Specification and one directly in SQL in a database console.

Compare:

- Are predicates and operators equivalent?
- Is null semantics identical?
- Are duplicate and ordering behaviors identical?
- Are bound types compatible?
- Do query plans and index usage differ?
- Does the ORM load extra unnecessary columns or relationships?

Never conclude two approaches are equivalent just because they return the same set on a small fixture. Test `NULL`s, duplicates, boundary values, and larger datasets.

## 26. Connection to Declarative Programming

Spring Data JPA and Spring transactions illustrate two forms of declaration:

| Declaration | What is described | Engine/framework execution |
|---|---|---|
| Derived repository method | Filter, sort, and projection conditions | Spring Data parses method and builds query |
| JPQL @Query | Query over entities/properties | Hibernate translates to SQL |
| Specification | Composable predicate tree | Criteria API and Hibernate generate SQL |
| @Transactional | Transaction boundary and policy | Spring proxy and transaction manager |
| Entity state change | Desired domain state | Persistence context detects dirty state and flushes |

Authors describe conditions and boundaries. The framework decides exact SQL, flush timing, and transaction management using metadata and runtime context. Observing logs verifies how the engine interpreted declarations; `EXPLAIN` and database metrics reveal the underlying execution steps.

## 27. Checklist When Investigating Queries or Transactions in Spring

Before drawing conclusions, verify:

1. Which Spring Boot and Hibernate versions are running?
2. Which repository method, JPQL, or Specification was called?
3. Is the SQL logger enabled under the right category?
4. Does the bind logger match the Hibernate version?
5. Does SQL have the expected predicates, joins, and `ORDER BY`?
6. Do parameters have expected types and values?
7. Was the transaction opened through a Spring proxy?
8. Is the method starting a new transaction or joining an existing one?
9. Did flushing occur before commit?
10. Was the final outcome commit or rollback?
11. Is there lazy loading or N+1?
12. Does the query plan use an appropriate index?
13. Are there lock waits or abnormal transaction durations?
14. Do logs expose personal data or secrets?
15. Was diagnostic logging turned back off after completion?

## 28. Capstone Challenge

An endpoint finds `PENDING` orders with totals above 100 for a customer. It returns customer names and totals. Another endpoint marks an order `PAID` and publishes an `OrderPaid` event.

Implement the following:

- Write both a derived query and a Specification for the search endpoint.
- Observe SQL and bound parameters.
- Add customer fetching to prevent N+1.
- Inspect the query plan with `EXPLAIN`.
- Place `@Transactional(readOnly = true)` on the read use case.
- Place a transaction on the state-update use case.
- Observe `UPDATE`, flush, and commit.
- Intentionally throw a `RuntimeException` after flush to verify rollback.
- Write `OrderPaid` to an outbox table in the same transaction as the order update.
- Distinguish SQL logs, transaction logs, and event publisher logs.
- Disable bind `TRACE` and verify logs no longer contain sensitive data.

Explain why events must not be published before the order-saving transaction commits successfully, and why an outbox bridges database state and event publishing more reliably.

Observing queries and transactions generated from declarations verifies the boundary between specification and execution. Knowing how to read SQL, bind parameters, flushes, commits, rollbacks, and query plans lets you explain Spring's behavior with concrete evidence, uncover performance bottlenecks, and debug without exposing system data.
