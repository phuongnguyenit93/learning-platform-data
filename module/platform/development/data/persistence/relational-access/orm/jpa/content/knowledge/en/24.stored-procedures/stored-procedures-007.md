# Mapping Procedure Results to Entities or Independent Data in JPA

In **Jakarta Persistence (JPA)**, an application can query the database using JPQL, the Criteria API, native SQL, or by calling a **stored procedure**. When calling a procedure, registering parameters is only half the job; the other half is **choosing how to map the returned results**.

Two result categories must be distinguished:

- **Entity**: a result row representing a declared `@Entity` with an `@Id` identifier, managed by JPA in the persistence context when materialized with an appropriate mapping.
- **Independent data**: scalar values, multi-column `Object[]`, DTOs, or Java records. These suit reports, list screens, aggregations, and API responses; they **do not participate in dirty checking like entities**.

Diagram:

~~~text
                        STORED PROCEDURE
                               |
                   IN / OUT / result sets
                               |
                               v
                       StoredProcedureQuery
                               |
                   +-----------+-----------+
                   |                       |
                   v                       v
             Entity result           Independent result
             PurchaseOrder           OrderOverview / OrderStats
             - has @Id               - DTO, record, scalar
             - managed state         - unmanaged
             - JPA lifecycle         - no dirty checking
             - may be LAZY           - needed data already fetched
~~~

This lesson belongs to the **Stored Procedures** chapter of the **Data Persistence Relational Access ORM JPA** topic. The examples use Java 17+, the `jakarta.persistence` namespace, and stored procedures in **MySQL** syntax to give a concrete learning context. For PostgreSQL, Oracle, or SQL Server, adapt the SQL, how result sets/cursors are returned, and driver/provider capabilities.

**Design principle:** use entity mapping when the result genuinely represents a **complete entity with a valid identity**. If the procedure returns a projection, aggregated figures, or data serving a read-only use case, choose a DTO/scalar.

---

## 1. Forms of stored procedure results

A procedure can:

1. Accept `IN` parameters.
2. Return `OUT` or `INOUT` parameters.
3. Emit one or more **result sets** via SELECT depending on database capabilities.
4. Return a **`REF_CURSOR`** via an OUT parameter on supporting DBMSs.
5. Execute DML and report **update counts**.
6. Combine multiple result kinds in an order dependent on the database/JDBC.

Three different contract examples:

~~~text
sp_find_orders(p_customer_id)
    IN:  customer id
    OUT: one result set of multiple order rows

sp_customer_totals(p_customer_id, p_count, p_total)
    IN:  customer id
    OUT: order count, total amount
    ResultSet: not required

sp_customer_dashboard(p_customer_id)
    IN:  customer id
    ResultSet 1: customer info
    ResultSet 2: order statistics
~~~

This is where a **result-set column** differs from an **output parameter**: a `total_count` column in a `SELECT` does not automatically become an `OUT p_total_count` parameter.

| Result | Common API / reading approach |
| --- | --- |
| One result set | `getResultList()` |
| One value from a result set | `getSingleResult()` if contract fits |
| OUT/INOUT | `getOutputParameterValue(...)` |
| `REF_CURSOR` | `ParameterMode.REF_CURSOR` and provider/DB mechanism |
| Multiple result sets/update counts | `execute()`, `hasMoreResults()`, `getResultList()`, `getUpdateCount()` |
| Entity from result set | `resultClasses` or `@EntityResult` |
| DTO from result set | `@ConstructorResult` or conversion in repository |

## 2. Standard API: StoredProcedureQuery

JPA provides:

~~~java
import jakarta.persistence.StoredProcedureQuery;
import jakarta.persistence.ParameterMode;
~~~

Create a query by procedure name:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_orders_for_customer");
~~~

Supply an entity result class:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "sp_orders_for_customer",
        PurchaseOrder.class
    );
~~~

Use a registered mapping:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "sp_order_overview",
        "OrderOverviewMapping"
    );
~~~

Or use pre-declared metadata:

~~~java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery(
        "PurchaseOrder.byCustomerProc"
    );
~~~

`StoredProcedureQuery` inherits `Query` capabilities and adds procedure parameter registration/retrieval:

| Method | Purpose |
| --- | --- |
| `registerStoredProcedureParameter` | Register position/name, type, mode |
| `setParameter` | Bind inputs |
| `execute` | Start execution and determine whether the first result is a result set |
| `getResultList` | Fetch current result set |
| `getSingleResult` | Fetch a single result when the query returns exactly one |
| `hasMoreResults` | Advance to the next result |
| `getUpdateCount` | Read current update count |
| `getOutputParameterValue` | Read `OUT`/`INOUT` values |

**`execute()` is not `commit`.** It invokes the procedure and produces results inside the current transaction/connection according to database rules.

### 2.1. Four ParameterModes

~~~java
ParameterMode.IN
ParameterMode.OUT
ParameterMode.INOUT
ParameterMode.REF_CURSOR
~~~

Positional registration example:

~~~java
sp.registerStoredProcedureParameter(
    1,
    Long.class,
    ParameterMode.IN
);
sp.setParameter(1, 42L);
~~~

Parameter positions start at **1** in the JPA API and must match the actual procedure signature.

Do not register all parameters as `IN` if the procedure uses `OUT`/`INOUT`. When a parameter must map to a specialized JDBC type, verify with the driver and provider.

## 3. Example data model

`Customer` entity:

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", nullable = false, unique = true)
    private String email;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
~~~

Enum:

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
~~~

`PurchaseOrder` entity:

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "purchase_orders")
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
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", precision = 15, scale = 2, nullable = false)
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

    public Customer getCustomer() {
        return customer;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void changeStatus(OrderStatus next) {
        this.status = next;
    }
}
~~~

Corresponding MySQL schema:

~~~sql
CREATE TABLE customers (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(180) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_code VARCHAR(255) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    created_at DATETIME NOT NULL,
    CONSTRAINT fk_po_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

These SQL statements only illustrate one concrete schema. In a real project, migrations define the schema; procedure mappings must match the actual running database.

---

## 4. Approach 1: mapping a result set to an entity

If a procedure returns **all mapped columns of `PurchaseOrder`**, we can pass `resultClass = PurchaseOrder.class` when creating the query.

MySQL procedure:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_orders_for_customer(
    IN p_customer_id BIGINT
)
BEGIN
    SELECT
        o.id,
        o.order_code,
        o.customer_id,
        o.status,
        o.total_amount,
        o.created_at
    FROM purchase_orders o
    WHERE o.customer_id = p_customer_id
    ORDER BY o.created_at DESC, o.id DESC;
END//

DELIMITER ;
~~~

`DELIMITER` is a directive for certain MySQL command-line clients, not standard SQL to send verbatim through every JDBC/migration tool. When using Flyway or Liquibase, follow that tool's delimiter mechanism.

The procedure returns:

| ResultSet column | Entity property |
| --- | --- |
| `id` | `id`, primary key |
| `order_code` | `orderCode` |
| `customer_id` | `customer` via FK |
| `status` | `status`, STRING enum |
| `total_amount` | `totalAmount` |
| `created_at` | `createdAt` |

### 4.1. Java call

~~~java
public List<PurchaseOrder> findOrders(
        EntityManager em,
        long customerId) {

    StoredProcedureQuery sp =
        em.createStoredProcedureQuery(
            "sp_orders_for_customer",
            PurchaseOrder.class
        );

    sp.registerStoredProcedureParameter(
        1, Long.class, ParameterMode.IN
    );
    sp.setParameter(1, customerId);

    return sp.getResultList().stream()
        .map(PurchaseOrder.class::cast)
        .toList();
}
~~~

`StoredProcedureQuery` is not a generic `TypedQuery<PurchaseOrder>`, so casting at the repository boundary is common. However, **casting does not create a mapping**: the result class/entity mapping must be declared properly upfront.

### 4.2. Why does an entity result need all columns?

If the procedure only returns:

~~~sql
SELECT id, order_code, total_amount
FROM purchase_orders;
~~~

it lacks `customer_id`, `status`, and `created_at` from the sample entity. Do not try to treat this result set as a complete `PurchaseOrder`.

The provider may report missing columns, mapping errors, or non-portable behavior. If you only need three values, **DTO projection** fits better.

### 4.3. Do returned entities join the persistence context?

When a result class maps an entity properly, JPA manages the results by entity identity inside the corresponding persistence context.

~~~java
List<PurchaseOrder> orders = findOrders(em, 42L);

for (PurchaseOrder order : orders) {
    boolean managed = em.contains(order);
    System.out.println(managed);
}
~~~

While the entities belong to an open context, the result is normally `true`. That means:

- Entities have identity by `@Id`.
- JPA manages instances with the same identity per persistence-context rules.
- Managed entities can be dirty-checked within an appropriate transaction.
- The `customer` association may still be `LAZY`; calling its getter can trigger additional SQL.
- After closing the `EntityManager`, returned entities become detached.

**Do not call `em.persist(order)` just because the object came from a stored procedure.** It is already a mapped entity; `persist` is for new entities.

## 5. First-level cache and stale state after a procedure runs

Suppose `PurchaseOrder#101` was already loaded with:

~~~java
PurchaseOrder managed =
    em.find(PurchaseOrder.class, 101L);
~~~

Then another procedure updates the status in the database and returns row `#101`. The context may still hold the managed instance with the old status value.

Therefore:

- Entity identity in the context does not mean **every field has been reloaded with the latest values**.
- Native procedures do not run dirty checking/callbacks on managed entities by default.
- When you need the latest state, call `em.refresh(managed)` inside a valid context/transaction.
- `em.clear()` detaches the entire context and **does not flush automatically**, so it can discard unsynchronized changes.

Example:

~~~java
sp.execute();         // Procedure has updated the DB.
em.refresh(managed);  // Reload state if needed and allowed.
~~~

Do not use `refresh` carelessly when there are unflushed Java modifications you do not want to lose.

---

## 6. Approach 2: mapping to independent data

Independent data is a **value read from the database** that does not necessarily carry entity identity or lifecycle.

Common types:

| Result | Java representation |
| --- | --- |
| `COUNT(*)` | `Number` → `long` |
| `SUM(total_amount)` | `BigDecimal` or numeric type returned by driver |
| Two scalars in one row | `Object[]` |
| Report row with columns from multiple tables | DTO/record |
| Multi-row report | `List<DTO>` |
| OUT parameter | Java value/DTO assembled from OUT values |
| Specialized JSON/array column | JDBC type converted in adapter |

A DTO does not need `@Entity` or `@Id`. JPA will **not dirty-check** it when the application changes its values.

### 6.1. Record example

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

This record serves an order overview screen. It does not share the same responsibilities as the `PurchaseOrder` entity, even though both contain `orderId`.

### 6.2. Benefits of returning a DTO

- Fetches only the columns needed.
- Avoids building an unnecessary managed entity graph.
- Does not trigger lazy loading when a serializer reads properties.
- Provides a more stable API contract.
- Reduces exposure of internal entity fields.
- Fits aggregated data without an entity primary key.

In return, a DTO **cannot save itself** when `em.flush()` runs. If a user edits a DTO, the service must execute an explicit transactional update operation per business rules.

## 7. Scalar results from SELECT inside a procedure

Procedure counting orders:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_count_orders_by_status(
    IN p_status VARCHAR(20)
)
BEGIN
    SELECT COUNT(*) AS total_count
    FROM purchase_orders
    WHERE status = p_status;
END//

DELIMITER ;
~~~

Java:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "sp_count_orders_by_status"
    );

sp.registerStoredProcedureParameter(
    1, String.class, ParameterMode.IN
);

sp.setParameter(1, OrderStatus.CONFIRMED.name());

Object value = sp.getSingleResult();
long count = ((Number) value).longValue();
~~~

This is a **scalar result**, not an entity. `COUNT(*)` may be returned by JDBC/the provider as different `Number` types. Casting straight to `Long` in every environment is an unnecessary assumption.

### 7.1. Why not bind Java enums directly in every native procedure?

JPQL understands entity type mappings, whereas native procedure parameters may be handled differently by drivers. With a `status VARCHAR(20)` column and a procedure accepting `VARCHAR`, passing `OrderStatus.CONFIRMED.name()` makes the DB contract explicit.

If a routine accepts a vendor-specific enum type, the application needs matching binding/mapping; never assume every database uses strings.

## 8. Multiple scalars as `Object[]`

Procedure:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_order_stats(
    IN p_customer_id BIGINT
)
BEGIN
    SELECT
        COUNT(*) AS order_count,
        COALESCE(SUM(total_amount), 0) AS total_amount
    FROM purchase_orders
    WHERE customer_id = p_customer_id;
END//

DELIMITER ;
~~~

Java:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_order_stats");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, 42L);

Object[] row = (Object[]) sp.getSingleResult();

