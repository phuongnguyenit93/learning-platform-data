# Essential SQL and Transaction Concepts Before Learning JDBC

**JDBC (Java Database Connectivity)** is the Java API used to connect to and work with relational databases. To use `Connection`, `PreparedStatement`, and `ResultSet` effectively, you need to understand how data is organized, what SQL statements do, and when data changes are confirmed or undone.

In the **Foundation** chapter, this lesson systematizes the SQL and transaction concepts needed when writing JDBC programs. The SQL examples illustrate standard syntax; PostgreSQL, MySQL, SQL Server, Oracle, H2, and other DBMSs may differ in data types, keywords, and transaction behavior.

## 1. Relational Databases: Tables, Rows, Columns, and Keys

A **table** groups **rows** that share the same structure. Each **column** has a name and a data type. For instance, a sales system stores customers in the `customers` table and orders in the `orders` table.

| Term | Meaning | Example |
|---|---|---|
| Table | Collection of records with the same structure | `customers` |
| Row | A specific record | Customer with ID `1` |
| Column | Attribute of a record | `email` |
| Data type | Domain of values that can be stored | `BIGINT`, `VARCHAR`, `DECIMAL`, `TIMESTAMP` |
| Primary key (PK) | Uniquely identifies each row | `customers.customer_id` |
| Foreign key (FK) | References a key in another table | `orders.customer_id` |
| Constraint | Rule protecting data validity | `NOT NULL`, `UNIQUE`, `CHECK` |

Example creating two tables (DDL):

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL,
    email       VARCHAR(255) UNIQUE
);

CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(20) NOT NULL DEFAULT 'NEW',
    created_at   TIMESTAMP NOT NULL,
    CONSTRAINT fk_orders_customers
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
```

This is a **one customer – many orders** relationship: one `customers.customer_id` can appear in many `orders` rows, while every `orders.customer_id` must reference a valid customer.

Several points to know before interacting from Java:

- `BIGINT` is commonly used for large integer IDs; `VARCHAR(n)` stores variable-length strings up to a limit; `DECIMAL(p, s)` suits monetary amounts requiring decimal precision.
- `PRIMARY KEY` rejects duplicate values and cannot be `NULL`; `FOREIGN KEY` enforces referential integrity.
- `NOT NULL` requires a value, `UNIQUE` prevents duplicate values, and `CHECK` validates conditions. How `NULL` is treated in `UNIQUE` and support for certain constraints can vary across DBMSs.
- `DEFAULT 'NEW'` applies when an insert omits the `status` column. It does not apply when you explicitly pass `NULL`.
- `TIMESTAMP` is SQL's date-time type. Time zone representation depends on the exact column type and DBMS; on the Java side, choose the matching date-time type.

> In real applications, IDs are typically generated via identity columns, sequences, or another DBMS mechanism. The examples pass explicit IDs to keep the focus on reading SQL.

## 2. Four Common Groups of SQL Statements

| Group | Purpose | Examples |
|---|---|---|
| DDL (*Data Definition Language*) | Define or alter structure | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE` |
| DML (*Data Manipulation Language*) | Insert, update, delete data | `INSERT`, `UPDATE`, `DELETE` |
| Data querying | Read data from tables | `SELECT` |
| Transaction control | Confirm or undo changes | `COMMIT`, `ROLLBACK`, `SAVEPOINT` |

Some references classify `SELECT` under DQL (*Data Query Language*) and separate DCL (*Data Control Language*) for `GRANT`/`REVOKE`. That is a learning taxonomy and does not alter the syntax JDBC sends to the database.

### 2.1. INSERT – Adding Rows

```sql
INSERT INTO customers (customer_id, full_name, email)
VALUES (1, 'Lan Nguyen', 'lan@example.test');

INSERT INTO customers (customer_id, full_name, email)
VALUES (2, 'Minh Tran', 'minh@example.test');

INSERT INTO orders (order_id, customer_id, total_amount, status, created_at)
VALUES (101, 1, 250000.00, 'NEW', CURRENT_TIMESTAMP);

INSERT INTO orders (order_id, customer_id, total_amount, status, created_at)
VALUES (102, 1, 125000.00, 'PAID', CURRENT_TIMESTAMP);
```

