# Mapping Result Columns, Aliases, and Application Data Types

An SQL query can execute properly in the database while the application still misreads the results. The cause usually lies in the contract between SQL result columns and program data types: the mapper looks up the wrong alias name, two joined tables share a column name, SQL `NULL` is read as `0`, `NUMERIC` is coerced to `double`, or a timestamp is interpreted under the wrong time zone.

Example:

~~~sql
SELECT
    o.id AS order_id,
    o.status AS order_status,
    o.amount AS total_amount,
    c.name AS customer_name
FROM orders AS o
JOIN customers AS c
    ON c.id = o.customer_id;
~~~

The result has four column labels: `order_id`, `order_status`, `total_amount`, and `customer_name`. Java can map them into a DTO:

~~~java
public record OrderView(
    long orderId,
    String orderStatus,
    BigDecimal totalAmount,
    String customerName
) {}
~~~

The physical column name, the `SELECT` alias, and the Java property are three distinct concepts. Designers must clearly define how they map to each other.

This lesson belongs to the **Database SQL** module, **SQL in Applications** chapter, on **"Mapping Result Columns, Aliases, and Application Data Types."** The practical examples use PostgreSQL and Java/JDBC; important differences across drivers and DBMSs are also explained.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish physical column names, expression names, aliases, and column labels in a `ResultSet`.
2. Define stable aliases to map `SELECT` output into DTOs/records.
3. Understand `getColumnLabel` and `getColumnName` in JDBC.
4. Avoid column name collisions in `JOIN`s, `SELECT *`, and case-sensitive identifiers.
5. Read a `ResultSet` properly by label or index.
6. Choose Java types for `INTEGER`, `BIGINT`, `NUMERIC`, `BOOLEAN`, `DATE`, `TIMESTAMP`, `UUID`, `JSON`, `ARRAY`, and `BINARY`.
7. Handle SQL `NULL` with wrappers, `getObject`, and `wasNull`.
8. Preserve monetary precision using `BigDecimal`.
9. Distinguish `TIMESTAMP` without time zone from `TIMESTAMP WITH TIME ZONE`.
10. Map aggregates, `CASE`, `CAST`, `UNION`, and computed expressions.
11. Design manual mappers, DTOs/records, and ORM projections.
12. Use metadata to diagnose column labels and types.
13. Distinguish `PreparedStatement` parameter types from `ResultSet` output column types.
14. Avoid common mapping bugs in multi-DBMS/multi-driver applications.

## 2. The Result Contract Between SQL and Application

A `SELECT` returns data and metadata for each column. Metadata typically includes:

- Column label: the label in the result set.
- Column name: the column name reported by the driver.
- SQL/JDBC type: the data type.
- Precision/scale: total digits and fractional digits.
- Nullability: whether the column can be `NULL`, if provided by the driver.
- Column index: column position; JDBC numbers starting from 1.

Example:

~~~sql
SELECT
    id AS order_id,
    amount * 1.10 AS amount_with_tax,
    CURRENT_DATE AS report_date
FROM orders;
~~~

| Position | Source | Label | Meaning |
|---:|---|---|---|
| 1 | `id` | `order_id` | Order ID |
| 2 | Computed expression | `amount_with_tax` | Amount after tax |
| 3 | `CURRENT_DATE` | `report_date` | Report date |

### 2.1. Three Naming Layers

Given table:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(12,2)
);
~~~

and query:

~~~sql
SELECT
    id AS order_id,
    amount AS total_amount
FROM orders;
~~~

We have:

1. Physical names: `orders.id` and `orders.amount`.
2. Aliases/labels: `order_id` and `total_amount`.
3. Java properties: `orderId` and `totalAmount`.

The three layers do not have to match identically. A common convention is snake_case SQL names, stable aliases, and camelCase Java properties.

### 2.2. Aliases Exist Only in the Query Result

~~~sql
SELECT amount AS total_amount
FROM orders;
~~~

does not rename the physical `amount` column in the table. An alias is not a migration and does not alter the schema.

## 3. Setting Aliases with AS

Use aliases for columns, expressions, aggregate functions, and `CASE`:

~~~sql
SELECT
    o.id AS order_id,
    o.status AS order_status,
    o.amount AS order_amount,
    o.amount * 0.08 AS estimated_tax,
    o.amount * 1.08 AS amount_after_tax
FROM orders AS o;
~~~

Without an alias on an expression, the driver may report a generated or awkward label. Mappers relying on auto-generated labels tend to break when queries are refactored.

### 3.1. Aliases for Aggregates

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount,
    AVG(amount) AS average_amount,
    MAX(amount) AS largest_order
FROM orders
GROUP BY customer_id;
~~~

Give clear names to `COUNT`, `SUM`, `AVG`, and `MAX`. Do not rely on default expression labels.

### 3.2. Aliases for CASE

~~~sql
SELECT
    id AS order_id,
    CASE
        WHEN amount >= 200000 THEN 'HIGH'
        WHEN amount >= 100000 THEN 'MEDIUM'
        ELSE 'LOW'
    END AS amount_band
FROM orders;
~~~

The application reads `amount_band` as a result column. `CASE` branches must share a common result type; if types mix, add an explicit `CAST` to preserve the contract.

### 3.3. Aliases in JOINs

~~~sql
SELECT
    o.id AS order_id,
    c.id AS customer_id,
    o.status AS order_status,
    c.name AS customer_name