long count = ((Number) row[0]).longValue();
BigDecimal amount = (BigDecimal) row[1];
~~~

In the example DB schema, `SUM` of `DECIMAL` normally maps to `BigDecimal`. Still, verify on the real JDBC driver/provider because SQL expressions/casts or driver versions can affect the type.

Drawbacks of `Object[]`:

- Indices `row[0]` and `row[1]` have no names.
- Reordering the `SELECT` easily breaks Java code.
- Runtime types are not checked by the compiler.
- Mapping logic easily gets duplicated across callers.

Convert values into a DTO right inside the repository:

~~~java
public record OrderStats(
    long orderCount,
    BigDecimal totalAmount
) {
}
~~~

~~~java
OrderStats stats = new OrderStats(
    ((Number) row[0]).longValue(),
    (BigDecimal) row[1]
);
~~~

**Do not assume a procedure result set automatically returns `Tuple` just because the Criteria API has `Tuple`.** Check the declared shape/result mapping.

---

## 9. `@SqlResultSetMapping`: SQL result mapping mechanism

JPA provides `@SqlResultSetMapping` metadata to describe how to read a `ResultSet` row.

Three main mechanisms:

| Sub-annotation | Purpose |
| --- | --- |
| `@EntityResult` | Map a row to an entity |
| `@ConstructorResult` | Construct a DTO/class via constructor |
| `@ColumnResult` | Map a scalar value |

Example mapping two scalars:

~~~java
@SqlResultSetMapping(
    name = "OrderStatsScalars",
    columns = {
        @ColumnResult(
            name = "order_count",
            type = Long.class
        ),
        @ColumnResult(
            name = "total_amount",
            type = BigDecimal.class
        )
    }
)
~~~

The mapping must be registered in JPA metadata, typically on an entity or in `orm.xml`.

**`@ColumnResult.name` refers to the column label/alias in the SQL `ResultSet`**, not a procedure parameter name or a Java field name.

If SQL returns:

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM purchase_orders;
~~~

then `order_count` and `total_amount` are the column names required by the result mapping.

### 9.1. Using a result-set mapping when creating a procedure query

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "sp_order_stats",
        "OrderStatsScalars"
    );

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, customerId);

List<?> result = sp.getResultList();
~~~

A row with multiple scalars normally must be read as a composite structure such as `Object[]`. This metadata **does not mean** JPA constructs `OrderStats` automatically; to construct a DTO, use constructor mapping.

## 10. `@ConstructorResult`: creating DTOs from a result set

Procedure selecting columns from two tables:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_order_overview(
    IN p_customer_id BIGINT
)
BEGIN
    SELECT
        o.id AS order_id,
        o.order_code AS order_code,
        c.email AS customer_email,
        o.total_amount AS total_amount
    FROM purchase_orders o
    JOIN customers c
        ON c.id = o.customer_id
    WHERE o.customer_id = p_customer_id
    ORDER BY o.id DESC;
END//

DELIMITER ;
~~~

Declare the mapping (attached to a managed entity, e.g., `PurchaseOrder`):

~~~java
@SqlResultSetMapping(
    name = "OrderOverviewMapping",
    classes = @ConstructorResult(
        targetClass = OrderOverview.class,
        columns = {
            @ColumnResult(
                name = "order_id",
                type = Long.class
            ),
            @ColumnResult(
                name = "order_code",
                type = String.class
            ),
            @ColumnResult(
                name = "customer_email",
                type = String.class
            ),
            @ColumnResult(
                name = "total_amount",
                type = BigDecimal.class
            )
        }
    )
)
~~~

Record:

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

Invocation:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "sp_order_overview",
        "OrderOverviewMapping"
    );

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, customerId);

List<OrderOverview> overviews = sp.getResultList()
    .stream()
    .map(OrderOverview.class::cast)
    .toList();
~~~

Constructor mapping requires:

1. The `ResultSet` returns exact aliases.
2. `@ColumnResult` order matches constructor parameter order.
3. Java types are compatible with JDBC/provider values.
4. Nullability is acceptable to the constructor.
5. The DTO class/record has a constructor invocable by the provider.

### 10.1. Order matters more than Java field names

Suppose the constructor accepts:

~~~java
OrderOverview(
    Long orderId,
    String orderCode,
    String customerEmail,
    BigDecimal totalAmount
)
~~~

then mapping follows the order:

~~~text
order_id -> order_code -> customer_email -> total_amount
~~~

If `order_id` and `order_code` are swapped in metadata, the provider will not infer which constructor parameter "matches the field name" to fix the error.

### 10.2. `@ColumnResult.type` is not magic type conversion

Declaring `type = Long.class` indicates the expected result type. However, the driver can return an SQL type that cannot convert compatibly if the data or mapping is wrong.

For `TIMESTAMP`, `JSONB`, UUID/arrays/spatial types, confirm exact type mappings instead of arbitrarily coercing everything to `String`.

## 11. `@NamedStoredProcedureQuery`: declaring named procedures

For procedures used across multiple repositories/services, metadata can be registered once:

~~~java
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.byCustomerProc",
    procedureName = "sp_orders_for_customer",
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Long.class
        )
    },
    resultClasses = { PurchaseOrder.class }
)
~~~

The annotation is attached to a JPA-managed entity (or declared via XML metadata) to take effect in the persistence unit.

How to call it:

~~~java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery(
        "PurchaseOrder.byCustomerProc"
    );

sp.setParameter(1, customerId);

List<PurchaseOrder> orders = sp.getResultList()
    .stream()
    .map(PurchaseOrder.class::cast)
    .toList();
~~~

There are two distinct names here:

~~~text
JPA query name:         PurchaseOrder.byCustomerProc
Database procedure:     sp_orders_for_customer
~~~

The JPA name is used to look up metadata. The database name is the object the driver/provider actually invokes.

### 11.1. Important attributes

| Attribute | Meaning |
| --- | --- |
| `name` | Query name in the persistence unit |
| `procedureName` | Routine name in the database |
| `parameters` | Mode, type, and name/position of parameters |
| `resultClasses` | Classes for result sets |
| `resultSetMappings` | Names of registered mappings |
| `hints` | Query hints per provider capability |

### 11.2. Named procedure query mapping to a DTO

~~~java
@NamedStoredProcedureQuery(
    name = "PurchaseOrder.overviewProc",
    procedureName = "sp_order_overview",
    parameters = {
        @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Long.class
        )
    },
    resultSetMappings = { "OrderOverviewMapping" }
)
~~~