Always specify the **column list** in `INSERT`. This makes the statement less sensitive to table column order and easier to inspect when the schema evolves.

### 2.2. SELECT – Reading and Filtering Data

```sql
SELECT order_id, total_amount, status
FROM orders
WHERE customer_id = 1
  AND total_amount >= 100000.00
ORDER BY total_amount DESC, order_id ASC;
```

Clauses:

- `SELECT` picks which columns to retrieve; avoid `SELECT *` when the application only needs a few fields.
- `FROM` identifies the table or data source.
- `WHERE` filters each row by condition.
- `ORDER BY` specifies return order. **Without `ORDER BY`, there is no guarantee on row order.**

Common operators include `=`, `<>`, `>`, `>=`, `<`, `<=`, `AND`, `OR`, `NOT`, `IN`, `BETWEEN`, and `LIKE`. When combining `AND` and `OR`, use parentheses to express intent clearly.

### 2.3. UPDATE – Modifying Existing Rows

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 101
  AND status = 'NEW';
```

The `WHERE` clause restricts which rows are modified. In JDBC, `executeUpdate()` returns the number of affected rows, indicating whether the operation found the record and satisfied the expected condition.

**Be especially careful:** `UPDATE orders SET status = 'PAID'` without a `WHERE` clause will modify every row the DBMS permits updating.

### 2.4. DELETE – Deleting Rows

```sql
DELETE FROM orders
WHERE order_id = 102;
```

Without `WHERE`, `DELETE FROM orders` attempts to delete every row in the table. Foreign key constraints may block a `DELETE`; an `ON DELETE CASCADE` rule, if defined, may also delete related rows.

## 3. JOINs, Aggregations, and NULL

### 3.1. JOIN Combines Data Across Tables

```sql
SELECT o.order_id,
       c.full_name,
       o.total_amount,
       o.status
FROM orders AS o
INNER JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

`INNER JOIN` returns only row pairs matching the join condition. `LEFT JOIN` keeps every row from the left side, even when there is no matching row on the right:

```sql
SELECT c.customer_id,
       c.full_name,
       o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

For customers with no orders, columns from `orders` can be `NULL`. If a customer has multiple orders, the `JOIN` result can contain multiple rows for that customer; this does not mean duplicate records exist in the base table.

### 3.2. GROUP BY and HAVING

To calculate the total order amount per customer:

```sql
SELECT c.customer_id,
       c.full_name,
       COUNT(o.order_id) AS order_count,
       COALESCE(SUM(o.total_amount), 0) AS total_spent
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
HAVING COUNT(o.order_id) >= 1;
```

- `COUNT(o.order_id)` counts rows with a non-`NULL` order ID, unlike `COUNT(*)` when using `LEFT JOIN`.
- `SUM`, `AVG`, `MIN`, and `MAX` are common aggregate functions.
- `GROUP BY` forms groups; `HAVING` filters after aggregation, whereas `WHERE` filters rows before aggregation.
- `COALESCE(SUM(...), 0)` replaces an empty sum with 0. In the example with `HAVING`, customers without orders are excluded from the result.

### 3.3. NULL Is Neither 0 Nor an Empty String

`NULL` represents a missing or unknown value. Do not use `= NULL` to search for rows:

```sql
-- Correct: find customers without an email address.
SELECT customer_id, full_name
FROM customers
WHERE email IS NULL;

