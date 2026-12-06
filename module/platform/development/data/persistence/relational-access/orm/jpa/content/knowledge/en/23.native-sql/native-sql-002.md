# Creating and Executing Parameterized Native Queries in JPA

In Java Persistence API (JPA) applications, JPQL is the familiar tool for querying entities. Yet many systems also need **direct SQL**: reporting queries on physical tables, using CTEs or window functions, leveraging PostgreSQL/MySQL/Oracle-specific functions, or executing an SQL statement that has already been tuned and benchmarked.

JPA provides **native queries** via `EntityManager.createNativeQuery(...)`. When passing input data, applications should use **parameter binding** rather than concatenating user values directly into the SQL string. That is the core focus of this lesson.

Minimal example:

~~~java
Query query = entityManager.createNativeQuery(
    "SELECT id, order_number " +
    "FROM purchase_order " +
    "WHERE status = ?"
);

query.setParameter(1, "PAID");

List<?> rows = query.getResultList();
~~~

This snippet highlights four important points:

- `purchase_order` and `order_number` are **actual table and column names in the database**, not Java entity/property names.
- The `?` mark in SQL represents a **bound value**.
- `setParameter(1, "PAID")` binds a value to the first placeholder; JPA positional parameter indices start at **1**.
- `getResultList()` executes the query and retrieves results, whose shape depends on the SELECT clause and result mapping.

This lesson thoroughly covers how to create, bind, and execute native SELECT/INSERT/UPDATE/DELETE statements; receive scalar, `Object[]`, entity, or DTO results; handle dynamic parameters, `IN` lists, `LIKE`, date/time, pagination, SQL injection, transactions, the persistence context, and portability limits.

## 1. How Does Native SQL Differ from JPQL?

JPQL operates on the object model:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
~~~

Native SQL operates on the physical schema:

~~~java
Query query = em.createNativeQuery(
    "SELECT o.id, o.order_number " +
    "FROM purchase_order o " +
    "WHERE o.status = ?"
);

query.setParameter(1, "PAID");
~~~

Comparison table:

| Feature | JPQL | Native SQL |
|---|---|---|
| Names in query | Entities and Java properties | SQL tables, columns, aliases |
| Example | `PurchaseOrder` / `o.totalAmount` | `purchase_order` / `o.total_amount` |
| JOIN | By mapped association | Via FKs and SQL expressions |
| Query translation | Provider translates JPQL to SQL | SQL supplied by the application |
| Named parameters | Standard JPA | Supported by some providers, **not portable** in native queries |
| Positional parameters | Standard JPA | Portable binding approach |
| Entity results | Natural when selecting an entity | Must specify entity result mapping when needed |
| Ability to use DB-specific functions | Limited by JPQL/provider | High |
| Schema/database coupling | Lower | Higher |

**A native query is still a JPA Query.** It can participate in transactions and the persistence context, and supports binding, pagination, hints, and result mapping. However, because the application writes the SQL, JPA cannot guarantee that every SQL statement is portable across databases.

### 1.1. When to Use Native Queries?

Reasonable situations:

1. Needing **CTEs**, **window functions**, JSON/array operations, or full-text search that are inconvenient to express in standard JPQL.
2. Having an optimized reporting SQL query verified against real execution plans.
3. Selecting complex projections across multiple tables, especially when data does not map directly to a single entity.
4. Needing SQL with very specific update conditions, while accepting manual management of the persistence context/optimistic locking.
5. Integrating with a legacy schema where JPQL mapping becomes awkward.

Do not assume native SQL is always faster than JPQL. Two logically equivalent queries can share identical execution plans; performance depends on indexes, row counts, joins, the database, and fetch plans.

## 2. Native Query Processing Flow

~~~text
Java application
      |
      +-- SQL string with ? markers
      |
      +-- EntityManager.createNativeQuery(sql)
      |
      +-- Query.setParameter(1, value)
      |
      v
JPA provider
      |
      +-- Prepares statement and binds values
      +-- Executes via JDBC
      +-- Maps results if requested
      |
      v
JDBC driver / Database
      |
      +-- SELECT: result rows
      +-- DML: affected row count
      |
      v
Query.getResultList()
Query.getSingleResult()
Query.executeUpdate()
~~~

**The `?` mark is a placeholder for a value**, not an instruction to concatenate values into the SQL string in Java. The provider/driver handles binding according to its capabilities. Do not manually turn input values into SQL literal fragments.

Creating a Query does not mean SQL has already executed:

~~~java
Query q = em.createNativeQuery(
    "SELECT id FROM purchase_order WHERE status = ?"
);

q.setParameter(1, "PAID");

// Only here is SELECT execution requested:
List<?> ids = q.getResultList();
~~~

## 3. Illustrative Schema and Entities

This lesson uses a Customer and PurchaseOrder model:

~~~text
customer
    id (PK)
    email (UNIQUE)
    display_name

purchase_order
    id (PK)
    customer_id (FK -> customer.id)
    order_number (UNIQUE)
    status
    total_amount
    created_at
    version
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE customer (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(254) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customer(id),
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_positive_total CHECK (total_amount >= 0)
);

CREATE INDEX idx_order_status_created
ON purchase_order(status, created_at DESC, id DESC);
~~~

Sample data:

~~~text
customer
id | email                 | display_name
---+-----------------------+-------------
 1 | an@example.test       | Nguyễn An
 2 | binh@example.test     | Trần Bình

purchase_order
id | customer_id | order_number | status | total_amount
---+-------------+--------------+--------+-------------
10 | 1           | ORD-0010     | PAID   | 500000.00
11 | 1           | ORD-0011     | NEW    | 200000.00
12 | 2           | ORD-0012     | PAID   | 900000.00
~~~

Simplified Java entities:

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
~~~

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 254)
    private String email;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }
}
~~~

These entities illustrate mappings, not a full domain model. A real project requires business constructors, methods, validation, migrations, and provider/driver-compatible timestamp types.

## 4. Three Important Overloads of `createNativeQuery`

JPA provides typical ways to create queries:

~~~java
Query q1 = em.createNativeQuery(sql);

Query q2 = em.createNativeQuery(
    sql,
    PurchaseOrder.class
);

Query q3 = em.createNativeQuery(
    sql,
    "OrderSummaryMapping"
);
~~~

Meaning:

| API | When to Use |
|---|---|
| `createNativeQuery(sql)` | Scalar or multi-column results, without explicit entity mapping |
| `createNativeQuery(sql, resultClass)` | Results mapped to a supported entity/result class |
| `createNativeQuery(sql, resultSetMappingName)` | Results using a mapping registered via `@SqlResultSetMapping` |

Some JPA providers/versions offer additional generic APIs, but in standard JPA, native queries are typically handled via `Query` and do not automatically become `TypedQuery<PurchaseOrder>` simply because there is a SELECT statement.

### 4.1. When No Mapping Is Provided

Single-column SQL usually returns a list of scalars; multi-column SQL usually returns `Object[]` rows. For aggregate functions, the actual Java type may vary by provider/driver.

### 4.2. When Providing an Entity Result

The provider requires all necessary mapped columns, especially ID, version, and FKs. If the SELECT omits columns, materializing the entity may behave improperly or throw an exception.

### 4.3. When Providing a DTO Mapping

The application can define aliases, types, and constructor argument order. This suits APIs/reporting that only need a subset of fields.

## 5. Positional Parameters: The Portable Approach

With native SQL:

~~~sql
SELECT id, order_number
FROM purchase_order
WHERE status = ?
  AND customer_id = ?
  AND total_amount >= ?
~~~

Binding:

~~~java
Query q = em.createNativeQuery(sql);

q.setParameter(1, "PAID");
q.setParameter(2, 1L);
q.setParameter(3, new BigDecimal("500000.00"));
~~~

Indices `1`, `2`, and `3` correspond to the order of question marks in the SQL statement.

~~~text
SQL:     WHERE status = ? AND customer_id = ? AND total_amount >= ?
                           1                   2                    3

Java:    setParameter(1, "PAID")
         setParameter(2, 1L)
         setParameter(3, BigDecimal)
~~~

### 5.1. JPA Uses 1-Based Positions

Wrong:

~~~java
q.setParameter(0, "PAID");
~~~

Right:

~~~java
q.setParameter(1, "PAID");
~~~

