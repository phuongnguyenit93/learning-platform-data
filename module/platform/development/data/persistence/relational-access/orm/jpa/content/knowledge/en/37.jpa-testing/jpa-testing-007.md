# Testing JPQL, Criteria, DTOs, and Native SQL

With JPA, a query that **runs** is not necessarily **correct**. It might return missing records, duplicate an Order due to a `JOIN` on a collection, miscount during pagination, change ordering when rows share the same creation date, work on H2 yet fail on PostgreSQL, or return a DTO with fields violating the API contract.

Four query styles commonly appear in a Java persistence system:

- **JPQL**: querying via entity names, properties, and relationships of the object model.
- **Criteria API**: constructing query structures programmatically with Java objects, often for dynamic filtering/sorting.
- **DTO projection**: selecting only needed columns and mapping them directly into a dedicated return type.
- **Native SQL**: querying tables, columns, syntax, and database-specific features directly.

The lesson **"Testing JPQL, Criteria, DTOs, and Native SQL"** belongs to the **JPA Testing** chapter of the **Data Persistence Relational Access ORM JPA** module. The goal is building a sufficiently thorough testing workflow to guarantee **accurate data, accurate cardinality, proper authorization, clear transaction boundaries, and target database dialect compatibility**.

> **Principle:** Never assert merely that a query throws no exception or returns a non-empty list. Verify **which records appear, which records must not appear, exact counts, values, ordering, projection types, behavior after flush/clear, and execution against the target database**.

---

## 1. Why Test JPA Queries?

A repository method:

```java
List<PurchaseOrder> findPaidOrders();
```

may work fine on three simple rows yet still break when:

- Two tenants share the database.
- An Order has multiple OrderLines.
- A Customer is soft-deleted.
- `status` is an enum rather than an arbitrary string.
- `totalAmount` is a high-precision `BigDecimal`.
- Date boundaries are half-open intervals `[from, to)`.
- Data was modified in the persistence context without flushing.
- Queries hit a cache or an EntityManager holding stale managed state.
- The real database differs from H2 in functions, dialect, or collation.
- A non-unique sort field causes unstable pagination.

Tests must construct **counterexample datasets**: including rows that a buggy query would wrongly return, rather than datasets where every query trivially passes.

## 2. Four Layers to Verify

| Layer | Question |
|---|---|
| **Syntax and mapping** | Do JPQL/Criteria use valid entities/properties, and does native SQL match tables/columns and dialect? |
| **Semantics** | Are filtering, joins, grouping, nulls, distinctness, sorting, and paging accurate? |
| **Persistence** | Are flushing, transaction isolation, managed entities, dirty checking, and projections handled properly? |
| **Security/operations** | Are tenant guards, field authorization, query cost, SQL statement counts, and schema migrations verified? |

A unit test mocking `EntityManager` can check orchestration, yet **cannot prove JPQL executes accurately on the database**.

## 3. Data Access Test Pyramid

```mermaid
flowchart TB
    A[Pure Java unit tests: parsers, filter rules, DTO mapping]
    B[Repository integration: EntityManager + DB]
    C[Database dialect tests: native SQL, constraints, indexes]
    D[Service/API integration: transaction + authorization]
    A --> B
    B --> C
    C --> D
```

Each layer complements the others:

- **Unit tests:** validate inputs, map sort/filter names, transform domain objects without a DB.
- **JPA integration tests:** run real queries through EntityManager/provider/database.
- **Dialect tests:** execute against the same DBMS and migrated schema as production.
- **End-to-end tests:** confirm HTTP/service + security policies + DTOs cannot be bypassed.

Testing JPQL requires **at least an environment capable of running real JPA queries**.

## 4. Comparing Testing Goals Across the Four Query Styles

| Style | Characteristic assertions | Notable risks |
|---|---|---|
| JPQL | Entity/property paths, joins, aggregations, filters, sorting | Joins duplicating rows; nulls; constructor grammar |
| Criteria | Predicate trees, AND/OR grouping, dynamic sorting, counts | Wrong root, broken grouping, expression types |
| DTO projection | Field order/types/aliases, nulls and precision, no leaked fields | Constructor mismatches; swapped positions |
| Native SQL | Column names, aliases, result mappings, dialect, CTE/windows | DBMS differences; scalar types; cache/L1; SQL injection |
| All four | Tenancy, pagination, transactions, concurrency, performance | Wrong data despite query succeeding |

---

## 5. A Consistent Domain Model Throughout

Suppose the system contains:

```text
Tenant
  ├── Customer
  └── PurchaseOrder
        ├── Customer (many-to-one)
        └── OrderLine (one-to-many)
```

Each Order has:

- `id`: identifier.
- `tenantId`: owner tenant.
- `status`: NEW, PAID, CANCELLED.
- `totalAmount`: BigDecimal.
- `createdAt`: Instant.
- `deletedAt`: soft-delete timestamp or NULL.
- `customer`: association.
- `lines`: collection.
- `version`: optimistic locking.

We will test identical data semantics using JPQL, Criteria, DTO projections, and native SQL.

## 6. Customer Entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public Customer(Long id, String tenantId, String name) {
        this.id = id;
        this.tenantId = tenantId;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getName() { return name; }
}
```

In production, database constraints are required to guarantee association tenant alignment. The mappings below focus on query testing rather than representing complete security/schema designs.

## 7. PurchaseOrder Entity

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            Long id,
            String tenantId,
            OrderStatus status,
            BigDecimal totalAmount,
            Instant createdAt,
            Customer customer) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
        this.totalAmount = totalAmount;
        this.createdAt = createdAt;
        this.customer = customer;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }

    public void markDeleted(Instant when) {
        this.deletedAt = when;
    }

    public void changeTotal(BigDecimal value) {
        this.totalAmount = value;
    }
}
```

## 8. OrderLine Entity and Enum

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(
            Long id,
            String tenantId,
            PurchaseOrder order,
            String sku,
            int quantity) {
        this.id = id;
        this.tenantId = tenantId;
        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
    }
}
```

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

In shared-table production systems, `OrderLine.tenant_id` must align with its parent Order's tenant; composite foreign keys in migrations can enforce this. `@JoinColumn(order_id)` alone as shown here does not provide that guarantee.

## 9. Minimal Dataset That Distinguishes Right Queries from Wrong Ones

Fixture design:

| ID | Tenant | Customer | Status | Total | CreatedAt | Lines |
|---|---|---|---|---:|---|---:|
| 101 | ACME | Alice | NEW | 100.00 | 2026-01-01T10:00Z | 2 |
| 102 | ACME | Alice | PAID | 200.00 | 2026-01-02T10:00Z | 1 |
| 103 | ACME | Bob | PAID | 150.00 | 2026-01-02T10:00Z | 0 |
| 104 | ACME | Bob | CANCELLED | 50.00 | 2026-01-03T10:00Z | 1 |
| 201 | BETA | Carol | PAID | 900.00 | 2026-01-02T10:00Z | 1 |

Deliberate characteristics:

- Includes a BETA tenant row matching the PAID filter: catches missing tenant predicates.
- Includes two Orders with identical `createdAt`: catches broken sort tie-breakers.
- Includes Orders with 0, 1, and 2 Lines: catches join duplication.
- Includes multiple customers and statuses: verifies grouping and associations.
- Includes `BigDecimal` values with fractional cents.
- Supports adding an Order with `deletedAt != null` to verify soft deletes.

Never seed just a single row per query; many bugs still accidentally return one expected row.

## 10. Seeding Fixtures Deterministically

A setup helper creates Customers before Orders and then OrderLines:

```java
void seed(EntityManager em) {
    Customer alice = new Customer(1L, "ACME", "Alice");
    Customer bob   = new Customer(2L, "ACME", "Bob");
    Customer carol = new Customer(3L, "BETA", "Carol");

    em.persist(alice);
    em.persist(bob);
    em.persist(carol);

    PurchaseOrder o101 = new PurchaseOrder(
        101L, "ACME", OrderStatus.NEW,
        new BigDecimal("100.00"),
        Instant.parse("2026-01-01T10:00:00Z"),
        alice
    );

    PurchaseOrder o102 = new PurchaseOrder(
        102L, "ACME", OrderStatus.PAID,
        new BigDecimal("200.00"),
        Instant.parse("2026-01-02T10:00:00Z"),
        alice
    );

    PurchaseOrder o103 = new PurchaseOrder(
        103L, "ACME", OrderStatus.PAID,
        new BigDecimal("150.00"),
        Instant.parse("2026-01-02T10:00:00Z"),
        bob
    );

    PurchaseOrder o104 = new PurchaseOrder(
        104L, "ACME", OrderStatus.CANCELLED,
        new BigDecimal("50.00"),
        Instant.parse("2026-01-03T10:00:00Z"),
        bob
    );

    PurchaseOrder o201 = new PurchaseOrder(
        201L, "BETA", OrderStatus.PAID,
        new BigDecimal("900.00"),
        Instant.parse("2026-01-02T10:00:00Z"),
        carol
    );

    for (PurchaseOrder order :
            List.of(o101, o102, o103, o104, o201)) {
        em.persist(order);
    }

    em.persist(new OrderLine(
        1001L, "ACME", o101, "SKU-A", 1
    ));
    em.persist(new OrderLine(
        1002L, "ACME", o101, "SKU-B", 2
    ));
    em.persist(new OrderLine(
        1003L, "ACME", o102, "SKU-C", 1
    ));
    em.persist(new OrderLine(
        1004L, "ACME", o104, "SKU-D", 1
    ));
    em.persist(new OrderLine(
        2001L, "BETA", o201, "SKU-Z", 3
    ));
}
```

Add imports for `java.util.List`, `java.math.BigDecimal`, and `java.time.Instant` when compiling. Tests needing soft deletes can call `o104.markDeleted(...)` prior to flush or add dedicated fixtures.

**Fixtures with fixed IDs** keep tests clear, yet require resetting database state between tests to avoid primary key conflicts.

---

## 11. Selecting the Test Environment

Common choices:

1. **JPA tests with an embedded DB:** fast and convenient for portable queries and basic mappings.
2. **Testcontainers with target DBMS:** ideal for PostgreSQL/MySQL-specific SQL, constraints, transaction behaviors, and data types.
3. **Migration-applied integration environment:** tests schema versions, indexes, privileges, RLS, triggers, and stored procedures.
4. **Full application/API tests:** verifies authorization, endpoint DTOs, transaction boundaries, and serialization.

Docker is unnecessary for every unit test. Still, native SQL features or dialect-sensitive behaviors **must be tested on the corresponding database**.

## 12. Why H2 Cannot Fully Replace PostgreSQL

A test can pass on H2 yet fail on PostgreSQL because of differences in:

- SQL grammar.
- UUID/JSONB/ARRAY types.
- `ILIKE`, `DISTINCT ON`, window, or CTE semantics.
- Collation and NULL ordering.
- Date/time precision and timezones.
- Transaction isolation, locking, deadlocks, and error states.
- Aggregate return types in native queries.
- Indexes, query planner, RLS, and function behavior.

H2 is suited for fast, tightly scoped tests, not proving native PostgreSQL queries uphold production semantics.

## 13. Spring Boot @DataJpaTest

With Spring Boot, repository slice tests can use:

```java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    private TestEntityManager testEntityManager;

    @Test
    void canPersistOrder() {
        // ...
    }
}
```

`@DataJpaTest` normally:

- Configures the subset of JPA/repositories/components needed for data-layer testing.
- Runs transactional tests by default and rolls back after each test.
- May automatically replace the datasource with an embedded DB depending on configuration/dependencies.
- Does not load all service/controller beans by default.
- Can combine with Testcontainers and migration configurations.

Always confirm **which database is actually used by the test**, rather than relying on the annotation name.

## 14. Testcontainers with PostgreSQL

Spring Boot / JUnit 5 example:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderJpaPostgresTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @PersistenceContext
    EntityManager em;

    @BeforeEach
    void setUp() {
        seed(em);
        em.flush();
        em.clear();
    }

    @Test
    void queryRunsOnPostgres() {
        // ...
    }
}
```

