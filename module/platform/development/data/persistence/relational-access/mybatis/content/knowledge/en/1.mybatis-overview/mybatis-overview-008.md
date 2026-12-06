# Prerequisite Knowledge in Java, SQL, and Transactions

## Lesson Objectives

MyBatis helps Java applications execute SQL actively written by developers, pass parameters into statements, and map query results back to Java objects. Therefore, learning MyBatis goes smoothest when you already understand what happens on both sides: the Java program and the relational database.

In the **Overview** chapter of the **MYBATIS** module, this lesson helps you assess the baseline knowledge needed before learning Mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration. You do not yet need to know how to implement all of those components; what matters is understanding the problems they will solve.

After this lesson, you will be able to:

- Read a Java class used to hold query results and explain the data types of its properties.
- Write, read, and verify SQL CRUD, JOIN, aggregation, and conditional queries.
- Explain transaction boundaries, `commit`, `rollback`, and concurrent update anomalies.
- Distinguish the responsibilities of SQL, data mapping, and transaction management.
- Identify which foundational areas you need to reinforce before starting MyBatis hands-on exercises.

## 1. Prerequisite Knowledge Map

You do not need to become a Java expert or database administrator before learning MyBatis. However, you should be able to write a small Java program, understand a relational table, and trace execution flow from a Java method to a SQL statement.

| Knowledge area | Minimum level before learning | Role when learning MyBatis |
| --- | --- | --- |
| Core Java | Classes, objects, methods, interfaces, packages | Reading data models and declaring Mappers |
| Data types and collections | Primitives, wrappers, `null`, generics, `List`, `Map` | Passing parameters and receiving multi-row results |
| Exceptions and resources | `try`, `catch`, `finally`, try-with-resources | Understanding data access errors and session lifecycles |
| Relational SQL | Keys, constraints, CRUD, JOIN, GROUP BY | Writing accurate statements for MyBatis to execute |
| Basic JDBC | Connection, prepared statement, result set | Understanding the data access layer beneath MyBatis |
| Transactions | Atomicity, commit, rollback, auto-commit | Protecting consistency across multiple statements |
| Concurrency | Understanding reading and modifying the same data | Recognizing lost updates, isolation, and locking |
| Tooling | Running Java, connecting to DB, viewing logs, running SQL | Independently verifying Java, SQL, and configuration issues |

Advanced topics such as multi-level cache design, tuning large batches, or implementing custom `TypeHandler`s can be learned later. You do not need to delay starting simply because you do not know those topics yet.

## 2. Java: Reading Data and Method Contracts

### 2.1. Classes, Objects, and Properties

Suppose a product management application needs to read the following table:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL,
    description VARCHAR(1000)
);
```

A Java class used to receive data can be written in JavaBean style:

```java
import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal price;
    private Integer stock;
    private String description;

    public Product() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public Integer getStock() {
        return stock;
    }

    public void setStock(Integer stock) {
        this.stock = stock;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }
}
```

You need to understand that SQL column names and Java property names belong to two different naming models. For instance, `unit_price` and `unitPrice` do not automatically match. Later, MyBatis will need an appropriate mapping mechanism such as aliases, settings, or `resultMap`.

The example uses a no-arg constructor and getters/setters to make data observation straightforward. This is not a requirement that every MyBatis object must have setters: models using constructors can also be mapped when declared appropriately.

### 2.2. Interfaces and Method Contracts

A Mapper typically appears as an interface. Before learning how MyBatis generates an implementation object, you should be able to read an ordinary Java contract:

```java
import java.util.List;

public interface ProductRepository {
    Product findById(Long id);

    List<Product> findByName(String keyword);