-- Correct: find customers who have an email.
SELECT customer_id, full_name
FROM customers
WHERE email IS NOT NULL;
```

SQL uses **three-valued logic**: `TRUE`, `FALSE`, and `UNKNOWN`. When comparing with `NULL` using operators like `=` or `<>`, the result is usually `UNKNOWN`; `WHERE` keeps only rows where the predicate evaluates to `TRUE`. This affects queries, especially with `NOT` or `NOT IN`.

When reading data through JDBC, a SQL `NULL` column typically maps to `null` via `ResultSet.getObject(...)`; with primitive getters such as `getInt(...)`, check `wasNull()` to distinguish SQL `NULL` from 0.

## 4. Data Types and Constraints to Watch

| Typical SQL Type | Data Commonly Stored | Common Java Type |
|---|---|---|
| `INTEGER` / `BIGINT` | IDs, quantities | `int` / `long`, or wrappers if `NULL` is allowed |
| `VARCHAR` / `CHAR` | Names, codes, emails | `String` |
| `DECIMAL(p, s)` | Prices, numbers requiring decimal precision | `BigDecimal` |
| `BOOLEAN` | True/false flags | `boolean` / `Boolean` |
| `DATE` | Calendar date without time | `LocalDate` |
| `TIME` | Time of day | `LocalTime` |
| `TIMESTAMP` | Date and time | `LocalDateTime` or an offset type as appropriate |
| `BLOB` / binary types | Binary data | `byte[]`, `InputStream` |

These are suggested mappings, not universal rules across all drivers. For example, timestamps with or without time zone information must be handled consistently with your DBMS and data semantics.

**Data integrity** should be protected both in Java and in the database: the application validates input to return clear errors, while `PRIMARY KEY`/`FOREIGN KEY`/`CHECK`/`UNIQUE` guard against invalid states even when multiple applications write concurrently.

**Indexes** speed up suitable queries, especially `WHERE` and `JOIN` conditions; however, indexes also consume storage and add overhead to writes. Do not assume every filter condition is automatically fast: performance also depends on statistics, table size, and the DBMS execution plan.

## 5. What Is a Transaction?

A **transaction** is a unit of work consisting of one or more SQL statements managed together. **`COMMIT`** confirms changes within the transaction; **`ROLLBACK`** undoes uncommitted changes.

For example, transferring 100,000 VND from account A to account B must perform both steps:

1. Subtract 100,000 from A's balance.
2. Add 100,000 to B's balance.

If the debit succeeds but the credit fails, the application must undo the debit. Both `UPDATE` statements must run inside **the same transaction** using the same transactional connection.

```text
Transaction starts
    |
    +-- UPDATE accounts: debit A
    |
    +-- UPDATE accounts: credit B
    |
    +-- Both succeeded? ---- Yes ---> COMMIT
                    |
                    No
                    |
                 ROLLBACK
```

One way to describe the SQL flow is:

```sql
-- Syntax for starting a transaction varies by DBMS.
BEGIN;

UPDATE accounts
SET balance = balance - 100000.00
WHERE account_id = 1
  AND balance >= 100000.00;

UPDATE accounts
SET balance = balance + 100000.00
WHERE account_id = 2;

COMMIT;
```

**Do not use this SQL snippet directly in production logic:** you must check the affected row counts of **both** statements, verify the accounts exist, and `ROLLBACK` if any step fails. `BEGIN` is common syntax; JDBC provides transaction control on `Connection` that fits Java code better.

### 5.1. The Four ACID Properties

| Property | Practical Meaning |
|---|---|
| **Atomicity** | Changes in a transaction either all succeed together or are all rolled back within the transaction boundary. |
| **Consistency** | A transaction moves data from one valid state to another, respecting all defined constraints and rules. |
| **Isolation** | Concurrent transactions observe and affect each other according to the isolation level provided by the DBMS. |
| **Durability** | Committed changes are preserved by the DBMS according to the system's durability guarantees. |

ACID does not automatically verify that all business rules were checked properly. For instance, if an application forgets to check for a non-negative balance, atomicity may still hold while the data violates business requirements.

### 5.2. Auto-commit and Transaction Boundaries in JDBC

By default in JDBC, a new connection starts in **auto-commit** mode: each individual SQL statement is committed upon completion according to JDBC and driver rules. To group multiple operations in one transaction, the application disables auto-commit:

```java
connection.setAutoCommit(false);

