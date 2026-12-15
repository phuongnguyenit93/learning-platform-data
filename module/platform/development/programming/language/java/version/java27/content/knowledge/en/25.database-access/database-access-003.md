# ResultSet and mapping data to Java models

In Java 27, **JDBC** remains the standard API for a Java application to work with relational databases through an appropriate driver. After executing an SQL query with `PreparedStatement`, the application typically receives a `ResultSet`: a cursor-backed collection of result rows that can be read sequentially and converted into business objects, DTOs, or Java `record`s.

From an SQL row such as:

```text
id | email             | credit_limit | joined_on  | active | loyalty_points
---+-------------------+--------------+------------+--------+---------------
 7 | lan@example.test  |       250.50 | 2026-11-27 | true   | NULL
```

the application wants to construct a strongly typed Java value:

```java
record Customer(
    long id,
    String email,
    BigDecimal creditLimit,
    LocalDate joinedOn,
    boolean active,
    Integer loyaltyPoints
) {}
```

That conversion is not just calling `getString()` for every column. You need to know the **SQL type**, how to handle **SQL NULL**, cursor movement order, when to close resources, domain constraints, and the conversions supported by the **JDBC driver** in use.

Objectives of this lesson in the **Database Access** chapter:

- Understand the `Connection → PreparedStatement → ResultSet` lifecycle.
- Read results by column label or column index in a controlled manner.
- Map `VARCHAR`, `BIGINT`, `DECIMAL`, `BOOLEAN`, `DATE`, and nullable data to appropriate Java types.
- Write a **row mapper** that separates SQL from Java models.
- Use `try-with-resources`, `SQLException`, metadata, and techniques to reduce overhead for large results.
- Avoid bugs such as losing SQL NULL, reducing monetary precision, mismatched aliases, or letting a `ResultSet` outlive an open connection.

The content uses the JDBC API officially supported in Java SE 27, without relying on obsolete mechanisms.

## 1. Where does ResultSet fit in the data access pipeline?

A query flows through these components:

```mermaid
flowchart LR
    A["Repository / DAO"] --> B["Connection"]
    B --> C["PreparedStatement"]
    C --> D["SQL + bound parameters"]
    D --> E["Database + JDBC driver"]
    E --> F["ResultSet: cursor + columns"]
    F --> G["Row mapper"]
    G --> H["Customer record / DTO"]
```

**`Connection`** represents a JDBC session with the database. **`PreparedStatement`** represents a prepared SQL statement together with value parameters. **`ResultSet`** represents the query result, not a `List` automatically holding ready-made domain Java objects.

