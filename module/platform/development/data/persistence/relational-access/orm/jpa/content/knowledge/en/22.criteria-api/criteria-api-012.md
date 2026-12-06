# Verifying SQL Generated from Criteria Queries in JPA

Jakarta Persistence (JPA) **Criteria API** lets you construct queries using typed Java objects such as `CriteriaBuilder`, `CriteriaQuery`, `Root`, `Join`, and `Predicate`. However, the program **does not send the Criteria tree directly to the database**: the JPA provider interprets the query tree into SQL tailored to the entity mappings, database dialect, fetch plan, pagination, and persistence context state.

Therefore, when a Criteria query returns wrong results or runs slowly, reading the Criteria code alone is not enough. You need to **verify the actual SQL generated and executed**, the bound parameter values, the number of database round trips, and the database execution plan.

For example, the code:

~~~java
query.where(
    cb.equal(root.get("status"), OrderStatus.CONFIRMED)
);
~~~

might suggest SQL like:

~~~sql
SELECT ...
FROM purchase_orders o
WHERE o.status = ?;
~~~

Yet the final SQL may include additional JOINs, ORDER BY clauses, LIMIT/OFFSET clauses, discriminator columns, filter predicates, enum representations, and secondary queries depending on the mapping and provider. A hand-written SQL mental translation should never be treated as proof of what actually ran.

This lesson belongs to **Data Persistence Relational Access ORM JPA**, chapter **Criteria API**, focusing on an actionable verification workflow:

1. Construct Criteria queries with clear intent and test inputs.
2. Observe **SQL and JDBC bind parameters** at the actual moment of execution.
3. Cross-check **query semantics, JOIN, WHERE, ORDER BY, and pagination** against business requirements.
4. Detect **redundant SQL, N+1, pre-query flushes, duplicate rows**, and provider/dialect behaviors.
5. Verify against a **real database**, using `EXPLAIN` and integration tests when needed.
6. Distinguish which findings are **JPA-portable** and which apply specifically to **Hibernate, EclipseLink, or a particular database version**.

The goal is not to force every provider to emit identical SQL. The goal is to know **what database behavior a Criteria snippet actually produces** and whether that behavior is accurate, safe, and efficient.

---

## 1. Path from Criteria to SQL

High-level diagram:

~~~text
Java Application
    |
    | CriteriaBuilder, CriteriaQuery, Root, Join, Predicate
    v
Criteria Query Tree (JPA model)
    |
    | EntityManager.createQuery(criteria)
    v
JPA provider / query engine
    |
    +-- Metadata @Entity, @Table, @Column, @ManyToOne...
    +-- Dialect PostgreSQL / MySQL / Oracle / ...
    +-- Mapping enum, ID, converter, inheritance, filters
    +-- Fetch plan and query hints
    +-- Pagination / locking / flush mode
    |
    v
SQL + JDBC PreparedStatement
    |
    +-- SQL with placeholders ?, $1... depending on logging layer
    +-- Parameter values/types bound separately
    |
    v
Database
    |
    +-- Parse / optimize / execute
    +-- Index scan, seq scan, join, sort, limit...
    |
    v
ResultSet
    |
    v
Entity, DTO, scalar, or Tuple
~~~

There are **three layers** to inspect separately:

| Layer | What to confirm | Tools |
| --- | --- | --- |
| Criteria/JPA | Condition tree is right, correct entity/attribute chosen, expected result types | Reading Criteria expressions, result integration tests |
| Provider/JDBC | Which SQL is emitted, how parameters are bound, statement count | Hibernate/EclipseLink logging, JDBC proxy, `StatementInspector` |
| Database | Execution plan, rows processed, index usage, actual latency | SQL logs, `EXPLAIN`, `EXPLAIN ANALYZE`, DB monitoring |

**SQL logs and execution plans answer two different questions.** Logs show which SQL statement the provider sent; plans show how the database chose to execute it.

### 1.1. Creating a query does not mean SQL has executed

Three operations:

~~~java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

// Build Root, Predicate, Order...
TypedQuery<PurchaseOrder> q = em.createQuery(cq);

List<PurchaseOrder> rows = q.getResultList();
~~~

have distinct milestones:

- `cb.createQuery(...)` constructs the Criteria structure.
- `em.createQuery(cq)` creates the query object; the provider may validate or prepare a query plan.
- `q.getResultList()` is normally where the SELECT query executes.
- Likewise, `getSingleResult()` or `executeUpdate()` serves as the execution point for the corresponding query type.
- The provider may emit SQL **before SELECT** if pending changes in the transaction need to be flushed.

Do not turn on SQL logging and conclude Criteria “produces no SQL” simply because an execution method has not yet been invoked.

### 1.2. There is no standard JPA API to retrieve full rendered SQL

`CriteriaQuery` is a logical structure; JPA **does not define** a portable call such as:

~~~java
String sql = criteriaQuery.toSql(); // Does not exist in standard JPA.
~~~

`criteriaQuery.toString()` is not a contract returning executable SQL. Some providers offer internal APIs or unwrap/debug mechanisms to inspect query plans, but class names, formats, and behaviors can change across versions.

To know the SQL actually executed in a specific environment, **observe the JDBC/SQL logging path** rather than relying on `toString()`.

## 2. Example model: customers and orders

To ground the discussion in a concrete scenario, suppose the application needs to find **confirmed** orders created after a given timestamp belonging to customers whose email starts with a given prefix, ordered by creation time descending and paginated.

### 2.1. Status enum

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

### 2.2. Customer entity

~~~java
package com.example.shop.domain;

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
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", nullable = false, unique = true)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {
    }

    public Customer(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
~~~

### 2.3. PurchaseOrder entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
~~~

### 2.4. OrderLine entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    protected OrderLine() {
    }
}
~~~

The `OrderLine` entity is used purely to illustrate fetching and SQL statement counts in later sections.

### 2.5. Intended schema

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(255) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(15,2) NOT NULL,
    CONSTRAINT fk_purchase_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_code VARCHAR(255) NOT NULL,
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
~~~

This is an **illustrative** schema, not mandatory provider-generated DDL. Actual DDL depends on your database and migrations. When verifying SQL, check against the **schema of the running environment**, not merely annotations or projected diagrams.

## 3. Building a Criteria query with explicit conditions

A search method:

~~~java
package com.example.shop.repository;

import com.example.shop.domain.Customer;
import com.example.shop.domain.OrderStatus;
import com.example.shop.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Root;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Locale;

public class OrderSearchRepository {

    private final EntityManager em;

    public OrderSearchRepository(EntityManager em) {
        this.em = em;
    }

    public List<PurchaseOrder> findOrders(
            OrderStatus status,
            LocalDateTime fromTime,
            String customerEmailPrefix,
            int offset,
            int limit) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<PurchaseOrder> cq =
            cb.createQuery(PurchaseOrder.class);

        Root<PurchaseOrder> order =
            cq.from(PurchaseOrder.class);

        Join<PurchaseOrder, Customer> customer =
            order.join("customer", JoinType.INNER);

        ParameterExpression<OrderStatus> statusParam =
            cb.parameter(OrderStatus.class, "status");

        ParameterExpression<LocalDateTime> fromParam =
            cb.parameter(LocalDateTime.class, "fromTime");

        ParameterExpression<String> prefixParam =
            cb.parameter(String.class, "prefix");

        cq.select(order)
          .where(
              cb.and(
                  cb.equal(order.get("status"), statusParam),
                  cb.greaterThanOrEqualTo(
                      order.get("createdAt"),
                      fromParam
                  ),
                  cb.like(
                      cb.lower(customer.get("email")),
                      prefixParam
                  )
              )
          )
          .orderBy(
              cb.desc(order.get("createdAt")),
              cb.desc(order.get("id"))
          );

        TypedQuery<PurchaseOrder> query = em.createQuery(cq);

        return query
            .setParameter("status", status)
            .setParameter("fromTime", fromTime)
            .setParameter(
                "prefix",
                customerEmailPrefix.toLowerCase(Locale.ROOT) + "%"
            )
            .setFirstResult(offset)
            .setMaxResults(limit)
            .getResultList();
    }
}
~~~

Calling it:

~~~java
List<PurchaseOrder> orders = repository.findOrders(
    OrderStatus.CONFIRMED,
    LocalDateTime.of(2026, 10, 1, 0, 0),
    "hana@",
    0,
    20
);
~~~

**Note:** the example assumes inputs have been validated, `offset >= 0`, and `limit > 0`; if the prefix comes from user input, `%` and `_` wildcards must be escaped when literal substring matching is desired. Likewise, caller authorization to access customer data must be checked separately.

