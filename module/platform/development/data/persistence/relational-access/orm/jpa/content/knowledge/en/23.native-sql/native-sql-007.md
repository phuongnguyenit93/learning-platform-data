# Mapping DTOs with ConstructorResult in JPA Native SQL

In JPA, not every query is suitable for JPQL. When database-specific syntax, summary reports, CTEs, window functions, or hand-tuned SQL queries are needed, an application can use **native SQL** through `EntityManager.createNativeQuery(...)`.

A problem arises when the SQL statement does not return a full entity and instead selects only a few columns:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'PAID';
```

If you call `createNativeQuery(sql)` without declaring an appropriate result mapping, each row is typically returned as `Object[]` when selecting multiple columns. The code must manually remember positions and data types:

```java
Object[] row = (Object[]) query.getResultList().get(0);

Long orderId = ((Number) row[0]).longValue();
String orderCode = (String) row[1];
BigDecimal total = (BigDecimal) row[2];
String customerName = (String) row[3];
```

This approach is error-prone when the SELECT order changes, column names change, or the JDBC driver returns a numeric type that does not match the cast. For queries that need to return a **clearly structured DTO**, JPA provides a standard mechanism:

- `@SqlResultSetMapping`: names a native SQL result mapping.
- `@ConstructorResult`: instructs JPA to instantiate an object using a constructor.
- `@ColumnResult`: binds each constructor parameter to a **column name or alias** in the SQL result set, optionally specifying the desired Java type.

This is the focus of the lesson **“Mapping DTOs with ConstructorResult”**, in the **Native SQL** chapter of the **Data Persistence Relational Access ORM JPA** module.

> **Core rule:** The SQL must return aliases matching `@ColumnResult`; **the order of `@ColumnResult` entries determines the order of constructor parameters**; data types must be compatible with the DTO constructor. The results are plain DTOs, **not managed entities** tracked by the persistence context.

This lesson covers a complete implementation example, the mapping registration mechanism, mapping aggregated/JOIN metrics, records/immutable DTOs, handling NULL and JDBC types, parameterized queries, pagination, Spring Data JPA, portability limits, security controls, and common mistakes.

---

## 1. First: How Does Native SQL Differ from JPQL?

JPA provides two ways to write queries:

**JPQL** uses entity names and Java properties:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
```

**Native SQL** uses database table names, column names, and database syntax:

```sql
SELECT o.id, o.order_code, c.display_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?;
```

In Java:

```java
// JPQL
TypedQuery<PurchaseOrder> jpqlQuery =
    entityManager.createQuery(
        "select o from PurchaseOrder o where o.status = :status",
        PurchaseOrder.class
    );

// Native SQL
Query nativeQuery = entityManager.createNativeQuery(
    "select o.id, o.order_code " +
    "from purchase_orders o where o.status = ?"
);
```

The differences affect result mapping:

| Aspect | JPQL | Native SQL |
|---|---|---|
| Data representation target | Java entity/property | SQL table/column |
| Field name | `o.orderCode` | `o.order_code` |
| Ability to use dialect-specific syntax | Limited by JPQL/provider | Follows the target database |
| Producing an entity result | JPA knows the mapping from the entity | Can specify an entity result or SQL result set mapping |
| DTO constructor | `SELECT NEW package.Dto(...)` | `@SqlResultSetMapping` + `@ConstructorResult` |
| Unmapped result with multiple scalar columns | Not in the same native row shape | Usually `Object[]` |
| Portability across databases | Generally higher | Depends on SQL syntax/dialect |
| Parameter binding rules | Standard named/positional parameters in JPQL | For native queries, positional binding is the portable choice; named native parameters depend on provider support |

**`@ConstructorResult` does not turn an SQL statement into JPQL**. It specifies how to construct a Java object from the values **after the database has executed the native SQL query**.

## 2. What Is a DTO and Why Not Return Entities for Every Report?

A **DTO (Data Transfer Object)** is an object that carries data according to a use case's contract, for example:

```text
OrderSummaryDto
├── orderId
├── orderCode
├── totalAmount
└── customerName
```

A read DTO normally does not need:

- `@Entity` or `@Table`;
- an ID for JPA's identity map;
- `@ManyToOne`/`@OneToMany` associations;
- dirty checking;
- proxies or lazy collections;
- direct `persist`/`merge` behavior on the DTO.

For example, an endpoint listing paid orders only needs the order code, total amount, and customer name. If the application loads the full `PurchaseOrder` entity and then accesses `customer.displayName`, it might load unnecessary data or trigger N+1 queries. A native SQL JOIN selecting just those four columns and mapping them directly into a DTO clearly exposes the data structure the use case actually needs.

Do not use entities just because JPA makes them familiar: **DTOs are well-suited for reports, list views, statistics, and narrow read APIs**.

### DTOs Do Not Replace Update Operations

If the user modifies `dto.customerName` or `dto.totalAmount`, JPA will not automatically UPDATE the underlying tables. To modify the database, you must execute a command/update on a managed entity or an explicit SQL operation.

## 3. Example Model: Customers and Orders

Suppose a PostgreSQL database has two tables:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    region VARCHAR(30) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(50) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,

    CONSTRAINT fk_purchase_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

We use simple entities:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}
}
```

And:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "region", nullable = false)
    private String region;

    protected Customer() {}
}
```

This entity mapping is enough for JPA to know how the two tables relate; **native SQL still must be written against real table and column names**.

The order report query:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'PAID'
ORDER BY o.id DESC;
```

This serves as the input data for a four-property DTO.

---

## 4. Step 1: Create a DTO with an Explicit Constructor

Create a plain Java class:

```java
package com.example.orders.dto;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderSummaryDto {

    private final Long orderId;
    private final String orderCode;
    private final BigDecimal totalAmount;
    private final String customerName;

    public OrderSummaryDto(
            Long orderId,
            String orderCode,
            BigDecimal totalAmount,
            String customerName) {

        this.orderId = Objects.requireNonNull(orderId);
        this.orderCode = Objects.requireNonNull(orderCode);
        this.totalAmount = Objects.requireNonNull(totalAmount);
        this.customerName = Objects.requireNonNull(customerName);
    }

    public Long getOrderId() { return orderId; }
    public String getOrderCode() { return orderCode; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public String getCustomerName() { return customerName; }
}
```

The constructor has **four parameters** in order:

1. `Long orderId`.
2. `String orderCode`.
3. `BigDecimal totalAmount`.
4. `String customerName`.

This will be the order in which `@ConstructorResult` must supply values.

Making the DTO immutable has several benefits:

- It cannot be accidentally mutated by downstream layers.
- No need to manage a JPA lifecycle or setters.
- Field names clearly express the data contract.
- Easy to serialize to a JSON response or pass across layers.
- The constructor provides a single place to enforce necessary invariants.

Note: `requireNonNull` checks are only valid if the SQL/mapping actually guarantees those columns are non-NULL. For a LEFT JOIN or nullable aggregate, the constructor must allow NULL or the SQL must provide an appropriate default value.

## 5. Step 2: Place `@SqlResultSetMapping` on a Managed Entity

JPA needs to know about the mapping before executing the query. We register the mapping on a **managed type** discovered by the provider when building the persistence unit, such as the `PurchaseOrder` entity.

```java
import jakarta.persistence.*;

@SqlResultSetMapping(
    name = "OrderSummaryMapping",
    classes = @ConstructorResult(
        targetClass = com.example.orders.dto.OrderSummaryDto.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_code", type = String.class),
            @ColumnResult(name = "total_amount", type = java.math.BigDecimal.class),
            @ColumnResult(name = "customer_name", type = String.class)
        }
    )
)
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    // Other entity fields as in the previous section.
}
```

Explanation of each part:

**`@SqlResultSetMapping(name = "OrderSummaryMapping")`** registers a mapping name that can be referenced when calling a native query.

**`classes = @ConstructorResult(...)`** specifies that each result is converted into an object instantiated via a constructor.

**`targetClass = OrderSummaryDto.class`** is the target class to instantiate; **it does not have to be a JPA entity**.

**`columns = { ... }`** describes the values passed to the constructor, in a specific order.

**`@ColumnResult(name = "order_id")`** requests reading the column/label named `order_id` from the result set. The SQL must return a corresponding alias or label.

**`type = Long.class`** requests the Java type for the column value, subject to the conversion capabilities of the JPA provider/JDBC.

Placing the annotation on an entity does not mean the DTO is an entity managed by Hibernate. The entity is only the place for **registering metadata**. The DTO remains an ordinary Java object.

### Why Not Place `@SqlResultSetMapping` Only on the DTO?

JPA discovery is tied to managed types in the persistence unit. If the DTO is not a managed type and merely carries a mapping annotation, there is no guarantee the provider will scan and register that annotation.

An obvious place is an entity involved in the query, such as `PurchaseOrder`, or an appropriate managed class depending on the Jakarta Persistence version. You do not need to turn the DTO into an `@Entity` to map it via a constructor.

### What Scope Does the Mapping Name Have?

`"OrderSummaryMapping"` is a name used to look up metadata within the persistence unit. Choose sufficiently distinct names, such as `OrderSummaryMapping`, `MonthlyRevenueMapping`, or `CustomerLifetimeValueMapping`. Do not define multiple mappings with the same name in one persistence unit; metadata conflicts can cause startup to fail.

## 6. Step 3: Write SQL with Aliases Matching `ColumnResult.name`

The SQL needs **column labels**:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
ORDER BY o.id DESC;
```

Corresponding mapping:

| Constructor position | SQL alias | `@ColumnResult` | Java type |
|---:|---|---|---|
| 1 | `order_id` | `name = "order_id"` | `Long` |
| 2 | `order_code` | `name = "order_code"` | `String` |
| 3 | `total_amount` | `name = "total_amount"` | `BigDecimal` |
| 4 | `customer_name` | `name = "customer_name"` | `String` |

This is the most important contract between SQL and the DTO.

### Use Explicit Aliases

Do not rely on:

```sql
SELECT o.id, o.order_code, c.display_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
```

and assume the labels will always match across every driver. When a query joins two tables that both have an `id` or `name` column, labels can collide. With expressions like `COUNT(*)`, `COALESCE(...)`, or `CASE`, auto-generated column names are even harder to predict.

Use clear aliases:

```sql
SELECT
    o.id AS order_id,
    c.id AS customer_id,
    COUNT(*) AS matching_order_count
...
```

Keep aliases consistent with `@ColumnResult(name = "...")`.

### Does the Column Order in SQL SELECT Have to Match?

When `ColumnResult` uses a **column name/alias**, the core link is between the label in the result set and the metadata. However, **the declaration order of `@ColumnResult` entries** is the constructor parameter order used by JPA. Keep the SELECT list and the mapping in the same order to reduce maintenance confusion, even though matching is normally label-based.

Do not expect JPA to reorder constructor arguments by DTO field name automatically.

## 7. Step 4: Call `createNativeQuery(sql, mappingName)`

Once the mapping is registered, invoke:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Query;
import java.util.List;

String sql = """
    SELECT
        o.id AS order_id,
        o.order_code AS order_code,
        o.total_amount AS total_amount,
        c.display_name AS customer_name
    FROM purchase_orders o
    JOIN customers c ON c.id = o.customer_id
    ORDER BY o.id DESC
    """;

Query query = entityManager.createNativeQuery(
    sql,
    "OrderSummaryMapping"
);

List<?> rows = query.getResultList();

List<OrderSummaryDto> orders = rows.stream()
    .map(OrderSummaryDto.class::cast)
    .toList();
```

In this example:

- `createNativeQuery(sql, "OrderSummaryMapping")` uses the registered result set mapping name.
- `getResultList()` returns objects mapped according to that mapping — for a simple constructor mapping, each row is an `OrderSummaryDto`.
- The `Query` API in many JPA versions is untyped (non-generic), so the example receives `List<?>` and casts each element with runtime checking.
- `toList()` requires modern Java (Java 16+); on older Java versions, use `collect(Collectors.toList())`.

**Do not blindly cast:**

```java
List<OrderSummaryDto> orders =
    (List<OrderSummaryDto>) query.getResultList();
```

because Java generic casts are unchecked; the `List` itself does not verify each element's type. `OrderSummaryDto.class::cast` illustrates one way to check types when mapping results.

### When Is the Constructor Called?

The database executes the SQL, JDBC returns the results, and the JPA provider reads the column labels/values and instantiates DTOs using the specified constructor.

```mermaid
sequenceDiagram
    participant S as Service
    participant EM as EntityManager
    participant DB as Database
    participant MAP as ConstructorResult
    S->>EM: createNativeQuery(sql, "OrderSummaryMapping")
    S->>EM: getResultList()
    EM->>DB: Execute native SQL
    DB-->>EM: ResultSet with order_id, order_code, total_amount, customer_name
    EM->>MAP: Look up ColumnResult entries by label
    MAP->>MAP: Invoke OrderSummaryDto(...) constructor
    MAP-->>S: DTO for each result row
```

Calling `createNativeQuery` alone does not necessarily execute the SQL immediately; typically, execution occurs when calling a terminal operation such as `getResultList()`.

---

## 8. Complete Example with `@NamedNativeQuery`

Besides passing an SQL string directly in the service, you can name the **native SQL query** itself using `@NamedNativeQuery`:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
@SqlResultSetMapping(
    name = "OrderSummaryMapping",
    classes = @ConstructorResult(
        targetClass = com.example.orders.dto.OrderSummaryDto.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_code", type = String.class),
            @ColumnResult(name = "total_amount", type = java.math.BigDecimal.class),
            @ColumnResult(name = "customer_name", type = String.class)
        }
    )
)
@NamedNativeQuery(
    name = "PurchaseOrder.summaryAll",
    query = """
        SELECT
            o.id AS order_id,
            o.order_code AS order_code,
            o.total_amount AS total_amount,
            c.display_name AS customer_name
        FROM purchase_orders o
        JOIN customers c ON c.id = o.customer_id
        ORDER BY o.id DESC
        """,
    resultSetMapping = "OrderSummaryMapping"
)
public class PurchaseOrder {
    @Id
    private Long id;

    protected PurchaseOrder() {}

    // Other entity fields omitted.
}
```

In the service:

```java
Query query =
    entityManager.createNamedQuery("PurchaseOrder.summaryAll");

List<OrderSummaryDto> results = ((List<?>) query.getResultList())
    .stream()
    .map(OrderSummaryDto.class::cast)
    .toList();
```

The two names play different roles:

- `PurchaseOrder.summaryAll`: the **named native query** name.
- `OrderSummaryMapping`: the **result set mapping** name.

`@NamedNativeQuery` links both pieces of metadata via `resultSetMapping = "OrderSummaryMapping"`. The query is registered in the persistence unit, so services do not have to repeat the SQL string in multiple places.

### When Should You Use NamedNativeQuery?

- Fixed SQL reused by multiple services.
- Wanting to place the query close to the entity metadata.
- Wanting to centralize mapping and SQL in one code area.
- Avoiding copy/pasting long SQL strings across methods.

For highly complex reports or queries with many SQL variants, keeping the SQL in a custom repository may be easier to organize. Both approaches still use the same constructor mapping.

## 9. `@ColumnResult` Determines Constructor Parameter Order

Suppose the constructor is:

```java
public OrderSummaryDto(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount,
    String customerName
) { ... }
```

But the metadata declares the wrong order:

```java
@ConstructorResult(
    targetClass = OrderSummaryDto.class,
    columns = {
        @ColumnResult(name = "order_code", type = String.class),
        @ColumnResult(name = "order_id", type = Long.class),
        @ColumnResult(name = "total_amount", type = BigDecimal.class),
        @ColumnResult(name = "customer_name", type = String.class)
    }
)
```

JPA interprets constructor parameters in declaration order: first `String orderCode`, then `Long orderId`. If the target only has a `(Long, String, BigDecimal, String)` constructor, DTO instantiation usually fails because no compatible constructor signature is found.

**JPA does not match the `orderId` field name in the DTO class with the `order_id` SQL alias to fix the order.** Constructor mapping is positional at the metadata level.

### Maintenance Rule

When changing a DTO constructor, inspect all of these together:

1. Constructor parameter types and order.
2. The `@ColumnResult` list.
3. The returned SQL aliases.
4. Other queries using the same mapping.
5. NULL cases or numeric type conversions.

Do not simply rename or reorder fields in the DTO and expect every native query to adapt automatically.

## 10. Data Types: SQL, JDBC, and Java Must Be Compatible

Example:

```sql
SELECT o.id AS order_id
FROM purchase_orders o;
```

A `BIGINT` column typically corresponds to `Long` in Java with common drivers. However, **the result of an SQL expression** can differ from the original column.

For example:

```sql
SELECT COUNT(*) AS order_count
FROM purchase_orders;
```

Depending on the database/driver/JPA provider, the observed Java type of an unmapped native aggregate may be `Long`, `BigInteger`, or another `Number` subtype. Do not guess merely from “COUNT is an integer”.

When using constructor results:

```java
@ColumnResult(name = "order_count", type = Long.class)
```

you ask the provider to convert the result to a type compatible with the `Long` constructor, within the limits supported by the provider/driver.

### Common Data Type Matrix

| SQL / expression | Typically suitable Java type | Notes |
|---|---|---|
| `BIGINT` | `Long` | Check signed range and driver behavior |
| `INTEGER` | `Integer` | Do not use a `Long` constructor if the mapping returns `Integer` without conversion |
| `VARCHAR` / `TEXT` | `String` | Encoding/collation depends on database |
| `NUMERIC(19,2)` / `DECIMAL` | `BigDecimal` | Avoids losing monetary precision |
| `DOUBLE PRECISION` | `Double` | Do not use for money if exact decimal precision is needed |
| `BOOLEAN` | `Boolean` | Some databases represent BOOLEAN differently |
| `DATE` | `LocalDate` or JDBC date type | Depends on provider/driver support |
| `TIMESTAMP` | `LocalDateTime` or `Timestamp` | Consider mapping and timezone |
| `TIMESTAMP WITH TIME ZONE` | `OffsetDateTime` or equivalent type | Conversion capability depends on driver/provider |
| `COUNT(*)` | `Long`/`BigInteger` before casting | Use `@ColumnResult(type=...)` and verify in practice |
| `SUM(NUMERIC)` | `BigDecimal` | SUM over an empty set can be NULL |
| `AVG(NUMERIC)` | `BigDecimal`/DB-chosen numeric type | Do not assume the same type as the original column |
| `CASE` / `COALESCE` | Depends on the actual SQL expression | Branches can affect the resulting type |

The table above is a design guide, **not a guarantee that every provider converts all types automatically**. When SQL uses complex casts or aggregates, determine the actual JDBC type and choose a compatible constructor.

## 11. What `@ColumnResult(type = ...)` Does and Does Not Help With

Example:

```java
@ColumnResult(name = "order_id", type = Long.class)
```

`type` tells the provider which Java type to use when invoking the constructor. However:

- It does not create the SQL alias `order_id` if the SELECT clause does not return that alias.
- It does not generate a matching constructor signature.
- It cannot reliably turn an arbitrary SQL type into just any Java type.
- It does not handle business rules such as overflow, scale, or rounding.
- It does not replace `AttributeConverter` by default in every native scalar mapping.
- It does not automatically convert a String `"PAID"` into a custom enum or value object if the provider does not support that conversion.

If type conversion is incompatible, fix the SQL/mapping or pick a DTO constructor accepting a suitable type and perform controlled conversion in the application layer.

### Integer Conversion Example

When reading from an unmapped result set:

```java
Number rawCount = (Number) row[0];
long count = rawCount.longValue();
```

This illustrates why using `Number` can be flexible when handling different JDBC types. With `ConstructorResult`, it is usually best to declare a specific type and let the provider deliver the right type; if conversion varies widely across databases, consider an adapter that reads raw scalars instead of forcing all cases into one constructor.

Do not use `intValue()` if the value could exceed the `Integer` range. A report counting very large row sets should use `Long`/`BigInteger` and check for overflow on conversion.

## 12. Primitive or Wrapper Constructor Parameters?

A DTO:

```java
public final class OrderCountDto {
    private final long customerId;
    private final long orderCount;

    public OrderCountDto(long customerId, long orderCount) {
        this.customerId = customerId;
        this.orderCount = orderCount;
    }
}
```

may work if the SQL is guaranteed never to return NULL and the provider resolves a constructor matching primitive types. In practice, however, **wrapper types** are often easier to work with when receiving data via reflection/conversion:

```java
public OrderCountDto(Long customerId, Long orderCount) { ... }
```

With a LEFT JOIN, `customer_name` can be NULL. If a DTO constructor takes a primitive for a nullable column, instantiation can fail because NULL cannot be passed into a primitive.

Guidelines:

- Use wrapper types if a value can be NULL or to handle nullability explicitly.
- Use primitives only when data is guaranteed to be non-null and the provider supports that signature.
- Do not rely solely on `@Column(nullable = false)` in the entity mapping to assume every native expression is non-NULL.
- For aggregates, remember that `COUNT` normally returns 0 while `SUM`/`AVG` over an empty row set can return NULL.

## 13. Mapping Aggregated Data: COUNT and SUM into a DTO

A report needs:

- customer ID;
- customer name;
- number of orders placed;
- total order value.

DTO:

```java
package com.example.orders.dto;

import java.math.BigDecimal;

public record CustomerSpendDto(
    Long customerId,
    String customerName,
    Long orderCount,
    BigDecimal totalAmount
) {}
```

Illustrative PostgreSQL SQL:

```sql
SELECT
    c.id AS customer_id,
    c.display_name AS customer_name,
    COUNT(o.id) AS order_count,
    SUM(o.total_amount) AS total_amount
FROM customers c
LEFT JOIN purchase_orders o ON o.customer_id = c.id
GROUP BY c.id, c.display_name
ORDER BY c.id;
```

Mapping placed on a managed entity, such as `Customer`:

```java
@SqlResultSetMapping(
    name = "CustomerSpendMapping",
    classes = @ConstructorResult(
        targetClass = CustomerSpendDto.class,
        columns = {
            @ColumnResult(name = "customer_id", type = Long.class),
            @ColumnResult(name = "customer_name", type = String.class),
            @ColumnResult(name = "order_count", type = Long.class),
            @ColumnResult(name = "total_amount", type = BigDecimal.class)
        }
    )
)
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;
    // Other fields.
}
```

Invocation:

```java
Query query = em.createNativeQuery(
    """
    SELECT
        c.id AS customer_id,
        c.display_name AS customer_name,
        COUNT(o.id) AS order_count,
        SUM(o.total_amount) AS total_amount
    FROM customers c
    LEFT JOIN purchase_orders o ON o.customer_id = c.id
    GROUP BY c.id, c.display_name
    ORDER BY c.id
    """,
    "CustomerSpendMapping"
);

List<CustomerSpendDto> report = ((List<?>) query.getResultList())
    .stream()
    .map(CustomerSpendDto.class::cast)
    .toList();
```

### Why `COUNT(o.id)` Instead of `COUNT(*)`?

With a LEFT JOIN, a customer with no orders still produces a joined row with NULL order columns. `COUNT(*)` counts that joined row, yielding 1; `COUNT(o.id)` counts only actual non-NULL order IDs, yielding 0.

### `SUM` for Customers Without Orders

SQL `SUM(o.total_amount)` can return NULL when there are no orders. The `CustomerSpendDto` record in this example allows `totalAmount` to be null at the type level. If you want 0, you can use:

```sql
COALESCE(SUM(o.total_amount), CAST(0 AS NUMERIC(19, 2)))
    AS total_amount
```

This is a common SQL idiom; exact numeric type details after `COALESCE`/`CAST` still need verification against the database in use. Keep the `total_amount` alias as in the original mapping.

**Do not rename the alias** to `sum_total` and forget to update `@ColumnResult`.

## 14. Why Does SUM Get Multiplied Incorrectly When Joining Multiple Tables?

Suppose an order has three `OrderLine` rows. If total revenue is reported as:

```sql
SELECT
    c.id AS customer_id,
    SUM(o.total_amount) AS total_amount
FROM customers c
JOIN purchase_orders o ON o.customer_id = c.id
JOIN order_lines l ON l.order_id = o.id
GROUP BY c.id;
```

each order can appear multiple times according to its number of lines, causing `SUM(o.total_amount)` to be multiplied.

This is an **SQL semantic error**, not a `@ConstructorResult` error. The DTO mapping can have completely valid types and constructor while receiving a **business-wise incorrect** number.

The solution depends on the use case:

- Do not join to lines if you only need the sum of orders.
- Aggregate lines per order before joining, if needed.
- Use an appropriate subquery/CTE in native SQL.
- Use a separate query for independent metrics if that is clearer to express.
- Do not mechanically use `SUM(DISTINCT o.total_amount)`: two different orders with the same total amount would be collapsed, producing an incorrect result.

**ConstructorResult merely turns received data into DTOs; the correctness of calculations still depends on SQL and domain rules.**

## 15. Can Java Records Be Used?

A DTO in Java 16+:

```java
package com.example.orders.dto;

import java.math.BigDecimal;

public record OrderSummaryDto(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount,
    String customerName
) {}
```

A record automatically generates a canonical constructor matching the component declaration order. Therefore, if the provider supports invoking that constructor under JPA semantics, `@ConstructorResult` can target a record just like an ordinary immutable DTO class.

The mapping remains unchanged:

```java
@ConstructorResult(
    targetClass = OrderSummaryDto.class,
    columns = {
        @ColumnResult(name = "order_id", type = Long.class),
        @ColumnResult(name = "order_code", type = String.class),
        @ColumnResult(name = "total_amount", type = BigDecimal.class),
        @ColumnResult(name = "customer_name", type = String.class)
    }
)
```

Keep in mind:

- The Java version must support records.
- The constructor signature still must be compatible.
- If a compact constructor performs validation, it will also run when JPA instantiates the DTO.
- Differences in reflection/record support across JPA providers and framework versions should be verified in your project environment.
- If broad compatibility with older environments is required, a `public class` with a public constructor is the most predictable option.

Do not treat using a record as an excuse to neglect SQL aliases or type conversion.

## 16. Immutable DTOs and Constructor Validation

DTOs created from the database can contain unexpected data — especially when using LEFT JOINs, legacy data, aggregate calculations, or out-of-sync SQL migrations.

For example:

```java
public OrderSummaryDto(
        Long orderId,
        String orderCode,
        BigDecimal totalAmount,
        String customerName) {

    this.orderId = Objects.requireNonNull(orderId);
    this.orderCode = Objects.requireNonNull(orderCode);

    if (totalAmount == null || totalAmount.signum() < 0) {
        throw new IllegalArgumentException("Invalid order total");
    }

    this.totalAmount = totalAmount;
    this.customerName = customerName; // May be null on a LEFT JOIN.
}
```

If the constructor throws an exception, the JPA provider may wrap it in a result instantiation error during query execution. This helps catch bad data, but it also causes the entire report to fail if a single row violates an invariant.

Define a clear policy:

- Should the report DTO allow a null `customerName`?
- Should the SQL use `COALESCE` for null metrics?
- Do all selected fields already have constraints guaranteeing non-null values?
- Should missing legacy data be represented explicitly?
- Should malformed data be handled upstream rather than inside the constructor?

Do not apply `Objects.requireNonNull` mechanically to every column.

## 17. SQL Aliases and Case-Sensitivity Rules

Example mapping:

```java
@ColumnResult(name = "customer_name", type = String.class)
```

SQL:

```sql
SELECT c.display_name AS customer_name
FROM customers c;
```

forms a straightforward pair.

However:

```sql
SELECT c.display_name AS "CustomerName"
FROM customers c;
```

may preserve uppercase/lowercase under database quoted-identifier rules. If the mapping still uses `customer_name`, the provider will not find the exact column label.

In PostgreSQL, unquoted identifiers are normally folded to lowercase; in other databases, rules differ. For more portable native SQL:

- Choose short, explicit, consistent aliases, such as lowercase `snake_case`.
- Avoid using the same alias for two columns.
- Do not quote aliases when case-sensitive identifiers are unnecessary.
- If a quoted alias must be used, match the exact casing returned by JDBC in the mapping.
- Do not use `SELECT *` as the result contract for `ConstructorResult`.

Distinguish between the **SQL result alias** and the **Java field name**. They do not have to be identical; `@ColumnResult` is what bridges the two sides.

## 18. Avoiding Duplicate Column Names in JOINs

