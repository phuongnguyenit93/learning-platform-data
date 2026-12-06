# Requesting Specific Key Columns and Checking Driver Support in JDBC

In the **CRUD and Generated Keys** chapter, after executing an `INSERT`, a Java application often needs the key of the newly created record to write child tables, return from an API, or continue a transaction. For example, after creating a customer, a service needs the database-generated `customer_id` instead of computing an ID itself via `MAX(id) + 1`.

JDBC supports retrieving generated keys through `Statement.getGeneratedKeys()`. An easily overlooked detail is **how keys are requested when creating the `Statement`**: the application can request keys generally via `Statement.RETURN_GENERATED_KEYS` or specify the **column names** or **column indexes** to return. However, actual behavior depends on the **JDBC driver**, **key generation type**, **database**, and **SQL statement**.

This lesson walks through choosing `Connection.prepareStatement(...)` overloads, using `DatabaseMetaData.supportsGetGeneratedKeys()`, reading the key-bearing `ResultSet`, and handling cases where drivers offer incomplete support. These techniques fit into a parameterized CRUD workflow using `DataSource`, `PreparedStatement`, and JDBC connection/transaction management.

## 1. What Is a Generated Key and Why Request It Properly?

A **generated key** is a value created or captured by the database or a driver mechanism during a write operation—typically an `IDENTITY`, `AUTO_INCREMENT`, or sequence/default-populated primary key column. How keys are generated, whether values can be returned, and the corresponding SQL types are specific to each DBMS.

Suppose we have an illustrative table:

```sql
CREATE TABLE customer (
    id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);
```

`GENERATED ALWAYS AS IDENTITY` follows standard SQL syntax used by some database systems; when using MySQL, SQLite, or other DB versions, adjust the auto-generated key declaration to the corresponding syntax.

Desired flow:

```text
Java: INSERT INTO customer (email) VALUES (?)
  └─ PreparedStatement.executeUpdate()
       └─ Database generates customer.id
            └─ PreparedStatement.getGeneratedKeys()
                 └─ ResultSet containing keys returned by the driver
                      └─ Java uses id for the next step
```

Do not obtain keys with `SELECT MAX(id)` or assume a new key always equals the previous key plus one: concurrent transactions may write simultaneously, sequences may skip values, and keys are not guaranteed to be contiguous.

## 2. Three Ways to Request Key Columns When Creating `PreparedStatement`

### Option 1: Request Generated Keys Generally

```java
String sql = "INSERT INTO customer (email) VALUES (?)";

try (PreparedStatement statement = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {
    statement.setString(1, "mai@example.com");
    statement.executeUpdate();
    try (ResultSet keys = statement.getGeneratedKeys()) {
        // Read whatever keys the driver decides to return.
    }
}
```

`RETURN_GENERATED_KEYS` signals to the driver that the application wants generated keys back. It **does not specify which columns**. On many systems, the driver returns the auto-increment primary key column; however, never assume every driver returns the same column count, order, and names.

### Option 2: Request by **Column Name** — Preferred When the Key Name Is Known

```java
String sql = "INSERT INTO customer (email) VALUES (?)";

try (PreparedStatement statement = connection.prepareStatement(
        sql, new String[] {"id"})) {
    statement.setString(1, "mai@example.com");
    statement.executeUpdate();
    try (ResultSet keys = statement.getGeneratedKeys()) {
        // The driver is asked to return the id column.
    }
}
```

The `prepareStatement(String sql, String[] columnNames)` overload specifies the column names the application wishes to receive after `INSERT`. This option is readable and less dependent on physical column order when the schema changes.

If the DB generates both `id` and a public code such as `public_code`, you can try:

```java
PreparedStatement statement = connection.prepareStatement(
        sql, new String[] {"id", "public_code"});
```

**Prerequisite:** The `public_code` column must actually exist and be populated by the database, and the driver must support returning the requested columns. Not every driver supports multi-column lists or returns them with the expected labels and order. Verify the result against the actual DB.

### Option 3: Request by **Column Index**

```java
try (PreparedStatement statement = connection.prepareStatement(
        sql, new int[] {1})) {
    statement.setString(1, "mai@example.com");
    statement.executeUpdate();
    try (ResultSet keys = statement.getGeneratedKeys()) {
        // Requests column at position 1 of the target table.
    }
}
```