FROM orders AS o
JOIN customers AS c
    ON c.id = o.customer_id;
~~~

Assign unique aliases directly in the query so the mapper never confuses `o.id` with `c.id`.

## 4. Column Label vs. Column Name in JDBC

JDBC `ResultSetMetaData` provides two methods:

- `getColumnLabel(index)` returns the column label, usually the `SELECT` alias; if no alias is present, usually the column name.
- `getColumnName(index)` returns the column name as reported by the driver. For expressions or some views, this is not necessarily the alias the mapper expects.

Example:

~~~sql
SELECT
    o.id AS order_id,
    o.amount * 1.08 AS gross_amount
FROM orders AS o;
~~~

~~~java
ResultSetMetaData md = rs.getMetaData();

for (int i = 1; i <= md.getColumnCount(); i++) {
    System.out.println(
        "label=" + md.getColumnLabel(i)
        + ", name=" + md.getColumnName(i)
    );
}
~~~

Manual mappers should use the **column label** explicitly defined in the query:

~~~java
long id = rs.getLong("order_id");
BigDecimal gross = rs.getBigDecimal("gross_amount");
~~~

### 4.1. Read by Label or by Index?

By label:

~~~java
String status = rs.getString("order_status");
~~~

By index:

~~~java
String status = rs.getString(2);
~~~

Using labels is readable and less coupled to column order. Using indexes can fit generated mappers or fixed queries, though inserting a column at the start of `SELECT` can cause index-based code to read the wrong data.

**Recommendation:** hand-written mappers should prefer unique labels; only use indexes when column order is strictly controlled and tested.

### 4.2. JDBC Indexes Start at 1

~~~java
rs.getObject(1); // first column
rs.getObject(0); // invalid in JDBC
~~~

Do not confuse this with Java `List` or arrays, which start at index 0.

## 5. Case Sensitivity and Quoted Identifiers

PostgreSQL normalizes unquoted identifiers to lowercase:

~~~sql
SELECT id AS OrderId
FROM orders;
~~~

An unquoted label usually becomes `orderid`. To preserve uppercase:

~~~sql
SELECT id AS "OrderId"
FROM orders;
~~~

it must be quoted, and the mapper must match the exact label returned by the driver.

### 5.1. Maintainable Naming Convention

A low-surprise convention:

~~~sql
SELECT
    id AS order_id,
    created_at AS created_at
FROM orders;
~~~

Java:

~~~java
long orderId = rs.getLong("order_id");
LocalDateTime createdAt =
    rs.getObject("created_at", LocalDateTime.class);
~~~

Aliases with spaces such as `"Total Amount"` or special characters make mapper code awkward. Use them only when explicitly required.

## 6. Avoid SELECT * in Application Contracts

~~~sql
SELECT *
FROM orders;
~~~

`SELECT *` is handy for ad-hoc exploration, but risky as a long-term contract:

1. Adding a column to the table changes result metadata.
2. Reordering columns can break index-based mappers.
3. Joining multiple tables creates duplicate labels.
4. A new column can accidentally expose sensitive data.
5. The application couples to the physical schema instead of a designed data shape.

Explicitly list columns and aliases:

~~~sql
SELECT
    o.id AS order_id,
    o.status AS order_status,
    o.amount AS order_amount
FROM orders AS o;
~~~

`SELECT *` still has a place in internal scripts or controlled row types, but should not be the default for APIs/repositories.

## 7. Duplicate Column Names in JOINs

Query:

~~~sql
SELECT *
FROM orders AS o
JOIN customers AS c
    ON c.id = o.customer_id;
~~~

can return multiple columns with the same label `id`, `created_at`, or `status`. Reading `rs.getLong("id")` is ambiguous; how the driver resolves duplicate labels can cause the mapper to pick the wrong column.

Fix:

~~~sql
SELECT
    o.id AS order_id,
    o.created_at AS order_created_at,
    c.id AS customer_id,
    c.created_at AS customer_created_at
FROM orders AS o
JOIN customers AS c
    ON c.id = o.customer_id;
~~~

Every label should be unique across the entire result set.

### 7.1. Nested DTOs Do Not Auto-Assemble from Aliases

If you want:

~~~java
public record CustomerSummary(
    long customerId,
    String customerName,
    List<OrderSummary> orders
) {}
~~~

a `JOIN` typically returns one row per order, repeating customer data. The mapper must group rows by `customerId` and build the `orders` list. JDBC does not automatically construct nested objects just because aliases have dots or nested names.

## 8. SQL-to-Java Mapping Table

The right Java type depends on the SQL type, driver, and DBMS. The table below shows common mappings:

| SQL type | Common Java/JDBC | Notes |
|---|---|---|
| SMALLINT | Short / `getShort` | 16-bit integer |
| INTEGER | Integer / `getInt` | 32-bit integer |
| BIGINT | Long / `getLong` | 64-bit integer |
| NUMERIC, DECIMAL | BigDecimal / `getBigDecimal` | Preserves precision and scale |
| REAL | Float / `getFloat` | Single-precision float |
| DOUBLE PRECISION | Double / `getDouble` | Floating-point number |
| BOOLEAN | Boolean / `getBoolean` | Requires NULL handling |
| CHAR, VARCHAR, TEXT | String / `getString` | Text |
| DATE | LocalDate | Date only |
| TIME | LocalTime | Time of day |
| TIMESTAMP without time zone | LocalDateTime | Date-time with no offset attached |
| TIMESTAMP WITH TIME ZONE | OffsetDateTime (if driver supports) | Instant/offset |
| BINARY, VARBINARY | byte[] | Binary data |
| BLOB | Blob or stream | Can be very large |
| CLOB | Clob or Reader | Large text |
| UUID | UUID (if driver supports) | e.g., PostgreSQL |
| JSON/JSONB | String or driver-specific object | Parse with a JSON library |
| SQL ARRAY | java.sql.Array | Depends on element type/driver |
| ENUM | Usually String | Convert to Java enum safely |

