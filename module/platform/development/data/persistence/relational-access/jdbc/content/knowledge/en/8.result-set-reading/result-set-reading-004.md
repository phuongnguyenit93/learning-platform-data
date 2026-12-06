# Using Aliases to Avoid Duplicate Column Names When Joining Tables in JDBC

## 1. The Problem When Querying Multiple Tables

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases. After executing a `SELECT` statement, applications typically use `java.sql.ResultSet` to read each row with `getLong(...)`, `getString(...)`, `getBigDecimal(...)`, and corresponding methods.

For single-table queries, column names such as `id`, `name`, or `status` are usually clear enough. However, when joining tables with `JOIN`, multiple tables may share **columns with the same name**. For example, both `customers` and `orders` have `id`, `created_at`, and `status` columns. When both `id` columns appear in the same result, which column does `rs.getLong("id")` point to?

JDBC allows reading by **column index** or **column label**. Under the `ResultSet` contract, if multiple columns share the same label/name used for a getter, **the first matching column** is returned. Therefore, calling `getLong("id")` on a result with two `id` columns may not throw an error yet still read the wrong ID.

The readable, maintainable solution is to **assign SQL column aliases with `AS`**, ensuring every used column has a distinct output name, and then call the JDBC getter with that exact alias name.

Lesson objectives in the **ResultSet Reading** chapter:

- Distinguish between **table name**, **table alias**, **original column name**, and **column label in the result**.
- Explain why `SELECT *` and `JOIN` easily create duplicate column labels.
- Safely map multi-table results to a Java DTO/record using clear aliases.
- Use `ResultSetMetaData` to inspect the list of column labels when needed.
- Understand the limitations of aliases: they prevent column mix-ups, but do not automatically handle one-to-many relationships, `NULL`, or object graphs.

## 2. Example: `customers` and `orders` Both Have `id`

Suppose the database has two tables:

~~~sql
CREATE TABLE customers (
    id         BIGINT PRIMARY KEY,
    full_name  VARCHAR(150) NOT NULL,
    status     VARCHAR(20) NOT NULL
);

CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total       DECIMAL(15, 2) NOT NULL,
    status      VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

Sample data:

**`customers` table**

| id | full_name | status |
|---:|---|---|
| 101 | Nguyễn An | ACTIVE |
| 102 | Trần Bình | ACTIVE |

**`orders` table**

| id | customer_id | total | status |
|---:|---:|---:|---|
| 501 | 101 | 250000.00 | PAID |
| 502 | 101 | 130000.00 | PENDING |
| 503 | 102 | 400000.00 | PAID |

The foreign key `orders.customer_id` references `customers.id`. The field `customers.id` is the customer ID, whereas `orders.id` is the order ID. These two columns **share the name `id` but have completely different meanings**.

If you run:

~~~sql
SELECT c.id, c.full_name, c.status,
       o.id, o.total, o.status
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
ORDER BY c.id, o.id;
~~~

The returned column list can be viewed as:

| Column position in `ResultSet` | Source column | Default column label |
|---:|---|---|
| 1 | `c.id` | `id` |
| 2 | `c.full_name` | `full_name` |
| 3 | `c.status` | `status` |
| 4 | `o.id` | `id` |
| 5 | `o.total` | `total` |
| 6 | `o.status` | `status` |

The condition `ON o.customer_id = c.id` determines **how rows are joined**, but it does not rename columns in the output. The prefixes `c.` and `o.` help SQL identify the source column; they **do not automatically become part of the column label** passed to JDBC getters.

### Risks of Duplicate Labels

~~~java
long customerId = rs.getLong("id");
long orderId    = rs.getLong("id"); // Also selects the first matching "id" column!
String status   = rs.getString("status"); // Unclear which status is intended.
~~~

In the example above, `customerId` and `orderId` may both read the value **101** in the first row, even though the actual order ID is **501**. This is a dangerous class of bug because the program may run without errors while producing business-incorrect data.

## 3. Table Aliases and Column Aliases Have Different Roles

Both kinds of aliases often appear together:

~~~sql
SELECT
    c.id   AS customer_id,
    o.id   AS order_id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id;