### 5.2. Two Placeholders with the Same Value Still Require Binding Twice

~~~java
Query q = em.createNativeQuery(
    "SELECT id FROM purchase_order " +
    "WHERE customer_id = ? OR approved_by_customer_id = ?"
);

q.setParameter(1, customerId);
q.setParameter(2, customerId);
~~~

The example assumes the schema also has `approved_by_customer_id`. Sharing the same logical value does not merge two placeholders into one.

### 5.3. `?1` Syntax Differs from `?`

JPQL has numbered positional parameters like `?1`. Some providers/frameworks also accept `?1` in native SQL, but if you want a portable JPA native binding pattern, use JDBC-style `?` placeholders and bind JPA positions starting from 1.

If your framework supports `?1` for native SQL, that is behavior to verify by provider/version rather than generalize to every implementation.

### 5.4. Parameter Setting Order

Calling `setParameter(2, ...)` before `setParameter(1, ...)` is not an error if both positions are ultimately correct and bound before execution. However, binding sequentially 1, 2, 3 is usually easier to maintain.

## 6. Named Parameters in Native Queries

In JPQL, named parameters are standard:

~~~java
em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status"
).setParameter("status", OrderStatus.PAID);
~~~

In native SQL, many providers like Hibernate support:

~~~java
Query q = em.createNativeQuery(
    "SELECT id FROM purchase_order WHERE status = :status"
);

q.setParameter("status", "PAID");
~~~

**However, JPA does not guarantee portable named parameter binding for native queries.** Positional parameter binding is the portable option under the core standard contract.

Therefore:

- If the project must run across multiple JPA providers, prefer `WHERE status = ?`.
- If the project is fixed on Hibernate or a supporting provider, named parameters can make long SQL easier to read.
- Retest whenever upgrading providers or switching DBs.
- Do not treat named parameters “working on my machine” as proof of code portability.

### 6.1. Colons Can Conflict with DB Syntax

PostgreSQL has a cast operator:

~~~sql
SELECT some_value::integer
~~~

A named parameter parser might mistake `:` for the start of a parameter. If problems arise, syntax such as:

~~~sql
SELECT CAST(some_value AS INTEGER)
~~~

can be used. Depending on the database, `CAST` may need adjustment. Never “fix” this by concatenating user values directly into SQL.

## 7. Binding Parameters to Prevent SQL Injection

Do not:

~~~java
String sql =
    "SELECT id FROM purchase_order " +
    "WHERE order_number = '" + userInput + "'";

Query q = em.createNativeQuery(sql);
~~~

`userInput` could contain single quotes or content that breaks the statement structure.

Instead:

~~~java
Query q = em.createNativeQuery(
    "SELECT id FROM purchase_order WHERE order_number = ?"
);

q.setParameter(1, userInput);
~~~

The value is passed as **data**, not spliced into SQL syntax.

### 7.1. Why Manual Quote Escaping Is Not Enough

Manually replacing `'` with `''` is not a universal solution across all SQL types, dialects, encodings, and literal kinds. Parameter binding avoids having to manage most of those details manually.

### 7.2. Parameters Do Not Replace Table or Column Names

The following is not a portable way to choose a table:

~~~sql
SELECT * FROM ?
~~~

Similarly:

~~~sql
ORDER BY ?
~~~

does not turn the bound value into a dynamic SQL column name. Placeholders are for **expression values**, not syntax fragments or identifiers.

To sort dynamically, only use a whitelist:

~~~java
public enum OrderSort {
    CREATED_AT,
    TOTAL_AMOUNT,
    ORDER_NUMBER
}
~~~

~~~java
String column = switch (sort) {
    case CREATED_AT -> "created_at";
    case TOTAL_AMOUNT -> "total_amount";
    case ORDER_NUMBER -> "order_number";
};

String direction = descending ? "DESC" : "ASC";

String sql =
    "SELECT id, order_number FROM purchase_order " +
    "WHERE status = ? " +
    "ORDER BY " + column + " " + direction + ", id DESC";
~~~

Both `column` and `direction` are derived from a fixed server-side set of values, not arbitrary SQL fragments sent by a client.

### 7.3. Injection Protection Is Different from Authorization

Even when all parameters are safely bound, a query can still leak data if access control conditions are missing.

~~~java
Query q = em.createNativeQuery(
    "SELECT id, order_number " +
    "FROM purchase_order " +
    "WHERE id = ? AND customer_id = ?"
);

q.setParameter(1, orderId);
q.setParameter(2, authenticatedCustomerId);
~~~

`authenticatedCustomerId` must come from a server-verified identity/security context. Never trust a user-supplied ID as proof of ownership.

## 8. Binding Common Data Types

Example query with three conditions:

~~~java
Query q = em.createNativeQuery(
    "SELECT id FROM purchase_order " +
    "WHERE status = ? " +
    "AND customer_id = ? " +
    "AND total_amount >= ?"
);

q.setParameter(1, "PAID");
q.setParameter(2, 42L);
q.setParameter(3, new BigDecimal("500000.00"));
~~~

### 8.1. String and Enum

With an entity using:

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

and a schema storing strings `NEW`, `PAID`, `CANCELLED`, a native query can bind:

~~~java
q.setParameter(1, OrderStatus.PAID.name());
~~~

Do not assume native SQL automatically knows a `?` corresponds to a field with `@Enumerated` or an `AttributeConverter`. If the database uses a native enum or custom numeric/string encoding, binding must match the actual encoding.

### 8.2. Long and Numeric Types

~~~java
q.setParameter(2, Long.valueOf(42));
~~~

Use the Java type corresponding to the BIGINT column. When the DB returns numeric scalar results, the Java type may not be strictly Long even if the parameter was bound as Long.

### 8.3. BigDecimal

~~~java
q.setParameter(
    3,
    new BigDecimal("500000.00")
);
~~~

For monetary amounts, avoid `double` when decimal precision is required. Check column precision/scale against migrations.

### 8.4. Boolean

~~~java
q.setParameter(1, true);
~~~

works in many BOOLEAN column cases. With legacy schemas using `Y/N` or `0/1`, bind the exact DB representation.

### 8.5. Date and Time

Example filtering within a range:

~~~text
created_at >= 2026-01-01T00:00:00Z
created_at <  2026-02-01T00:00:00Z
~~~

Java:

~~~java
Instant from = Instant.parse(
    "2026-01-01T00:00:00Z"
);

Instant untilExclusive = Instant.parse(
    "2026-02-01T00:00:00Z"
);
~~~

Query:

~~~java
Query q = em.createNativeQuery(
    "SELECT id, order_number FROM purchase_order " +
    "WHERE created_at >= ? AND created_at < ?"
);

q.setParameter(1, Timestamp.from(from));
q.setParameter(2, Timestamp.from(untilExclusive));
~~~

`Timestamp` is a commonly used binding type with JDBC, though `TIMESTAMP WITH TIME ZONE` handling depends on mapping, provider, and driver. When using `Instant`, `OffsetDateTime`, or JDBC 4.2 types, verify precision/timezone on the actual stack.

**Half-open intervals** `[from, untilExclusive)` usually avoid end-of-day bugs compared to constructing `23:59:59.999...`.

### 8.6. Converting Local Dates to Exact Instants

If the UI uses dates in the Vietnam time zone:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = LocalDate.of(2026, 1, 1)
    .atStartOfDay(zone)
    .toInstant();

Instant end = LocalDate.of(2026, 2, 1)
    .atStartOfDay(zone)
    .toInstant();
~~~

The conversion must belong to the business contract, rather than letting the repository guess that LocalDate is UTC.

## 9. Null Is Not Handled Like Normal Equality

SQL:

~~~sql
WHERE some_column = ?
~~~

with a null parameter **is not equivalent to**:

~~~sql
WHERE some_column IS NULL
~~~

Under SQL three-valued logic, equality comparison with NULL does not yield TRUE.

To match rows with null values, use `IS NULL`. When an optional filter is not provided, usually **omit the condition** from the SQL statement. If binding a typed null explicitly is desired, some providers/drivers require additional SQL type metadata or a compatible cast.

Example optional filter:

~~~java
StringBuilder sql = new StringBuilder(
    "SELECT id FROM purchase_order WHERE status = ?"
);

List<Object> args = new ArrayList<>();
args.add("PAID");