    int updateStock(Long id, int stock);
}
```

The snippet above illustrates a Java interface only, not a complete Mapper configuration. Naming and binding multiple parameters to SQL will be studied separately.

Questions you should be able to answer:

- What type does `findById` accept, and what type does it return?
- If not found, how does the application contract represent that?
- How does `List<Product>` differ from a single `Product`?
- How can an update method's `int` return value serve as the affected row count?

Do not assume every method returning `int` means a status success code. In data access, the affected row count is often a critical signal for detecting a nonexistent record or an update condition that no longer holds.

### 2.3. Primitives, Wrappers, and `null`

Java distinguishes `long` from `Long`, and `int` from `Integer`. Primitives cannot represent `null`; wrappers can.

This is especially important when reading nullable columns or columns from the unmatched side of a `LEFT JOIN`. If a query returns SQL `NULL`, you must decide how the Java object stores that state rather than silently turning it into `0`.

```java
Integer stock = null;
// int quantity = stock; // Unboxing null causes a NullPointerException.
```

You should also distinguish:

- Zero result rows.
- One row where a column has value `NULL`.
- One row with quantity equal to `0`.
- An empty string `""` in a Java object.

These are distinct states from a business perspective. Some DBMSs also have specific rules for empty strings, so check the behavior of the database you are using.

### 2.4. Decimals, Date/Time, and Collections

For money or decimals requiring exactness, understand `BigDecimal` before mapping `DECIMAL` columns:

```java
BigDecimal unitPrice = new BigDecimal("129000.00");
BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(3));
```

Constructing `BigDecimal` from a string in the example avoids introducing `double` binary representation error into the initial value. You also need to know the business's scale and rounding policy; MyBatis does not pick currency calculation rules for the application.

For date/time, at minimum understand the meaning of `LocalDate`, `LocalDateTime`, and `Instant`. `LocalDateTime` carries no time zone; changing only the Java type is not enough to guarantee a timestamp is interpreted consistently between the application and DB. SQL types, drivers, and storage conventions all play a role.

For collections, you should know how to:

- Iterate and process a `List<Product>`.
- Distinguish an empty list from a `null` list.
- Use `Map` with clear key names when needed.
- Understand generics so you do not cast recklessly when receiving results.

### 2.5. Exceptions and Closing Resources

You need to be able to read `try`, `catch`, `throw`, and try-with-resources. In Java, a resource implementing `AutoCloseable` can be closed automatically when the try-with-resources block exits.

Closing resources and completing a transaction are two responsibilities to keep separate. A `close()` call does not mean a `commit()` request; cleanup behavior depends on the resource and how transactions are managed.

When an error occurs, read the root cause in the exception chain. SQL syntax errors, unique key violations, failing to acquire a connection, and data type mapping errors require different handling. Do not catch all exceptions and return an empty list, because doing so discards the information needed for diagnosis.

## 3. SQL: Controlling Statements Before Putting Them Into a Mapper

### 3.1. Tables, Keys, and Constraints

You should understand the roles of primary keys, foreign keys, `NOT NULL`, and `UNIQUE`. These constraints protect data at the DB even when multiple applications write data concurrently.

Consider a minimal ordering model:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE TABLE order_item (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES sales_order(id),
    FOREIGN KEY (product_id) REFERENCES product(id)
);
```

The illustrative statements use pre-assigned IDs to avoid depending on DBMS-specific key generation syntax. This schema does not capture every business constraint either; for example, a positive-quantity condition still needs appropriate enforcement.

You should be able to explain why an `order_item` referencing a nonexistent product will be rejected, as well as why updating a Java object does not automatically alter table data without a write statement.

### 3.2. CRUD and Affected Conditions

Before using MyBatis, be able to write the four basic operations yourself:

```sql
INSERT INTO product (id, name, price, stock, description)
VALUES (101, 'Keyboard', 500000.00, 20, NULL);

SELECT id, name, price, stock, description
FROM product
WHERE id = 101;

UPDATE product
SET stock = stock - 2
WHERE id = 101 AND stock >= 2;

DELETE FROM product
WHERE id = 101;
```

These are standalone illustrative statements; do not run the delete command if the product is already referenced by an order. When practicing, use a test database that can be reset.

For every `UPDATE` or `DELETE`, read the `WHERE` condition first. A missing condition can affect the entire table. A wrong condition is also dangerous even when the SQL is valid and throws no exception.

In the stock-deduction statement, an updated row count of `0` may mean the product does not exist or stock is insufficient. The application must interpret the result per the business contract rather than assuming no exception means the order succeeded.

### 3.3. JOINs and Returned Row Counts

You must distinguish `INNER JOIN` from `LEFT JOIN` and predict row counts before mapping to Java.

