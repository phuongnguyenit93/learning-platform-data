# @SqlResultSetMapping, ConstructorResult, and Result Type Limitations in Hibernate ORM

## 1. When Native SQL Cannot Automatically Turn Every Row into a DTO

In Hibernate ORM, HQL and the Criteria API usually let you query by entities and mapped Java properties. However, sometimes an application needs raw SQL (native SQL) to leverage PostgreSQL features, analytical queries, CTEs, window functions, or a report tuned directly against the physical schema.

For example, an admin screen wants to display:

| Customer ID | Paid Order Count | Total Revenue |
|---:|---:|---:|
| 10 | 5 | 1,450,000 |
| 20 | 3 | 860,000 |

The SQL might be:

~~~sql
SELECT
    o.customer_id AS customer_id,
    COUNT(*) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_amount
FROM purchase_orders o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
ORDER BY total_amount DESC;
~~~

The database result is not a `PurchaseOrder` entity: each row contains `customer_id`, `order_count`, and `total_amount`, two of which are aggregate results. Thus the query:

~~~java
entityManager.createNativeQuery(sql, PurchaseOrder.class);
~~~

is unsuitable: the SQL does not return enough data to construct a `PurchaseOrder` in a valid state. Meanwhile, a query without a specified mapping:

~~~java
entityManager.createNativeQuery(sql).getResultList();
~~~

usually returns scalar values per JDBC/Hibernate; when multiple columns are returned, each row is typically `Object[]`. The application must know the exact column positions and data types to use it safely.

**`@SqlResultSetMapping`** is Jakarta Persistence's way of declaring a named mapping to tell the provider whether native SQL result rows should become entities, a DTO via constructor, scalars, or a combination of them.

This lesson belongs to the **Native SQL** chapter and focuses on three topics:

1. Declaring and using **`@SqlResultSetMapping`**.
2. Using **`@ConstructorResult`** to construct objects from SQL columns.
3. Understanding **result type limitations**, from aliases, JDBC numerics, nullability, enums, timestamps, UUIDs, and JSON to mixed results and entity lifecycles.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish native queries returning entities, scalars, DTOs, and `Object[]`.
- Declare `@SqlResultSetMapping` with `@ColumnResult`, `@ConstructorResult`, and `@EntityResult`.
- Map SQL alias names to constructor arguments in the right order and types.
- Know when `@FieldResult` is needed to map entity aliases.
- Understand how a managed entity differs from a constructor-created DTO.
- Recognize conversion pitfalls for `BigInteger`/`Long`, `BigDecimal`/`Double`, enums, JSON, UUIDs, and temporal types.
- Use `@NamedNativeQuery` and `EntityManager` with named mappings.
- Write native SQL with safe parameters, pagination, counts, and tenant isolation.
- Test mappings against the actual database/dialect instead of inferring from Java objects.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, and PostgreSQL. Class names in this lesson are conceptually standalone; when applying to a real project, place public classes/records into separate Java files and add appropriate imports, migrations, transactions, and permissions. Conversion examples can vary by JDBC driver, Hibernate version, and SQL type; verify against your target runtime.

## 2. Data Model for the Examples

Suppose the system has customers and purchase orders:

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ PURCHASE_ORDERS : places
    PURCHASE_ORDERS ||--o{ ORDER_ITEMS : contains
    CUSTOMERS {
        bigint id PK
        varchar full_name
        varchar email
    }
    PURCHASE_ORDERS {
        bigint id PK
        bigint tenant_id
        bigint customer_id FK
        varchar status
        numeric total_amount
        timestamptz created_at
        timestamptz deleted_at
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK
        integer quantity
    }
~~~

A condensed `PurchaseOrder` entity:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
}

enum OrderStatus { DRAFT, PAID, CANCELLED }
~~~

Customer:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false)
    private String email;

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getEmail() { return email; }
}
~~~

Note the distinction:

| Java/HQL Model | Physical SQL |
|---|---|
| `PurchaseOrder` | `purchase_orders` |
| `PurchaseOrder.totalAmount` | `total_amount` |
| `PurchaseOrder.createdAt` | `created_at` |
| `PurchaseOrder.customer` | `customer_id` |
| `Customer.fullName` | `full_name` |

Native SQL uses **physical table and column names**, while `EntityResult`/`FieldResult` annotations use **entity classes and mapped Java properties**. Mixing up these two naming systems is the root cause of many `@SqlResultSetMapping` errors.

## 3. Ways to Return Results from Native SQL

There are several options, each fitting a different kind of data:

| Approach | Primary Output | When Appropriate |
|---|---|---|
| `createNativeQuery(sql)` | Scalar or `Object[]` per JDBC/provider | Exploratory queries, few columns, controlled manual mapping |
| `createNativeQuery(sql, Entity.class)` | Entity built by ORM from row | Query returns full columns required for a mapped entity |
| `@SqlResultSetMapping` + `@ColumnResult` | Scalars with desired aliases and types | Few-column reports without needing DTOs |
| `@SqlResultSetMapping` + `@ConstructorResult` | DTO/record created via constructor | Multi-column reports, read models/API responses |
| `@SqlResultSetMapping` + `@EntityResult` | Entity from native query | Need an entity managed by Hibernate |
| Combined `EntityResult`/`ConstructorResult`/`ColumnResult` | Single row holding multiple result parts | Query needs an entity alongside metrics |
| Tuple transformer / RowMapper | Programmatic mapping, usually provider/framework-specific | Dynamic/complex mappings or flexible processing |

No single mechanism automatically converts every SQL type into every Java type. `@SqlResultSetMapping` declares a **static shape** for result rows and must still match the metadata/result types provided by JDBC.

### 3.1. Native Query Without Mapping

~~~java
String sql = """
    SELECT o.customer_id, COUNT(*), SUM(o.total_amount)
    FROM purchase_orders o
    WHERE o.status = 'PAID'
    GROUP BY o.customer_id
    """;

@SuppressWarnings("unchecked")
List<Object[]> rows = entityManager
    .createNativeQuery(sql)
    .getResultList();

for (Object[] row : rows) {
    Object customerId = row[0];
    Object orderCount = row[1];
    Object total = row[2];
}
~~~

When SQL returns multiple columns without a mapping, values appear at indices 0, 1, 2. Runtime types may be `Long`, `Integer`, `BigInteger`, `BigDecimal`, or another driver type depending on the SQL type and provider.

Do not write:

~~~java
Long count = (Long) row[1];
~~~

just because `COUNT` is “conceptually” an integer; verify the runtime-returned type or declare an explicit conversion. A common mistake is `ClassCastException` when SQL/JDBC returns `BigInteger` while code casts directly to `Long`.

### 3.2. Result Type That Is Not an Entity

A native query selecting `COUNT` or `SUM` does not magically create a `PurchaseOrder`. Passing `PurchaseOrder.class` as `resultClass` does not turn an aggregate row into a valid entity. Entity objects require an identifier key and the columns required by Hibernate's mapping.

Similarly, do not assume `createNativeQuery(sql, MyDto.class)` works portably for arbitrary Java DTOs across all JPA versions/providers. If a project needs reliable DTO mapping via JPA metadata, `@ConstructorResult` is an explicit choice.

## 4. `@SqlResultSetMapping` Is a Named Mapping

Minimal example:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
@SqlResultSetMapping(
    name = "OrderCountScalars",
    columns = {
        @ColumnResult(name = "customer_id", type = Long.class),
        @ColumnResult(name = "order_count", type = Long.class)
    }
)
public class PurchaseOrder {
    @Id
    private Long id;
    // Other mapped fields.
}
~~~

Here:

- **`name`:** mapping identifier, e.g., `OrderCountScalars`.
- **`columns`:** list of scalar columns to extract from the `ResultSet`.
- **`@ColumnResult.name`:** label/alias in the SQL result, not necessarily a table column name.
- **`@ColumnResult.type`:** Java type to extract, provided it is compatible with the JDBC value and Hibernate conversion.

SQL:

~~~sql
SELECT
    o.customer_id AS customer_id,
    COUNT(*) AS order_count
FROM purchase_orders o
WHERE o.tenant_id = ?
GROUP BY o.customer_id
ORDER BY customer_id;
~~~

Execution:

~~~java
@SuppressWarnings("unchecked")
List<Object[]> rows = entityManager
    .createNativeQuery(sql, "OrderCountScalars")
    .setParameter(1, authenticatedTenantId)
    .getResultList();
~~~

With two `ColumnResult` entries, a row is normally an `Object[]` with two elements in declared order. With a single scalar result, each row can be a single value without `Object[]`.

### 4.1. Where Are the Annotations Placed?

`@SqlResultSetMapping` is typically declared on an **entity class managed by Jakarta Persistence**, even when the mapping constructs a DTO unrelated to the entity hosting the annotation. It is persistence-unit metadata, not a conversion method attached to one specific SQL string.