~~~

- **`customers AS c`** and **`orders AS o`** define **table** aliases. Inside SQL, we use `c.id` and `o.id` to refer to the exact source column.
- **`c.id AS customer_id`** defines a **result column** alias. When reading the `ResultSet`, we use `getLong("customer_id")` to access the column exposed under that label.

~~~mermaid
flowchart LR
    subgraph T["Source tables in SQL"]
      C["customers AS c<br/>c.id"]
      O["orders AS o<br/>o.id"]
    end
    C -->|"AS customer_id"| R["ResultSet:<br/>customer_id, order_id"]
    O -->|"AS order_id"| R
    R --> J["Java mapping:<br/>getLong(\"customer_id\")<br/>getLong(\"order_id\")"]
~~~

You should distinguish:

| Syntax | Which layer? | Where is it used? |
|---|---|---|
| `c` in `customers AS c` | SQL table alias | `SELECT c.id`, `JOIN`, `WHERE`, `ORDER BY` |
| `c.id` | Qualified source column reference | SQL expressions |
| `customer_id` in `c.id AS customer_id` | Result column label | SQL per DB rules; `ResultSet.getLong("customer_id")` |
| `customerId` in Java DTO | Java property name | Constructor/getter/record component, not automatically bound to SQL |

Setting an alias **does not change the schema**: after running `SELECT c.id AS customer_id`, the column name stored in the table is still `id`. An alias exists only within the scope of the query and its result.

## 4. Rewriting the Query with Unique Labels

A clearer version:

~~~sql
SELECT c.id        AS customer_id,
       c.full_name AS customer_name,
       c.status    AS customer_status,
       o.id        AS order_id,
       o.total     AS order_total,
       o.status    AS order_status
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
ORDER BY c.id, o.id;
~~~

Output labels:

| Column label in result | Illustrative value in row 1 | Corresponding JDBC getter |
|---|---|---|
| `customer_id` | 101 | `getLong("customer_id")` |
| `customer_name` | Nguyễn An | `getString("customer_name")` |
| `customer_status` | ACTIVE | `getString("customer_status")` |
| `order_id` | 501 | `getLong("order_id")` |
| `order_total` | 250000.00 | `getBigDecimal("order_total")` |
| `order_status` | PAID | `getString("order_status")` |

Choosing aliases by **business role** saves readers of the Java code from having to remember that the first column is the customer ID and the fourth column is the order ID.

A handy convention is `<role>_<attribute_name>`: `customer_id`, `order_id`, `customer_status`, `order_status`. When a query joins the same table multiple times, choose names based on role such as `buyer_id` and `seller_id` rather than only the physical table name.

Aliasing **every** column in every query is not mandatory. However, when a query involves multiple tables, computed expressions, or potential label collisions, assigning aliases **to all mapped columns** establishes a stable, verifiable result contract.

## 5. Complete JDBC Example: Mapping Two Tables to a DTO

Suppose the application needs to list orders together with customer details. Use a Java 17+ `record` to represent **one joined result row**:

~~~java
import java.math.BigDecimal;

public record OrderWithCustomer(
        long orderId,
        BigDecimal orderTotal,
        String orderStatus,
        long customerId,
        String customerName,
        String customerStatus
) {}
~~~

The repository executes the SQL and maps by **column label**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderWithCustomer> findByCustomer(long customerId)
            throws SQLException {
        String sql = """
                SELECT o.id        AS order_id,
                       o.total     AS order_total,
                       o.status    AS order_status,
                       c.id        AS customer_id,
                       c.full_name AS customer_name,
                       c.status    AS customer_status
                FROM orders AS o
                JOIN customers AS c ON c.id = o.customer_id
                WHERE c.id = ?
                ORDER BY o.id
                """;

        List<OrderWithCustomer> rows = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    rows.add(new OrderWithCustomer(
                            rs.getLong("order_id"),
                            rs.getBigDecimal("order_total"),
                            rs.getString("order_status"),
                            rs.getLong("customer_id"),
                            rs.getString("customer_name"),
                            rs.getString("customer_status")
                    ));
                }
            }
        }
        return rows;
    }
}
~~~