Do not treat this table as a guarantee that every driver returns the exact same Java class for every DBMS. For specialized types, check metadata and your driver's documentation.

## 9. INTEGER, BIGINT, and COUNT

If SQL returns `BIGINT`, Java should usually use `long`/`Long`:

~~~sql
SELECT id AS order_id
FROM orders;
~~~

~~~java
long orderId = rs.getLong("order_id");
~~~

PostgreSQL `COUNT(*)` returns `BIGINT`:

~~~sql
SELECT COUNT(*) AS order_count
FROM orders;
~~~

~~~java
long orderCount = rs.getLong("order_count");
~~~

Do not map `COUNT` to `Integer` just because current data is small. Choose types based on the SQL contract and maximum value range.

### 9.1. SUM Can Have a Different Type Than Its Source Column

In PostgreSQL, `SUM`'s return type depends on the input type; for example, `SUM` of `INTEGER` returns `BIGINT`, and `SUM` of `BIGINT` returns `NUMERIC`. `AVG` also has its own type rules.

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount,
    AVG(amount) AS average_amount
FROM orders;
~~~

Never guess the output type solely from the base column type. Check metadata or use `CAST` if the application requires a specific type.

## 10. NUMERIC/DECIMAL and BigDecimal

For money or numbers requiring decimal precision, prefer `BigDecimal`:

~~~sql
SELECT amount AS total_amount
FROM orders;
~~~

~~~java
BigDecimal amount = rs.getBigDecimal("total_amount");
~~~

Floating-point types like `double` use binary representation and cannot represent every decimal fraction exactly:

~~~java
double value = 0.1 + 0.2;
System.out.println(value); // near 0.30000000000000004
~~~

Construct `BigDecimal` from strings:

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal sum = a.add(b);
~~~

Avoid `new BigDecimal(0.1)` because it captures `double`'s approximate binary value.

### 10.1. Precision and Scale

`NUMERIC(12,2)` allows up to 12 digits with 2 decimal places. Java `BigDecimal` preserves the decimal value and scale returned by the driver.

To normalize scale:

~~~java
BigDecimal normalized =
    amount.setScale(2, RoundingMode.HALF_UP);
~~~

Choose the rounding mode per business rules; never round implicitly inside a mapper.

### 10.2. SUM Over an Empty Set

~~~sql
SELECT SUM(amount) AS total_amount
FROM orders
WHERE customer_id = -1;
~~~

With no input rows, PostgreSQL returns `SUM` as SQL `NULL`. Java `getBigDecimal` returns `null`. If the contract wants `0`:

~~~sql
SELECT COALESCE(SUM(amount), 0)::NUMERIC(14,2)
       AS total_amount
FROM orders
WHERE customer_id = -1;
~~~

`NULL` can mean "no data," which differs from a total amount of `0`; only use `COALESCE` when it matches business semantics.

## 11. SQL NULL and Java null

Java primitives `int`, `long`, and `boolean` cannot hold `null`. JDBC primitive getters may return default values when the SQL column is `NULL`; you must check.

~~~java
int raw = rs.getInt("quantity");
Integer quantity = rs.wasNull() ? null : raw;
~~~

`wasNull()` must be called immediately after the getter being checked because it reflects the most recently read column value.

With JDBC 4.2 and a supporting driver, you can use:

~~~java
Integer quantity =
    rs.getObject("quantity", Integer.class);

Boolean approved =
    rs.getObject("approved", Boolean.class);
~~~

On SQL `NULL`, reference-type results can be Java `null`.

### 11.1. NULL Differs from 0, false, and Empty String

| SQL value | Java | Meaning |
|---|---|---|
| SQL NULL | null | No value |
| INTEGER 0 | Integer 0 | Number zero |
| BOOLEAN FALSE | Boolean false | False |
| VARCHAR `''` | Empty String | String exists, length 0 |
| VARCHAR `'0'` | String `"0"` | One character |

Never automatically convert `NULL` into `0`, `false`, an empty string, or a sentinel date unless specified by contract.

### 11.2. Optional

Nullable fields can be wrapped:

~~~java
Optional<Integer> quantity =
    Optional.ofNullable(
        rs.getObject("quantity", Integer.class)
    );
~~~

`Optional` fits potentially absent values in some APIs; you do not need to replace every DTO field with `Optional`.

## 12. Three-State BOOLEAN

PostgreSQL `BOOLEAN` has `TRUE`, `FALSE`, and `NULL`. Java primitive `boolean` only has `true`/`false`.

~~~java
Boolean approved =
    rs.getObject("approved", Boolean.class);
~~~

If using `getBoolean`:

~~~java
boolean raw = rs.getBoolean("approved");
Boolean approved = rs.wasNull() ? null : raw;
~~~