For instance, placing `OrderTotalsMapping` on `PurchaseOrder` is just a registration location. A native query in another repository can still reference the mapping by name once that metadata is registered in the same persistence unit.

Do not place `@SqlResultSetMapping` on a plain DTO record and assume Hibernate will scan that record as a managed entity. If the DTO is not a managed type, the annotation metadata may never be registered. Pick an appropriate entity to register the mapping, or use XML mapping configuration if the project uses that approach.

### 4.2. One Entity with Multiple Mappings

~~~java
@Entity
@SqlResultSetMappings({
    @SqlResultSetMapping(
        name = "OrderCountScalars",
        columns = @ColumnResult(name = "order_count",
                                type = Long.class)
    ),
    @SqlResultSetMapping(
        name = "OrderAmountScalars",
        columns = @ColumnResult(name = "total_amount",
                                type = BigDecimal.class)
    )
})
public class PurchaseOrder {
    @Id
    private Long id;
}
~~~

Ensure mapping names are clear and do not collide with other mappings within the persistence unit metadata. On large projects, use namespaced names such as `OrderAnalytics.CustomerTotals` to avoid collisions.

### 4.3. Mapping Is Static, While SQL Can Be Dynamic

`@SqlResultSetMapping` does not dynamically adjust its structure when SELECT adds or drops columns. A three-column constructor mapping expects three corresponding aliases; if a SQL branch omits `total_amount`, the query can fail when reading the `ResultSet`.

`WHERE` conditions can vary dynamically while reusing the mapping, but **the column/alias shape of `SELECT` must remain stable**. If a report has varying sets of fields depending on input, consider separate DTOs/mappings or a `RowMapper`/transformer with explicit control.

## 5. `@ConstructorResult`: Creating DTOs via Constructor

Suppose we want to return:

~~~java
package com.example.shop.reporting;

import java.math.BigDecimal;

public record CustomerOrderTotals(
    Long customerId,
    Long orderCount,
    BigDecimal totalAmount
) {}
~~~

The record's canonical constructor takes exactly three arguments in declared order.

### 5.1. Declaring `@ConstructorResult`

Example annotation placed on `PurchaseOrder`:

~~~java
import com.example.shop.reporting.CustomerOrderTotals;
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
@SqlResultSetMapping(
    name = "CustomerOrderTotalsMapping",
    classes = @ConstructorResult(
        targetClass = CustomerOrderTotals.class,
        columns = {
            @ColumnResult(name = "customer_id",
                          type = Long.class),
            @ColumnResult(name = "order_count",
                          type = Long.class),
            @ColumnResult(name = "total_amount",
                          type = BigDecimal.class)
        }
    )
)
public class PurchaseOrder {
    @Id
    private Long id;
    // Other persistent properties.
}
~~~

In a real project, declare only one `PurchaseOrder` class and add the mapping annotations to the existing entity; the condensed `PurchaseOrder` classes across snippets are alternative illustrations, not duplicate entities to copy side by side.

### 5.2. SQL Must Return Exact Aliases

~~~java
String sql = """
    SELECT
        o.customer_id AS customer_id,
        COUNT(*) AS order_count,
        COALESCE(SUM(o.total_amount), 0) AS total_amount
    FROM purchase_orders o
    WHERE o.tenant_id = :tenantId
      AND o.status = :status
      AND o.deleted_at IS NULL
    GROUP BY o.customer_id
    ORDER BY total_amount DESC, customer_id ASC
    """;
~~~

The aliases `customer_id`, `order_count`, and `total_amount` match the `@ColumnResult.name` values exactly. They do not need to match the record field names (`customerId`, `orderCount`, `totalAmount`); **the constructor receives arguments by declaration position in `columns`**, not by matching record component names.

### 5.3. Executing the Native Query by Mapping Name

~~~java
@Transactional(readOnly = true)
@SuppressWarnings("unchecked")
public List<CustomerOrderTotals> totals(
        Long authenticatedTenantId) {

    return entityManager.createNativeQuery("""
        SELECT
            o.customer_id AS customer_id,
            COUNT(*) AS order_count,
            COALESCE(SUM(o.total_amount), 0) AS total_amount
        FROM purchase_orders o
        WHERE o.tenant_id = :tenantId
          AND o.status = :status
          AND o.deleted_at IS NULL
        GROUP BY o.customer_id
        ORDER BY total_amount DESC, customer_id ASC
        """, "CustomerOrderTotalsMapping")
        .setParameter("tenantId", authenticatedTenantId)
        .setParameter("status", "PAID")
        .getResultList();
}
~~~

In Hibernate, native queries generally support named parameters like `:tenantId`. However, **portability of named parameters in native SQL is not the same as in JPQL**; across multiple providers, positional parameters are more widely supported by the JPA contract. The `status` value in the example is a VARCHAR database literal corresponding to a string-mapped enum; if the schema stores enums differently, adjust the parameter/SQL.

### 5.4. What Happens When Hibernate Processes a Row?

~~~mermaid
flowchart TD
    A[Native SQL SELECT] --> B[JDBC ResultSet]
    B --> C[Read alias customer_id]
    B --> D[Read alias order_count]
    B --> E[Read alias total_amount]
    C --> F[Convert to Long]
    D --> G[Convert to Long]
    E --> H[Convert to BigDecimal]
    F --> I[Constructor CustomerOrderTotals]
    G --> I
    H --> I
    I --> J[DTO record, unmanaged]
~~~

The provider extracts the scalars, converts them to compatible types per the mapping, and invokes the matching constructor. This does not build a managed entity or support lazy-loaded associations.

## 6. Constructor Order Matters More Than Field Names

Consider the record:

~~~java
public record CustomerOrderTotals(
    Long customerId,
    Long orderCount,
    BigDecimal totalAmount
) {}
~~~

Correct mapping:

~~~java
columns = {
    @ColumnResult(name = "customer_id", type = Long.class),
    @ColumnResult(name = "order_count", type = Long.class),
    @ColumnResult(name = "total_amount", type = BigDecimal.class)
}
~~~

If the first two columns are swapped:

~~~java
columns = {
    @ColumnResult(name = "order_count", type = Long.class),
    @ColumnResult(name = "customer_id", type = Long.class),
    @ColumnResult(name = "total_amount", type = BigDecimal.class)
}
~~~

Hibernate will still find and call the `(Long, Long, BigDecimal)` constructor, but **`customerId` and `orderCount` are semantically swapped**. This bug is more dangerous than `ClassCastException` because the code runs without error while producing wrong reports.

Therefore, test output values, not just that the DTO is non-null. A test with `customer ID = 10` and `order count = 5` easily catches swapped positions.

### 6.1. Constructor Must Exist and Be Accessible

If the mapping declares `(Long, Long, BigDecimal)` but the class only has:

~~~java
public CustomerOrderTotals(Long customerId, int count,
                           BigDecimal amount) { /* ... */ }
~~~

then the provider may fail to locate a compatible constructor or throw a type conversion error. Use a clear canonical constructor/record and declare matching `@ColumnResult.type` values.

Do not rely on Hibernate guessing Java constructor parameter names from SQL aliases. `@ConstructorResult` resolves arguments primarily by **order** and declared types.

### 6.2. When to Use a Class Instead of a Record?

~~~java
public final class CustomerOrderTotals {
    private final Long customerId;
    private final Long orderCount;
    private final BigDecimal totalAmount;

    public CustomerOrderTotals(
            Long customerId, Long orderCount,
            BigDecimal totalAmount) {
        this.customerId = customerId;
        this.orderCount = orderCount;
        this.totalAmount = totalAmount;
    }