This is a skeleton; include matching dependencies and imports for JUnit 5, Spring Boot Test, Spring Testcontainers integration if used, Testcontainers PostgreSQL, and JDBC drivers. The image tag illustrates a PostgreSQL version; ideally pin the version matching production and update via project processes.

The container must genuinely start in the test environment. If Docker / a compatible runtime is missing, tests should report an environment dependency rather than silently switching DBs.

## 15. Creating Schemas via Migrations vs. Hibernate DDL

These serve two different purposes.

**Quick mapping/query tests:**

```properties
spring.jpa.hibernate.ddl-auto=create-drop
```

is convenient for ad-hoc tests, yet does not verify production schema migrations.

**Physical schema and native SQL tests:**

- Execute Flyway/Liquibase migrations identically to production.
- Use `ddl-auto=validate` or equivalent to verify ORM mappings match the schema.
- Never let Hibernate auto-generate a "permissive" schema differing from real migrations.
- Verify indexes, constraints, views, triggers, and RLS if applicable.

Choose one owner; do not enable `create-drop` and migrations simultaneously such that one overwrites the other's schema.

## 16. Never Share State Across Tests

If every test seeds fixed IDs, the database must start clean.

Approaches:

- Spring transactional rollback per test.
- Dependency-ordered SQL cleanup.
- Dedicated database/schema per test suite.
- Isolated Testcontainers instance.
- Transactionally inserted and cleaned test fixtures.

Never let test A depend on running before test B. Using `@TestMethodOrder` to pass tests via shared state hides isolation bugs.

## 17. EntityManager Is Not Thread-Safe

Never share one `EntityManager` instance across concurrent worker threads. For concurrency/locking tests, allocate a separate EntityManager/transaction per thread or call proxied services with proper transaction management.

A test with two readers/writers is meaningful only when **two persistence contexts** and coordinated transaction boundaries truly exist.

---

## 18. Why Use flush() and clear()?

`em.persist(order)` puts the entity into the persistence context, yet SQL INSERT might not run immediately.

`em.flush()` forces synchronization of pending changes to the database within the current transaction.

`em.clear()` detaches all managed entities, forcing subsequent queries to hydrate from the database/provider/cache rather than returning the exact managed object from L1.

Pattern:

```java
seed(em);
em.flush();
em.clear();

List<PurchaseOrder> rows = queryOrders(em);
```

Keep in mind:

- **Flush is not commit**; the transaction can still roll back.
- **Clear does not flush**; unflushed pending changes may be lost.
- **Clear does not evict L2/query caches**.
- **Clear does not alter transaction isolation**; external commits remain invisible if snapshot isolation disallows them.

## 19. Tests Without clear Can Produce False Positives

Example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class, 101L
);

order.changeTotal(new BigDecimal("300.00"));

PurchaseOrder reread = em.find(
    PurchaseOrder.class, 101L
);

assertSame(order, reread);
assertEquals(
    new BigDecimal("300.00"),
    reread.getTotalAmount()
);
```

This test only proves the managed object holds the new value, **not that SQL UPDATE ran or the DB stored it**.

To verify DB state:

```java
em.flush();
em.clear();

PurchaseOrder persisted = em.find(
    PurchaseOrder.class, 101L
);
assertEquals(
    0,
    new BigDecimal("300.00").compareTo(
        persisted.getTotalAmount()
    )
);
```

For assertions regarding **actual commits**, finish the transaction and read in a fresh transaction.

## 20. Transactional Rollback Tests Mask Commit-Time Bugs

Spring test:

```java
@DataJpaTest
@Transactional
class MyJpaTest { ... }
```

normally rolls back after the test. Bugs surfacing only at database commit or interceptor completion remain unseen unless the test executes a genuine commit.

For requirements like deferred constraints, `UnexpectedRollbackException`, after-commit events, or transaction completion:

- Test through a service entrypoint owning a real transaction boundary.
- Omit the outer test transaction on the test method, or manage transactions explicitly.
- When using Spring `TestTransaction`, understand `start`/`end`/`flagForCommit`.
- Read the DB in a fresh transaction.
- Never equate `flush()` with `commit()`.

## 21. Where Should Seed Data Live?

Options include:

- `@BeforeEach` + EntityManager.
- `@Sql` with SQL scripts.
- Reusable fixture builders.
- Repository methods.
- Test-specific factory helpers.

Pragmatic rule:

- When testing **JPA mappings/queries**, seeding via JPA keeps fixtures readable.
- When testing **database constraints/native SQL/migrations**, seeding via independent SQL catches missing mappings/constraints.
- When testing **migration compatibility**, run migrations and seed legacy/new data variants.

Do not let fixture builders auto-correct malformed data that negative tests intentionally preserve.

---

# Part I — Testing JPQL

## 22. JPQL Uses Entities and Properties, Not Tables and Columns

JPQL:

```jpql
select o
from PurchaseOrder o
where o.tenantId = :tenant
  and o.status = :status
order by o.createdAt desc, o.id asc
```

Corresponding SQL might resemble:

```sql
SELECT ...
FROM purchase_orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, id ASC;
```

Tests verify the generated SQL returns exact expected data, not necessarily matching every byte of the SQL string, since Hibernate/providers may alter aliases and join order.

## 23. Testing JPQL Filters by Tenant and Status

```java
@Test
void jpqlFiltersPaidOrdersWithinTenant() {
    List<Long> ids = em.createQuery(
        """
        select o.id
        from PurchaseOrder o
        where o.tenantId = :tenant
          and o.status = :status
        order by o.id asc
        """,
        Long.class
    )
    .setParameter("tenant", "ACME")
    .setParameter("status", OrderStatus.PAID)
    .getResultList();

    assertEquals(List.of(102L, 103L), ids);
}
```

Key points:

- `Order#201` belongs to BETA and is also PAID, so forgetting the tenant filter fails the test.
- `Order#101` NEW and `Order#104` CANCELLED must not appear.
- Assert **exact IDs**, not merely `size == 2`.

## 24. Negative Assertions Protect Data

In addition to the expected list:

```java
assertFalse(ids.contains(201L));
```

makes test intent even clearer. Exact equality against a sorted list already covers this case.

For API security, also test that a BETA actor querying `Order#101` gets unauthorized or not-found per policy. Testing repository queries alone does not replace service authorization tests.

## 25. Named Parameters and Type Binding

```java
.setParameter("status", OrderStatus.PAID)
```

uses an enum rather than string concatenation:

```java
"where o.status = '" + statusFromRequest + "'"
```

Tests for text filters should include inputs with special characters to confirm values bind safely.

**Parameter binding protects values**, yet does not guard dynamic JPQL property names, sort directions, or arbitrary fragments. Those structures require a server-side allowlist.

## 26. Testing Half-Open Time Intervals

Find Orders created from Jan 2 up to before Jan 3:

```java
Instant from = Instant.parse(
    "2026-01-02T00:00:00Z"
);
Instant before = Instant.parse(
    "2026-01-03T00:00:00Z"
);

List<Long> ids = em.createQuery(
    """
    select o.id from PurchaseOrder o
    where o.tenantId = :tenant
      and o.createdAt >= :from
      and o.createdAt < :before
    order by o.id
    """,
    Long.class
)
.setParameter("tenant", "ACME")
.setParameter("from", from)
.setParameter("before", before)
.getResultList();

assertEquals(List.of(102L, 103L), ids);
```

**Half-open intervals `[from, before)`** avoid bugs from representing "end of day" as `23:59:59.999` when DB precision exceeds milliseconds.

Test exact boundaries: timestamps equal to `from` must be included; timestamps equal to `before` must be excluded.

## 27. Testing Null Semantics

SQL/JPQL uses three-valued logic for NULL.

Wrong when filtering non-soft-deleted Orders:

```jpql
where o.deletedAt = :nothing
```

and binding `null`; that is not portably equivalent to `IS NULL`.

Right:

```jpql
where o.deletedAt is null
```

Tests should include at least one soft-deleted Order and one active Order sharing the same status/tenant to ensure soft-deleted rows never leak.

## 28. Testing Many-to-One JOINs

```java
List<Long> ids = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    join o.customer c
    where o.tenantId = :tenant
      and c.name = :name
    order by o.id
    """,
    Long.class
)
.setParameter("tenant", "ACME")
.setParameter("name", "Alice")
.getResultList();

assertEquals(List.of(101L, 102L), ids);
```

Additional cases to test:

- Orders without a Customer if mapping permits.
- INNER JOIN vs. LEFT JOIN.
- Identical Customer names across tenants.
- Joins to associations subject to ownership or soft-delete constraints.

A syntactically valid JPA join is still unsafe if a Customer association can link across tenants in the database.

## 29. Testing LEFT JOIN vs. INNER JOIN

If an Order has `customer == null`, query:

```jpql
select o from PurchaseOrder o left join o.customer c
```

preserves the Order without a Customer. Conversely:

```jpql
join o.customer c
```

excludes that Order.

Tests must seed a row with a NULL association to tell them apart. If all fixtures always have a Customer, `LEFT` and `INNER` return identical results and miss the bug.

## 30. To-Many JOINs Easily Duplicate Roots

`Order#101` has two Lines.

```jpql
select o.id
from PurchaseOrder o
join o.lines l
where o.id = 101
```

can produce two rows with ID 101 (depending on selection/distinct).

Tests must distinguish:

- **Join rows**: each matching OrderLine yields a row.
- **Root entities**: one logical PurchaseOrder is one entity.
- `distinct` has different semantics when projecting multiple columns.
- Paginated queries over joins can yield duplicate or misaligned pages.

