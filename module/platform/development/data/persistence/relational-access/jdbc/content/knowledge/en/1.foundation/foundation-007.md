# Mapping Between Tables, Rows, Columns, and Java Objects in JDBC

## 1. From Relational Data to Java Objects

**JDBC (Java Database Connectivity)** is Java's standard API for accessing relational databases: sending SQL, passing parameters, reading results, updating data, and managing transactions. When working with JDBC, we deal with two ways of organizing information:

- **Relational databases** store data in **tables**. Each table has **columns** describing data attributes and **rows** holding the values of individual records.
- **Java programs** represent data using **objects**, **fields** or `record` components, and types such as `long`, `String`, `BigDecimal`, and `LocalDate`.

These two organizations can correspond to one another, yet do not become one automatically. SQL returns a **set of rows and columns**, while Java must **read and map** those values into appropriate types. JDBC provides APIs like `Connection`, `PreparedStatement`, and `ResultSet` for this work; it does not automatically turn every row into a business object.

Lesson objectives:

1. Recognize tables, rows, columns, primary keys, and foreign keys from a Java perspective.
2. Explain how to map a single record to a Java object and a set of records to a collection.
3. Use JDBC to read column values into objects as well as write object values back to a table.
4. Identify the limits of one-table ↔ one-class mapping, especially with multi-table relationships, `NULL` values, and mismatched data types.

## 2. Tables, Rows, and Columns: The `customers` Example

Suppose a customer management application has the SQL table:

~~~sql
CREATE TABLE customers (
    id            BIGINT PRIMARY KEY,
    full_name     VARCHAR(150) NOT NULL,
    credit_limit  DECIMAL(15, 2),
    registered_on DATE,
    active        BOOLEAN NOT NULL
);
~~~

This is illustrative SQL syntax; data types, auto-increment key declarations, and certain constraints may differ across database management systems.

Example rows in the table:

| id | full_name | credit_limit | registered_on | active |
|---:|---|---:|---|---|
| 101 | Nguyễn An | 1500000.00 | 2026-01-12 | TRUE |
| 102 | Trần Bình | `NULL` | 2026-02-03 | TRUE |
| 103 | Lê Chi | 500000.00 | `NULL` | FALSE |

Core concepts:

- **Table** `customers` represents a collection of customer records sharing a common structure.
- **Column** `full_name` has a name, type `VARCHAR(150)`, and a `NOT NULL` constraint; `credit_limit` holds exact decimal numbers and permits `NULL`.
- **Row** `id = 101` holds one tuple of values corresponding to each column. A row is not a Java object; it is a record in a relation.
- **Primary key** `id` uniquely identifies a row in the table and cannot accept `NULL`.
- **Constraints** such as `NOT NULL`, `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, and `CHECK` (when defined) are enforced by the database. Java can validate inputs, but cannot replace these constraints.

In a relational DBMS, rows **have no guaranteed stable order** unless the query includes `ORDER BY`. The value `id = 101` identifies the record, whereas "first row" is merely a transient position in a query result.

## 3. Mapping SQL Data to a Java Model

A Java type holding customer data can be declared using a `record` (Java 16+):

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;

public record Customer(
        long id,
        String fullName,
        BigDecimal creditLimit,
        LocalDate registeredOn,
        boolean active
) {}
~~~

Conceptual diagram:

~~~mermaid
flowchart LR
    subgraph SQL["Relational Database"]
      A["Table customers"]
      B["Row id = 101"]
      C["Columns: id, full_name,<br/>credit_limit, registered_on, active"]
      A --> B
      B --> C
    end
    C -->|"ResultSet + mapping"| D
    subgraph JAVA["Java Memory"]
      D["Customer(id, fullName,<br/>creditLimit, registeredOn, active)"]
    end
~~~

| Database | Java Equivalent | Points to Watch |
|---|---|---|
| Table `customers` | Object type `Customer` | One table can be represented by multiple DTO/view types |
| Row with `id = 101` | A `Customer` value holding the row's data | Created only after the application performs mapping |
| Column `full_name` | `fullName: String` | SQL and Java names do not need to match identically |
| Column `credit_limit` | `creditLimit: BigDecimal` | Exact decimal numbers; column permits `NULL` |
| Column `registered_on` | `registeredOn: LocalDate` | Date only; convert JDBC types when needed |
| Column `active` | `active: boolean` | Primitive chosen because the SQL column is declared `NOT NULL` |
| Primary key `id` | `id: long` | Identifies the record when querying/updating, though a Java `record` is not automatically linked to the database |

Conceptually, this correspondence is known as **object–relational mapping**. With **plain JDBC**, Java code performs the mapping explicitly; ORM frameworks such as JPA/Hibernate provide higher-level mapping and object management with their own rules.

**Distinguishing identity:** two separate Java objects can both hold `id = 101` while still being two distinct objects in memory. The primary key identifies the *database record*; the `==` operator on references compares *Java object identity*. A `record` provides value equality via `equals()`, which still creates no automatic link to the SQL row.

## 4. A Table with Many Rows ↔ A Collection of Java Objects

If a query returns three rows, the application can construct three `Customer` objects and place them in a `List<Customer>`. The data flow is:

~~~text
SELECT ... FROM customers
             │
             ▼
ResultSet: row 1 -> row 2 -> row 3
             │        │        │
             ▼        ▼        ▼
         Customer  Customer  Customer
             └────────┼────────┘
                      ▼
                List<Customer>
~~~

Crucially, `ResultSet` maintains a **cursor**. Initially the cursor sits before the first row; each call to `resultSet.next()` advances it to the next row. Values from the current row are read using `getLong(...)`, `getString(...)`, `getBigDecimal(...)`, and matching getters.

The application must **construct an object each time `next()` returns `true`**. `ResultSet` never generates `Customer` instances automatically, and `ResultSet` is not a `List<Customer>`.

## 5. JDBC Example: Querying and Constructing `Customer` Objects

Here is a complete repository example using `javax.sql.DataSource` to obtain `java.sql.Connection` and `java.sql.ResultSet` to read data. Assume the `customers` table exists as in section 2, and the application has a JDBC driver and configured `DataSource`.

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Customer> findByActive(boolean active) throws SQLException {
        String sql = """
                SELECT id, full_name, credit_limit, registered_on, active
                FROM customers
                WHERE active = ?
                ORDER BY id
                """;
        List<Customer> customers = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setBoolean(1, active);

            try (ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    long id = resultSet.getLong("id");
                    String name = resultSet.getString("full_name");

                    // Object getters return null if the SQL column is NULL.
                    java.math.BigDecimal limit =
                            resultSet.getBigDecimal("credit_limit");
                    Date sqlDate = resultSet.getDate("registered_on");
                    java.time.LocalDate registeredOn =
                            sqlDate == null ? null : sqlDate.toLocalDate();

                    boolean isActive = resultSet.getBoolean("active");
                    customers.add(new Customer(
                            id, name, limit, registeredOn, isActive));
                }
            }
        }
        return customers;
    }
}
~~~

This example uses Java 17+ (text blocks and `record`). The same JDBC APIs work on older Java versions by replacing `record` with a class and text blocks with ordinary strings.

### Reading the Example in Order

1. **`DataSource.getConnection()`** obtains a connection to the database.
2. **`prepareStatement(sql)`** creates a SQL statement with a `?` placeholder. `setBoolean(1, active)` binds the first parameter (JDBC parameter indices start at **1**).
3. **`executeQuery()`** runs the query and returns a `ResultSet`.
4. **`next()`** steps through each row, getters read column values, and `new Customer(...)` creates a Java record for that row.
5. **`customers.add(...)`** collects the objects into an independent collection.
6. **`try-with-resources`** closes `ResultSet`, `PreparedStatement`, and `Connection` even if `SQLException` occurs. `List<Customer>` remains usable after the JDBC resources close.

**Why use `PreparedStatement`?** Parameter values are bound separately from SQL structure, avoiding concatenating user input directly into the query string. The `?` marker is for **values** only, not table or column names.

**Why include `ORDER BY id`?** We request the result order explicitly. Without `ORDER BY`, the database does not promise rows will arrive in primary key or storage order.

### Extracting Mapping Outside the Loop

When multiple queries return the same `Customer` shape, row-to-object conversion can be extracted into a helper:

~~~java
private static Customer mapCustomer(ResultSet rs) throws SQLException {
    Date date = rs.getDate("registered_on");
    return new Customer(
            rs.getLong("id"),
            rs.getString("full_name"),
            rs.getBigDecimal("credit_limit"),
            date == null ? null : date.toLocalDate(),
            rs.getBoolean("active")
    );
}
~~~

This method is called **after `rs.next()` has positioned the cursor on a valid row**, and **before closing `ResultSet`**. It is a simple *row mapper*: it converts one row into one object without executing queries or opening connections itself.

## 6. Distinguishing SQL `NULL` from Java Values

SQL `NULL` means **no defined value**; it is not equivalent to 0, an empty string, or `false`.

In Java, reference types can hold `null`, whereas primitive types (`int`, `long`, `boolean`, etc.) cannot:

| SQL Value | JDBC Getter | Value Received in Java |
|---|---|---|
| `full_name = 'Nguyễn An'` | `getString("full_name")` | `String` containing the text |
| `credit_limit = NULL` | `getBigDecimal("credit_limit")` | `null` |
| `registered_on = NULL` | `getDate("registered_on")` | `null` |
| `id = 101` | `getLong("id")` | `long = 101` |
| `active = TRUE` | `getBoolean("active")` | `boolean = true` |

If you call `getLong()`, `getInt()`, or `getBoolean()` on a column holding SQL `NULL`, the getter returns the primitive default (`0` or `false`). When you need to distinguish `NULL` from a real value, call **`wasNull()` immediately after the getter**:

~~~java
long managerId = resultSet.getLong("manager_id");
Long nullableManagerId = resultSet.wasNull() ? null : managerId;
~~~

This example assumes a nullable `manager_id` column. For a non-nullable field like `customers.id`, `long` can be used directly. For fields that may lack data, reference types (`Long`, `BigDecimal`, `LocalDate`) represent absence accurately.

**Caution:** `Optional<T>` works well on query return APIs such as `Optional<Customer>`. For data models and JDBC itself, `Optional` does not perform `NULL` mapping automatically and does not need to be used as object fields.

## 7. SQL Types Do Not Map 1-to-1 to Java Types

Common mapping pairs:

| SQL Type | Common Java Type | Notes |
|---|---|---|
| `SMALLINT`, `INTEGER` | `short`/`Short`, `int`/`Integer` | Choose based on range and `NULL` allowance |
| `BIGINT` | `long`/`Long` | `long` cannot represent `NULL` |
| `VARCHAR`, `CHAR` | `String` | Length limits enforced by the database |
| `DECIMAL`, `NUMERIC` | `BigDecimal` | Suitable for exact decimals such as money |
| `REAL`, `FLOAT`, `DOUBLE` | `float`, `double`, or wrappers | Binary approximation; not ideal for currency |
| `BOOLEAN`, `BIT` | `boolean`/`Boolean` | Support and storage representation depend on database/driver |
| `DATE` | `LocalDate` or `java.sql.Date` | `LocalDate` is usually cleaner in domain models |
| `TIME` | `LocalTime` or `java.sql.Time` | Time-of-day only (hours/minutes/seconds) |
| `TIMESTAMP` | `LocalDateTime` or other fitting temporal type | Must distinguish timestamps with vs. without time zone |
| `BINARY`, `VARBINARY` | `byte[]` | Large payloads may require streaming |
| `BLOB`, `CLOB` | `Blob`, `Clob`, or extracted data | Requires managing resources, size, and lifecycle |

SQL types and conversion support depend on both the driver and the DBMS. `ResultSet.getObject(column, SomeType.class)` can directly retrieve modern Java types when supported by the driver; for `DATE`, the example above uses `getDate(...).toLocalDate()` to show the conversion explicitly.

**Money and decimals:** use `BigDecimal` instead of `double` when decimal precision and explicit rounding rules matter. `DECIMAL(15, 2)` enforces precision/scale bounds at the database; `BigDecimal` in Java does not automatically enforce those database bounds.

**Date and time:** `DATE` stores only a calendar date, while `TIMESTAMP` semantics vary by database. Never assume a `TIMESTAMP` column automatically represents a UTC instant; agree on time zone conventions and Java types matching actual data semantics.

## 8. Mapping Column Names, Column Indices, and Aliases

`ResultSet` can read columns by **1-based index** or by **column label**:

~~~java
long idByIndex = resultSet.getLong(1);
long idByLabel = resultSet.getLong("id");
~~~

With `SELECT id, full_name FROM customers`, both refer to the first `id` column. However, changing the `SELECT` column order shifts indices. Reading by label stays clearer as queries evolve.

Aliases supply readable labels and disambiguate identically named columns in joins:

~~~sql
SELECT c.id AS customer_id,
       c.full_name AS customer_name
FROM customers AS c
WHERE c.id = ?
~~~

~~~java
long customerId = resultSet.getLong("customer_id");
String customerName = resultSet.getString("customer_name");
~~~

Java property names like `fullName` do not have to match SQL column names like `full_name`. **The mapping code defines the correspondence between the two names.** Never assume plain JDBC automatically converts `snake_case` to `camelCase`.

When the result shape is unknown ahead of time, `ResultSetMetaData` provides column metadata:

~~~java
var metadata = resultSet.getMetaData();
for (int column = 1; column <= metadata.getColumnCount(); column++) {
    System.out.printf("%s : %s%n",
            metadata.getColumnLabel(column),
            metadata.getColumnTypeName(column));
}
~~~

Metadata is useful for generic table-reading tools; in business repositories, explicitly specifying selected columns and mapped types keeps code easier to control.

## 9. The Reverse Direction: Writing a Java Object to a SQL Row

Mapping does not happen only when reading. When inserting a new row, the application extracts values from `Customer` and binds them to an `INSERT` statement:

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class CustomerWriter {
    public static int insert(DataSource source, Customer customer)
            throws SQLException {
        String sql = """
                INSERT INTO customers
                    (id, full_name, credit_limit, registered_on, active)
                VALUES (?, ?, ?, ?, ?)
                """;

        try (Connection connection = source.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, customer.id());
            statement.setString(2, customer.fullName());

            if (customer.creditLimit() == null) {
                statement.setNull(3, Types.DECIMAL);
            } else {
                statement.setBigDecimal(3, customer.creditLimit());
            }

            if (customer.registeredOn() == null) {
                statement.setNull(4, Types.DATE);
            } else {
                statement.setDate(4, Date.valueOf(customer.registeredOn()));
            }
            statement.setBoolean(5, customer.active());

            return statement.executeUpdate(); // Typically 1 when INSERT succeeds.
        }
    }
}
~~~

`PreparedStatement.setXxx(...)` takes a **1-based parameter index**; `setNull(index, sqlType)` expresses SQL `NULL` with the appropriate SQL type. The `INSERT` runs on the database, so duplicate primary keys, string length limits, numeric precision, and foreign key checks can still cause the operation to fail with `SQLException`.

In production systems, `id` is often generated automatically by the database; in that case, `INSERT` usually omits `id`, and the application uses driver support to retrieve generated keys. The example above supplies `id` explicitly to focus on **object fields → SQL parameters → column values**.

Mutating a Java object after `INSERT` **does not automatically alter the SQL record**. To persist changes, the application must execute an explicit `UPDATE` (or use an ORM layer that manages state under its own rules).

## 10. With Multiple Tables: Data Relationships vs. Object Relationships

Mapping one `customers` row to one `Customer` is only the simple case. Suppose the application has an `orders` table:

~~~sql
CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total       DECIMAL(15, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

One customer can have many orders, while each order references one customer:

~~~mermaid
erDiagram
    customers ||--o{ orders : "has"
    customers {
        BIGINT id PK
        VARCHAR full_name
    }
    orders {
        BIGINT id PK
        BIGINT customer_id FK
        DECIMAL total
    }
~~~

On the Java side, the application can choose:

- `Order(long id, long customerId, BigDecimal total)` holding only the foreign key `customerId`.
- Or `Order` holding a reference to `Customer` if business logic requires it and the code explicitly loads/constructs the related object.
- Or `CustomerWithOrders` containing `Customer` and `List<Order>` to return a composite structure.

There is no rule forcing every foreign key to become an object reference, and **JDBC does not automatically load relationships**.

### One `JOIN` Does Not Necessarily Map to One Java Object

~~~sql
SELECT c.id AS customer_id,
       c.full_name,
       o.id AS order_id,
       o.total
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.id
WHERE c.id = ?
ORDER BY o.id
~~~

If customer 101 has two orders, the query may return:

| customer_id | full_name | order_id | total |
|---:|---|---:|---:|
| 101 | Nguyễn An | 501 | 120000.00 |
| 101 | Nguyễn An | 502 | 300000.00 |

Two **result rows** do not mean the database contains two customer 101 records. `JOIN` combines information and repeats customer columns for each matching order. To build a model of one `Customer` with two `Order` objects, Java code must **group by `customer_id`**, construct one customer object, and attach two orders. With `LEFT JOIN`, a customer with no orders still appears; the `orders` columns are then SQL `NULL`.

Therefore, distinguish three levels:

1. **Table row**: a record of a specific relation, such as `customers`.
2. **Query result row**: a set of columns returned by `SELECT`, potentially combined from multiple tables and repeating data for an entity.
3. **Java object**: a data structure chosen by the application to represent the result—holding one row, part of a row, or multiple related rows.

## 11. A Java Object Does Not Have to Equal a Full Table Row

Common mapping patterns:

| Case | SQL Result | Possible Java Representation |
|---|---|---|
| Find customer by `id` | 0 or 1 row | `Optional<Customer>` |
| List active customers | 0..N rows | `List<Customer>` |
| Fetch only ID and customer name | 0..N rows, fewer columns | `CustomerSummary` DTO/record |
| Count customers | 1 row, 1 column `COUNT(*)` | `long` |
| Sum order totals per customer | N rows `customer_id, SUM(total)` | `CustomerOrderTotal` |
| Join customer and orders | N rows with columns from both tables | Flat DTO or grouped nested model |

Example **projection** containing only two columns:

~~~java
public record CustomerSummary(long id, String fullName) {}
~~~

~~~sql
SELECT id, full_name
FROM customers
ORDER BY id
~~~

The application does not need to read `credit_limit`, `registered_on`, or `active` just to display a list of names. Selecting only needed columns in SQL reduces data transfer and avoids exposing unnecessary fields.

Results from SQL aggregations such as `COUNT` and `SUM` are also rows/columns, representing **computed results** rather than physical rows in a base table.

## 12. Avoiding Common Mistakes in JDBC Mapping Code

### 12.1. Returning `ResultSet` After Closing the Connection

This code **has a broken resource lifecycle**:

~~~java
// Error illustration only: do not use this design.
ResultSet findCustomers(DataSource source) throws SQLException {
    try (Connection connection = source.getConnection();
         PreparedStatement statement =
                 connection.prepareStatement("SELECT * FROM customers")) {
        return statement.executeQuery();
    } // Statement and Connection are already closed before the caller uses ResultSet.
}
~~~

Consume `ResultSet` inside the connection scope, construct Java objects, and return `List<Customer>` or an appropriate DTO. If you genuinely need to stream large datasets, design a callback/consumer API with explicitly managed resource lifetimes.

### 12.2. Reading `NULL` into a Primitive and Mistaking `0` for Real Data

For nullable columns, use object getters or `wasNull()`. Do not silently turn missing data into a default value when business logic must distinguish "unspecified" from "zero".

### 12.3. Using Wrong Column Names or Relying on `SELECT *`

`SELECT *` couples the application to schema changes and transfers unnecessary data. Prefer explicit column lists, clear aliases in `JOIN`s, and mapping code matching column labels.

### 12.4. Treating `List<Customer>` as Always Synchronized with the Table

Objects in a collection are **snapshots of the values read**. Modifying rows in the database does not update the collection; modifying object fields does not emit SQL. When fresh data is needed, re-query or use a caching/ORM strategy with explicit refresh rules.

### 12.5. Concatenating SQL from User Input

Query parameters should be bound with `PreparedStatement`. Incorrect example:

~~~java
String sql = "SELECT id FROM customers WHERE full_name = '" +
             userInput + "'";
~~~

Replace with:

~~~java
String sql = "SELECT id FROM customers WHERE full_name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, userInput);
    // Execute and process ResultSet within the same resource scope.
}
~~~

Passing parameters separately from SQL syntax reduces SQL injection risk and keeps code easier to reason about.

## 13. Mental Model Summary

~~~mermaid
flowchart TD
    DB[("Database: tables, rows, columns")] -->|"SQL SELECT"| RS["JDBC ResultSet: result rows"]
    RS -->|"Getters + mapping"| OBJ["Customer / DTO / record"]
    OBJ -->|"Collect"| LIST["List / Map / business structure"]
    OBJ -->|"Extract fields and bind params"| PS["PreparedStatement"]
    PS -->|"INSERT / UPDATE / DELETE"| DB
~~~

In the **Foundation** section of JDBC, remember:

- A **table** defines relational structure; **columns** have SQL types and constraints; **rows** hold value tuples.
- A **Java object** can represent one row, part of a row, an aggregate result, or multiple related rows—depending on your mapping design.
- `ResultSet` is a vehicle for reading **SQL result rows**, not a business object or Java collection.
- Reading columns requires attention to data types, `NULL`, aliases, column indices, and connection lifecycles.
- When writing data, Java fields become SQL parameters; the database remains responsible for enforcing constraints and transactions.
- **Plain JDBC does not perform ORM automatically.** Application code chooses and controls how relational data maps to Java objects.

### Self-Check Questions

1. The `customers` table has 500 rows. How many result rows does `SELECT COUNT(*)` produce, and which Java type should it map to?
2. Why do two `JOIN` rows with `customer_id = 101` not necessarily mean two customers?
3. What happens if you call `getLong("manager_id")` when `manager_id` is SQL `NULL`?
4. Why does mutating `customer.fullName` in memory not automatically run `UPDATE customers`?
5. Why should a repository finish reading `ResultSet` and return `List<Customer>` instead of returning `ResultSet` after closing `Connection`?

### References

- [Java SE 21 API — `java.sql`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/package-summary.html)
- [Java SE 21 API — `ResultSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSet.html)
- [Java SE 21 API — `PreparedStatement`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html)
- [Java SE 21 API — `ResultSetMetaData`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSetMetaData.html)