if (customerId != null) {
    sql.append(" AND customer_id = ?");
    args.add(customerId);
}
~~~

When binding:

~~~java
Query q = em.createNativeQuery(sql.toString());

for (int i = 0; i < args.size(); i++) {
    q.setParameter(i + 1, args.get(i));
}
~~~

Thus, a null filter is not turned into `customer_id = NULL` causing wrong results.

## 10. Selecting One Column: Scalar Result

~~~java
Query q = em.createNativeQuery(
    "SELECT order_number " +
    "FROM purchase_order WHERE id = ?"
);

q.setParameter(1, 10L);

String number = (String) q.getSingleResult();
~~~

Because a single text column is selected, the result is normally a String scalar, not `Object[]`.

### 10.1. `getSingleResult()` When There Are No Rows

If no result is found, JPA usually throws `NoResultException`. If more than one row is found, it may throw `NonUniqueResultException`.

Example:

~~~java
public Optional<String> findOrderNumber(
        EntityManager em, long orderId) {

    Query q = em.createNativeQuery(
        "SELECT order_number " +
        "FROM purchase_order WHERE id = ?"
    );

    q.setParameter(1, orderId);

    try {
        return Optional.of(
            (String) q.getSingleResult()
        );
    } catch (NoResultException ex) {
        return Optional.empty();
    }
}
~~~

This example assumes `order_number` is NOT NULL. For nullable columns, distinguish “no row” from “row containing NULL”.

### 10.2. `getResultList()` When There Are No Rows

`getResultList()` returns an empty list, rather than throwing `NoResultException` simply because no matches were found.

## 11. SELECT COUNT and Returned Numeric Types

~~~java
Query q = em.createNativeQuery(
    "SELECT COUNT(*) " +
    "FROM purchase_order WHERE status = ?"
);

q.setParameter(1, "PAID");

Number raw = (Number) q.getSingleResult();
long count = raw.longValue();
~~~

Native `COUNT(*)` may be returned by the driver/provider as `Long`, `BigInteger`, or another `Number` type. Therefore:

~~~java
Long count = (Long) q.getSingleResult();
~~~

is not a safe assumption across all environments without a specific result mapping.

In addition, `COUNT(*)` returns an aggregate scalar; do not cast the result to `PurchaseOrder`.

## 12. Selecting Multiple Columns: Object[]

~~~java
Query q = em.createNativeQuery(
    "SELECT id, order_number, total_amount " +
    "FROM purchase_order " +
    "WHERE status = ? " +
    "ORDER BY id"
);

q.setParameter(1, "PAID");

List<?> rows = q.getResultList();
~~~

Each row is normally `Object[]`:

~~~java
for (Object value : rows) {
    Object[] columns = (Object[]) value;

    long id = ((Number) columns[0]).longValue();
    String number = (String) columns[1];
    BigDecimal amount = (BigDecimal) columns[2];

    System.out.println(id + " " + number + " " + amount);
}
~~~

`BigDecimal` fits NUMERIC(14,2) columns in many providers/drivers, though actual runtime types should still be verified.

### 12.1. Column Order Is the Contract

~~~text
SELECT id, order_number, total_amount

columns[0] = id
columns[1] = order_number
columns[2] = total_amount
~~~

If the order changes in SQL without updating Java, index-based mapping can fail. For multi-column or long-lived queries, create an explicit DTO or use `@SqlResultSetMapping`.

### 12.2. Scalar Projections Are Not Managed Entities

Selecting only three scalar columns does not cause JPA to create a full PurchaseOrder entity with dirty checking. This is projection data. If entity lifecycle is needed, map to an entity.

## 13. Materializing Native Results into Entities

JPA has an overload:

~~~java
Query q = em.createNativeQuery(
    "SELECT o.* " +
    "FROM purchase_order o " +
    "WHERE o.status = ?",
    PurchaseOrder.class
);

q.setParameter(1, "PAID");

List<?> results = q.getResultList();

for (Object item : results) {
    PurchaseOrder order = (PurchaseOrder) item;
    System.out.println(order.getOrderNumber());
}
~~~

`resultClass = PurchaseOrder.class` instructs the provider to map the result set to the entity.

### 13.1. Sufficient Mapped Columns Required

PurchaseOrder includes:

- `id`.
- `customer_id` for the Customer association.
- `order_number`.
- `status`.
- `total_amount`.
- `created_at`.
- `version`.

The statement:

~~~sql
SELECT id, order_number
FROM purchase_order
~~~

may **not be enough** to materialize a complete PurchaseOrder. The provider may report missing columns or behave improperly during entity hydration. Select all required columns or switch to a DTO projection if only a subset is needed.

### 13.2. Caution with SELECT * on JOINs

~~~sql
SELECT *
FROM purchase_order o
JOIN customer c ON c.id = o.customer_id
~~~

may return two columns named `id`, creating mapping ambiguity. When the result is an entity from one table, explicitly select that entity's columns or use aliases/result mapping.

### 13.3. Entities Received from Native Queries May Already Be Managed

If a query maps to entities, JPA may return objects already present in the persistence context's identity map. Thus:

- Do not deduce that native SELECT always creates fresh Java instances.
- Do not deduce that previously managed entities have all fields refreshed merely because SQL ran.
- To refresh state from the DB, `em.refresh(...)` or `clear()/reload` in the proper context may be needed.
- Unflushed changes must be handled before clearing/refreshing to avoid data loss.

## 14. Mapping Native Results to DTOs

Example Java record DTO:

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;

public record OrderSummary(
    Long id,
    String orderNumber,
    BigDecimal totalAmount
) {}
~~~

You can map manually from `Object[]`, or use `@SqlResultSetMapping` with `@ConstructorResult` to reduce index dependency across the codebase.

### 14.1. Registering SqlResultSetMapping

Place the annotation on a JPA-recognized entity:

~~~java
@Entity
@Table(name = "purchase_order")
@SqlResultSetMapping(
    name = "OrderSummaryMapping",
    classes = @ConstructorResult(
        targetClass = OrderSummary.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "number", type = String.class),
            @ColumnResult(name = "amount", type = BigDecimal.class)
        }
    )
)
public class PurchaseOrder {
    // Full entity fields and mappings.
}
~~~

The snippet shows only the relevant annotations; `PurchaseOrder` requires the entity mappings shown earlier.

### 14.2. Query with Aliases Matching the Mapping

~~~java
Query q = em.createNativeQuery(
    "SELECT o.id AS order_id, " +
    "       o.order_number AS number, " +
    "       o.total_amount AS amount " +
    "FROM purchase_order o " +
    "WHERE o.status = ?",
    "OrderSummaryMapping"
);

q.setParameter(1, "PAID");

List<?> rows = q.getResultList();

for (Object value : rows) {
    OrderSummary summary = (OrderSummary) value;
    System.out.println(summary);
}
~~~

Alias names and column order in `@ConstructorResult` must match the DTO constructor. `@ColumnResult.type` declares the expected result type; conversion capability still depends on the DB/provider.

### 14.3. Benefits of DTOs

- No need to load all columns of an entity.
- Avoids creating unnecessary managed objects.
- Clear API response contract.
- Reduces lazy-loading risks during JSON serialization.
- Can combine data from multiple tables or aggregates.
- Easy to test aliases/types after SQL changes.

### 14.4. EntityResult and FieldResult

For more complex mappings, JPA also provides `@EntityResult` and `@FieldResult` to specify column aliases for entities. This is helpful when queries join multiple tables or aliases do not match original mapping names.

Do not assume `SELECT a.*, b.*` will automatically build two clean entities without explicitly declaring the meaning of each column.

## 15. Named Native Queries

Reused SQL can be declared with `@NamedNativeQuery`:

~~~java
@Entity
@Table(name = "purchase_order")
@NamedNativeQuery(
    name = "PurchaseOrder.findPaidNative",
    query = "SELECT o.* " +
            "FROM purchase_order o " +
            "WHERE o.status = ? " +
            "ORDER BY o.created_at DESC",
    resultClass = PurchaseOrder.class
)
public class PurchaseOrder {
    // Entity mapping.
}
~~~

Execution:

~~~java
Query q = em.createNamedQuery(
    "PurchaseOrder.findPaidNative"
);

q.setParameter(1, "PAID");

List<?> orders = q.getResultList();
~~~

Distinguish:

- `@NamedQuery`: body is **JPQL**.
- `@NamedNativeQuery`: body is **native SQL**.

Putting SQL inside a named native query does not make it portable across all DBs; it simply clarifies the query name, metadata, and registration location.

### 15.1. Query Hints in Named Native Queries

`@QueryHint` can be declared for timeouts or provider-specific options, subject to JPA/provider/driver version. Acceptance of a hint does not guarantee the DB enforces it exactly as expected.

## 16. Adding Dynamic Conditions and Binding Positional Parameters

A search API has optional filters: status, customerId, and minTotal.

~~~java
public List<?> searchOrders(
        EntityManager em,
        String status,
        Long customerId,
        BigDecimal minTotal) {

    StringBuilder sql = new StringBuilder(
        "SELECT id, order_number, total_amount " +
        "FROM purchase_order WHERE 1 = 1"
    );

    List<Object> params = new ArrayList<>();

    if (status != null) {
        sql.append(" AND status = ?");
        params.add(status);
    }

    if (customerId != null) {
        sql.append(" AND customer_id = ?");
        params.add(customerId);
    }

    if (minTotal != null) {
        sql.append(" AND total_amount >= ?");
        params.add(minTotal);
    }

    sql.append(" ORDER BY id DESC");

    Query q = em.createNativeQuery(sql.toString());

    for (int i = 0; i < params.size(); i++) {
        q.setParameter(i + 1, params.get(i));
    }

    return q.getResultList();
}
~~~

Here, the appended SQL parts are **fixed server-defined fragments**. Dynamic values are always supplied via `setParameter`.

### 16.1. Why Is This Not Like Concatenating Input into SQL?

There is a major difference between:

~~~java
sql.append(" AND status = ?");
params.add(status);
~~~

and:

~~~java
sql.append(" AND status = '" + status + "'");
~~~

The first binds the value, whereas the second splices a literal directly and introduces SQL injection risk.

### 16.2. Always Distinguish Null from Actual Values

- `status == null`: do not add the condition.
- `minTotal == BigDecimal.ZERO`: may be a valid filter condition.
- `customerId == 0`: may be invalid input; do not silently ignore it.
- Empty filter lists: semantics must be defined.
- If a tenant restriction is mandatory, **never** allow the client to omit the tenant condition.

### 16.3. When Dynamic Queries Grow Too Complex

If there are many AND/OR groups, JOINs, EXISTS, and COUNTs sharing the same filter set, Criteria API or a dedicated SQL query builder may be easier to maintain than manual string concatenation. Native SQL remains suitable when DB-specific features are needed, provided filters and parameters are designed clearly.

## 17. Native IN with Parameter Lists

Suppose you need Orders whose IDs are in a list:

~~~java
List<Long> ids = List.of(10L, 11L, 12L);
~~~

SQL:

~~~sql
SELECT id, order_number
FROM purchase_order
WHERE id IN (?, ?, ?)
~~~

Do not assume that:

~~~java
Query q = em.createNativeQuery(
    "SELECT id FROM purchase_order WHERE id IN (?)"
);

q.setParameter(1, ids);
~~~

will automatically be expanded into three parameters by every JPA provider. **Native collection/list parameter expansion is not guaranteed to be portable.**

### 17.1. Generating Placeholders by Element Count

~~~java
public List<?> findByIds(
        EntityManager em,
        List<Long> ids) {

    if (ids == null || ids.isEmpty()) {
        return List.of();
    }

    if (ids.size() > 500) {
        throw new IllegalArgumentException(
            "Too many IDs"
        );
    }

    String placeholders = String.join(
        ", ",
        Collections.nCopies(ids.size(), "?")
    );

    Query q = em.createNativeQuery(
        "SELECT id, order_number " +
        "FROM purchase_order " +
        "WHERE id IN (" + placeholders + ") " +
        "ORDER BY id"
    );

    for (int i = 0; i < ids.size(); i++) {
        q.setParameter(i + 1, ids.get(i));
    }

    return q.getResultList();
}
~~~

Only the **count of ? marks** is generated from the list size; ID values are always bound.

### 17.2. Empty Lists Need a Convention

`IN ()` is invalid SQL in many DBs. Define whether:

- An empty list means “no IDs” → return an empty List.
- An empty list means “no filter” → omit the IN clause.
- An empty list is invalid → validation error.

Never accidentally turn an empty list into a query that returns all records.

### 17.3. Very Large Lists

A list of tens of thousands of IDs can exceed bind parameter limits, produce huge SQL, or yield poor query plans. You may need batching, temporary/staging tables, joining a reference table, array/table-valued parameters, or verified provider/DB extensions.

## 18. LIKE with Parameters and Wildcard Characters

Searching order codes containing a keyword:

~~~java
Query q = em.createNativeQuery(
    "SELECT id, order_number " +
    "FROM purchase_order " +
    "WHERE LOWER(order_number) LIKE ? " +
    "ORDER BY id"
);

String keyword = "ord";

q.setParameter(
    1,
    "%" + keyword.toLowerCase(Locale.ROOT) + "%"
);
~~~

Parameter binding protects the SQL structure. However, `%` and `_` inside the keyword itself are still interpreted as LIKE wildcards.

### 18.1. Searching Literal Strings Containing `%`

If a user enters `50%` and wants to match a literal `%` character, use an escape rule:

~~~java
private static String escapeLike(String input) {
    return input
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}
~~~

SQL:

~~~sql
SELECT id, order_number
FROM purchase_order
WHERE LOWER(order_number) LIKE ? ESCAPE '!'
~~~

Bind:

~~~java
String pattern =
    "%" + escapeLike(keyword.toLowerCase(Locale.ROOT)) + "%";

q.setParameter(1, pattern);
~~~

`ESCAPE '!'` syntax must be verified on the target database. This addresses **LIKE semantics**, not a substitute for parameter binding.

### 18.2. LIKE Is Not Necessarily Fast

Patterns like `'%abc%'` with a leading wildcard struggle to use standard B-tree indexes. For large data volumes, consider full-text/trigram indexes or a search engine as required.

## 19. Paginating Native Queries

Native `Query` supports standard JPA APIs:

~~~java
q.setFirstResult(offset);
q.setMaxResults(pageSize);
~~~

Example:

~~~java
Query q = em.createNativeQuery(
    "SELECT id, order_number, total_amount " +
    "FROM purchase_order " +
    "WHERE status = ? " +
    "ORDER BY created_at DESC, id DESC"
);

q.setParameter(1, "PAID");

int page = 0;
int pageSize = 20;

q.setFirstResult(page * pageSize);
q.setMaxResults(pageSize);

List<?> rows = q.getResultList();
~~~

The provider/dialect can translate pagination into LIMIT/OFFSET, FETCH FIRST, or another technique.

### 19.1. A Stable ORDER BY Is Mandatory

Without ORDER BY, the database guarantees no row order. When paginating, users may receive different rows across reads.

Use:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

`id` serves as a tie-breaker when multiple orders share the same `created_at`. Even with stable sorting, concurrent inserts/updates can shift offset pages; keyset pagination may suit large feeds.

### 19.2. Validate and Prevent Overflow

~~~java
if (page < 0 || pageSize < 1 || pageSize > 100) {
    throw new IllegalArgumentException("Invalid pagination");
}

int offset = Math.multiplyExact(page, pageSize);

q.setFirstResult(offset);
q.setMaxResults(pageSize);
~~~

Capping row counts protects memory and latency. The limit of 100 is just an example and should be tuned to the use case.

### 19.3. Handwriting LIMIT/OFFSET Can Be DB-Dependent

~~~sql
LIMIT ? OFFSET ?
~~~

is common in some databases but does not share identical syntax across all DBs. If keeping pagination logic in the JPA API, prefer `setFirstResult`/`setMaxResults` when the provider supports native queries properly on the target dialect.

## 20. Separate COUNT Query for Pagination

Data query:

~~~java
Query data = em.createNativeQuery(
    "SELECT id, order_number FROM purchase_order " +
    "WHERE status = ? " +
    "ORDER BY created_at DESC, id DESC"
);

data.setParameter(1, "PAID");
data.setFirstResult(0);
data.setMaxResults(20);
~~~

Count query:

~~~java
Query countQuery = em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_order " +
    "WHERE status = ?"
);

countQuery.setParameter(1, "PAID");