A query should not do:

```sql
SELECT o.id, c.id, o.order_code, c.display_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
```

because both `id` columns can share the same label. When retrieving a column by the name `id`, the result can be ambiguous or driver/provider-dependent.

Rewrite as:

```sql
SELECT
    o.id AS order_id,
    c.id AS customer_id,
    o.order_code AS order_code,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
```

Map into a DTO with both IDs if needed:

```java
@ConstructorResult(
    targetClass = OrderCustomerDto.class,
    columns = {
        @ColumnResult(name = "order_id", type = Long.class),
        @ColumnResult(name = "customer_id", type = Long.class),
        @ColumnResult(name = "order_code", type = String.class),
        @ColumnResult(name = "customer_name", type = String.class)
    }
)
```

`OrderCustomerDto` in this example is a hypothetical class with a `(Long, Long, String, String)` constructor.

**An SQL expression's alias is part of the mapping contract**, not merely a decorative label.

## 19. Returning Data from a `LEFT JOIN`: Columns Can Be NULL

If a relationship allows a missing Customer or a report uses a LEFT JOIN:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    c.display_name AS customer_name
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id;
```

When no Customer matches, `customer_name` can be NULL.

DTO:

```java
public record OrderCustomerView(
    Long orderId,
    String orderCode,
    String customerName
) {}
```

Mapping:

```java
@ConstructorResult(
    targetClass = OrderCustomerView.class,
    columns = {
        @ColumnResult(name = "order_id", type = Long.class),
        @ColumnResult(name = "order_code", type = String.class),
        @ColumnResult(name = "customer_name", type = String.class)
    }
)
```

This allows the Java reference `customerName` to be null. If the business requirement wants to display `"(None)"`, you can handle it in the view/service or in SQL with `COALESCE(c.display_name, '(None)') AS customer_name`.

In the base model, `customer_id` is `NOT NULL` with a required FK, so missing customers do not occur in valid data. The LEFT JOIN example illustrates nullability considerations for reports involving optional associations or legacy data.

## 20. `@ConstructorResult` Does Not Require a No-Arg Constructor on the DTO

JPA entities require a no-argument constructor with appropriate visibility. **DTOs used with `@ConstructorResult` do not need a no-arg constructor**.

This is intentional:

```java
public final class RevenueDto {

    private final String region;
    private final BigDecimal revenue;

    public RevenueDto(String region, BigDecimal revenue) {
        this.region = region;
        this.revenue = revenue;
    }

    public String getRegion() { return region; }
    public BigDecimal getRevenue() { return revenue; }
}
```

Mapping:

```java
@ConstructorResult(
    targetClass = RevenueDto.class,
    columns = {
        @ColumnResult(name = "region", type = String.class),
        @ColumnResult(name = "revenue", type = BigDecimal.class)
    }
)
```

You do not need:

```java
protected RevenueDto() {}
```

because the DTO does not participate in JPA entity instantiation rules. What matters is that the constructor to be invoked has a signature and visibility accessible to the provider; a `public` constructor is usually the least surprising choice.

## 21. A DTO with Multiple Constructors

Suppose:

```java
public class OrderSummaryDto {

    public OrderSummaryDto(Long id, String code) { ... }

    public OrderSummaryDto(
            Long id,
            String code,
            BigDecimal amount,
            String customerName) { ... }
}
```

`@ConstructorResult` does not choose a constructor by field name or auto-fill missing values. It needs a constructor compatible with:

- the number of `ColumnResult` entries;
- the column order;
- the provided types;
- the constructor's accessibility.

If the mapping lists four columns, it targets the four-parameter constructor. If it lists only two, it targets the two-parameter constructor.

To avoid confusion, for a DTO dedicated to a specific report, **a single canonical constructor** is usually easier to maintain than multiple overloads with the same parameter count and similar types.

## 22. Multiple `@SqlResultSetMapping` Annotations on One Entity

An entity may serve several different reports. You can use the `@SqlResultSetMappings` container annotation:

```java
@Entity
@SqlResultSetMappings({
    @SqlResultSetMapping(
        name = "OrderIdCodeMapping",
        classes = @ConstructorResult(
            targetClass = OrderIdCodeDto.class,
            columns = {
                @ColumnResult(name = "order_id", type = Long.class),
                @ColumnResult(name = "order_code", type = String.class)
            }
        )
    ),
    @SqlResultSetMapping(
        name = "OrderSummaryMapping",
        classes = @ConstructorResult(
            targetClass = OrderSummaryDto.class,
            columns = {
                @ColumnResult(name = "order_id", type = Long.class),
                @ColumnResult(name = "order_code", type = String.class),
                @ColumnResult(name = "total_amount", type = BigDecimal.class),
                @ColumnResult(name = "customer_name", type = String.class)
            }
        )
    )
})
public class PurchaseOrder {
    @Id
    private Long id;
}
```

This example assumes `OrderIdCodeDto` has a `(Long, String)` constructor. In real code, you would not declare two separate `PurchaseOrder` definitions; this is shown to illustrate grouping metadata.

When querying:

```java
em.createNativeQuery(sqlA, "OrderIdCodeMapping");
em.createNativeQuery(sqlB, "OrderSummaryMapping");
```

each query uses the mapping matching **the set of aliases and result shape returned by its SQL**.

A four-column mapping will never automatically drop two `ColumnResult` entries when the SQL selects only two columns.

## 23. Mixed Result Types: `entities`, `classes`, and `columns`

`@SqlResultSetMapping` does not only have `classes`. It also supports:

- `entities = { @EntityResult(...) }`: maps native result set data to an entity.
- `classes = { @ConstructorResult(...) }`: creates objects via a constructor.
- `columns = { @ColumnResult(...) }`: retrieves scalar values directly.

Combined example:

```java
@SqlResultSetMapping(
    name = "MixedOrderMapping",
    entities = @EntityResult(entityClass = PurchaseOrder.class),
    columns = @ColumnResult(name = "line_count", type = Long.class)
)
```

When a result contains multiple components, each row may be returned as an `Object[]` containing the entity and scalar value, rather than a single DTO. Element ordering/types depend on the mapping specification.

**If the goal is a uniform DTO per row**, declaring only a single `ConstructorResult` is easier to work with and avoids handling mixed entity/scalar rows.

### Can There Be Multiple ConstructorResult Entries?

Metadata allows describing multiple constructor mappings within one result set mapping. When there are multiple result components, do not assume `getResultList()` returns individual instances of a single class; how each row is materialized will reflect those multiple components.

For ordinary reports, prefer one DTO with a clear constructor where each row maps to one object.

## 24. Do Not Use `@EntityResult` When Only a DTO Is Needed

Some code selects the entire table:

```sql
SELECT o.* FROM purchase_orders o;
```

and calls:

```java
em.createNativeQuery(sql, PurchaseOrder.class);
```

This requests an **entity** result. It differs from:

```java
em.createNativeQuery(sql, "OrderSummaryMapping");
```

Entity results involve the persistence context, identity, and lifecycle. DTO constructor results simply produce data:

| Aspect | Entity result | ConstructorResult DTO |
|---|---|---|
| Target | `@Entity` | Plain DTO class/record |
| Can it be managed? | Yes, in the persistence context | No, for non-entity DTOs |
| Dirty checking on changes? | Yes, for managed entities | No |
| Has lazy associations? | According to entity mapping | Not automatically |
| Needs full mapping columns? | Depends on entity result mapping | Only columns needed by the constructor |
| Stable API contract? | Easily coupled to entity mapping | Easy to scope data to the DTO |
| Used for aggregate reports? | Often unnatural | Very suitable |

If you want to return both an entity and a scalar aggregate, `@EntityResult` + `@ColumnResult` can be useful; just recognize that the result is a mixed row, not an automatic DTO.

## 25. `createNativeQuery(sql, ResultClass.class)` Is Not Equivalent to ConstructorResult

A common misconception:

```java
em.createNativeQuery(sql, OrderSummaryDto.class);
```

expecting JPA to inspect the four columns and automatically call the `(Long,String,BigDecimal,String)` constructor.

In traditional JPA, the `createNativeQuery(sql, resultClass)` overload is specifically meant for when `resultClass` is an **entity class**. Direct mapping to a non-entity DTO via this overload may depend on the Jakarta Persistence version and provider.

For this problem, the explicit metadata-mapping path is:

```java
em.createNativeQuery(sql, "OrderSummaryMapping");
```

with the corresponding `@ConstructorResult(targetClass = OrderSummaryDto.class, ...)`.

Do not rely on automatic constructor binding from `resultClass` provided by a specific Hibernate version if your goal is a portable `ConstructorResult` example.

## 26. Native SQL with Parameters

Example selecting only PAID orders:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?;
```

Java:

```java
Query query = em.createNativeQuery(
    sql,
    "OrderSummaryMapping"
);

query.setParameter(1, "PAID");

List<OrderSummaryDto> results = ((List<?>) query.getResultList())
    .stream()
    .map(OrderSummaryDto.class::cast)
    .toList();
```

Here `?` is a placeholder in native SQL, and `setParameter(1, ...)` binds the **first positional parameter** per the JPA API.

### Why Use Positional Parameters in Portable Examples?

Under standard JPA scope, support for **named parameters in native SQL** is not guaranteed uniformly across every provider. Hibernate often supports native `:status` syntax:

```sql
WHERE o.status = :status
```

and:

```java
query.setParameter("status", "PAID");
```

but that should be treated as a feature of the target provider/framework, not automatically assumed portable across all JPA implementations.

In JPQL queries, `:status` named parameters are a standard, widely supported feature. Distinguish **JPQL parameters from native SQL binding syntax**.

