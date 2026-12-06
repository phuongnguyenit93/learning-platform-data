# Managing Named Native Queries and Vendor-Specific SQL in JPA

**Jakarta Persistence (JPA)** encourages querying over the entity model using JPQL or the Criteria API. However, business requirements sometimes call for SQL capabilities that JPQL cannot express conveniently: *Common Table Expressions* (CTEs), window functions, JSON processing, complex reporting queries, database locking features, or functions specific to PostgreSQL, MySQL, Oracle, or SQL Server.

JPA lets you execute **native SQL** directly. When a vendor-specific SQL query has a stable structure and is reused across multiple places, you can **name** it with `@NamedNativeQuery` and invoke it through `EntityManager.createNamedQuery(...)`.

Example:

~~~java
@NamedNativeQuery(
    name = "PurchaseOrder.findConfirmedNative",
    query = """
        SELECT o.id, o.order_code, o.customer_id,
               o.status, o.total_amount, o.created_at
        FROM purchase_orders o
        WHERE o.status = 'CONFIRMED'
        ORDER BY o.created_at DESC, o.id DESC
        """,
    resultClass = PurchaseOrder.class
)
~~~

In a repository:

~~~java
List<PurchaseOrder> orders = em.createNamedQuery(
        "PurchaseOrder.findConfirmedNative",
        PurchaseOrder.class
    )
    .getResultList();
~~~

**Unlike `@NamedQuery`**, the `query` string above is **SQL using physical table and column names**, not JPQL using Java entity and attribute names.

The goal of this lesson in the **Native SQL** chapter is to help you:

1. Declare and reuse **named native queries** in an organized way.
2. Invoke queries via the JPA API, bind parameters, and handle results safely.
3. Distinguish **entity mapping**, **scalar results**, **DTO projections**, and `@SqlResultSetMapping`.
4. Manage database-specific SQL without scattering database dependencies throughout business logic.
5. Understand the impact of native SQL on transactions, the persistence context, caches, and optimistic locking.
6. Verify schemas, data types, performance, access control, and portability through integration tests.

Core principle: **`@NamedNativeQuery` makes vendor-specific SQL easier to organize and reuse; it does not automatically turn that SQL into a portable query across all databases.**

---

## 1. When Is Native SQL Needed?

For a straightforward query, JPQL is usually enough:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC
~~~

JPQL offers advantages:

- References `PurchaseOrder` and its Java properties.
- The JPA provider translates it into SQL according to mapping and dialect.
- Higher portability for standard constructs.
- Easy integration with entity lifecycle, typed queries, and fetch plans.

By contrast, specialized SQL may be needed for:

~~~sql
SELECT
    o.customer_id,
    DATE_TRUNC('month', o.created_at) AS month_start,
    SUM(o.total_amount) AS monthly_revenue
FROM purchase_orders o
WHERE o.status = 'CONFIRMED'
GROUP BY o.customer_id, DATE_TRUNC('month', o.created_at)
ORDER BY o.customer_id, month_start;
~~~

`DATE_TRUNC` is an example function commonly used in PostgreSQL, but its syntax is not identical across every RDBMS.

Another case is window functions:

~~~sql
SELECT
    o.id,
    o.customer_id,
    o.total_amount,
    ROW_NUMBER() OVER (
        PARTITION BY o.customer_id
        ORDER BY o.created_at DESC, o.id DESC
    ) AS customer_row_number
FROM purchase_orders o;
~~~

This type of query can be easier to read and optimize when written directly in vendor SQL, depending on the Jakarta Persistence version and target database.

**Do not use native SQL simply because it feels more familiar.** For basic CRUD and simple filters, JPQL/Criteria keeps code less tightly coupled to the physical schema.

## 2. Comparing Four Query Mechanisms

| Mechanism | Language | How to invoke | Suitable situation |
| --- | --- | --- | --- |
| `EntityManager.createQuery(...)` | JPQL or Criteria | Query supplied at runtime | Portable, simple, or dynamic queries |
| `@NamedQuery` | JPQL | `createNamedQuery(name)` | Static, reusable JPQL |
| `EntityManager.createNativeQuery(...)` | Native SQL | SQL supplied at runtime | Custom SQL constructed at runtime |
| `@NamedNativeQuery` | Native SQL | `createNamedQuery(name)` | Stable custom SQL requiring centralized management |

Side-by-side comparison:

~~~java
// Dynamic JPQL:
em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
);

// Dynamic native SQL:
em.createNativeQuery(
    "SELECT * FROM purchase_orders WHERE status = ?1",
    PurchaseOrder.class
);

// Named JPQL:
em.createNamedQuery(
    "PurchaseOrder.findByStatus",
    PurchaseOrder.class
);

// Named native SQL:
em.createNamedQuery(
    "PurchaseOrder.findByStatusNative",
    PurchaseOrder.class
);
~~~

`createNamedQuery` works for **both named JPQL and named native queries**. The API looks up the registered name; callers do not pass the SQL text again.

### 2.1. A Named Native Query Is Not a Stored Procedure

A named native query is an **SQL query declared in JPA metadata**. It is not:

- A stored procedure installed in the database.
- A database view or materialized view.
- A stored result table.
- An independent transaction.
- A SQL prepared statement pinned permanently since startup.

JPA provides `StoredProcedureQuery` for invoking stored procedures. Choosing between them depends on database features and parameter/result contracts.

## 3. Structure of `@NamedNativeQuery`

Common attributes:

~~~java
@NamedNativeQuery(
    name = "PurchaseOrder.findByStatusNative",
    query = """
        SELECT o.id, o.order_code, o.customer_id,
               o.status, o.total_amount, o.created_at
        FROM purchase_orders o
        WHERE o.status = ?1
        ORDER BY o.created_at DESC, o.id DESC
        """,
    resultClass = PurchaseOrder.class
)
~~~

| Attribute | Meaning |
| --- | --- |
| `name` | Identifier of the query within the persistence unit |
| `query` | Native SQL text using database table and column names |
| `resultClass` | Target result class when a direct mapping applies, usually an entity |
| `resultSetMapping` | Name of an `@SqlResultSetMapping` when complex result mapping is needed |
| `hints` | Query hints, subject to provider support |

**`resultClass` and `resultSetMapping` represent two ways of describing results**; avoid specifying both as conflicting mapping strategies for the same query.

The query name is a **metadata identifier**, not a table name or Java method name. Common naming conventions:

~~~text
PurchaseOrder.findByStatusNative
PurchaseOrder.overviewNative
PurchaseOrder.countByCustomerNative
PurchaseOrder.cancelDraftNative
Report.monthlyRevenuePostgres
Report.latestOrdersPerCustomerPostgres
~~~

Names should be clear enough for others to tell a query is **native** and, if applicable, **tied to a specific dialect**.

### 3.1. Name Scope Is the Persistence Unit

Even though `@NamedNativeQuery` is placed on the `PurchaseOrder` entity, the query name is registered at the **persistence unit** scope, rather than belonging to an individual Java object.

Therefore:

~~~java
em.createNamedQuery("PurchaseOrder.findByStatusNative");
~~~

does not require instantiating a `PurchaseOrder`.

Avoid name collisions across query definitions. A named native query should not share a name with a named JPQL query in the same persistence unit; do not assume the two annotations occupy separate namespaces just because their query languages differ.

## 4. Example Model: `Customer` and `PurchaseOrder`

This lesson uses Java 17+ and the `jakarta.persistence` package. For JPA 2.x projects using `javax.persistence`, adjust dependencies, annotations, and configuration to match the corresponding version.

### 4.1. `OrderStatus` Enum

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

### 4.2. `Customer` Entity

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

    @Column(name = "email", nullable = false, unique = true, length = 180)
    private String email;

    @Column(name = "full_name", nullable = false, length = 160)
    private String fullName;

    protected Customer() {
    }

    public Customer(String email, String fullName) {
        this.email = email;
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

### 4.3. `PurchaseOrder` Entity with Native Queries

~~~java
package com.example.shop.domain;

import com.example.shop.dto.OrderOverview;
import jakarta.persistence.Column;
import jakarta.persistence.ConstructorResult;
import jakarta.persistence.ColumnResult;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.NamedNativeQueries;
import jakarta.persistence.NamedNativeQuery;
import jakarta.persistence.SqlResultSetMapping;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "purchase_orders")
@NamedNativeQueries({
    @NamedNativeQuery(
        name = "PurchaseOrder.findByCustomerAndStatusNative",
        query = """
            SELECT o.id, o.order_code, o.customer_id,
                   o.status, o.total_amount, o.created_at
            FROM purchase_orders o
            WHERE o.customer_id = ?1
              AND o.status = ?2
            ORDER BY o.created_at DESC, o.id DESC
            """,
        resultClass = PurchaseOrder.class
    ),
    @NamedNativeQuery(
        name = "PurchaseOrder.countByStatusNative",
        query = """
            SELECT COUNT(*)
            FROM purchase_orders o
            WHERE o.status = ?1
            """
    ),
    @NamedNativeQuery(
        name = "PurchaseOrder.overviewByCustomerNative",
        query = """
            SELECT
                o.id AS order_id,
                o.order_code AS order_code,
                c.email AS customer_email,
                o.total_amount AS total_amount
            FROM purchase_orders o
            JOIN customers c ON c.id = o.customer_id
            WHERE o.customer_id = ?1
            ORDER BY o.id DESC
            """,
        resultSetMapping = "OrderOverviewMapping"
    )
})
@SqlResultSetMapping(
    name = "OrderOverviewMapping",
    classes = @ConstructorResult(
        targetClass = OrderOverview.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_code", type = String.class),
            @ColumnResult(name = "customer_email", type = String.class),
            @ColumnResult(name = "total_amount", type = BigDecimal.class)
        }
    )
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(
        name = "total_amount",
        precision = 15,
        scale = 2,
        nullable = false
    )
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
~~~