Reading:

~~~java
List<OrderOverview> overviews =
    em.createNamedStoredProcedureQuery(
            "PurchaseOrder.overviewProc"
        )
        .setParameter(1, customerId)
        .getResultList()
        .stream()
        .map(OrderOverview.class::cast)
        .toList();
~~~

Choose **`resultClasses`** when the result set matches a properly mapped entity. Choose **`resultSetMappings`** when mapping via `@EntityResult`, `@ConstructorResult`, or `@ColumnResult`.

Do not declare two conflicting mapping strategies for the same result set.

### 11.3. Declaring multiple procedures

~~~java
@NamedStoredProcedureQueries({
    @NamedStoredProcedureQuery(
        name = "PurchaseOrder.byCustomerProc",
        procedureName = "sp_orders_for_customer",
        parameters = @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Long.class
        ),
        resultClasses = PurchaseOrder.class
    ),
    @NamedStoredProcedureQuery(
        name = "PurchaseOrder.overviewProc",
        procedureName = "sp_order_overview",
        parameters = @StoredProcedureParameter(
            mode = ParameterMode.IN,
            type = Long.class
        ),
        resultSetMappings = "OrderOverviewMapping"
    )
})
~~~

This is an example of additional annotations on `PurchaseOrder`, not declaring a second class.

Named stored procedure query names are registered at persistence-unit scope, so avoid collisions and follow clear conventions. Do not assume JPA automatically prepends the class name as a prefix.

---

## 12. `@EntityResult` and `@FieldResult` for custom aliases

If a procedure returns SQL with aliases different from the mapped column names:

~~~sql
SELECT
    o.id AS order_pk,
    o.order_code AS order_label,
    o.customer_id AS customer_fk,
    o.status AS order_status,
    o.total_amount AS amount_value,
    o.created_at AS created_value
FROM purchase_orders o;
~~~

you can declare an explicit mapping:

~~~java
@SqlResultSetMapping(
    name = "OrderEntityAliased",
    entities = @EntityResult(
        entityClass = PurchaseOrder.class,
        fields = {
            @FieldResult(
                name = "id",
                column = "order_pk"
            ),
            @FieldResult(
                name = "orderCode",
                column = "order_label"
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
                column = "amount_value"
            ),
            @FieldResult(
                name = "createdAt",
                column = "created_value"
            )
        }
    )
)
~~~

Where:

- `FieldResult.name` is the JPA property name.
- `FieldResult.column` is the column alias from SQL.
- `EntityResult.entityClass` identifies the entity type.
- `@Id` must be mapped sufficiently to establish identity.

With `@ManyToOne`, composite keys, inheritance, or secondary tables, field mapping rules can be more complex. Verify against provider/specification rules for your specific model.

**`@EntityResult` is not a workaround to turn a result set missing required columns into a valid entity.** When only a few fields are needed, use a DTO.

## 13. Multiple entities or entities with scalars

A procedure might return rows containing both order/customer data and a count. `@SqlResultSetMapping` supports describing a combination of entity results and scalar columns in one mapping.

Conceptual SQL:

~~~sql
SELECT
    o.id AS order_id,
    o.order_code,
    o.customer_id,
    o.status,
    o.total_amount,
    o.created_at,
    c.id AS customer_pk,
    c.email AS customer_email,
    COUNT(*) OVER (
        PARTITION BY o.customer_id
    ) AS customer_order_count
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
~~~

However, combined results can yield `Object[]` and require mapping many aliases. For reporting screens, a DTO containing a well-defined set of values is usually easier to maintain:

~~~java
public record OrderCustomerSummary(
    Long orderId,
    String orderCode,
    String customerEmail,
    long customerOrderCount
) {
}
~~~

If a stored procedure performs a to-many JOIN, a root entity can repeat across multiple SQL rows. Do not assume the resulting entity list is unique simply because `@Id` is unique in the database; check SQL cardinality and business requirements.

---

## 14. OUT parameters vs result-set columns

A procedure that returns no `SELECT` and instead computes totals via OUT:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_customer_totals(
    IN p_customer_id BIGINT,
    OUT p_order_count BIGINT,
    OUT p_total_amount DECIMAL(15, 2)
)
BEGIN
    SELECT
        COUNT(*),
        COALESCE(SUM(total_amount), 0)
    INTO p_order_count, p_total_amount
    FROM purchase_orders
    WHERE customer_id = p_customer_id;
END//

DELIMITER ;
~~~

Java:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_customer_totals");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    2, Long.class, ParameterMode.OUT
);
sp.registerStoredProcedureParameter(
    3, BigDecimal.class, ParameterMode.OUT
);

sp.setParameter(1, customerId);
sp.execute();

Number countValue =
    (Number) sp.getOutputParameterValue(2);

BigDecimal totalValue =
    (BigDecimal) sp.getOutputParameterValue(3);

OrderStats stats = new OrderStats(
    countValue.longValue(),
    totalValue
);
~~~

**OUT parameters do not use `@SqlResultSetMapping`** if the procedure has no corresponding `ResultSet`. Register the right mode/type and call `getOutputParameterValue`.

If a procedure has both result sets and OUT parameters, some providers/drivers require processing result sets/update counts in order before retrieving OUT. Do not assert every output combination can be read in any arbitrary order.

### 14.1. Parameter names and parameter positions

A JPA provider/driver may support registration by name:

~~~java
sp.registerStoredProcedureParameter(
    "p_customer_id",
    Long.class,
    ParameterMode.IN
);
~~~

However, **not every database/JDBC driver supports named parameters identically**. Positional registration against a clear signature usually keeps examples less dependent.

### 14.2. INOUT

A procedure can accept a value and return an adjusted value:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_clamp_limit(
    INOUT p_limit_value INT
)
BEGIN
    SET p_limit_value =
        LEAST(GREATEST(p_limit_value, 1), 500);
END//

DELIMITER ;
~~~

Java:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_clamp_limit");

sp.registerStoredProcedureParameter(
    1, Integer.class, ParameterMode.INOUT
);
sp.setParameter(1, 1000);

sp.execute();

int adjusted =
    ((Number) sp.getOutputParameterValue(1)).intValue();
~~~

`adjusted`, per the procedure logic, is `500`. This is **independent data**, with no JPA identity.

## 15. `REF_CURSOR` on supporting databases

Some databases use an output cursor to return a row set. Illustrative Oracle PL/SQL example:

~~~sql
CREATE OR REPLACE PROCEDURE sp_orders_cursor (
    p_customer_id IN NUMBER,
    p_rows OUT SYS_REFCURSOR
) AS
BEGIN
    OPEN p_rows FOR
        SELECT
            id, order_code, customer_id,
            status, total_amount, created_at
        FROM purchase_orders
        WHERE customer_id = p_customer_id
        ORDER BY created_at DESC, id DESC;
END;
/
~~~

JPA provides `ParameterMode.REF_CURSOR`:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery(
        "sp_orders_cursor",
        PurchaseOrder.class
    );

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.registerStoredProcedureParameter(
    2, void.class, ParameterMode.REF_CURSOR
);

sp.setParameter(1, customerId);

List<?> rows = sp.getResultList();
~~~

**This is a directional illustration, not a promise that it runs verbatim on every JPA provider/Oracle driver.** Using `void.class` and how cursors are retrieved can vary by implementation.

What must be verified:

- Does the provider support `REF_CURSOR`?
- Does the driver accept the exact mode/SQL type?
- Does the procedure return the matching cursor/result mapping?
- How long must the transaction/connection stay alive for the cursor?
- Are there multiple `REF_CURSOR`s? What is the reading order?
- When mapping to an entity, are all required columns and FKs present?

### 15.1. PostgreSQL distinguishes functions and procedures

PostgreSQL distinguishes `CREATE FUNCTION` and `CREATE PROCEDURE`. Ways of returning sets of rows, `refcursor`, or calling via `SELECT`/`CALL` differ from Oracle/MySQL.

If a PostgreSQL function returns a table with `RETURNS TABLE`, a native query:

~~~sql
SELECT * FROM fn_orders_for_customer(?1);
~~~

may be easier to control than a `StoredProcedureQuery` call in some environments.

Never mechanically translate MySQL `CALL sp...` syntax to PostgreSQL without confirming whether the routine is actually a function or a procedure.

### 15.2. Never return a raw cursor out of a repository

A cursor's lifetime is tied to the database connection/transaction. Do not hold it in a controller after the persistence context and connection have closed.

Read results into entities/DTOs within valid resource boundaries, or design a streaming API with explicit connection and transaction management.

---

## 16. A procedure returning multiple result sets

MySQL example:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_customer_dashboard(
    IN p_customer_id BIGINT
)
BEGIN
    SELECT c.id, c.email
    FROM customers c
    WHERE c.id = p_customer_id;

    SELECT
        COUNT(*) AS order_count,
        COALESCE(SUM(o.total_amount), 0) AS total_amount
    FROM purchase_orders o
    WHERE o.customer_id = p_customer_id;
END//

DELIMITER ;
~~~

The first result set has shape:

~~~text
id | email
42 | a@example.com
~~~

The second result set:

~~~text
order_count | total_amount
3           | 950.00
~~~

The two result sets **cannot both map to `Customer` via a single `resultClass`**.

### 16.1. Iterating results in order

Illustrative JPA flow:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_customer_dashboard");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, customerId);

boolean resultSet = sp.execute();

while (true) {
    if (resultSet) {
        List<?> rows = sp.getResultList();
        // Handle current result set per contract order.
    } else {
        int updateCount = sp.getUpdateCount();

        if (updateCount == -1) {
            break;
        }

        // Handle current update count if any.
    }

    resultSet = sp.hasMoreResults();
}
~~~

Points to remember:

- `execute()` returns `true` if the **first result** is a result set.
- `hasMoreResults()` moves to the next result; `false` can mean an update count or end of results.
- `getUpdateCount() == -1` means there is no current update count.
- Multiple result sets may require multiple result mappings in result order.
- The sequence of result sets/update counts can vary by driver or routine.

This snippet illustrates the traversal mechanism; in real code, implement handling branches for each result shape and test against the target DB.

### 16.2. DTO combining multiple results

A repository can return:

~~~java
public record CustomerDashboard(
    Long customerId,
    String email,
    long orderCount,
    BigDecimal totalAmount
) {
}
~~~

The service does not need to know the database returned two result sets. That is the strength of **mapping independent data at the repository layer**.

### 16.3. Interleaved update counts

Especially in SQL Server, a procedure can emit update count information between result sets depending on T-SQL/driver settings such as `SET NOCOUNT ON`.

Do not write:

~~~java
sp.execute();
List<?> result = sp.getResultList();
~~~

assuming the first result is always the desired result set if the procedure contract is not controlled.

## 17. NULL data and Java types

In SQL:

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM purchase_orders
WHERE customer_id = ?;
~~~

when no rows match, `COUNT(*)` returns `0` whereas `SUM(...)` normally returns `NULL`.

If the DTO:

~~~java
public record OrderStats(
    long orderCount,
    BigDecimal totalAmount
) {
}
~~~

expects `totalAmount` to be non-null, decide explicitly:

~~~sql
COALESCE(SUM(total_amount), 0) AS total_amount
~~~

or allow null in the DTO and handle it in the application.

### 17.1. Primitives cannot hold NULL

`long` cannot hold SQL NULL directly. If a column can be null, use `Long` or define an explicit default.

### 17.2. Numeric conversion

`COUNT` may return `Long` or another `Number` type. `SUM(DECIMAL)` usually maps to `BigDecimal`, though actual behavior depends on database/driver/SQL `CAST`.

Do not hard-code a cast based on one example running on another machine and assume it is a portable contract.

### 17.3. Dates, times, and timezones

A procedure can return `DATE`, `DATETIME`, `TIMESTAMP`, or date/time function results. Converting to `LocalDateTime`, `Instant`, or `OffsetDateTime` requires checking:

- The timezone of the source data.
- Whether the column type stores timezone information.
- Session timezone rules.
- The driver's JDBC type.
- How the repository represents business dates/times.

MySQL `DATE_FORMAT` returning a string may not match PostgreSQL `date_trunc` returning a timestamp. If a portable DTO is needed, normalize to a type like `YearMonth` in the adapter.

---

## 18. Procedures with DML: no automatic sync of managed entities

Suppose a procedure:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_confirm_order(
    IN p_order_id BIGINT
)
BEGIN
    UPDATE purchase_orders
    SET status = 'CONFIRMED'
    WHERE id = p_order_id
      AND status = 'DRAFT';
END//

DELIMITER ;
~~~

Earlier JPA loaded:

~~~java
PurchaseOrder managed =
    em.find(PurchaseOrder.class, orderId);
~~~

Then:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("sp_confirm_order");