### Never Concatenate Input into SQL

Wrong:

```java
String sql =
    "select ... where o.order_code = '" + input + "'";
```

Right:

```java
String sql =
    "select ... where o.order_code = ?";

query.setParameter(1, input);
```

For values, parameter binding ensures the input is treated as **data**, not as a new SQL syntax fragment.

## 27. Native SQL with Enums Requires Attention to Column Type

The entity in our example maps `status` as a `String` with SQL column `VARCHAR`. When using native SQL:

```sql
WHERE o.status = ?
```

you can bind:

```java
query.setParameter(1, "PAID");
```

If another entity uses `@Enumerated(EnumType.STRING)` and a JPQL parameter has an enum type, the JPA provider knows the enum mapping. However, **native SQL operates directly on SQL columns**, so how enums bind can depend on the provider, JDBC, and column type.

For example, with a PostgreSQL custom enum type, binding `"PAID"` as VARCHAR sometimes requires an explicit cast or custom binding mechanism. Do not assume `setParameter(1, OrderStatus.PAID)` behaves identically on every database if native SQL expects a vendor-specific SQL type.

To keep behavior predictable:

- Know the exact SQL column type.
- Convert domain values into an accepted database representation.
- Use parameter binding, never string concatenation.
- If custom SQL types exist, provider-specific binding/casts may be needed and should be verified in the actual environment.

## 28. ConstructorResult with Date/Time Filters

Example filtering orders created within a range:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.created_at >= ?
  AND o.created_at < ?
ORDER BY o.created_at DESC, o.id DESC;
```

Java:

```java
LocalDateTime start =
    LocalDateTime.of(2026, 1, 1, 0, 0);

LocalDateTime end =
    LocalDateTime.of(2026, 2, 1, 0, 0);

Query q = em.createNativeQuery(sql, "OrderSummaryMapping");

q.setParameter(1, start);
q.setParameter(2, end);
```

If the driver/provider supports `LocalDateTime` for `TIMESTAMP` columns, this can work as expected. With legacy JDBC or certain SQL dialects, `java.sql.Timestamp.valueOf(start)` or an equivalent binding approach may be required.

Distinguish between:

- Temporal parameters in the WHERE predicate: used for filtering.
- Temporal columns in SELECT: if included in the DTO, they require an alias and `@ColumnResult` with a matching type.
- Time boundaries: half-open intervals `[start, end)` help prevent overlapping days across pages or reports.
- Timezones: `LocalDateTime` carries no timezone; a UTC-based system must define how inputs are converted.

**`@ConstructorResult` does not automatically fix timezone offsets or SQL precision differences.**

## 29. Including Temporal Columns in the DTO

If you want to add `createdAt`:

```java
public record OrderSummaryWithDateDto(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount,
    String customerName,
    LocalDateTime createdAt
) {}
```

SQL:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name,
    o.created_at AS created_at
...
```

Illustrative mapping:

```java
@ConstructorResult(
    targetClass = OrderSummaryWithDateDto.class,
    columns = {
        @ColumnResult(name = "order_id", type = Long.class),
        @ColumnResult(name = "order_code", type = String.class),
        @ColumnResult(name = "total_amount", type = BigDecimal.class),
        @ColumnResult(name = "customer_name", type = String.class),
        @ColumnResult(name = "created_at", type = LocalDateTime.class)
    }
)
```

Choose `LocalDateTime` when supported by the mapping and driver. If the provider returns `Timestamp` and does not automatically convert to `LocalDateTime`, you can have the DTO accept `Timestamp` and convert explicitly:

```java
LocalDateTime value = timestamp.toLocalDateTime();
```

Do not try to fix every date type issue with unchecked casts. Inspect the JDBC metadata and JPA provider version.

## 30. Paginating Native Queries Returning DTOs

A report can return many rows. JPA `Query` supports:

```java
Query q = em.createNativeQuery(
    sql,
    "OrderSummaryMapping"
);

q.setFirstResult(40);
q.setMaxResults(20);

List<OrderSummaryDto> page = ((List<?>) q.getResultList())
    .stream()
    .map(OrderSummaryDto.class::cast)
    .toList();
```

`setFirstResult(40)` skips the first 40 results, and `setMaxResults(20)` fetches at most the next 20 results. The provider/dialect translates this into the appropriate SQL pagination mechanism.

### Deterministic Ordering Is Required

The SQL should include:

```sql
ORDER BY o.created_at DESC, o.id DESC
```

If you only order by `created_at`, rows with identical timestamps can shift positions between pagination calls. Adding the ID as a tie-breaker makes ordering more predictable.

### Count Queries Are a Separate Concern

If the API needs `totalElements`, execute a count query:

```sql
SELECT COUNT(*)
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?;
```

Do not reuse the four-column `OrderSummaryMapping` for a query that only returns COUNT. Use a scalar native result or a separate single-field mapping.

Also do not expect the first page of DTOs to reveal the total number of rows across the database. Pagination and counting are two separate requirements.

## 31. Native COUNT Results Are Usually `Number`

A counting example:

```java
Query countQuery = em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_orders WHERE status = ?"
);

countQuery.setParameter(1, "PAID");

Object raw = countQuery.getSingleResult();

long total = ((Number) raw).longValue();
```

This is a scalar example without `ConstructorResult` because only a single number is needed.

When `COUNT(*)` returns a very large value, check the bounds of `long` and the actual type returned by the provider. `Number.longValue()` can lose data if a numeric value exceeds the `Long` range.

If you need a `StatisticsDto` because the query returns multiple metrics, `ConstructorResult` is helpful again:

```sql
SELECT
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM purchase_orders;
```

with mapping:

```java
@ConstructorResult(
    targetClass = StatisticsDto.class,
    columns = {
        @ColumnResult(name = "order_count", type = Long.class),
        @ColumnResult(name = "revenue", type = BigDecimal.class)
    }
)
```

`StatisticsDto` is a hypothetical DTO with a `(Long, BigDecimal)` constructor that handles NULL revenue when the table is empty.

## 32. When to Use Native SQL for CTEs or Window Functions

A reporting requirement: retrieve each customer's latest order.

In PostgreSQL or another database supporting window functions, you can write:

```sql
WITH ranked_orders AS (
    SELECT
        o.id,
        o.order_code,
        o.total_amount,
        o.customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.created_at DESC, o.id DESC
        ) AS row_num
    FROM purchase_orders o
)
SELECT
    r.id AS order_id,
    r.order_code AS order_code,
    r.total_amount AS total_amount,
    c.display_name AS customer_name
FROM ranked_orders r
JOIN customers c ON c.id = r.customer_id
WHERE r.row_num = 1;
```

This query is not traditional portable JPQL because it uses a CTE and window function; that is a solid reason to use **native SQL**.

Notably, even though the query uses a complex CTE, **its final four aliases still match OrderSummaryMapping**:

- `order_id`;
- `order_code`;
- `total_amount`;
- `customer_name`.

Therefore, the existing mapping can be reused:

```java
Query q = em.createNativeQuery(
    rankedSql,
    "OrderSummaryMapping"
);
```

**ConstructorResult does not care whether the inner SQL uses CTEs, JOINs, or window functions**. It only needs the final output to have the declared columns and types.

However, the ability to run CTEs/window functions depends on the target database and SQL dialect. A portable result mapping does not make the native SQL itself portable.

## 33. DTOs for `CASE WHEN` Results

A report may return a computed column:

```sql
SELECT
    o.id AS order_id,
    CASE
        WHEN o.total_amount >= 1000000 THEN 'HIGH'
        ELSE 'NORMAL'
    END AS amount_band
FROM purchase_orders o;
```

DTO:

```java
public record OrderBandDto(Long orderId, String amountBand) {}
```

Mapping:

```java
@ConstructorResult(
    targetClass = OrderBandDto.class,
    columns = {
        @ColumnResult(name = "order_id", type = Long.class),
        @ColumnResult(name = "amount_band", type = String.class)
    }
)
```

JPA reads the **final value of the SQL expression**, regardless of whether it is a physical column or a `CASE` result. All that matters are a matching alias and compatible type.

If you want a Java enum:

```java
public enum AmountBand { HIGH, NORMAL }
```

do not assume the provider will convert an SQL string `"HIGH"` to `AmountBand.HIGH` inside `ConstructorResult` in every environment. You can:

- Have the DTO accept a `String` and provide a method to parse it to the enum.
- Map explicitly in the service layer.
- Use a provider-specific converter/type mechanism if standardized across the project.

## 34. DTOs with Custom Value Objects

Suppose the domain has:

```java
public record OrderCode(String value) {
    public OrderCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order code required");
        }
    }
}
```

The native result set returns the `order_code` column as VARCHAR. A `ConstructorResult` targeting a DTO that directly expects `OrderCode` **is not guaranteed** to work because SQL scalars typically come back as `String` rather than automatically instantiating value objects.

A predictable approach:

```java
public record RawOrderDto(Long id, String orderCode) {
    public OrderCode codeValue() {
        return new OrderCode(orderCode);
    }
}
```

or construct the domain-oriented object in the service:

```java
RawOrderDto row = ...;
OrderCode code = new OrderCode(row.orderCode());
```

When heavy custom mapping is required, provider-specific result transformers or dedicated mappers can be used. However, be clear that this is an extension outside the portable `ConstructorResult` contract.

## 35. Mapping Booleans and Vendor-Specific Expressions

An SQL query:

```sql
SELECT
    c.id AS customer_id,
    (c.region = 'HCM') AS local_customer
FROM customers c;
```