long total =
    ((Number) countQuery.getSingleResult()).longValue();
~~~

If the data query adds filters for customerId, date range, or tenant, the count query must apply the exact same logic. Do not let the UI display 1,000 pages while the actual list has only a few rows because the count missed a filter.

### 20.1. To-Many JOINs Can Overcount

~~~sql
SELECT COUNT(*)
FROM purchase_order o
JOIN order_line l ON l.order_id = o.id
WHERE l.product_id = ?
~~~

If an Order has multiple matching lines, COUNT(*) counts multiple joined rows. To count unique Orders, use `COUNT(DISTINCT o.id)` or an appropriate EXISTS structure.

~~~sql
SELECT COUNT(*)
FROM purchase_order o
WHERE EXISTS (
    SELECT 1
    FROM order_line l
    WHERE l.order_id = o.id
      AND l.product_id = ?
)
~~~

## 21. JOINs and Reporting Results

Example fetching order info together with customer name:

~~~java
Query q = em.createNativeQuery(
    "SELECT o.order_number, " +
    "       c.display_name, " +
    "       o.total_amount " +
    "FROM purchase_order o " +
    "JOIN customer c ON c.id = o.customer_id " +
    "WHERE o.status = ? " +
    "ORDER BY o.created_at DESC"
);

q.setParameter(1, "PAID");
~~~

Manual mapping:

~~~java
for (Object value : q.getResultList()) {
    Object[] row = (Object[]) value;

    String orderNumber = (String) row[0];
    String customerName = (String) row[1];
    BigDecimal total = (BigDecimal) row[2];

    // Build DTO or compute report metrics.
}
~~~

You can define:

~~~java
public record OrderReportRow(
    String orderNumber,
    String customerName,
    BigDecimal total
) {}
~~~

and convert each row to a record. For larger reports, use result mapping or a consistent converter class rather than letting controllers depend directly on `Object[]`.

## 22. CTEs and Window Functions with Parameter Binding

A prominent benefit of native SQL is leveraging database capabilities.

PostgreSQL example: select the top N PAID orders by amount for each customer.

~~~sql
WITH ranked_orders AS (
    SELECT
        o.id,
        o.order_number,
        o.customer_id,
        o.total_amount,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.total_amount DESC, o.id DESC
        ) AS amount_rank
    FROM purchase_order o
    WHERE o.status = ?
)
SELECT
    id,
    order_number,
    customer_id,
    total_amount,
    amount_rank
FROM ranked_orders
WHERE amount_rank <= ?
ORDER BY customer_id, amount_rank
~~~

JPA:

~~~java
Query q = em.createNativeQuery(sql);

q.setParameter(1, "PAID");
q.setParameter(2, topN);

List<?> rows = q.getResultList();
~~~

Here `ROW_NUMBER() OVER (...)` is SQL analytics, while `topN` is bound as a value. This is not a portable example across all databases; syntax support and result types must be checked on the target DB.

## 23. Conditional Native UPDATE

Example cancelling a NEW order:

~~~java
Query q = em.createNativeQuery(
    "UPDATE purchase_order " +
    "SET status = ? " +
    "WHERE id = ? AND status = ?"
);

q.setParameter(1, OrderStatus.CANCELLED.name());
q.setParameter(2, orderId);
q.setParameter(3, OrderStatus.NEW.name());

int updated = q.executeUpdate();
~~~

Meanings:

- `updated = 1`: one matching row was updated.
- `updated = 0`: either the ID does not exist or the status is no longer NEW.
- An appropriate transaction is required to perform DML.
- `executeUpdate()` does not mean the transaction has committed.
- Native UPDATE does not automatically invoke entity setters/callbacks as updating a managed entity does.
- Previously loaded managed entities may still hold stale state.

### 23.1. Resource-Local Transaction

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Query q = em.createNativeQuery(
        "UPDATE purchase_order " +
        "SET status = ? WHERE id = ? AND status = ?"
    );

    q.setParameter(1, "CANCELLED");
    q.setParameter(2, orderId);
    q.setParameter(3, "NEW");

    int updated = q.executeUpdate();

    tx.commit();

    System.out.println("Updated: " + updated);
} catch (RuntimeException original) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackError) {
            original.addSuppressed(rollbackError);
        }
    }
    throw original;
} finally {
    em.close();
}
~~~

In Spring/JTA container-managed transactions, use the transaction manager/interceptor rather than calling `em.getTransaction().begin()` on a JTA EntityManager.

### 23.2. Affected Rows Do Not Prove Commit

You can have:

~~~text
BEGIN
  UPDATE ...          -- 1 row
  executeUpdate() = 1
ROLLBACK
~~~

After rollback, the DB can revert to its initial state. Committing belongs to the transaction owner.

## 24. Native UPDATE and Optimistic Locking

Suppose PurchaseOrder uses:

~~~java
@Version
private long version;
~~~

A normal native SQL statement:

~~~sql
UPDATE purchase_order
SET status = 'CANCELLED'
WHERE id = 10
~~~

**does not automatically** make JPA increment `version`. If optimistic concurrency is needed, the native SQL must express the version condition.

~~~java
Query q = em.createNativeQuery(
    "UPDATE purchase_order " +
    "SET status = ?, version = version + 1 " +
    "WHERE id = ? AND version = ? AND status = ?"
);

q.setParameter(1, "CANCELLED");
q.setParameter(2, orderId);
q.setParameter(3, expectedVersion);
q.setParameter(4, "NEW");

int affected = q.executeUpdate();

if (affected != 1) {
    throw new IllegalStateException(
        "Order changed, missing, or not cancellable"
    );
}
~~~

This is optimistic concurrency **designed in SQL**, not automatically added by JPA to native UPDATEs.

If `affected = 0`, the cause could be a missing ID, changed version, or mismatched status. If business logic must distinguish them, additional queries/logic and appropriate concurrency control are needed.

### 24.1. Entities in the Persistence Context Can Become Stale

Even when SQL increments the version, an already-managed PurchaseOrder object may still hold the old version. Do not keep using that object for writes without a refresh/clear strategy or a separate transaction.

## 25. Parameterized Native INSERT

Suppose there is an audit table:

~~~sql
CREATE TABLE audit_event (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,
    reference_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

You can use:

~~~java
Query q = em.createNativeQuery(
    "INSERT INTO audit_event " +
    "(event_type, reference_id, created_at) " +
    "VALUES (?, ?, ?)"
);

q.setParameter(1, "ORDER_CANCELLED");
q.setParameter(2, orderId);
q.setParameter(3, Timestamp.from(Instant.now()));

int inserted = q.executeUpdate();
~~~

Native INSERT does not automatically:

- Create a managed AuditEvent entity.
- Invoke `@PrePersist` on the entity when going straight through SQL.
- Apply `@GeneratedValue` at the JPA layer.
- Cascade to other entities in the graph.
- Portably return generated keys through `executeUpdate()`.

If JPA entity lifecycle and generated IDs are needed, `em.persist(auditEvent)` may be simpler.

### 25.1. RETURNING Is DB-Specific

PostgreSQL supports `INSERT ... RETURNING id`, but how results are retrieved from a native DML query through JPA depends on the provider and database. Do not assume all JPA DB setups share the same API for receiving generated keys from native INSERTs.

## 26. Parameterized Native DELETE

Example deleting a customer's own draft order:

~~~java
Query q = em.createNativeQuery(
    "DELETE FROM purchase_order " +
    "WHERE id = ? AND customer_id = ? AND status = ?"
);

q.setParameter(1, orderId);
q.setParameter(2, authenticatedCustomerId);
q.setParameter(3, "NEW");

int deleted = q.executeUpdate();
~~~

This is direct DML:

- Requires an appropriate transaction.
- Subject to FK, UNIQUE/CHECK constraints, and DB triggers.
- Does not automatically run all JPA entity callbacks.
- Does not automatically propagate cascade/orphanRemoval across the entity graph like `em.remove(order)`.
- Can leave stale entities in the context.
- If the DB has `ON DELETE CASCADE`, the DB deletes child rows under DB rules, which differ from JPA cascade mechanisms.

If the system must retain order history, consider soft delete/business status rather than physical deletion.

### 26.1. Do Not Use Native DELETE to Bypass Business Rules

A service may have a rule “only delete NEW orders with no payments recorded”. If SQL is simply:

~~~sql
DELETE FROM purchase_order WHERE id = ?
~~~

it can violate business rules even without causing SQL injection. Put protected business conditions into the SQL/transaction, and add constraints/locking under concurrency.

## 27. Native DML and the Persistence Context Do Not Synchronize Automatically

This is the easiest pitfall when combining native SQL with ORM.

Suppose:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);
~~~