sp.registerStoredProcedureParameter(
    1, Long.class, ParameterMode.IN
);
sp.setParameter(1, orderId);
sp.execute();
~~~

**The DB may have changed `status`, yet `managed.getStatus()` still holds the old value.** The procedure executes SQL outside managed entity dirty checking.

Therefore:

- Do not assume `@PreUpdate` is called.
- Do not assume `@Version` is incremented/checked.
- Do not assume `cascade`/`orphanRemoval` runs as with `em.remove`/entity mutation.
- First-level and second-level caches may need invalidation/refreshing.
- Entity results with the same ID may collide with stale managed instances.

### 18.1. Flush before, refresh/clear after

When business logic needs pending entity changes written before the procedure reads the DB:

~~~java
em.flush();
sp.execute();
em.refresh(managed);
~~~

`flush` does not commit; `refresh` reloads state. For procedures modifying many rows, `clear()` or a fresh context may be needed depending on the use case, though **`clear` does not flush automatically** and can discard pending changes.

### 18.2. Optimistic locking

Suppose the entity uses `@Version`. A direct procedure UPDATE:

~~~sql
UPDATE purchase_orders
SET status = 'CONFIRMED'
WHERE id = p_order_id;
~~~

does not automatically ensure `version` increments. If optimistic concurrency is required, the procedure must check/increment `version` by explicit design:

~~~sql
UPDATE purchase_orders
SET
    status = 'CONFIRMED',
    version = version + 1
WHERE id = p_order_id
  AND version = p_expected_version;
~~~

A result of 0 affected rows may mean a version conflict or missing row; the service must handle it per business rules.

## 19. Transactions: execute is not commit

Resource-local transaction:

~~~java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    StoredProcedureQuery sp =
        em.createStoredProcedureQuery("sp_confirm_order");

    sp.registerStoredProcedureParameter(
        1, Long.class, ParameterMode.IN
    );
    sp.setParameter(1, orderId);
    sp.execute();

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

With Spring:

~~~java
@Service
public class OrderProcedureService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void confirm(Long orderId) {
        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("sp_confirm_order");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN
        );
        sp.setParameter(1, orderId);
        sp.execute();

        // Spring transaction manager handles commit/rollback.
    }
}
~~~

### 19.1. Do not assume every procedure rolls back completely

Some procedures run DDL that triggers an implicit commit (depending on DB), manage transactions themselves per database rules, or cause external side effects outside the transaction.

Read the contract and procedure body before promising that `@Transactional` rolls back every change it makes.

With normal transactions and DML inside the transaction, rollback cancels uncommitted SQL changes. However, emails/HTTP calls/files written by a routine or application outside the transaction are not undone automatically.

## 20. Using named stored procedures in repositories

A good repository hides specific APIs from the service layer:

~~~java
public interface OrderReportRepository {

    List<OrderOverview> findOverviews(Long customerId);

    OrderStats getStats(Long customerId);
}
~~~

An implementation:

~~~java
public final class MySqlOrderReportRepository
        implements OrderReportRepository {

    private final EntityManager em;

    public MySqlOrderReportRepository(EntityManager em) {
        this.em = em;
    }

    @Override
    public List<OrderOverview> findOverviews(
            Long customerId) {

        StoredProcedureQuery sp =
            em.createNamedStoredProcedureQuery(
                "PurchaseOrder.overviewProc"
            );

        sp.setParameter(1, customerId);

        return sp.getResultList()
            .stream()
            .map(OrderOverview.class::cast)
            .toList();
    }

    @Override
    public OrderStats getStats(Long customerId) {

        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("sp_order_stats");

        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN
        );
        sp.setParameter(1, customerId);

        Object[] row = (Object[]) sp.getSingleResult();

        return new OrderStats(
            ((Number) row[0]).longValue(),
            (BigDecimal) row[1]
        );
    }
}
~~~

The `EntityManager` must be supplied per application/container scope; **never share one application-managed `EntityManager` concurrently across multiple threads**.

### 20.1. Why should repositories return DTOs instead of StoredProcedureQuery?

The service layer should not need to know:

- Which procedure returns OUT vs which returns a cursor.
- What the result column aliases are.
- Whether JDBC returns `BigInteger` or `Long` for `COUNT`.
- How many result sets a routine emits.
- What syntax Oracle/PostgreSQL/MySQL requires.

The repository translates technical outputs into a **stable business contract**.

---

## 21. Portability across DBMSs

`StoredProcedureQuery` is a standard JPA API, yet procedures themselves remain database-dependent.

| Aspect | MySQL | PostgreSQL | Oracle | SQL Server |
| --- | --- | --- | --- | --- |
| Routine declaration | `CREATE PROCEDURE` | Functions and procedures separated | PL/SQL procedure/package | T-SQL procedure |
| Returning row sets | `SELECT` inside procedure | Set-returning functions, cursors, or other mechanisms | `REF_CURSOR` common | Result sets from procedure |
| OUT parameters | Yes | Yes | Yes | Yes |
| Cursor | Differs from Oracle | Transaction-scoped `refcursor` | `SYS_REFCURSOR` | Differs |
| JSON result type | JSON functions | JSON/JSONB | Version-dependent | JSON via types/functions |
| Time functions | `DATE_FORMAT` | `date_trunc` | Oracle functions | T-SQL functions |
| Transaction behavior | MySQL rules | PostgreSQL rules | Oracle rules | SQL Server rules |

Do not take MySQL SQL:

~~~sql
BEGIN
    SELECT ...
END
~~~

and expect to port it verbatim to PostgreSQL. First decide function vs procedure, output kind, transaction model, and driver support.

### 21.1. Adapters for multiple DBs

~~~text
OrderReportService
        |
        v
OrderReportRepository
        |
        +--------------------------+
        |                          |
        v                          v
MySqlOrderReportRepository   OracleOrderReportRepository
        |                          |
SELECT result set            SYS_REFCURSOR
        |                          |
        +-------------+------------+
                      |
                      v
                 OrderOverview
~~~

If the DB changes, the service and DTO do not necessarily change. Differences stay inside the adapter.

## 22. Pagination and data volume

Because `StoredProcedureQuery` extends `Query`, many developers try:

~~~java
sp.setFirstResult(40);
sp.setMaxResults(20);
~~~

However, **do not assume the provider can push offset/limit into a `SELECT` inside a stored procedure**. Support varies by DB and provider.