Skeleton example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void printEmails(Connection connection) throws SQLException {
    String sql = """
        SELECT email
        FROM customers
        WHERE active = ?
        ORDER BY id
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setBoolean(1, true);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getString("email"));
            }
        }
    }
}
```

The snippet assumes a `customers` table with matching columns and an already-initialized `connection`. `PreparedStatement.executeQuery()` is for SQL statements producing a result set; for ordinary `INSERT`, `UPDATE`, and `DELETE` operations, use `executeUpdate()` or the corresponding dedicated API.

A `ResultSet` typically depends on the `Statement` and `Connection` that created it. Therefore, map the data **while resources remain open**, then return standalone DTOs/records rather than returning a live `ResultSet` to the presentation layer.

## 2. ResultSet cursor: before first row, next(), end

According to the Java SE 27 API, when receiving a `ResultSet`, the cursor starts **before the first row** (*before first*). Call `rs.next()` to advance to the next data row:

```java
try (ResultSet rs = statement.executeQuery()) {
    while (rs.next()) {
        long id = rs.getLong("id");
        System.out.println(id);
    }
}
```

`next()` returns:

- `true`: the cursor moved to a valid row; getters may be called on that row.
- `false`: no further rows remain.

For an empty result, `next()` returns `false` on the very first call; the loop body does not execute.

```text
Right after executing query:
    cursor -> [before row 1]

rs.next() == true:
    [row 1] <- cursor

rs.next() == true:
    [row 2] <- cursor

rs.next() == false:
    [after last row]
```

### Do not read before calling next()

```java
try (ResultSet rs = statement.executeQuery()) {
    // Wrong: cursor has not moved to any data row yet.
    // String email = rs.getString("email");

    if (rs.next()) {
        String email = rs.getString("email");
    }
}
```

Do not write one `rs.next()` to “initialize” and then begin `while (rs.next())`; that pattern **skips the first row**.

### Finding exactly one row

If a query is expected to return at most one row, use `if`:

```java
try (ResultSet rs = statement.executeQuery()) {
    if (!rs.next()) {
        // No data.
    } else {
        // Read the single found row.
    }
}
```

If the business contract **requires strictly one row**, also check `rs.next()` a second time to detect two or more rows. Better yet, SQL should enforce an appropriate unique key constraint and the query should filter by that key, rather than only checking row counts in Java.

### Scrollable ResultSets exist, but are not the default

The default `ResultSet` is **forward-only, read-only**:

```java
ResultSet.TYPE_FORWARD_ONLY
ResultSet.CONCUR_READ_ONLY
```

JDBC has other types such as `TYPE_SCROLL_INSENSITIVE` and `TYPE_SCROLL_SENSITIVE`, along with cursor navigation `absolute`, `relative`, and `previous`. How well drivers and databases support them varies; do not invoke scrolling operations on a forward-only `ResultSet` assuming they always work.

For services that mainly read data and map to records/DTOs, **forward iteration with `next()`** is usually the simplest, most memory-controllable, and most compatible choice.

## 3. Reading columns by index or column label?

JDBC allows retrieving values by **column ordinal index** or **column label**:

```java
long id = rs.getLong(1);
String email = rs.getString(2);
```

or:

```java
long id = rs.getLong("customer_id");
String email = rs.getString("customer_email");
```

**Column indices start at 1**, not 0 like a Java `List` or array. Column order follows the order in the `SELECT` list, not necessarily the declaration order in the table.

Example using aliases to decouple internal database names from output names:

```sql
SELECT
    c.id    AS customer_id,
    c.email AS customer_email
FROM customers c
```

Reading the exact **result labels**:

```java
long id = rs.getLong("customer_id");
String email = rs.getString("customer_email");
```

When `AS` is used, the returned label is the alias; without `AS`, the label is usually the column name. In queries with `JOIN`, especially avoid duplicate labels like `id` or `name` across multiple tables, because when looking up by name, JDBC may select the **first matching column**.

| Access method | Advantage | Risk |
|---|---|---|
| `getLong(1)` | Concise, may reduce name-lookup overhead | Changing `SELECT` order easily breaks the mapper |
| `getLong("customer_id")` | Self-describing, tied to explicit alias | Renaming alias requires updating the mapper |
| `findColumn("customer_id")` | Resolves index from label for repeated access | Must handle `SQLException` if label is invalid |

**Recommendation:** application queries should list required columns explicitly, assign unique aliases, and write mappers against those aliases. Avoid `SELECT *` in most repositories because schema changes can pull in extra data, duplicate column names, and unintended dependencies.

## 4. Choosing getters matching SQL types

`ResultSet` methods ask the driver to convert data from SQL to Java types. Common mappings:

| SQL type | Common Java getter | Java type |
|---|---|---|
| `VARCHAR`, `CHAR`, `NVARCHAR` | `getString(...)` | `String` |
| `INTEGER` | `getInt(...)` | `int` |
| `BIGINT` | `getLong(...)` | `long` |
| `BOOLEAN` / DB-equivalent type | `getBoolean(...)` | `boolean` |
| `DECIMAL(p,s)`, `NUMERIC(p,s)` | `getBigDecimal(...)` | `BigDecimal` |
| `DATE` | `getObject(label, LocalDate.class)` | `LocalDate` |
| `TIME` | `getObject(label, LocalTime.class)` | `LocalTime` |
| `TIMESTAMP` without time zone | `getObject(label, LocalDateTime.class)` | `LocalDateTime` |
| `TIMESTAMP WITH TIME ZONE` | `getObject(label, OffsetDateTime.class)` | `OffsetDateTime` |
| `VARBINARY` | `getBytes(...)` | `byte[]` |
| `BLOB`, `CLOB` | `getBinaryStream(...)`, `getCharacterStream(...)`, or appropriate LOB API | `InputStream`, `Reader`, `Blob`, `Clob` |

This is an **initial selection guide**, not a promise that every driver supports every type conversion: support depends on the JDBC specification, driver version, concrete SQL type, and how the database stores values. For instance, `BOOLEAN`, `TIMESTAMP WITH TIME ZONE`, and `UUID` may be implemented differently across database engines.

For nullable integer columns, primitive getters `getInt`/`getLong` require `wasNull()` or a suitable object getter to preserve missing-value information.

### Do not treat every column as a String

```java
// Less suitable if credit_limit is DECIMAL:
BigDecimal limit = new BigDecimal(rs.getString("credit_limit"));

// Clearer intent and preserves decimal precision:
BigDecimal limit = rs.getBigDecimal("credit_limit");
```

Use `getBigDecimal` for DECIMAL/NUMERIC rather than `getDouble` followed by conversion. When handling monetary amounts, do not silently round in the mapper layer if business policy requires preserving original values for reconciliation.

## 5. SQL NULL and the primitive getter trap

SQL `NULL` differs from the empty string `""`, the number `0`, or boolean `false`. However, Java getters returning primitive types cannot represent `null`.

Example with a `loyalty_points INTEGER NULL` column:

```java
int points = rs.getInt("loyalty_points");

if (rs.wasNull()) {
    System.out.println("Points not yet set");
} else {
    System.out.println("Points: " + points);
}
```

For an SQL `NULL` value:

- `getInt(...)` returns `0`.
- `getLong(...)` returns `0L`.
- `getBoolean(...)` returns `false`.
- `wasNull()` reports whether **the column read by the most recent getter was SQL NULL**.

Without `wasNull()`, `0` points and **non-existent** points collapse into one. Similarly, an account that is `false` and an undetermined status can be conflated.

### wasNull must be called immediately after the getter being checked

```java
int points = rs.getInt("loyalty_points");
boolean pointsMissing = rs.wasNull(); // Checks the exact column just read.

String email = rs.getString("email");
// rs.wasNull() now refers to email, NO LONGER points.

Integer nullablePoints = pointsMissing ? null : points;
```

This is one of the most frequent bugs when a mapper reads multiple nullable columns.

### Object-returning getters handle NULL more naturally

```java
String nickname = rs.getString("nickname");          // null if SQL NULL
BigDecimal price = rs.getBigDecimal("credit_limit"); // null if SQL NULL
```

Typed overloads can be convenient when supported by the driver:

```java
Integer nullablePoints = rs.getObject(
    "loyalty_points",
    Integer.class
);
```

Per the `getObject(columnLabel, Class<T>)` contract, the driver converts only when the type is supported; unsupported conversions can throw `SQLException` or `SQLFeatureNotSupportedException`. Do not blindly apply a convenient typed object mapping across all databases/drivers without testing.

### Required vs. optional: decide at the boundary

- **Required** column per schema/domain: if SQL returns `NULL`, the mapper should raise a contextual error to avoid constructing an invalid record.
- **Optional** column: allow `null` in the DTO if the contract states it clearly, or convert to an appropriate domain model in a later layer.
- Do not silently replace `NULL` with `0`, `false`, `""`, or the current date without a confirmed business rule.

`Optional<T>` is useful to indicate **presence or absence of a result object** in a repository API; you do not have to wrap every record field in `Optional<T>`. Define each field's nullability contract clearly.

## 6. getObject(..., Class<T>) and java.time temporal types

Since JDBC 4.2, JDBC includes mappings supporting modern date/time types in `java.time`, depending on the driver and column type:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

LocalDate joinedOn = rs.getObject("joined_on", LocalDate.class);

LocalDateTime createdLocal = rs.getObject(
    "created_local",
    LocalDateTime.class
);

OffsetDateTime createdOffset = rs.getObject(
    "created_with_offset",
    OffsetDateTime.class
);
```

These are standalone examples assuming the query includes the corresponding columns.

| Case | Java type to consider | What must be verified |
|---|---|---|
| Birth date / join date | `LocalDate` | No time of day, no time zone |
| Local wall time | `LocalTime` | Date and time-zone rules come from elsewhere |
| Local calendar date-time | `LocalDateTime` | Does not uniquely identify an instant |
| Time with UTC offset | `OffsetDateTime` | Does the driver/schema preserve and restore the offset? |
| Absolute instant | `Instant` in application model | Requires a clear conversion contract from SQL/driver type |

**Specifically:** `LocalDateTime` has no time zone; you cannot infer an absolute instant from `2026-11-27T09:00:00` alone without knowing the zone. `TIMESTAMP WITH TIME ZONE` also has different semantics across DBs; not every DB preserves the original offset.

If falling back to `rs.getTimestamp(...).toInstant()`, verify the column's meaning and how the driver applies time zones; for `TIMESTAMP` without time zone, conversion may depend on configuration and misinterpret the instant.

Do not use legacy date/time APIs merely because older JDBC examples used them; prefer `java.time` and driver-supported mappings with round-trip tests for dates and time zones.

## 7. Designing records/DTOs instead of passing ResultSet up to the business layer

A good mapper produces **Java values independent** of JDBC resources.

Example read model:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

record CustomerView(
    long id,
    String email,
    String displayName,
    BigDecimal creditLimit,
    LocalDate joinedOn,
    boolean active,
    Integer loyaltyPoints
) {}
```

Benefits:

- The business layer does not need to know about `SQLException` or column indices when reading fields.
- A record has explicit component names, making it suitable as a shallowly immutable DTO.
- Does not retain `ResultSet`, `Connection`, or `Statement` inside result objects.
- Enables testing the mapper and business logic separately.
- Makes required/optional rules easy to express at the data boundary.

However, a record does not validate database values automatically. If constraints such as non-blank `email`, non-negative `creditLimit`, or non-null `joinedOn` are needed, check them in the mapper, record constructor, or appropriate domain class. Agree on which layer owns validation to avoid conflicting error types.

### What is a RowMapper's responsibility?

```java
@FunctionalInterface
interface RowMapper<T> {
    T map(java.sql.ResultSet rs) throws java.sql.SQLException;
}
```

A `RowMapper` converts the **current row** of a `ResultSet` into an object. It **does not** call `rs.next()` itself when the outer loop owns the cursor. Avoid mixing cursor control with field mapping, which causes skipped rows or overlapping reads.

Conventions to follow:

1. The mapper receives a `ResultSet` **already positioned on a valid row**.
2. The mapper reads the exact aliases declared in the SQL statement.
3. The mapper checks SQL NULL before converting to primitives/domain values.
4. The mapper does not retain references to `ResultSet` or LOB resources that must remain alive after the cursor closes.
5. The mapper does not fire additional queries per row when an appropriate query/batch can be designed instead.

## 8. Complete example: querying and mapping ResultSet to a Customer record

The following example uses the **standard JDK 27 JDBC API**; connecting requires the real database's **JDBC driver**. The JDK provides the JDBC API but does not bundle drivers for every database.

### 8.1. Illustrative schema

The SQL below shows the meaning of the columns; syntax/boolean type may need adjustment per DBMS:

```sql
CREATE TABLE customers (
    id             BIGINT PRIMARY KEY,
    email          VARCHAR(255) NOT NULL,
    display_name   VARCHAR(200),
    credit_limit   DECIMAL(12, 2) NOT NULL,
    joined_on      DATE NOT NULL,
    active         BOOLEAN NOT NULL,
    loyalty_points INTEGER
);
```

A sample row:

```text
id=7
email=lan@example.test
display_name=Lan
credit_limit=250.50
joined_on=2026-11-27
active=true
loyalty_points=NULL
```

Each database has its own rules for `BOOLEAN`, `DATE`, schema names, and connection accounts. This example does not claim the DDL executes verbatim on every DBMS.

### 8.2. Java source code

Save as **`CustomerResultSetDemo.java`**:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class CustomerResultSetDemo {

    record Customer(
        long id,
        String email,
        String displayName,
        BigDecimal creditLimit,
        LocalDate joinedOn,
        boolean active,
        Integer loyaltyPoints
    ) {}

    private static <T> T required(T value, String column)
            throws SQLException {
        if (value == null) {
            throw new SQLException(
                "Required column has NULL value: " + column
            );
        }
        return value;
    }

    static Customer mapCustomer(ResultSet rs) throws SQLException {
        long id = rs.getLong("customer_id");
        if (rs.wasNull()) {
            throw new SQLException("customer_id must not be NULL");
        }

        String email = required(
            rs.getString("customer_email"), "customer_email"
        );

        String displayName = rs.getString("display_name"); // Nullable.

        BigDecimal creditLimit = required(
            rs.getBigDecimal("credit_limit"), "credit_limit"
        );

        LocalDate joinedOn = required(
            rs.getObject("joined_on", LocalDate.class), "joined_on"
        );

        boolean active = rs.getBoolean("active");
        if (rs.wasNull()) {
            throw new SQLException("active must not be NULL");
        }

        int rawPoints = rs.getInt("loyalty_points");
        Integer loyaltyPoints = rs.wasNull() ? null : rawPoints;

        return new Customer(
            id,
            email,
            displayName,
            creditLimit,
            joinedOn,
            active,
            loyaltyPoints
        );
    }

    static List<Customer> findActiveCustomers(Connection connection)
            throws SQLException {

        String sql = """
            SELECT
                id           AS customer_id,
                email        AS customer_email,
                display_name,
                credit_limit,
                joined_on,
                active,
                loyalty_points
            FROM customers
            WHERE active = ?
            ORDER BY id
            """;

        var customers = new ArrayList<Customer>();

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setBoolean(1, true);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    customers.add(mapCustomer(rs));
                }
            }
        }

        return List.copyOf(customers);
    }

    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");

        if (url == null || user == null || password == null) {
            throw new IllegalStateException(
                "JDBC_URL, JDBC_USER, and JDBC_PASSWORD must be configured"
            );
        }

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            for (Customer customer : findActiveCustomers(connection)) {
                System.out.println(
                    "id=" + customer.id()
                    + ", email=" + customer.email()
                    + ", creditLimit=" + customer.creditLimit()
                    + ", joinedOn=" + customer.joinedOn()
                    + ", points=" + customer.loyaltyPoints()
                );
            }
        }
    }
}
```

How to run (Unix-like shell example, after configuring an appropriate database and driver):

```shell
# Driver JAR provided by the database vendor or build system.
javac --release 27 CustomerResultSetDemo.java

# Linux/macOS: use ':' as the classpath separator.
java -cp ".:path/to/jdbc-driver.jar" CustomerResultSetDemo
```

Before running, provide the `JDBC_URL`, `JDBC_USER`, and `JDBC_PASSWORD` environment variables in your shell or a secure configuration tool. The example does not embed passwords in source. On Windows, the typical classpath separator is `;`; in Gradle/Maven, declare the JDBC driver as a runtime dependency instead of managing JARs manually.

**Important:** the example **compiles with standard JDBC APIs**; to connect and read real data, you must have a compatible driver, the `customers` table, and access permissions. Because real data is not bundled, output depends on the rows present in the database. With the sample row above (and `active = true`), the corresponding output looks like:

```text
id=7, email=lan@example.test, creditLimit=250.50, joinedOn=2026-11-27, points=null
```

Some drivers/DBMSs may differ in `BigDecimal` scale formatting, `getObject(..., LocalDate.class)` support, and `BOOLEAN` handling; run integration tests against the actual driver in use.

### Example breakdown

- The `SELECT` declares aliases `customer_id` and `customer_email`, so the mapper does not depend on column position.
- `getLong`, `getBoolean`, and `getInt` are checked with `wasNull` **immediately after each getter**.
- `getBigDecimal` preserves decimal digits without converting through `double`.
- `LocalDate` represents the join date without time of day.
- `displayName` and `loyaltyPoints` may be null; the model expresses this cleanly with `String`/`Integer`.
- Statement and ResultSet are closed inside try blocks; the Connection is owned by `main` and closed on completion.
- `findActiveCustomers` collects results into a List. This is appropriate **when row counts are bounded**; do not use it to load unbounded datasets.

## 9. Reusable RowMapper: separating cursor control from conversion logic

If multiple queries map the same data shape, you can declare an interface with the appropriate exception:

```java
@FunctionalInterface
interface RowMapper<T> {
    T map(java.sql.ResultSet rs) throws java.sql.SQLException;
}
```

Create a method dedicated to advancing the cursor and mapping:

```java
static <T> List<T> mapAll(
        java.sql.ResultSet rs,
        RowMapper<T> mapper) throws java.sql.SQLException {

    var items = new java.util.ArrayList<T>();

    while (rs.next()) {
        items.add(mapper.map(rs));
    }

    return List.copyOf(items);
}
```

Use within the scope where `ResultSet` is open:

```java
try (ResultSet rs = statement.executeQuery()) {
    List<CustomerResultSetDemo.Customer> customers =
        mapAll(rs, CustomerResultSetDemo::mapCustomer);
}
```

The call above assumes `mapAll` is placed where `CustomerResultSetDemo`'s type and mapper are accessible; if organized into a separate library class, adjust visibility and package declarations accordingly.

The key point is that **a single place is responsible for `rs.next()`**. The mapper processes only the current row. Do not put `next()` inside a mapper and pass that mapper into `while (rs.next())`; doing so drops alternating rows.

### Do not return ResultSet as a DAO output type

Pattern to avoid:

```java
// Avoid designing APIs like this:
ResultSet findCustomers();
```

It forces the caller to retain/close the statement and connection and handle `SQLException` at an inappropriate layer. Especially if the DAO closes the connection before returning the `ResultSet`, the caller may be unable to read data.

A repository API should return Java types like `List<Customer>`, `Optional<Customer>`, `Page<Customer>`, or a sequential processing mechanism with a **clear resource lifecycle**.

## 10. Fetching a single row with Optional<T>

When querying by a unique key, the API can return `Optional<Customer>`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

static Optional<CustomerResultSetDemo.Customer> findById(
        Connection connection,
        long id) throws SQLException {

    String sql = """
        SELECT
            id AS customer_id,
            email AS customer_email,
            display_name,
            credit_limit,
            joined_on,
            active,
            loyalty_points
        FROM customers
        WHERE id = ?
        """;

    try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

        statement.setLong(1, id);

        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }

            var customer = CustomerResultSetDemo.mapCustomer(rs);

            if (rs.next()) {
                throw new SQLException(
                    "Query by ID returned more than one row"
                );
            }

            return Optional.of(customer);
        }
    }
}
```

`Optional.empty()` represents **no matching row**. This differs from a row containing some SQL NULL columns. With `id` as primary key, the database is responsible for enforcing uniqueness; the extra check simply catches data or query anomalies violating assumptions.

**Do not** use `Optional.ofNullable(mapCustomer(rs))` as a substitute for checking row absence: the mapper must only be called once the cursor has moved to a valid row.

## 11. ResultSetMetaData: inspecting result shape

When building dynamic data readers or diagnosing schema errors, use `ResultSetMetaData`:

```java
import java.sql.ResultSetMetaData;
import java.sql.Types;

try (ResultSet rs = statement.executeQuery()) {
    ResultSetMetaData meta = rs.getMetaData();

    for (int column = 1; column <= meta.getColumnCount(); column++) {
        System.out.println(
            meta.getColumnLabel(column)
            + " | SQL type=" + meta.getColumnTypeName(column)
            + " | JDBC code=" + meta.getColumnType(column)
        );
    }
}
```

Useful methods:

| API | Effect |
|---|---|
| `getColumnCount()` | Number of columns in the result |
| `getColumnLabel(i)` | Column label, honoring `AS` alias |
| `getColumnName(i)` | Column name per driver metadata |
| `getColumnType(i)` | SQL type code per `java.sql.Types` |
| `getColumnTypeName(i)` | Type name returned by DBMS/driver |
| `getColumnClassName(i)` | Java class typically returned by `getObject(i)` |
| `getPrecision(i)`, `getScale(i)` | Numeric or size parameters per metadata |
| `isNullable(i)` | Nullability: nullable, no nulls, or unknown |

If `isNullable(i)` returns `columnNullableUnknown`, **do not** infer that the column is non-null. Metadata comes from the driver/database and does not replace business contracts. Queries with expressions, JOINs, or aggregates can produce columns whose type/nullability differs from the underlying table columns.

`getColumnLabel` differs from `getColumnName`; when using `AS`, focus on the **label** your mapper reads.

### Do not use metadata to replace schema versioning

An application-specific mapper should normally rely on a stable SQL projection and controlled schema migrations. Inspecting metadata for every query and guessing mappings at runtime makes schema drift harder to catch.

Metadata is suited for dynamic data exports, query result viewers, admin tools, or diagnostics. For static domain models, explicit column names and Java types are safer and easier to test.

## 12. Mapping JOINs and aggregates: one SQL row is not always one entity

JOIN example:

```sql
SELECT
    o.id AS order_id,
    o.customer_id AS order_customer_id,
    i.id AS item_id,
    i.quantity AS item_quantity
FROM orders o
JOIN order_items i ON i.order_id = o.id
ORDER BY o.id, i.id
```

An order with three line items will appear as **three rows in the ResultSet**. If a mapper creates a complete `Order` for every row, you may end up with three duplicate order objects and miss aggregating child items.

Two common strategies:

1. **Flat projection:** map each row to `OrderItemRow(orderId, customerId, itemId, quantity)`, then group by `orderId` in a separate step.
2. **Aggregate assembler:** iterate an ordered ResultSet, creating/populating one `Order` aggregate per `orderId`, guarding against duplicates and assembling child data.

With `LEFT JOIN`, child-table columns can be SQL NULL when no child exists. Never call `getLong("item_id")` and construct an item with ID 0 when NULL actually means **no item exists**.

Aggregate queries like `COUNT(*)` or `SUM(amount)` also have specific types/nullability: `COUNT(*)` normally returns a non-NULL count, while `SUM(...)` can return NULL when no valid values exist to sum. Choose `Long`, `BigDecimal`, and empty-case handling based on the specific query rather than a single base column's type.

## 13. Tricky types: enum, JSON, array, and LOB

Not every SQL type has a uniform Java conversion across all databases.

### Enums stored as VARCHAR

```java
enum OrderStatus {
    NEW, PAID, CANCELLED
}

String rawStatus = rs.getString("status");

if (rawStatus == null) {
    throw new SQLException("status must not be NULL");
}

OrderStatus status;
try {
    status = OrderStatus.valueOf(rawStatus);
} catch (IllegalArgumentException exception) {
    throw new SQLException(
        "Unsupported status value: " + rawStatus,
        exception
    );
}
```

`valueOf` is case-sensitive and accepts only exact enum names. When external data or different versions can introduce new states, define a versioning policy: fail-fast, compatibility mapping, or an explicit `UNKNOWN` value. Never silently map unknown errors to a default enum if doing so alters business meaning.

### JSON, UUID, ARRAY

- `JSON` may be returned by the driver as a `String`, a specialized object, or an extended SQL type.
- `UUID` may support `getObject(label, UUID.class)` on some drivers, though it is not a universal contract across all column/string representations.
- `ARRAY` can be read via `ResultSet.getArray`, though element types, null rules, and resource release depend on the driver.

For JSON, use a proper parser/serializer matching the schema instead of ad-hoc string slicing. For UUID, if stored as text, you can read with `getString` and parse via `UUID.fromString` after validation, or use a typed getter **when verified for your driver**.

### BLOB/CLOB and streaming resources

For attachments or large documents, avoid loading the entire payload into a `byte[]` or `String` when size is unbounded.

```java
try (ResultSet rs = statement.executeQuery()) {
    while (rs.next()) {
        try (var input = rs.getBinaryStream("file_payload")) {
            if (input != null) {
                // Stream data to an authorized storage target.
                copyPayload(input);
            }
        }
    }
}
```

`copyPayload` is an illustrative application method taking an `InputStream`; it must enforce size limits, error handling, and safe storage placement. `getCharacterStream` is for large character data.

**Note:** streams obtained from a `ResultSet` may remain valid only while the corresponding cursor/`ResultSet` is open, and some drivers impose restrictions when advancing the cursor or reading other columns. Process contents within the current row's scope, close resources properly, and do not keep streams to read after the DAO has closed the connection.

## 14. Lifecycle and try-with-resources

A clear resource scope:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Map data to Java objects here.
        }
    }
}
```

In this example, `dataSource`, `sql`, and `customerId` are declared at the application layer. Using current `javax.sql.DataSource` fits server applications and connection pooling.

Try-with-resources:

- Closes `ResultSet`, then `PreparedStatement`, then `Connection` in reverse order of acquisition.
- Closes them even if the mapper throws `SQLException` or a runtime error.
- Lets the caller decide error handling rather than swallowing errors inside the DAO.
- With a pooled `DataSource`, `Connection.close()` usually **returns the connection to the pool** per implementation, rather than immediately closing the physical socket.

Do not store a `ResultSet` in a singleton field or share the same `ResultSet` across multiple virtual threads: the cursor is stateful, and JDBC operations do not become thread-safe simply because the application uses modern thread concurrency.

### Closing may happen sooner than you think

A `Statement` typically closes its current `ResultSet` when the statement is closed or re-executed per JDBC rules. Therefore, do not reuse the same `PreparedStatement` to run another query while a caller is still consuming the previous result.

If business logic calls external APIs (HTTP, email, RPC) inside `while(rs.next())`, the database connection can be held open during network waits. Separate data retrieval from external processing when possible and memory permits, or design bounded streaming/transactions carefully.

## 15. Reading large results: fetchSize, row limits, and pagination

The earlier `findActiveCustomers` example stored every row in an `ArrayList`. If a table has millions of rows, that consumes excessive memory and holds connections open too long.

### setFetchSize is only a hint

```java
try (PreparedStatement statement =
         connection.prepareStatement(sql)) {

    statement.setFetchSize(200);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            processRow(rs);
        }
    }
}
```

`setFetchSize(200)` is a **hint** about how many rows the driver should fetch at a time when more rows are needed; it is not an exact 200-row cap, not pagination, and **does not** guarantee every driver streams rather than buffering the entire result in memory. Some drivers require specific transaction modes, fetch modes, or URL properties.

`processRow(rs)` in the example processes the current row; it should execute quickly and not retain resources beyond scope.

### setMaxRows does not replace a pagination policy

```java
statement.setMaxRows(500);
```

Per the API, this caps the maximum number of rows in a `ResultSet` produced by the statement. It helps prevent reading excessive rows, but does not guarantee the database executes the query as efficiently as SQL with `WHERE`, `ORDER BY`, and an explicit row limit; nor does it provide stable pagination on its own.

### Keyset pagination

For large tables or high-volume endpoints, you can use *keyset pagination* on a stably ordered key:

```sql
SELECT id, email, credit_limit
FROM customers
WHERE id > ?
ORDER BY id
FETCH FIRST 100 ROWS ONLY
```

`FETCH FIRST ... ROWS ONLY` is supported in many modern DBMSs, though row-limiting syntax differs across engines. Use the right syntax for your DBMS; `?` in the query above is a `PreparedStatement` parameter, not a placeholder for table/column names.

Keyset pagination avoids large-offset degradation, though concurrent data changes can still affect result sets depending on transaction isolation and business contracts. If the sort column is not unique, add a secondary tie-breaker key for deterministic ordering.

### Do not turn ResultSet into a Java Stream lightly

A JDBC `ResultSet` has a cursor and a lifecycle tied to a connection; it **is not itself a `java.util.stream.Stream`**. A `Stream<Customer>` adapter without strict close and exception management easily leaks connections or surfaces I/O errors only after the caller has exited the DAO scope.

For large volumes, APIs taking callbacks/lambdas with checked `SQLException`, pagination mechanisms, or dedicated batch processors are usually easier to control than exposing a lazy stream lacking clear resource ownership.

## 16. SQLException and diagnosing mapping errors

Causes of failure can include:

- Column label not found because an alias changed.
- Driver does not support converting from the SQL type to the requested Java type.
- Column value violates domain constraints.
- Connection or `ResultSet` already closed.
- Network/database failure while fetching subsequent rows.
- Schema migration and application code are on incompatible versions.

Example:

```java
try {
    // Execute query and mapping.
} catch (SQLException exception) {
    System.err.println(
        "SQLState=" + exception.getSQLState()
        + ", vendorCode=" + exception.getErrorCode()
    );
    throw exception;
}
```

`SQLException.getSQLState()` and `getErrorCode()` assist incident triage, though exact codes depend on the DBMS/driver. Never log full SQL statements containing sensitive parameters or personal data just for debugging.

A mapper can also throw validation errors when data breaks invariants. Distinguish **anomalous data**, **conversion errors**, and **infrastructure failures** per the data-access layer contract; never blindly turn every exception into “customer not found.”

### Do not silently substitute values when mapping fails

```java
// Do not:
// try {
//     return rs.getObject("joined_on", LocalDate.class);
// } catch (SQLException e) {
//     return LocalDate.now();
// }
```

Today's date is not equivalent to a join date that failed to read. Doing this makes corrupted data appear valid and impedes auditing.

If a fallback is needed because a driver lacks typed getter support, define an equivalent mapping ahead of time, test it, and catch only the relevant exception type rather than catching all `SQLException`s and fabricating default data.

## 17. Data safety and parameterized queries

`ResultSet` is primarily a read API, yet a mapper is only trustworthy when the input SQL was built properly.

### Preventing SQL injection with PreparedStatement

```java
String sql = """
    SELECT id, email
    FROM customers
    WHERE email = ?
    """;

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, userEmail);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Map declared columns.
        }
    }
}
```

`userEmail` is bound as **data**, never concatenated into SQL structure. The `?` marker represents a **parameter value**, not a table name, column name, or arbitrary SQL fragment. For dynamic sort/field requests, use an **allowlist** of permitted column names and build SQL in a controlled manner.

### Do not emit sensitive data to logs

Columns such as email, account number, tokens, or personal details can appear in a `ResultSet`. Log only diagnostic information permitted for recording; avoid `System.out.println(rs.getString("password_hash"))` or dumping all column metadata/values in production.

### Do not assume an immutable Java model means safe data

A shallowly immutable `record` prevents accidental mutation of fields. However, database values must still be validated or encoded when used in other contexts: HTML, JSON, secondary SQL, file paths, or business rules. A mapper does not replace output encoders or authorization checks.

## 18. Testing mappers and JDBC integration

Tests for a row mapper should cover **present data**, **missing data**, and **invalid data**.

| Case | Expectation |
|---|---|
| Complete single row | Constructs accurate record/DTO |
| Zero rows | Repository returns empty list or `Optional.empty()` |
| SQL NULL on optional field | Preserves `null` or agreed “absent” representation |
| SQL NULL on required field | Fails clearly without substituting default values |
| `0` in nullable integer column | Distinguished from SQL NULL via `wasNull` |
| `false` in nullable boolean column | Distinguished from SQL NULL when needed |
| High-scale DECIMAL | Preserves `BigDecimal` without precision loss |
| Dates and time zones | Verified mapping across intended date/time range |
| Alias or schema changes | Mapping failures caught cleanly in tests |
| Multiple rows and JOINs | Correct element count, no skipped first row or duplicated aggregates |
| Driver unsupported conversion | Tested error handling or verified mapping fallback |
| Exception while reading ResultSet | Statement/ResultSet/Connection still closed |

### Test with a real driver

Unit tests with a mock `ResultSet` verify getter call sequences and `wasNull`, but **cannot** simulate all driver type conversions and SQL behaviors.

An integration test against a DBMS/driver matching production should verify:

1. Whether `DATE`/`TIMESTAMP` columns map accurately to `java.time` types.
2. Whether `DECIMAL`/`NUMERIC` preserves scale/precision properly.
3. Whether `NULL` and aliases behave as expected.
4. Whether `setFetchSize`, transactions, cursors, and timeouts behave properly.
5. Whether queries remain valid after schema migrations.

JDK 27 provides the JDBC API; **database drivers are not built into the JDK for every DBMS**. Do not treat a Java example using only `java.sql` as a passed integration test without a real database and driver.

## 19. Mapper design checklist

Before finalizing a read repository, verify:

1. **Is the projection explicit?** `SELECT` only needed columns, unique aliases, avoid `SELECT *`.
2. **Is `ResultSet.next()` called in only one place?** Avoid skipping the first row.
3. **Do Java types reflect SQL types?** Use `BigDecimal` for DECIMAL, `java.time` appropriately for date/time.
4. **Is SQL NULL handled explicitly?** Especially with primitive getters and `wasNull`.
5. **Are required/optional rules defined?** Do not turn missing values into arbitrary defaults.
6. **Is the mapper decoupled from business flow?** It only converts the current row to an object.
7. **Does `ResultSet`/LOB stream escape the resource-closing scope?**
8. **Are row counts and fetch size controlled?** Do not load unbounded rows into a `List`.
9. **Are queries safe?** Use `PreparedStatement` and value binding.
10. **Tested against a real DB driver and schema migrations?**
11. **Are timeouts, connection closing, and transaction management in place?**
12. **Are empty results distinguished from data-reading errors?**

The best mapper is not the one with the fewest lines of code; it is the mapper that **preserves the meaning of data**, makes contracts explicit, and surfaces errors at the right place.

## 20. Practice exercises

### Exercise 1 — Cursor

With a `ResultSet` containing 3 rows, how many rows does the following snippet read?

```java
rs.next();
while (rs.next()) {
    System.out.println(rs.getLong("id"));
}
```

Fix it so all 3 rows are processed.

### Exercise 2 — Null with primitive getters

Column `discount_percent INTEGER NULL` can hold `0`, `20`, or `NULL`. Write Java code mapping it to `Integer` so all three states are preserved accurately.

### Exercise 3 — Aliases

Given SQL:

```sql
SELECT c.id AS customer_id, o.id AS order_id
FROM customers c
JOIN orders o ON o.customer_id = c.id
```

Why is `rs.getLong("id")` unsuitable? Write two correct calls using the aliases.

### Exercise 4 — DATE and DECIMAL

Map `joined_on DATE NOT NULL` and `balance DECIMAL(12,2) NOT NULL` to `LocalDate` and `BigDecimal`. If a column returns SQL NULL despite the schema declaring NOT NULL, what should the mapper do?

### Exercise 5 — Returning Optional

Write a repository method `findById(Connection, long)` returning `Optional<Customer>`; distinguish **no row found** from **a row with an optional NULL column**.

### Exercise 6 — Large datasets

A query returns 5 million rows. Explain why `while(rs.next()) { list.add(map(rs)); }` may be unsuitable and name at least two alternatives.

### Exercise 7 — Metadata

Write code that gets `getColumnCount()` and loops from `1` to the column count to print `getColumnLabel(i)` alongside `getColumnTypeName(i)`.

### Exercise 8 — One-to-many JOIN

One order with 4 items produces 4 rows from a JOIN. Design an `OrderItemRow` or an aggregation approach to group rows into an `Order` with 4 items without creating 4 separate orders.

### Exercise 9 — JDBC and security

Querying by an externally supplied email: why is `"WHERE email = '" + email + "'"` dangerous? Which tool should be used to pass the email as a value rather than syntax?

### Exercise 10 — Driver-specific behavior

A driver throws `SQLFeatureNotSupportedException` when calling `getObject("joined_on", LocalDate.class)`. List the steps to investigate the cause and testing requirements before switching to another conversion method.

### Suggested answers

```java
// Exercise 1: do not call next() before the loop.
while (rs.next()) {
    System.out.println(rs.getLong("id"));
}

// Exercise 2: preserve NULL.
int rawDiscount = rs.getInt("discount_percent");
Integer discount = rs.wasNull() ? null : rawDiscount;

// Exercise 3: explicit aliases.
long customerId = rs.getLong("customer_id");
long orderId = rs.getLong("order_id");

// Exercise 4: types and constraints.
LocalDate joined = rs.getObject("joined_on", LocalDate.class);
BigDecimal balance = rs.getBigDecimal("balance");

if (joined == null || balance == null) {
    throw new SQLException("Required column is NULL");
}

// Exercise 7: metadata uses 1-based indexing.
var metadata = rs.getMetaData();
for (int i = 1; i <= metadata.getColumnCount(); i++) {
    System.out.println(
        metadata.getColumnLabel(i)
        + " -> " + metadata.getColumnTypeName(i)
    );
}
```

Exercise 5: use `if (!rs.next()) return Optional.empty()`, while nullable columns remain null on the mapped object. Exercise 6: use pagination, row-by-row callback processing, or DB-side aggregation; `setFetchSize` is a hint and does not solve storing 5 million objects in RAM. Exercise 8: group by `orderId` or map a flat projection and assemble intentionally. Exercise 9: use `PreparedStatement` with `?` and `setString`. Exercise 10: check SQL type, driver version, JDBC contract, and test against a real database; do not swallow conversion errors.

## 21. Summary

`ResultSet` in Java 27 is a **cursor over JDBC results**, not a list of domain objects. It starts before the first row, requires `next()` to advance, and must be read while `Statement`/`Connection` remain valid. Getters read SQL values by index or label and depend on driver conversion rules.

Accurate mapping to Java requires:

- **Stable and unique column names/aliases**.
- **Matching Java types**: `BigDecimal` for decimals, `LocalDate`/`LocalDateTime`/`OffsetDateTime` per temporal semantics, reference types for nullable values.
- **Checking `wasNull()` immediately after primitive getters** to avoid conflating SQL NULL with `0` or `false`.
- **Well-scoped row mappers**, returning standalone records/DTOs without manipulating the cursor when the caller drives iteration.
- **Lifecycle management via try-with-resources**, combined with pagination, row limits, timeouts, and `SQLException` handling policies.
- **Integration testing against the real DBMS/driver**, especially for temporal mappings, LOBs, extended types, and edge-case values.

Following these principles keeps the data access layer maintainable and reduces the risk of corrupting data semantics right at the SQL–Java boundary.

## References

- [Java SE 27 API — ResultSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/ResultSet.html): cursor, `next()`, column getters, `wasNull()`, `getObject(..., Class<T>)`, and lifecycle.
- [Java SE 27 API — ResultSetMetaData](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/ResultSetMetaData.html): `getColumnCount`, label, name, SQL type, precision, scale, and nullability.
- [Java SE 27 API — PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding, `executeQuery()`, and statement management.
- [Java SE 27 API — Connection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html): connection management, transactions, and resource lifecycles.
- [Java SE 27 API — Statement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Statement.html): fetch size, row limits, query timeout, and result sets.
- [Java SE 27 API — SQLException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html): SQLState, error code, and exception chains.
- [Java SE 27 API — Types](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Types.html): JDBC type codes.
- [Java SE 27 API — BigDecimal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html): exact decimal representation.
- [Java SE 27 API — LocalDate](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html): date without time or time-zone information.
- [Java SE 27 API — DataSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html): obtaining connections in applications.
- [JDBC 4.3 Specification (JSR 221)](https://jcp.org/en/jsr/detail?id=221): conversion rules between JDBC/SQL and Java types; verify against the running driver.