When a use case only needs "Orders having at least one matching Line," `EXISTS` usually expresses clearer semantics.

## 31. EXISTS for To-Many Filtering

```java
List<Long> ids = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.tenantId = :tenant
      and exists (
          select l.id
          from OrderLine l
          where l.order = o
            and l.sku = :sku
      )
    order by o.id
    """,
    Long.class
)
.setParameter("tenant", "ACME")
.setParameter("sku", "SKU-A")
.getResultList();

assertEquals(List.of(101L), ids);
```

Also test an Order with **two Lines sharing the same SKU** to confirm the Order appears only once.

Do not reflexively convert `JOIN` to `DISTINCT` by habit; check query plans and business condition semantics.

## 32. Aggregate COUNT and COUNT DISTINCT

A query:

```jpql
select count(o)
from PurchaseOrder o
join o.lines l
where o.tenantId = :tenant
```

counts **join rows** semantically, not necessarily Orders.

To count Orders with at least one Line:

```jpql
select count(distinct o.id)
from PurchaseOrder o
join o.lines l
where o.tenantId = :tenant
```

Test dataset:

- Order#101 has 2 Lines.
- Order#102 has 1.
- Order#103 has 0.
- Order#104 has 1.

Expected:

- ACME join row COUNT = 4.
- COUNT DISTINCT Orders with Lines = 3.
- Total ACME Orders COUNT = 4.

These three counts **differ** and must never be confused.

## 33. SUM and BigDecimal Types

```java
BigDecimal totalPaid = em.createQuery(
    """
    select sum(o.totalAmount)
    from PurchaseOrder o
    where o.tenantId = :tenant
      and o.status = :status
    """,
    BigDecimal.class
)
.setParameter("tenant", "ACME")
.setParameter("status", OrderStatus.PAID)
.getSingleResult();

assertEquals(
    0,
    new BigDecimal("350.00").compareTo(totalPaid)
);
```

Sum is `200.00 + 150.00 = 350.00`, excluding BETA's 900.

Use `compareTo()` when comparing Decimal values independently of scale (`350.0` and `350.00` differ under `equals`). If scale is part of the contract, assert scale separately.

## 34. SUM on an Empty Set Can Return NULL

SQL aggregate `SUM` over zero rows normally returns NULL; `COUNT` returns 0.

Example:

```jpql
select sum(o.totalAmount)
from PurchaseOrder o
where o.tenantId = :tenant
  and o.status = :status
```

When no Orders match:

```java
BigDecimal value = query.getSingleResult();
// value may be null.
```

You can use `coalesce` with a compatible expression type:

```jpql
select coalesce(sum(o.totalAmount), :zero)
from PurchaseOrder o
where o.tenantId = :tenant
```

Test empty datasets rather than assuming every tenant always has Orders.

## 35. GROUP BY and HAVING

Counting Orders by status:

```jpql
select o.status, count(o)
from PurchaseOrder o
where o.tenantId = :tenant
group by o.status
```

Expected ACME map:

```text
NEW       → 1
PAID      → 2
CANCELLED → 1
```

With `HAVING count(o) >= 2`, only `PAID` appears.

Never assert group result ordering without an `ORDER BY`. Convert results into a map or add explicit `ORDER BY`.

## 36. LIKE and Wildcard Semantics

Searching Customers whose names contain literal `%` or `_`:

- `%` and `_` are LIKE wildcards, not ordinary characters.
- Parameter binding prevents SQL injection yet **does not escape wildcard semantics**.
- If the API provides literal substring search, escape the pattern and specify an escape character.
- Test `%`, `_`, backslashes, Unicode, empty strings, and keyword lengths.

Across databases, case-insensitive matching and collations vary. Test Vietnamese diacritics/accents on the target DB when required by product contracts.

## 37. DISTINCT with Entities vs. Scalar Projections

```jpql
select distinct o
from PurchaseOrder o
join o.lines l
where o.tenantId = :tenant
```

differs from:

```jpql
select distinct o.id, l.sku
from PurchaseOrder o
join o.lines l
where o.tenantId = :tenant
```

The second query deduplicates by **(Order ID, SKU)** pairs, so a single Order can still produce multiple rows. Never assume `DISTINCT` yields one row per Order across arbitrary projections.

Tests must assert the **cardinality of the exact result structure expected by business rules**.

## 38. JPQL ORDER BY and Pagination

```java
List<Long> ids = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.tenantId = :tenant
    order by o.createdAt desc, o.id asc
    """,
    Long.class
)
.setParameter("tenant", "ACME")
.setFirstResult(0)
.setMaxResults(2)
.getResultList();

assertEquals(List.of(104L, 102L), ids);
```

In the fixture:

- Order#104 from Jan 3 comes first.
- Orders #102/#103 share Jan 2; `id asc` puts #102 before #103.

Adding a unique tie-breaker stabilizes tests, though it does not prevent drift if rows mutate between page requests.

## 39. Testing Page 2 and Count Separately

With `pageSize=2` and order `createdAt desc, id asc`:

```text
Page 0: [104, 102]
Page 1: [103, 101]
```

Assert both pages and total count = 4.

Count queries **do not need `ORDER BY`**, yet must enforce identical tenant/filter semantics. With collection joins, consider `count(distinct o.id)` or `EXISTS`.

## 40. ORDER BY Without a Tie-Breaker Is Insufficient

A test checking only:

```text
Sort createdAt DESC
```

may pass by accident if the DB returns rows in ascending ID order, yet SQL makes no ordering guarantees for rows sharing the same timestamp.

Tests should seed **at least two rows with identical sort keys** and require a deterministic tie-breaker such as `ORDER BY createdAt DESC, id ASC`.

## 41. JPQL Update/Delete Has Different Semantics from SELECT

Bulk JPQL:

```java
int updated = em.createQuery(
    """
    update PurchaseOrder o
    set o.status = :newStatus
    where o.tenantId = :tenant
      and o.status = :oldStatus
    """
)
.setParameter("newStatus", OrderStatus.CANCELLED)
.setParameter("oldStatus", OrderStatus.NEW)
.setParameter("tenant", "ACME")
.executeUpdate();
```

Tests should verify:

- Affected row count matches expectations (1 in the fixture).
- BETA remains untouched.
- Already-loaded managed entities can become stale.
- Bulk DML skips per-entity callbacks and does not auto-increment `@Version` per managed lifecycle.
- If contracts require version/audit timestamps, set them explicitly or switch strategies.

Flush pending changes before bulk DML if needed, and `clear()` / open a fresh context before asserting persisted state.

---

# Part II — Testing the Criteria API

## 42. What Problem Does the Criteria API Solve?

The Criteria API helps build queries with many optional filters without concatenating JPQL strings.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);
```

Even using Java objects, Criteria queries can still go wrong in:

- AND/OR precedence.
- Wrong field/property names.
- Reusing Roots/Predicates from another query.
- Sorting on un-allowlisted fields.
- Collection joins duplicating rows.
- Incorrect count queries.
- Wrong Date/Decimal comparison types.
- Missing tenant predicates.

Hence **Criteria requires integration tests verifying results**, not merely unit tests verifying builder methods were called.

## 43. Testing Basic Criteria Filters

```java
@Test
void criteriaFiltersByTenantAndStatus() {
    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<Long> cq =
        cb.createQuery(Long.class);

    Root<PurchaseOrder> o =
        cq.from(PurchaseOrder.class);

    cq.select(o.get("id"));

    cq.where(cb.and(
        cb.equal(o.get("tenantId"), "ACME"),
        cb.equal(o.get("status"), OrderStatus.PAID)
    ));

    cq.orderBy(cb.asc(o.get("id")));

    List<Long> ids = em.createQuery(cq)
        .getResultList();

    assertEquals(List.of(102L, 103L), ids);
}
```

Semantically identical to the earlier JPQL test. You can use the **same expected IDs** to compare semantics, while keeping real query code tested independently.

## 44. Path Types in Criteria

When comparing timestamps:

```java
Path<Instant> createdAt =
    root.get("createdAt");
```

or:

```java
Path<Instant> createdAt =
    root.<Instant>get("createdAt");
```

This lets `greaterThanOrEqualTo` accept the matching `Comparable` type.

With a generated static metamodel:

```java
Path<Instant> createdAt =
    root.get(PurchaseOrder_.createdAt);
```

reduces string typos. Metamodels do not validate client filter/sort permissions; allowlists remain mandatory.

## 45. Dynamic Filtering with Typed Parsed Values

A typed request:

```java
public record OrderFilter(
    OrderStatus status,
    Instant from,
    Instant before,
    BigDecimal minTotal
) {}
```

Criteria predicate builder:

```java
static List<Predicate> predicates(
        CriteriaBuilder cb,
        Root<PurchaseOrder> o,
        String trustedTenant,
        OrderFilter filter) {

    List<Predicate> p = new ArrayList<>();

    p.add(cb.equal(
        o.get("tenantId"), trustedTenant
    ));
    p.add(cb.isNull(o.get("deletedAt")));

    if (filter.status() != null) {
        p.add(cb.equal(
            o.get("status"), filter.status()
        ));
    }

    if (filter.from() != null) {
        p.add(cb.greaterThanOrEqualTo(
            o.<Instant>get("createdAt"),
            filter.from()
        ));
    }

    if (filter.before() != null) {
        p.add(cb.lessThan(
            o.<Instant>get("createdAt"),
            filter.before()
        ));
    }

    if (filter.minTotal() != null) {
        p.add(cb.greaterThanOrEqualTo(
            o.<BigDecimal>get("totalAmount"),
            filter.minTotal()
        ));
    }

    return p;
}
```

Test combinations: no filters, status only, from/before, minTotal, all combined, and empty ranges.

## 46. Test Suite for Optional Filters

| Case | Filter | Expected ACME IDs |
|---|---|---|
| No extra filters | none | 101,102,103,104 |
| status=PAID | status | 102,103 |
| minTotal=150 | total | 102,103 |
| createdAt Jan 2 | from/before | 102,103 |
| status=PAID & minTotal=200 | combined | 102 |
| status=CANCELLED & minTotal=100 | combined | None |
| tenant=BETA, status=PAID | different tenant | 201 |

When testing soft deletes, expected IDs must exclude deleted rows per policy.

Never allow null/empty filters to accidentally drop mandatory tenant predicates.

## 47. AND/OR Precedence and Leak Risks

Logically wrong:

```sql
WHERE tenant_id = 'ACME' AND status = 'NEW'
   OR status = 'PAID'
```

due to operator precedence, this can return BETA's Order#201.

In Criteria, proper grouping:

```java
Predicate requested = cb.or(
    cb.equal(o.get("status"), OrderStatus.NEW),
    cb.equal(o.get("status"), OrderStatus.PAID)
);