Never default `NULL` to `FALSE`. In business domains, `NULL` can mean "not yet reviewed," while `FALSE` can mean "reviewed and rejected."

## 13. DATE, TIME, and TIMESTAMP

### 13.1. DATE

~~~sql
SELECT order_date AS order_date
FROM orders;
~~~

Java:

~~~java
LocalDate orderDate =
    rs.getObject("order_date", LocalDate.class);
~~~

`LocalDate` represents a calendar date without time or time zone.

### 13.2. TIME

~~~sql
SELECT TIME '09:30:00' AS opening_time;
~~~

Java can use `LocalTime`.

### 13.3. TIMESTAMP Without Time Zone

PostgreSQL `TIMESTAMP WITHOUT TIME ZONE` stores a date and time with no offset attached:

~~~sql
SELECT TIMESTAMP '2026-11-14 09:30:00'
       AS local_created_at;
~~~

Java commonly uses `LocalDateTime`:

~~~java
LocalDateTime localCreatedAt =
    rs.getObject("local_created_at", LocalDateTime.class);
~~~

Do not assume `LocalDateTime` is UTC. If a value belongs to a specific region, apply `ZoneId` in the domain layer.

### 13.4. TIMESTAMP WITH TIME ZONE

PostgreSQL `TIMESTAMPTZ` stores an instant; display depends on the session time zone. With modern PostgreSQL JDBC, it can be read as `OffsetDateTime`:

~~~java
OffsetDateTime createdAt =
    rs.getObject("created_at", OffsetDateTime.class);

Instant instant = createdAt.toInstant();
~~~

PostgreSQL does not preserve the original region name such as `Asia/Ho_Chi_Minh` inside `timestamptz`. If the business needs the user's chosen time-zone region, store `ZoneId` separately.

### 13.5. Do Not Confuse LocalDateTime with an Instant

`LocalDateTime` is a local date-time without a time zone. An absolute point in time requires an `Instant` or an offset/time zone with conversion rules. Mismapping can shift payment timestamps, appointments, or reports.

### 13.6. java.sql.Timestamp

Legacy APIs/drivers may use:

~~~java
Timestamp timestamp = rs.getTimestamp("created_at");
LocalDateTime local = timestamp.toLocalDateTime();
~~~

Understand column semantics and driver/session time zones. Do not treat this snippet as a universal conversion for every `TIMESTAMP`/`TIMESTAMPTZ`.

## 14. UUID, JSON, ARRAY, ENUM, and BINARY

### 14.1. UUID

Modern PostgreSQL JDBC supports:

~~~java
UUID customerId =
    rs.getObject("customer_id", UUID.class);
~~~

If a driver does not support the target type, read `String` and call `UUID.fromString` after validation.

### 14.2. JSON/JSONB

A portable approach is casting to text:

~~~sql
SELECT profile_json::TEXT AS profile_json
FROM customers;
~~~

Java:

~~~java
String json = rs.getString("profile_json");
CustomerProfile profile =
    objectMapper.readValue(json, CustomerProfile.class);
~~~

An SQL `NULL` column differs from a JSON literal `null` inside the payload. PostgreSQL's driver can return driver-specific objects like `PGobject`; using those couples the application to the driver.

### 14.3. ARRAY

PostgreSQL `ARRAY` can be read via `java.sql.Array`:

~~~java
Array sqlArray = rs.getArray("tags");
try {
    String[] tags = (String[]) sqlArray.getArray();
} finally {
    sqlArray.free();
}
~~~

Verify element types and multi-dimensional arrays with your driver. Free resources when finished.

### 14.4. ENUM

PostgreSQL enums can be read as `String` and converted:

~~~java
String rawStatus = rs.getString("status");
OrderStatus status = OrderStatus.valueOf(rawStatus);
~~~

If the database adds a new enum value before Java knows about it, `valueOf` can throw an exception. Use compatible rollouts or a mapper with an `UNKNOWN`/`OTHER` branch if permitted by business rules.

### 14.5. BINARY/BLOB/CLOB

- Small data can be read with `getBytes`.
- Large `BLOB`s should use streams/`Blob`.
- Large `CLOB`s should use `Reader`/`Clob`.

Avoid loading multi-megabyte payloads into `byte[]` or `String` unnecessarily; manage resource closing and memory limits carefully.

## 15. CAST to Stabilize Output Types

Aggregates, `CASE`, and expressions can return types different from the source column. When a contract demands a specific type, cast explicitly:

~~~sql
SELECT
    COUNT(*)::BIGINT AS order_count,
    COALESCE(SUM(amount), 0)::NUMERIC(14,2)
        AS total_amount,
    AVG(amount)::NUMERIC(14,4)
        AS average_amount
FROM orders;
~~~

PostgreSQL uses `::type`; standard SQL syntax is:

~~~sql
CAST(expression AS type)
~~~

Type names may still differ across DBMSs.

### 15.1. CASE

~~~sql
SELECT
    CASE
        WHEN amount > 100000 THEN 'HIGH'
        ELSE 'LOW'
    END AS amount_band
FROM orders;
~~~

Branches must have compatible types so the DBMS can determine the output type. Cast explicitly when mixing numeric/text/`NULL`.

### 15.2. COALESCE

~~~sql
COALESCE(SUM(amount), 0) AS total_amount
~~~