can return an SQL BOOLEAN in PostgreSQL. A DTO accepting `Boolean` is usually reasonable:

```java
public record CustomerFlagDto(Long customerId, Boolean localCustomer) {}
```

Mapping:

```java
@ConstructorResult(
    targetClass = CustomerFlagDto.class,
    columns = {
        @ColumnResult(name = "customer_id", type = Long.class),
        @ColumnResult(name = "local_customer", type = Boolean.class)
    }
)
```

However, some databases do not support boolean expressions in the same way and may return `0/1`, `CHAR`, or vendor-specific types. In that case, choose the SQL expression/CAST and Java type to match the database rather than setting `Boolean.class` and assuming JPA converts every representation into a boolean.

This highlights three separate concerns:

- **DTO mapping**: alias names and target Java types.
- **SQL dialect**: whether the expression is valid and what SQL type it produces.
- **JDBC/provider conversion**: which types can actually be converted.

## 36. Distinguishing Zero Rows from NULL Columns

Two situations:

**No rows match the query:**

```java
List<?> rows = query.getResultList();

if (rows.isEmpty()) {
    // No DTOs.
}
```

**One row exists, but a column is NULL:**

```text
order_id = 100
order_code = "PO-100"
total_amount = 999000
customer_name = NULL
```

In the second situation, JPA still attempts to instantiate a DTO; only the `customerName` constructor argument is null. If the constructor rejects null, the query can fail.

`getSingleResult()` has different semantics:

```java
Object value = query.getSingleResult();
```

If there are no rows, JPA typically throws `NoResultException`; if there is more than one row, it can throw `NonUniqueResultException`. Do not confuse `NoResultException` with a missing column or constructor mapping error.

A `SELECT COUNT(*)` report normally returns one row with a value of 0 even when the table is empty. A `GROUP BY` report on an empty table may return **0 rows**. Results should be understood in terms of SQL behavior, not only the mapping API.

## 37. Mappings Do Not Automatically “Truncate” to Match SELECT

Suppose a mapping requires four columns:

```text
order_id, order_code, total_amount, customer_name
```

But a method changes the SQL to:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code
FROM purchase_orders o;
```

When continuing to call:

```java
em.createNativeQuery(sql, "OrderSummaryMapping")
```

the provider will look for columns missing from the result set. Errors may surface when reading rows, instantiating DTOs, or preparing the mapping, depending on the provider.

Do not assume JPA takes two columns and passes `null` for the remaining two constructor parameters. **The mapping contract declares four columns; the SQL must return all four.**

If you have two report shapes, register two different mappings or change the DTO design.

## 38. A Single Mapping Can Be Reused Across Multiple SQL Queries

Two different SQL queries sharing the same aliases and types:

```sql
-- SQL A: all orders
SELECT o.id AS order_id,
       o.order_code AS order_code,
       o.total_amount AS total_amount,
       c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
```

```sql
-- SQL B: only high-total orders
SELECT o.id AS order_id,
       o.order_code AS order_code,
       o.total_amount AS total_amount,
       c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.total_amount > ?;
```

can share:

```java
em.createNativeQuery(sqlA, "OrderSummaryMapping");
em.createNativeQuery(sqlB, "OrderSummaryMapping");
```

as long as each SQL statement returns the exact column names and types. A mapping can be viewed as a **small result-set schema at the Java layer**.

However, if two queries have different business meanings despite sharing a shape, name the repository/service methods clearly; identical mappings do not turn two distinct reports into one use case.

## 39. When Nested DTO Mapping Is Needed

Suppose you want:

```java
public record CustomerDto(Long id, String name) {}

public record OrderDto(
    Long id,
    String code,
    CustomerDto customer
) {}
```

The native SELECT returns flat columns:

```text
order_id, order_code, customer_id, customer_name
```

`@ConstructorResult` primarily describes taking column values and calling **a single constructor**. Do not assume it will automatically group the two customer columns into a nested `CustomerDto` before calling `OrderDto`.

A clear approach is a flat DTO:

```java
public record FlatOrderDto(
    Long orderId,
    String orderCode,
    Long customerId,
    String customerName
) {
    public OrderDto toNested() {
        return new OrderDto(
            orderId,
            orderCode,
            new CustomerDto(customerId, customerName)
        );
    }
}
```

Register the `ConstructorResult` for `FlatOrderDto`, then map with `toNested()` in the service. This cleanly separates:

- the **SQL row → flat DTO** mapping layer;
- the **API/domain response graph** assembly layer.

It also avoids object graph duplication issues when native SQL JOINs cause the same customer to appear across multiple rows.

## 40. Building Nested Child DTO Lists from Multiple JOIN Rows

One order has many lines, SQL:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    l.id AS line_id,
    l.quantity AS quantity
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
ORDER BY o.id, l.id;
```

Each row represents **an order–line pair**, not an `OrderDto` containing a list of lines.

If you use `ConstructorResult` with a flat DTO:

```java
public record OrderLineRowDto(
    Long orderId,
    String orderCode,
    Long lineId,
    Integer quantity
) {}
```

JPA will create **one OrderLineRowDto per SQL row**. Then the service can group by `orderId` to build a nested structure:

```java
Map<Long, List<OrderLineRowDto>> byOrderId =
    rows.stream().collect(
        Collectors.groupingBy(
            OrderLineRowDto::orderId,
            LinkedHashMap::new,
            Collectors.toList()
        )
    );
```

This snippet assumes `rows` is `List<OrderLineRowDto>`, with imports for `java.util.*` and `java.util.stream.Collectors`.

**`ConstructorResult` is not a framework for assembling nested collections from SQL rows.** If you need full aggregate entities with relationships, consider appropriate entity mappings/fetch plans; if you need response DTOs, grouping in the service layer is usually more transparent.

## 41. ConstructorResult and SQL `SELECT *`

A statement like:

```sql
SELECT * FROM purchase_orders;
```

has major drawbacks when used with DTO constructor mapping:

- The result depends on whatever columns currently exist in the schema.
- Adding a JOIN to another table can introduce column name collisions.
- Column renames can silently alter labels.
- It loads more columns than the DTO actually needs.
- The result mapping becomes hard to read when the query does not explicitly list each field's alias.

Prefer:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    ...
```

with an explicit column list. The ellipsis `...` here is only illustrative; an executable SQL statement must have a complete, valid column list.

A report DTO is a stable contract; `SELECT *` unnecessarily couples that contract to every schema detail.

## 42. Spring Data JPA and ConstructorResult

In Spring Data JPA, `JpaRepository` helps manage entities. For native SQL returning DTOs via `@SqlResultSetMapping`, a clear and controllable approach is a **custom repository implementation** backed by `EntityManager`.

Example interface:

```java
public interface OrderReportRepository {
    List<OrderSummaryDto> findPaidSummaries(int limit);
}
```

Implementation:

```java
@Repository
public class OrderReportRepositoryImpl
        implements OrderReportRepository {

    @PersistenceContext
    private EntityManager em;

    @Override
    @Transactional(readOnly = true)
    public List<OrderSummaryDto> findPaidSummaries(int limit) {
        if (limit <= 0 || limit > 500) {
            throw new IllegalArgumentException("Invalid limit");
        }

        String sql = """
            SELECT
                o.id AS order_id,
                o.order_code AS order_code,
                o.total_amount AS total_amount,
                c.display_name AS customer_name
            FROM purchase_orders o
            JOIN customers c ON c.id = o.customer_id
            WHERE o.status = ?
            ORDER BY o.id DESC
            """;

        Query query = em.createNativeQuery(
            sql,
            "OrderSummaryMapping"
        );

        query.setParameter(1, "PAID");
        query.setMaxResults(limit);

        List<?> values = query.getResultList();

        return values.stream()
            .map(OrderSummaryDto.class::cast)
            .toList();
    }
}
```

This snippet assumes imports for Jakarta Persistence, Spring `@Repository`/`@Transactional`, and the DTO. It explicitly shows the mapping name, SQL, and how DTOs are retrieved.

### Why Not Always Use `@Query(nativeQuery = true)` Returning a DTO Class?

Spring Data JPA supports several projection mechanisms: interface-based projections, DTO constructors, native query mappings, and varying capabilities across versions. Returning interface projections via SQL aliases is convenient in some cases; some versions also support specifying result set mappings from repository annotations. However, you should not assume:

```java
@Query(value = "SELECT ...", nativeQuery = true)
List<OrderSummaryDto> findReport();
```

will always instantiate any DTO class automatically without appropriate mapping or constructor support.

**When the lesson's focus is standard JPA ConstructorResult**, a custom repository calling `createNativeQuery(sql, mappingName)` makes the contract explicit. If a project uses dedicated Spring Data annotations to reference an SQL result set mapping, verify against the project's exact Spring Data JPA version rather than copying syntax from another version.

## 43. Spring Data Interface Projections Are a Different Option

An interface projection:

```java
public interface OrderSummaryView {
    Long getOrderId();
    String getOrderCode();
    BigDecimal getTotalAmount();
    String getCustomerName();
}
```

along with a repository native query using matching aliases can be mapped by Spring Data through a proxy using the framework's projection mechanism, for example:

```java
@Query(value = """
    SELECT
        o.id AS orderId,
        o.order_code AS orderCode,
        o.total_amount AS totalAmount,
        c.display_name AS customerName
    FROM purchase_orders o
    JOIN customers c ON c.id = o.customer_id
    """, nativeQuery = true)