```sql
SELECT
    o.id AS order_id,
    c.name AS customer_name,
    i.product_id,
    i.quantity
FROM sales_order o
JOIN customer c ON c.id = o.customer_id
JOIN order_item i ON i.order_id = o.id
WHERE o.id = 1001
ORDER BY i.product_id;
```

An order with three line items normally produces three result rows. The repetition of `order_id` here does not prove the query is wrong. That is a consequence of a one-to-many relationship; collapsing them into one order object containing a list of line items belongs to the mapping step.

Conversely, if a JOIN misses a condition or joins two independent one-to-many child sets, row counts can multiply unexpectedly. MyBatis cannot fix that logic error on its own.

When using `LEFT JOIN`, you need to know that placing a condition on the right-hand table inside `WHERE` can filter out unmatched rows. For example, `WHERE i.quantity > 0` excludes rows where `i.quantity` is `NULL`, unlike keeping the condition inside `ON` when you want to preserve left-hand rows.

### 3.4. NULL, Filtering, and Aggregation

SQL uses three-valued logic: true, false, and unknown. To check for an empty column, use `IS NULL` or `IS NOT NULL`:

```sql
SELECT id, name
FROM product
WHERE description IS NULL;
```

`description = NULL` is not how to test for SQL `NULL`. Similarly, `description <> 'x'` does not automatically select rows where `description IS NULL`.

You should be able to read aggregation queries:

```sql
SELECT customer_id, COUNT(*) AS order_count,
       SUM(total_amount) AS total_spent
FROM sales_order
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2;
```

`WHERE` filters rows before grouping; `HAVING` filters groups after aggregation. `COUNT(*)` counts rows, whereas `COUNT(column)` counts non-`NULL` values in that column. Grasping this difference avoids getting a Java result with the right type yet the wrong meaning.

### 3.5. Ordering, Pagination, and Indexes

A query without `ORDER BY` makes no guarantee about return order. For stable pagination, deterministic ordering is needed, often requiring a unique tie-breaker column when sort values are equal.

```sql
SELECT id, name, price
FROM product
ORDER BY price ASC, id ASC;
```

Row-limiting syntax depends on the DB. Before placing pagination into a Mapper, test the SQL directly against the DBMS in use.

At a foundational level, you only need to understand that indexes can assist lookups, JOINs, or sorting under suitable conditions, while adding write overhead and taking up storage. Not every query with a `WHERE` clause automatically uses an index effectively. Knowing how to view an execution plan and read estimated row counts will help when you learn query optimization later.

## 4. JDBC: Understanding What MyBatis Will Assist With

JDBC provides essential concepts:

| Component | Responsibility |
| --- | --- |
| `DataSource` | Supplies connections; can be implemented with a connection pool |
| `Connection` | Represents a JDBC connection, associated with transaction state and operations |
| `PreparedStatement` | Executes SQL with separately bound parameter values |
| `ResultSet` | Reads rows and columns of a query result |

The Java example below assumes `DataSource dataSource` and `long productId` are available; the snippet sits inside a method declaring or handling `SQLException`:

```java
String sql = "SELECT id, name, price FROM product WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, productId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            long id = resultSet.getLong("id");
            String name = resultSet.getString("name");
            BigDecimal price = resultSet.getBigDecimal("price");
            // Convert the read values into an application object.
        }
    }
}
```

The corresponding imports belong to `java.sql`, `javax.sql`, and `java.math`. The example omits infrastructure initialization to focus on the data access flow.

You do not need to memorize every JDBC method. Just see the repetitive work: opening resources, binding parameters, executing SQL, reading each column, building objects, and closing resources. MyBatis organizes this work while you remain responsible for the SQL and data semantics.

### Parameter Values vs. SQL Structure

Do not concatenate user input directly into SQL statements:

```java
// Do not do this with untrusted input.
String sql = "SELECT id, name FROM product WHERE name = '"
        + userInput + "'";
```

Using placeholders and binding values ensures input data is treated as a parameter value. However, placeholders cannot arbitrarily substitute table names, column names, or sort keywords. If users are allowed to select a sort column, the application must map the selection to an allowlist of values.

In MyBatis, you will encounter `#{...}` for parameter binding and `${...}` for direct string interpolation into SQL. They have different meanings; interpolating strings from untrusted sources can lead to SQL injection. Understanding prepared statements is the foundation for grasping this distinction.