Predicate secure = cb.and(
    cb.equal(o.get("tenantId"), trustedTenant),
    cb.isNull(o.get("deletedAt")),
    requested
);

cq.where(secure);
```

Tests must include a BETA PAID row to catch OR escapes; the fixture already includes Order#201.

## 48. Testing Nested AND/OR via Truth Tables

A predicate:

```text
tenant = ACME
AND (status = PAID OR totalAmount >= 200)
```

Against the fixture:

- #101 NEW/100: does not match.
- #102 PAID/200: matches.
- #103 PAID/150: matches.
- #104 CANCELLED/50: does not match.
- #201 BETA/PAID/900: does not match.

Expected IDs: `[102, 103]`.

This test separates **correct grouping logic** from queries missing parentheses or tenant filters.

## 49. Criteria Query Roots Cannot Be Arbitrarily Reused

An anti-pattern:

```java
Predicate p = cb.equal(
    dataRoot.get("tenantId"), tenant
);

countQuery.where(p); // Predicate belongs to another dataRoot.
```

`Predicate` instances bind to their specific root/query tree; reusing them in a separate count query can throw errors or generate invalid SQL.

Better:

```java
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

List<Predicate> countPredicates =
    predicates(cb, countRoot, tenant, filter);
```

Test data queries and count queries **independently** while sharing the exact filter contract.

## 50. Criteria Count Queries

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot));

countQuery.where(
    predicates(
        cb,
        countRoot,
        "ACME",
        new OrderFilter(OrderStatus.PAID, null, null, null)
    ).toArray(Predicate[]::new)
);

Long total = em.createQuery(countQuery)
    .getSingleResult();

assertEquals(2L, total);
```

If the data query joins a to-many association and returns distinct Orders, the count query must apply compatible semantics; `count(root)` is not always sufficient.

## 51. Criteria JOIN and DISTINCT

```java
CriteriaQuery<Long> cq =
    cb.createQuery(Long.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, OrderLine> line =
    root.join("lines", JoinType.INNER);

cq.select(root.get("id")).distinct(true);

cq.where(cb.equal(
    root.get("tenantId"), "ACME"
));
```

Expected IDs having Lines: `[101, 102, 104]` ordered by ID. Omitting `distinct` lets #101 appear twice.

Test accuracy when filtering across collections, not just join syntax.

## 52. Criteria EXISTS

```java
CriteriaQuery<Long> cq =
    cb.createQuery(Long.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Subquery<Long> sub =
    cq.subquery(Long.class);

Root<OrderLine> line =
    sub.from(OrderLine.class);

sub.select(line.get("id"));

sub.where(
    cb.equal(line.get("order"), order),
    cb.equal(line.get("sku"), "SKU-A")
);

cq.select(order.get("id"));

cq.where(
    cb.equal(order.get("tenantId"), "ACME"),
    cb.exists(sub)
);
```

Expected IDs: `[101]`.

Also test an Order with two lines sharing the same SKU to prove `EXISTS` does not multiply rows.

## 53. Safe Dynamic Sorting in Criteria

Never write:

```java
root.get(request.sortField())
```

as the request could specify unauthorized fields or overly deep association paths.

Expose a public enum:

```java
public enum SortField {
    CREATED_AT,
    TOTAL,
    ID
}
```

Fixed mapping:

```java
static Expression<?> sortExpression(
        Root<PurchaseOrder> root,
        SortField field) {

    return switch (field) {
        case CREATED_AT -> root.get("createdAt");
        case TOTAL -> root.get("totalAmount");
        case ID -> root.get("id");
    };
}
```

Test rejecting unknown fields and sort ordering. Field-level authorization should also be enforced in the API/service layer when needed.

## 54. Testing Multi-Field Sorting

For example `createdAt DESC, id ASC` in Criteria:

```java
cq.orderBy(
    cb.desc(root.get("createdAt")),
    cb.asc(root.get("id"))
);
```

Expected ACME IDs: `[104, 102, 103, 101]`.

Also test:

- No sort provided → default includes tie-breaker.
- Same timestamp → ID determines order.
- Null sort values → verify DB/policy ordering.
- Pagination page 0 / page 1.
- Unpermitted fields → rejected before DB query.

## 55. Criteria Multiselect and Tuple

Criteria can return:

```java
CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.multiselect(
    root.get("id").alias("orderId"),
    root.get("totalAmount").alias("amount")
);

cq.where(cb.equal(
    root.get("tenantId"), "ACME"
));

List<Tuple> rows = em.createQuery(cq)
    .getResultList();
```

Test:

- Aliases have exact names.
- Type of `orderId` is `Long`.
- Type of `amount` is `BigDecimal`.
- No assumed iteration order without `ORDER BY`.
- NULL values and aggregate types are handled.

`Tuple` is handy yet does not strongly type API outputs; DTOs still need explicit mapping.

---

# Part III — Testing DTO Projections

## 56. Why Use DTOs Instead of Returning Entities?

Entities often hold many attributes/associations, some sensitive or lazy.

A list API may only need:

```text
orderId
customerName
total
status
```

DTOs help:

- Query only necessary data.
- Avoid unintended entity graph serialization.
- Keep output contracts stable.
- Reduce `LazyInitializationException` risks once services return complete DTOs.
- Decouple API models from persistence models.

However, **DTO projections do not enforce authorization automatically**: tenant/ownership `WHERE` clauses remain necessary.

## 57. DTO Record

```java
package com.example.orders.dto;

import java.math.BigDecimal;

public record OrderRow(
    Long orderId,
    String customerName,
    BigDecimal total
) {}
```

Tests must verify:

- Field order and constructor argument types.
- Name/total match the Order.
- Decimal precision/scale match the contract.
- Null Customer name per join type.
- BETA rows are absent.
- DTO carries no unauthorized fields.

## 58. JPQL Constructor Expressions

```java
List<OrderRow> rows = em.createQuery(
    """
    select new com.example.orders.dto.OrderRow(
        o.id,
        c.name,
        o.totalAmount
    )
    from PurchaseOrder o
    join o.customer c
    where o.tenantId = :tenant
    order by o.id
    """,
    OrderRow.class
)
.setParameter("tenant", "ACME")
.getResultList();
```

The DTO's FQCN must match the exact package/class. JPA constructor expressions require a constructor compatible with selected arguments; a record's canonical constructor works well.

Do not use entity constructors or private DTO constructors inaccessible to the provider per mapping rules.

## 59. Testing DTOs with Exact Values

```java
assertEquals(
    List.of(
        new OrderRow(
            101L, "Alice", new BigDecimal("100.00")
        ),
        new OrderRow(
            102L, "Alice", new BigDecimal("200.00")
        ),
        new OrderRow(
            103L, "Bob", new BigDecimal("150.00")
        ),
        new OrderRow(
            104L, "Bob", new BigDecimal("50.00")
        )
    ),
    rows
);
```

`record.equals()` calls `BigDecimal.equals()`, which compares scale. If the provider/database returns a different scale, this test can fail even when numeric values match; decide whether the DTO contract mandates `scale=2`.

If only numeric value matters, assert each amount via `compareTo() == 0`, testing scale separately.

## 60. Type Mismatches in Constructor Projections

Suppose the DTO constructor accepts:

```java
OrderRow(Long id, String name, double total)
```

while JPQL `o.totalAmount` is `BigDecimal`.

Providers may fail to resolve a matching constructor or perform unexpected type conversions.

Integration tests running the **real JPQL query** catch errors when the query parses/executes. Unit tests instantiating `new OrderRow(...)` directly miss JPQL expression mismatches.

## 61. Constructor Argument Order Is Part of the Contract

Incorrect:

```jpql
select new com.example.orders.dto.OrderRow(
    o.id,
    o.totalAmount,
    c.name
)
```

when the constructor takes `(Long, String, BigDecimal)`.

Tests must execute the query and assert field values; checking only `rows.size()` fails to catch swapped arguments on same-typed DTO fields.

A DTO with two `String` fields (e.g., `customerName` and `statusLabel`) is especially prone to silent swaps that still compile.

## 62. LEFT JOIN Projections and Nullable Fields

If an Order lacks a Customer:

```jpql
select new com.example.orders.dto.OrderRow(
    o.id,
    c.name,
    o.totalAmount
)
from PurchaseOrder o
left join o.customer c
```

then `customerName` can be NULL.

Tests must seed an Order without a Customer and verify:

- The row still appears.
- The null DTO field complies with policy.
- Mappers/serializers do not throw NPE.
- If business contracts forbid null Customers, validation/database constraints enforce it rather than silently dropping rows with `INNER JOIN`.

## 63. Interface-Based Projections in Spring Data

Spring Data JPA supports interface projections:

```java
public interface OrderSummaryView {
    Long getId();
    BigDecimal getTotalAmount();
}
```

Repository methods can return projections instead of entities.

Tests should verify:

- Getter names match selected aliases/properties.
- Nested projections do not trigger unexpected joins or materialization.
- No surprise lazy loads or sensitive fields leak.
- Result counts/pagination are accurate.
- Framework-generated query paths enforce tenant guards.

Interface projections are a Spring Data feature, not a portable JPA constructor expression.

## 64. Testing Object[] Projections Carefully

JPQL:

```jpql
select o.id, o.totalAmount
from PurchaseOrder o
where o.tenantId = :tenant
```

can return an `Object[]` per row.

Mapper:

```java
Object[] row = results.get(0);
Long id = (Long) row[0];
BigDecimal total = (BigDecimal) row[1];
```

Risks:

- Wrong index.
- Wrong type.
- Select list refactored.
- NULLs and numeric conversions.

DTO constructors or Tuple aliases are usually clearer. When using `Object[]` for performance or library constraints, test every index and type.

## 65. Criteria DTO Projections with cb.construct()

```java
CriteriaQuery<OrderRow> cq =
    cb.createQuery(OrderRow.class);

Root<PurchaseOrder> o =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> c =
    o.join("customer", JoinType.INNER);

cq.select(cb.construct(
    OrderRow.class,
    o.get("id"),
    c.get("name"),
    o.get("totalAmount")
));

cq.where(cb.equal(
    o.get("tenantId"), "ACME"
));

cq.orderBy(cb.asc(o.get("id")));

List<OrderRow> rows = em
    .createQuery(cq)
    .getResultList();
```

Compare `rows` against the expected DTO list from the JPQL test. Both enforce identical business semantics using two distinct query-building APIs.

## 66. Verifying DTOs Are Not Managed Entities

A constructor-projected DTO:

```java
OrderRow row = query.getSingleResult();
```

is not a managed JPA entity.

If code instantiates a DTO or mutates its fields, JPA will not dirty-check the DTO to update the database. Tests should verify API logic does not rely on mutating projections expecting automatic flush.

Entity projections and DTO projections have **different lifecycle semantics**, even when field names match.

## 67. DTOs Help Avoid N+1 Yet Must Be Tested

Example:

```java
List<PurchaseOrder> orders =
    repository.findAll();

for (PurchaseOrder order : orders) {
    String name = order.getCustomer().getName();
}
```

with LAZY `Customer`, can trigger N+1 SQL queries.

DTO projection:

```jpql
select new com.example.orders.dto.OrderRow(
    o.id, c.name, o.totalAmount
)
from PurchaseOrder o
join o.customer c
where o.tenantId = :tenant
```

retrieves the needed data in one logical query.

Still, never claim "guaranteed single SQL statement" across all providers/configs/caches without measuring. Test SQL statement counts and query plans on a representative setup.

## 68. Never Treat DTOs as the Sole Authorization Layer

Even if a DTO exposes only ID/Total, a query:

```jpql
select new ...OrderRow(...)
from PurchaseOrder o
```

without a tenant `WHERE` clause still returns totals/IDs from other tenants.

DTO tests must include cross-tenant rows (like Order#201) and verify their exclusion.

If DTOs vary fields by role, test CUSTOMER/SUPPORT/ADMIN actors with realistic fixtures; never let cached admin projections be served to lower-privileged users.

## 69. DTOs with Aggregates and Grouping

A DTO:

```java
public record StatusCount(
    OrderStatus status,
    Long count
) {}
```

JPQL:

```jpql
select new com.example.orders.dto.StatusCount(
    o.status, count(o)
)
from PurchaseOrder o
where o.tenantId = :tenant
group by o.status
```

Expected for ACME:

```text
NEW       → 1
PAID      → 2
CANCELLED → 1
```

Do not assert list order without `ORDER BY`. Convert `List<StatusCount>` to a Map or add an explicit `ORDER BY`.

---

# Part IV — Testing Native SQL

## 70. How Does Native SQL Differ from JPQL?

JPQL:

```jpql
select o from PurchaseOrder o
where o.tenantId = :tenant
```

Native SQL:

```sql
SELECT *
FROM purchase_orders
WHERE tenant_id = :tenant
```

Native SQL uses **physical table/column names**:

- `purchase_orders` instead of `PurchaseOrder`.
- `tenant_id` instead of `tenantId`.
- DB-specific syntax/functions.
- JDBC driver / native scalar types.
- Result mapping dependent on columns/aliases.

Hence native SQL must be tested against the **real schema and DB dialect**.

## 71. Testing Native Scalar IDs

```java
@SuppressWarnings("unchecked")
List<Number> ids = em.createNativeQuery(
    """
    SELECT id
    FROM purchase_orders
    WHERE tenant_id = :tenant
      AND status = :status
    ORDER BY id
    """
)
.setParameter("tenant", "ACME")
.setParameter("status", "PAID")
.getResultList();

List<Long> actual = ids.stream()
    .map(Number::longValue)
    .toList();

assertEquals(List.of(102L, 103L), actual);
```

Native scalar numeric return types depend on JPA provider, JDBC types, and DBMS; avoid blindly casting values to `Long` when a provider might return `BigInteger` or another type.

`Number.longValue()` also merits range checks if values can exceed `Long`.

## 72. Native Count Is Not Always Long

```java
Object raw = em.createNativeQuery(
    """
    SELECT COUNT(*)
    FROM purchase_orders
    WHERE tenant_id = :tenant
    """
)
.setParameter("tenant", "ACME")
.getSingleResult();

long count = ((Number) raw).longValue();

assertEquals(4L, count);
```

Tests verify `raw` is indeed a `Number` on the active provider/driver; avoid hardcoding `(Long) raw` if code targets multiple dialects.

## 73. Native Entity Result Mapping

JPA can map native results back to entities:

```java
List<PurchaseOrder> orders = em.createNativeQuery(
    """
    SELECT *
    FROM purchase_orders
    WHERE tenant_id = :tenant
    ORDER BY id
    """,
    PurchaseOrder.class
)
.setParameter("tenant", "ACME")
.getResultList();
```

However:

- The query must return every column the provider needs to hydrate the entity.
- Aliases/column names must match mappings.
- Association foreign keys, versions, and discriminators may need to be included.
- Managed instances already in the persistence context may be reused with stale state.
- Entity lifecycle and lazy associations still apply.

**Native entity results are not DTOs**; selecting only `id,total_amount` will not automatically satisfy `PurchaseOrder.class` hydration.

## 74. Native Object[] Projections

```java
List<Object[]> rows = em.createNativeQuery(
    """
    SELECT id, total_amount
    FROM purchase_orders
    WHERE tenant_id = :tenant
    ORDER BY id
    """
)
.setParameter("tenant", "ACME")
.getResultList();
```

Test mapping:

```java
Object[] first = rows.get(0);

assertEquals(101L, ((Number) first[0]).longValue());

BigDecimal amount =
    (BigDecimal) first[1];

assertEquals(
    0,
    new BigDecimal("100.00").compareTo(amount)
);
```

`DECIMAL/NUMERIC` columns normally return `BigDecimal`, yet verify your driver. Computed expressions, casts, or aggregates on other dialects can alter return types.

## 75. @SqlResultSetMapping for Native DTOs

JPA supports declarative result set mappings via `@SqlResultSetMapping` and `@ConstructorResult`.

Example placed on a managed entity:

```java
@SqlResultSetMapping(
    name = "OrderNativeRowMapping",
    classes = @ConstructorResult(
        targetClass = com.example.orders.dto.OrderRow.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "customer_name", type = String.class),
            @ColumnResult(name = "amount", type = BigDecimal.class)
        }
    )
)
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    // Entity mapping...
}
```

Query:

```java
List<OrderRow> rows = em.createNativeQuery(
    """
    SELECT o.id AS order_id,
           c.name AS customer_name,
           o.total_amount AS amount
    FROM purchase_orders o
    JOIN customers c ON c.id = o.customer_id
    WHERE o.tenant_id = :tenant
    ORDER BY o.id
    """,
    "OrderNativeRowMapping"
)
.setParameter("tenant", "ACME")
.getResultList();
```

This example shows the annotation **attached to the real entity**, without duplicating the class definition. Test aliases, types, constructors, and exact results. In shared-table production systems, joins must satisfy tenant ownership constraints—either joining on `tenant_id` as well as `c.id` or enforcing composite FKs.

## 76. Mapping Aliases Are Contracts

If the query changes to:

```sql
o.id AS orderId
```

while the mapping still looks for:

```text
order_id
```

mapping fails or values come back missing.

Testing result set mappings via real native queries catches:

- Misspelled aliases.
- DB identifier folding/casing behavior.
- Numeric type mismatches.
- Column order / constructor mismatches.
- Null handling.

Do not unit-test the DTO constructor in isolation alone.

## 77. @EntityResult / @FieldResult for Complex Mappings

JPA also provides `@EntityResult` and `@FieldResult` to map native results into entities when aliases differ from physical column names.

Verify:

- All ID columns are included.
- Embedded/composite identifiers.
- Discriminator/inheritance mappings if present.
- Version columns and generated state.
- Nullable associations.
- Entity identity within the persistence context.

If a use case only needs a few scalar fields, **DTO/constructor results** are usually cleaner than hydrating a partially selected entity.

## 78. Native SQL and Database Dialects

PostgreSQL:

```sql
SELECT DISTINCT ON (customer_id)
       customer_id, id, created_at
FROM purchase_orders
WHERE tenant_id = :tenant
ORDER BY customer_id, created_at DESC, id DESC;
```

`DISTINCT ON` is not standard JPQL and is non-portable across DBMSs.

Any native query relying on dialect features must have:

- Integration tests on the target DBMS.
- Results covering multiple rows per customer/timestamp.
- Empty dataset tests.
- Index/performance tests where warranted.
- Migration/schema compatibility checks.

Do not expect H2's "PostgreSQL mode" to prove equivalence for every PostgreSQL feature.

## 79. Window Functions

Native SQL example:

```sql
SELECT
    id,
    tenant_id,
    total_amount,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id
        ORDER BY total_amount DESC, id ASC
    ) AS rank_in_tenant
FROM purchase_orders
WHERE status = 'PAID';
```

Tests should verify:

- Partitioning by tenant.
- BETA never mixes with ACME in rankings.
- Tie-breaker ordering.
- Driver scalar type for `ROW_NUMBER()`.
- For tenant-scoped endpoints, `WHERE tenant` from a **trusted context** remains mandatory rather than fetching platform-wide results and filtering in Java.

Window functions are powerful yet must be tested for partitioning and sorting logic, not merely whether the query executes.

## 80. CTEs and Subqueries

Native SQL:

```sql
WITH paid_totals AS (
    SELECT tenant_id, SUM(total_amount) AS paid_total
    FROM purchase_orders
    WHERE status = 'PAID'
    GROUP BY tenant_id
)
SELECT paid_total
FROM paid_totals
WHERE tenant_id = :tenant;
```

Expected: ACME = `350.00`, BETA = `900.00`.

Tests should include a tenant with zero Paid Orders to verify `NULL` / `0` / empty row responses per contract.

Native SQL CTE semantics and query plans vary by DBMS/version; verify behavior on the target runtime.

## 81. SQL Identifiers Cannot Be Parameter-Bound

Safe:

```sql
SELECT id
FROM purchase_orders
WHERE tenant_id = :tenant;
```

Dangerous:

```java
String sql =
    "SELECT id FROM purchase_orders ORDER BY "
    + request.sortField();
```

Bind parameters only represent **values**, never table, column, or `ORDER BY` expressions. Test allowlisting dynamic sort names and directions before building native SQL.

When sorting across multiple fields, map public enums to **server-owned constant SQL fragments**, never concatenating raw request strings.

## 82. Native LIKE, JSON, and Array Parameters

Features such as:

- PostgreSQL `ILIKE`.
- JSONB operators.
- `ANY(array)`.
- Regular expressions.
- Interval arithmetic.

have driver- and provider-specific syntax and parameter binding.

Test:

- Literal `%` and `_` in LIKE.
- Unicode/collation.
- Missing/null JSON keys.
- Empty arrays / IN lists.
- Type casts.
- Typed binding.
- Zero raw value concatenation into SQL.

Queries using vendor-specific features must run against that vendor's DB.

## 83. Native UPDATE Bypasses JPA Dirty Checking

```java
int updated = em.createNativeQuery(
    """
    UPDATE purchase_orders
    SET status = :status,
        version = version + 1
    WHERE tenant_id = :tenant
      AND id = :id
    """
)
.setParameter("status", "PAID")
.setParameter("tenant", "ACME")
.setParameter("id", 101L)
.executeUpdate();
```

Test:

- `updated == 1`.
- Order#101 status changed in the DB.
- Order#201 / BETA unchanged.
- Version increments accurately once.
- `@PreUpdate` and Bean Validation do not automatically run per entity as with managed updates.
- An already-loaded managed Order#101 **can become stale**.
- If pending managed writes exist in the same transaction, handle flush/clear carefully.

## 84. Testing Stale Managed Entities After Native UPDATE

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 101L);