try {
    // Execute SQL statements that must succeed together.
    connection.commit();
} catch (SQLException e) {
    connection.rollback();
    throw e;
}
```

When auto-commit is on, calling separate `UPDATE` statements does not create a transaction spanning both statements. When auto-commit is off, there must be a clear termination path: `commit()` or `rollback()`, including when exceptions occur.

**Do not re-enable auto-commit before finishing the transaction:** under the JDBC contract, toggling `setAutoCommit(...)` from `false` to `true` while a transaction is active can trigger a commit.

## 6. Isolation: What Do Concurrent Transactions See?

Multiple users can read and update the same table simultaneously. Without proper concurrency management, applications easily encounter:

- **Dirty read:** transaction A reads uncommitted changes from B; B later rolls back, so the data A read was never confirmed.
- **Non-repeatable read:** within one transaction, A reads the same row twice and sees different values because another transaction committed a change in between.
- **Phantom read:** within one transaction, A re-runs a predicate query and sees a different set of rows because another transaction inserted, deleted, or modified matching rows.
- **Lost update:** two threads read the same stale value and overwrite each other's updates without proper conflict control.

SQL and JDBC commonly refer to four isolation levels (actual behavior depends on the DBMS):

| Isolation Level | Core Guarantee and Notes |
|---|---|
| `READ_UNCOMMITTED` | Weakest standard level; may allow dirty reads. Some DBMSs do not actually expose dirty reads even at this level. |
| `READ_COMMITTED` | Never reads uncommitted data; values can change on re-read and phantoms can appear. |
| `REPEATABLE_READ` | Prevents non-repeatable reads per standard semantics; phantom handling and write conflicts differ across DBMSs. |
| `SERIALIZABLE` | Requires execution results equivalent to a valid serial schedule; may block, deadlock, or raise serialization errors for the application to retry. |

Choosing higher isolation can impact contention and throughput, and there is no single optimal level for all systems. You must evaluate business rules, query types, actual DBMS behavior, and retry handling.

JDBC defines these constants:

```java
Connection.TRANSACTION_READ_UNCOMMITTED
Connection.TRANSACTION_READ_COMMITTED
Connection.TRANSACTION_REPEATABLE_READ
Connection.TRANSACTION_SERIALIZABLE
```

Checking and setting the isolation level on a connection:

```java
int currentLevel = connection.getTransactionIsolation();
boolean supported = connection.getMetaData().supportsTransactionIsolationLevel(
        Connection.TRANSACTION_READ_COMMITTED);

if (supported) {
    // Set before executing SQL statements in the transaction.
    connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
}
```

Changing isolation mid-transaction may be rejected or have DBMS-specific side effects; set it before starting work in the transaction, and when using a connection pool, standardize how configuration is restored.

## 7. Locks, Concurrent Writes, and Preventing Lost Updates

DBMSs use locks and/or multi-version concurrency control (*MVCC*) to coordinate concurrent access. Locks do not appear only when you write `SELECT ... FOR UPDATE`; even `UPDATE` and `DELETE` can hold locks until the transaction ends, depending on the DBMS.

An error-prone scenario:

1. Transaction A reads stock quantity = 10.
2. Transaction B also reads = 10.
3. A computes and writes 9.
4. B computes and writes 8 or 9 based on the stale read.

A safer approach in many cases is letting the database perform a conditional subtraction directly in `UPDATE`:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity >= 1;
```

The application must inspect the **updated row count**. If it is 0, the product does not exist or lacks sufficient stock; it must not be treated as a successful order.

With **optimistic locking**, a table can include a `version` column, and the update checks the version that was read:

```sql
UPDATE inventory
SET quantity = ?, version = version + 1
WHERE product_id = ?
  AND version = ?;
```

If another transaction already incremented the version, the statement returns 0 rows; the application must re-read and decide whether to retry or report a conflict. With **pessimistic locking**, the application acquires a lock before modifying, though syntax and behavior such as `SELECT ... FOR UPDATE` vary across DBMSs.

Keeping transactions short, accessing resources in a consistent order, and handling deadlock/timeout errors help reduce contention. Never hold a transaction open while waiting on user input or lengthy external service calls.

## 8. Mapping SQL Needs to the JDBC API

| SQL Need | Typical JDBC Tool |
|---|---|
| Open a DB session | `DataSource.getConnection()` or `DriverManager.getConnection(...)` |
| Run parameterized `SELECT` | `PreparedStatement.executeQuery()` and `ResultSet` |
| Run `INSERT`/`UPDATE`/`DELETE` | `PreparedStatement.executeUpdate()` |
| Run other SQL with unknown result shape | `Statement.execute()` / `PreparedStatement.execute()` |
| Pass dynamic values into SQL | `PreparedStatement.setLong(...)`, `setString(...)`, `setBigDecimal(...)`... |
| Control transactions | `Connection.setAutoCommit(false)`, `commit()`, `rollback()` |
| Set isolation level | `Connection.setTransactionIsolation(...)` |
| Release resources | `try-with-resources` for `Connection`, `Statement`, `ResultSet` |