Then execute:

~~~java
em.createNativeQuery(
    "UPDATE purchase_order SET status = ? WHERE id = ?"
)
.setParameter(1, "PAID")
.setParameter(2, orderId)
.executeUpdate();
~~~

What can happen:

~~~text
Managed Java object: order.status = NEW
Database row:        purchase_order.status = PAID
~~~

Native UPDATE is not equivalent to calling `order.markPaid()` on a managed entity, and JPA does not necessarily update fields on already-loaded objects.

### 27.1. Refreshing the Entity

When state needs to be reloaded:

~~~java
em.refresh(order);
~~~

However, `refresh` can overwrite unflushed changes on the managed object. Place it in a clear business workflow.

### 27.2. Clear and Reload

~~~java
em.flush(); // If there are pending changes that need to be kept.
em.clear(); // Detach managed entities.

PurchaseOrder reloaded =
    em.find(PurchaseOrder.class, orderId);
~~~

`clear()` can discard unflushed pending changes, so do not call it blindly as a “sync everything” button without understanding current state.

### 27.3. Avoid Conflicting Native DML and Dirty Checking

If a managed entity holds old state while updated via native SQL, a later dirty-state flush could overwrite data or trigger a version conflict. When combining two write paths on the same row, explicitly define ordering and state ownership.

## 28. Flush Before Native SELECT When Pending Changes Must Be Seen

Example service modifying a managed entity:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.markPaid();
~~~

Then running a native COUNT:

~~~java
Query q = em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_order WHERE status = ?"
);

q.setParameter(1, "PAID");
long paidCount =
    ((Number) q.getSingleResult()).longValue();
~~~

If the SQL UPDATE has not flushed, the database may not reflect the managed object's change yet.

### 28.1. AUTO and COMMIT

`FlushModeType.AUTO` specifies that the JPA provider must ensure pending changes that could affect query results are reflected within the appropriate transaction context, via flush or an equivalent mechanism.

With `FlushModeType.COMMIT`, the effect of unflushed pending changes on queries prior to commit is not guaranteed by the standard.

Native queries can make it harder for the provider to accurately analyze involved tables compared to JPQL. Actual behavior varies by provider and API.

### 28.2. Explicit Flush When a Definite Boundary Is Needed

~~~java
em.flush();

Query q = em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_order WHERE status = ?"
);

q.setParameter(1, "PAID");

long count =
    ((Number) q.getSingleResult()).longValue();
~~~

`flush()` synchronizes SQL within the current transaction; **it does not commit**. Other transactions remain subject to isolation rules, and rollback can still undo flushed effects.

### 28.3. Bulk DML and Clear Do Not Replace Flush

Calling `em.clear()` before flushing can lose unsynchronized managed changes. Calling bulk SQL without handling old state can leave managed entities stale. Tailor the workflow to the use case rather than applying a blind formula.

## 29. Native Queries in Spring Data JPA

If an application uses Spring Data, native queries can be declared on a repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = "SELECT o.* " +
                "FROM purchase_order o " +
                "WHERE o.status = ?1",
        nativeQuery = true
    )
    List<PurchaseOrder> findByStatusNative(String status);
}
~~~

`@Query(nativeQuery = true)` is a Spring Data JPA feature. How Spring Data handles `?1` parameters and mappings can depend on the framework/provider; do not equate it entirely with the portable contract of plain JPA `EntityManager.createNativeQuery`.

### 29.1. DML in Spring Data

For UPDATE/DELETE via repository annotations, `@Modifying` and transactions are typically used:

~~~java
@Modifying
@Transactional
@Query(
    value = "UPDATE purchase_order " +
            "SET status = ?1 " +
            "WHERE id = ?2 AND status = ?3",
    nativeQuery = true
)
int changeStatus(
    String nextStatus,
    Long orderId,
    String expectedStatus
);
~~~

`@Modifying` is a **Spring Data** API, not standard JPA. When using EntityManager directly with `executeUpdate()`, this annotation is not needed.

### 29.2. @Transactional Does Not Mean Commit Inside the Repository

A repository may join an application service's transaction. `executeUpdate()` or returning from a repository **does not prove the outer transaction has committed**. The transaction manager determines commit/rollback boundaries.

### 29.3. ReadOnly Does Not Make SQL Unwritable

Spring's `@Transactional(readOnly = true)` is a transaction/framework setting; do not use it as a substitute for security rules or database permissions. Read-only optimization behavior depends on the transaction manager/provider.

## 30. Query Hints, Timeouts, and Native SQL

A native query can set a timeout:

~~~java
Query q = em.createNativeQuery(
    "SELECT id FROM purchase_order WHERE status = ?"
);

q.setParameter(1, "PAID");
q.setHint(
    "jakarta.persistence.query.timeout",
    3000
);
~~~

`3000` requests 3,000 ms per the JPA hint. However, the timeout may not stop precisely at millisecond 3,000; the provider, JDBC driver, and DB determine enforcement.

Do not conclude a hint took effect just because `setHint` did not throw an exception. A provider may ignore unrecognized hints. If timeout is a critical requirement, test with a controlled slow query on the real stack.

### 30.1. Query Timeout vs. Lock Timeout

`jakarta.persistence.query.timeout` relates to query execution time; `jakarta.persistence.lock.timeout` relates to waiting for locks in pessimistic locking scenarios.

Native SQL containing `FOR UPDATE` or locking clauses may have DB-specific lock timeout handling. Do not conflate these two concepts.

## 31. Locking with Native SQL

PostgreSQL example:

~~~sql
SELECT id, status
FROM purchase_order
WHERE id = ?
FOR UPDATE
~~~

JPA:

~~~java
Query q = em.createNativeQuery(
    "SELECT id, status " +
    "FROM purchase_order " +
    "WHERE id = ? FOR UPDATE"
);

q.setParameter(1, orderId);

Object[] row = (Object[]) q.getSingleResult();
~~~

`FOR UPDATE` is SQL syntax; details of NOWAIT, SKIP LOCKED, lock timeout, and lock scope depend on the database. The query needs an appropriate transaction and should not hold locks while waiting on external non-DB APIs.

If the application only needs to update a status conditionally, a native UPDATE with a state/version WHERE clause can be simpler with fewer round-trips than SELECT FOR UPDATE followed by UPDATE, chosen according to specific concurrency semantics.

## 32. Checklist When Queries Fail

| Symptom | Possible Cause | Resolution |
|---|---|---|
| SQL grammar error | Wrong table/column name or DB syntax | Check actual schema/dialect |
| Bind index 0 error | JPA uses 1-based positional indices | Start from 1 |
| Missing parameter | Unbound placeholder remains | Count `?` marks and bindings |
| Incorrect enum binding | SQL column stores string/number/native enum differently | Use matching encoding |
| Query returns no result | WHERE does not match | Use list or handle NoResultException |
| NonUniqueResultException | getSingleResult on multi-row query | Add unique condition or use list |
| ClassCastException | Scalar returned type differs from assumption | Check Number/JDBC result type |
| Entity hydration error | SELECT omits mapped columns | Select all columns or use DTO |
| JOIN returns duplicate IDs | To-many join multiplies rows | DISTINCT/EXISTS |
| IN list query fails | Collection not automatically expanded | Build placeholders or use extension |
| LIKE matches wrong rows | Wildcards not escaped | Use ESCAPE for literal searches |
| DML outside transaction | Missing valid transaction | Set proper boundaries |
| Getter still stale after SQL UPDATE | Managed entity is stale | Controlled refresh/clear-reload |
| Optimistic conflict on UPDATE | Version/where mismatch | Check expected version/affected rows |
| FK violation on DELETE | Child table still references row | Design proper deletion policy |
| SQL runs on H2, fails in prod | Dialect/type differences | Test on target DB |
| Query too slow | Missing index, broad filter, too many columns | EXPLAIN/pagination/projection |
| SQL bind logs expose PII | Unmasked logging | Do not log sensitive parameters |