## 5. Transactions: Defining a Complete Business Change

### 5.1. Why Do Multiple SQL Statements Need One Transaction?

An order-placement operation might consist of:

1. Deducting product stock.
2. Inserting an order record.
3. Inserting order line items.

If each statement commits separately, step 1 may succeed while step 2 or step 3 fails. Data then no longer reflects the intended complete business outcome.

If changes target the same database and must succeed or fail together, they should sit inside an appropriate transaction boundary. Every operation participating in the same transaction must use resources managed within that transaction.

A local DB transaction does not automatically cover sending emails or calling a remote payment system. External side effects require separate design; merely calling them inside a transactional method does not create cross-system atomicity.

### 5.2. Understanding ACID Through an Example

| Property | Meaning in the ordering problem |
| --- | --- |
| Atomicity | Changes in the transaction either all complete or are all aborted |
| Consistency | Data transitions between states satisfying designed constraints |
| Isolation | Governs how concurrent transactions observe and affect data |
| Durability | Committed data is guaranteed to persist per DB mechanism and configuration |

Consistency does not mean the DB knows every business rule on its own. If the rule "do not oversell stock" is not expressed in statements, locks, or proper controls, having a transaction alone is not enough to enforce it.

### 5.3. Auto-Commit, Commit, and Rollback

With JDBC, you need to understand:

- Connections normally start in auto-commit mode per JDBC default; a pool or transaction manager may configure the actual active state.
- When auto-commit is off, the application or transaction management mechanism must decide when to commit and roll back.
- `commit()` completes a successful transaction.
- `rollback()` discards uncommitted changes within the corresponding transaction scope.
- Rollback does not undo an earlier committed transaction.

Illustrative flow when the application manages JDBC directly:

```text
Acquire connection
  → Disable auto-commit
  → Deduct stock, check affected row count
  → Write order and order items
  → On success: commit
  → On error: rollback then propagate error to caller
  → Clean up state and return connection
```

This describes responsibilities, not complete connection-management code. In production applications, state restoration, rollback error handling, and pool coordination must be done properly. When integrated with Spring, the transaction manager typically handles these steps; do not manually add `commit()` to a Mapper participating in a Spring-managed transaction.

### 5.4. Concurrency: Transactions Alone Are Not Enough to Prevent Lost Updates

Suppose initial stock is `5`, and two requests both purchase `4`:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | Read stock = 5 | |
| 2 | | Read stock = 5 |
| 3 | Compute 5 - 4 = 1, write stock = 1 | |
| 4 | | Compute 5 - 4 = 1, write stock = 1 |

Depending on the isolation level and how the DB handles conflicts, reading and then writing a value computed in Java can cause a lost update: both transactions report success, yet the result does not reflect both deductions.

One option for this problem is a conditional update in a single SQL statement:

```sql
UPDATE product
SET stock = stock - 4
WHERE id = 101 AND stock >= 4;
```

The application only proceeds to insert the order if the statement affects exactly one row. This puts the condition and subtraction into the same atomic update operation at the DB. The whole business operation still needs a shared transaction, concurrency error handling, and an appropriate retry policy when the DB reports conflicts or deadlocks.

Techniques such as pessimistic locking or a version column for optimistic locking will be studied in depth later. What is needed now is the ability to trace a concurrent schedule and explain why a check in Java can become stale before the write executes.

### 5.5. Isolation Levels and Session Scope

You should recognize the basic anomalies:

- **Dirty read:** reading uncommitted changes from another transaction.
- **Non-repeatable read:** re-reading the same data and seeing a different value because another transaction committed.
- **Phantom read:** re-running a query condition and seeing the matching row set change due to a concurrent transaction.

Isolation level names such as Read Committed, Repeatable Read, and Serializable are starting points for learning how to control these anomalies. Actual behavior also depends on the DB, MVCC, query types, and locks used. Do not assume an isolation level behaves identically across every DBMS.

Also distinguish `SqlSession`, connection, and transaction. They are related yet not synonymous. Lifecycles and resource management depend on whether you use MyBatis directly or integrate with Spring. A regular `SqlSession` must not be arbitrarily shared across threads; integration mechanisms like `SqlSessionTemplate` are designed to manage session usage by context.