    public Long getCustomerId() { return customerId; }
    public Long getOrderCount() { return orderCount; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
~~~

`@ConstructorResult` works with any class that has a matching constructor; a record is not required. Records are convenient for immutable read models; classes fit when custom logic or serialization is needed. DTOs do not need `@Entity`, `@Id`, a no-arg constructor, or setters.

## 7. `@ColumnResult` and JDBC Data Types

When querying scalars, the SQL type and how the JDBC driver materializes the value determine the actual type before Hibernate applies type mapping.

Common types:

| SQL expression / PostgreSQL type | Typical Java value | Notes |
|---|---|---|
| `bigint` | `Long` | `Integer` may lack range |
| `integer` | `Integer` | Do not blindly cast `Integer` object to `Long` |
| `numeric`/`decimal` | `BigDecimal` | Use for money to preserve precision |
| `COUNT(*)` | `Long`/`bigint` on PostgreSQL, providers may convert differently | Declare type and test at runtime |
| `SUM(numeric)` | `BigDecimal` | `SUM` of empty set may be `NULL` |
| `AVG(numeric)` | `BigDecimal` or another numeric type per dialect/expression | Verify scale/precision |
| `real`/`double precision` | `Float`/`Double` | Do not use for money when decimal accuracy is required |
| `varchar`/`text` | `String` | Collation/encoding per database |
| `boolean` | `Boolean` | Use `Boolean` for NULLs, not primitive |
| `date` | `java.sql.Date`/`LocalDate` depending on mapping path | Test driver/provider |
| `timestamp`/`timestamptz` | `Timestamp`/`Instant`/`OffsetDateTime` depending on mapping | Requires clear timezone policy |
| `UUID` | `UUID`/`String`/driver-specific | Verify JDBC type and cast |
| `json`/`jsonb` | `String`/`PGobject`/Hibernate-dependent type | No automatic nested DTO mapping |
| SQL array | `java.sql.Array` or provider-specific type | Does not default to Java `List` |

These are typical outcomes, **not a guarantee that every dialect returns the exact same Java class**. Unlike entity attributes with explicit `@JdbcTypeCode`/`@Convert`/mappings, scalar expressions from native SQL may be inferred by the provider via `ResultSetMetaData`.

### 7.1. Why Is `@ColumnResult.type` Useful?

~~~java
@ColumnResult(name = "order_count", type = Long.class)
~~~

It tells the JPA provider the desired Java type. However, `type` is not an all-purpose converter. If the database returns a specialized JSONB object or a value overflowing `Long`, merely writing `type = Long.class` does not guarantee the query succeeds.

### 7.2. Do Not Cast `Number` to the Wrong Type

When using manual mapping without declared types:

~~~java
Object raw = row[1];
Long count = (Long) raw; // May throw ClassCastException.
~~~

Defensive handling when expecting a general `Number`:

~~~java
Object raw = row[1];
if (!(raw instanceof Number n)) {
    throw new IllegalStateException(
        "order_count value is not a Number");
}
long count = n.longValue();
~~~

However, `longValue()` can **truncate fractional digits or overflow** if the `Number` type does not fit. For critical data, determine the SQL type, verify range, and convert accurately, for example:

~~~java
long count;
if (raw instanceof java.math.BigInteger bi) {
    count = bi.longValueExact();
} else if (raw instanceof java.math.BigDecimal bd) {
    count = bd.longValueExact();
} else if (raw instanceof Long l) {
    count = l;
} else if (raw instanceof Integer i) {
    count = i.longValue();
} else {
    throw new IllegalArgumentException(
        "Unsupported count type: " + raw.getClass());
}
~~~

This example assumes a non-null value; in real code, check for null before calling `getClass()`. If `@ColumnResult(type=Long.class)` is used and integration tests confirm stable types, multi-branch manual conversion like this is unnecessary.

### 7.3. `COUNT` Can Exceed `Integer.MAX_VALUE`

Do not use `Integer` in a DTO just because test data has 10 rows. PostgreSQL `COUNT(*)` returns `bigint`; production counts can exceed 2.1 billion. `Long` is usually more appropriate for counts. If counts exceeding 64 bits are required (rare in practice), choose a type/design that avoids lossy narrowing.

## 8. `SUM`, `AVG`, `NULL`, and `BigDecimal`

Suppose a report calculates total amount per customer:

~~~sql
SELECT SUM(o.total_amount) AS total_amount
FROM purchase_orders o
WHERE o.customer_id = ?;
~~~

With no matching rows, `SUM` returns `NULL` per SQL semantics, whereas `COUNT(*)` returns `0`. A DTO with a `BigDecimal` field can receive `null`, but if the business wants `0`, the SQL must specify it:

~~~sql
SELECT COALESCE(
    SUM(o.total_amount), CAST(0 AS NUMERIC)
) AS total_amount
FROM purchase_orders o
WHERE o.customer_id = ?;
~~~

Do not apply `COALESCE` unconditionally if `NULL` means “no data yet.” Define the business policy first.

### 8.1. Do Not Use `double` for Money

~~~java
public record OrderSummary(double totalAmount) {}
~~~

If the SQL uses `numeric`/`decimal`, `BigDecimal` is normally preferred:

~~~java
public record OrderSummary(BigDecimal totalAmount) {}
~~~

`Double` is binary floating-point and cannot represent decimal monetary values exactly. If percentages, ratios, or scientific reports intentionally need `Double`, choose it deliberately rather than defaulting every aggregate to `Double`.

### 8.2. `AVG` and Precision

~~~sql
SELECT AVG(o.total_amount) AS avg_amount
FROM purchase_orders o;
~~~

The result of `AVG` can have more decimal places than the source column type. Do not force `scale=2` inside the DTO constructor if the business needs intermediate precision. Distinguish **computed value** from **display formatting**, rounding according to policy when needed.

### 8.3. Nulls and Primitive Constructor Arguments

If a query column can be `NULL`, do not use a primitive:

~~~java
public record PaymentSummary(long lastPaymentId) {}
~~~

when SQL returns `NULL` for customers who have not paid. Use `Long`:

~~~java
public record PaymentSummary(Long lastPaymentId) {}
~~~

A constructor needing to unbox `null` into `long` can fail with an exception. DTO design must reflect the nullability of the **final SQL expression**, not only the source DDL.

## 9. SQL Aliases Are Part of the Mapping Contract

In `@SqlResultSetMapping`:

~~~java
@ColumnResult(name = "order_count", type = Long.class)
~~~

`name` is the **column/label returned in the `ResultSet`**, typically a `SELECT` alias. If the SQL changes to:

~~~sql
COUNT(*) AS total_orders
~~~

while the mapping still looks for `order_count`, the provider can fail with column/label not found.

### 9.1. Always Alias Expressions

Prefer:

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM purchase_orders;
~~~

Avoid letting mappings depend on auto-generated names:

~~~sql
SELECT COUNT(*), SUM(total_amount)
FROM purchase_orders;
~~~

Generated result column names for expressions vary by driver/database. Explicit aliases form the contract between SQL and `@ColumnResult`.

### 9.2. Avoid Duplicate Aliases in JOINs

~~~sql
SELECT o.id, c.id
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
~~~

Both columns share the label `id`. Mappings relying on label `id` are ambiguous. Prefer:

~~~sql
SELECT
    o.id AS order_id,
    c.id AS customer_id
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id;
~~~

With `EntityResult`/`FieldResult`, unique aliases are even more critical when SQL returns multiple entities simultaneously.

### 9.3. Case Sensitivity and Quoted Identifiers

PostgreSQL normally folds unquoted identifiers to lowercase. An alias:

~~~sql
SELECT COUNT(*) AS "orderCount"
FROM purchase_orders;
~~~

differs from an unquoted alias under SQL column-naming rules. If a mapping uses `name="orderCount"`, behavior may depend on quoting and JDBC metadata. To reduce risk, consistently use lowercase/snake_case aliases like `order_count`, and map them into constructor parameter `orderCount`.

### 9.4. Pros and Cons of `SELECT *`

When native SQL returns **a single entity** with matching structure, `SELECT o.*` can retrieve all entity columns. However:

- JOINing additional tables easily introduces duplicate labels.
- DDL changes alter the column list unexpectedly.
- The query may read unnecessary columns.
- Projections/constructor mappings should use explicit aliases instead of `SELECT *`.

A well-designed DTO report selects an explicit list of columns/aggregates with stable mapping aliases.

## 10. `@EntityResult`: Native SQL Returning Managed Entities

If SQL truly returns entity data, it can be mapped via `@EntityResult`:

~~~java
@Entity
@Table(name = "purchase_orders")
@SqlResultSetMapping(
    name = "PurchaseOrderEntityMapping",
    entities = @EntityResult(
        entityClass = PurchaseOrder.class
    )
)
public class PurchaseOrder {
    @Id
    private Long id;
    // All persistent attributes as mapped at the start of the lesson.
}
~~~

Native SQL:

~~~java
@SuppressWarnings("unchecked")
List<PurchaseOrder> orders = entityManager
    .createNativeQuery("""
        SELECT o.*
        FROM purchase_orders o
        WHERE o.tenant_id = :tenantId
          AND o.deleted_at IS NULL
        ORDER BY o.id DESC
        """, "PurchaseOrderEntityMapping")
    .setParameter("tenantId", authenticatedTenantId)
    .getResultList();
~~~

Because only `purchase_orders` columns are selected and their physical names match the entity mapping, Hibernate can construct `PurchaseOrder` per the mapping. For native SQL returning entities, you must supply the primary key and **all columns needed to hydrate the entity per mapping**. Many cases require all non-lazy columns, version/discriminator, and related FK columns; do not assume selecting just `id` and `status` produces a valid entity.

### 10.1. `EntityResult` vs. `ConstructorResult`

| Characteristic | `@EntityResult` | `@ConstructorResult` DTO |
|---|---|---|
| Target | Mapped entity class | Class/record with matching constructor |
| Identity map | Resulting entity is ORM-managed in the persistence context when loaded via query lifecycle | DTO is not in identity map |
| Dirty checking | Managed entity can be dirty-checked | Ordinary DTO is not dirty-checked |
| Lazy associations | Based on mapping/fetch plan | No built-in ORM lazy associations |
| `@Id` requirement | Entity must have an identifier | DTO needs no `@Id` |
| Required data | Columns needed for entity mapping | Only scalars required by the constructor |
| Aggregate reports | Unsuitable if not a real entity | Suitable |
| Partial row risk | Missing columns can error or corrupt state | Missing/mismatched columns fail clearly |

Do not use `@EntityResult` merely to “look like a DTO” if the SQL does not return full entity data.

### 10.2. Returned Entities May Already Be Managed

If `EntityManager` already holds `PurchaseOrder #101`, a native query returning the entity with that ID normally follows persistence context identity rules. The result can be the existing managed instance, not an independent new object. Consequently, mutating the entity directly can flush within the transaction, unlike a DTO.

For read-only screens, DTOs help avoid loading many entities into the first-level cache.

## 11. `@FieldResult`: When Columns Are Aliased Differently from Physical Names

Suppose a query returns `Customer` with prefixed aliases to avoid collisions with `Order`:

~~~sql
SELECT
    c.id AS customer_id,
    c.full_name AS customer_name,
    c.email AS customer_email
FROM customers c
WHERE c.id = ?;
~~~

Entity `Customer` has properties `id`, `fullName`, `email`. Aliases can be mapped to fields:

~~~java
@Entity
@Table(name = "customers")
@SqlResultSetMapping(
    name = "CustomerAliasEntityMapping",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id",
                         column = "customer_id"),
            @FieldResult(name = "fullName",
                         column = "customer_name"),
            @FieldResult(name = "email",
                         column = "customer_email")
        }
    )
)
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name")
    private String fullName;

    private String email;
}
~~~