### 32.1. Failed Transactions May No Longer Be Usable

If the DB throws an exception while executing a native query, the transaction may be marked rollback-only or enter an error state. Do not catch the exception and proceed to commit without checking transaction status.

With resource-local, roll back in the catch block and close the application-created EntityManager. With Spring/JTA, let the transaction owner handle exception/rollback policies.

### 32.2. SQL Logs Do Not Mean SQL Committed

Logged `INSERT`/`UPDATE`/`DELETE` statements can appear before transaction commit; a rollback can still undo changes.

## 33. Integration Testing Parameterized Native Queries

Because native SQL depends on schema and DB, integration tests are highly valuable.

### 33.1. Fixtures That Distinguish Binding Order

Create:

~~~text
Order #10: customer=1, status=PAID
Order #11: customer=1, status=NEW
Order #12: customer=2, status=PAID
~~~

Query:

~~~sql
SELECT id FROM purchase_order
WHERE status = ? AND customer_id = ?
~~~

Bind `PAID` at position 1, `1L` at position 2. The result must contain only ID 10. If test data is too uniform, swapped-order binding bugs may go undetected.

### 33.2. Testing SQL Injection

Pass parameters containing quotes, backslashes, Unicode, and SQL-like strings. The query must treat them as data without executing unintended syntax.

### 33.3. Testing Scalar Numerics

`COUNT(*)` should be read via `Number` if no explicit mapping type exists. Check the returned type and value range on the active DB/driver.

### 33.4. Testing Entity Result Mapping

Run `createNativeQuery(sql, PurchaseOrder.class)` with all required columns; verify ID, status, totalAmount, customer FK, and version. Deliberately altering an alias in a test can reveal column-name coupling.

### 33.5. Testing DTO Mapping

With `@ConstructorResult`, verify aliases, order, and types. Use distinct monetary values to detect swapped-column mappings.

### 33.6. Testing DML and Rollback

~~~text
Transaction A:
    BEGIN
    Native UPDATE Order #10
    executeUpdate() = 1
    ROLLBACK

Transaction B / new context:
    Order #10 retains pre-UPDATE state.
~~~

Read through a fresh persistence context to prevent stale managed entities from masking results.

### 33.7. Testing Stale Persistence Context

1. `em.find` Order to create a managed entity.
2. Native UPDATE the same row.
3. Observe the managed object may not yet reflect the change.
4. Refresh using `refresh` or a fresh context.
5. Verify the DB was updated after commit.

### 33.8. Testing the Target Database

H2 or another in-memory DB can differ from PostgreSQL/MySQL/Oracle in timestamps, enums, JSON operators, locking, pagination, numeric result types, and constraints. For queries using DB-specific syntax, test on the actual target DB or a closely equivalent environment.

### 33.9. Do Not Log Sensitive Data in Tests/Production

Query parameters may contain emails, tokens, customer codes, or financial data. SQL bind logging should be restricted/masked per security policy, especially in production.

## 34. Encapsulating Native SQL in Repositories

Avoid scattering native SQL across controllers or services. A dedicated repository helps manage query templates, bindings, and mappings.

Example interface:

~~~java
public interface OrderReportRepository {

    List<OrderSummary> findPaidOrders(
        long customerId,
        int page,
        int size
    );

    long countPaidOrders(long customerId);
}
~~~

Implementation:

~~~java
public final class JpaNativeOrderReportRepository
        implements OrderReportRepository {

    private final EntityManager em;

    public JpaNativeOrderReportRepository(EntityManager em) {
        this.em = em;
    }

    @Override
    public List<OrderSummary> findPaidOrders(
            long customerId,
            int page,
            int size) {

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "Invalid paging"
            );
        }

        Query q = em.createNativeQuery(
            "SELECT id, order_number, total_amount " +
            "FROM purchase_order " +
            "WHERE customer_id = ? AND status = ? " +
            "ORDER BY created_at DESC, id DESC"
        );

        q.setParameter(1, customerId);
        q.setParameter(2, "PAID");
        q.setFirstResult(Math.multiplyExact(page, size));
        q.setMaxResults(size);

        List<OrderSummary> result = new ArrayList<>();

        for (Object item : q.getResultList()) {
            Object[] row = (Object[]) item;

            result.add(new OrderSummary(
                ((Number) row[0]).longValue(),
                (String) row[1],
                (BigDecimal) row[2]
            ));
        }

        return result;
    }

    @Override
    public long countPaidOrders(long customerId) {
        Query q = em.createNativeQuery(
            "SELECT COUNT(*) FROM purchase_order " +
            "WHERE customer_id = ? AND status = ?"
        );

        q.setParameter(1, customerId);
        q.setParameter(2, "PAID");

        return ((Number) q.getSingleResult()).longValue();
    }
}
~~~

The example uses `OrderSummary` declared in the DTO section and assumes EntityManager is provided per appropriate transaction/scope.

### 34.1. Repositories Are Not Necessarily Transaction Owners

If a use case must update Order and Inventory in the same transaction, the transaction boundary should encompass both operations. The native query repository merely participates and should not commit independently if business logic requires atomicity.

### 34.2. SQL Must Evolve with Schema Migrations

If a migration renames `total_amount` to `gross_amount`, native queries referencing `total_amount` are not automatically updated by the provider just because the entity updated `@Column`. Search for and update all queries referencing the old column name, along with related integration tests.

## 35. Portability, Performance, and Tool Choice

Distinguish **JPA API portability** from **SQL portability**.

JPA API:

~~~java
em.createNativeQuery(sql);
query.setParameter(1, value);
query.getResultList();
query.executeUpdate();
~~~

can be portable, whereas SQL like:

~~~sql
INSERT ... RETURNING id
~~~

or:

~~~sql
SELECT ... FOR UPDATE SKIP LOCKED
~~~

depends on DB capabilities. Features like JSONB, UPSERT, array parameters, functions, window syntax, and timestamp types can differ.

### 35.1. Choose Native Queries When Benefits Are Clear

- JPQL is simpler for entity-based CRUD queries.
- Criteria works well for many dynamic conditions over the entity model.
- Native SQL suits specialized SQL/complex reports.
- Query DSL libraries can be helpful when writing extensive structured dynamic SQL.

You do not have to use a single tool for the entire system.

### 35.2. Native SQL Is Not Automatically Faster

A JPQL query and a native SQL query can produce the exact same execution plan. When optimizing, examine:

- Indexes and condition selectivity.
- Projections vs. `SELECT *`.
- Number of rows returned.
- To-many SQL JOINs and duplicates.
- Deep OFFSET pagination.
- Functions on indexed columns like `LOWER(...)`.
- Database query plans/EXPLAIN.
- JDBC round-trips and batch/fetch configurations.

### 35.3. Parameter Binding and Plan Caching

Binding parameters separates data from SQL structure and can help leverage statement/plan caching per driver/DB. However, cache effectiveness is not guaranteed merely by using `?`: the DB may choose different plans based on data, statistics, and statement preparation mechanisms.

## 36. Practice Exercises

### Exercise 1. Distinguishing JPQL from Native SQL

JPQL:

~~~java
"SELECT o FROM PurchaseOrder o WHERE o.status = :status"
~~~

Native SQL:

~~~sql
SELECT id, order_number FROM purchase_order WHERE status = ?
~~~

**Question:** Which names are entity/property names, and which are table/column names?

**Answer:** `PurchaseOrder` and `o.status` in JPQL are entity and property names. `purchase_order` and `order_number` in SQL are schema names.

### Exercise 2. Positional Index

~~~sql
SELECT id FROM purchase_order
WHERE status = ? AND customer_id = ?
~~~

**Question:** How do you bind properly?

**Answer:**

~~~java
q.setParameter(1, "PAID");
q.setParameter(2, customerId);
~~~

Indices start from 1.

### Exercise 3. SQL Injection

A developer writes:

~~~java
String sql =
    "SELECT id FROM purchase_order " +
    "WHERE order_number = '" + userInput + "'";
~~~

**Question:** How to fix this?

**Answer:** Use `WHERE order_number = ?` and `q.setParameter(1, userInput)`. Do not concatenate input as an SQL literal.

### Exercise 4. Named Native Parameters

~~~java
em.createNativeQuery(
    "SELECT id FROM purchase_order WHERE status = :status"
);
~~~

**Question:** Is this strictly portable under JPA?