Several points to note:

- `@NamedNativeQuery` definitions are **metadata**; no SQL executes when declared.
- `findByCustomerAndStatusNative` maps results to an **entity**.
- `countByStatusNative` returns a **scalar** value, not an entity.
- `overviewByCustomerNative` uses `@SqlResultSetMapping` to instantiate a **DTO**.
- `?1` and `?2` are positional parameters in this example. Native positional parameter syntax and support should be verified with your JPA version and provider.
- `@Enumerated(EnumType.STRING)` describes enum mapping for the entity, but **binding an enum directly into native SQL is not always converted automatically like in JPQL**. With a `VARCHAR` column as shown, the repository can bind `status.name()`.
- The SQL uses `purchase_orders`, `customer_id`, and `total_amount` because those are **physical database names**.

### 4.4. DTO for Constructor Mapping

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;

public record OrderOverview(
    Long orderId,
    String orderCode,
    String customerEmail,
    BigDecimal totalAmount
) {
}
~~~

The Java record has a constructor accepting four arguments in component order. In `@ConstructorResult`, column order must match that constructor:

~~~text
order_id        -> Long
order_code      -> String
customer_email  -> String
total_amount    -> BigDecimal
~~~

If the driver returns an incompatible type, declaring `@ColumnResult(type = ...)` can specify the desired type, though it **does not completely replace actual provider/JDBC conversion support**.

### 4.5. Illustrative SQL Schema

Example using an RDBMS with compatible identity column syntax:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(180) NOT NULL UNIQUE,
    full_name VARCHAR(160) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(255) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_purchase_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

This DDL only illustrates table structure. With native SQL, drift between actual migration schemas and hardcoded table/column names in queries is a major concern: renaming `purchase_orders` to `orders` in the database will invalidate old named native queries unless updated or migrated together.

## 5. Invoking Parameterized Named Native Queries

Repository:

~~~java
package com.example.shop.repository;

import com.example.shop.domain.OrderStatus;
import com.example.shop.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import java.util.List;

public final class PurchaseOrderReader {

    private final EntityManager em;

    public PurchaseOrderReader(EntityManager em) {
        this.em = em;
    }

    public List<PurchaseOrder> findByCustomerAndStatus(
            long customerId,
            OrderStatus status) {

        return em.createNamedQuery(
                "PurchaseOrder.findByCustomerAndStatusNative",
                PurchaseOrder.class
            )
            .setParameter(1, customerId)
            .setParameter(2, status.name())
            .getResultList();
    }
}
~~~

This represents a concrete SQL execution:

1. JPA looks up `PurchaseOrder.findByCustomerAndStatusNative` in metadata.
2. The provider prepares the corresponding native SQL.
3. The repository binds the two parameter values onto the query object.
4. `getResultList()` executes the SELECT statement.
5. The provider maps matching rows into `PurchaseOrder` entities.

**A named query name is not a file path or Java method name.** A single-character typo prevents JPA from finding the metadata.

### 5.1. Are Named Parameters in Native SQL Portable?

JPQL supports named parameters:

~~~jpql
WHERE o.status = :status
~~~

With **native SQL**, however, support for `:status` parameters varies across providers and JPA generations. Under the traditional JPA portability model, **positional parameters** are the safer option.

Native example:

~~~sql
WHERE o.customer_id = ?1
  AND o.status = ?2
~~~

Binding:

~~~java
query.setParameter(1, customerId);
query.setParameter(2, status.name());
~~~

Keep these distinctions in mind:

- `?1`, `?2` here are interpreted by the provider as **native query parameters**.
- The SQL sent down to JDBC may use `?` placeholders instead of raw `?1`.
- Native SQL syntax and provider extensions may parse parameters differently; **test on your actual provider and version**.
- Named `:param` syntax in native SQL can be a convenient extension, but should not be treated as a universal portability guarantee across all providers.

### 5.2. Never Concatenate Input into SQL Strings

Wrong:

~~~java
String sql =
    "SELECT * FROM purchase_orders WHERE status = '" +
    userInput + "'";
~~~

Better: bind parameters:

~~~java
query.setParameter(1, allowedStatus);
~~~

Parameter binding prevents input from becoming SQL syntax and lets the provider/JDBC handle values and types properly.

However, parameters **cannot replace table names, column names, ORDER BY fields, or SQL function names**. If structural parts must be chosen dynamically, use an application-controlled whitelist.

## 6. `getResultList`, `getSingleResult`, and `executeUpdate`

### 6.1. List Query

~~~java
List<PurchaseOrder> orders = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatusNative",
        PurchaseOrder.class
    )
    .setParameter(1, customerId)
    .setParameter(2, OrderStatus.CONFIRMED.name())
    .getResultList();
~~~

When no rows match, `getResultList()` returns an empty list.

### 6.2. Scalar `COUNT` Query

Named query:

~~~sql
SELECT COUNT(*)
FROM purchase_orders
WHERE status = ?1
~~~

Invocation:

~~~java
Object result = em.createNamedQuery(
        "PurchaseOrder.countByStatusNative"
    )
    .setParameter(1, "CONFIRMED")
    .getSingleResult();

long count = ((Number) result).longValue();
~~~

**Why cast to `Number` instead of directly to `Long`?** With native SQL, providers/drivers can return different Java numeric types, such as `Long` or `BigInteger`, depending on version and mapping behavior. When metadata mapping does not commit to a specific type, converting via `Number` is safer.

Avoid writing:

~~~java
Long count = (Long) query.getSingleResult();
~~~

without first confirming the exact result type. With a count query explicitly mapped via `@ColumnResult(type = Long.class)`, you can enforce a stronger type contract, though it still needs runtime verification.

### 6.3. Single Record Query

~~~java
PurchaseOrder order = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatusNative",
        PurchaseOrder.class
    )
    .setParameter(1, customerId)
    .setParameter(2, "CONFIRMED")
    .getSingleResult();
~~~

If a query can return multiple orders, `getSingleResult()` is the wrong choice:

- Zero results: throws `NoResultException`.
- Multiple results: throws `NonUniqueResultException`.

Use a query that genuinely returns at most one row, or `getResultList()` with pagination/limits appropriate to the business logic.

### 6.4. Updating or Deleting via Native Queries

Native SQL is not restricted to SELECT. An `UPDATE` or `DELETE` uses:

~~~java
int affected = em.createNamedQuery(
        "PurchaseOrder.cancelDraftNative"
    )
    .setParameter(1, "CANCELLED")
    .setParameter(2, "DRAFT")
    .executeUpdate();
~~~

`executeUpdate()` returns the affected row count reported by JPA. It requires an **active write transaction** and careful handling of persistence context effects (explained later).

## 7. Mapping Native Results to Entities

Configuration:

~~~java
@NamedNativeQuery(
    name = "PurchaseOrder.findByCustomerAndStatusNative",
    query = """
        SELECT o.id, o.order_code, o.customer_id,
               o.status, o.total_amount, o.created_at
        FROM purchase_orders o
        WHERE o.customer_id = ?1
          AND o.status = ?2
        """,
    resultClass = PurchaseOrder.class
)
~~~

specifies that SQL results should instantiate or resolve `PurchaseOrder` entities according to JPA metadata.

**The ID column alone is not enough.** When mapping native results directly to an entity, you must provide all columns the provider requires to materialize the entity accurately, including mapped columns and FKs per the entity mapping. Omitting columns can trigger SQL/JDBC errors, mapping exceptions, or non-portable behavior.

### 7.1. `SELECT *` Is Convenient, Not Always Best

Example:

~~~sql
SELECT o.*
FROM purchase_orders o
WHERE o.id = ?1;
~~~

This form is convenient when a single table contains all fields of a simple entity. However:

- Schema additions widen the result set.
- Multi-table JOINs with `SELECT *` produce duplicate column names.
- Entity inheritance or secondary table mappings are more complex than a single table.
- Schema changes can affect queries unexpectedly.

For clear entity results and schema stability, explicitly selecting all needed columns with clear aliases is easier to control.

### 7.2. Native Entity Results Still Participate in the Persistence Context

When `EntityManager` returns entities from a native query:

- JPA recognizes each entity via persistence unit identity and mapping.
- Returned entities become managed in the current context.
- If an entity with the same ID is already managed, the provider maintains identity consistency within the context.
- Modifying the managed entity is subject to dirty checking in the transaction.
- Unloaded LAZY associations can still emit additional SQL upon access.

**Using a native query does not automatically make entity results detached DTOs.** Result behavior depends on the declared result mapping.

### 7.3. A Native JOIN Does Not Automatically Mean an Association Fetch

Statement:

~~~sql
SELECT o.*
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE c.email = ?1
~~~

uses a JOIN to **filter** orders, while selecting only `o` columns. Do not assume `o.customer` is initialized with all `Customer` fields already loaded.

If the application later iterates:

~~~java
for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getEmail());
}
~~~

the provider may execute extra SQL queries depending on fetch strategy and caching. A native JOIN used for filtering is not automatically equivalent to a JPQL fetch join.

For views that only need the email, a DTO projection is usually cleaner than asking the ORM to materialize an entire object graph.

## 8. When `@SqlResultSetMapping` Is Needed

A native query can return:

- A single entity.
- A scalar like `COUNT`.
- Multiple scalar columns as `Object[]`.
- A DTO constructed via constructor.
- Multiple entities in the same row.
- A mix of entities and scalars.

`@SqlResultSetMapping` lets you define a named configuration describing **how to map an SQL `ResultSet` into Java objects**.

Example:

~~~java
@SqlResultSetMapping(
    name = "OrderOverviewMapping",
    classes = @ConstructorResult(
        targetClass = OrderOverview.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_code", type = String.class),
            @ColumnResult(name = "customer_email", type = String.class),
            @ColumnResult(
                name = "total_amount",
                type = BigDecimal.class
            )
        }
    )
)
~~~

The SQL must expose matching aliases:

~~~sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    c.email AS customer_email,
    o.total_amount AS total_amount
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.customer_id = ?1;
~~~

**SQL aliases form the contract between the query and the mapping.** Changing `AS customer_email` to `AS email_address` without updating `@ColumnResult(name = "customer_email")` can cause the mapper to fail to locate the expected column.

### 8.1. `@ConstructorResult` with a DTO/Record

Record:

~~~java
public record OrderOverview(
    Long orderId,
    String orderCode,
    String customerEmail,
    BigDecimal totalAmount
) {
}
~~~

When the provider supports the declared type conversions, each row is passed into the constructor:

~~~text
SQL row:
  order_id       = 101
  order_code     = PO-101
  customer_email = a@example.com
  total_amount   = 210.50

                |
                v

new OrderOverview(101L, "PO-101", "a@example.com", 210.50)
~~~

This DTO **is not a managed JPA entity**. Modifying fields (on a mutable DTO) or creating a new record is not synchronized to the database via dirty checking.

### 8.2. Retrieving DTO Results

~~~java
List<OrderOverview> result = em.createNamedQuery(
        "PurchaseOrder.overviewByCustomerNative",
        OrderOverview.class
    )
    .setParameter(1, customerId)
    .getResultList();
~~~

When calling `createNamedQuery(name, ResultClass.class)`, the runtime/provider must resolve the typed result matching `resultSetMapping`. On providers or versions that do not support typed results for complex mappings, use the untyped overload and convert elements in a controlled manner.

Do not assume an arbitrary `@SqlResultSetMapping` returns entities merely because the annotation sits on an entity class.

### 8.3. `@ColumnResult` for Scalars

A scalar-only result mapping can be declared as:

~~~java
@SqlResultSetMapping(
    name = "MonthlyRevenueScalars",
    columns = {
        @ColumnResult(name = "month_start"),
        @ColumnResult(name = "monthly_revenue", type = BigDecimal.class)
    }
)
~~~

SQL:

~~~sql
SELECT
    DATE_TRUNC('month', created_at) AS month_start,
    SUM(total_amount) AS monthly_revenue
FROM purchase_orders
WHERE status = 'CONFIRMED'
GROUP BY DATE_TRUNC('month', created_at)
ORDER BY month_start;
~~~

When a row contains multiple scalars, JPA typically returns `Object[]` per mapping rules; the exact Java type of `month_start` depends on the driver and provider if not explicitly declared.

For reports, converting rows to a DTO inside the repository keeps `Object[]` and JDBC-specific types out of the service layer.

## 9. `@EntityResult` and `@FieldResult` for Complex Aliases

When native SQL joins multiple tables and column names collide, `@EntityResult` and `@FieldResult` may be needed.

Example where both tables have an `id` column:

~~~sql
SELECT
    o.id AS order_pk,
    o.order_code AS order_code,
    o.customer_id AS customer_fk,
    o.status AS order_status,
    o.total_amount AS order_total,
    o.created_at AS order_created,
    c.id AS customer_pk,
    c.email AS customer_email,
    c.full_name AS customer_full_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
~~~

If the provider needs to build entities from aliases `order_pk` and `order_status`, an explicit mapping looks like:

~~~java
@SqlResultSetMapping(
    name = "OrderEntityAliased",
    entities = @EntityResult(
        entityClass = PurchaseOrder.class,
        fields = {
            @FieldResult(name = "id", column = "order_pk"),
            @FieldResult(
                name = "orderCode",
                column = "order_code"
            ),
            @FieldResult(
                name = "customer",
                column = "customer_fk"
            ),
            @FieldResult(
                name = "status",
                column = "order_status"
            ),
            @FieldResult(
                name = "totalAmount",
                column = "order_total"
            ),
            @FieldResult(
                name = "createdAt",
                column = "order_created"
            )
        }
    )
)
~~~

Points to remember:

- `name` in `@FieldResult` is the **JPA property** on the entity.
- `column` is the **column/alias in the SQL `ResultSet`**.
- `@ManyToOne` associations may require mapping FK columns or provider-specific mapping rules.
- The entity primary key must be fully specified.
- With entity inheritance, composite keys, secondary tables, or multiple entities per result, configuration becomes significantly more complex.

**The example above illustrates alias metadata declaration**, not a claim that every provider supports all association/inheritance models identically in native result mappings. For simple entities, `resultClass` is usually easier to maintain.

### 9.1. Mapping Multiple Entities per Row

An `@SqlResultSetMapping` can declare multiple `@EntityResult` entries. When a query selects both `PurchaseOrder` and `Customer`, the provider can return each row as an `Object[]` containing the mapped entities.

This does not automatically convert an SQL join into a JPQL fetch join; the application must still account for result types, associations, and object identity. If an API only needs a few columns from both tables, **DTO mapping** is usually much simpler.

## 10. Scalar Results: Why Direct Type Casts Are Not Always Reliable

Native SQL:

~~~sql
SELECT COUNT(*) AS total_count
FROM purchase_orders;
~~~

The provider may return `Long`, `BigInteger`, or another `Number` subclass depending on the driver, ORM, and version.

Safer approach:

~~~java
Number total = (Number) query.getSingleResult();

long count = total.longValue();
~~~

If a fixed type is needed, consider mapping:

~~~java
@SqlResultSetMapping(
    name = "LongCountMapping",
    columns = @ColumnResult(
        name = "total_count",
        type = Long.class
    )
)
~~~

Still verify against the databases and providers your project supports.

Similarly:

- `DECIMAL`/`NUMERIC` usually maps well to `BigDecimal`.
- `DATE` and `TIMESTAMP` can arrive as different JDBC or `java.time` types.
- `UUID` may require specific driver/provider mapping.
- `JSON`/`JSONB` can return driver-specific objects if no mapper is configured.
- Arrays and geometry types may require provider extensions.

This is why custom native queries are not simply dropping SQL strings in place of JPQL; **the data type contract at the JDBC boundary** requires attention.

## 11. Paginating and Ordering Native Queries

`Query` provides standard pagination methods:

~~~java
List<PurchaseOrder> page = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatusNative",
        PurchaseOrder.class
    )
    .setParameter(1, customerId)
    .setParameter(2, "CONFIRMED")
    .setFirstResult(40)
    .setMaxResults(20)
    .getResultList();
~~~

Checks to perform:

- Does the provider support pagination for that native query type in the target dialect?
- Is the SQL rendered using `LIMIT/OFFSET`, `FETCH FIRST`, or another clause?
- Is there a deterministic `ORDER BY` so pages remain stable?
- Could result mapping cause the SQL row count to differ from the returned entity count?
- Does the query already specify `LIMIT` internally, risking double-limiting when `setMaxResults` is also called?

### 11.1. Non-Deterministic `ORDER BY` Causes Duplicate Rows Across Pages

If you only write:

~~~sql
ORDER BY o.created_at DESC
~~~

and multiple orders share the same `created_at`, the order among tied rows is not guaranteed.

Add a tie-breaker key:

~~~sql
ORDER BY o.created_at DESC, o.id DESC
~~~

Under frequent concurrent writes, offset pagination can still duplicate or skip records across requests. When strong stability and high throughput are required, consider keyset pagination over the exact sort key tuple.

### 11.2. Vendor Native SQL Can Handle Pagination Directly

Advanced analytical queries may intentionally use window functions or CTEs to paginate within groups. Do not treat `setMaxResults` as a harmless adjustment if the query already applies internal limiting logic.