## 6. Preparing the Environment and Checking Errors

To start practicing, you should be able to do the following in your learning environment:

1. Run a small Java program with a JDK compatible with the project configuration.
2. Read the JDBC driver and MyBatis dependencies in the existing build configuration.
3. Connect to a test DB and run a `SELECT` statement directly.
4. Create tables, insert sample rows, and know how to reset test data.
5. Read stack traces and inspect SQL along with parameter values when diagnosing.

You do not yet need to memorize the full Spring Boot configuration. Understanding dependency injection and the role of a transaction manager will be helpful before the Spring integration section.

When errors happen, trace layer by layer:

| Symptom | Initial check point |
| --- | --- |
| Cannot connect to DB | Host, port, credentials, driver, and network reachability |
| SQL fails directly in DB tool | Syntax, table/column names, and dialect |
| SQL returns rows yet object lacks properties | Aliases, name mapping, data types, and result structure |
| SQL runs yet returns wrong row count | JOIN conditions, WHERE, GROUP BY, and test data |
| Updates are not durable or only partially succeed | Commit, rollback, auto-commit, and transaction boundaries |
| Works for single request yet fails under concurrency | Lost update, isolation, locking, and affected row counts |

Data access tests should include at least found, not found, `NULL` data, constraint violations, and rollback cases. For inventory operations, add a case where two transactions contend on the same product. Mocking Mappers can test call flows, yet does not prove the SQL actually runs properly on the DB.

## 7. Self-Assessment Before Learning MyBatis

Use the test database and the product/order model above. MyBatis is not needed to complete these tasks.

### Part A — Java

1. Create two `Product` objects and store them in a `List<Product>`.
2. Write a method to calculate line total using `BigDecimal` from price and quantity.
3. Explain why a numeric property might need `Integer` instead of `int`.
4. Read the JDBC example and identify which resources are closed automatically.

**Pass criteria:** the program handles empty lists, avoids unintended unboxing of `null`, and does not use `double` as an intermediate step for money calculations in the example.

### Part B — SQL

1. Write a query to find a product by ID, selecting only the necessary columns.
2. Write a query to retrieve all orders along with customer names.
3. Write a query to retrieve each customer and their order count, including customers with no orders.
4. Write a stock deduction command guarded by sufficient stock.
5. Explain how many rows the query returns when an order has three line items.

**Hint for item 3:** start from `customer`, use `LEFT JOIN sales_order`, then `COUNT(o.id)` instead of `COUNT(*)` so customers without orders get a count of `0`. Select and group by the necessary columns, such as customer ID and name.

**Pass criteria:** you predict row counts accurately, distinguish `NULL` from `0`, and explain which condition guards the stock update statement.

### Part C — Transactions

1. Describe an order creation flow with two or more write statements.
2. Intentionally trigger an error at the order-item insertion step, such as referencing a nonexistent product.
3. Roll back and verify that stock and order records returned to their pre-transaction state.
4. Explain what changes if each SQL statement had been committed individually.

**Pass criteria:** you pinpoint the start and end of the transaction, the shared resource used by the SQL statements, and why rollback cannot undo an earlier commit.

## 8. Self-Evaluating Readiness

You are ready to begin basic MyBatis lessons once you can read JavaBeans, interfaces, `List<T>`, write CRUD yourself, and explain `commit` vs. `rollback`.

If gaps remain, reinforce the exact missing piece:

| What you cannot do yet | Topic to review |
| --- | --- |
| Do not understand method return types | Java interfaces, generics, and collections |
| Cannot distinguish `null`, zero rows, and value 0 | Java wrappers, SQL NULL, and data contracts |
| JOIN produces unexpected row counts | One-to-many relationships, JOIN conditions, and aggregation |
| Cannot explain parameter binding | JDBC `PreparedStatement` and SQL injection |
| Think closing a connection always equals commit | Auto-commit, connection lifecycle, and transactions |
| Cannot picture bugs when two requests update concurrently | Concurrent schedules, lost updates, and conditional updates |

A solid foundation helps you use MyBatis intentionally: SQL determines what data is read and written, mapping determines how data is represented in Java, and transactions determine which changes must complete together. Once these three responsibilities are clear, you have the right starting point to learn MyBatis configuration and build your first Mapper.