Here:

- **`@FieldResult.name`:** persistent Java attribute name of the entity: `id`, `fullName`, `email`.
- **`@FieldResult.column`:** `ResultSet` alias: `customer_id`, `customer_name`, `customer_email`.

Do not write `name="full_name"` unless `full_name` is actually the Java persistent attribute name (not merely the column name).

### 11.1. Limitations of `FieldResult`

If an entity also has a version, FK associations, discriminator, embedded attributes, or other required columns, the mapping must ensure SQL returns everything Hibernate needs to construct the entity. The three-field example above fits the minimal `Customer` in the snippet, **not a safe pattern for stripping away 20 properties of a production `Customer`**.

For entities with composite identifiers or complex associations, `@FieldResult` has specific field/nested-path naming rules. Check the entity's JPA mapping and test the SQL on your target provider; you cannot omit part of a composite key and expect Hibernate to identify instances properly.

### 11.2. Discriminator with Inheritance

`@EntityResult` provides `discriminatorColumn` for hierarchy mappings needing a discriminator alias. When querying native SQL against `SINGLE_TABLE`/`JOINED`/`TABLE_PER_CLASS` inheritance entities, account for the strategy and subclass columns so Hibernate can resolve the concrete entity type. Do not assume `SELECT id, amount` suffices for every subclass.

## 12. Mixed Results: Entity and Scalar in the Same Row

Requirement: retrieve each order along with its `OrderItem` count. The application may want a **managed `PurchaseOrder` entity** plus an **`itemCount` scalar**.

Mapping:

~~~java
@SqlResultSetMapping(
    name = "OrderAndItemCountMapping",
    entities = @EntityResult(
        entityClass = PurchaseOrder.class
    ),
    columns = @ColumnResult(
        name = "item_count",
        type = Long.class
    )
)
~~~

SQL:

~~~sql
SELECT
    o.*,
    (
        SELECT COUNT(*)
        FROM order_items i
        WHERE i.order_id = o.id
    ) AS item_count
FROM purchase_orders o
WHERE o.tenant_id = ?
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.id DESC;
~~~

Java:

~~~java
@SuppressWarnings("unchecked")
List<Object[]> rows = entityManager
    .createNativeQuery(sql, "OrderAndItemCountMapping")
    .setParameter(1, authenticatedTenantId)
    .getResultList();

for (Object[] row : rows) {
    PurchaseOrder order = (PurchaseOrder) row[0];
    Long count = (Long) row[1];

    // order: ORM entity
    // count: additional scalar
}
~~~

When a mapping combines multiple result types, each row is typically `Object[]`; components are returned in metadata declaration order (entity results, constructor results, scalar results per JPA provider rules). **Verify element order and types with integration tests**, especially when mappings contain multiple `EntityResult`/`ConstructorResult` items.

The example uses a scalar `COUNT` subquery instead of `JOIN order_items + GROUP BY` to avoid multiplying entity rows and forcing every `PurchaseOrder` column into `GROUP BY`.

### 12.1. If You Only Need a DTO, Do Not Load Entities

If the UI only needs order ID, status, and item count, declare a separate `@ConstructorResult`:

~~~java
public record OrderListRow(
    Long orderId,
    String status,
    Long itemCount
) {}
~~~

SQL selects just the three scalars; no `SELECT o.*` or entity graph hydration is needed. Especially when a list page contains thousands of records, DTOs reduce memory usage and prevent accidental lazy loading.

### 12.2. Mixed Mappings Are Not Automatic Multi-Object Graphs

If SQL returns both `Order` and `Customer`, placing two `EntityResult` entries does not guarantee that all Java associations/collections are populated like an HQL fetch join. Entity identity, FK mapping, aliases, JOIN types, and duplicate rows still matter. Use multi-entity mixed results only when genuinely needed, and explicitly test relationships after loading.

## 13. `@NamedNativeQuery` Combined with `resultSetMapping`

Instead of repeating SQL strings inside methods, you can declare a named native query:

~~~java
@Entity
@Table(name = "purchase_orders")
@NamedNativeQuery(
    name = "PurchaseOrder.customerTotals",
    query = """
        SELECT
            o.customer_id AS customer_id,
            COUNT(*) AS order_count,
            COALESCE(SUM(o.total_amount), 0) AS total_amount
        FROM purchase_orders o
        WHERE o.tenant_id = :tenantId
          AND o.status = 'PAID'
          AND o.deleted_at IS NULL
        GROUP BY o.customer_id
        """,
    resultSetMapping = "CustomerOrderTotalsMapping"
)
@SqlResultSetMapping(
    name = "CustomerOrderTotalsMapping",
    classes = @ConstructorResult(
        targetClass = CustomerOrderTotals.class,
        columns = {
            @ColumnResult(name = "customer_id",
                          type = Long.class),
            @ColumnResult(name = "order_count",
                          type = Long.class),
            @ColumnResult(name = "total_amount",
                          type = BigDecimal.class)
        }
    )
)
public class PurchaseOrder {
    @Id
    private Long id;
}
~~~

Execution:

~~~java
@SuppressWarnings("unchecked")
List<CustomerOrderTotals> totals = entityManager
    .createNamedQuery("PurchaseOrder.customerTotals")
    .setParameter("tenantId", authenticatedTenantId)
    .getResultList();
~~~

This organizes a static named native query alongside a DTO mapping. The `@NamedNativeQuery` name and `@SqlResultSetMapping` name are two distinct identifiers: one identifies the SQL, and the other identifies how to map the `ResultSet`.

### 13.1. Pros and Cons of Named Native Queries

Pros:

- Both query and result mapping are declared explicitly.
- Easy to locate usage by name.
- Reduces duplicated SQL strings in services.
- Metadata can be validated at startup depending on the provider.

Cons:

- Changing aliases, column order, or DTO constructors requires updating multiple places in sync.
- SQL features depend on schema/dialect and are less portable than HQL.
- Large mappings clutter entity classes with annotation metadata.
- Dynamic queries with many `SELECT` combinations are hard to model as fixed named queries.

Consistent naming conventions and integration tests matter more than choosing a “pretty” annotation placement.

## 14. `ConstructorResult` Is Not Part of the Entity Lifecycle

`@ConstructorResult` creates a Java object via its constructor. When `targetClass` is a regular DTO:

- The object is not managed by `EntityManager`.
- `EntityManager.contains(dto)` does not apply because `dto` is not a managed entity.
- Hibernate does not dirty-check DTO fields.
- DTOs do not have Hibernate-managed lazy collections.
- Modifying DTO values does not trigger an `UPDATE` on flush.

This fits read-only reports, API responses, and dashboards well.

### 14.1. Do Not Habitually Use Entity Classes as DTO Constructor Targets