The `prepareStatement(String sql, int[] columnIndexes)` overload specifies the column positions to return, **not** the positions of `?` markers in the SQL string. Indexes are **1-based**. For instance, in table `customer(id, email)`, column `id` is at position 1, even though the sole `?` placeholder holds the value for `email`.

If column order changes during schema evolution, using indexes can end up pointing to a different column. Therefore, when a driver supports both, **requesting by column name is usually easier to maintain**.

| Statement Creation | Specificity | When to Use |
| --- | --- | --- |
| `prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)` | Asks driver to return default generated keys | When only a standard identity key is needed and behavior is verified |
| `prepareStatement(sql, new String[] {"id"})` | Requests column named `id` | When you want explicit clarity about which key column to read |
| `prepareStatement(sql, new int[] {1})` | Requests column at index 1 | When the driver supports it and schema layout is tightly controlled |

JDBC also has `Statement.executeUpdate(sql, Statement.RETURN_GENERATED_KEYS)` and corresponding overloads taking column names or indexes. For CRUD applications handling external input, use `PreparedStatement` and `?` parameters to avoid concatenating user values into SQL.

## 3. Checking Support via `DatabaseMetaData`

Before relying on generated-key retrieval, you can check:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public static boolean supportsGeneratedKeys(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData metaData = connection.getMetaData();
        return metaData.supportsGetGeneratedKeys();
    }
}
```

- `true`: the driver declares support for retrieving generated keys.
- `false`: do not rely on `getGeneratedKeys()` for this workflow; find another mechanism supported by the DB.
- The call can throw `SQLException` if metadata cannot be fetched or the connection encounters an error.

**Limitations of this check:** `supportsGetGeneratedKeys()` only reports the feature **in general**; it does not prove that the driver supports every `columnNames`/`columnIndexes` overload, every key type, multiple columns, or a specific `INSERT` statement. Even when returning `true`, a driver can still throw `SQLFeatureNotSupportedException` or return unexpected results for a particular case. Hence, verify further with an actual write/read test in a test environment.

For diagnostics, you can inspect driver metadata:

```java
DatabaseMetaData meta = connection.getMetaData();
System.out.println(meta.getDriverName());
System.out.println(meta.getDriverVersion());
System.out.println(meta.getDatabaseProductName());
System.out.println(meta.getDatabaseProductVersion());
```

This information helps when behavior differs between development, testing, and production environments.

## 4. Complete Example: Creating a Customer and Receiving `id` Specifically

The following example uses `DataSource` to manage connections, `PreparedStatement` to pass `email` as a parameter, and requests the **`id` column by name**:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long createCustomer(String email) throws SQLException {
        String sql = "INSERT INTO customer (email) VALUES (?)";

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            if (!meta.supportsGetGeneratedKeys()) {
                throw new SQLFeatureNotSupportedException(
                        "Driver does not support retrieving generated keys");
            }

            try (PreparedStatement statement =
                    connection.prepareStatement(sql, new String[] {"id"})) {
                statement.setString(1, email);

                int affectedRows = statement.executeUpdate();
                if (affectedRows != 1) {
                    throw new SQLException(
                            "INSERT must affect exactly one row: " + affectedRows);
                }

                try (ResultSet keys = statement.getGeneratedKeys()) {
                    if (!keys.next()) {
                        throw new SQLException(
                                "INSERT ran but driver did not return key id");
                    }

                    long generatedId = keys.getLong(1);
                    if (keys.wasNull()) {
                        throw new SQLException("Returned key id is NULL");
                    }
                    return generatedId;
                }
            }
        }
    }
}
```

The example assumes **the `id` key is `BIGINT`, the driver supports requesting columns by name, and the single key column is returned at position 1 of the `ResultSet`**. Reading `getLong(1)` avoids depending on whether the driver labels the column `id` or a generic name, though you must still verify the exact result structure; drivers might not preserve requested order. If the key is a `UUID` or a `DECIMAL` exceeding `long` range, use an appropriate getter such as `getObject`, and verify the mapping with the driver.