### 3.1. Reading the query at the Criteria level

Interpret each component before looking at SQL:

| Java construct | Query meaning |
| --- | --- |
| `cq.from(PurchaseOrder.class)` | Root entity is `PurchaseOrder` |
| `order.join("customer", INNER)` | Only include orders with a matching customer via inner join |
| `cb.equal(order.get("status"), statusParam)` | Filter by status |
| `cb.greaterThanOrEqualTo(..., fromParam)` | Only include orders created at or after the timestamp |
| `cb.lower(customer.get("email"))` | Lowercase email for matching |
| `cb.like(..., prefixParam)` | Match email by prefix |
| `orderBy(createdAt DESC, id DESC)` | Sort descending, using ID as tie-breaker for equal timestamps |
| `setFirstResult(offset)` | Skip an initial number of results |
| `setMaxResults(limit)` | Cap the number of returned results |

You can write a **logically equivalent** JPQL query:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
  AND o.createdAt >= :fromTime
  AND LOWER(c.email) LIKE :prefix
ORDER BY o.createdAt DESC, o.id DESC
~~~

However, **equivalent JPQL does not mean provider-generated SQL will match** a hand-written translation identically.

### 3.2. Illustrative SQL, not yet observed output

A relational database might receive SQL like:

~~~sql
SELECT
    o.id,
    o.customer_id,
    o.status,
    o.created_at,
    o.total_amount
FROM purchase_orders o
INNER JOIN customers c
    ON c.id = o.customer_id
WHERE o.status = ?
  AND o.created_at >= ?
  AND LOWER(c.email) LIKE ?
ORDER BY o.created_at DESC, o.id DESC
OFFSET ? ROWS
FETCH NEXT ? ROWS ONLY;
~~~

The `?` placeholders would be bound, for example:

~~~text
status    = CONFIRMED
fromTime  = 2026-10-01T00:00:00
prefix    = hana@%
offset    = 0
limit     = 20
~~~

**This is a logical visualization, not recorded logs.** PostgreSQL, MySQL, and other dialects may render pagination using `LIMIT/OFFSET`, `FETCH FIRST`, outer wrapper queries, or other forms. The provider may also add aliases, `CAST` expressions, extra conditions, or reorder parameters in the SQL.

The purpose of verification is to confirm these expectations against **actual SQL**.

## 4. What to capture from actual SQL

When opening SQL logs, do not just check for the word `SELECT`. Inspect:

1. **Root table:** is it actually `purchase_orders`?
2. **JOIN:** is the join to `customers` an `INNER JOIN` or another type, and is the `ON` condition right?
3. **WHERE:** are `status`, `created_at` bound, and `LOWER(email) LIKE` all present?
4. **Bind parameters:** are the bound values and types right?
5. **ORDER BY:** are both `created_at DESC, id DESC` included?
6. **Pagination:** was pagination pushed down into database limits?
7. **SELECT list:** does it select only the needed columns or too much data?
8. Are there **secondary SELECTs** loading EAGER/LAZY associations?
9. Are there **unexpected INSERT/UPDATE/DELETE statements** caused by pre-query flushes?
10. How many total statements are issued for one business operation?
11. How many times does the same query execute?
12. Which indexes and execution plan does the database use?

A query that returns correct rows while emitting 101 SQL statements for 100 records still needs review. Likewise, a query emitting one SQL statement that scans an entire large table can also perform poorly.

## 5. Enabling SQL logging with Hibernate

**Hibernate** is a widely used JPA provider. The configuration examples below target **Hibernate 6.x** (typically used with Jakarta Persistence), while noting differences from Hibernate 5.

### 5.1. Logging setup in Spring Boot

In `application.properties` for **development/test environments**:

~~~properties
# Avoid printing SQL twice to System.out.
spring.jpa.show-sql=false

# Hibernate 6.x: rendered SQL.
logging.level.org.hibernate.SQL=DEBUG

# Hibernate 6.x: JDBC bind parameters.
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Example log output might look like:

~~~text
DEBUG org.hibernate.SQL -
    select o1_0.id, o1_0.customer_id, o1_0.status, ...
    from purchase_orders o1_0
    join customers c1_0 on c1_0.id = o1_0.customer_id
    where o1_0.status = ?
      and o1_0.created_at >= ?
      and lower(c1_0.email) like ?
    order by o1_0.created_at desc, o1_0.id desc
    offset ? rows fetch first ? rows only

TRACE org.hibernate.orm.jdbc.bind -
    binding parameter (1:VARCHAR) <- [CONFIRMED]
TRACE org.hibernate.orm.jdbc.bind -
    binding parameter (2:TIMESTAMP) <- [2026-10-01T00:00]
TRACE org.hibernate.orm.jdbc.bind -
    binding parameter (3:VARCHAR) <- [hana@%]
~~~

**Sample logs are illustrative only.** Alias names, parameter ordering, and formatting depend on the Hibernate version and dialect.

In **Hibernate 5.x**, the logger commonly used to observe bound values was:

~~~properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
~~~

Do not apply Hibernate 5 logger configuration to Hibernate 6 and conclude “Hibernate is not binding parameters”; logger names changed across generations.

### 5.2. Without Spring Boot

With Logback, you can configure the corresponding loggers in `logback.xml`:

~~~xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d %-5level %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <logger name="org.hibernate.SQL" level="DEBUG"/>
    <logger name="org.hibernate.orm.jdbc.bind" level="TRACE"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

This is a sample configuration for projects using Logback/SLF4J. If you use Log4j2, JUL, or a Jakarta EE server, use your system's actual logging mechanism.

### 5.3. Can `hibernate.show_sql` be used?

Some Hibernate configurations support:

~~~properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.highlight_sql=true
~~~

These can help for quick experiments. However, `show_sql` usually prints directly to standard output and does not integrate cleanly with logging formats, levels, or correlation IDs. In projects requiring controlled observability, prefer dedicated loggers.

`format_sql` improves readability but **does not alter SQL semantics**. Never infer that a query runs faster just because its SQL looks nicely formatted.

### 5.4. Warning: bind logs can expose sensitive data

JDBC bind `TRACE` logs can record:

- Emails and phone numbers.
- Customer codes, tokens, or credentials if inadvertently used in queries.
- Financial figures and personal information.
- User-entered search parameters.

Therefore:

- Enable bind logging only in controlled environments.
- Use **synthetic test data** when sharing logs.
- Do not turn on blanket `TRACE` logging in production without a security policy.
- Restrict log retention, access permissions, and usage scope.
- When monitoring production, prefer **redacted/masked** metrics/traces or summaries free of sensitive parameter values.

**SQL observability must go hand in hand with log data governance.**

## 6. Enabling SQL logging with EclipseLink

**EclipseLink** is another JPA provider. Its logging configuration **differs from Hibernate**.

Example in `persistence.xml`:

~~~xml
<persistence-unit name="shopPU">
    <provider>
        org.eclipse.persistence.jpa.PersistenceProvider
    </provider>

    <class>com.example.shop.domain.Customer</class>
    <class>com.example.shop.domain.PurchaseOrder</class>
    <class>com.example.shop.domain.OrderLine</class>

    <properties>
        <property
            name="eclipselink.logging.level.sql"
            value="FINE"/>
        <property
            name="eclipselink.logging.parameters"
            value="true"/>
    </properties>
</persistence-unit>
~~~

With the appropriate configuration and logging adapter, EclipseLink can log SQL and parameter values.

Notes:

- `eclipselink.logging.*` properties are **EclipseLink extensions**, not portable JPA properties.
- Log formatting, verbosity, and actual logger routing vary by version and configuration.
- `eclipselink.logging.parameters=true` carries the same data exposure risk as Hibernate bind logging.
- Do not copy `logging.level.org.hibernate.SQL` into an EclipseLink-only application and expect to see SQL.

### 6.1. Does standard JPA define a universal logging property?

There is no standard `jakarta.persistence.show_sql` property behaving identically across all providers. If a project needs uniform logging across providers, observe at the **JDBC DataSource proxy** layer or via database logging rather than relying on ORM-specific loggers.

Even then, a JDBC proxy must be configured carefully to avoid duplicate logging and leaking sensitive values.

## 7. Distinguishing SQL templates from bind parameters

Prepared SQL statements typically contain placeholders:

~~~sql
SELECT *
FROM purchase_orders
WHERE status = ?
  AND created_at >= ?;
~~~

The JDBC `PreparedStatement` binds values separately:

~~~text
parameter 1: VARCHAR    -> "CONFIRMED"
parameter 2: TIMESTAMP  -> 2026-10-01T00:00:00
~~~

### 7.1. Why looking at SQL alone is insufficient