Jakarta Persistence has special rules when `@ConstructorResult`'s target is an entity class: the constructed object may be in new or detached state depending on whether its identifier is populated, **not the managed-entity guarantee of `@EntityResult`**.

If you need entities with identity-map and dirty-checking behavior, use `EntityResult`/native entity queries. If you only need display data, use a dedicated DTO. Reusing the same entity class for both roles easily causes persistence-state confusion and update/merge bugs.

### 14.2. DTOs Are Not a Way to Update Entities

~~~java
CustomerOrderTotals row = totals.get(0);
~~~

If the record is immutable, changing its contents requires creating a new instance. Even with mutable DTOs, modifying a DTO only mutates a plain Java object. To update the database, write a dedicated update workflow via managed entities, HQL/native DML, or a repository; do not expect `flush` to discover a modified DTO.

## 15. Enums: Column Types and Java Types Differ

Suppose an entity has:

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

In native SQL:

~~~sql
SELECT o.status AS status
FROM purchase_orders o;
~~~

A scalar `ResultSet` typically yields `VARCHAR`/`String`, not `OrderStatus` automatically just because another entity uses `@Enumerated`. If a DTO constructor requires an enum:

~~~java
public record OrderStatusRow(OrderStatus status, Long count) {}
~~~

declaring:

~~~java
@ColumnResult(name = "status", type = OrderStatus.class)
~~~

should not be assumed to provide portable `VARCHAR`-to-enum conversion across all JPA providers/dialects. With native constructor mappings, an explicit pattern is a raw DTO:

~~~java
public record OrderStatusRawRow(String status, Long count) {}
~~~

followed by controlled conversion:

~~~java
OrderStatus parsed;
try {
    parsed = OrderStatus.valueOf(rawRow.status());
} catch (IllegalArgumentException ex) {
    throw new IllegalStateException(
        "Invalid database status: " + rawRow.status(), ex);
}
~~~

If the application stores enums by ordinal or PostgreSQL native enum, SQL types and conversions differ; match the mapping and tests accordingly.

### 15.1. Do Not Silently Ignore Unknown Values

If SQL returns `"ARCHIVED"` while the Java enum does not include it yet, that signals a schema/application version mismatch. Do not coerce unknown values to `null` or default `DRAFT` unless the business explicitly specifies it; doing so can corrupt reports or business safety.

## 16. `Timestamp`, `Instant`, and Timezones

Native query:

~~~sql
SELECT
    o.id AS order_id,
    o.created_at AS created_at
FROM purchase_orders o;
~~~

Mapping:

~~~java
@ColumnResult(name = "order_id", type = Long.class),
@ColumnResult(name = "created_at", type = Instant.class)
~~~

`Instant` may be supported by Hibernate in many cases, but conversion from JDBC `TIMESTAMP`/`TIMESTAMPTZ` to `Instant` depends on dialect, version, and timezone configuration. Do not automatically conclude that a SQL `TIMESTAMP WITHOUT TIME ZONE` column has UTC `Instant` semantics.

### 16.1. If the Provider Returns `Timestamp` or `OffsetDateTime`

You can choose a matching raw DTO, then convert explicitly using a defined timezone:

~~~java
java.sql.Timestamp ts = /* read from ResultSet per appropriate API */;
Instant instant = ts.toInstant();
~~~

However, if the database column is a local timestamp without timezone, converting it to `Instant` requires **knowing the source timezone**, not arbitrarily attaching UTC.

### 16.2. Use Half-Open Time Intervals

~~~sql
WHERE o.created_at >= :fromTime
  AND o.created_at < :toTime
~~~

Querying `[fromTime, toTime)` is usually easier to reason about than constructing `23:59:59.999...`, which depends on precision. Passed timestamps must use types properly bound by Hibernate/JDBC; parse and validate client input strings for timezone before binding.

## 17. UUID, JSONB, ARRAY, and SQL Types Without Standard DTO Mapping

`@ConstructorResult` is not a JSON serializer. It invokes a Java constructor with a set of scalar values converted by the provider.

### 17.1. UUID

PostgreSQL supports the `uuid` type. JDBC may return `java.util.UUID`; some query expressions/casts may return `String`. For a stable API:

- Choose an explicit SQL type/cast.
- Verify `@ColumnResult(type=UUID.class)` on the dialect.
- If the DTO wants a `String`, cast UUID to `text` in PostgreSQL when appropriate.
- Do not cast `Object` directly to `UUID` merely because the column is named `request_id`.

Example:

~~~sql
SELECT e.request_id::text AS request_id
FROM outbox_events e;
~~~

A DTO with `String requestId` receives this cleanly; if the application needs `UUID`, parse with `UUID.fromString` and handle invalid values.

### 17.2. JSONB

If SQL returns a `jsonb` column, PostgreSQL JDBC may return `PGobject` or another type depending on execution path. Declaring:

~~~java
@ColumnResult(name = "payload", type = Map.class)
~~~

does not guarantee Hibernate automatically parses JSON into a `Map` for a constructor DTO.

Simple illustrative approach:

~~~sql
SELECT e.id, e.payload::text AS payload_json
FROM outbox_events e;
~~~

DTO:

~~~java
public record OutboxPayloadRow(
    Long id,
    String payloadJson
) {}
~~~

Then use Jackson `ObjectMapper` or a controlled JSON library to parse per schema. If an entity uses `@JdbcTypeCode(SqlTypes.JSON)`, that mapping applies to the entity attribute configuration; do not assume every scalar native SQL expression converts the same way.

### 17.3. SQL ARRAY and Custom Types

A PostgreSQL `ARRAY` column may appear in JDBC as `java.sql.Array` or a driver-specific representation. Do not assume:

~~~java
@ColumnResult(name = "tags", type = List.class)
~~~

turns it into `List<String>`. Select an appropriate custom type/transformer or map at the JDBC/Java layer after reading. SQL struct/composite, range, geometry, hstore, and other custom types also require dialect/provider-specific handling.

### 17.4. Do Not Use `Object` as an API Contract

A DTO like:

~~~java
public record AnalyticsRow(Object value1, Object value2) {}
~~~

may run in experiments, but makes callers guess real types. At service/API boundaries, expose read models with exact types and explicit conversion handling, especially for money, IDs, timestamps, and nullable fields.

## 18. Mapping JOIN Results and the Risk of Duplicate Rows

Suppose we want orders and their `OrderItem`s:

~~~sql
SELECT
    o.id AS order_id,
    i.id AS item_id
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id;
~~~

A `PurchaseOrder` with three `OrderItem`s appears as **three SQL rows**. `@SqlResultSetMapping` does not aggregate those three rows into one DTO holding `List<OrderItem>`:

~~~java
public record OrderWithItems(Long id, List<Long> itemIds) {}
~~~

`ConstructorResult` reads **one `ResultSet` row** and calls the constructor from that row's scalars. It does not build nested collections or group rows by order ID automatically.

### 18.1. Three Strategies for Parent and Child Data

1. **Flat DTO:** each row is `(orderId, itemId)`, then grouped in Java if the dataset is already bounded.
2. **Two queries:** fetch the page/list of Order IDs first, then query items for those Orders and assemble DTOs by ID.
3. **SQL aggregation:** use `json_agg`/`array_agg` with aliases and decode results with appropriate types, accepting PostgreSQL dependency.

Choose based on cardinality and UI requirements. If each order has tens of thousands of items, assembling the whole collection into a list page DTO consumes heavy memory even without managed entities.

### 18.2. Pagination After a JOIN

If a query joins items and applies `LIMIT 20`, the database limits **20 joined rows**, not 20 complete `PurchaseOrder`s. This can truncate children of the last order. When paginating parents, page Order IDs first and fetch children in a second query; do not treat `ConstructorResult` as a way around row multiplication.

### 18.3. Count Queries Must Count the Right Unit

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
JOIN order_items i ON i.order_id = o.id;
~~~

counts joined rows, not orders. If you need the count of orders having at least one item:

~~~sql
SELECT COUNT(*)
FROM purchase_orders o
WHERE EXISTS (
    SELECT 1
    FROM order_items i
    WHERE i.order_id = o.id
);
~~~

When grouping by customer and paginating **customer groups**, `totalElements` must be the count of matching customer groups, not `COUNT(*)` over `purchase_orders`. Use `COUNT(DISTINCT customer_id)` or a matching grouped subquery.

## 19. Native SQL Pagination and DTO Mapping

Example paginated customer spend report:

~~~java
String sql = """
    SELECT
        o.customer_id AS customer_id,
        COUNT(*) AS order_count,
        COALESCE(SUM(o.total_amount), 0) AS total_amount
    FROM purchase_orders o
    WHERE o.tenant_id = :tenantId
      AND o.status = 'PAID'
      AND o.deleted_at IS NULL
    GROUP BY o.customer_id
    ORDER BY total_amount DESC, customer_id ASC
    """;