What matters is enforcing a consistent **offset, limit, sort, and total count** contract regardless of database syntax.

## 12. PostgreSQL-Specific Named Native Query: `date_trunc`

Suppose we need monthly revenue:

~~~sql
SELECT
    DATE_TRUNC('month', o.created_at) AS month_start,
    SUM(o.total_amount) AS monthly_revenue
FROM purchase_orders o
WHERE o.status = ?1
GROUP BY DATE_TRUNC('month', o.created_at)
ORDER BY month_start;
~~~

`DATE_TRUNC('month', ...)` is PostgreSQL syntax. It can be declared as:

~~~java
@NamedNativeQuery(
    name = "Report.monthlyRevenuePostgres",
    query = """
        SELECT
            DATE_TRUNC('month', o.created_at) AS month_start,
            SUM(o.total_amount) AS monthly_revenue
        FROM purchase_orders o
        WHERE o.status = ?1
        GROUP BY DATE_TRUNC('month', o.created_at)
        ORDER BY month_start
        """,
    resultSetMapping = "MonthlyRevenueMapping"
)
~~~

DTO:

~~~java
public record MonthlyRevenue(
    java.time.LocalDateTime monthStart,
    java.math.BigDecimal revenue
) {
}
~~~

Desired mapping:

~~~java
@SqlResultSetMapping(
    name = "MonthlyRevenueMapping",
    classes = @ConstructorResult(
        targetClass = MonthlyRevenue.class,
        columns = {
            @ColumnResult(
                name = "month_start",
                type = java.time.LocalDateTime.class
            ),
            @ColumnResult(
                name = "monthly_revenue",
                type = java.math.BigDecimal.class
            )
        }
    )
)
~~~

**Verify the actual runtime data type** produced by `date_trunc` based on the `TIMESTAMP` column type, JDBC driver, and JPA provider. If the provider cannot convert directly to `LocalDateTime`, the repository can use an intermediate scalar mapping and convert explicitly.

### 12.1. An Equivalent Query on MySQL Uses Different SQL

MySQL commonly uses functions such as:

~~~sql
SELECT
    DATE_FORMAT(o.created_at, '%Y-%m') AS month_key,
    SUM(o.total_amount) AS monthly_revenue
FROM purchase_orders o
WHERE o.status = ?
GROUP BY DATE_FORMAT(o.created_at, '%Y-%m')
ORDER BY month_key;
~~~

Differences:

- Different function names.
- `DATE_FORMAT` usually returns a **string**, not a timestamp.
- Timezone, collation, and date arithmetic rules can differ.
- Native SQL parameter syntax/types remain provider-dependent.

Consequently, you cannot keep the same `MonthlyRevenue(LocalDateTime, BigDecimal)` mapping unchanged on MySQL without a compatible **conversion layer**.

### 12.2. Share a Single Business API

The service should depend only on a contract:

~~~java
public interface RevenueReportRepository {
    List<MonthlyRevenue> monthlyRevenue(OrderStatus status);
}
~~~

PostgreSQL and MySQL implementations can run different SQL yet **return the same domain result type**, after the repository handles type conversion and normalizes time boundaries.

Do not scatter `if postgres ... else mysql ...` branches across services or controllers.

## 13. PostgreSQL `JSONB` and Vendor-Specific SQL

Suppose the `customers` table has a `JSONB` column named `preferences`:

~~~sql
ALTER TABLE customers
ADD COLUMN preferences JSONB;
~~~

Sample data:

~~~sql
UPDATE customers
SET preferences = '{"tier":"GOLD","locale":"vi-VN"}'::jsonb
WHERE id = 42;
~~~

PostgreSQL provides a function to extract a JSONB key's text value:

~~~sql
SELECT
    c.id,
    c.email
FROM customers c
WHERE jsonb_extract_path_text(c.preferences, 'tier') = 'GOLD';
~~~

Named native query:

~~~java
@NamedNativeQuery(
    name = "Customer.findByPreferenceTierPostgres",
    query = """
        SELECT c.id, c.email, c.full_name
        FROM customers c
        WHERE jsonb_extract_path_text(c.preferences, 'tier') = ?1
        """,
    resultClass = Customer.class
)
~~~

In this example, the query returns `Customer` entities matching the mapped columns of the entity. The `preferences` column is not mapped as a Java field on the sample entity; if JSON field mapping is added later, `resultClass` and the SQL select list must be updated to cover it.

Invocation:

~~~java
List<Customer> goldCustomers = em.createNamedQuery(
        "Customer.findByPreferenceTierPostgres",
        Customer.class
    )
    .setParameter(1, "GOLD")
    .getResultList();
~~~

### 13.1. Do Not Confuse PostgreSQL JSON Functions with MySQL

MySQL provides functions like `JSON_EXTRACT` and `JSON_UNQUOTE`. An analogous query idea looks like:

~~~sql
SELECT c.id, c.email, c.full_name
FROM customers c
WHERE JSON_UNQUOTE(
    JSON_EXTRACT(c.preferences, '$.tier')
) = ?;
~~~

Things to compare before sharing the same contract:

- `JSONB` vs `JSON` column types.
- Returned value types.
- Missing-key vs JSON `null` rules.
- Index support for JSON paths.
- How the optimizer evaluates expressions.
- Path expression escaping rules.
- Minimum DB version supporting the feature.

**`@NamedNativeQuery` does not translate a PostgreSQL function into a MySQL function.**

### 13.2. Watch Out for Vendor Operators and Parameter Parsers

PostgreSQL includes vendor-specific operators and cast syntax such as `::jsonb`, `->`, or `->>`. Some ORM SQL parsers may mistake the `:` inside `::` for a native named parameter prefix depending on provider and version.

If you encounter parser issues, consider using standard cast syntax:

~~~sql
CAST(?1 AS jsonb)
~~~

where appropriate, or SQL functions / driver bindings, rather than assuming every vendor syntax passes untouched through the JPA parser.

Also test how JSON values bind over JDBC; passing a Java `String` does not always automatically convert to `JSONB` as expected.

## 14. CTEs and Window Functions in Named Native Queries

A report requires retrieving the **latest order per customer**.

On a database supporting window functions:

~~~sql
WITH ranked_orders AS (
    SELECT
        o.id,
        o.customer_id,
        o.order_code,
        o.created_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.created_at DESC, o.id DESC
        ) AS row_rank
    FROM purchase_orders o
    WHERE o.status = ?1
)
SELECT
    r.id,
    r.customer_id,
    r.order_code,
    r.created_at
FROM ranked_orders r
WHERE r.row_rank = 1
ORDER BY r.customer_id;
~~~

Common pitfalls:

- The query selects only **four columns**, which is not enough to map the full sample `PurchaseOrder` entity (`status` and `total_amount` are missing). Therefore, **do not specify `resultClass = PurchaseOrder.class`** unless all required columns are added.
- Prefer returning a **DTO** matching the four columns, or select all entity columns if you truly want managed entities.
- `ROW_NUMBER()` and CTE support/optimization depend on the database and version.
- The secondary `id DESC` ordering breaks ties deterministically when timestamps match.

DTO:

~~~java
public record LatestOrderRow(
    Long orderId,
    Long customerId,
    String orderCode,
    java.time.LocalDateTime createdAt
) {
}
~~~

You can use `@SqlResultSetMapping` with a constructor and matching aliases, or transform `Object[]` inside the repository once the type contract is verified.

### 14.1. Why Not Just Use `SELECT MAX(created_at)`?

A query like:

~~~sql
SELECT customer_id, MAX(created_at)
FROM purchase_orders
GROUP BY customer_id;
~~~

returns the maximum timestamp, **without identifying a unique order row** when multiple orders share that timestamp.

Window functions with `ROW_NUMBER()` and an ID tie-breaker express the “latest” rule cleanly, though they still require testing against the target database.

## 15. `@NamedNativeQueries` and Organizing Multiple Queries

When multiple queries belong to one entity:

~~~java
@NamedNativeQueries({
    @NamedNativeQuery(
        name = "PurchaseOrder.findRecentNative",
        query = """
            SELECT o.id, o.order_code, o.customer_id,
                   o.status, o.total_amount, o.created_at
            FROM purchase_orders o
            WHERE o.created_at >= ?1
            ORDER BY o.created_at DESC, o.id DESC
            """,
        resultClass = PurchaseOrder.class
    ),
    @NamedNativeQuery(
        name = "PurchaseOrder.countAllNative",
        query = "SELECT COUNT(*) FROM purchase_orders"
    )
})
~~~

The queries have distinct names, both scoped to the persistence unit.

Benefits:

- Avoids duplicating SQL across repositories and services.
- Enforces consistent naming conventions.
- Allows providers to validate/register metadata during persistence unit startup.
- Keeps all callers aligned on the same SQL structure.

Drawbacks:

- Entity classes bloat if overloaded with long reporting queries.
- PostgreSQL-specific SQL can end up on shared entities also used in MySQL builds.
- Schema changes require coordinated updates to native SQL.
- Column renames are not caught by the Java compiler.