**Transaction note:** This simple example uses the connection's default `autoCommit` mode. If `executeUpdate()` succeeds yet `getGeneratedKeys()` returns no key, the record **may already be committed**; immediately retrying the operation can create duplicate data. When creating a record and retrieving its key must be a single unit of work, structure them inside a transaction owned by the business layer, calling `commit` only after verifying the key and `rollback` on failure; do not arbitrarily alter the transaction mode of an externally managed connection.

If the application also creates orders or child table rows based on `generatedId`, related writes should share the same transaction to avoid creating only the parent record.

## 5. Reading and Confirming the Key `ResultSet` Structure

`getGeneratedKeys()` returns a `ResultSet`. Do not assume simply calling `getLong(1)` is always right:

1. Check `keys.next()` before reading any value. The `ResultSet` could be empty.
2. Confirm the actual column count and data types with `ResultSetMetaData` when testing a new driver or requesting multiple columns.
3. If only one `id` key is needed, read the column using a verified index or label; check `wasNull()` when using primitive getters.
4. Close `ResultSet` before closing `PreparedStatement`; `try-with-resources` handles this ordering.

You can print metadata during testing:

```java
import java.sql.ResultSetMetaData;

try (ResultSet keys = statement.getGeneratedKeys()) {
    ResultSetMetaData metadata = keys.getMetaData();
    int columns = metadata.getColumnCount();

    for (int i = 1; i <= columns; i++) {
        System.out.printf(
                "Column %d: label=%s, type=%s%n",
                i,
                metadata.getColumnLabel(i),
                metadata.getColumnTypeName(i));
    }

    while (keys.next()) {
        for (int i = 1; i <= columns; i++) {
            System.out.printf("%s = %s%n",
                    metadata.getColumnLabel(i), keys.getObject(i));
        }
    }
}
```

This is diagnostic code run using `statement` after executing `INSERT`, suitable for development environments. In production, avoid logging keys or sensitive data unnecessarily.

When requesting two columns, such as `{"id", "public_code"}`, verify:

- Does the driver actually return both columns, or only the default identity key?
- Do the returned column labels and order match the requested list?
- Are multiple rows returned for a single operation, and does row order clearly correspond to the `INSERT` rows?

Without a concrete driver guarantee, do not map multiple columns based solely on **expected** order.

## 6. How to Handle Incomplete Driver Support

Cases to distinguish:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `supportsGetGeneratedKeys() == false` | Driver declares no support for the feature | Use a DB-specific mechanism or upgrade the driver after verification |
| `prepareStatement(sql, new String[]{"id"})` throws `SQLFeatureNotSupportedException` | Driver does not support the column-name overload | Check `RETURN_GENERATED_KEYS` or `columnIndexes` on that driver; use a tested approach |
| `getGeneratedKeys()` throws `SQLException` | Driver error, invalid invocation, or unsupported DB situation | Inspect `SQLState`, vendor error code, and driver documentation |
| `getGeneratedKeys()` returns an empty `ResultSet` | Keys not requested, SQL generates no key, or driver does not return it | Check statement preparation, table definition, and `INSERT` operation |
| Received one key when application requested two columns | Driver returns only a subset or uses another mechanism | Inspect metadata; adjust reading strategy rather than guessing missing columns |
| Received wrong type or label | DB key differs from Java type or driver sets custom label | Inspect `ResultSetMetaData` and map the actual type |

To distinguish feature-unsupported errors from other SQL errors, you can catch `SQLFeatureNotSupportedException` explicitly:

```java
try (PreparedStatement statement =
        connection.prepareStatement(sql, new String[] {"id"})) {
    // Bind parameters, executeUpdate(), getGeneratedKeys()...
} catch (SQLFeatureNotSupportedException unsupported) {
    // Fall back to a solution verified valid for the current DB/driver.
    throw unsupported;
}
```

This example catches the error and **explicitly rethrows it to the caller**; a fallback branch is safe only when you know the `INSERT` has not executed yet. If the error occurs **after** `INSERT` wrote data, never blindly re-run `INSERT`. Structure an appropriate transaction to control this case.

Some DBs support dedicated syntax for returning newly written data, for example in PostgreSQL:

```sql
INSERT INTO customer (email)
VALUES (?)
RETURNING id
```

With this syntax, you can use `PreparedStatement.executeQuery()` to read `id` directly from the `ResultSet` if supported by the driver and DB. This is **DBMS-specific SQL**, not syntax usable verbatim across all DBs. Choose it only after confirming your target DB and project compatibility strategy.

## 7. Considerations in CRUD, Batches, and Transactions

### One `INSERT`, One Row

For creating a single record with a normal `INSERT`, the expected outcome is **one affected row and one key**. However, you cannot infer the number of returned keys solely from `executeUpdate()` without checking the `ResultSet`. Keys may be generated via sequences, triggers, or different defaults depending on the DB.

### Multi-Row `INSERT` and Batching

`PreparedStatement.addBatch()` / `executeBatch()` reduce round-trips to the DB. Yet JDBC does not guarantee that every driver returns full generated keys in **1-to-1 input mapping order** when running batches or multi-row `INSERT`s. Some drivers require connection options or have feature limitations.

If you need to pair each Java object accurately with its new key:

- Test `executeBatch()` and `getGeneratedKeys()` behavior on the exact DB and driver version.
- Verify key count, key type, and order, including when part of a batch fails.
- If the driver does not guarantee mapping, perform individual `INSERT`s within a transaction or use a verified DB-specific key-returning syntax.

### Transactions and Concurrency

Reading the key from `getGeneratedKeys()` on the **same statement just executed** typically avoids unsafe global key queries when other connections are writing. Still, the application must handle transactions properly: `commit` only when all related operations succeed, and `rollback` on failure. Never reuse closed `PreparedStatement`/`ResultSet` objects and never share JDBC connections across threads unless the connection management layer guarantees thread safety.

### Application-Specified Column Names

`String[] columnNames` are **column identifiers**, not `?` parameters or storage for user values. Pass only application-controlled column names, mindful of case sensitivity and quoted identifiers in your DB. Business data such as `email` must still go through `statement.setString(...)`.

## 8. Verified Practice Lab

Assume the application has the `customer` table and auto-generated `id` column from the example. Perform in order:

1. Check `connection.getMetaData().supportsGetGeneratedKeys()`; record driver name and version for diagnostics.
2. Insert a customer using `prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)`, read the key, and verify the record using `SELECT id, email FROM customer WHERE id = ?`.
3. Repeat with `prepareStatement(sql, new String[]{"id"})`; compare column count, labels, and types from `getGeneratedKeys().getMetaData()`.
4. Repeat with `prepareStatement(sql, new int[]{1})`, checking whether the driver supports it and returns `id` properly.
5. Try a nonexistent column name in a test environment to observe when and what kind of error is raised. Never retry an `INSERT` without knowing whether the previous attempt succeeded.
6. If creating multiple records, test `executeBatch()` with generated keys; use the results for business mapping only after verifying count and order on your real driver.

**Self-check questions:** Why is `supportsGetGeneratedKeys() == true` still insufficient to guarantee `new String[]{"id", "public_code"}` works? Why can a key-reading error after a successful `INSERT` not always be resolved by re-running `INSERT`?

## 9. Summary of Project Choices

- **Need the default generated key:** use `Statement.RETURN_GENERATED_KEYS` once you know the driver returns the appropriate key.
- **Need to specify columns explicitly:** prefer `prepareStatement(sql, new String[]{"id"})` if supported by the driver; use `int[] columnIndexes` when justified and schema order is controlled.
- **Need to know driver support:** inspect `DatabaseMetaData.supportsGetGeneratedKeys()`, then test the full path `prepareStatement → executeUpdate → getGeneratedKeys`.
- **Need accuracy with real data:** check that `ResultSet` has rows, verify column count, order/labels, and key type; do not assume behavior from overload signatures.
- **Need safety with transactions and concurrency:** retrieve keys directly from the writing statement, use parameterized SQL, handle errors before committing, and avoid uncontrolled `INSERT` retries.

**Takeaway:** `getGeneratedKeys()` is the standard JDBC API for receiving generated keys, but **column specification support and result structure depend on the driver**. Simply requesting the right column is not enough; verify support, validate the returned result, and align transaction handling with real DB behavior.