List<OrderSummaryView> listViews();
```

This is a **Spring Data projection**, not JPA `@ConstructorResult`. How aliases map to getters, JDBC/provider versions, and boolean/enum/numeric conversions can differ.

Comparison:

| Approach | Primary contract | Real DTO instance? | Characteristics |
|---|---|---|---|
| `@ConstructorResult` | Jakarta Persistence | Yes, created via constructor | Explicit alias/order/type mapping |
| Spring Data interface projection | Spring Data | Usually a proxy implementing the interface | Fewer annotations, depends on Spring Data |
| `SELECT NEW` in JPQL | JPQL/JPA | Yes | Not native SQL |
| Manual `Object[]` mapping | Java code | Yes if constructed manually | Flexible but prone to positional mistakes |
| Provider result transformer | Provider API | Depends on configuration | Powerful but less portable |

Choose the approach that fits your stack and maintenance needs; do not call all of these techniques `ConstructorResult`.

## 44. Comparison with JPQL Constructor Expressions

In JPQL:

```jpql
SELECT NEW com.example.orders.dto.OrderSummaryDto(
    o.id,
    o.orderCode,
    o.totalAmount,
    c.displayName
)
FROM PurchaseOrder o
JOIN o.customer c
```

JPA recognizes entity mappings and invokes the DTO constructor from the expressions in `SELECT NEW`.

In native SQL:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
```

DTO mapping is configured with `@SqlResultSetMapping + @ConstructorResult`.

| Aspect | JPQL SELECT NEW | Native SQL ConstructorResult |
|---|---|---|
| Query syntax | Java entity/property | SQL table/column |
| Where DTO is specified | Inside the JPQL string | In mapping metadata |
| Source of constructor arguments | Expressions in `SELECT NEW` order | `@ColumnResult` in declaration order |
| Can it use SQL CTEs/window functions? | Not in traditional standard JPQL | Yes, if the database supports them |
| Portability across databases | Usually better | SQL depends on the database |
| Separate SQL aliases required for ColumnResult? | No | Yes, or matching labels |
| Is the DTO managed? | No, when targeting a plain DTO | No, when targeting a plain DTO |

If JPQL already expresses the query clearly and runs efficiently, there is no reason to rewrite it as native SQL just to use `ConstructorResult`. Native SQL should be chosen when there is an actual SQL-level requirement.

## 45. Common Mapping Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `Unknown SqlResultSetMapping` / mapping not found | Wrong mapping name or annotation not scanned | Check entity metadata, persistence unit, and mapping name |
| Column label not found | Missing SQL alias or alias differs from `@ColumnResult.name` | Add proper aliases, avoid `SELECT *` |
| Constructor not found | Mismatched argument count, order, or types | Align DTO signature with columns |
| `ClassCastException` when reading results | Mapping returns `Object[]`/scalar instead of the expected DTO | Check number of mapping components and mapping name |
| `BigInteger` vs `Long` mismatch | JDBC/provider returns a different type for native count | Declare an appropriate `type`, verify SQL/driver |
| Null passed to primitive constructor parameter | LEFT JOIN/aggregate returns NULL | Use wrapper types or `COALESCE` in SQL |
| SQL has `COUNT(*)` but DTO expects `Integer` | Incompatible numeric type/range | Use `Long`/`Number` and guard against overflow |
| SQL alias has different letter casing | Database folds identifiers or quoted alias differs | Standardize aliases and mappings |
| Two tables both have unaliased `id` | Ambiguous column label | Use `order_id`, `customer_id` |
| Java record fails constructor resolution | Canonical constructor signature mismatch | Check order/types and provider version |
| Query does not return expected `customerName` | JOIN/WHERE/LEFT JOIN semantic mismatch | Inspect SQL logic, not just the mapping |
| `SUM` is multiplied several times | To-many JOIN multiplies rows | Fix the aggregate query |
| DTO receives data but edits are not persisted | DTO is not a managed entity | Update via managed entity or explicit command |
| Spring Data does not convert to DTO class | Projection mapping not configured properly | Use `EntityManager` + `ConstructorResult` or an appropriate projection mechanism |
| SQL fails on another database | Dialect-specific native SQL | Check portability, branch by dialect if needed |
| New mapping has no effect | Modified annotation but runtime metadata not rebuilt/redeployed | Properly restart/redeploy the application |
| Native `:name` parameter rejected | Provider does not support named native bind | Use portable positional binding |
| DTO has wrong temporal values | Timezone/precision/JDBC type mismatch | Standardize temporal policy and verify mapping |
| Paginated query rows shift order | Missing deterministic `ORDER BY` | Add a unique key as tie-breaker |
| Lost NULL distinction when defaulting to 0 | `COALESCE` hides business meaning | Distinguish unknown/absent from actual zero |

ConstructorResult errors typically surface **when the query is executed and rows are materialized**, not necessarily when `createNativeQuery()` is called. Stack traces may be wrapped by Hibernate/EclipseLink in a `PersistenceException` or related reflection/JDBC exception.

## 46. Separating SQL Errors from DTO Mapping Errors

Two distinct categories of issues should be separated.

**Database/SQL errors:**

- Wrong table or column name.
- Incorrect CTE/window function syntax for the dialect.
- Missing SELECT privilege.
- Parameter incompatible with SQL type.
- SQL timeout or database unavailable.

**Constructor/result mapping errors:**

- Result set mapping name not found.
- SQL does not return a declared alias.
- Wrong number or order of `ColumnResult` entries.
- Java type does not match the constructor.
- Constructor throws a validation exception.
- Mapping mixes entity and scalar results while code casts every row to a DTO.

An SQL statement running cleanly in a DB console does not prove `@ConstructorResult` is valid. Conversely, valid mapping metadata does not prove the SQL computes revenue accurately.

When diagnosing issues, inspect **SQL columns/aliases**, **JDBC values/types**, and **DTO constructor signature** separately.

## 47. Testing Strategy for the Mapping Contract

An application can maintain integration tests running against a test database matching production. Worthwhile scenarios to test:

1. SQL returns the exact aliases declared in `ColumnResult`.
2. A complete row maps to a DTO with accurate fields.
3. Zero matching rows returns an empty list.
4. NULL values from a LEFT JOIN are handled by the DTO according to policy.
5. Large `COUNT` values preserve numeric type and range.
6. `SUM/AVG` preserve expected precision/scale.
7. Record constructors work on the target provider/version.
8. Queries using CTEs/window functions execute on the target database.
9. Pagination maintains deterministic order.
10. Queries use SQL parameters instead of concatenating user data.
11. Column or alias changes cause clear test failures.
12. One-to-many JOIN scenarios do not multiply aggregated figures.

A conceptual example:

```java
@Test
void nativeReportMapsColumnsIntoDto() {
    List<OrderSummaryDto> result = reportRepository.findPaidSummaries(20);

    assertFalse(result.isEmpty());

    OrderSummaryDto first = result.get(0);

    assertNotNull(first.getOrderId());
    assertNotNull(first.getOrderCode());
    assertNotNull(first.getTotalAmount());
}
```

This illustrates a testing direction, **not a standalone runnable test**, since it requires database setup, seed data, the repository, and JUnit imports. Do not use `notNull` assertions to mask genuinely nullable fields that the use case must handle.

## 48. Security Considerations for Native SQL Returning DTOs

Mapping to a DTO reduces the risk of **accidentally exposing extra entity fields**, but it does not make a query secure on its own.

Example with multi-tenant data (extended schema with an added `tenant_id` column):

```sql
SELECT
    o.id AS order_id,
    o.order_code AS order_code,
    o.total_amount AS total_amount,
    c.display_name AS customer_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.tenant_id = ?;
```

In code:

```java
query.setParameter(1, authenticatedTenantId);
```

The tenant ID value must come from a **trusted context**, not merely from a field sent by the client. Other risks include:

- Queries missing authorization predicates.
- Tenant WHERE filter applied to only one table while joining data from another tenant.
- Dynamic `ORDER BY` concatenated directly from request input.
- SQL bind logging recording sensitive customer data.
- Returning the entire report without row limits.
- Granting overly broad SELECT privileges to database credentials.
- Queries pulling personal data that the DTO should not expose.

### Parameters Do Not Replace Column Names, Table Names, or SQL Operators

Do not write:

```sql
ORDER BY ?
```

and bind a string like `"created_at"` expecting the database to treat it as a column name. A bind marker represents a **value**, not an SQL identifier.

If clients can choose a sort field, use a whitelist:

```java
String orderBy = switch (sortField) {
    case "createdAt" -> "o.created_at";
    case "totalAmount" -> "o.total_amount";
    default -> throw new IllegalArgumentException("Invalid sort");
};

String direction = descending ? " DESC" : " ASC";

String sql = baseSql + " ORDER BY " + orderBy + direction + ", o.id DESC";
```

Only concatenate **server-defined constant SQL fragments**, never raw untrusted strings from the client.

## 49. Observing Actual SQL and Data Types

In Spring Boot / Hibernate 6, SQL logging can be enabled in development environments:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Notes:

- Bind logging can expose emails, order codes, customer names, tokens, and sensitive data.
- Do not enable `TRACE` carelessly in production.
- SQL logs show the generated SQL statement, but do not prove the constructor result mapped fields properly.
- Inspect the DTO values after query execution to catch alias/type mistakes.
- The SQL query may be executed differently by the database optimizer than expected; inspect execution plans when tuning performance.

For large datasets, monitor:

- number of rows read;
- total bytes transferred;
- query duration;
- number of DTOs instantiated;
- memory consumption;
- loading of unused columns;
- appropriate indexes for WHERE/JOIN/ORDER BY.

`ConstructorResult` reduces Java-side conversion code, but **does not optimize an SQL query missing indexes or using faulty JOINs**.

## 50. Should `@ConstructorResult` Be Used for Every Native Query?