**Answer:** No. Some providers support named parameters in native SQL, but JPA only guarantees portable positional binding.

### Exercise 5. One Column vs. Multiple Columns

**Question:** Do `SELECT order_number ...` and `SELECT id, order_number ...` return the same result shape?

**Answer:** No. One scalar column typically returns a scalar such as String. Multiple columns typically return an `Object[]` per row when no other mapping is specified.

### Exercise 6. Count

~~~java
Long count = (Long) q.getSingleResult();
~~~

**Question:** Why could this throw ClassCastException?

**Answer:** Native COUNT(*) can return BigInteger/Long or another Number depending on provider/driver. Use `((Number) q.getSingleResult()).longValue()` when appropriate.

### Exercise 7. Empty IN

**Question:** Should you generate `WHERE id IN ()` when the ID list is empty?

**Answer:** No. Define semantics: return an empty list or omit the filter, rather than assuming a universal default for every API.

### Exercise 8. IN with List

~~~java
q.setParameter(1, List.of(10L, 11L));
~~~

for SQL `WHERE id IN (?)`.

**Question:** Is this portable?

**Answer:** No. Native collection expansion depends on the provider. Use `IN (?, ?)` and bind each position, or use a tested extension.

### Exercise 9. LIKE

**Question:** A user enters `50%` wanting to match a literal percent sign; is extra handling needed?

**Answer:** Yes. LIKE treats % as a wildcard; escape it using ESCAPE syntax for literal searches, in addition to binding the parameter.

### Exercise 10. Entity Result

~~~java
em.createNativeQuery(
    "SELECT id, order_number FROM purchase_order",
    PurchaseOrder.class
);
~~~

**Question:** What is the risk?

**Answer:** Entity mapping requires additional columns such as version, status, total, FK, and timestamp. Missing columns in SELECT can fail; use a full entity result or a DTO projection.

### Exercise 11. DTO

**Question:** SQL returns aliases `order_id`, `number`, and `amount`, and you want to construct `OrderSummary(Long,String,BigDecimal)`.

**Answer:** You can use `@SqlResultSetMapping` with `@ConstructorResult`/`@ColumnResult`, declaring matching aliases, types, and order.

### Exercise 12. Pagination

**Question:** Using `setFirstResult(40)`/`setMaxResults(20)` without ORDER BY—what is the problem?

**Answer:** SQL ordering is not guaranteed; pages may be unstable. Add a stable ORDER BY with an ID tie-breaker.

### Exercise 13. executeUpdate

~~~java
tx.begin();
int count = q.executeUpdate();
tx.rollback();
~~~

**Question:** Does `count = 1` prove the update committed?

**Answer:** No. ExecuteUpdate runs DML inside the transaction; rollback can undo changes.

### Exercise 14. Native UPDATE and @Version

**Question:** Does a native UPDATE of status automatically increment `@Version`?

**Answer:** No. For optimistic locking, SQL must update version and check the proper WHERE condition; or update through a managed entity.

### Exercise 15. Stale Persistence Context

A loaded managed Order has status NEW. Native SQL changes the DB to PAID.

**Question:** Is `order.getStatus()` guaranteed to be PAID?

**Answer:** No. Native DML does not automatically sync managed objects; refresh or clear-and-reload appropriately after handling pending changes.

### Exercise 16. Transactions

**Question:** Are flush, executeUpdate, and commit the same thing?

**Answer:** No. Flush syncs pending JPA changes into the transaction; executeUpdate executes specific DML; commit finalizes the transaction.

### Exercise 17. DELETE and JPA Cascade

**Question:** Does a native DELETE of Order automatically trigger cascade REMOVE/orphanRemoval on each OrderLine entity?

**Answer:** No. Native DML does not go through normal entity removal lifecycle; DB FKs may reject it or DB-level cascade applies if configured in the schema.

### Exercise 18. Client-Driven Sorting

**Question:** Can you bind `ORDER BY ?` with the string `"total_amount DESC"` to choose a column?

**Answer:** No. Parameters are for values; column names and sort directions must be chosen from a server-side whitelist.

### Exercise 19. DB-Specific Queries

**Question:** Does a PostgreSQL native query using `RETURNING` or `JSONB` automatically run on other DBs thanks to JPA?

**Answer:** No. A portable JPA API does not make DB-specific SQL syntax portable.

### Exercise 20. Testing

**Question:** Why test native queries against real PostgreSQL if production runs PostgreSQL?

**Answer:** Numeric result types, timestamps, enums, JSON operators, lock behavior, constraints, and SQL dialect can differ from H2 or other DBs.

## 37. Checklist Before Deploying Native Queries to Production

1. **Is native SQL really needed**, or is JPQL/Criteria simpler?
2. Does SQL use exact **table/column names matching current migrations**?
3. Are all **dynamic values bound via parameters**?
4. Are positional parameters numbered **from 1** in the right order?
5. Are provider-dependent native named parameters or list expansions used?
6. Do Java types match column types and enum encodings?
7. Have **nulls, empty lists, LIKE wildcards, and timezones** been handled?
8. Are dynamic SQL identifiers/sorts whitelisted?
9. Are mandatory tenant/authorization conditions present?
10. Does the query return **scalar, Object[], entity, or DTO**? Is the mapping clear?
11. Do entity results include all mapped columns, ID, FK, and version?
12. Are pagination and stable sorting in place?
13. Does the count query share the same filters and avoid overcounting JOINs?
14. Does native DML have a clear transaction boundary?
15. Is there a risk of a stale persistence context or skipped lifecycle callbacks?
16. Does native UPDATE need manual optimistic version control?
17. Is `flush()` needed before SELECT or `refresh()` after DML?
18. Does the SQL depend on DB-specific dialects/functions?
19. Have execution plans/indexes been checked on realistic workloads?
20. Have errors, rollbacks, concurrency, and edge inputs been tested on the target DB?

## 38. Summary

~~~text
                 QUERY REQUIREMENT
                         |
                 Need direct SQL?
                    /          \
                  No           Yes
                   |            |
                 JPQL /         v
                 Criteria  createNativeQuery(sql)
                                |
                                v
                        setParameter(1,...)
                        setParameter(2,...)
                                |
                       +--------+---------+
                       |                  |
                     SELECT              DML
                       |                  |
            getResultList() /       executeUpdate()
            getSingleResult()            |
                       |                  |
                  Result mapping     Transaction
                       |             commit/rollback
            +----------+--------+
            |          |        |
          Scalar     Object[]  Entity/DTO
                                |
                                v
                     Check managed state
                     when native DML affects
                     same data in context
~~~

Key principles to remember:

1. **`EntityManager.createNativeQuery(...)`** creates queries with SQL based on real table/column names.
2. **`Query.setParameter(int,Object)`** binds values safely; positional indices start at **1**.
3. **Positional binding is more portable than named parameters in native SQL**; provider extensions must be verified.
4. **Never concatenate user input into SQL.** Parameter binding protects statement structure and reduces literal errors.
5. **Do not use placeholders for table names, column names, or ORDER BY directions.** Select SQL fragments from a server-side whitelist.
6. **Choose the right result mapping**: scalar, `Object[]`, entity result, or DTO with `@SqlResultSetMapping`.
7. **`COUNT(*)` may return a Number type other than Long**; check result types on the actual provider.
8. **Native IN-list expansion is not portable**; generate controlled placeholders or use a tested extension.
9. **Pagination requires stable ORDER BY** and page size limits; COUNT queries must reflect the same filters.
10. **Native DML uses `executeUpdate()` inside a transaction**, yet `executeUpdate` does not mean commit.
11. **Native UPDATE/DELETE bypass some entity lifecycle semantics** and can make the persistence context stale.
12. **`@Version` is not automatically updated by native SQL**; design version conditions if optimistic locking is needed.
13. **Flush differs from commit; clear can discard pending changes**, so manage synchronization boundaries explicitly.
14. **Native SQL is DB/dialect-dependent**; JPA API portability does not guarantee portable SQL syntax.
15. **Test with a real DB, protected SQL logging, and performance profiling** before relying on provider behavior.

Native queries serve as a practical bridge between ORM and the power of SQL. When **parameter binding, result types, transactions, and the persistence context** are properly managed, applications can leverage specialized SQL queries while maintaining the safety, clarity, and maintainability of the Java data access layer.