em.flush();

em.createNativeQuery(
    """
    UPDATE purchase_orders
    SET total_amount = :amount
    WHERE tenant_id = :tenant AND id = :id
    """
)
.setParameter("amount", new BigDecimal("333.00"))
.setParameter("tenant", "ACME")
.setParameter("id", 101L)
.executeUpdate();

// 'order' may still hold the old value in memory.
em.clear();

PurchaseOrder refreshed =
    em.find(PurchaseOrder.class, 101L);

assertEquals(
    0,
    new BigDecimal("333.00").compareTo(
        refreshed.getTotalAmount()
    )
);
```

This test demonstrates local persistence context behavior, **not a recommendation for production UPDATEs to ignore `@Version`**. In systems with concurrent JPA writers, native SQL must respect version/audit contracts to prevent lost updates.

## 85. Native Delete and Foreign Keys

```sql
DELETE FROM purchase_orders
WHERE tenant_id = :tenant
  AND id = :id;
```

If an Order has OrderLines and FKs do not cascade, the DB rejects the DELETE. Native DELETE does not invoke JPA cascade or `orphanRemoval` per entity.

Tests should verify:

- Real FK constraints.
- Tenant scoping.
- Affected row count.
- Parent/child state after commit/rollback.
- Cache invalidation.
- No orphaned rows if forbidden by requirements.

If the schema defines DB `ON DELETE CASCADE`, verify via real migrations rather than mapping annotations alone.

## 86. ResultSet Type Conversions Must Be Explicitly Tested

| SQL type/query | Potential Java types | What to verify |
|---|---|---|
| BIGINT/COUNT | `Long`, `BigInteger`, or `Number` | Range and conversion |
| NUMERIC/DECIMAL | `BigDecimal` | Precision, scale |
| TIMESTAMP WITH TIME ZONE | `Instant`/`OffsetDateTime` or driver representation | Timezone, precision |
| UUID | `UUID` or driver-specific value | Mapping/cast |
| JSONB | String/vendor object | Serialization/format |
| BOOLEAN | `Boolean` or numeric type on some DBMSs | Dialect |
| Window rank | `Number` | Order and long conversion |

Never assume types returned by an in-memory DB prove native projections will run on the production driver.

---

# Part V — Testing Shared Semantics

## 87. Comparing JPQL and Criteria Results

Under identical tenant/status/sort contracts, two implementations can be compared:

```java
List<OrderRow> jpqlRows =
    jpqlRepository.searchPaid("ACME");

List<OrderRow> criteriaRows =
    criteriaRepository.searchPaid("ACME");

assertEquals(jpqlRows, criteriaRows);
```

This is a useful **differential test**, yet never rely on equality alone: both implementations could share the exact same bug (e.g., forgetting the tenant filter).

Include an **independent oracle**:

```java
assertEquals(
    List.of(/* exact expected DTO rows */),
    jpqlRows
);
```

before comparing the two implementations.

## 88. Comparing DTO and Entity Queries

An entity query returns Orders mapped in Java. A DTO constructor query fetches the projection directly.

Test:

- Both yield identical business values.
- DTO queries omit no fields or rows.
- Entity mappings do not serialize unintended associations.
- Statement counts and performance when N+1 applies.
- Identical tenant and soft-delete predicates.

Do not mistake equal results across 5 rows for a production performance benchmark.

## 89. Count Queries and Data Queries Must Stay Aligned

A `Page<OrderRow>` usually requires:

1. Data query: `WHERE` + `ORDER BY` + `LIMIT`/`OFFSET`.
2. Count query: identical `WHERE` with root semantics, no `ORDER BY`.

Wrong if the data query filters `status=PAID` while the count query filters only by tenant.

Test:

- `TotalElements=2` for ACME PAID.
- Page contents are #102/#103 in sort order.
- Last page / empty page.
- To-many joins do not inflate counts.

If the product only needs `hasNext`, exact counts can be avoided; test behavior per the API contract.

## 90. Flush/Clear and Implicit Flush Modes

Within a JPA transaction, the provider may flush automatically before queries depending on flush mode and context.

Never write tests accidentally relying on auto-flush:

```java
em.persist(order);
List<PurchaseOrder> rows = query();
```

and treat it as proof of DB state.

Deliberate tests:

- `em.flush()` to synchronize.
- `em.clear()` to drop L1 managed objects.
- If verifying `FlushModeType.COMMIT` vs. `AUTO`, test separately with expected provider semantics.
- If verifying transaction commits, complete a real transaction.

## 91. L1/L2 Caches and Stale Data

Queries after `clear()` can still hit the second-level cache (if enabled) or provider-specific query caches.

Tests covering external native/JDBC updates must consider:

- Existing managed entities in L1.
- Shared L2 entity caches.
- Query cache results.
- Application caches / Redis.
- Transaction isolation / replica lag.

If tests solely verify query semantics, disable caches in the test profile for stability; if testing cache behavior, mirror production settings.

## 92. LazyInitializationException When Returning Entities

Anti-pattern:

```java
@Transactional(readOnly = true)
public PurchaseOrder load(Long id) {
    return repository.findById(id).orElseThrow();
}
// Post-transaction controller calls order.getLines().size()
```

when a LAZY collection is uninitialized, Hibernate can throw `LazyInitializationException`.

Test service/API integration:

- Open Session in View on/off matching production.
- Transaction scope.
- DTO projections materialized completely prior to boundaries.
- Never rely on implicit lazy loading inside serializers.

Never test only inside `@Transactional` test methods that keep contexts open longer than production.

## 93. N+1 Queries Require Counting SQL Statements

Querying an Order list and iterating Customers/Lines can fire excessive SQL.

Use Hibernate statistics in a configured test environment:

```java
SessionFactory sf = emf.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();
stats.clear();

List<OrderRow> rows = runProjectionQuery();

long statements =
    stats.getPrepareStatementCount();

assertTrue(statements <= expectedBudget);
```

Enable statistics in the test profile. This is **Hibernate-specific**, not a portable JPA API.

Statement counts can be skewed by fixture setup, session initialization, and caches; reset counters **after seed/flush/clear** and right before the measured operation. Avoid overly brittle single-number assertions if setup incurs legitimate extra queries; define clear budgets.

## 94. Query Plans Differ from Query Correctness

A query returning 5 exact rows can crawl across 50 million rows.

Performance assessments should verify:

- Indexes on tenant/status/createdAt.
- Avoiding full table scans on hot queries.
- Query plans for native/JPQL-generated SQL.
- Join cardinality.
- Pagination costs.
- Query timeouts.
- Aggregation sizes.

Do not run `EXPLAIN` in every unit test; dedicated performance regression tests with realistic data distributions are more appropriate.

## 95. Tenant Security Requires Leak-Proof Fixtures

Across all query types:

- JPQL, Criteria, DTO, native SQL, count, aggregate, and export.
- Seed tenants A and B with matching status/date/amount patterns.
- Authenticate as actor A; verify zero visibility of B.
- Verify row IDs, counts, sums, and result DTO fields.
- Never trust tenant IDs supplied in requests without verifying membership.
- If RLS is enabled, test under production-equivalent DB roles.

**Having a tenant predicate in one query does not prove application-wide tenant isolation.** Test all related entrypoints and writers.

## 96. SQL Injection Prevention in Dynamic Queries

JPQL/Criteria/native queries all accept **dynamic values**, yet never let user input inject un-allowlisted query structure.

Safe:

```java
query.setParameter("status", validatedStatus);
```

Unsafe:

```java
String jpql =
    "select o from PurchaseOrder o where o." +
    request.getFilterField() + " = :value";
```

Test unknown filter/sort names, malicious-looking strings, operator mismatches, and role-sensitive fields.

Even a field that exists on the entity must be rejected if absent from the allowlist.

## 97. BigDecimal: Equality and Rounding

Monetary data typically uses `BigDecimal`/DECIMAL.

Test:

- Numeric value: `compareTo() == 0`.
- Scale when API contracts demand 2 decimal digits.
- Precision/rounding during SUM or multiplication.
- Currency assumptions.
- Never convert through `double` when precision matters.
- Null aggregate behavior.

Example:

```java
assertEquals(
    0,
    new BigDecimal("200.00").compareTo(actual)
);
```

If exact serialized JSON money strings are required, add dedicated API serialization tests.

## 98. Instant, Timezones, and Boundaries

Use UTC/offset-aware timestamps like:

```text
2026-01-02T10:00:00Z
```

Test:

- Queries accept `Instant`, not locale-dependent raw strings.
- Inclusive/exclusive boundaries.
- Database column timezone types.
- Microsecond/millisecond precision.
- Session timezone / driver conversions.
- Daylight saving transitions where local dates apply.
- Ordering when timestamps collide.

Avoid reading the system clock in fixtures when unnecessary; fixed instants keep tests deterministic.

## 99. Enums and Legacy Data

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

Test query filters with enum values and persistence round-trips. If legacy DB rows hold statuses removed from the Java enum, hydration can fail.

When migrations rename enum labels, test old and new data for rollout compatibility rather than seeding only new rows.

Avoid ordinal enum mappings on long-lived schemas without evaluating enum reordering risks.

## 100. NULL Ordering and Collation

NULL sort ordering varies across DBMSs; portable JPQL/Criteria support is limited when APIs mandate explicit `NULLS FIRST`/`LAST`.

Test on the target DB:

- Where NULL values sort.
- Case/accent collation.
- Stable tie-breakers.
- Rows with matching sort keys.
- Multi-page pagination.

If deterministic ordering is required across DB migrations, write explicit expressions/provider handling with regression tests.

---

# Part VI — Testing Errors, Transactions, and Concurrency

## 101. Query Syntax Errors May Surface Late

A JPQL string with a wrong property:

```jpql
select o from PurchaseOrder o
where o.total_amount > :min
```

uses a column name instead of property `totalAmount`.

Depending on the provider, errors fire at `createQuery()`, repository startup validation, or execution. Testing real repository queries at startup/integration catches this.

Never unit-test query string construction merely checking whether it contains `select`.

## 102. Assert Exceptions with Proper Scope

When a query is expected to be invalid, test:

```java
assertThrows(
    RuntimeException.class,
    () -> em.createQuery(
        "select o from MissingEntity o"
    ).getResultList()
);
```

This is a broad illustration; production tests should assert the **specific exception class appropriate for the provider/version** where needed.

Avoid coupling tests to exact exception messages or auto-generated SQL aliases—those can shift across Hibernate/JPA driver upgrades.

## 103. Bean Validation Differs from Database Constraints

An entity annotation:

```java
@Column(nullable = false)
private String tenantId;
```

does not prove the production schema enforces physical `NOT NULL`.

With native SQL:

```sql
INSERT INTO purchase_orders (..., tenant_id)
VALUES (..., NULL);
```

if the DB allows it, SQL succeeds despite the JPA mapping annotation.

When data integrity must hold across all writers, test real database constraints (`NOT NULL`, `UNIQUE`, `FK`, `CHECK`) after migrations.

## 104. Transaction Rollback After Persistence Exceptions

If a native/JPQL UPDATE or flush raises a constraint/lock exception:

- The transaction may be marked rollback-only.
- The database may enter an aborted transaction state.
- The managed context is no longer safe to continue using.
- Never retry inside the same failed transaction.
- Roll back and open a fresh transaction/`EntityManager` for the next attempt.

Recovery tests need real transaction boundaries. Never use `em.clear()` to try resetting rollback-only state.

## 105. Testing Optimistic Concurrency

Two transactions T1/T2:

```text
T1: load Order#101 version=7
T2: load Order#101 version=7
T2: change total + commit version=8
T1: change total + flush/commit
```

Expect the provider to detect the stale write via `@Version` when writers follow version policies.

Tests must use two independent EntityManagers/transactions, never the same persistence context. After conflict, roll back T1 and read committed state in a fresh transaction.

## 106. Native Bulk SQL and Version Policies

A native update:

```sql
UPDATE purchase_orders
SET total_amount = :newTotal
WHERE id = :id;
```

does not increment JPA `@Version`. Tests checking only the updated total miss the lost-update bug.

When external SQL updates versioned state, contracts often require:

```sql
UPDATE purchase_orders
SET total_amount = :newTotal,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant
  AND version = :expectedVersion;