If a procedure can return hundreds of thousands of rows, consider adding `IN` parameters to paginate inside the procedure's SQL itself:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_orders_page(
    IN p_customer_id BIGINT,
    IN p_limit INT,
    IN p_offset INT
)
BEGIN
    SELECT
        id, order_code, customer_id,
        status, total_amount, created_at
    FROM purchase_orders
    WHERE customer_id = p_customer_id
    ORDER BY created_at DESC, id DESC
    LIMIT p_limit OFFSET p_offset;
END//

DELIMITER ;
~~~

Validate `limit > 0`, `offset >= 0`, maximum cap, and access privileges before calling.

If a report only needs 20 rows, returning 500,000 managed entities and slicing the `List` in Java wastes memory and puts pressure on the persistence context.

### 22.1. N+1 can still occur

A procedure returning `PurchaseOrder` entities does not guarantee `customer` was fetched. If a service loops over `getCustomer().getEmail()`, JPA can issue extra `SELECT`s for unloaded lazy associations.

A DTO projection fetching `customer_email` directly can fit read-only lists better.

## 23. Testing procedure results

A test that only mocks the repository cannot prove the JDBC driver and database return the right shape.

Integration tests are needed to confirm:

1. The procedure exists in the right schema.
2. Parameters have the right modes, positions, and types.
3. Result sets have exact column counts/aliases.
4. `resultClasses` maps identity/FK completely.
5. `@ConstructorResult` finds the exact constructor.
6. Null/`BigDecimal`/timestamps convert accurately.
7. `OUT`/`INOUT`/`REF_CURSOR` work on the real driver.
8. Multiple result sets return in the expected order.
9. DML has proper transaction/rollback behavior.
10. The persistence context does not use stale state unchecked.
11. Query performance is acceptable.
12. User/tenant authorization is enforced.

### 23.1. Distinguishing test fixtures

| Order code | Customer | Status | Total |
| --- | ---: | --- | ---: |
| PO-001 | 42 | DRAFT | 100.00 |
| PO-002 | 42 | CONFIRMED | 200.00 |
| PO-003 | 42 | CONFIRMED | 300.00 |
| PO-004 | 43 | CONFIRMED | 400.00 |

Expected examples:

- `sp_orders_for_customer(42)`: three orders PO-001, PO-002, PO-003 in exact `ORDER BY` order.
- `sp_count_orders_by_status('CONFIRMED')`: three orders across the whole table.
- `sp_order_stats(42)`: count 3 and total `600.00`.
- `sp_order_overview(42)`: three records with matching customer email and totals.

Assert exact IDs/order/columns, not merely that the list is non-empty.

### 23.2. Testing entity results

After fetching entities inside an open context:

~~~java
List<PurchaseOrder> rows = findOrders(em, 42L);

assertEquals(3, rows.size());
assertTrue(em.contains(rows.get(0)));
~~~

The `assertEquals` and `assertTrue` lines illustrate JUnit 5; running them requires imports and prepared fixtures/configuration.

### 23.3. Testing DTO results

~~~java
OrderOverview first = overviews.get(0);

assertEquals("PO-003", first.orderCode());
assertEquals(
    new BigDecimal("300.00"),
    first.totalAmount()
);
~~~

Verify aliases, ordering, and decimal scale. For specialized strings/temporals/JSON, add mapping tests on the real driver.

### 23.4. H2 does not replace the target database

H2 tests can help validate parts of the JPA API, but do not prove that MySQL stored procedures, Oracle `REF_CURSOR`, or PostgreSQL functions/cursors run identically in production.

If a workflow relies on specialized routines, run tests against the supported database/version, e.g., via test containers or a dedicated integration environment.

## 24. Logging and performance

With Hibernate 6 in development/testing:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

With EclipseLink, logging uses provider-specific properties:

~~~xml
<property
    name="eclipselink.logging.level.sql"
    value="FINE"/>
<property
    name="eclipselink.logging.parameters"
    value="true"/>
~~~

Not every provider logs `CALL`/`OUT`/cursor details identically; sometimes JDBC logging or database-side profiling is needed.

**Do not enable bind logging containing personal/financial data in production without security controls.**

For performance:

- Inspect SQL/plans inside the procedure.
- Evaluate indexes, JOINs, sorts, and scans.
- Limit result-set sizes.
- Track how many times the procedure is called per request.
- Watch memory usage of managed entity graphs.
- Consider returning DTOs instead of entities for read-only reports.
- Monitor how long connections/transactions/cursors stay open.

A stored procedure is not automatically faster than a JPQL query generating equivalent SQL.

## 25. Security: parameter binding is not enough

Example:

~~~java
sp.setParameter(1, customerIdFromRequest);
~~~

Binding prevents data from being concatenated into SQL text in Java, yet **does not verify the user is authorized to view that customer**.

Services must enforce authorization/tenant context. For procedures with specific definer/invoker privileges, verify:

- Grant `EXECUTE` only to the appropriate account.
- Procedures never concatenate uncontrolled input into dynamic SQL.
- `ResultSet`/`OUT` values do not leak unauthorized data.
- Sensitive details are not written to logs.
- Clients can never pick arbitrary procedure names.

If a procedure builds dynamic SQL via string concatenation, SQL injection risk still exists **inside the database**, even though Java used `setParameter`.

## 26. Common errors and causes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Named procedure query not found | Wrong metadata name or unregistered entity | Check `name` and persistence unit |
| Database reports procedure missing | Wrong schema/name or missing migration | Check catalog and privileges |
| Cannot call procedure | Wrong parameter type/mode/order | Cross-check DB signature |
| OUT has no value | OUT not registered or read out of order | Check `ParameterMode` and results before OUT |
| `REF_CURSOR` error | Driver/provider/version/transaction unsupported | Integration test on real DB |
| Entity mapping missing field | `ResultSet` returned partial columns | Select full columns or use DTO |
| DTO constructor mismatch | Wrong alias, order, or type | Fix `@ColumnResult` and constructor |
| `COUNT` cast error | JDBC returned another `Number` subtype | Read as `Number` then convert |
| Two result sets exist, only one read | No result-traversal logic used | Use `hasMoreResults`/`getUpdateCount` |
| Update count appears before `SELECT` | Procedure has DML or driver protocol | Inspect result sequence |
| Entity unchanged after DML procedure | Context retains stale managed state | Controlled refresh/clear |
| `@Version` did not increment | SQL procedure lacks version logic | Design optimistic concurrency in routine |
| SQL works on MySQL, fails on PostgreSQL | Routine/result mechanisms differ | Isolate per-DB adapter |
| DTO API throws lazy-loading exception | Returning under-fetched entity | Use DTO/explicit fetch |
| N+1 when iterating `Customer` | `LAZY` association unloaded | Projection or fetch strategy |
| Transaction rollback behaves unexpectedly | Implicit commit/side effect | Inspect procedure body and DB semantics |
| Slow runtime / high memory | Huge result sets or entity graphs | Paging/aggregation/DTO and profiling |
| SQL injection through procedure | Dynamic SQL in routine concatenating input | Parameterize and allowlist inside DB |
| Cross-tenant data leak | Missing authorization filter | Verify tenant/user from trusted source |