If the SQL is:

~~~sql
WHERE status = ?
~~~

yet the API returns wrong data, the root cause may lie not in SQL structure but in the bound value:

~~~text
Expected: CONFIRMED
Actual:   CANCELLED
~~~

Or:

~~~text
Expected fromTime: 2026-10-01T00:00
Actual fromTime:   2026-11-01T00:00
~~~

Hence, check **placeholders, parameter positions, types, and bound values**.

### 7.2. SQL parameter order does not necessarily match Criteria names

Criteria:

~~~java
ParameterExpression<OrderStatus> statusParam =
    cb.parameter(OrderStatus.class, "status");
~~~

has the name `status` at the JPA layer, yet JDBC can use positional parameters `1`, `2`, `3`. The provider is free to reorganize SQL and parameter bindings, for instance putting JOIN conditions or pagination parameters in other positions.

**Never assume SQL parameter #1 always matches the first Criteria parameter appearing in Java code.** Inspect logs alongside the exact statement and actual binding order.

### 7.3. SQL types can differ from Java types

For example:

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

In Java, the parameter has type `OrderStatus`. However, the DB may receive a `VARCHAR` string or a vendor-specific enum type depending on the mapping.

Similarly, `LocalDateTime` may bind as `TIMESTAMP`. With `Instant` or `OffsetDateTime`, time zone/JDBC type handling varies across providers, drivers, and databases.

A bind type mismatch sometimes surfaces only when examining SQL-level logs or when the database rejects a type mismatch. Do not assume from `ParameterExpression<T>` that the final SQL type is guaranteed to be right.

## 8. When SQL executes: `getResultList`, auto flush, and caches

An integration test might run:

~~~java
PurchaseOrder managed = em.find(PurchaseOrder.class, orderId);

// Mutate managed entity.
managed.changeStatus(OrderStatus.CONFIRMED);

// Run Criteria SELECT.
List<PurchaseOrder> rows =
    em.createQuery(criteriaQuery).getResultList();
~~~

With `FlushModeType.AUTO`, the JPA provider may synchronize pending changes before executing the SELECT to preserve query semantics.

The log may show:

~~~text
UPDATE purchase_orders SET status = ? WHERE id = ?
SELECT ... FROM purchase_orders WHERE status = ?
~~~

When asking “What SQL does Criteria generate?”, distinguish:

- `UPDATE` triggered by **flushing** managed changes before the query.
- `SELECT` produced by the **Criteria query**.
- Extra `SELECT` statements caused by **association fetching**.
- Schema/sequence SQL or unrelated SQL from the same transaction.

### 8.1. Do not measure queries right after fixture writes without separating logs

If a test runs:

~~~java
em.persist(customer);
em.persist(order);

// Measure SQL here.
List<PurchaseOrder> rows = em.createQuery(cq).getResultList();
~~~

the `SELECT` may be accompanied by automatic `INSERT` flushes. When isolating the `SELECT` query measurement:

~~~java
em.flush();
em.clear();

// Start recording SQL here.
List<PurchaseOrder> rows = em.createQuery(cq).getResultList();
~~~

`flush()` pushes pending changes, and `clear()` detaches managed entities from the context. This is a technique for **isolating measurements in tests**; it does not mean production code should call flush/clear before every query.

### 8.2. Persistence context cache vs. query cache

When calling `em.find(Entity.class, id)` for an already-managed entity, JPA can return the entity from the first-level cache without issuing a new SELECT. However, a SELECT Criteria query usually still executes according to query semantics; returning managed instances for the same ID does not mean the SELECT query did not run.

Some providers also support a query cache or second-level cache, making observed SQL counts dependent on configuration. For repeatable measurements, you must know:

- Which entities are already in the persistence context?
- Is the query cache enabled?
- Is the second-level cache enabled?
- Has test fixture data been flushed/committed?
- Are other transactions concurrently modifying data?

Do not equate “saw no SQL” with “Criteria is not running” before checking caches and execution timing.

## 9. Comparing Criteria against equivalent JPQL

A useful verification technique is writing a semantically equivalent JPQL query:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
  AND o.createdAt >= :fromTime
  AND LOWER(c.email) LIKE :prefix
ORDER BY o.createdAt DESC, o.id DESC
~~~

Then execute both Criteria and JPQL with the same parameters and dataset, and compare **business results**.

JPQL example:

~~~java
List<PurchaseOrder> jpqlRows = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.status = :status
      AND o.createdAt >= :fromTime
      AND LOWER(c.email) LIKE :prefix
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.CONFIRMED)
.setParameter("fromTime", fromTime)
.setParameter("prefix", "hana@%")
.setMaxResults(20)
.getResultList();
~~~

Comparison:

| Criterion | Criteria | JPQL |
| --- | --- | --- |
| Root entity | `Root<PurchaseOrder>` | `FROM PurchaseOrder o` |
| Join | `root.join("customer")` | `JOIN o.customer c` |
| Status | `cb.equal(...)` | `o.status = :status` |
| Time | `cb.greaterThanOrEqualTo(...)` | `o.createdAt >= :fromTime` |
| Email | `cb.like(cb.lower(...))` | `LOWER(c.email) LIKE :prefix` |
| Sort | `orderBy(...)` | `ORDER BY ...` |
| Pagination | `setMaxResults(...)` | `setMaxResults(...)` |

The aim is to confirm Criteria did not accidentally omit a predicate, invert a condition, or join the wrong association.

**Do not expect the two queries to render byte-for-byte identical SQL.** The provider may rename aliases, reorder expressions, choose an equivalent join strategy, or place filters differently. Returning identical rows also does not yet prove identical performance.

## 10. JOIN: a frequent source of unexpected SQL

### 10.1. `INNER JOIN` can drop entities lacking the association

Criteria:

~~~java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.INNER);
~~~

Logical SQL:

~~~sql
FROM purchase_orders o
INNER JOIN customers c ON c.id = o.customer_id
~~~

If the association is nullable, orders without a customer will not appear in the results.

In our example model, `@ManyToOne(optional=false)` and a `NOT NULL` FK reflect the domain constraint. With optional associations, however, consider `LEFT JOIN`.

### 10.2. `LEFT JOIN` to retain parent rows without children

For example, to fetch all orders along with optional customer data:

~~~java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.LEFT);
~~~

Logical SQL:

~~~sql
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
~~~

However, if you put a mandatory condition on a customer column in `WHERE`:

~~~java
cb.equal(customer.get("email"), "a@example.com")
~~~

rows with no customer are still eliminated because comparing against `NULL` does not satisfy the predicate. The SQL may **say `LEFT JOIN` yet behave like `INNER JOIN` for that filter**.

When verifying SQL, do not stop at seeing the keyword `LEFT`; inspect conditions in both `WHERE` and `ON`.

### 10.3. `ON` and `WHERE` are not equivalent with `LEFT JOIN`

Suppose the application wants all orders, while only joining customers whose email satisfies a condition.

Criteria can attach the predicate via `Join.on(...)`:

~~~java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.LEFT);

customer.on(
    cb.like(
        cb.lower(customer.get("email")),
        cb.parameter(String.class, "prefix")
    )
);
~~~

Logical SQL:

~~~sql
LEFT JOIN customers c
    ON c.id = o.customer_id
   AND LOWER(c.email) LIKE ?
~~~

Putting that predicate in `WHERE` instead of `ON` makes orders without matching customers disappear. With outer joins, **predicate placement is part of query semantics**.

SQL verification must confirm predicates sit in the right clause whenever retaining root rows matters to the business requirement.

## 11. Joining across collections can multiply rows

Suppose an order has three order lines. Criteria:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

root.join("lines", JoinType.INNER);

cq.select(root);
~~~

Logical SQL:

~~~sql
SELECT o.*
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id;
~~~

If `Order#1` has three lines, SQL can return three rows all having `o.id = 1`. Depending on the query and provider, the entity list returned by JPA may contain duplicates or be deduplicated by the provider depending on version/semantics.

### 11.1. Use `distinct` when unique roots are required

~~~java
cq.select(root).distinct(true);
~~~

This requests unique root results at the JPA level; rendered SQL may include `DISTINCT` or the provider may deduplicate in memory.

Understand the trade-offs:

- `distinct(true)` changes result semantics.
- SQL `DISTINCT` can incur sorting/hashing overhead.
- With collection fetches or multi-column selections, SQL `DISTINCT` does not automatically solve pagination correctly.
- Do not use `distinct` to hide a broken join creating unintended cardinality.

### 11.2. Tests must verify both element count and identity

Example fixture:

~~~text
Order #101 -> Line #1, #2, #3
Order #102 -> Line #4
~~~