Thus, named native queries need an **organizational policy**, not simply dumping every SQL query into annotations.

## 16. Declaring Named Native Queries in `orm.xml`

JPA supports XML mapping metadata to configure queries instead of placing every annotation on entities.

Example extracted into `META-INF/orm.xml` matching the Jakarta Persistence schema:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <named-native-query name="PurchaseOrder.findAllNative">
        <query><![CDATA[
            SELECT o.id, o.order_code, o.customer_id,
                   o.status, o.total_amount, o.created_at
            FROM purchase_orders o
            ORDER BY o.id DESC
        ]]></query>
        <result-class>com.example.shop.domain.PurchaseOrder</result-class>
    </named-native-query>

</entity-mappings>
~~~

This metadata example targets Jakarta Persistence 3.1; file path, namespace/schema, and XML registration must match your JPA version.

In particular, **do not register two differently defined queries under the same name** in annotations and XML unless you clearly understand precedence/override rules. The cleanest approach is maintaining **one authoritative definition source** per query name within a persistence unit.

### 16.1. When Is XML Preferable?

XML can be helpful when:

- SQL statements are long and would clutter entity classes.
- Separate persistence unit configurations are maintained per database vendor.
- Query metadata belongs alongside other XML mappings.
- The project already manages XML configuration cleanly in its release process.

XML is not inherently superior to annotations. For smaller projects targeting one database, annotations can be very clear. What matters is consistent management of naming, scope, versioning, and testing.

## 17. Named Native Queries Are Not Automatically Translated Across Dialects

A named native query containing:

~~~sql
SELECT DATE_TRUNC('month', created_at)
FROM purchase_orders;
~~~

**does not become portable** just because Hibernate supports dialects for both PostgreSQL and MySQL.

The JPA provider can:

- Bind parameters.
- Map results.
- Apply supported pagination mechanisms and hints.
- Execute the native SQL over JDBC.

However, it is not responsible for **rewriting entire PostgreSQL SQL statements** into Oracle, MySQL, or SQL Server equivalents. Translating JPQL/Criteria differs fundamentally from executing native SQL.

### 17.1. Forms of Database Dependency

| Feature | Dependency |
| --- | --- |
| `DATE_TRUNC` function | PostgreSQL and databases supporting it |
| `JSONB`, `->>` | PostgreSQL JSON types and operators |
| `DATE_FORMAT`, `JSON_EXTRACT` | MySQL and databases providing those functions |
| `TOP`, `OFFSET FETCH`, `LIMIT` | Pagination syntax per dialect/version |
| `MERGE` or vendor UPSERT | Conflict handling semantics |
| `RETURNING` | DML result clauses and provider retrieval support |
| `FOR UPDATE SKIP LOCKED` | Locking semantics and isolation per DB |
| Window functions / CTEs | DB version and optimizer behavior |
| Quoted identifiers | Case-folding and quoting rules |
| Boolean/UUID/JSON/array | JDBC types and mapping |

Even SQL that runs on two databases requires checking **result types, null handling, collation, and transaction semantics**.

## 18. Designing Repositories with Database Adapters

Instead of placing PostgreSQL and MySQL SQL together on a shared entity regardless of environment, define an interface:

~~~java
package com.example.shop.repository;

import com.example.shop.dto.MonthlyRevenue;
import java.util.List;

public interface RevenueReportRepository {
    List<MonthlyRevenue> findMonthlyRevenue(String status);
}
~~~

Two implementations:

~~~text
                         RevenueReportRepository
                                  |
                     +------------+------------+
                     |                         |
                     v                         v
          PostgresRevenueRepository   MySqlRevenueRepository
                     |                         |
              DATE_TRUNC(...)            DATE_FORMAT(...)
                     |                         |
                 PostgreSQL                  MySQL
                     \                         /
                      +-----------+-----------+
                                  |
                           MonthlyRevenue DTO
~~~

Queries can be organized in two ways:

**Approach A — environment-specific named native queries:** supply separate XML/persistence-unit metadata so each environment registers matching names and SQL. If sharing one logical name across different SQL variants, ensure at runtime **only one definition** is registered in that persistence unit.

**Approach B — native SQL inside repository adapters:** each implementation calls `createNativeQuery(...)` or encapsulates SQL in a dedicated query class, avoiding registering database-incompatible named queries at startup.

There is no rule stating named native queries are always superior to `createNativeQuery`. When two environments require significantly different SQL, repository adapters are often clearer and prevent invalid metadata registration in incompatible environments.

### 18.1. API Boundaries Should Return Domain Data

Example `MonthlyRevenue`:

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;
import java.time.YearMonth;

public record MonthlyRevenue(
    YearMonth month,
    BigDecimal revenue
) {
}
~~~

In PostgreSQL, the raw result may be a timestamp representing the first day of the month. In MySQL, it may be a string like `"2026-11"`. The repository adapter converts both into **`YearMonth`** while applying a consistent timezone policy.

The service simply receives:

~~~java
List<MonthlyRevenue> monthlyRevenue =
    repository.findMonthlyRevenue("CONFIRMED");
~~~

It does not need to know about `PGobject`, `DATE_FORMAT`, JDBC timestamp types, or vendor function names.

## 19. Native SQL and Transactions: SELECT vs. DML

### 19.1. SELECT Does Not Auto-Commit

~~~java
List<PurchaseOrder> orders =
    em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatusNative",
        PurchaseOrder.class
    )
    .setParameter(1, customerId)
    .setParameter(2, "CONFIRMED")
    .getResultList();
~~~

A SELECT query reads data within the caller's transaction and persistence context. Executing SELECT **does not trigger a commit**.

Within a transaction, SQL SELECT results can still be affected by transaction isolation and unflushed managed changes.

### 19.2. UPDATE/DELETE Requires an Active Transaction

Named native DML:

~~~java
@NamedNativeQuery(
    name = "PurchaseOrder.cancelDraftNative",
    query = """
        UPDATE purchase_orders
        SET status = ?1
        WHERE status = ?2
        """
)
~~~

Resource-local execution:

~~~java
em.getTransaction().begin();