Assuming the tables and data from section 2 and a `DataSource` configured with a valid JDBC driver: for `customerId = 101`, the list may contain two `OrderWithCustomer` items: one for order 501 and one for order 502. Customer data is repeated across the two **JOIN result rows** because the customer has two orders.

### Why Is This Mapping Safer?

1. The SQL uses table aliases `o` and `c` to clearly identify the source of each column.
2. Each selected column is given a **unique label** such as `order_id` and `customer_id`.
3. Getters like `rs.getLong("order_id")` or `rs.getString("customer_status")` express intent directly.
4. The `customerId` input is bound via `PreparedStatement`, avoiding string concatenation.
5. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` with proper lifecycles; the DTO remains usable after the connection closes.

**Note on types:** the example declares `id` as `BIGINT PRIMARY KEY`, so it uses `long`. `total` is `DECIMAL`, so it is read with `BigDecimal` to avoid `double` precision errors when representing money. If the schema allows `NULL`, it must be mapped to an appropriate nullable Java type.

## 6. Does Reading by Index Avoid Duplicate Names?

JDBC also allows reading by **column position**, starting from **1**:

~~~java
long customerId = rs.getLong(1); // First SELECT column.
long orderId    = rs.getLong(4); // Fourth SELECT column in the initial query.
~~~

This is valid for a `ResultSet` with a well-defined column order. However, if a developer adds a column at the beginning of the `SELECT` list or reorders columns, position-based code may silently read the wrong field.

Comparison:

| Read approach | Strengths | Risks |
|---|---|---|
| `rs.getLong(4)` | Does not need a name; sometimes concise for specialized queries | Depends on column order in `SELECT` |
| `rs.getLong("order_id")` | Expresses the role of the value; easy to verify when columns are reordered | Depends on alias contract; must ensure unique labels |
| `rs.getLong("id")` when joining two tables with `id` | Easy to write | First matching column may not be the intended one |
| `rs.getLong("o.id")` | Looks like SQL column qualification | Does not work by default just because SQL used `o.id`; labels do not automatically include table prefixes |

For multi-table queries maintained long-term, reading by meaningful alias is usually the better choice. If you choose positional reading to optimize a specialized path, keep the column list stable and strictly verify that order.

## 7. The `column label` and `column name` Mechanism in JDBC

Two easily confused concepts:

- **Source column name (column name)** is the name of the column defined by the database, such as `id`.
- **Column label (column label)** is the display name for the result column, typically set by `AS`; if no alias is specified, it defaults to the column name according to JDBC metadata.

Example:

~~~sql
SELECT c.id AS customer_id,
       o.id AS order_id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id;
~~~

Related APIs:

~~~java
ResultSetMetaData meta = rs.getMetaData();
String label1 = meta.getColumnLabel(1); // "customer_id".
String label2 = meta.getColumnLabel(2); // "order_id".

long customerId = rs.getLong("customer_id");
long orderId = rs.getLong("order_id");
~~~

`ResultSet.getXXX(String)` uses the **column label** per the API contract; `ResultSetMetaData.getColumnLabel(int)` returns the suggested label, normally the SQL alias. `ResultSetMetaData.getColumnName(int)` provides the column name per metadata and **should not be used in place of `getColumnLabel`** when code relies on aliases.

For SQL expressions such as `COUNT(*)`, `SUM(total)`, `CASE ... END`, or string concatenation, a source column name may not exist in the sense of a physical column. Aliases are even more important in those cases:

~~~sql
SELECT o.customer_id AS customer_id,
       COUNT(*) AS order_count,
       SUM(o.total) AS total_spent
FROM orders AS o
GROUP BY o.customer_id;
~~~

~~~java
long customerId = rs.getLong("customer_id");
long orderCount = rs.getLong("order_count");
java.math.BigDecimal totalSpent = rs.getBigDecimal("total_spent");
~~~

Without `AS order_count`, a driver may provide a label like `count` or `count(*)` depending on the DBMS/driver. Java code relying on such auto-generated names is brittle when switching databases.

## 8. `SELECT *` Increases the Risk of Duplicate Labels and Broken Contracts

Example:

~~~sql
SELECT *
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id;
~~~

The result includes all columns from both tables, in which `id` and `status` may appear twice. Even `SELECT c.*, o.*` does not solve the duplicate-label problem, because the column list is expanded **without automatically assigning table-specific aliases**.

Risks of `SELECT *`:

1. Adding columns to the schema can change the **order and count of result columns**.
2. Multiple columns sharing the same name cause ambiguous lookups.
3. The query may load extra large or sensitive data that the feature does not need.
4. DTO mapping code depends on an implicit query structure rather than an explicit contract.

Replace it with an explicit column list:

~~~sql
SELECT c.id        AS customer_id,
       c.full_name AS customer_name,
       o.id        AS order_id,
       o.total     AS order_total
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id;
~~~

**Principle:** list columns according to the use case's needs and assign clear labels to each returned value. Aliases only solve **column identification in the result**; reducing queried data also comes from selecting only needed columns, `WHERE` filters, pagination, and row limits where appropriate.

## 9. Joining the Same Table Multiple Times: Alias by Role

Suppose the `transfers` table has two foreign keys `sender_id` and `receiver_id` both referencing the `accounts` table. When using two JOINs to `accounts`, you need two table aliases and two sets of column labels:

~~~sql
SELECT t.id          AS transfer_id,
       sender.id     AS sender_id,
       sender.name   AS sender_name,
       receiver.id   AS receiver_id,
       receiver.name AS receiver_name,
       t.amount      AS transfer_amount
FROM transfers AS t
JOIN accounts AS sender ON sender.id = t.sender_id
JOIN accounts AS receiver ON receiver.id = t.receiver_id
WHERE t.id = ?;
~~~

Even though both `sender.name` and `receiver.name` come from **the same physical column `accounts.name`**, the result has two distinct labels: `sender_name` and `receiver_name`.

Reading code:

~~~java
String senderName = rs.getString("sender_name");
String receiverName = rs.getString("receiver_name");
~~~

Names like `sender`/`receiver` come from **business roles**, which are much clearer than generic names like `a1_name` and `a2_name`.

### One-to-Many JOINs Produce Multiple Rows; Aliases Do Not Group Them Automatically

For customer 101 with two orders, the JOIN result has two rows containing `customer_id = 101`, even though there is only **one customer** in the `customers` table.

If you want a Java object structured like:

~~~text
Customer
  id = 101
  name = "Nguyễn An"
  orders = [
    Order(id = 501, ...),
    Order(id = 502, ...)
  ]
~~~

then your code must **group by `customer_id`**, creating one customer object per ID and appending orders by `order_id`. Aliases make clear which column serves as the grouping key; they **do not automatically turn multiple JOIN rows into an object graph** in plain JDBC.

## 10. `LEFT JOIN`, `NULL`, and Primitive Getters

With `LEFT JOIN`, a customer who has no orders can still be returned:

~~~sql
SELECT c.id        AS customer_id,
       c.full_name AS customer_name,
       o.id        AS order_id,
       o.total     AS order_total
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.id
WHERE c.id = ?;
~~~

When the customer exists but has no matching record in `orders`, columns from `o` receive SQL `NULL`. If you write:

~~~java
long orderId = rs.getLong("order_id");
~~~

then SQL `NULL` is mapped by the primitive getter to **0**. To distinguish **no order** from **an order with ID 0**, you must call `wasNull()` immediately after the getter:

~~~java
long rawOrderId = rs.getLong("order_id");
Long orderId = rs.wasNull() ? null : rawOrderId;
java.math.BigDecimal orderTotal = rs.getBigDecimal("order_total");
~~~

`getBigDecimal` returns `null` when the SQL value is `NULL`, whereas `getLong` requires a `wasNull` check when the column can be missing. Assigning the right alias is necessary to read the **right column**, while handling `NULL` is a separate requirement to interpret the **right value**.

When filtering in a `LEFT JOIN`, watch where the condition is placed:

~~~sql
-- Keep customers who have no paid orders:
LEFT JOIN orders AS o
  ON o.customer_id = c.id AND o.status = 'PAID'
~~~

If `o.status = 'PAID'` is moved down to `WHERE`, rows without orders where `o.status IS NULL` are typically filtered out and the semantics become close to `INNER JOIN`. That is a matter of **JOIN semantics**, which aliases cannot fix on their own.

## 11. Checking Column Labels with `ResultSetMetaData`

If an application reads queries written by multiple teams or needs QA verification of output data contracts, you can inspect the labels of columns in a `ResultSet`:

~~~java
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

public final class ColumnLabelValidator {
    public static void requireUniqueLabels(ResultSet rs)
            throws SQLException {
        ResultSetMetaData meta = rs.getMetaData();
        Set<String> seen = new HashSet<>();

        for (int column = 1; column <= meta.getColumnCount(); column++) {
            String label = meta.getColumnLabel(column);
            if (label == null || label.isBlank()) {
                throw new SQLException("Blank column label at position " + column);
            }
            String normalized = label.toLowerCase(Locale.ROOT);
            if (!seen.add(normalized)) {
                throw new SQLException("Duplicate column label: " + label);
            }
        }
    }
}
~~~

This example demonstrates checking for duplicate labels **case-insensitively**, matching how JDBC getters look up column labels case-insensitively. For DBMSs with special identifier/Unicode rules, review alias conventions and driver behavior. Validation should be used as a contract-verification step, not necessarily repeated on every row read in production.

To diagnose query structure, you can print **column label metadata** in development:

~~~java
ResultSetMetaData meta = rs.getMetaData();
for (int i = 1; i <= meta.getColumnCount(); i++) {
    System.out.printf("%d: label=%s, type=%s%n",
            i,
            meta.getColumnLabel(i),
            meta.getColumnTypeName(i));
}
~~~

Do not log sensitive data from column values. Metadata helps detect when `id` appears twice, though defining aliases directly in SQL remains the clearest approach.

## 12. Common Mistakes When Using Aliases

### 12.1. Assigning Table Aliases Only, Omitting Column Aliases

~~~sql
-- Still produces two columns both labeled "id".
SELECT c.id, o.id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id;
~~~

**Fix:** `SELECT c.id AS customer_id, o.id AS order_id ...`.

### 12.2. Calling Getters with `c.id` Instead of the Output Label

~~~java
// There is no reason for the label to automatically be "c.id".
long customerId = rs.getLong("c.id");
~~~

**Fix:** if SQL has `c.id AS customer_id`, read with `rs.getLong("customer_id")`. Some drivers may accept additional name forms in special cases, but portable code must rely on the declared column label.

### 12.3. Duplicate Aliases from Copy/Paste

~~~sql
SELECT c.id AS entity_id,
       o.id AS entity_id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id;
~~~

Still duplicates the label `entity_id`. Having the `AS` keyword **is not enough**; you must ensure alias names are **unique** in the result set, or at least across the columns the application needs to distinguish.

### 12.4. Getter Uses the Original Column Name After Adding an Alias

~~~sql
SELECT o.id AS order_id FROM orders AS o;
~~~

~~~java
long id = rs.getLong("id"); // Does not match the "order_id" label contract.
~~~

**Fix:** use `rs.getLong("order_id")`. Mapping code and SQL must be updated together when aliases change.

### 12.5. Using `SELECT *` to Save Time

`SELECT *` makes the result column contract depend on the schema and joined tables. List the required columns explicitly, especially in JOIN queries used in repositories.

### 12.6. Overusing Long Aliases or Special Characters

For example, `AS "Customer Full Name"` may be valid in some databases, but forces the application to deal with spaces, accented characters, and identifier quoting rules. Quoting syntax and case folding vary across databases.

For JDBC APIs serving Java, concise aliases like `customer_name`, `order_total`, and `last_updated_at` are usually more portable across DBMSs and easier to maintain. When dynamic aliases based on user input are needed, never interpolate input directly into SQL: `?` placeholders only bind **values**, not column names or aliases. Use a controlled allowlist of valid names if dynamic identifiers are required.

### 12.7. Using Column Labels to Infer Row Identity

An alias `customer_id` only gives a **name** to a value in the result. It does not collapse a JOIN result into one row per customer, nor does it enforce primary key constraints. To group data, rely on actual keys and business rules.

## 13. Alias Conventions When Designing Repositories

A short checklist helps reduce errors:

1. **Identify the output data:** which fields does the API DTO need, and from which tables?
2. **Set table aliases** by SQL role: `c`, `o`, `sender`, `receiver`; use table prefixes when referencing columns in `SELECT`, `JOIN`, `WHERE`, and `ORDER BY`.
3. **List columns explicitly**, avoiding `SELECT *` with JOINs. Select only the columns needed.
4. **Assign unique aliases** for output columns: `customer_id`, `order_id`, `customer_status`, `order_status`.
5. **Map by label:** use `getLong("order_id")` instead of relying on column order or ambiguous original names.
6. **Check for `NULL`** on optional columns, especially on the right side of a `LEFT JOIN`.
7. **Verify row counts and relationships:** one-to-many JOINs can repeat parent data; group objects when needed.
8. **Verify metadata/contracts** when queries are complex or results change: `getColumnLabel` helps spot duplicate labels.

### Alias Naming Guide

| Situation | Confusing labels | Recommended labels |
|---|---|---|
| Both customer and order have `id` | `id`, `id` | `customer_id`, `order_id` |
| Two tables both have `status` | `status`, `status` | `customer_status`, `order_status` |
| Two JOINs to `accounts` | `name`, `name` | `sender_name`, `receiver_name` |
| Query with `COUNT(*)` | Driver/database-generated label | `order_count` |
| Query with `SUM(o.total)` | `sum` or expression label | `total_spent` |
| `CASE WHEN ... END` | Long/unpredictable expression label | `payment_state` |

**Additional distinction:** in `WHERE` or `JOIN ON`, continue using source column references like `o.status` to avoid ambiguity. Whether **SELECT aliases** are permitted in `ORDER BY`, `GROUP BY`, `HAVING`, or `WHERE` varies across DBMSs; do not rely on a single rule across all databases. For portable code, write expressions using syntax supported by the database in use.

## 14. Self-Check Questions

1. What default labels do the two columns in `SELECT c.id, o.id` produce? Which column does `rs.getLong("id")` pick according to the JDBC contract?
2. What problem does `customers AS c` solve in SQL? Why does it not automatically solve duplicate `id` columns in `ResultSet`?
3. If SQL has `o.id AS order_id`, should Java code use `getLong("order_id")` or `getLong("o.id")`?
4. Why can `rs.getLong(4)` work today yet break after adding a column at the start of the `SELECT` list?
5. With `LEFT JOIN orders`, why must you call `wasNull()` immediately after `getLong("order_id")` when there are no orders?
6. Do aliases cause JDBC to automatically create a `Customer` containing a `List<Order>` from one-to-many JOIN rows?
7. How does `ResultSetMetaData.getColumnLabel(i)` differ in purpose from `getColumnName(i)`?
8. Does `SELECT c.id AS entity_id, o.id AS entity_id` fix the duplicate-name problem? Why or why not?

**Key takeaway:** JOINs can cause **multiple source columns with the same name** to appear in a single `ResultSet`. Use **table** aliases to qualify columns in SQL and **column** aliases to give **unique output labels**. JDBC code reads using those labels, such as `rs.getLong("customer_id")` and `rs.getLong("order_id")`. Aliases protect mapping clarity; complete correctness also requires handling `NULL`, JOIN row multiplicity, resource lifecycles, and data types.

### Official References

- [Java SE 21 — `java.sql.ResultSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSet.html)
- [Java SE 21 — `java.sql.ResultSetMetaData`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSetMetaData.html)
- [Java SE 21 — `java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html)
- [PostgreSQL — SELECT and column aliases](https://www.postgresql.org/docs/current/sql-select.html)
- [MySQL 8.4 — Column aliases](https://dev.mysql.com/doc/refman/8.4/en/problems-with-alias.html)