```

Test affected row counts and subsequent JPA optimistic conflicts using the stale version.

## 107. Lock Timeouts and Deadlocks

A concurrency test can:

1. T1 locks an Order using `PESSIMISTIC_WRITE`.
2. T2 attempts to acquire the same lock.
3. T2 hits a lock timeout or blocks until T1 finishes.
4. Assert behavior matches DB/provider configuration.
5. Clean up transactions and connections.

Use barriers/latches and explicit timeouts rather than relying solely on `Thread.sleep()`. Lock behavior varies by DBMS, so test on the target database.

## 108. Testing Commit-Time Failures

Some constraints or triggers only fail at flush/commit.

Tests calling only `repository.save(...)` without flushing/committing can pass falsely.

Separate tests for:

- Mapping/flush-time errors: `em.flush()`.
- Commit-time behavior: completing a real transaction.
- After-commit events/outbox: checking committed state in a fresh context.
- Exception mapping: verifying what the service caller receives post-interceptor.

## 109. Rollback-Only Does Not Vanish When Catching Exceptions

In Spring `@Transactional`, an inner `REQUIRED` method throwing a `RuntimeException` can mark the shared transaction rollback-only. Catching it in an outer block does not rescue the transaction; commit may throw `UnexpectedRollbackException`.

Tests handling query/repository failures within a transaction must account for this. If retries are intended, place the retry coordinator **outside the transaction attempt**, giving each attempt a fresh transaction.

## 110. External JDBC Writers and Stale JPA State

A JDBC job or native SQL query can update the DB while an `EntityManager` already holds an older entity.

Test:

1. `EntityManager` A loads Order#101.
2. JDBC / `EntityManager` B updates and commits.
3. A still holds the stale managed object.
4. A calling `find()` for the same ID may still return the stale object.
5. A calls `refresh()` or opens a fresh context under proper isolation to observe the new state.
6. Verify version/optimistic conflict checks before A writes.

Never expect a second `find()` call to auto-refresh L1 state.

---

# Part VII — Organizing a Reliable Test Suite

## 111. Name Tests After Behavior, Not Method Calls

Good names:

```text
jpqlReturnsOnlyPaidOrdersBelongingToTenant
criteriaOrFilterCannotEscapeTenantPredicate
dtoProjectionPreservesTotalAndCustomerName
nativeCountUsesCorrectTenantAndNumericType
bulkUpdateDoesNotRefreshAlreadyManagedEntity
paginationUsesStableIdTieBreaker
```

Weak names:

```text
testQuery
testFindAll
testDto
```

A test name should express **precondition, behavior, and expected outcome**.

## 112. Arrange–Act–Assert

Pattern:

```java
@Test
void findsOnlyCurrentTenantPaidOrders() {
    // Arrange: seed ACME/BETA, flush, clear.

    // Act:
    List<Long> actual =
        repository.findPaidOrderIds("ACME");

    // Assert:
    assertEquals(List.of(102L, 103L), actual);
}
```

Arrange builds a **discriminating dataset**. Assert exact IDs, not just `assertFalse(actual.isEmpty())`.

Avoid packing unrelated behaviors into a single test that makes failures hard to diagnose.

## 113. Recommended Test Matrix

| Behavior | JPQL | Criteria | DTO | Native |
|---|:---:|:---:|:---:|:---:|
| Tenant/status filter | ✓ | ✓ | ✓ | ✓ |
| Null/date/decimal | ✓ | ✓ | ✓ | ✓ |
| Many-to-one join | ✓ | ✓ | ✓ | ✓ |
| To-many duplicates | ✓ | ✓ | ✓ | ✓ |
| Count/group/having | ✓ | ✓ | ✓ | ✓ |
| Sort/pagination stability | ✓ | ✓ | ✓ | ✓ |
| Constructor/alias/type mapping | — | ✓ | ✓ | ✓ |
| Query field allowlist | Yes if dynamic | ✓ | Yes if dynamic | ✓ |
| DB-specific functions | N/A | Extension-dependent | Query-dependent | ✓ |
| Bulk DML & stale L1 | ✓ | ✓ | N/A | ✓ |
| Commit/constraint/concurrency | ✓ | ✓ | Per use case | ✓ |
| N+1 / SQL count | ✓ | ✓ | ✓ | ✓ |

You do not need mechanical duplicate tests in every cell; prioritize based on actual production query paths and risk.

## 114. Data Builders Make Fixtures Clear

A builder helper creates Orders with defaults:

```java
PurchaseOrder order(
    long id,
    String tenant,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt,
    Customer customer
) {
    return new PurchaseOrder(
        id, tenant, status, total, createdAt, customer
    );
}
```

Do not hide too many defaults inside fixtures: when a test needs soft-delete or tenant mismatches, they should be immediately visible.

A builder defaulting `tenant = "ACME"` everywhere could inadvertently omit BETA rows across the suite and miss leaks.

## 115. Tests Must Not Depend on Database Row Return Order

Without `ORDER BY`, SQL guarantees no order.

Wrong:

```java
assertEquals(
    List.of(101L, 102L, 103L),
    queryWithoutOrderBy()
);
```

If ordering is not a requirement, compare sets or sort in the test before asserting. If ordering is a requirement, add `ORDER BY` to the query and test exact order.

Never rely on H2's physical row insertion order to make tests pass.

## 116. Separate Integration Fixtures from Unit Fixtures

Unit tests can build DTO objects in memory. Integration tests require:

- Real migrations/schemas.
- Persisted rows.
- `flush()/clear()`.
- Database transactions.
- Provider and dialect.
- Real query execution.

Do not test "native SQL mapping" by calling `new OrderRow(...)` manually: that tests the Java constructor, not ResultSet columns and types.

## 117. Inspect SQL Logging Purposefully

Enable logging of generated SQL and bind parameters in test profiles to diagnose:

- Missing tenant `WHERE`.
- Extra joins.
- N+1.
- Unexpected Cartesian products.
- Broken count queries.
- Native SQL aliases/types.

Do not enable sensitive parameter logging in production or log PII/secrets into public CI artifacts.

Rigid substring matching against SQL text breaks easily when providers change formatting; behavioral assertions plus optional statement-count/query-plan tests are more durable.

## 118. Testcontainers and Parallel Tests

When suites run in parallel:

- Never share a mutable schema where test A's cleanup deletes test B's rows.
- Use per-test unique IDs/tenants or isolated transactions.
- When tests commit, consider dedicated schemas/databases.
- Keep container lifecycles clean.
- Never use a static mutable `EntityManager`.
- Never hold transactions open past test timeouts.

A stable suite passes whether running **one test**, a class, or the full suite in any order.

## 119. CI and Version Matrices

In CI, organize tests appropriately:

- Fast JPA tests on every PR.
- Native dialect/migration tests on PRs modifying SQL/schemas.
- Concurrency/performance tests on scheduled or dedicated pipelines.
- Compatibility tests when upgrading Hibernate, Jakarta Persistence, JDBC drivers, or DB major versions.

Never assume a provider upgrade leaves constructor projections, native mappings, pagination behavior, or generated SQL untouched. Existing regression tests should catch behavioral shifts in real use cases.

## 120. When the Database Is Unavailable

If Testcontainers fails to start due to Docker/permissions/resource limits, tests must **fail or be flagged explicitly as infrastructure blockers** per CI policy.

Never silently fall back to H2 and still report "PostgreSQL native SQL tests passed."

Separating environment failures from query defects keeps quality reporting trustworthy.

---

# Part VIII — Practice Exercises

## 121. Exercise 1: JPQL Tenant Filter

Dataset contains ACME Paid Orders #102/#103 and BETA Paid Order #201.

**Requirement:** Write JPQL returning ACME's Paid Order IDs in ascending ID order.

**Assertions:** `[102, 103]`, excluding #201.

## 122. Exercise 2: Half-Open Time Ranges

**Requirement:** Fetch ACME Orders created within `[2026-01-02T00:00Z, 2026-01-03T00:00Z)`.

**Result:** `[102, 103]`. Add an Order exactly at the `before` timestamp to verify exclusion.

## 123. Exercise 3: To-Many Duplicates

Order#101 has two Lines.

**Requirement:** Write two queries: count join rows and count unique Orders having Lines.

**ACME results:** join rows = 4, unique Orders with Lines = 3.

Explain why `count(o)` and `count(distinct o.id)` differ.

## 124. Exercise 4: Criteria OR Precedence

**Requirement:** Filter ACME Orders with status `NEW` or `PAID`.

**Result:** `[101, 102, 103]`. BETA #201 excluded.

Write a negative test catching `(tenant=ACME AND status=NEW) OR status=PAID`.

## 125. Exercise 5: Criteria Count

**Requirement:** Write a Criteria data query and Criteria count query sharing the ACME/PAID filter.

**Result:** data = 2 rows; count = 2. Count query must build its own root/predicates without reusing tree nodes from the data query.

## 126. Exercise 6: DTO Constructor

**Requirement:** Create `OrderRow(Long,String,BigDecimal)` and a JPQL constructor expression.

**Result:** Field names/amounts for #101 match; test that swapped constructor arguments fail at query execution.

## 127. Exercise 7: Native COUNT Type

**Requirement:** Use native SQL to count ACME Orders without hard-casting to `Long`.

**Result:** Value 4; use `Number` and verify driver return types on the target DB.

## 128. Exercise 8: PostgreSQL DISTINCT ON

**Requirement:** Fetch the latest Order per Customer in ACME using native `DISTINCT ON` with a tie-breaker.

**Result:** Alice → #102, Bob → #104. Test on PostgreSQL; do not rely on H2 as an oracle for dialect-specific syntax.

## 129. Exercise 9: Bulk UPDATE Stale State

**Requirement:** Load Order#101 managed, run a native UPDATE changing total from 100→333, and read back.

**Result:** The managed reference may hold stale data; after clear/fresh context, DB value is 333. Explain `@Version` and audit implications.

## 130. Exercise 10: Stable Pagination

**Requirement:** Sort ACME Orders `createdAt DESC, id ASC`, page size 2.

**Result:** Page 0 `[104, 102]`, page 1 `[103, 101]`; count = 4.

## 131. Exercise 11: Soft Delete

**Requirement:** Mark Order#104 deleted, run active-only JPQL/Criteria/DTO/native queries.

**Result:** All queries exclude #104; do not omit the predicate in count/export queries. Distinguish logical soft deletes from physical DELETEs.

## 132. Exercise 12: Unknown Filter/Sort

**Requirement:** API receives filter field `paymentRiskScore` outside the allowlist, or sort field `customer.account.secret`.

**Result:** Reject before constructing JPA paths or native SQL. Value parameter binding does not authorize arbitrary identifiers.

## 133. Exercise 13: Real Commit

**Requirement:** Write a test where a business transaction fails only at commit.

**Result:** Test method does not accidentally retain an outer rollback-only test transaction; caller observes the commit exception, and the DB is verified in a fresh transaction.

## 134. Exercise 14: Concurrent @Version

**Requirement:** Using two EntityManagers/transactions, update the same Order with a stale version.

**Result:** One attempt succeeds; the stale attempt hits an optimistic conflict per provider; retries require a fresh transaction.

## 135. Exercise 15: N+1 and DTOs

**Requirement:** Compare SQL statement counts between entity list + lazy Customer access and a DTO projection query.

**Result:** Measure statement counts in a controlled setup; inspect SQL logs without counting fixture inserts; do not judge performance solely by list size.

---

# Part IX — Comprehensive Checklists

## 136. Fixture Design Checklist

- Are there at least two genuinely distinct tenants?
- Are there rows with matching and non-matching statuses to catch missing predicates?
- Is there a soft-deleted row?
- Is there a NULL association when allowed by the use case?
- Are there roots with 0, 1, and multiple children?
- Are there rows with identical sort keys to test tie-breakers?
- Are there `BigDecimal` values with scale, `Instant` boundaries, and Unicode?
- Are large/legacy edge cases included where needed?
- Are fixtures reset independently between tests?
- Are negative cases deliberately crafted to trigger likely bugs?

## 137. JPQL Checklist

- Does the query use accurate entity/property names?
- Are typed parameters, enums, `Instant`, and `BigDecimal` bound properly?
- Is AND/OR grouping tested?
- Are INNER/LEFT JOIN semantics explicit?
- Do to-many joins avoid duplicating roots when needed?
- Are COUNT, SUM, GROUP BY, and HAVING accurate?
- Are empty-set SUM and NULL semantics handled?
- Are sorting and pagination deterministic?
- Do results prevent cross-tenant leaks?
- Do bulk DML tests verify affected rows, version/cache/callback caveats?

## 138. Criteria Checklist

- Are dynamic fields and operators allowlisted?
- Are query values parsed as typed inputs upfront?
- Are mandatory tenant/visibility predicates impossible to skip?
- Is `root.get(untrustedPath)` avoided?
- Is the parentheses / AND / OR tree accurate?
- Are optional filters and empty lists tested?
- Are joins, subqueries, and cardinalities accurate?
- Does the count query construct a fresh root?
- Are sort fields, directions, and tie-breakers valid?
- Are generated SQL and results verified on a real database?

## 139. DTO Checklist

- Is the constructor expression FQCN exact?
- Are constructor argument order and types exact?
- Is nullability tested?
- Do `BigDecimal` precision/scale match the contract?
- Does the projection avoid exposing sensitive fields?
- Are tenant/role query guards intact?
- Are DTOs never treated as managed entities?
- Do interface projection aliases/getters align?
- Does the query avoid N+1 or stay within measured SQL budgets?
- Are serialization/API outputs tested per authorization rules?

## 140. Native SQL Checklist

- Tested against the real DB dialect and migrated schema?
- Are table/column aliases accurate?
- Are scalar `Number`, DECIMAL, timestamps, UUID, and JSON types accurate?
- Does `@SqlResultSetMapping` match aliases, types, and constructors?
- Do entity results select all mapped columns?
- Zero raw untrusted identifier/string concatenation?
- Are vendor functions, CTEs, windows, and JSON operators tested?
- Does bulk SQL enforce tenant/version/audit scopes?
- Is stale L1 state after native updates handled?
- Are FKs, constraints, triggers, and RLS verified on the real DB?

## 141. Transaction and CI Checklist

- Are `flush()/clear()` used intentionally?
- Do commit-time tests have real transaction boundaries?
- Do isolation/concurrency tests use independent EntityManagers?
- Are retries avoided inside rollback-only transactions?
- Are EntityManagers never shared across threads?
- Do assertions avoid assuming row order without `ORDER BY`?
- Do tests pass standalone and in parallel per policy?
- Are SQL logs / statement counts free of sensitive data?
- Are Testcontainers failures never silently swapped for another DB?
- Do regression tests cover provider/driver/schema upgrades?

---

## 142. Decision Flowchart for Choosing Query Test Types

```mermaid
flowchart TD
    A[JPA query to test] --> B{Uses native DB syntax?}
    B -->|Yes| C[Testcontainers/target DB + migrations]
    B -->|No| D{Dynamic or fixed query?}
    D -->|Fixed JPQL| E[JPQL integration test]
    D -->|Dynamic Criteria| F[Predicate/sort matrix + integration test]
    E --> G{DTO projection?}
    F --> G
    C --> G
    G -->|Yes| H[Assert DTO aliases/types/fields/nulls]
    G -->|No| I[Assert exact entities/IDs]
    H --> J[Assert tenant/filter/cardinality/order]
    I --> J
    J --> K[Flush/clear and transaction boundaries]
    K --> L[Count/pagination/security/performance tests]
    L --> M[Regression on target DB/provider]