The joined SQL can return four rows. Business logic wants **two orders**.

A verification check should not just assert:

~~~java
assertFalse(orders.isEmpty());
~~~

but verify the unique ID count and expected list of IDs. Even when the database runs valid SQL, the Criteria query can still have wrong semantics if it returns an unexpected number of elements.

## 12. Regular join vs. fetch join

Criteria:

~~~java
root.join("customer", JoinType.INNER);
~~~

uses the association for joining/filtering. It **does not guarantee `root.getCustomer()` is eagerly loaded** once the query returns.

If the service immediately reads `customer` after the query, you can choose:

~~~java
root.fetch("customer", JoinType.INNER);
~~~

This expresses a **fetch join**: the provider is asked to load the association while querying the owner.

Single-entity fetch example:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

order.fetch("customer", JoinType.INNER);

cq.select(order)
  .where(cb.equal(order.get("id"), cb.parameter(Long.class, "id")));

PurchaseOrder result = em.createQuery(cq)
    .setParameter("id", orderId)
    .getSingleResult();
~~~

In SQL, the provider can typically join `customers` and select customer columns, though exact mechanics depend on the provider and fetch plan.

### 12.1. N+1 when joining solely for filtering

Suppose you fetch 100 orders via Criteria, then loop:

~~~java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getEmail());
}
~~~

If `customer` is lazy and unloaded, the provider can issue extra SELECT statements when accessing `customer`. The number of statements depends on distinct customers, first-/second-level caches, and batching; do not claim it is always strictly 101 queries.

Watch for this pattern in logs:

~~~text
SELECT orders...
SELECT customer WHERE id = ...
SELECT customer WHERE id = ...
SELECT customer WHERE id = ...
...
~~~

If SQL logs show repeated SELECTs by customer ID, review the fetch strategy:

- Fetch join `customer` when the view needs customer data.
- Use a DTO projection selecting email directly.
- Use an entity graph.
- Use batch fetching as supported by the provider.
- Redesign the query or returned payload.

### 12.2. Collection fetch joins and pagination are a risky area

For example:

~~~java
root.fetch("lines", JoinType.LEFT);
query.setMaxResults(20);
~~~

One order with many lines generates multiple SQL rows. Limiting to 20 **SQL rows** is not equivalent to paginating 20 **Order entities**.

Providers may:

- Not apply SQL pagination the way you expected.
- Paginate in memory after fetching many rows.
- Emit warnings or throw errors depending on configuration.
- Apply alternative techniques to preserve semantics.

When verifying Criteria SQL with a collection fetch, inspect whether **`LIMIT/OFFSET` actually caps rows at the database**, how much data is read, and how many root entities come back.

When paginating parents with collections, common patterns include:

1. Query parent IDs with filters, sorting, and pagination.
2. Query parents along with needed associations for those IDs.
3. Re-establish ordering in the application layer if necessary.
4. Or use use-case-specific projections instead of fetching entire collections.

Do not slap on `distinct(true)` and assume all pagination problems are solved.

## 13. `ORDER BY` and pagination stability

If a query sorts only by:

~~~java
cq.orderBy(cb.desc(root.get("createdAt")));
~~~

two orders can share the exact same `createdAt`. The database may return them in arbitrary order without a tie-breaker.

With `setFirstResult` / `setMaxResults`, that nondeterminism can cause an entity to appear on two pages or get skipped between requests, even when underlying data has not changed.

Add a unique tie-breaker:

~~~java
cq.orderBy(
    cb.desc(root.get("createdAt")),
    cb.desc(root.get("id"))
);
~~~

Verify in SQL that **both `ORDER BY` terms are present**.

### 13.1. `LIMIT/OFFSET` is rendered per dialect

JPQL/Criteria do not tie you to a single SQL pagination syntax. At the JPA layer:

~~~java
query.setFirstResult(40);
query.setMaxResults(20);
~~~

can render as:

~~~sql
LIMIT ? OFFSET ?
~~~

or:

~~~sql
OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
~~~

or another syntax. Confirm that the **right page of results is returned** and **pagination is pushed down to the DB when appropriate**, rather than asserting literally for the keyword `LIMIT`.

### 13.2. Offset pagination still has inherent limits

Even with valid SQL, if a user views page 1 and new records are inserted before page 2 is fetched, offset pagination can still return duplicates or skip rows across requests.

That is a snapshot/transaction and pagination-strategy issue, not a Criteria syntax bug. For large, rapidly changing datasets, consider **keyset pagination** over an appropriate sort key pair.

## 14. Verifying Criteria `COUNT` queries

A paginated API typically runs two queries:

1. A data query with filters, sorting, and limit.
2. A COUNT query with the **same business filters**, though not necessarily identical joins or fetches.

Example:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(cb.count(order))
  .where(
      cb.and(
          cb.equal(
              order.get("status"),
              cb.parameter(OrderStatus.class, "status")
          ),
          cb.like(
              cb.lower(customer.get("email")),
              cb.parameter(String.class, "prefix")
          )
      )
  );

Long count = em.createQuery(cq)
    .setParameter("status", OrderStatus.CONFIRMED)
    .setParameter("prefix", "hana@%")
    .getSingleResult();
~~~

Typical SQL shape:

~~~sql
SELECT COUNT(o.id)
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?
  AND LOWER(c.email) LIKE ?;
~~~

This is illustrative; the provider might emit `COUNT(*)` or another form with equivalent semantics.

### 14.1. When counts get inflated by collection joins

If you count orders while joining `order.lines`, an order with multiple lines can appear multiple times:

~~~java
cq.select(cb.count(order));
~~~

When the business wants the count of **unique orders**, consider:

~~~java
cq.select(cb.countDistinct(order));
~~~

Or redesign the query to use `EXISTS` when appropriate, avoiding row-multiplying joins altogether.

For example, “count orders containing at least one line for product X” can often be written with an `EXISTS` subquery so order rows are never multiplied.

### 14.2. Data query and count query must share the same filters

If the data query has:

~~~text
status = CONFIRMED
createdAt >= fromTime
customer.email LIKE prefix
~~~

while the count query only checks:

~~~text
status = CONFIRMED
~~~

the reported page count will be wrong even though **both SQL queries are individually valid**.

Do not just count query executions; verify that **predicate sets** and count semantics match.

## 15. Selecting entities vs. selecting DTO/projections

Criteria:

~~~java
cq.select(root);
~~~

instructs the provider to materialize `PurchaseOrder` entities. SQL may need all mapped columns to construct entities and track managed state.

If a UI view only needs ID, creation timestamp, and amount, use a DTO projection:

~~~java
public record OrderPreview(
    Long id,
    java.time.LocalDateTime createdAt,
    java.math.BigDecimal totalAmount
) {
}
~~~

Criteria:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderPreview> cq =
    cb.createQuery(OrderPreview.class);

Root<PurchaseOrder> o = cq.from(PurchaseOrder.class);

cq.select(
    cb.construct(
        OrderPreview.class,
        o.get("id"),
        o.get("createdAt"),
        o.get("totalAmount")
    )
);
~~~

The SQL may only need:

~~~sql
SELECT o.id, o.created_at, o.total_amount
FROM purchase_orders o;
~~~

A query returning full entities can incur different materialization and fetch costs compared to a DTO query, even for the exact same row count.

### 15.1. Read SQL to confirm projection efficiency

When using `cb.construct(...)`, check whether the SQL selects only the needed columns. Avoid `SELECT entity` followed by mapping in Java when extra column volume is large and a direct projection works.

However, DTOs are unmanaged by JPA and receive no dirty checking. They fit read/API responses rather than domain update workflows.

### 15.2. Watch types with `Tuple` and `Object[]`

A multi-select Criteria query can return `Tuple` or `Object[]`:

~~~java
CriteriaQuery<jakarta.persistence.Tuple> cq =
    cb.createTupleQuery();

Root<PurchaseOrder> root = cq.from(PurchaseOrder.class);

cq.multiselect(
    root.get("id").alias("orderId"),
    root.get("totalAmount").alias("amount")
);

List<jakarta.persistence.Tuple> rows =
    em.createQuery(cq).getResultList();
~~~

If the SQL returns the right data yet Java throws a cast error, inspect **projection types and result mapping**, not just `WHERE`.

Aliases on `Tuple` are logical selection aliases and do not necessarily match SQL column aliases generated by the provider. Never rely on internal SQL aliases when reading `Tuple` values if explicit JPA aliases are defined.

## 16. Using SQL logging to detect unexpected flushes

A transaction modifies a managed entity and then executes a Criteria SELECT:

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

// Assume PurchaseOrder has a setter/method updating status.
order.confirm();