turns `NULL` into `0`. The result type is inferred from the arguments; if the API requires `NUMERIC(14,2)`, cast explicitly.

### 15.3. UNION

~~~sql
SELECT id AS item_id, amount AS item_amount
FROM orders

UNION ALL

SELECT id, amount
FROM archived_orders;
~~~

Output labels generally come from the first `SELECT`. Every `SELECT` must have the same column count and compatible types. Changing an alias in the first `SELECT` can break mappers.

## 16. JDBC Mapper for DTO/Record

Example:

~~~java
public record OrderView(
    long orderId,
    String status,
    BigDecimal amount
) {}

public static OrderView mapOrder(ResultSet rs)
        throws SQLException {
    return new OrderView(
        rs.getLong("order_id"),
        rs.getString("order_status"),
        rs.getBigDecimal("total_amount")
    );
}
~~~

SQL:

~~~sql
SELECT
    id AS order_id,
    status AS order_status,
    amount AS total_amount
FROM orders
WHERE id = ?;
~~~

Invocation:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, orderId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            OrderView order = mapOrder(rs);
        }
    }
}
~~~

### 16.1. ResultSet Is a Cursor

After `executeQuery`, the cursor starts before the first row. Call `rs.next()` to advance to the first row. If there are no rows, `next` returns `false`. Never read columns before `next` returns `true`.

### 16.2. try-with-resources

Close `ResultSet` and `PreparedStatement` according to lifecycle. Never return a closed `ResultSet` to the UI layer or hold a cursor open across user interaction.

### 16.3. Empty List Differs from null

When a query returns no rows, repositories should typically return an empty `List` instead of `null`:

~~~java
List<OrderView> results = new ArrayList<>();
while (rs.next()) {
    results.add(mapOrder(rs));
}
return results;
~~~

Callers can iterate over the list without null checks.

## 17. Mapping JOIN Results

SQL:

~~~sql
SELECT
    o.id AS order_id,
    o.status AS order_status,
    o.amount AS order_amount,
    c.id AS customer_id,
    c.name AS customer_name
FROM orders AS o
JOIN customers AS c
    ON c.id = o.customer_id
WHERE o.id = ?;
~~~

DTO:

~~~java
public record OrderCustomerView(
    long orderId,
    String orderStatus,
    BigDecimal orderAmount,
    long customerId,
    String customerName
) {}
~~~

Mapper:

~~~java
public static OrderCustomerView mapOrderCustomer(
        ResultSet rs
) throws SQLException {
    return new OrderCustomerView(
        rs.getLong("order_id"),
        rs.getString("order_status"),
        rs.getBigDecimal("order_amount"),
        rs.getLong("customer_id"),
        rs.getString("customer_name")
    );
}
~~~

### 17.1. LEFT JOIN Produces Nullable Columns

~~~sql
SELECT
    c.id AS customer_id,
    c.name AS customer_name,
    o.id AS order_id,
    o.amount AS order_amount
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id;
~~~

A customer without orders still produces a result row, with order columns set to SQL `NULL`. Map:

~~~java
Long orderId =
    rs.getObject("order_id", Long.class);
~~~

do not use primitive `long` if you need to distinguish "no order" from ID `0`.

### 17.2. One-to-Many JOINs Require Grouping

If a customer has multiple orders, customer fields repeat across multiple rows. To build a `CustomerSummary` with `List<OrderSummary>`, the mapper must group rows by `customerId` using a `Map`. JDBC does not construct nested DTOs from aliases automatically.

## 18. PreparedStatement Input Differs from ResultSet Output

`PreparedStatement` binds input values:

~~~java
String sql = """
    SELECT
        id AS order_id,
        amount AS total_amount
    FROM orders
    WHERE customer_id = ?
      AND order_date >= ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    ps.setObject(2, startDate);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("order_id");
            BigDecimal amount =
                rs.getBigDecimal("total_amount");
        }
    }
}
~~~

- `setLong`, `setBigDecimal`, `setDate`, `setObject` set parameters.
- `getLong`, `getBigDecimal`, `getDate`, `getObject` read output columns.

These are two different API directions.

### 18.1. Binding SQL NULL

~~~java
ps.setNull(1, Types.INTEGER);
~~~

or, when supported by the driver:

~~~java
ps.setObject(1, null, Types.INTEGER);
~~~

Supplying a JDBC type when binding `NULL` helps the driver/database infer the right type.

### 18.2. Placeholders Do Not Replace Column Names

~~~sql
SELECT ? FROM orders;
~~~

Placeholders represent **values**, not identifiers. Passing the string `"amount"` typically returns that string literal on every row rather than selecting the `amount` column.

To choose columns dynamically, use an allowlist of valid identifiers and build the query in a controlled way; never concatenate arbitrary input.

## 19. Aggregates and Statistics DTOs

~~~sql
SELECT
    customer_id AS customer_id,
    COUNT(*) AS order_count,
    COALESCE(SUM(amount), 0) AS total_amount,
    AVG(amount) AS average_amount
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
~~~

~~~java
public record CustomerOrderStats(
    long customerId,
    long orderCount,
    BigDecimal totalAmount,
    BigDecimal averageAmount
) {}
~~~

~~~java
public static CustomerOrderStats mapStats(ResultSet rs)
        throws SQLException {
    return new CustomerOrderStats(
        rs.getLong("customer_id"),
        rs.getLong("order_count"),
        rs.getBigDecimal("total_amount"),
        rs.getBigDecimal("average_amount")
    );
}
~~~

PostgreSQL `COUNT(*)` returns `BIGINT`. `SUM`/`AVG` have their own return types. If `amount` is nullable and every value in a group is `NULL`, `AVG` can be `NULL`; the DTO needs a nullable `BigDecimal` or the query needs `COALESCE` per business rules.

### 19.1. COUNT and SUM on an Empty Set

~~~sql
SELECT
    COUNT(*) AS row_count,
    SUM(amount) AS total_amount
FROM orders
WHERE customer_id = -1;
~~~

Without `GROUP BY`, PostgreSQL returns one row: `COUNT` is `0`, `SUM` is `NULL`. These are two different semantics.

## 20. Metadata for Diagnostics

~~~java
ResultSetMetaData md = rs.getMetaData();

for (int i = 1; i <= md.getColumnCount(); i++) {
    System.out.printf(
        "%d label=%s name=%s type=%d typeName=%s "
        + "class=%s precision=%d scale=%d nullable=%d%n",
        i,
        md.getColumnLabel(i),
        md.getColumnName(i),
        md.getColumnType(i),
        md.getColumnTypeName(i),
        md.getColumnClassName(i),
        md.getPrecision(i),
        md.getScale(i),
        md.isNullable(i)
    );
}
~~~

Metadata helps catch:

- Misspelled or differently cased aliases.
- Duplicate labels.
- Unexpected `SUM`/`AVG` types.
- `DECIMAL` precision/scale.
- Nullable columns mapped to primitives.
- Vendor-specific types returned by the driver.

`isNullable` may report unknown for some expressions, views, or drivers. Metadata aids diagnostics; it does not replace query contracts and real `NULL` data tests.

## 21. DTOs, Entities, and ORM Projections

- An **Entity** typically represents a persistent object with identity and lifecycle tied to a table.
- A **DTO/projection** describes the shape of data a query needs to return.
- A DTO can hold aliases, aggregates, expressions, and joined data that do not exist as a single physical table.
- Avoid mapping a partial aggregate directly into a full entity and assuming every entity field is valid.

Entity example:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    @Column(name = "id")
    private Long id;

    @Column(name = "amount")
    private BigDecimal amount;
}
~~~

`@Column(name = "amount")` maps the entity property to the physical column. It does not guarantee a native query with alias `total_amount` will map to that property automatically. For native queries, use constructor mapping, projections, or explicit framework mappers.

### 21.1. Snake Case to Camel Case

Some frameworks have settings to auto-convert `order_id` to `orderId`, but plain JDBC does not. Do not rely on implicit rules unless your application has configured and tested them.

### 21.2. Aliases Are an API Contract

If a mapper reads `total_amount` and the query changes it to `revenue`, that is a breaking contract change. Update the mapper and consumers together, or create a new query/version if multiple applications share it.

Not only aliases, but also types, nullability, and ordering semantics are part of the contract. Changing `LEFT JOIN` to `INNER JOIN` can change the row set and nullability even if aliases stay identical.

## 22. Driver and DBMS Differences

JDBC standardizes the result-reading API but does not eliminate data type differences across databases.

### 22.1. PostgreSQL

- `NUMERIC` → `BigDecimal`.
- `BIGINT` → `Long`.
- `UUID` is supported as `UUID` by modern PostgreSQL JDBC.
- `JSON`/`JSONB` may return driver-specific types; reading text and parsing is often more portable.
- `TIMESTAMPTZ` can be read as `OffsetDateTime` on modern drivers.
- `ARRAY` uses `java.sql.Array`; element types depend on the driver.

### 22.2. MySQL/MariaDB

- `DECIMAL` should be read as `BigDecimal`.
- `BOOLEAN` may be represented via `TINYINT(1)` or a corresponding type depending on driver/configuration.
- `TIMESTAMP`, `DATETIME`, and time zones have distinct semantics; check connector options.
- `JSON` can be read as `String` or a specialized object.
- Zero-dates and conversion settings can affect `java.time`.

### 22.3. SQL Server

- `DECIMAL`/`NUMERIC` map to `BigDecimal`.
- `UNIQUEIDENTIFIER` can be read via `UUID` or `String` depending on the driver.
- `DATETIME2` and `DATETIMEOFFSET` differ; pick the Java type matching the semantics.
- Some types like `sql_variant` or `hierarchyid` need special support.

### 22.4. Oracle

- `NUMBER` can map to `BigDecimal` or other numeric types depending on precision/scale/getter.
- Oracle `DATE` includes both date and time, unlike standard SQL `DATE`.
- `TIMESTAMP WITH TIME ZONE` has dedicated mapping APIs.
- `CLOB`/`BLOB` require resource management.
- `REF CURSOR` and object types have driver-specific APIs.

### 22.5. SQLite

SQLite has flexible storage classes and type affinity. A declared column type in a table does not strictly enforce that every stored value shares the same representation. SQLite drivers may map `INTEGER`/`REAL`/`TEXT`/`BLOB` according to their own rules. Define the application contract and test with real data.

## 23. Complete Repository Example

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public record OrderListItem(
    long orderId,
    String status,
    BigDecimal amount
) {}

public final class OrderRepository {

    public List<OrderListItem> findByCustomer(
            Connection connection,
            long customerId
    ) throws SQLException {

        String sql = """
            SELECT
                o.id AS order_id,
                o.status AS order_status,
                o.amount AS order_amount
            FROM orders AS o
            WHERE o.customer_id = ?
            ORDER BY o.id
            """;

        List<OrderListItem> result = new ArrayList<>();

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {

            ps.setLong(1, customerId);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(new OrderListItem(
                        rs.getLong("order_id"),
                        rs.getString("order_status"),
                        rs.getBigDecimal("order_amount")
                    ));
                }
            }
        }

        return result;
    }
}
~~~

This example illustrates key principles:

1. `SELECT` only the needed columns.
2. Unique, readable aliases.
3. Bind parameters instead of string concatenation.
4. Read `NUMERIC` with `BigDecimal`.
5. Return an empty list when there are no rows.
6. `ResultSet`/`Statement` are closed automatically.
7. Never return a cursor to the UI layer after closing the statement.

## 24. Common Mapping Errors

| Error | Cause | Fix |
|---|---|---|
| Column not found | Wrong alias or different casing | Check `getColumnLabel` |
| Wrong JOIN column read | Duplicate labels | Unique aliases |
| Wrong column after refactor | Fixed index used | Use labels or update mapper |
| NULL becomes 0 | Primitive getter missing `wasNull` | Wrapper/`getObject` |
| Fractional cent rounding error | Used `double` | `BigDecimal` |
| Integer overflow | Used `int` for `BIGINT` | `Long` |
| Timestamp offset by hours | Confused local time with instant | `LocalDateTime`/`OffsetDateTime`/`Instant` matching semantics |
| Unsupported conversion | Driver does not support target type | Compatible getter or explicit conversion |
| JSON parse error | SQL NULL and JSON null confused | Distinguish both states |
| Enum `valueOf` error | DB has a new value | Compatible rollout/fallback |
| Null list | No rows returned | Return empty list |
| Mapper broken after alias change | Contract changed | Update consumers/tests |
| Entity missing fields | Native query does not return full entity | Use DTO/projection |
| `COUNT` mapped to `Integer` | `COUNT` is `BIGINT` | `Long` |
| Empty-set `SUM` unexpectedly 0 | Wrong `COALESCE` for domain | Define NULL vs. 0 |
| `SELECT *` exposes new column | Query coupled to schema | List columns explicitly |

## 25. Practice Exercises with Solutions

### Exercise 1. Which Alias Is Used in JDBC?

~~~sql
SELECT id AS order_id FROM orders;
~~~

**Answer:** `rs.getLong("order_id")`. The alias is the result set label; the physical column remains `id`.

### Exercise 2. getColumnLabel or getColumnName?

**Answer:** `getColumnLabel` is better suited to retrieve the alias used by mappers. `getColumnName` reports the column name according to the driver.

### Exercise 3. Two id Columns in a JOIN

~~~sql
SELECT o.id, c.id
FROM orders o
JOIN customers c ON c.id = o.customer_id;
~~~

**Answer:** set `o.id AS order_id` and `c.id AS customer_id`.

### Exercise 4. Where Do JDBC Column Indexes Start?

**Answer:** at 1. `rs.getObject(1)` is the first column.

### Exercise 5. What Type Maps PostgreSQL BIGINT?

**Answer:** `long`/`Long`; choose the wrapper if the column can be `NULL`.

### Exercise 6. Map COUNT(*) to Integer or Long?

**Answer:** PostgreSQL `COUNT` returns `BIGINT`; use `long`/`Long`.

### Exercise 7. Map Monetary NUMERIC to double or BigDecimal?

**Answer:** `BigDecimal` to preserve decimal accuracy.

### Exercise 8. getInt Reading SQL NULL

**Prompt:** `quantity` is nullable, `getInt` returns `0`. How do you distinguish `NULL`?

**Answer:**

~~~java
int raw = rs.getInt("quantity");
Integer quantity = rs.wasNull() ? null : raw;
~~~

Or use `getObject("quantity", Integer.class)` if the driver supports it.

### Exercise 9. NULL, 0, and Empty String

**Answer:** these are three distinct values; the mapper must not conflate them.

### Exercise 10. SUM Over an Empty Set

**Answer:** PostgreSQL `SUM` returns `NULL` when there are no input rows; Java's `BigDecimal` getter returns `null`. Use `COALESCE` only when the contract requires `0`.

### Exercise 11. LEFT JOIN with No Child Rows

**Answer:** columns from the child table are SQL `NULL`; use nullable `Long` instead of primitive `long` if you need to distinguish them.

### Exercise 12. Which Java Type Maps DATE?

**Answer:** `LocalDate`.

### Exercise 13. Which Java Type Maps TIMESTAMP Without Time Zone?

**Answer:** `LocalDateTime`; do not treat it as UTC automatically.

### Exercise 14. Which Java Type Maps PostgreSQL TIMESTAMPTZ?

**Answer:** `OffsetDateTime` with modern PostgreSQL JDBC; can be converted to `Instant`.

### Exercise 15. Unquoted camelCase Alias

~~~sql
SELECT id AS OrderId FROM orders;
~~~

**Answer:** PostgreSQL folds unquoted identifiers to lowercase. Use `"OrderId"` if casing must be preserved, or prefer `order_id`.

### Exercise 16. CASE Output

~~~sql
SELECT CASE WHEN amount > 100000
            THEN 'HIGH' ELSE 'LOW'
       END AS amount_band
FROM orders;
~~~

**Answer:** the label is `amount_band`; read with `getString`.

### Exercise 17. Should Aggregates Have Aliases?

**Answer:** yes. `COUNT`/`SUM`/`AVG` should have clear, stable labels.

### Exercise 18. How to Read JSONB Portably?

**Answer:** `CAST` to `TEXT`, read `String`, and parse with a JSON library; using driver-specific objects couples the application to the driver.

### Exercise 19. PostgreSQL UUID

**Answer:** `rs.getObject("customer_id", UUID.class)` can be used on modern drivers; if unsupported, read `String` and parse.

### Exercise 20. Does Changing an Alias Affect the Mapper?

**Answer:** yes. Changing `total_amount` to `revenue` breaks the contract for mappers looking up the old label.

### Exercise 21. What Risks Does SELECT * Have?

**Answer:** schema changes can add columns, reorder columns, expose sensitive data, and create duplicate labels. List columns explicitly.

### Exercise 22. Should Aggregates Map to Entities or DTOs?

**Answer:** usually DTOs/projections, because aggregates are not complete entities.

### Exercise 23. Can Placeholders Replace Column Names?

**Answer:** no. Placeholders represent values. Select dynamic identifiers via an allowlist and controlled query construction.

### Exercise 24. Printing Label and Type Metadata

~~~java
ResultSetMetaData md = rs.getMetaData();
for (int i = 1; i <= md.getColumnCount(); i++) {
    System.out.println(
        i + " " + md.getColumnLabel(i)
        + " " + md.getColumnTypeName(i)
    );
}
~~~

**Answer:** loop from 1 to `columnCount`; label comes from `getColumnLabel`, SQL type name from `getColumnTypeName`.

### Exercise 25. Choosing DTO Types

**Prompt:** Output has `order_id BIGINT`, `amount NUMERIC(12,2)`, `order_date DATE`, `approved BOOLEAN` nullable.

**Answer:**

~~~java
public record OrderProjection(
    Long orderId,
    BigDecimal amount,
    LocalDate orderDate,
    Boolean approved
) {}
~~~

Wrappers `Long`/`Boolean` represent nullability; `BigDecimal` preserves precision; `LocalDate` represents date only.

## 26. SQL → Application Mapping Design Checklist

Before putting a query into a repository/service, verify:

1. Does every column have a clear alias?
2. Are aliases unique across the result set?
3. Does anything rely on `SELECT *` or auto-generated expression labels?
4. Does the mapper use labels or indexes? Is the contract stable?
5. Do aliases depend on quoted identifiers/casing?
6. Are there duplicate column names in `JOIN`s?
7. Have the types of `COUNT`/`SUM`/`AVG`/`CASE`/`UNION` been verified?
8. Are `NUMERIC`/`DECIMAL` read using `BigDecimal`?
9. Is any `BIGINT` mapped into an `int`?
10. Do nullable columns properly use wrappers/`getObject`/`wasNull`?
11. Are SQL `NULL`, JSON `null`, empty strings, and `0` distinguished?
12. Do `DATE`/`TIME`/`TIMESTAMP` match time-zone semantics?
13. Are there driver dependencies for `UUID`/`JSON`/`ARRAY`/`ENUM`/`BLOB`?
14. Does the mapper handle empty sets and `LEFT JOIN` `NULL`s properly?
15. Does the DTO/projection match the query shape?
16. Does `PreparedStatement` bind the right types; do `NULL`s have JDBC types?
17. Do alias/type/nullability changes update consumers and tests?
18. Was metadata inspected when drivers returned unexpected types?
19. Are `ResultSet`/`Statement` closed according to lifecycle?
20. Have `NULL`s, large numbers, time zones, and boundary data been tested?

## 27. Summary

Mapping result columns is the contract between SQL and the application. A query that returns the right data can still cause bugs if labels, types, nullability, or semantics fail to match the mapper.

- **Aliases** define labels in the result set without renaming physical columns. Use unique, stable aliases for expressions, aggregates, and `JOIN`s.
- **JDBC `getColumnLabel`** is suited for reading aliases; `getColumnName` should not be treated as the mapper contract. Column indexes start at 1.
- **Avoid `SELECT *`** in long-lived APIs; list columns explicitly to avoid accidental schema changes, duplicate labels, and data exposure.
- **Pick Java types based on SQL type and value domain:** `BIGINT` → `Long`, `NUMERIC` → `BigDecimal`, `DATE` → `LocalDate`, local timestamp → `LocalDateTime`, PostgreSQL `timestamptz` → `OffsetDateTime` on modern drivers.
- **Handle SQL `NULL` explicitly:** wrappers/`getObject`/`wasNull`; never turn `NULL` into `0` or `false` unless business rules specify it.
- **Driver matters:** `UUID`, `JSON`, `ARRAY`, `BLOB`, and temporal types vary across DBMSs/drivers.
- **DTO/record/projection** describes query shape; `Entity` usually fits full persistence state better.
- **`PreparedStatement` input binding** differs from `ResultSet` output mapping; placeholders are for values, not column names.
- Aliases, types, and nullability are part of the API contract; changing them requires updating mappers and consumers.

Design along the chain **explicit SELECT columns → unique aliases → intentional SQL types → label-based mapper → NULL, time-zone, and precision handling → stable DTO contract**, rather than letting the driver guess everything for your application.