```

A single query can use both Criteria and DTO projections; a native SQL query can also return DTOs. This chart guides **selecting assertions and environments**, not splitting query styles into four isolated silos.

## 143. Common Pitfalls

| Symptom | Cause | Testing/fixing approach |
|---|---|---|
| JPQL returns all tenants | Missing tenant guard | Seed matching BETA row + assert exact IDs |
| Test passes even though query skipped DB write | Inspecting managed state only | Flush/clear/new context |
| H2 passes, PostgreSQL fails | Different dialect/schema | Testcontainers target DB |
| JOIN duplicates Orders | To-many cardinality | EXISTS/distinct and exact counts |
| Count too high | Counting joined rows | Count distinct root / EXISTS |
| Duplicate or skipped pages | Non-unique sort | Stable tie-breaker |
| Date query misses rows | Wrong boundary/timezone | Half-open range tests |
| SUM returns null causing NPE | Empty aggregate | Test empty set / coalesce |
| DTO constructor fails | Wrong FQCN/types/args | Execute real projection |
| DTO fields swapped | Same type, wrong position | Assert field-level values |
| Native COUNT ClassCastException | Different numeric return type | Assert Number/conversion |
| Native entity missing columns | Incomplete projection | Full columns or DTO |
| Alias mapping error | `@ColumnResult` alias mismatch | Integration mapping test |
| Native UPDATE shows new DB value yet stale entity | L1 stale | Clear/refresh/new context |
| Bulk DML skips `@Version` | Bypasses managed lifecycle | Test explicit version contract |
| OR filter leaks another tenant | Missing parentheses | Security fixture + grouping test |
| LIKE query matches too broadly | Unescaped wildcards | Literal wildcard test cases |
| Spring test misses commit failure | Default test rollback | Real transaction completion test |
| Test asserts brittle SQL text | Provider aliases vary | Assert behavior / statement budget |
| N+1 goes undetected | Asserting only result list | Count SQL statements |
| Query test depends on run order | Shared mutable DB fixtures | Isolate/reset state |
| Dynamic field parser leaks data | Missing allowlist | Reject unknown/sensitive fields |
| Slow query in production | Tiny test dataset, missing indexes | Plan/performance tests |
| Native CTE/window behaves wrongly | Dialect/partition/sort differences | Real DB tests |
| Cache returns another tenant's DTO | Wrong cache key/scope | Multi-tenant cache test |

## 144. Summary

**Testing JPA queries means testing data semantics and persistence boundaries**, not merely checking whether code compiles or a query returns a row.

Key points to remember:

1. **JPQL tests verify entity/property names, join semantics, nulls, aggregates, and exact expected IDs.**
2. **Criteria tests verify predicate combinations, AND/OR grouping, dynamic allowlists, separate root/count queries, and sorting.**
3. **DTO projection tests verify constructor/alias/type/order/nulls and authorization**, not merely list size.
4. **Native SQL must execute against the real database dialect and migrated schema**, especially for scalar conversions, vendor functions, mappings, and bulk writes.
5. **Fixtures need counterexamples**, including multi-tenant rows, 0/many children, matching sort keys, nulls, soft deletes, and boundary values.
6. **Flush synchronizes SQL without committing; clear drops L1 managed state without clearing L2 caches or rollback-only markers.**
7. **Spring transactional tests can hide commit-time failures**, requiring real transaction boundaries for those cases.
8. **COUNT of join rows differs from COUNT of distinct roots**, and pagination requires deterministic ordering.
9. **SUM/BigDecimal/Instant/enum/NULL have type and boundary semantics that must be explicitly asserted.**
10. **Native/bulk SQL does not auto-refresh managed state or enforce `@Version`/callbacks like managed updates.**
11. **Tenant and authorization assertions belong in JPQL, Criteria, DTO, native, count, export, and cache tests.**
12. **Statement count / query plan tests catch N+1 and slow queries**, yet keep them separate from correctness assertions using realistic setups.
13. **Never share an EntityManager across threads; concurrency tests need independent transactions and deterministic coordination.**
14. **CI must separate query bugs from test infrastructure failures and provider/dialect incompatibilities.**
15. **A strong regression test specifies which records must appear and which records must be absent**, making broken queries fail unmistakably.

When deliberately testing the same dataset across **JPQL, Criteria, DTO projections, and native SQL**, developers catch discrepancies across query semantics, JPA persistence contexts, mapping types, and database dialects long before they become production data bugs or security vulnerabilities.