List<PurchaseOrder> matches =
    em.createQuery(criteriaQuery).getResultList();

em.getTransaction().commit();
~~~

Under `FlushModeType.AUTO`, the provider may ensure pending changes are visible to the SELECT query. Logs may therefore show:

~~~text
SELECT ... FROM purchase_orders WHERE id = ?
UPDATE purchase_orders SET status = ? WHERE id = ?
SELECT ... FROM purchase_orders WHERE status = ?
COMMIT
~~~

If during a measurement you count three SQL statements and conclude “a single Criteria query generates three statements,” you conflated separate operations:

- The initial `find` can issue a SELECT.
- Pre-query flush can issue an UPDATE.
- The final Criteria query issues a SELECT.

**Isolate the measurement scope**, use pre-prepared fixtures, and maintain known persistence context state.

### 16.1. `FlushModeType.COMMIT` is not a tool to skip consistency

You can configure:

~~~java
em.setFlushMode(jakarta.persistence.FlushModeType.COMMIT);
~~~

However, query semantics with uncommitted pending changes may not match `AUTO` mode. Do not switch to `COMMIT` merely to make logs look “fewer SQLs” if business logic expects queries to see pending changes.

### 16.2. Native queries and Criteria may share a transaction

One transaction might run Criteria SELECTs, native SQL, and entity operations. When tracing SQL, trace which caller emitted which statement; if native SQL runs in between, do not attribute its SQL to Criteria.

Correlation IDs/spans per request and clear markers before/after execution blocks help separate streams in logs.

## 17. Verifying at the JDBC layer with a DataSource proxy

If you need SQL logging across Hibernate, EclipseLink, and direct JDBC, you can use an appropriate **DataSource proxy** or driver wrapper.

Concept:

~~~text
Application
    |
EntityManager / ORM
    |
JDBC DataSource proxy
    |     +-- Record statement count
    |     +-- Execution duration
    |     +-- SQL template
    |     +-- Bind parameters if permitted
    v
JDBC driver
    |
Database
~~~

Libraries in the Java ecosystem that do this include P6Spy or datasource-proxy (depending on versions and setup). These are **external to standard JPA**, so never assume every application includes them.

Advantages:

- Observes at the JDBC boundary, independent of provider-specific logger names.
- Captures SQL generated by direct JDBC code as well.
- Supports statement timing/counting or test assertions.

Limitations:

- Does not always expose **server-side execution plans**.
- Stored procedures or driver-level batching may look different.
- Excessive logging adds latency, memory overhead, and log volume.
- Parameter logging can leak sensitive data.
- Does not replace database profiling when inspecting indexes and I/O.

If you just need to check SQL for one Criteria query in development, provider logging is usually sufficient. If you need to track **all SQL in tests** or gather cross-provider metrics, a DataSource proxy may fit better.

## 18. Hibernate `StatementInspector`: intercepting SQL for verification

Hibernate provides **`org.hibernate.resource.jdbc.spi.StatementInspector`**. This is a **Hibernate-specific API**, not part of Jakarta Persistence.

A simple inspector:

~~~java
package com.example.shop.testutil;

import org.hibernate.resource.jdbc.spi.StatementInspector;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

public final class RecordingSqlInspector implements StatementInspector {

    private static final Queue<String> SQL =
        new ConcurrentLinkedQueue<>();

    @Override
    public String inspect(String sql) {
        SQL.add(sql);
        return sql;
    }

    public static void clear() {
        SQL.clear();
    }

    public static List<String> snapshot() {
        return List.copyOf(SQL);
    }
}
~~~

Key details:

- `inspect(String sql)` is invoked by Hibernate when preparing statements in supported paths.
- Returning a different string rewrites SQL; here it **returns `sql` unchanged** to avoid altering behavior.
- The queue stores SQL templates; **it does not capture bind values**.
- A static queue should only be used here for **sequential tests or tests with explicit isolation**. Parallel tests will mix SQL across requests/transactions.
- Never retain unbounded SQL statements in a static queue in production.

### 18.1. Registering the Inspector

With Hibernate, configure:

~~~properties
hibernate.session_factory.statement_inspector=com.example.shop.testutil.RecordingSqlInspector
~~~

In Spring Boot when forwarded to Hibernate:

~~~properties
spring.jpa.properties.hibernate.session_factory.statement_inspector=com.example.shop.testutil.RecordingSqlInspector
~~~

Configuration keys can vary by `SessionFactory` bootstrap style and Hibernate version; verify in your actual environment. Applications can also register an inspector instance rather than a class name in programmatic setup.

### 18.2. Using the inspector to observe emitted SQL

In a test with an already-prepared fixture:

~~~java
em.flush();
em.clear();

RecordingSqlInspector.clear();

// Execute the Criteria query under test.
List<PurchaseOrder> rows =
    em.createQuery(criteriaQuery).getResultList();

List<String> sqlStatements =
    RecordingSqlInspector.snapshot();
~~~

Inspect the captured SQL statements to separate the main Criteria statement from secondary fetches. `StatementInspector` does not automatically tag “this SQL came from Criteria X” when multiple queries run.

### 18.3. Do not verify by exact full SQL string matching

An assertion like:

~~~java
assertEquals(
    "select purchase0_.id as id1_0_ from purchase_orders purchase0_ ...",
    capturedSql
);
~~~

breaks easily whenever you:

- Upgrade Hibernate.
- Switch from PostgreSQL to MySQL.
- Change naming strategies.
- Experience provider changes in aliases or whitespace.
- Encounter dialect changes in pagination syntax.
- Add column mappings or multi-tenant filters.

If the test goal is **business correctness**, assert on returned results. If the test goal is **SQL shape**, assert durable invariants such as **presence of a required JOIN**, **absence of N+1 queries**, or **not selecting unnecessary child tables**.

Example directional assertion in a single-threaded test:

~~~java
boolean hasOrderQuery = RecordingSqlInspector.snapshot()
    .stream()
    .map(s -> s.toLowerCase(java.util.Locale.ROOT))
    .anyMatch(s -> s.contains("purchase_orders"));

org.junit.jupiter.api.Assertions.assertTrue(
    hasOrderQuery,
    "Expected at least one statement touching purchase_orders"
);
~~~

This test alone is **not enough** to prove filters, pagination, and bindings are correct. It merely demonstrates capturing SQL with an inspector. High-confidence verification combines SQL shape, bind checks, and **assertions on output data**.

## 19. Hibernate Statistics: counting statements and queries

Hibernate also provides a statistics API:

~~~java
org.hibernate.SessionFactory sessionFactory =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics statistics =
    sessionFactory.getStatistics();

statistics.setStatisticsEnabled(true);
statistics.clear();

List<PurchaseOrder> rows =
    em.createQuery(criteriaQuery).getResultList();

long preparedStatements =
    statistics.getPrepareStatementCount();
~~~

Important details:

- `getPrepareStatementCount()` reports the number of prepared statements recorded by Hibernate statistics.
- Statistics track across the **`SessionFactory`**, not automatically isolated per request.
- Query cache, batching, fetch strategies, and concurrent operations affect the numbers.
- `statistics.clear()` resets statistics counters; it does not clear the database or persistence context.
- Statistics must be enabled properly; enabling/disabling in production requires assessing overhead.

**This is a Hibernate-specific API** and will not run unchanged on EclipseLink. For provider-portable tests, use a JDBC-layer counter or dedicated test abstraction.

### 19.1. Checking for N+1 using statement counts

For a test loading 20 orders along with customers:

~~~text
Case A: Criteria fetches orders, loop calls getCustomer()
    SELECT orders
    SELECT customer #1
    SELECT customer #2
    ...
Case B: Criteria fetch-joins customer
    SELECT orders JOIN customer
~~~

A test can record statement counts for each approach and compare them, while **avoiding brittle exact-number assertions** when first-level cache, batch fetching, or shared customers apply.

The goal is enforcing a vital performance invariant: statement count must not scale linearly with entity count. If strict upper bounds are desired, tightly control fixtures, caches, and fetch settings.

## 20. A reproducible integration test scenario

Reliable Criteria verification needs **deterministic test inputs** and **expected outputs**.

Suppose the fixture contains:

| Logical ID | Customer email | Status | createdAt | Expected |
| --- | --- | --- | --- | --- |
| A | `hana@example.com` | CONFIRMED | 2026-10-03 09:00 | Yes |
| B | `hana@example.com` | DRAFT | 2026-10-04 10:00 | No |
| C | `huy@example.com` | CONFIRMED | 2026-10-05 11:00 | No |
| D | `hana@example.com` | CONFIRMED | 2026-09-30 23:59 | No |
| E | `hana@example.com` | CONFIRMED | 2026-10-06 08:00 | Yes |