### 8.1. Using PreparedStatement to Pass Parameters

Example retrieving a customer's orders above a minimum total amount:

```java
String sql = """
        SELECT order_id, total_amount, status
        FROM orders
        WHERE customer_id = ? AND total_amount >= ?
        ORDER BY order_id
        """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);
    statement.setBigDecimal(2, new BigDecimal("100000.00"));

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long id = result.getLong("order_id");
            BigDecimal amount = result.getBigDecimal("total_amount");
            String status = result.getString("status");
            System.out.printf("Order %d, amount %s, status %s%n",
                    id, amount, status);
        }
    }
}
```

This snippet uses Java 15+ for text blocks and assumes `DataSource dataSource`, `long customerId`, and imports from `java.sql.*` and `java.math.BigDecimal`. On older Java versions, use ordinary string concatenation for SQL.

**Why not concatenate values into SQL strings?** Building queries from user-supplied strings opens SQL injection vulnerabilities and introduces escaping, date/time, and number formatting bugs. `?` is a parameter slot for **values**, not a substitute for table/column names or SQL keywords.

### 8.2. Complete JDBC Transaction Example: Money Transfer

Suppose you have the table:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance    DECIMAL(18, 2) NOT NULL CHECK (balance >= 0)
);
```

The following example executes two `UPDATE` statements in **one transaction**, checks the row count of each step, and rolls back everything on failure:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class MoneyTransferExample {

    public static void transfer(DataSource dataSource,
                                long fromId,
                                long toId,
                                BigDecimal amount) throws SQLException {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer details");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            boolean transactionFinished = false;

            try {
                connection.setAutoCommit(false);

                try {
                    int debited;
                    try (PreparedStatement statement = connection.prepareStatement(
                            "UPDATE accounts "
                          + "SET balance = balance - ? "
                          + "WHERE account_id = ? AND balance >= ?")) {
                        statement.setBigDecimal(1, amount);
                        statement.setLong(2, fromId);
                        statement.setBigDecimal(3, amount);
                        debited = statement.executeUpdate();
                    }
                    if (debited != 1) {
                        throw new SQLException("Source account not found or insufficient funds");
                    }

                    int credited;
                    try (PreparedStatement statement = connection.prepareStatement(
                            "UPDATE accounts "
                          + "SET balance = balance + ? "
                          + "WHERE account_id = ?")) {
                        statement.setBigDecimal(1, amount);
                        statement.setLong(2, toId);
                        credited = statement.executeUpdate();
                    }
                    if (credited != 1) {
                        throw new SQLException("Destination account not found");
                    }

                    connection.commit();
                    transactionFinished = true;
                } catch (SQLException | RuntimeException error) {
                    try {
                        connection.rollback();
                        transactionFinished = true;
                    } catch (SQLException rollbackError) {
                        error.addSuppressed(rollbackError);
                    }
                    throw error;
                }
            } finally {
                // Only restore auto-commit after commit/rollback succeeds.
                // Enabling auto-commit too early could commit partial work.
                if (transactionFinished) {
                    connection.setAutoCommit(originalAutoCommit);
                }
            }
        }
    }
}
```

Things to observe in this example:

1. Both `UPDATE` statements use **the same `Connection`**.
2. The `balance >= ?` predicate prevents overdrawing when balance is insufficient; the updated row count acts as the check signal.
3. If the destination account does not exist, the exception triggers `rollback()`, undoing the source debit as well.
4. Only after both operations succeed does the program call `commit()`.
5. `try-with-resources` closes `PreparedStatement` and `Connection`; auto-commit is restored only if the transaction finished cleanly via commit or rollback. If rollback itself fails, the connection should be treated as unsafe for reuse.

This is a learning example for atomicity. Real financial workflows also require idempotency controls, transaction limits, authorization, ledger accounting, retries on concurrency failures, and reconciliation when `commit()` outcome is uncertain due to connection drops.

## 9. Savepoints and Partial Rollback

When a multi-step transaction includes an **optional** step, JDBC allows setting a **savepoint** before that step:

```java
connection.setAutoCommit(false);

// Execute mandatory part A.
Savepoint beforeOptionalStep = connection.setSavepoint("before_optional");

try {
    // Execute optional part B.
} catch (SQLException expectedOptionalError) {
    connection.rollback(beforeOptionalStep);
    // Continue only if business rules allow skipping B.
}

// Continue mandatory part C, then commit if all conditions hold.
connection.commit();
```

Named savepoints via `setSavepoint("name")` or unnamed ones via `setSavepoint()` return a `Savepoint` object. `rollback(savepoint)` reverts to that mark within the **same** transaction, whereas parameterless `rollback()` rolls back the entire transaction. Savepoints do not commit on their own and require DBMS/driver support. The snippet above illustrates the concept rather than full exception handling.

## 10. Common Mistakes Before Writing JDBC

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating user input directly into SQL strings | SQL injection, quote errors, casting issues | Pass values via `PreparedStatement` and `?` parameters |
| Forgetting `WHERE` in `UPDATE`/`DELETE` | Modifies too many rows | Review predicates and check updated row counts |
| Assuming `SELECT` always returns rows in fixed order | Unstable UI or pagination results | Use `ORDER BY` with an appropriate tie-breaker key |
| Using `= NULL` | Predicate does not behave as expected | Use `IS NULL` / `IS NOT NULL` |
| Using `double` for money calculations | Unwanted binary floating-point rounding errors | Use `DECIMAL` in SQL and `BigDecimal` in Java |
| Running multiple interdependent steps under auto-commit | Early steps commit even if later steps fail | Disable auto-commit and manage `commit()/rollback()` |
| Ignoring `executeUpdate()` return count | 0-row updates mistakenly treated as success | Assert expected row count per business rules |
| Holding transactions open too long | Long locks, higher contention | Keep DB work short with clear boundaries |
| Assuming every DBMS supports identical isolation/savepoints | Divergent outcomes and runtime errors | Check driver/metadata and test against the target DBMS |
| Using one transactional `Connection` concurrently across threads | Transaction boundaries and data can be corrupted | Use a dedicated connection per unit of work |

Important note: how DDL interacts with transactions varies across DBMSs. Some systems implicitly commit or disallow rolling back certain DDL commands. Do not apply data rollback examples to schema changes without verifying behavior on your target database.

## 11. Self-Check Exercises

**Exercise 1 – Basic SQL.** Write a SQL query listing `order_id` and `total_amount` for orders belonging to customer `1` with status `PAID`, ordered by descending `order_id`.

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = 1 AND status = 'PAID'
ORDER BY order_id DESC;
```

**Exercise 2 – Understanding NULL.** Why does `WHERE email = NULL` fail to find customers without an email?  
**Suggested answer:** Comparing with `NULL` yields `UNKNOWN`; you must use `WHERE email IS NULL`.

**Exercise 3 – Transactions.** An application debits account A, then credits account B, and the credit fails. While inside one uncommitted transaction, what should be called?  
**Suggested answer:** Call `connection.rollback()` to undo the debit as well, then handle or rethrow the error.

**Exercise 4 – Updated rows.** `UPDATE orders SET status = 'PAID' WHERE order_id = 999` returns 0 updated rows. What does this prove?  
**Suggested answer:** No rows were updated; you must verify the ID and other conditions before considering the business operation successful.

**Exercise 5 – Isolation.** Why might `READ_COMMITTED` be insufficient if a business flow reads the same row twice within a transaction and must observe consistent values?  
**Suggested answer:** That level can permit **non-repeatable reads**; choose an isolation level or locking mechanism suited to the DBMS and business requirements.

**Exercise 6 – PreparedStatement.** In `SELECT * FROM orders WHERE customer_id = ?`, what is `?` used for? Can `?` replace the table name `orders`?  
**Suggested answer:** It binds an input value by parameter index; it cannot directly substitute for SQL identifiers such as table names.

Once you have mastered tables, keys, constraints, `SELECT`/`INSERT`/`UPDATE`/`DELETE`, `JOIN`, `NULL`, and transaction boundaries, you can learn JDBC in a clear sequence: **open connection → prepare parameterized SQL → execute → read results/row count → commit or roll back → close resources**.