@SuppressWarnings("unchecked")
List<CustomerOrderTotals> page = entityManager
    .createNativeQuery(sql, "CustomerOrderTotalsMapping")
    .setParameter("tenantId", authenticatedTenantId)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
~~~

`setFirstResult`/`setMaxResults` are translated by Hibernate into dialect-appropriate pagination for native queries when supported. However, **ordering must be deterministic**; when multiple customers have equal `total_amount`, add `customer_id` to prevent indeterminate ordering.

### 19.1. Reject Invalid `pageIndex` and `pageSize`

~~~java
if (pageIndex < 0 || pageSize < 1 || pageSize > 100
        || (long) pageIndex * pageSize > Integer.MAX_VALUE) {
    throw new IllegalArgumentException(
        "Invalid page or page size");
}
~~~

Avoid `int` multiplication before checking bounds to prevent overflow. Queries with very deep `OFFSET` can be slow even with a small page size; consider keyset/cursor pagination when scanning very large datasets.

### 19.2. Counting Groups

If the report has one row per `customerId`, the total element count must count customers with PAID orders:

~~~sql
SELECT COUNT(*)
FROM (
    SELECT o.customer_id
    FROM purchase_orders o
    WHERE o.tenant_id = :tenantId
      AND o.status = 'PAID'
      AND o.deleted_at IS NULL
    GROUP BY o.customer_id
) grouped;
~~~

Do not run `COUNT(*)` directly on `purchase_orders` because that counts orders. If `GROUP BY` has `HAVING` or complex filters, the count query must mirror the same grouping/having semantics.

### 19.3. Content and Count Can Diverge Under Concurrent Writes

Under PostgreSQL's `READ COMMITTED` isolation, two `SELECT` statements in the same transaction can see different snapshots if data commits between reads. DTO mapping does not create snapshot isolation. On ordinary dashboards a small discrepancy may be acceptable; for financial reports requiring strict consistency, configure appropriate isolation/snapshots or precomputed read models.

## 20. Parameter Binding, Tenants, and Security in Native SQL

Native SQL is not automatically protected merely because it runs through Hibernate. Principles:

- Bind every **value** via query parameters.
- Validate inputs and cap returned record counts.
- Never concatenate user input strings directly into `WHERE`.
- Never let clients override `tenantId` to access another tenant's data.
- Whitelist dynamic `ORDER BY` or table/column names because identifiers cannot be bound as values.

Wrong:

~~~java
String sql = "SELECT * FROM purchase_orders WHERE status = '"
    + rawStatus + "'";
~~~

Better:

~~~java
String sql = """
    SELECT o.*
    FROM purchase_orders o
    WHERE o.tenant_id = :tenantId
      AND o.status = :status
      AND o.deleted_at IS NULL
    """;

Query query = entityManager.createNativeQuery(
    sql, "PurchaseOrderEntityMapping");
query.setParameter("tenantId", authenticatedTenantId);
query.setParameter("status", validatedStatus);
~~~

In this example, `validatedStatus` is an appropriate database value (such as `"PAID"` if the schema uses `VARCHAR` with string enum mapping). Obtain `authenticatedTenantId` from a trusted security context rather than accepting it unverified from the request.

### 20.1. Dynamic ORDER BY

You cannot bind `:columnName` to replace a SQL identifier. Instead:

~~~java
String orderBy = switch (sortKey) {
    case "amountHigh" -> "total_amount DESC, customer_id ASC";
    case "amountLow" -> "total_amount ASC, customer_id ASC";
    case "customerId" -> "customer_id ASC";
    default -> throw new IllegalArgumentException(
        "Invalid sort key");
};
~~~

Then append **only** the SQL fragment produced from the fixed whitelist, never raw user input.

### 20.2. SQL ResultSet Mapping Does Not Enforce Access Control

A DTO returning only `customerId` and `totalAmount` still leaks customer revenue if `WHERE` omits tenant/authorization checks. `@SqlResultSetMapping` only turns already-read data into objects; it is not a row-level security filter. Every native query must obey tenant policies and authorization just like HQL/Criteria.

## 21. Native Bulk DML and the Persistence Context

`@SqlResultSetMapping` is primarily for mapping **`SELECT` results** or returned result sets in supported contexts. Do not confuse it with entity synchronization after native UPDATE/DELETE.

Example:

~~~java
entityManager.createNativeQuery("""
    UPDATE purchase_orders
    SET status = 'CANCELLED'
    WHERE id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
~~~

If a `PurchaseOrder` with the same ID is managed in `EntityManager`, the Java object may retain its old status after native DML. Native bulk updates bypass dirty checking, `@PreUpdate` callbacks, and normal per-entity version handling.

A controlled pattern:

~~~java
entityManager.flush();
entityManager.createNativeQuery("""
    UPDATE purchase_orders
    SET status = :status
    WHERE id = :id
    """)
    .setParameter("status", "CANCELLED")
    .setParameter("id", id)
    .executeUpdate();
entityManager.clear();
~~~

`flush` synchronizes pending changes before DML; `clear` detaches **all** managed entities in the persistence context. Do not call `clear` mechanically when the service still has other entities to modify. Choose `refresh` or separate transaction boundaries depending on the use case. Never catch a SQL error that failed the transaction and keep using the `EntityManager` as if nothing happened.

### 21.1. `@SqlResultSetMapping` Does Not Turn Native UPDATE into an Entity Update

A PostgreSQL SQL statement with `RETURNING` can return rows, but how DML `RETURNING` APIs are invoked and mapped depends on the provider/driver/version. Do not assume every native `UPDATE ... RETURNING` works like `SELECT + ConstructorResult` across all JPA implementations. If `RETURNING` is needed, test your exact Hibernate version and API, or use dedicated JDBC.

### 21.2. Automatic Flush and Query Synchronization

Hibernate/JPA have pre-query flush rules governed by `FlushMode`, bootstrap API, and query spaces. Native SQL can be hard to parse automatically for affected tables; Hibernate offers provider-specific APIs to declare synchronized query spaces when necessary. When mixing native SQL with pending entity changes:

- Identify transaction/`FlushMode`.
- Flush explicitly at the right point if the query must see unwritten changes from the persistence context.
- Do not assume native queries always synchronize caches/lifecycles for arbitrary complex SQL.
- When using query caching or second-level cache, test invalidation/synchronization for your Hibernate version.

## 22. Static Mappings vs. Dynamic Results: Design Limits

A reporting API might let users toggle:

~~~text
includeRevenue = true/false
includeAverage = true/false
groupBy = CUSTOMER / MONTH / STATUS
~~~

If each combination produces a different SELECT list and aliases, a single static `@ConstructorResult` cannot easily cover every row shape.

Strategies:

1. **Fix the DTO schema:** always return the same aliases, returning `NULL`/`0` for unused columns per contract.
2. **Multiple explicit DTOs/mappings:** each report variant has a fixed result shape.
3. **Tuple/`Object[]`/validated maps:** when users genuinely select dynamic column sets.
4. **Hibernate `TupleTransformer` or JDBC `RowMapper`:** provider/framework-specific, flexible, requiring manual alias, null, and conversion management.
5. **Dedicated read models:** for large dashboards, pre-aggregate data or use views/materialized views with a stable schema.

`@SqlResultSetMapping` works best when the result schema serves as a **stable contract** between SQL and Java.

### 22.1. One Mapping Cannot Build Arbitrary Nested DTOs

Example:

~~~java
public record CustomerWithOrders(
    Long customerId,
    List<OrderSummary> orders
) {}
~~~

A `@ConstructorResult` on a standard `SELECT JOIN` does not aggregate multiple rows into `List<OrderSummary>`. When each row has `customer_id`/`order_id`/`amount`, the provider only sees one row's scalars when invoking the constructor. Group rows manually, issue a separate query, or use JSON aggregation/parsing by design.

### 22.2. Aliases Are Not a Complete Type System

Having alias `"total_amount"` does not ensure the SQL expression stays numeric. SQL might accidentally change to:

~~~sql
TO_CHAR(SUM(o.total_amount), 'FM999999.00') AS total_amount
~~~

The new result is text, even though the alias remains `total_amount`. Mapping to `BigDecimal` may fail or convert unexpectedly. Therefore, test both **aliases and SQL types** after editing expressions.

## 23. Spring Data JPA Native Queries and Projections

Spring Data JPA supports repository methods with native SQL:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            SELECT o.id, o.total_amount
            FROM purchase_orders o
            WHERE o.tenant_id = :tenantId
            ORDER BY o.id DESC
            """,
        nativeQuery = true
    )
    List<Object[]> findAmounts(
        @Param("tenantId") Long tenantId
    );
}
~~~