Query:

~~~text
status = CONFIRMED
fromTime = 2026-10-01T00:00
prefix = hana@%
sort = createdAt DESC, id DESC
offset = 0
limit = 10
~~~

Expected business output:

~~~text
E
A
~~~

### 20.1. Separating arrange and act

In an integration test:

~~~java
// Arrange: set up fixture in an appropriate transaction.
// Persist Customer and PurchaseOrder test records.
// Commit or flush data per test fixture strategy.

// Separate setup context from measurement step.
em.flush();
em.clear();

// Act: begin SQL observation here.
RecordingSqlInspector.clear();

List<PurchaseOrder> result =
    repository.findOrders(
        OrderStatus.CONFIRMED,
        LocalDateTime.of(2026, 10, 1, 0, 0),
        "hana@",
        0,
        10
    );

// Assert: business result first, then verify SQL.
~~~

If the test commits fixture setup in a separate transaction and queries through a fresh `EntityManager`, do not call `em.flush()` outside an active transaction. Exact setup depends on the test framework and persistence unit configuration.

### 20.2. Output data assertions are the foundation

JUnit 5 example:

~~~java
List<String> codes = result.stream()
    .map(PurchaseOrder::getOrderCode)
    .toList();

org.junit.jupiter.api.Assertions.assertEquals(
    List.of("E", "A"),
    codes
);
~~~

For this snippet to compile, the actual entity must define `orderCode` and its getter matching the fixture. If your model uses IDs or another field, assert on the identifier defined in your domain. **This illustrates result verification**, not compiled test code executed in this lesson.

Do not merely assert `result.size() == 2` if two wrong records could slip in.

### 20.3. Separate SQL assertions

Check structural indicators such as:

- Main `SELECT` touches `purchase_orders`.
- `JOIN` to `customers` is present for the email filter.
- Predicates correspond to `status` and `created_at`.
- No redundant repeated `SELECT` statements fire when reading customers.
- Dialect-appropriate pagination is applied.

Do not let loose `contains("...")` checks serve as the sole proof. A query missing a filter can still contain the table name and `JOIN` while returning incorrect rows.

### 20.4. Avoid parallel test interference during SQL capture

If `RecordingSqlInspector` uses a static queue, SQL from concurrent tests can leak into your measurements. In larger suites, enforce isolation via:

- Running inspector-based tests sequentially.
- Attaching correlation IDs or session/request contexts where supported.
- Using scoped DataSource proxy listeners.
- Avoiding shared mutable SQL queues as absolute truth during parallel test execution.

Measurement repeatability matters more than “capturing lots of logs.”

## 21. Evaluating SQL with `EXPLAIN`

Once you know the SQL and bind parameters, the next step is seeing how the database executes the query.

On PostgreSQL, an equivalent query can be analyzed via:

~~~sql
EXPLAIN
SELECT o.id, o.created_at, o.status
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'CONFIRMED'
  AND o.created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND LOWER(c.email) LIKE 'hana@%'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20 OFFSET 0;
~~~

`EXPLAIN` shows the optimizer's estimated execution plan, such as:

~~~text
Limit
  -> Sort
       -> Hash Join
            -> Seq Scan on purchase_orders
            -> Seq Scan on customers
~~~

This is an **illustrative plan diagram**, not an actual `EXPLAIN` output. The database may choose index scans, nested loops, hash joins, or other operators depending on statistics, indexes, data distribution, and parameters.

### 21.1. `EXPLAIN ANALYZE` measures actual execution

On PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...
FROM ...
WHERE ...;
~~~

`ANALYZE` **actually runs the query** to record real timings and row counts. For read-only SELECT queries in an appropriate test environment, it helps verify:

- Estimated rows vs. actual rows.
- Time per plan node.
- Loop iterations in nested loops.
- Shared buffer hits/reads.
- Sort strategy and memory usage.
- Index scan vs. sequential scan.

**Never run `EXPLAIN ANALYZE` carelessly on DML statements in production** because it executes their write side effects. Even a SELECT can impose significant load if scanning large tables, so use appropriate environments and permissions.

### 21.2. Do not paste SQL containing secrets into external tools

When copying SQL from logs into a query-plan analyzer:

- Substitute representative non-sensitive test values.
- Keep parameter types accurate, especially timestamps and enums.
- Never paste private emails, tokens, or IDs into public services.
- Preserve conditions, sorting, and limits faithfully for accurate analysis.
- Keep in mind that query plans can vary depending on concrete bind values.

### 21.3. Metrics to inspect

| Metric / pattern | What to evaluate |
| --- | --- |
| `Seq Scan` on a very large table | Scanning too many rows, missing index, or justified by selectivity? |
| `Index Scan` / `Bitmap Scan` | Is there a suitable index for the filters? |
| `Nested Loop` with many loops | Is the join multiplying lookup operations? |
| `Hash Join` / `Merge Join` | Appropriate for row counts and work memory? |
| Large `Sort` with disk spill | Is `ORDER BY` consuming excessive memory/disk? |
| Estimated rows far off actual rows | Stale statistics or skewed selectivity estimates? |
| `LIMIT` sitting atop a large subquery | Limiting early, or sorting/scanning massive intermediate rows first? |
| High buffers read | Heavy physical I/O or cache misses? |

Never label every `Seq Scan` as bad: on small tables or queries matching most rows, a sequential scan can be the optimal choice.

## 22. Indexes directly related to the Criteria query

Our example query filters and sorts:

~~~text
status = ?
created_at >= ?
customer.email LIKE prefix
ORDER BY created_at DESC, id DESC
~~~

Depending on workload, consider indexes such as:

~~~sql
CREATE INDEX idx_orders_status_created_id
ON purchase_orders (status, created_at, id);
~~~

Or:

~~~sql
CREATE INDEX idx_orders_customer_status_created_id
ON purchase_orders (
    customer_id,
    status,
    created_at,
    id
);
~~~

**Do not blindly create both indexes out of habit.** Every index adds disk usage, write amplification, and maintenance cost. Base choices on query plans, data selectivity, and actual join patterns.

### 22.1. `LOWER(...)` can prevent standard index usage

Condition:

~~~sql
LOWER(c.email) LIKE 'hana@%'
~~~

may not effectively use a regular unique index on `email`. On PostgreSQL or other databases, consider:

- An appropriate expression index if supported by the DB.
- Case-insensitive collation/`citext` or a normalized stored column in the schema.
- Prefix-search operator classes/indexes where appropriate.
- Simpler equality/prefix predicates if emails are normalized upon storage.

SQL verification must include checking **index eligibility**. A query returning exact results can still crawl due to function expressions.

### 22.2. Foreign-key indexes

Join:

~~~sql
o.customer_id = c.id
~~~

benefits from an index on `purchase_orders.customer_id` in many workloads. Still, choosing between a composite index and a standalone FK index should reflect actual query patterns.

Do not assume the database automatically indexes every FK column; behavior varies by RDBMS and schema migrations.

## 23. Verifying SQL from `CriteriaUpdate` and `CriteriaDelete`

The Criteria API is not limited to SELECT. It also provides:

~~~java
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);
~~~

and:

~~~java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);
~~~

### 23.1. `CriteriaUpdate`

Example updating all `DRAFT` orders:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root = update.from(PurchaseOrder.class);

update.set(root.get("status"), OrderStatus.CANCELLED)
      .where(
          cb.equal(root.get("status"), OrderStatus.DRAFT)
      );

int affected = em.createQuery(update).executeUpdate();
~~~

Illustrative SQL:

~~~sql
UPDATE purchase_orders
SET status = ?
WHERE status = ?;
~~~

Bulk DML requires an **active transaction**. `executeUpdate()` is the execution trigger, unlike `getResultList()`.

### 23.2. `CriteriaDelete`

Example deleting `DRAFT` orders before a cutoff timestamp:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> root = delete.from(PurchaseOrder.class);

delete.where(
    cb.and(
        cb.equal(root.get("status"), OrderStatus.DRAFT),
        cb.lessThan(
            root.get("createdAt"),
            cb.parameter(LocalDateTime.class, "cutoff")
        )
    )
);

int affected = em.createQuery(delete)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

Illustrative SQL:

~~~sql
DELETE FROM purchase_orders
WHERE status = ?
  AND created_at < ?;
~~~

### 23.3. Bulk DML differs from dirty checking

`CriteriaUpdate` and `CriteriaDelete` follow JPA **bulk DML** semantics:

- Not equivalent to loading each managed entity and calling setters or `em.remove(...)`.
- May bypass entity lifecycle callbacks, cascades, and standard optimistic version checks.
- Managed entities already loaded before the bulk update/delete can become **stale** in the persistence context.
- Must account for FK constraints, transaction isolation, and rollbacks.
- Never conclude “UPDATE succeeded” solely from SQL text; assert affected row counts and post-transaction state.

When testing `CriteriaUpdate` with managed entities already in the context, remember to `clear()`/refresh **after handling any valid pending changes** so you do not read a stale Java instance and mistakenly assume the DB was not updated.

## 24. Constraints from SQL dialects and provider versions

JPA defines Criteria semantics, yet final SQL depends on:

| Factor | Observable effect |
| --- | --- |
| PostgreSQL/MySQL/Oracle/SQL Server | Pagination syntax, functions, boolean types, quoting, locking |
| Hibernate/EclipseLink | Aliases, join rendering, fetching, predicate handling, result mapping |
| Provider version | Query engine, join optimization, distinct handling |
| Naming strategy | Table/column names, casing, underscores |
| Inheritance strategy | Discriminators, JOINED tables, UNIONs |
| `AttributeConverter` | Bound SQL parameter types/values |
| Entity graph / fetch mode | JOINs vs. secondary SELECTs |
| Filters / multi-tenancy | Extra `WHERE`/`ON` predicates |
| Caches | Certain loads omit new SELECTs |
| JDBC driver | Type binding/formatting, batching |
| Database schema | Indexes, constraints, triggers, generated columns |

For instance, `setMaxResults(10)` does not guarantee SQL on every DB literally contains `LIMIT 10`. SQL can have valid semantics while using a different syntax.

### 24.1. Never assert “JPA always emits this exact JOIN”

A provider may:

- Use the FK column directly when only the association's ID is referenced.
- Eliminate unnecessary JOINs using mapping metadata.
- Add JOINs due to a fetch plan.
- Rewrite using an equivalent subquery.
- Render predicates in another SQL shape yielding the same results.

When business requirements depend on performance or a specific join strategy, inspect your **actual provider and version**. Do not use an SQL screenshot from an external tutorial as proof for your own system.

### 24.2. Switching databases requires re-running measurements

H2 can emulate a subset of PostgreSQL or MySQL syntax, yet it is **not an exact replica** of their optimizer, collations, locking, functions, or indexes.

A test passing on H2 only verifies behavior under that H2 configuration. If production runs PostgreSQL, run integration tests against PostgreSQL (e.g., via containers) for important queries.

## 25. Hibernate-specific APIs do not replace the portable JPA contract

For example:

~~~java
org.hibernate.Session session =
    em.unwrap(org.hibernate.Session.class);
~~~

or:

~~~java
org.hibernate.SessionFactory sessionFactory =
    emf.unwrap(org.hibernate.SessionFactory.class);
~~~

expose Hibernate-specific capabilities, coupling code to the provider.

When portability matters:

- Write Criteria using `jakarta.persistence.criteria.*`.
- Verify outputs with integration tests.
- Observe SQL via a JDBC proxy to avoid ORM-specific logger dependencies.
- Isolate Hibernate statistics/inspectors inside test utilities or diagnostic adapters.
- Do not let business services depend on Hibernate SQL aliases, internals, or classes.

**JPA results are the primary contract; SQL text is execution evidence for a specific environment.** Both matter, so keep the abstraction layers distinct.

## 26. Actionable verification workflow for projects

A practical workflow for any important Criteria query:

### Step 1: Define the business contract

For example:

~~~text
Input:
  status = CONFIRMED
  fromTime = 2026-10-01T00:00
  prefix = hana@%
  offset = 0
  limit = 20

Output:
  Matching PurchaseOrder list
  Sorted createdAt DESC, id DESC
  Excludes out-of-criteria orders
~~~

Specify null handling, ordering, and pagination explicitly to prevent “valid SQL, wrong intent.”

### Step 2: Prepare discriminating test data

Create at least:

- A record matching all conditions.
- A record with a non-matching status.
- A record before the timestamp boundary.
- A record whose customer does not match the email prefix.
- Two records with identical timestamps to test the ID tie-breaker.
- A parent with multiple children when testing to-many joins.

### Step 3: Isolate the transaction and persistence context

Complete fixture setup inside an appropriate transaction, flush/commit, or clear/open a fresh context depending on test structure. Never let fixture SQL pollute query measurements.

### Step 4: Enable observation tools

Pick one:

- Hibernate SQL + bind loggers.
- EclipseLink SQL logger.
- JDBC DataSource proxy.
- Hibernate `StatementInspector` and `Statistics` if tests already use Hibernate.
- Database statement logging/monitoring per environment permissions.

Do not turn on overlapping tools simultaneously if they only duplicate logs without adding insight.

### Step 5: Execute the Criteria query

Invoke `getResultList()`, `getSingleResult()`, or `executeUpdate()` as appropriate. Supply parameters, offset, limit, and transaction boundaries clearly.

### Step 6: Assert business results

Check IDs, ordering, counts, projection fields, and null handling against the fixture. Do not stop at “no exception thrown.”

### Step 7: Inspect SQL and JDBC

Verify:

- Primary SQL statement.
- Secondary statements.
- Bind values and types.
- `JOIN`, `WHERE`, `GROUP BY`, `ORDER BY`, pagination.
- Repeated statement executions.
- Unexpected flush SQL.

### Step 8: Analyze execution plans when needed

Run `EXPLAIN` with representative data on the target database. Check row estimates, index usage, joins, sorts, and I/O.

### Step 9: Optimize at the right layer

Wrong results: fix Criteria, predicates, or joins.

Too many SELECTs: adjust fetch plan, projections, or batch strategy.

Slow single SELECT: examine indexes, stats, filters, ordering, and plan.

Wrong bindings: fix types, converters, or parameter handling.

Cross-DB SQL differences: review dialect/provider behavior and portability.

### Step 10: Record assumptions worth guarding

For critical queries, write integration tests asserting the **business contract**, paired with SQL shape/statement count checks for vital performance invariants. Avoid brittle snapshots of entire SQL strings across upgrades.

## 27. Common symptoms and how to isolate them

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| No SQL seen despite building Criteria | Execution method not yet called; wrong logger | Verify `getResultList()` call and provider logger setup |
| SQL visible without `?` values | Bind logger or proxy not enabled | Enable version-appropriate bind logger in safe env |
| Missing `WHERE` condition | Predicate not passed to `cq.where(...)` | Inspect Criteria tree and actual SQL |
| Missing parent rows | `INNER JOIN` or `LEFT JOIN` filtered in `WHERE` | Inspect `JOIN`/`ON`/`WHERE` and nullable fixtures |
| Duplicate parent rows | To-many collection join multiplies rows | Compare SQL rows, `distinct`, `countDistinct`, `EXISTS` |
| Pagination returns fewer roots than expected | To-many fetch join or duplicate rows | Inspect SQL `LIMIT/OFFSET` and materialized root count |
| N+1 queries | Lazy association accessed after query | Log entire business operation, spot repeated SELECTs |
| Multiple UPDATEs before SELECT | AUTO flush of pending changes | Separate fixture/dirty context from query measurement |
| Second query shows no SELECT | First-level/second-level or query cache | Inspect cache/context state and operation type |
| SQL right, results wrong | Bind values/types or differing fixture data | Inspect parameter logs and DB schema |
| COUNT exceeds entity count | To-many join with non-distinct COUNT | Use `countDistinct`/`EXISTS` appropriately |
| DTO receives wrong type | Projection/type mapping mismatch | Inspect SELECT columns and constructor/generic types |
| SQL differs wildly from tutorial | Dialect, provider version, naming strategy | Check against your actual environment |
| Hibernate logger omits bind values | Hibernate 5 logger used on Hibernate 6 | Verify logger namespace for your version |
| Flaky tests capturing SQL | Shared queue, parallel execution, caching | Isolate capture state and fixtures |
| Query slow despite valid SQL | Missing index, bad plan, expensive sort | Run `EXPLAIN` on target database |
| Sensitive data in SQL logs | Uncontrolled bind `TRACE` logging | Disable/redact and use synthetic test data |
| Bulk DML updates DB yet entity looks stale | Bulk `CriteriaUpdate`/`Delete` skips managed state | Clear/refresh context appropriately in transaction |
| Behavior differs between PostgreSQL and MySQL | Dialect and SQL capability differences | Run integration tests on both databases |

## 28. Practice exercises with answers

### Exercise 1. When does Criteria actually run SELECT?

~~~java
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> root = cq.from(Customer.class);

cq.select(root);

TypedQuery<Customer> query = em.createQuery(cq);
~~~