try {
    int affected = em.createNamedQuery(
            "PurchaseOrder.cancelDraftNative"
        )
        .setParameter(1, "CANCELLED")
        .setParameter(2, "DRAFT")
        .executeUpdate();

    em.getTransaction().commit();

    System.out.println("Affected rows: " + affected);
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
~~~

This is a `RESOURCE_LOCAL` example. With JTA or Spring, the transaction manager/container coordinates commit and rollback; do not call `em.getTransaction()` directly on a JTA-managed `EntityManager`.

### 19.3. `executeUpdate` Does Not Mean the Transaction Has Committed

`executeUpdate()` runs the SQL UPDATE inside the transaction and returns the affected row count. The transaction can still roll back afterward.

If a service needs to emit external notifications outside the database, do not treat `affected > 0` as proof of durable commit. Use post-commit events or a transactional outbox according to reliability requirements.

## 20. Native Bulk DML Can Leave the Persistence Context Stale

This is one of the easiest mistakes to make.

Suppose:

~~~java
PurchaseOrder managed =
    em.find(PurchaseOrder.class, orderId);

System.out.println(managed.getStatus()); // DRAFT
~~~

Then the application executes a native UPDATE:

~~~java
em.createNativeQuery(
    "UPDATE purchase_orders SET status = 'CONFIRMED' WHERE id = ?1"
)
.setParameter(1, orderId)
.executeUpdate();
~~~

Inside the persistence context, `managed` may still hold `status = DRAFT`. The database was updated within the transaction, yet native SQL **is not equivalent to invoking setters on managed entities**.

~~~text
Persistence context                 Database
-------------------                 -------------------
PurchaseOrder#101
  status = DRAFT                    row #101 status = DRAFT
         |                                    |
         | native SQL UPDATE                  |
         +----------------------------------->|
                                              v
                                     row #101 status = CONFIRMED

Managed object may still show DRAFT if not refreshed/cleared.
~~~

Consequences:

- Subsequent queries or `find` calls for that entity may encounter stale managed state.
- `@PreUpdate` and entity lifecycle callbacks are bypassed compared to ordinary entity mutations.
- Cascades and orphan removal do not run automatically as when mutating a managed object graph.
- If the entity uses `@Version`, native SQL does not automatically preserve optimistic locking.
- Second-level caches may require provider-specific invalidation or synchronization.

### 20.1. Synchronizing Before and After Native DML

A controlled workflow:

~~~java
em.flush(); // Synchronize pending changes before DML when appropriate.

int changed = em.createNamedQuery(
        "PurchaseOrder.cancelDraftNative"
    )
    .setParameter(1, "CANCELLED")
    .setParameter(2, "DRAFT")
    .executeUpdate();

em.clear(); // Detach managed entities to avoid using stale state.
~~~

**Do not call `clear()` indiscriminately.** If the context holds unflushed changes, clearing discards them. `flush()` is not commit, and resetting the context affects all other managed entities in it.

When updating a single entity while keeping the rest of the context intact, selective `refresh(entity)` or reloading may be more appropriate depending on transaction state and business logic.

### 20.2. Native SQL and Optimistic Locking

An entity has:

~~~java
@Version
private long version;
~~~

Running native SQL:

~~~sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE id = ?;
~~~

does not automatically append `AND version = ?` or increment `version` like JPA dirty checking.

If the use case requires optimistic concurrency, the native query must explicitly check and increment the version column:

~~~sql
UPDATE purchase_orders
SET status = ?1,
    version = version + 1
WHERE id = ?2
  AND version = ?3;
~~~

When the updated row count is 0, the application must distinguish between a missing entity and a version conflict, handling errors and transactions as required.

**Do not assume a native named UPDATE carries the same optimistic locking semantics as mutating a `@Version`-annotated managed entity.**

## 21. Flushing Before Native Queries: Understanding Timing

Inside a transaction with pending changes:

~~~java
PurchaseOrder managed = em.find(PurchaseOrder.class, id);
managed.confirm();

List<?> rows = em.createNamedQuery(
    "PurchaseOrder.overviewByCustomerNative"
).setParameter(1, customerId)
 .getResultList();
~~~

The JPA provider may need to flush before the query depending on flush mode, provider implementation, and query impact analysis. With native SQL, the ORM's ability to determine **which tables a query touches** can be limited or rely on proprietary APIs.

Avoid false generalizations:

- “Native SELECT always flushes everything beforehand.”
- “Native SELECT never flushes.”
- “If an SQL SELECT ran, managed changes must already be committed.”

When correctness requires the native query to see pending changes within the same transaction, establish explicit transaction/`flush()` boundaries and verify behavior on your target provider. Remember that flush **only sends uncommitted SQL**.

## 22. SQL Injection: Protecting Both Data and Query Structure

### 22.1. Bind Values, Never Concatenate Strings

Wrong:

~~~java
String sql =
    "SELECT * FROM customers WHERE email = '" +
    emailFromRequest + "'";
~~~

Better:

~~~java
Query query = em.createNativeQuery(
    "SELECT id, email, full_name FROM customers WHERE email = ?1",
    Customer.class
);

query.setParameter(1, emailFromRequest);
~~~

With `@NamedNativeQuery`, fixed SQL text eliminates the need to interpolate inputs per invocation.

### 22.2. Table and Column Names Cannot Be Bound as Values

Do not write:

~~~sql
SELECT * FROM ?1 ORDER BY ?2;
~~~

expecting `?1` to become a table name and `?2` a column name.

SQL identifiers are part of **query structure**. If dynamic sorting is required, use a whitelist:

~~~java
public enum OrderSort {
    CREATED_DESC,
    AMOUNT_DESC
}
~~~

The repository maps the enum to predefined queries or constructs SQL strictly from **hardcoded, application-controlled identifiers**.

Never pass raw client-supplied `sortColumn`, `tableName`, or `functionName` directly into native SQL strings.

### 22.3. `LIKE` Wildcards Still Carry Semantics

Binding `"%a%"` is structurally safe, yet `%` and `_` remain wildcard characters inside SQL `LIKE`.

If an API needs **literal text matching**, escape patterns according to the SQL dialect and apply an appropriate `ESCAPE` clause. Do not treat parameterization as an automatic solution for search-pattern rules.

### 22.4. Data Access Authorization Must Be Enforced

Example:

~~~sql
SELECT o.*
FROM purchase_orders o
WHERE o.customer_id = ?1;
~~~

If `customerId` comes from a client-supplied URL parameter, a caller can probe other customers' IDs. Parameter binding does not enforce data authorization.

Verify that the caller is permitted to read that customer, or scope the query using a tenant/user ID obtained from a trusted security context:

~~~sql
WHERE o.tenant_id = ?1
  AND o.customer_id = ?2
~~~

Security predicates must be consistent across every query, including custom native SQL, since native queries do not automatically inherit repository/service-layer rules.

## 23. Native Queries and Hibernate-Specific Features

Hibernate provides extended native query APIs accessible via `unwrap`:

~~~java
org.hibernate.query.NativeQuery<?> hibernateQuery =
    em.createNativeQuery("SELECT ...")
      .unwrap(org.hibernate.query.NativeQuery.class);
~~~

Depending on the Hibernate version, you can register scalar types, synchronize query spaces, configure result transformers, and more.

However:

- Hibernate's `NativeQuery` is **not portable Jakarta Persistence API**.
- APIs can change between Hibernate 5 and Hibernate 6.
- Unwrapping queries created from named native queries can behave differently across providers.
- Switching to EclipseLink requires replacing Hibernate-specific code.

When using vendor extensions to solve real problems (such as JSON types, query space synchronization, or complex native mappings), **isolate them inside repository adapters** and document the required provider and version.

## 24. Logging SQL and Bind Parameters

To verify what SQL a named native query actually executes, enable logging in development and test environments.

Spring Boot example with Hibernate 6:

~~~properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

In Hibernate 5, the binding logger differs:

~~~properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
~~~

Expected log output resembles:

~~~text
DEBUG org.hibernate.SQL -
    SELECT o.id, o.order_code, o.customer_id, o.status,
           o.total_amount, o.created_at
    FROM purchase_orders o
    WHERE o.customer_id = ?
      AND o.status = ?
    ORDER BY o.created_at DESC, o.id DESC

TRACE org.hibernate.orm.jdbc.bind -
    binding parameter (1:BIGINT) <- [42]
TRACE org.hibernate.orm.jdbc.bind -
    binding parameter (2:VARCHAR) <- [CONFIRMED]
~~~

**This is an illustrative log example, not actual output from an execution in this lesson.**

For EclipseLink, provider-specific settings include:

~~~xml
<property
    name="eclipselink.logging.level.sql"
    value="FINE"/>
<property
    name="eclipselink.logging.parameters"
    value="true"/>
~~~

Do not apply one provider's logging settings expecting them to work on another.

### 24.1. What Should You Check?

- Do table and column names match the database migrations?
- Are parameters bound in the expected positions, types, and values?
- How many times does the query execute?
- Does result mapping trigger extra SQL to load associations?
- Is pagination pushed down to the database?
- Is a flush emitted before the query?
- Are there casting/JSON/enum/timestamp errors when JDBC reads results?

### 24.2. Never Enable Uncontrolled Bind Logging in Production

Bind logs can reveal emails, phone numbers, business codes, personal details, and sensitive data. Enable them only in safe environments with synthetic fixtures, and control log retention and access permissions.

SQL logs are invaluable for debugging, but recording raw bind values too broadly introduces security risk.

## 25. Named Native Queries and Performance

Hand-written SQL is not inherently faster than JPQL. Ultimately, **the database optimizes the final SQL**, unaware of whether it came from Criteria, JPQL, or `@NamedNativeQuery`.

What can differ:

- You can leverage CTEs, window functions, or vendor hints directly.
- You have tighter control over selected columns and JOINs.
- The provider skips JPQL translation, though JDBC and database execution still occur.
- You take greater responsibility for mapping accuracy and SQL tuning.

### 25.1. Check `EXPLAIN` Instead of Guessing

In PostgreSQL:

~~~sql
EXPLAIN
SELECT o.id, o.order_code, o.customer_id,
       o.status, o.total_amount, o.created_at
FROM purchase_orders o
WHERE o.customer_id = 42
  AND o.status = 'CONFIRMED'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

A candidate index to consider:

~~~sql
CREATE INDEX idx_orders_customer_status_time_id
ON purchase_orders (
    customer_id,
    status,
    created_at DESC,
    id DESC
);
~~~

Do not create this index blindly:

- Selectivity of `customer_id`/`status` varies by environment.
- Other queries may apply different filters.
- Indexes incur write overhead and storage costs.
- The database may prefer another index depending on statistics.
- Sort/limit and data distribution affect index choice.

Run `EXPLAIN (ANALYZE, BUFFERS)` in authorized environments to inspect real execution plans. For DML statements, remember `EXPLAIN ANALYZE` actually **executes writes**, so never run it carelessly on production.

### 25.2. JSON Expressions Need Appropriate Indexes

A PostgreSQL predicate:

~~~sql
WHERE jsonb_extract_path_text(preferences, 'tier') = 'GOLD'
~~~

may not use an ordinary index on another text column. Consider a JSONB index, an expression index, or a normalized column depending on query patterns and expression semantics.

Do not assume `GIN` is automatically right for every JSON comparison; base operator and index choices on the actual query and execution plan.

### 25.3. N+1 Can Still Happen

A native query returning `PurchaseOrder` entities followed by a service loop calling `getCustomer()` on each order can still emit many extra SELECT queries. Native queries do not eliminate lazy loading automatically.

If only `customer.email` is needed, use a DTO result mapping selecting the email directly, or design an appropriate fetch plan/association loading strategy.

## 26. Managing Query Lifecycle Across Schema Migrations

Named native SQL references physical names:

~~~sql
FROM purchase_orders
WHERE order_code = ?1
~~~

If a migration renames:

~~~text
purchase_orders.order_code
            |
            v
purchase_orders.external_code
~~~

the provider cannot automatically deduce it corresponds to `PurchaseOrder.orderCode`. Native queries must have their column names updated manually.

A reliable rollout process:

1. Identify all named native queries referencing the table or column being altered.
2. Prepare a database migration compatible with the currently running application version.
3. Update SQL in annotations or XML.
4. Update `@SqlResultSetMapping` and DTOs if aliases or types changed.
5. Run integration tests against the migrated schema.
6. Roll out in an order safe for rolling deployments.
7. Drop old schema structures only after no running application version depends on them.

**Renaming a Java field** does not break native SQL if the physical column name stays unchanged. Conversely, **renaming a database column** can break native SQL even though Java code still compiles cleanly.

### 26.1. Named Native Queries May Fail at Startup or Only at Execution

Providers may register `@NamedNativeQuery` metadata at boot without asking the database to parse the SQL immediately.

An SQL statement referencing a nonexistent function may fail only **on its first execution**. Do not treat “the application starts cleanly” as proof that every named native query is valid on the production database.

Include integration tests that actually execute critical queries during build and deployment verification.

## 27. Naming Conventions and Codebase Ownership

A typical project layout:

~~~text
com.example.shop
    domain/
        Customer.java
        PurchaseOrder.java
    dto/
        OrderOverview.java
        MonthlyRevenue.java
    repository/
        PurchaseOrderReader.java
        RevenueReportRepository.java
        PostgresRevenueRepository.java
        MySqlRevenueRepository.java
    service/
        OrderApplicationService.java
        RevenueReportService.java
    persistence/
        NativeQueryNames.java
    resources/
        META-INF/orm.xml
        db/migration/...
~~~

Depending on the project, named queries can live in annotations or XML, with **one authoritative source per query name**.

A constants class:

~~~java
public final class NativeQueryNames {

    private NativeQueryNames() {
    }

    public static final String ORDERS_BY_CUSTOMER_STATUS =
        "PurchaseOrder.findByCustomerAndStatusNative";

    public static final String ORDER_OVERVIEW =
        "PurchaseOrder.overviewByCustomerNative";

    public static final String COUNT_BY_STATUS =
        "PurchaseOrder.countByStatusNative";
}
~~~

Repository usage:

~~~java
em.createNamedQuery(
    NativeQueryNames.ORDERS_BY_CUSTOMER_STATUS,
    PurchaseOrder.class
);
~~~

Using compile-time constants in both annotations and callers reduces typo risk:

~~~java
@NamedNativeQuery(
    name = NativeQueryNames.COUNT_BY_STATUS,
    query = "SELECT COUNT(*) FROM purchase_orders WHERE status = ?1"
)
~~~

Annotation attributes require compile-time constant expressions; `public static final String` literals satisfy this rule.

**However, query name constants only eliminate typos in names; they do not validate SQL syntax, schema, or result mappings.**

## 28. Multi-Layer Testing of Native Queries

### 28.1. Metadata Testing

Verify the query name is registered in the persistence unit and can construct a `Query`:

~~~java
Query query = em.createNamedQuery(
    "PurchaseOrder.countByStatusNative"
);
~~~

A misspelled name throws `IllegalArgumentException`. Yet creating the `Query` object does not prove the SQL runs properly.

### 28.2. SQL Execution Testing

With seeded test data:

~~~java
Number count = (Number) em.createNamedQuery(
        "PurchaseOrder.countByStatusNative"
    )
    .setParameter(1, "CONFIRMED")
    .getSingleResult();
~~~

Assert the exact expected count matching the fixture, not merely that no exception was thrown.

### 28.3. Entity Mapping Testing

A query with `resultClass = PurchaseOrder.class` needs all mapped columns. Verify:

- Entity has the expected ID.
- `orderCode`, `status`, and `totalAmount` match fixture data.
- `customer` association resolves properly from the FK.
- No missing column or alias errors occur.
- Type/enum/date differences are handled cleanly.

### 28.4. DTO Constructor Mapping Testing

For `OrderOverviewMapping`, verify:

- Aliases `order_id`, `order_code`, `customer_email`, `total_amount` are present.
- Constructor parameter order and types match.
- Numeric fields map accurately to `BigDecimal`.
- Nullable fields obey the contract.
- 1-to-N SQL JOINs do not unintentionally duplicate DTOs.

### 28.5. Transaction and Stale State Testing

Combine a managed entity and a native UPDATE inside controlled transactions; verify refresh/clear rules, committed state, and rollback behavior.

Avoid relying on a newly persisted entity that has not been flushed as a test fixture for native SQL without understanding the provider's flush mode.

### 28.6. Testing Against Real Databases

An H2 in-memory test cannot prove PostgreSQL `JSONB`, `date_trunc`, CTEs, or collations behave identically to production.

If the application supports both PostgreSQL and MySQL, run each adapter's test suite against the real supported database engines and versions. A test matrix:

| Test case | PostgreSQL | MySQL |
| --- | --- | --- |
| Named query registered | Verify | Verify |
| Positional parameters | Verify | Verify |
| Entity result mapping | Verify | Verify |
| DTO mapping / timestamps | Verify | Verify |
| Monthly statistics | `DATE_TRUNC` | `DATE_FORMAT` / equivalent expression |
| JSON tier filter | `jsonb_extract_path_text` | `JSON_EXTRACT` / `JSON_UNQUOTE` |
| NULL / timezone handling | Verify semantics | Verify semantics |
| Pagination | Query plan and results | Query plan and results |
| Bulk DML + transaction | Commit / rollback | Commit / rollback |
| Security / tenant filter | Verify | Verify |

## 29. Test Fixtures Need Discriminating Cases

Suppose you need to test this named native query:

~~~sql
SELECT o.*
FROM purchase_orders o
WHERE o.customer_id = ?1
  AND o.status = ?2
ORDER BY o.created_at DESC, o.id DESC;
~~~

Seed data:

| Order | Customer ID | Status | createdAt | Expected for customer=42, CONFIRMED |
| --- | ---: | --- | --- | --- |
| A | 42 | CONFIRMED | 2026-10-01 09:00 | Included |
| B | 42 | DRAFT | 2026-10-02 09:00 | Excluded |
| C | 43 | CONFIRMED | 2026-10-03 09:00 | Excluded |
| D | 42 | CONFIRMED | 2026-10-04 09:00 | Included |
| E | 42 | CONFIRMED | 2026-10-04 09:00 | Included |

Expected order under `created_at DESC, id DESC`: D and E appear before A, with relative order between D and E determined by their actual IDs.

Test cases should verify:

- `customer_id` filter works.
- `status` filter works.
- Two orders with identical timestamps are ordered deterministically by ID.
- Native enum binds cleanly to the database column type.
- Result mapping returns the expected entity type.
- Pagination does not unexpectedly drop or reorder rows.

If fixtures contain only matching rows, tests cannot catch a broken or missing `WHERE` predicate.

## 30. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `createNamedQuery(...)` cannot find name | Query unregistered or misspelled | Check metadata, persistence unit, annotations/XML |
| Duplicate query name error | Collision between named JPQL/native or multiple entities | Enforce unique naming conventions |
| "relation/table does not exist" | Wrong table or schema name in native SQL | Match migrations and schema/search path |
| "column does not exist" | Column renamed without updating SQL/aliases | Update query and result mapping |
| `resultClass` reports missing column | SQL SELECT omits mapped columns | Select all required entity columns |
| `@ConstructorResult` fails to invoke DTO constructor | Wrong alias, parameter order, or type | Align SQL aliases with constructor |
| `ClassCastException` on COUNT | Native scalar does not return expected `Long` | Use `Number` or explicit result mapping |
| Native enum parameter fails to match | Bound Java enum when DB expects `VARCHAR` | Bind matching value, e.g., `status.name()` |
| Runs on PostgreSQL, fails on MySQL | Vendor `DATE_TRUNC`/`JSONB`/operators | Separate dialect adapters or use portable queries |
| SQL with `::` triggers parameter parser error | Provider native parser misinterprets `:` | Use `CAST` or provider-safe syntax |
| Native UPDATE invisible on managed entity | Stale persistence context after bulk DML | Flush/refresh/clear per appropriate strategy |
| `@Version` not incremented | Native DML does not manage versions | Add explicit version predicate and increment |
| Multi-row delete skips ORM cascades | Bulk SQL bypasses entity lifecycle | Respect FKs/cascades and business rules |
| Missing rows after JOIN | INNER JOIN filters out null associations | Review JOIN/ON/WHERE clauses |
| Duplicate results returned | To-many JOIN multiplies rows | Use `DISTINCT`/`EXISTS` or a proper DTO |
| N+1 queries after native SELECT | LAZY associations remain unfetched | Use DTO projection or suitable fetch plan |
| Pagination differs across DBs | SQL dialect and provider support differences | Test offset/limit on the target DB |
| Fast on H2, slow in production | Data distribution, indexes, optimizer differ | Run `EXPLAIN` and load test on target DB |
| No error at startup | Native SQL not parsed by DB until executed | Cover with integration tests executing the query |
| Column name input causes injection | Concatenating raw client identifiers | Enforce whitelists and controlled queries |
| Sensitive data leaked in SQL bind logs | `TRACE` parameter logging left on in production | Disable/redact and restrict log access |

## 31. Exercises with Solutions

### Exercise 1. Distinguish `@NamedQuery` and `@NamedNativeQuery`

Given:

~~~java
@NamedQuery(
    name = "Order.jpql",
    query = "SELECT o FROM PurchaseOrder o"
)
~~~

and:

~~~java
@NamedNativeQuery(
    name = "Order.native",
    query = "SELECT * FROM purchase_orders",
    resultClass = PurchaseOrder.class
)
~~~

**Answer:** The first uses JPQL referencing entity names, while the second uses native SQL referencing physical tables. Both can be invoked with `createNamedQuery(name)` once registered in the persistence unit.

### Exercise 2. Why Is `resultClass` or `resultSetMapping` Needed?

SQL:

~~~sql
SELECT *
FROM purchase_orders
WHERE id = ?1;
~~~

**Answer:** To receive managed `PurchaseOrder` entities, you must declare an appropriate result mapping such as `resultClass = PurchaseOrder.class`. Without mapping metadata, native results typically return scalars or `Object[]` depending on column count, rather than automatically producing entities.

### Exercise 3. How Should a Native `COUNT` Be Cast?

~~~java
Object value = query.getSingleResult();
~~~

**Answer:** When no explicit fixed-type scalar mapping is declared, casting to `Number` and calling `longValue()` is safer than assuming the result is always `Long`.

### Exercise 4. Why Can a Named Native Query Break When a Column Is Renamed?

**Answer:** Native SQL embeds physical column names directly, which the JPA provider does not remap automatically from Java property names. Schema migrations and named native SQL must be updated together.

### Exercise 5. Do Native Queries Automatically Port `DATE_TRUNC` to `DATE_FORMAT`?

**Answer:** No. `DATE_TRUNC` and `DATE_FORMAT` are database-specific functions that can also return different types. Separate database-specific SQL or a portable alternative is required.

### Exercise 6. Aliases in DTO Mapping

Mapping requires:

~~~java
@ColumnResult(name = "customer_email")
~~~

SQL returns:

~~~sql
SELECT c.email AS email_address ...
~~~

**Answer:** The alias does not match the mapping. Change the SQL alias to `AS customer_email` or update `@ColumnResult` to match.

### Exercise 7. Native SELECT Joins `customer`, Yet Why Does It Still Lazy-Load?

**Answer:** The JOIN may only be used for filtering; if the SELECT list only includes order columns, JPA does not materialize `customer`. To display customer data without extra queries, use a DTO projection or an appropriate fetch mapping.

### Exercise 8. Can `@NamedNativeQuery` Perform an `UPDATE`?

**Answer:** Yes, if the SQL is a valid `UPDATE`/`DELETE` and is executed via `executeUpdate()` inside a transaction. However, it runs as bulk DML rather than per-entity state mutation with callbacks.

### Exercise 9. Why Was `@Version` Not Updated?

**Answer:** Native UPDATE statements do not automatically add version predicates or increment `@Version` columns like ORM dirty checking. Version logic must be written explicitly when needed.

### Exercise 10. Query Runs, Yet Entity Status in Memory Remains Stale

**Answer:** The persistence context can become stale after native DML. Use `refresh` or `clear` appropriately after handling pending changes, and account for any shared cache.

### Exercise 11. Should `resultClass = PurchaseOrder` Be Used for `SELECT id, order_code`?

**Answer:** No. The result lacks required mapped columns to materialize the entity cleanly. Use a DTO/scalar projection or select all columns mapped by the entity.

### Exercise 12. Why Not Bind SQL Function Names via Parameters?

~~~sql
SELECT ?1(created_at) FROM purchase_orders
~~~

**Answer:** Parameter markers represent data values, not SQL identifiers or function syntax. Select predefined SQL via a whitelist or repository adapter.

### Exercise 13. Query Collides in Name with `@NamedQuery`

**Answer:** Do not share names between queries within the same persistence unit. Use clear namespacing such as `PurchaseOrder.findByStatus` and `PurchaseOrder.findByStatusNative`.

### Exercise 14. Supporting Both PostgreSQL and MySQL

**Answer:** Separate query/database adapters, or use profile-specific XML metadata ensuring only one query variant is registered per environment. Keep the domain DTO contract shared while isolating SQL and conversion logic.

### Exercise 15. Does `@NamedNativeQueries` Automatically Execute Every Query?

**Answer:** No. The annotations register metadata. SQL executes only when the application obtains a query object and calls `getResultList()` or `executeUpdate()`.

### Exercise 16. Why Might `LIMIT 20` Yield Fewer or Different Entities Than 20?

**Answer:** Fewer than 20 rows may match, a multi-table JOIN may repeat rows for the same entity, or provider pagination behavior may apply differently. Inspect the SQL, `ResultSet`, and entity mapping.

### Exercise 17. Can H2 Be Used to Verify PostgreSQL `JSONB`?

**Answer:** H2 works for basic tests, yet it cannot verify PostgreSQL `JSONB`, vendor functions/operators, or PostgreSQL driver mappings. Integration tests against real PostgreSQL are needed.

### Exercise 18. Are Named Native Queries Completely Immune to SQL Injection?

**Answer:** No. Applications must still bind values properly, never concatenate client-supplied identifiers, enforce access authorization, and restrict structural SQL variations.

### Exercise 19. `COUNT` Is Correct, Yet Reports Have Wrong Timezone Buckets

**Answer:** SQL grouping by month or day depends on the database/session timezone or timestamp column type. Repositories must define business timezone rules and normalize conversions consistently.

### Exercise 20. Are Native Queries Always Faster Than JPQL?

**Answer:** No. Final SQL structure and the database query plan determine performance. Native SQL unlocks database-specific features, while increasing your responsibility for indexes and portability.

## 32. Checklist Before Adding a New Named Native Query

Before adopting a shared native query, ask:

1. **Is native SQL genuinely necessary**, or are JPQL/Criteria sufficient?
2. **Is the query stable enough to reuse?** If so, a named native query may fit.
3. **Is the query name unique in the persistence unit**, avoiding named JPQL collisions?
4. **Which DB engine/version does the SQL target?** Does it rely on vendor functions/operators/CTEs?
5. **Do table, column, and alias names match schema migrations?**
6. **Is the output an entity, scalar, DTO, or multiple entities?** Is the mapping explicit?
7. **Are enough columns selected to materialize entities**, including keys, FKs, discriminators, and secondary tables?
8. **Are JDBC and Java types compatible** across numerics, timestamps, JSON, UUIDs, and enums?
9. **Are all parameters bound safely**, with zero raw client input inside SQL structure?
10. **For DML, how are transactions, versioning, and stale persistence contexts handled?**
11. **Could to-many JOINs multiply rows?**
12. **Does pagination work cleanly for the dialect with deterministic ordering?**
13. **Have you checked for N+1 or secondary SELECTs?**
14. **Have indexes and `EXPLAIN` plans been reviewed for important or high-volume queries?**
15. **Are authorization and tenant filters enforced consistently?**
16. **If supporting multiple databases, where does the alternative adapter live?**
17. **Do integration tests exercise the query against a real target database?**
18. **Can schema migrations evolve without immediately breaking older deployed code?**

## 33. Summary

Overall, the execution flow of a named native query is:

~~~text
@NamedNativeQuery / orm.xml
          |
          | Registered in persistence unit
          v
EntityManager.createNamedQuery(name)
          |
          | setParameter(), setFirstResult(), setMaxResults()...
          v
JPA provider + JDBC
          |
          | Executes native SQL on target database
          v
ResultSet
          |
          +---- resultClass -> managed entity when mapping matches
          |
          +---- @SqlResultSetMapping -> DTO / entity / scalar mapping
          |
          +---- scalar / Object[] -> controlled conversion
          |
          v
Repository / service contract
~~~

Principles to remember:

- **`@NamedNativeQuery` names and reuses native SQL**, whereas `@NamedQuery` uses JPQL.
- **Query names are scoped to the persistence unit** and must avoid duplicates.
- **Native SQL references physical tables and columns**, creating schema and dialect dependencies.
- **`resultClass` and `@SqlResultSetMapping`** govern how `ResultSet` rows map; entities require full columns, while DTOs require matching aliases, constructor order, and types.
- **Safe parameter binding** is mandatory; never let user input arbitrarily substitute table, column, or function names.
- **Native DML does not automatically preserve dirty checking, cascades, callbacks, or optimistic locking** like managed entity updates.
- **Portability must be designed explicitly** via database adapters or per-environment metadata rather than relying on the JPA provider.
- **Performance must be verified using SQL logs and `EXPLAIN`**, not assumed simply because SQL is native.
- **Integration tests against target databases** catch parser quirks, alias mismatches, result type issues, schema drift, timezone bugs, and dialect incompatibilities early.

**The value of named native queries lies not in eliminating database coupling, but in isolating that dependency in an explicit, controlled location with a stable result contract that can be tested as the system evolves.**