Spring Data provides several projection mechanisms and may support alias-based interface projections, DTO class/record projections, or specialized native mapping annotations in certain versions. However, **do not assume an arbitrary DTO class will be automatically constructor-mapped from native SQL like an HQL constructor expression**.

To use `@SqlResultSetMapping` explicitly via JPA with minimal Spring Data version coupling, call `EntityManager.createNativeQuery(sql, mappingName)` in a custom repository or service.

### 23.1. HQL Constructor Expressions Differ from `@ConstructorResult`

HQL:

~~~hql
select new com.example.shop.reporting.CustomerOrderTotals(
    o.customer.id,
    count(o),
    sum(o.totalAmount)
)
from PurchaseOrder o
group by o.customer.id
~~~

Here Hibernate knows the entity attribute types from HQL mapping metadata and executes the constructor expression.

Native SQL:

~~~sql
SELECT customer_id, COUNT(*), SUM(total_amount)
FROM purchase_orders
GROUP BY customer_id;
~~~

This SQL carries no knowledge of `CustomerOrderTotals`. `@SqlResultSetMapping`/`@ConstructorResult` supplies the metadata specifying how to build the DTO from native `ResultSet` columns.

### 23.2. Query Result Mapping Is Independent of How the Repository Is Invoked

Whether invoked via `EntityManager` or Spring Data, the same rules hold:

- Aliases must match.
- Constructor argument order/types must be exact.
- SQL must return complete entity columns when using `EntityResult`.
- `COUNT`, `SUM`, `null`, and `JSON` need proper conversion.
- Tenant and authorization predicates belong in SQL/DB policies.
- Paging/counts must count the right result unit.

## 24. When Is `@SqlResultSetMapping` Unnecessary?

Not every native SQL query needs this annotation.

### 24.1. A Simple Single Scalar

~~~java
Number count = (Number) entityManager
    .createNativeQuery("""
        SELECT COUNT(*)
        FROM purchase_orders
        WHERE tenant_id = :tenantId
        """)
    .setParameter("tenantId", authenticatedTenantId)
    .getSingleResult();

long countValue = count.longValue();
~~~

For a single scalar whose numeric value fits in `Long`, this can be sufficient. When precision is critical or the database uses special types, verify conversions rather than calling `longValue()` blindly.

### 24.2. Full Entity Query

~~~java
@SuppressWarnings("unchecked")
List<PurchaseOrder> orders = entityManager
    .createNativeQuery("""
        SELECT o.*
        FROM purchase_orders o
        WHERE o.id = :id
        """, PurchaseOrder.class)
    .setParameter("id", id)
    .getResultList();
~~~

If the SQL returns the exact entity shape and needs no custom aliases or multiple results, the entity class overload is usually simpler than declaring a separate `@EntityResult`.

### 24.3. Specialized Dynamic Reports

If the column list is not fixed or you need to stream millions of rows with complex transformations, consider JDBC/`JdbcTemplate`, Hibernate transformers, or dedicated reporting tools. Each mechanism has trade-offs; there is no rule that all native SQL in an app must go through `@SqlResultSetMapping`.

### 24.4. When HQL/Criteria Does Better

If you only need entity filtering, association joins, and simple DTOs, HQL/Criteria API is usually easier to maintain because it uses entity properties instead of physical tables/columns. Use native SQL only when there is a clear advantage: database features, query shape, measured performance, or integrating existing SQL.

## 25. Testing `@SqlResultSetMapping` Against a Real Database

Mapping mistakes often surface only when the query runs. Application startup succeeding does not prove every alias, type, and constructor is right.

### 25.1. Suggested Test Dataset

Seed data:

| Customer | PAID Order | Amount | Notes |
|---:|---:|---:|---|
| 10 | #1 | 100.00 | Numeric scale 2 |
| 10 | #2 | 200.50 | Two orders to test COUNT |
| 20 | #3 | 0.00 | Test zero |
| 30 | None | — | Test GROUP BY returning no row |
| 10 | #4 CANCELLED | 999.00 | Must not be included in PAID sum |
| 40 | Other tenant's order | 500.00 | No cross-tenant leak |

Expected results when the report queries PAID orders in the current tenant:

- Customer 10: `orderCount=2`, `totalAmount=300.50`.
- Customer 20: `orderCount=1`, `totalAmount=0.00`.
- Customer 30: no row if the query starts from `purchase_orders` and groups orders.
- Customer 40: no row.

Do not merely assert the DTO list is non-empty. Assert every field, type, and value—especially two `Long` fields that could easily be swapped.

### 25.2. Integration Test Skeleton

~~~java
@SpringBootTest
class CustomerOrderTotalsMappingTest {
    @Autowired CustomerTotalsRepository reporting;

    @Test
    void mapsNativeAggregateIntoDto() {
        // Arrange:
        // - Create Customer 10 with PAID 100.00, PAID 200.50.
        // - Create CANCELLED 999.00 to prove filtering.
        // - Create Customer 20 with PAID 0.00.
        // - Create another tenant's data.
        // - Flush/commit fixtures, then open a new context.

        List<CustomerOrderTotals> result =
            reporting.findTotalsForCurrentTenant();

        // Assert:
        // - Exact customerId, orderCount, totalAmount.
        // - BigDecimal retains precision.
        // - No CANCELLED or cross-tenant orders.
        // - Exact constructor types, no ClassCastException.
    }
}
~~~

This is a skeleton requiring real fixtures, repositories, annotations, and methods. Use PostgreSQL Testcontainers or a real database matching production; H2 can differ from PostgreSQL in aggregate types, UUID/JSON, timestamps, and alias behavior.

### 25.3. Testing Scalar Types

Useful tests:

1. `COUNT(*)` with 0, 1, many rows, and counts exceeding `Integer` range if simulated.
2. `SUM(numeric)` across multiple rows with fractional decimals.
3. `SUM` over an empty set returning `NULL` or `0` per SQL.
4. `AVG` with many decimal places.
5. `ColumnResult(type=Long.class)` and `BigDecimal.class` matching the constructor.
6. `Timestamp`/`Instant` with non-UTC timezones.
7. Raw UUID and UUID cast to text.
8. Raw JSONB `PGobject` or JSON text.
9. Nullable fields with wrapper types vs. primitive constructors.

### 25.4. Testing Aliases and Constructor Order

Intentionally create test data where `customerId` differs from `orderCount`; e.g., `id=10`, `count=2`. If both values happen to be 1, swapped constructor columns would still pass an overly simple test.

Temporarily rename alias `order_count` to `total_orders` in SQL on a test branch to observe the provider error. The goal is confirming aliases act as a real contract, not just checking compilation.

### 25.5. Testing Entity Mappings

When using `EntityResult`:

- Does the query include the ID and all columns needed for the entity?
- Does the entity share identity with an already-managed entity in the same context?
- Do FK/lazy associations work properly when accessed?
- If a managed entity already holds old state, does the native query return stale state?
- Do duplicate rows from JOINs break paging or expected entity counts?

Do not use DTO `ConstructorResult` tests to infer `EntityResult` behavior; they follow two different lifecycles.

## 26. Observing SQL, Bind Values, and Execution Plans

In development/test, you can enable:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

The bind-parameter logger can print emails, personal IDs, or payment details; do not enable `TRACE` by default in production. Use enough logging to observe SQL shape/aliases while limiting sensitive data in logs.

### 26.1. EXPLAIN ANALYZE

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.customer_id AS customer_id,
    COUNT(*) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_amount
FROM purchase_orders o
WHERE o.tenant_id = 7
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
GROUP BY o.customer_id
ORDER BY total_amount DESC;
~~~

Inspect:

- Actual rows vs. estimated rows.
- Seq Scan / Index Scan and rows filtered.
- HashAggregate vs. GroupAggregate.
- Sorts, memory usage, and disk spills.
- Buffers hit/read and execution time.

Native SQL is not inherently faster than HQL just because it was hand-written. Its advantage lies in syntax/plan control and DB-specific features; actual speed still depends on indexes, cardinality, and filtering.

### 26.2. Candidate Index

For a tenant + status + customer report:

~~~sql
CREATE INDEX idx_orders_tenant_status_customer
ON purchase_orders(tenant_id, status, customer_id);
~~~

An index can assist filtering and grouping, but does not guarantee the optimizer will always pick it. If the report also filters on `created_at` or reads only active data, a different index or partial index may be needed. Every index adds write and storage overhead; choose based on real workloads.

### 26.3. Correct Mapping Does Not Mean Fast Query

`@SqlResultSetMapping` only changes how Hibernate constructs Java results. If the database must scan 10 million rows to `SUM`, using a DTO does not make the database aggregation cheaper. It can reduce entity hydration and data transfer, while scan/sort/aggregate costs must be optimized separately.