**Question:** Why is there no SELECT in the SQL log yet?

**Answer:** No execution method has been called. For SELECT queries, you normally need `query.getResultList()` or `getSingleResult()` for the provider to execute the query.

### Exercise 2. Wrong condition placement with `LEFT JOIN`

Criteria uses `LEFT JOIN` to an optional association, then specifies:

~~~java
cq.where(cb.equal(join.get("status"), "ACTIVE"));
~~~

**Question:** Why do parent records without the association vanish?

**Answer:** A condition on a joined column inside `WHERE` filters out rows where the joined column is NULL. To retain parent rows while restricting the joined side, evaluate using `join.on(...)` or an appropriate predicate rewrite.

### Exercise 3. Inflated COUNT

There are 2 orders, each with 3 lines. Criteria joins `lines` and selects `cb.count(root)`.

**Question:** What could COUNT return and why?

**Answer:** It can return 6 because the SQL join produces 6 rows, even though only 2 orders exist. To count distinct orders, use `cb.countDistinct(root)` or an appropriate `EXISTS` subquery.

### Exercise 4. No parameters visible in SQL log

SQL:

~~~sql
WHERE status = ?
~~~

**Question:** Does this mean Criteria failed to bind `status`?

**Answer:** No. JDBC uses placeholders. Check the bind logger or a JDBC proxy to verify bound values and types.

### Exercise 5. Verifying an enum

Entity uses:

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

Criteria binds `OrderStatus.CONFIRMED`.

**Answer:** Check SQL-level binding logs to confirm the bound value and matching SQL type. Do not expect the Java enum literal to appear inline in the parameterized SQL template.

### Exercise 6. Why does an UPDATE run before SELECT?

A managed entity is modified, then a Criteria SELECT runs in a transaction with `FlushModeType.AUTO`.

**Answer:** The provider may flush the pending UPDATE before executing SELECT. Separate flush SQL from the Criteria SELECT when analyzing.

### Exercise 7. N+1 with Customer

Criteria returns 100 orders, and the service calls `order.getCustomer().getEmail()` on a LAZY association.

**Answer:** Multiple SELECT statements can fire to load customers not yet in the persistence context. Measure statement counts and inspect SQL logs across the loop; apply a fetch join, DTO projection, or batch fetching when appropriate.

### Exercise 8. Why is JOIN FETCH on a collection bad for pagination?

The query fetches `order.lines` and calls `setMaxResults(20)`.

**Answer:** One order can span multiple SQL rows. The provider cannot simply cap at 20 joined SQL rows to guarantee 20 complete parent entities. Inspect the generated SQL, and normally paginate parent IDs first before fetching collections separately.

### Exercise 9. Unstable pages when sorting by `createdAt`

Multiple orders share the same `createdAt`.

**Answer:** Add a unique ID tie-breaker to `ORDER BY`, such as `createdAt DESC, id DESC`. Note that offset pagination still has limitations if rows change between reads.

### Exercise 10. SQL text changes after upgrading Hibernate

A full-SQL snapshot test breaks because alias `purchase0_` changed to `p1_0`.

**Answer:** If semantics and results remain identical, this is likely just a renderer change. Tests should assert on business results, statement counts, and essential SQL invariants rather than internal aliases.

### Exercise 11. H2 runs fast while PostgreSQL runs slow

**Answer:** The two databases have different optimizers, statistics, data volumes, and indexes. Passing tests on H2 never replace `EXPLAIN ANALYZE` on PostgreSQL with production-like data.

### Exercise 12. `StatementInspector` sees SQL without bind values

**Answer:** `StatementInspector` intercepts the SQL template during statement preparation; it does not supply JDBC bind parameters automatically. Use bind logging or JDBC tooling when parameter inspection is needed.

### Exercise 13. Using `isLoaded` instead of counting SELECTs

After querying:

~~~java
util.isLoaded(order, "customer")
~~~

**Question:** Does this tell you how many SELECTs executed?

**Answer:** No. `isLoaded` checks whether an attribute is currently loaded, not how many SQL statements ran or whether caches satisfied them. Use statement logging/statistics to verify query counts.

### Exercise 14. Bulk `CriteriaUpdate` leaves managed objects unchanged

The application calls `executeUpdate()`; the DB status updates, yet a managed entity in the context still holds the old value.

**Answer:** Bulk DML bypasses standard in-memory managed entity synchronization. Manage the persistence context (refresh/clear as appropriate) and transactions accordingly.

### Exercise 15. Select entities or DTO?

A screen only needs ID and total amount across 100,000 orders.

**Answer:** Consider a Criteria projection using `cb.construct(...)` or a tuple selecting just those columns instead of materializing full entity graphs. Inspect the SQL SELECT list to confirm minimal columns are fetched.

### Exercise 16. Is `EXPLAIN` the same as SQL logging?

**Answer:** No. Logging shows which SQL/JDBC operations were sent; `EXPLAIN` shows the optimizer's planned execution (and `EXPLAIN ANALYZE` measures actual execution). Both are needed when investigating performance.

### Exercise 17. Testing query filters

A fixture has a `CONFIRMED` order before `fromTime`, and a `DRAFT` order after `fromTime`.

**Answer:** Both must be excluded. A test containing only matching records fails to catch missing predicates or inverted comparison operators.

### Exercise 18. SQL test counting fixture statements

A test persists 100 orders and immediately runs Criteria; statistics report many INSERTs alongside SELECT.

**Answer:** Flush/commit the fixture and clear/reset SQL counters before executing Criteria in a clean measurement scope. Do not count setup INSERTs against the query.

### Exercise 19. SQL JOIN exists yet service still hits N+1

Criteria includes a join used to filter email, without a fetch join. The service iterates and accesses `customer`.

**Answer:** A regular JOIN does not automatically initialize the association. Inspect SQL and fetch semantics; use `fetch` or a DTO projection when customer data is needed.

### Exercise 20. Why not enable bind logs in production?

**Answer:** Bind values can expose emails, tokens, and personal/financial records. Only enable them where authorized, with redaction, strict access control, short retention, and controlled logging overhead.

## 29. Template for documenting a SQL verification pass

When analyzing a critical Criteria query, record the details in a ticket or engineering note:

~~~text
Use case:
  Find CONFIRMED orders by email prefix and time threshold

JPA provider:
  Hibernate [exact version]

Database:
  PostgreSQL [exact version]

Criteria:
  PurchaseOrder root
  INNER JOIN customer
  status = :status
  createdAt >= :fromTime
  LOWER(email) LIKE :prefix
  ORDER BY createdAt DESC, id DESC
  offset + limit

Fixture:
  5 orders covering matching and non-matching boundaries

Expected result:
  [E, A]

Observed result:
  [E, A]

Observed SQL:
  (Sanitized SQL template excerpt)

Bind parameters:
  (Synthetic test values and JDBC types)

Additional statements:
  (Number of SELECT/UPDATE/DELETE statements outside main query)

EXPLAIN summary:
  (Plan shape, index/scan types, actual rows if measured)

Conclusion:
  Correct semantics / defects to fix / performance risks

Environment notes:
  Cache, flush mode, transaction, fetch plan, test isolation
~~~

Recording this lets others **reproduce the verification** when upgrading Hibernate, switching dialects, or changing mappings. It is far more useful than pasting a console snippet stripped of parameters, fixture inputs, and environment versions.

## 30. Summary

Three core principles stand out:

**First, the Criteria API describes queries at the entity level, not final SQL.** The provider translates it into SQL using JPA metadata, database dialects, fetch plans, parameter types, and transaction state. There is no portable `CriteriaQuery.toSql()` method in JPA.

**Second, SQL verification must combine multiple forms of evidence.** SQL logs show which statements ran; bind logs reveal parameters; data assertions verify semantics; statement counts expose N+1 behavior; `EXPLAIN` reveals index usage and execution plans. Looking at SQL text alone never proves correctness and efficiency.

**Third, test durable invariants rather than fragile SQL formatting.** Aliases, whitespace, and pagination syntax vary across providers and dialects while the business contract stays constant. For properties that genuinely depend on SQL execution (fetch joins, statement counts, indexes, FKs, bulk DML), measure them in an appropriate integration environment.

Recommended workflow:

~~~text
Criteria -> execute query -> capture SQL + binds
         -> assert results -> inspect JOIN/sort/pagination
         -> count extra SQL -> EXPLAIN when needed
         -> fix at the right layer -> document reproducible conditions
~~~

**Verifying SQL generated from Criteria queries does not aim to bypass JPA's abstraction, but rather to verify that the abstraction actually produces database behavior aligned with your application's business and performance requirements.**
