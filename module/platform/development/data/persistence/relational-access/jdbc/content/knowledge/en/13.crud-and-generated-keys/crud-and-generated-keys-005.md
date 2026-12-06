# Reading Generated Keys with `getGeneratedKeys()` in JDBC

In a Java application using **JDBC** to work with a relational database, an `INSERT` operation often does not supply the primary key value of the new record upfront. The database may generate that value automatically using an `IDENTITY` column, `AUTO_INCREMENT`, a sequence, or an equivalent mechanism. The **`Statement.getGeneratedKeys()`** API allows the application to receive the generated key after executing the write statement so processing can continue without guessing the ID.

This lesson belongs to the **CRUD and Generated Keys** topic; it focuses on combining `DataSource`, `PreparedStatement`, `executeUpdate()`, and `ResultSet` to read newly generated keys, check for errors, and use those keys within transactions.

## 1. When Do You Need to Read a Generated Key?

Suppose there are two tables, customers and addresses:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL
);

CREATE TABLE customer_addresses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    city VARCHAR(100) NOT NULL
);
```

> This is an example of standard SQL syntax for identity columns. Auto-generated column syntax differs across PostgreSQL, MySQL, SQL Server, H2, and other DBMSs; choose the DDL syntax appropriate for your database.

When creating a customer, Java provides only `name` and `email`:

```sql
INSERT INTO customers (name, email) VALUES (?, ?);
```

Afterward, the application needs the `customers.id` key to insert a row into `customer_addresses.customer_id`, return the ID from an API, or record links to other records. At this point, `getGeneratedKeys()` lets you retrieve the ID value created by that exact `INSERT` statement.

**Do not use `SELECT MAX(id)` to find the newly inserted record.** When multiple connections write concurrently, the maximum value in the table may belong to another transaction. Neither should you guess the next ID from the previous one: sequences/identities can have gaps due to rollbacks, pre-allocation, or other write statements.

## 2. Standard Operation Flow

To retrieve a generated key when inserting **one** row with JDBC, follow this order:

1. Obtain a `Connection` from `DataSource`.
2. Create a `PreparedStatement` with the `Statement.RETURN_GENERATED_KEYS` option (or explicitly specify the columns to return).
3. Bind parameters using `setXxx(...)` methods, then call `executeUpdate()` to run the `INSERT`.
4. Call `preparedStatement.getGeneratedKeys()`. The result is a `ResultSet` whose cursor is initially positioned **before** the first row.
5. Call `keys.next()` to verify a key was returned, read the value, and close `ResultSet`, `PreparedStatement`, and `Connection` according to their lifecycle.

```text
DataSource
   │ getConnection()
   ▼
Connection
   │ prepareStatement(sql, RETURN_GENERATED_KEYS)
   ▼
PreparedStatement ── setXxx(...) ── executeUpdate()
   │                                      │
   │ getGeneratedKeys()                   └─ Affected row count
   ▼
ResultSet ── next() ── getLong(1) / getString(1) / getObject(...)
   │
   └─ Key of the newly inserted row (if supported by driver and SQL)
```

`executeUpdate()` returns the **affected row count**, not the primary key. `getGeneratedKeys()` is what returns the result set containing generated keys. These two values serve separate purposes and must be checked independently.

## 3. Complete Java Example: Inserting a Customer and Receiving the ID

Suppose `customers.id` is a `BIGINT` integer generated automatically by the database. A simple repository can be written as follows:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long insert(String name, String email) throws SQLException {
        String sql = "INSERT INTO customers (name, email) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     sql, Statement.RETURN_GENERATED_KEYS)) {

            statement.setString(1, name);
            statement.setString(2, email);

            int affectedRows = statement.executeUpdate();
            if (affectedRows != 1) {
                throw new SQLException(
                        "Expected one inserted customer, got " + affectedRows);
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException(
                            "Customer inserted, but no generated key was returned");
                }

                long customerId = keys.getLong(1);
                if (keys.wasNull()) {
                    throw new SQLException("Generated customer ID is SQL NULL");
                }

                return customerId;
            }
        }
    }
}
```

Call from the business layer:

```java
long customerId = customerRepository.insert("Lan", "lan@example.com");
System.out.println("New customer ID: " + customerId);
```

The printed value is determined by the database, such as `42`; there is **no guarantee** that the next insert will produce `43`.

Details to understand in the example:

- `?` is a **placeholder** for data, bound via `setString(...)`. Parameterization avoids directly concatenating input data strings into SQL and reduces SQL injection risk.
- `Statement.RETURN_GENERATED_KEYS` asks the JDBC driver to supply generated keys for the `INSERT` statement. If you create a statement without enabling this request, you cannot assume the driver will return keys.
- `affectedRows != 1` is the appropriate check for this example's **single-row insert**. For multi-row writes or special syntax, use different criteria.
- `keys.next()` is required before reading the first row. `getLong(1)` reads the first column of the generated-keys `ResultSet`; `1` is the **column index in the returned result**, not necessarily the table's column order.
- `getLong(...)` returns `0` when the SQL value is `NULL`; calling `wasNull()` immediately after reading distinguishes `NULL` from `0`. For a typical identity key, a `NULL` ID is an error condition to report.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` even when a `SQLException` occurs. With a `DataSource` backed by a connection pool, `close()` typically returns the connection to the pool for reuse.

This method assumes each call uses a connection with whatever transaction mode is configured on it (typically `autoCommit=true`). When multiple atomic writes are needed, you must use the **same `Connection`** and manage transactions as shown in a later section.

## 4. Understanding the `ResultSet` Returned by `getGeneratedKeys()`

In terms of usage, it is still a `java.sql.ResultSet`:

```java
try (ResultSet keys = statement.getGeneratedKeys()) {
    if (keys.next()) {
        long id = keys.getLong(1);
        // Process the received id
    } else {
        // No key was returned
    }
}
```

However, **the structure and number of keys depend on the SQL statement, DBMS, and JDBC driver**:

| Scenario | Correct Handling |
| --- | --- |
| Inserting one row with a `BIGINT` identity | Typically call `keys.next()` and `keys.getLong(1)`; always check row presence. |
| Key column is a string or UUID | Use `getString(...)` or `getObject(...)` with the appropriate type, as supported by the driver; do not force every ID into `long`. |
| Multiple auto-generated columns | Explicitly request the needed columns and inspect result metadata; do not guess column names or order. |
| `keys.next()` returns `false` | No key was returned. Check statement setup, SQL, column type, and driver support. |
| Multi-row `INSERT` or batch | May return multiple key rows, though count, order, and support are not uniform across drivers. |

Do not assume `keys.getLong("id")` always works. Some drivers return a column label such as `GENERATED_KEY`, or use a label different from the table's `id` column name. Reading by position `1` is common for **a single requested key**, though you still need to know which column the driver returns. When a specific column name is needed, try the variant in section 5 and verify on the actual DBMS.

## 5. Specifying Which Key Columns to Receive

JDBC provides several overloads of `Connection.prepareStatement(...)`:

```java
// Ask the driver to return the generated keys it selects.
PreparedStatement byFlag = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS);

// Request the column named "id".
PreparedStatement byName = connection.prepareStatement(
        sql, new String[] {"id"});

// Request the column at position 1 in the target table.
PreparedStatement byIndex = connection.prepareStatement(
        sql, new int[] {1});