Not necessarily. Weigh options according to the need:

| Requirement | Usually suitable approach |
|---|---|
| A single value, e.g., COUNT | Scalar native query |
| A few columns, one stable DTO | `@ConstructorResult` |
| Full entity for updates | Entity mapping / managed entity |
| Entity plus auxiliary scalar | `@EntityResult + @ColumnResult` if needed |
| Getter-based projection in Spring Data | Interface projection if supported by stack |
| JPQL expresses it clearly and sufficiently | `SELECT NEW ...` or Criteria `construct` |
| Highly dynamic native SQL with many optional column sets | Custom mapper or multiple explicit mappings |
| Complex JSON/ARRAY/vendor-specific types | Provider-specific type mapping or adapter |
| Object graph with nested collections | Row DTO grouped/mapped in service, or suitable entity strategy |
| SQL using CTEs/window functions with flat output | Native SQL + `ConstructorResult` fits very well |

A balanced view: `ConstructorResult` establishes an explicit metadata mapping contract, ideal for **stable result sets**. If the SQL projection changes per request with dozens of column combinations, forcing everything into a fixed constructor can lead to an awkward design.

## 51. Workflow for Implementing a Native Report with ConstructorResult

**Step 1 — Define the use case.** Which fields does the report return? Does each row represent an order, a customer, or an aggregate group?

**Step 2 — Choose Java types.** Determine `Long`, `String`, `BigDecimal`, `LocalDateTime`, and nullability.

**Step 3 — Write the DTO.** Choose a public constructor or record canonical constructor with the exact parameter order.

**Step 4 — Write the SQL.** Select exact columns, JOINs, aggregates, and WHERE clauses; assign unique, clear aliases.

**Step 5 — Register the mapping.** Declare `@SqlResultSetMapping(name=...)` with a `@ConstructorResult` targeting the DTO.

**Step 6 — Declare `@ColumnResult` entries.** Keep aliases, constructor order, and required types aligned.

**Step 7 — Place the mapping on a scanned managed class.** Ensure the entity holding the annotation belongs to the persistence unit.

**Step 8 — Execute the query.** Use `createNativeQuery(sql, mappingName)` or a named native query with `resultSetMapping`.

**Step 9 — Bind parameters.** Never concatenate user input into SQL; check provider support for native parameters.

**Step 10 — Handle results.** Receive the DTO list and handle empty results and nullable fields.

**Step 11 — Bound the data.** Apply pagination, deterministic `ORDER BY`, and a separate count query if needed.

**Step 12 — Verify against real data.** Check SQL aliases, JDBC types, numeric precision, aggregate semantics, and results on the target database.

Flow diagram:

```mermaid
flowchart TD
    A[Choose report fields] --> B[Create DTO constructor]
    B --> C[Write native SQL with explicit aliases]
    C --> D[Register SqlResultSetMapping]
    D --> E[Align ConstructorResult and ColumnResult order and types]
    E --> F[createNativeQuery SQL + mappingName]
    F --> G[Bind parameters and execute]
    G --> H{Mapping succeeded?}
    H -->|Yes| I[List of DTOs]
    H -->|No| J[Check aliases, constructor, JDBC types, NULLs]
    J --> C
```

## 52. Practice Exercises

### Exercise 1: Minimal Two-Column DTO

Requirement: return order ID and order code.

DTO:

```java
public record OrderCodeDto(Long id, String code) {}
```

Mapping:

```java
@SqlResultSetMapping(
    name = "OrderCodeMapping",
    classes = @ConstructorResult(
        targetClass = OrderCodeDto.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_code", type = String.class)
        }
    )
)
```

SQL:

```sql
SELECT id AS order_id, order_code AS order_code
FROM purchase_orders;
```

### Exercise 2: Revenue Report by Region

DTO:

```java
public record RegionRevenueDto(
    String region,
    BigDecimal revenue
) {}
```

SQL:

```sql
SELECT
    c.region AS region,
    SUM(o.total_amount) AS revenue
FROM customers c
JOIN purchase_orders o ON o.customer_id = c.id
GROUP BY c.region;
```

The mapping has two `@ColumnResult` entries: `region`/`String` and `revenue`/`BigDecimal`. If a region may have no orders, review JOIN vs LEFT JOIN semantics and `SUM` nullability.

### Exercise 3: Count Customers Without Orders

SQL:

```sql
SELECT
    COUNT(*) AS customer_count
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM purchase_orders o
    WHERE o.customer_id = c.id
);
```

If only a single count is needed, a scalar native result is sufficient. If the report adds more columns such as `region` and `customer_count`, `ConstructorResult` is clearer.

### Exercise 4: Record with Mismatched Constructor Order

DTO:

```java
public record AmountDto(
    BigDecimal amount,
    Long orderId
) {}
```

Wrong mapping:

```java
columns = {
    @ColumnResult(name = "order_id", type = Long.class),
    @ColumnResult(name = "total_amount", type = BigDecimal.class)
}
```

**Answer:** Reorder `ColumnResult` so `total_amount` comes first and `order_id` second; or change the DTO component order if the DTO contract allows it. Do not merely change the SELECT order while leaving the mapping wrong.

### Exercise 5: COUNT Returns BigInteger in One Environment

The DTO accepts `Long count`, but the provider does not convert automatically.

**Answer:** Check the JDBC/provider type; specify `@ColumnResult(type=Long.class)` if supported; or have the DTO accept an appropriate numeric type and convert safely while checking for overflow. Do not blindly cast `(Long) raw`.

### Exercise 6: Query Uses a CTE but the DTO Fails on a Column

The final SQL returns `o.id AS id` while the mapping expects `order_id`.

**Answer:** Fix the final SQL alias to `order_id` or intentionally update the mapping. Internal CTE aliases are not necessarily the aliases of the **final result set**.

### Exercise 7: Order Report with Multiple Currencies

An SQL table has `total_amount` values in different currencies.

**Answer:** `ConstructorResult` does not normalize currencies. The DTO should also carry the currency code, or the query must convert amounts according to exchange rates and business rules. Simply using `BigDecimal` is not enough to make monetary amounts comparable.

### Exercise 8: API Returns Order List with Line Counts

If native SQL JOINs multiple lines, each order can appear multiple times.

**Answer:** Clearly define whether each row represents an order or an order-line. If the DTO must have one row per order, use `GROUP BY`/aggregates or separate queries; if the DTO is per line, group in the service layer when building a nested response.

---

## 53. Key Takeaways

1. **`@SqlResultSetMapping` registers a named native SQL result mapping** in the persistence unit.
2. **`@ConstructorResult` instantiates DTOs via constructor**, without turning plain DTOs into managed entities.
3. **`@ColumnResult.name` must match a column/alias in the SQL result set**; explicit aliases are the least error-prone approach.
4. **The order of `@ColumnResult` entries defines constructor parameter order**, rather than matching DTO field names.
5. **`@ColumnResult.type` guides the Java type**, though it still relies on JDBC/provider conversion support.
6. **Numeric aggregates, temporal types, enums, CASE, and NULLs require careful type and semantic handling**.
7. **A single mapping can be reused across different SQL queries** if their final outputs return the same column names and types.
8. **Queries joining multiple tables and returning multiple rows do not automatically become nested object graphs**; `ConstructorResult` creates one DTO per result-set row.
9. **`createNativeQuery(sql, mappingName)` is the explicit usage**, unlike assuming `createNativeQuery(sql, Dto.class)` maps every DTO automatically.
10. **JPQL `SELECT NEW`, Spring Data interface projections, and `ConstructorResult` are distinct mechanisms**.
11. **Bind data instead of concatenating input into native SQL**, and use whitelists for dynamic SQL syntax parts.
12. **Native SQL is database-dependent**, even when `ConstructorResult` metadata is standard JPA.
13. **DTOs hold read-only data**, have no dirty checking, and modifying them does not trigger automatic UPDATEs.
14. **SQL aggregate and JOIN correctness must still be ensured**; `ConstructorResult` cannot fix wrong numbers.
15. **Prefer DTOs/reports with stable shapes**, managing aliases as an engineering contract.

## 54. Summary

When a native SQL query returns a set of columns for display or reporting, `@ConstructorResult` moves data from the JDBC result set into a meaningful DTO without scattering `Object[]` casts across the codebase.

The core idea fits into three parts:

**DTO:**

```java
public record OrderSummaryDto(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount,
    String customerName
) {}
```

**Mapping:**

```java
@SqlResultSetMapping(
    name = "OrderSummaryMapping",
    classes = @ConstructorResult(
        targetClass = OrderSummaryDto.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_code", type = String.class),
            @ColumnResult(name = "total_amount", type = BigDecimal.class),
            @ColumnResult(name = "customer_name", type = String.class)
        }
    )
)
```

**Native query:**

```java
Query query = em.createNativeQuery(
    """
    SELECT
        o.id AS order_id,
        o.order_code AS order_code,
        o.total_amount AS total_amount,
        c.display_name AS customer_name
    FROM purchase_orders o
    JOIN customers c ON c.id = o.customer_id
    """,
    "OrderSummaryMapping"
);

List<OrderSummaryDto> dtos =
    ((List<?>) query.getResultList()).stream()
        .map(OrderSummaryDto.class::cast)
        .toList();
```

When **SQL aliases**, **`ColumnResult` order**, **Java types**, and the **DTO constructor** are designed consistently, native queries can return well-structured results that are easy to work with and decoupled from entity lifecycles. Above all, remember that **`ConstructorResult` solves data mapping — it does not guarantee business correctness of the SQL, optimize the database, or turn DTOs into managed entities**.