## 27. Common Errors Troubleshooting Table

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Unknown SqlResultSetMapping | Misspelled mapping name or unregistered metadata | Check annotation on managed entity and persistence unit |
| Column alias not found | SQL alias differs from `@ColumnResult.name` | Use explicit aliases, sync SQL and mapping |
| Constructor not found | `@ColumnResult` order/types do not match constructor | Check record canonical constructor and types |
| DTO runs but `customerId`/`orderCount` swapped | Two `Long` parameters declared in wrong order | Test with distinct numeric values |
| `ClassCastException` BigInteger to Long | JDBC type differs from Java cast | Use `@ColumnResult(type)`, exact conversion, integration tests |
| `SUM` returns NULL causing NPE | Empty set or nullable column with primitive constructor | Use wrapper type and/or intentional `COALESCE` |
| `BigDecimal` to `Double` loses precision | DTO/mapping chose float type | Use `numeric`/`BigDecimal` for money |
| Enum constructor rejects `String` | Native scalar does not auto-apply `@Enumerated` | Use `String` DTO and convert explicitly |
| Wrong `Instant`/timezone | SQL timestamp/dialect/zone mismatch | Define timezone policy and verify driver |
| JSONB does not become `Map` | `ColumnResult` is not a JSON parser | Cast JSONB to text and parse, or use custom type |
| UUID cast failure | JDBC/SQL returns UUID or text unexpectedly | Declare/cast in SQL and test types |
| `EntityResult` column not found | SQL lacks required entity columns/aliases | Return all columns; use `FieldResult` for custom aliases |
| Two entities share `id` alias | JOIN produces duplicate labels | Prefix aliases and map explicitly |
| `EntityResult` returns stale state | Persistence context already holds entity with same ID | Flush/refresh/clear per transaction semantics |
| Mutating DTO does not update DB | `ConstructorResult` is unmanaged | Write separate entity update workflow |
| Cannot map child `List` in constructor | Each row contains only one record's scalars | Group rows manually or issue separate query |
| Wrong report page total | Counting orders instead of groups, or JOIN multiplies rows | Count the output unit; group/`EXISTS` properly |
| Query leaks cross-tenant data | SQL missing tenant/security predicate | Bind tenant from auth context; test cross-tenant isolation |
| Native SQL passes PostgreSQL, fails H2 | Incompatible SQL types/dialect/casts | Test PostgreSQL with Testcontainers |
| Native DML leaves managed entity stale | SQL does not update identity map | Flush before, clear/refresh within proper scope |
| SQL expression rename breaks DTO | Alias/type contract changed | Version queries/mappings and integration test |

## 28. Comprehensive Practice Exercises

### Exercise A — Working with Native Scalar Results

1. Create `purchase_orders` and `customers` in PostgreSQL.
2. Write native SQL `COUNT` and `SUM` without mapping.
3. Print the actual Java classes of row elements in a test.
4. Try casting count directly to `Long`, observing JDBC/provider dependency.
5. Switch to `Number`/exact conversion or `@ColumnResult(type)`.

### Exercise B — Constructor DTO

1. Create a `CustomerOrderTotals` record with `Long`, `Long`, `BigDecimal`.
2. Declare `@SqlResultSetMapping` with `@ConstructorResult`.
3. Use SQL `GROUP BY customer_id` aliasing all three columns.
4. Invoke `createNativeQuery(sql, "CustomerOrderTotalsMapping")`.
5. Assert types and values, not just row counts.
6. Swap the two `Long` `@ColumnResult` entries in a test to catch the semantic bug.

### Exercise C — EntityResult and FieldResult

1. Write `SELECT o.*` to map the `PurchaseOrder` entity.
2. Query the same ID twice in one persistence context and observe identity.
3. Write a SQL SELECT for `Customer` using aliases `customer_id`, `customer_name`, and `customer_email`.
4. Declare `@FieldResult(name=JavaAttribute, column=SQLAlias)`.
5. Drop a required column and observe the entity extraction error.

### Exercise D — Mixed Results

1. Declare `OrderAndItemCountMapping` with `EntityResult` and `ColumnResult`.
2. Query `PurchaseOrder` together with `COUNT(OrderItem)` via scalar subquery.
3. Read each `Object[]` and inspect the entity and scalar elements.
4. Compare memory usage against returning only a DTO `(orderId, itemCount)`.
5. Avoid to-many JOINs that multiply parent rows.

### Exercise E — NamedNativeQuery and Security

1. Move the reporting SQL into `@NamedNativeQuery`.
2. Link `resultSetMapping` by name.
3. Bind `tenantId` from auth context and a valid status.
4. Test unusual status inputs and dynamic `ORDER BY` using a whitelist.
5. Write a test proving another tenant's data never appears.

### Exercise F — Tricky Types

1. Add an enum/string `status` column to the DTO.
2. Add `created_at` to the DTO as `Instant` or an appropriately converted type.
3. Test `SUM` over an empty set and `COALESCE`.
4. Create `uuid` and `jsonb` columns and test actual scalar mapping on PostgreSQL.
5. Cast JSONB to text and parse, comparing against entity JSON mapping.

### Exercise G — Pagination and SQL Plans

1. Paginate the report by total amount `DESC`, with customer ID as tie-breaker.
2. Write a count query matching the number of customer groups.
3. Run `EXPLAIN ANALYZE` with and without the candidate index.
4. Create a customer with many `OrderItem`s, ensuring no JOIN row multiplication occurs.
5. Compare native DTO performance with an HQL projection for the same use case before drawing conclusions.

## 29. Pre-Production Mapping Checklist

1. Does the query return an **entity or a DTO**? Never use `EntityResult` for aggregate rows.
2. Does every SQL expression have a **stable alias**?
3. Does `@ColumnResult.name` match the `ResultSet` label, including quoting/casing?
4. Does **`@ConstructorResult.columns` order** match the constructor exactly?
5. Are `Long`, `BigDecimal`, `Instant`, `UUID`, and `JSON` tested with the target JDBC driver?
6. Could `NULL` values pass into primitive constructor arguments?
7. If using `EntityResult`, are all PK/FK/version/discriminator/required columns returned?
8. Does a JOIN query cause duplicate aliases or duplicate parent rows?
9. Does the query enforce required tenant/security/soft-delete predicates?
10. Are values bound via parameters, and sort identifiers whitelisted?
11. Do pagination/count queries count the right reporting unit?
12. Are native DML statements mixed with managed entities in the same persistence context?
13. Is a static `NamedNativeQuery` or a dynamic query builder appropriate?
14. Are there integration tests on the real PostgreSQL/target dialect?
15. Have execution plans, transferred data volume, and result-object allocation costs been checked?

## 30. Summary of Options and Principles to Remember

When using native SQL in Hibernate ORM, keep three distinct layers in mind:

~~~mermaid
flowchart LR
    A[Native SQL: tables, columns, expressions] --> B[JDBC ResultSet: aliases and SQL types]
    B --> C{@SqlResultSetMapping}
    C --> D[@EntityResult: managed entity]
    C --> E[@ConstructorResult: DTO]
    C --> F[@ColumnResult: scalar]
    C --> G[Mixed mapping: Object[]]
~~~

- **`@SqlResultSetMapping`** defines a named mapping to decode a native SQL `ResultSet`.
- **`@ColumnResult`** reads a scalar column by alias and desired type; it is not a universal converter for all SQL types.
- **`@ConstructorResult`** invokes a DTO constructor according to the declared column order; DTO field names are not matched automatically against aliases.
- **`@EntityResult`** maps rows into ORM-managed entities and requires complete data for the mapping.
- **`@FieldResult`** binds an entity's persistent attribute name to a SQL alias when the `ResultSet` label differs from the default column name.
- **One `ResultSet` row typically yields one constructor DTO**; mapping does not automatically collapse multiple child rows into a `List`.
- **Native scalar types depend on JDBC/dialect**: `COUNT`, `SUM`, `NULL`, timestamps, enums, JSON, UUIDs, and ARRAYs all require explicit contracts.
- **DTOs are not managed**; modifying a DTO does not trigger an UPDATE via dirty checking.
- **SQL, aliases, types, and constructors form a contract**: changing one requires checking the others.
- **Native SQL does not waive security or performance responsibilities**: tenant isolation, parameter binding, paging/counts, and execution plans must still be designed and tested.

The core lesson is separating **values returned by the database** from **Java objects desired by the application**. Native SQL determines the columns, aliases, and JDBC types; `@SqlResultSetMapping` specifies how Hibernate turns each row into entities, DTOs, or scalars. When aliases, constructor order, and data types are treated as a tested contract, native SQL reports become far clearer, safer, and easier to maintain than guessing casts on `Object[]`.