```

These are **three alternative ways to create a statement**, not three statements to create simultaneously. For the created statement, you still follow `setXxx(...)` → `executeUpdate()` → `getGeneratedKeys()` and must close the statement properly.

When selecting by name, case sensitivity and column name resolution can vary across drivers. When selecting by `int[]`, the numbers represent **target table column positions** per the API—different from the column index when calling `keys.getLong(1)`. Prefer whichever method your driver and database explicitly support; do not assume every overload works across all DBMSs.

You can check general support from connection metadata:

```java
boolean supported = connection.getMetaData().supportsGetGeneratedKeys();
```

If this returns `false`, do not build a flow that depends on `getGeneratedKeys()` for that driver. If it returns `true`, still test with **your exact `INSERT` syntax and key type**, because actual support may differ across statements and driver versions. Some DBMSs also have dedicated syntax such as `INSERT ... RETURNING id`; that syntax is usually read via `executeQuery()` and is not a fully portable SQL replacement.

## 6. Using the Generated Key in the Same Transaction

A common case is creating a customer and then creating an address referencing that customer. If inserting the customer succeeds while inserting the address fails, business rules may require **rolling back both operations**. Merely receiving an ID from `getGeneratedKeys()` does not mean the record was committed; the two concerns are independent.

The example below uses the same `Connection` for both statements, disables `autoCommit`, reads the key immediately after the first `INSERT`, and then inserts the address:

```java
public long insertCustomerWithAddress(
        DataSource dataSource, String name, String email, String city)
        throws SQLException {

    String customerSql = "INSERT INTO customers (name, email) VALUES (?, ?)";
    String addressSql =
            "INSERT INTO customer_addresses (customer_id, city) VALUES (?, ?)";

    try (Connection connection = dataSource.getConnection()) {
        boolean oldAutoCommit = connection.getAutoCommit();
        connection.setAutoCommit(false);

        try {
            long customerId;

            try (PreparedStatement customer = connection.prepareStatement(
                    customerSql, Statement.RETURN_GENERATED_KEYS)) {
                customer.setString(1, name);
                customer.setString(2, email);

                if (customer.executeUpdate() != 1) {
                    throw new SQLException("Cannot insert customer");
                }

                try (ResultSet keys = customer.getGeneratedKeys()) {
                    if (!keys.next()) {
                        throw new SQLException("No generated customer ID");
                    }
                    customerId = keys.getLong(1);
                    if (keys.wasNull()) {
                        throw new SQLException("Generated customer ID is NULL");
                    }
                }
            }

            try (PreparedStatement address =
                    connection.prepareStatement(addressSql)) {
                address.setLong(1, customerId);
                address.setString(2, city);

                if (address.executeUpdate() != 1) {
                    throw new SQLException("Cannot insert customer address");
                }
            }

            connection.commit();
            return customerId;
        } catch (SQLException | RuntimeException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        } finally {
            connection.setAutoCommit(oldAutoCommit);
        }
    }
}
```

The core point of the example is **same connection, same transaction**. With `autoCommit=false`, the application can generally read the key right after `executeUpdate()` without needing `commit()` yet, and use that key for the next statement in the same transaction. If an error occurs before commit, `rollback()` discards the uncommitted changes of the transaction. Allocated IDs may **not be reused** after rollback; never infer the count of saved records from ID values.

In a real project, wrap the customer `INSERT` using a passed-in `Connection` as a helper to reuse between single-step and multi-step operations. That helper should not open a new connection when participating in the caller's transaction.

## 7. What Changes with Multi-Row Inserts and Batching?

`PreparedStatement.addBatch()` and `executeBatch()` send multiple write commands as a group, yet there is **no universal rule guaranteeing** that every driver returns exactly one key, in exact order, for every batch element. Key retrieval is further affected by `INSERT` syntax, DBMS, column type, and driver settings.

If you need to map each input record accurately to its generated ID:

- Check your JDBC driver's documentation regarding `getGeneratedKeys()` after `executeBatch()` or multi-row `INSERT`.
- Test real multi-row cases, mid-batch failure cases, and conditional statements; verify **both the count and order** of returned keys.
- If you need guaranteed mapping that the driver does not provide, consider inserting row by row inside the same transaction or using DBMS-specific key-returning syntax such as `RETURNING` with an explicit mapping design.

Do not take a `ResultSet` with multiple keys and assume the `i`-th key always matches the `i`-th input unless the driver documentation guarantees it.

## 8. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `executeUpdate()` returns `1` but `keys.next()` is `false` | Keys not requested, column not auto-generated, SQL/driver unsupported | Check `RETURN_GENERATED_KEYS` or column-name array, DDL, and `supportsGetGeneratedKeys()`; test with your driver. |
| `SQLFeatureNotSupportedException` or JDBC error reading keys | Driver does not support the API or overload called | Consult driver docs and version; consider DBMS-specific key-returning syntax. |
| Reading via `getLong("id")` reports column not found | Column label in `ResultSet` is not `id` | Inspect `ResultSetMetaData`, use `getLong(1)` for a verified single key, or specify column explicitly. |
| ID is UUID/string but code reads with `getLong(1)` | Java type does not match SQL type | Read via `getString(1)` / `getObject(1)` with matching type; inspect actual returned data. |
| Row was created but retrieved key fails on subsequent use | Transaction rolled back or next operation used another connection/transaction | Check transaction and `Connection` scope; do not treat key receipt as proof of commit. |
| Fewer keys returned than batch size | Batch generated-keys support varies by driver | Do not guess mapping; check driver docs and batching method. |

When diagnosing issues, log the SQL exception together with `SQLState`, vendor error code (`getErrorCode()`), statement type, and affected row count. Avoid logging sensitive customer details or unmasked parameter contents.

## 9. Principles to Remember

1. **Request keys before running `INSERT`** using `RETURN_GENERATED_KEYS` or a column-specifying overload.
2. **Read only after the write succeeds**, calling `getGeneratedKeys()` and checking `keys.next()` before `getXxx(...)`.
3. **Read with the right data type** for the key and never confuse the row count returned by `executeUpdate()` with the ID.
4. **Manage resources** with `try-with-resources`; do not use a `ResultSet` after its statement or connection is closed.
5. **Keep the same connection when operations share a transaction**, and report business success only after `commit()` succeeds.
6. **Verify driver differences** when reading multiple keys, batches, or multiple auto-generated columns.

### Hands-On Practice

Create a `books` table with an auto-generated `id` and columns `title` and `author`. Write a method `long createBook(DataSource dataSource, String title, String author)` using a parameterized `PreparedStatement`, verify exactly one row was inserted, and return the key via `getGeneratedKeys()`. Then try two changes: (a) remove `RETURN_GENERATED_KEYS`, and (b) change the key type to a non-integer type. Observe what the driver returns and adjust key reading accordingly. If experimenting with batches, verify key count and ordering rather than relying on assumptions.

**Conclusion:** `getGeneratedKeys()` connects the **Create** operation of CRUD with subsequent operations that require the primary key. Reliable JDBC code requests keys properly, handles `ResultSet` carefully, reads the right data type, and manages transactions in line with business requirements.