## 27. Practice exercises

### Exercise 1. Entity or DTO?

A procedure returns `id`, `order_code`, `total_amount`, while the entity also has `customer_id`, `status`, `created_at`.

**Answer:** Use a DTO projection because the result set lacks key columns required for entity mapping. Do not rely solely on `@Id` to hydrate a complete entity.

### Exercise 2. Does `COUNT(*)` return `Long`?

`getSingleResult()` returns a `Number` subtype other than `Long`.

**Answer:** For unmapped native scalars without fixed type mapping, use `((Number) value).longValue()`. Do not cast directly to `(Long)` without verifying the provider.

### Exercise 3. `OUT p_count`

A procedure returns `OUT p_count` instead of `SELECT COUNT(*)`.

**Answer:** Register `ParameterMode.OUT`, call `execute()`, then `getOutputParameterValue(...)`. Do not use result-set mapping to read an OUT parameter that is not in a `ResultSet`.

### Exercise 4. `ConstructorResult`

A record takes `(Long, String, BigDecimal)` while metadata lists `(String, Long, BigDecimal)`.

**Answer:** Fix `@ColumnResult` ordering to match the constructor; record field names do not reorder arguments automatically.

### Exercise 5. Stale entity after procedure `UPDATE`

A managed entity has status `DRAFT`; the procedure changes it in the DB to `CONFIRMED`.

**Answer:** JPA does not guarantee managed state updates after SQL inside a procedure. Consider `refresh` or a fresh context, and ensure transactions/pending changes are handled properly.

### Exercise 6. Multiple result sets

A procedure returns a customer list and summary metrics.

**Answer:** Read result sets in exact order, checking interleaved update counts. Do not map both result sets to the same entity class if their shapes differ.

### Exercise 7. Oracle `REF_CURSOR`

A procedure returns `SYS_REFCURSOR`.

**Answer:** Use `REF_CURSOR` per JPA/provider support, verifying transactions, drivers, and result mappings on real Oracle. Do not mechanically apply MySQL examples.

### Exercise 8. Can a DTO be merged?

A service receives an `OrderOverview` record and calls `em.merge(overview)`.

**Answer:** No. `merge` is for entities; DTOs have no managed identity. To update, use a write use case with transactional entities or procedures.

### Exercise 9. PostgreSQL function

A system uses a PostgreSQL `RETURNS TABLE` function.

**Answer:** Consider `SELECT * FROM function(...)` via native query if appropriate, rather than assuming `StoredProcedureQuery` works identically to MySQL `CALL` syntax.

### Exercise 10. Version conflict

A procedure `UPDATE` does not check `version` while the entity uses `@Version`.

**Answer:** Native DML does not automatically honor managed entity optimistic locking. Design version comparison and increment logic inside the procedure when business rules require it.

### Exercise 11. H2 tests

A stored procedure runs on H2, while production uses Oracle `REF_CURSOR`.

**Answer:** Insufficient. You must run integration tests against the supported database/driver/provider.

### Exercise 12. Procedure returning 100,000 entities

The application only needs total revenue and order count.

**Answer:** Aggregate in the database and return a compact scalar/DTO rather than creating thousands of unnecessary managed entities.

## 28. Checklist before choosing a mapping

1. **Is the routine really a procedure?** In PostgreSQL, it may be a table-returning function.
2. **Is the result `OUT`, `REF_CURSOR`, or a result set?** Read with the appropriate API.
3. **How many result sets/update counts exist?** What is the ordering contract?
4. **Are all entity columns and PK/FK present?** If not, choose a DTO.
5. **Does the result need managed identity/dirty checking?** If not, a DTO/scalar usually suffices.
6. **Do SQL aliases match `@ColumnResult`/`@FieldResult`?**
7. **Are constructor and data order compatible?**
8. **How are numeric/temporal/JSON/NULL values mapped?**
9. **Which transaction manages the call?** Are there implicit commits or side effects?
10. **Could procedure DML make the managed context stale?**
11. **At which layer are optimistic versioning, callbacks, and cascades ensured?**
12. **Is there a risk of N+1 queries or materializing too many entities?**
13. **Are `EXECUTE` privileges and tenant/user authorization right?**
14. **Have tests run against the real DB and latest schema migrations?**
15. **Is there an adapter so procedure-call details do not leak into services/controllers?**

## 29. Summary

General mechanism:

~~~text
Database procedure
           |
           +--- OUT / INOUT -----------> Java value / DTO
           |
           +--- ResultSet with full cols -> EntityResult / resultClasses
           |                                -> JPA managed entity
           |
           +--- ResultSet projection
           |                             -> ColumnResult / ConstructorResult
           |                             -> scalar / Object[] / DTO / record
           |
           +--- REF_CURSOR / multiple result sets
                                         |
                                         v
                                   DB + JDBC + provider
                                   + result order
                                   + resource lifecycle
~~~

Key points to remember:

- **Entity mapping** implies identity and persistence context participation; it must receive all data needed to materialize the entity.
- **Independent data** should be represented as scalars or DTOs/records when the procedure returns projections/aggregates; there is no dirty checking.
- **`@SqlResultSetMapping`** provides `@EntityResult`, `@ConstructorResult`, and `@ColumnResult`.
- **`@NamedStoredProcedureQuery`** registers procedures, parameter modes, and result mappings for reuse.
- **`OUT`/`INOUT`** is not the same as a `ResultSet`, and **`REF_CURSOR`/multiple results** must be tested on the specific DB/driver/provider.
- **Procedure DML** can leave the persistence context stale and does not automatically handle JPA callbacks, cascades, or versions.
- **JPA API portability does not make procedures portable across DBs**; isolate differences in a repository adapter.
- **Integration tests** on the target database are necessary proof for mappings, transactions, outputs, and performance.

**Only choose an entity when the stored procedure result truly carries full entity identity and state. For aggregated figures, projections, or independent values, a DTO/scalar with an explicit contract is clearer and easier to maintain.**
