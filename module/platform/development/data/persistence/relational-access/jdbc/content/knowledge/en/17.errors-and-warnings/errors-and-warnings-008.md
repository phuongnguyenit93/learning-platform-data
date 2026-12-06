# Reading `SQLWarning` on `Connection`, `Statement`, and `ResultSet` in JDBC

In the **Errors and Warnings** chapter, a JDBC operation can complete successfully while the driver or database still wants to report something worth noting: truncated data, limited type conversion, a setting not applied as expected, or a DBMS-specific notice. If a Java application only catches `SQLException`, this information can be missed.

JDBC provides `java.sql.SQLWarning` along with `getWarnings()` on **`Connection`, `Statement`, and `ResultSet`**. Each object manages its own warning chain, with different automatic clearing times. This lesson covers reading from the right scope, traversing the full chain, not missing warnings while advancing a `ResultSet` cursor, distinguishing warnings from errors, and integrating warning observation into CRUD operations using `DataSource`, `PreparedStatement`, and `ResultSet`.

## 1. What Is `SQLWarning`?

`SQLWarning` inherits from `SQLException` but is used by JDBC to represent **warnings that do not prevent an operation from completing normally**. Normally, JDBC does not throw `SQLWarning` as an exception for a successful operation; the application must **proactively query warnings** on the relevant object.

Conceptual diagram:

```text
PreparedStatement.executeUpdate()
             |
       +-----+--------------------+
       |                          |
   Succeeded                 SQLException
       |                          |
       v                          v
    update count           error/transaction handling
       |
       v
  statement.getWarnings()
       |
  null or SQLWarning chain
```

A successful `INSERT` or `SELECT` **does not mean** `getWarnings() == null`. Conversely, `getWarnings() == null` only indicates the object currently has no retrievable warnings in its chain; it **does not prove** every conversion, optimization, or business check was flawless.

Three commonly useful details on each `SQLWarning`:

| Method | Content | How to Use |
| --- | --- | --- |
| `getMessage()` | Warning description provided by driver/DB | Read for diagnostics; control sensitive data when logging |
| `getSQLState()` | SQLState code, may be `null` | Identify issue category per standards and DB documentation |
| `getErrorCode()` | Vendor-specific error/warning code | Cross-reference driver/DB docs, usually alongside name and version |

In SQLState conventions, code classes starting with `01` usually indicate *warnings*, such as `01004` relating to data truncation. However, do not assume every driver supplies this code or always classifies identically; check both the message and documentation of the database in use.

## 2. Three Places Where Warnings Are Stored and Their Lifecycles

JDBC allows reading warnings from three types of objects:

| Object | Method | Warnings Typically Relate To | When the Warning Chain Risks Being Lost |
| --- | --- | --- | --- |
| `Connection` | `connection.getWarnings()` | Connection, session, or operations with connection-scoped warnings | JDBC describes the chain as cleared when a new transaction starts; can call `clearWarnings()` explicitly |
| `Statement` / `PreparedStatement` | `statement.getWarnings()` | SQL execution of the statement | Cleared when the statement is executed or re-executed |
| `ResultSet` | `resultSet.getWarnings()` | Reading rows, columns, and result conversions | Cleared when reading a new row |

`PreparedStatement` extends the `Statement` interface, so `getWarnings()` and `clearWarnings()` can be called directly on `PreparedStatement`.

**Most important point:** No single `connection.getWarnings()` call automatically aggregates all warnings raised on `PreparedStatement` and `ResultSet` objects belonging to that connection. You must check **each relevant object at the appropriate time**.

For queries, suggested timing is:

```text
Connection open
    |
    v
PreparedStatement.executeQuery()
    |--> Read Statement.getWarnings() after execute
    v
ResultSet
    |--> getWarnings() before reading first row if needed
    |--> next() -> read columns -> getWarnings() for current row
    |--> next() -> read columns -> getWarnings() for next row
    v
Read Connection.getWarnings() before closing
    |
    v
Close ResultSet / Statement / Connection
```

After closing a `Connection`, `Statement`, or `ResultSet`, querying warnings is no longer valid; the call may throw `SQLException`. Therefore, do not wait until after exiting `try-with-resources` to call `getWarnings()`.

## 3. Reading the Entire Warning Chain

`getWarnings()` returns the **first warning** or `null`. When multiple warnings exist, they are linked via `SQLWarning.getNextWarning()`. Printing only the first warning misses subsequent warnings.

```java
import java.sql.SQLWarning;

public final class JdbcWarningPrinter {
    private JdbcWarningPrinter() {}

    public static void printWarnings(String source, SQLWarning first) {
        int ordinal = 0;
        for (SQLWarning warning = first;
             warning != null;
             warning = warning.getNextWarning()) {
            ordinal++;
            System.out.printf(
                    "[%s] warning #%d: SQLState=%s, vendorCode=%d, message=%s%n",
                    source,
                    ordinal,
                    warning.getSQLState(),
                    warning.getErrorCode(),
                    warning.getMessage());
        }
    }
}
```

Usage:

```java
JdbcWarningPrinter.printWarnings(
        "connection", connection.getWarnings());
JdbcWarningPrinter.printWarnings(
        "statement", statement.getWarnings());
JdbcWarningPrinter.printWarnings(
        "result set", resultSet.getWarnings());
```

The usage snippet above assumes all three variables point to **open JDBC objects**. If there are no warnings, `first == null` and the loop executes zero times.

**Distinguish the chains:** `SQLWarning.getNextWarning()` is the typed way to traverse warnings. `SQLException.getNextException()` is the way to traverse the SQL exception chain when an operation fails. Because `SQLWarning` inherits from `SQLException`, the two concepts share a Java type relationship, yet applications should traverse the **warning chain** and **exception chain** in their respective contexts.

Example inspecting exceptions separately:

```java
try {
    statement.executeUpdate();
} catch (java.sql.SQLException first) {
    for (java.sql.SQLException error = first;
         error != null;
         error = error.getNextException()) {
        System.err.printf(
                "SQLState=%s, code=%d, message=%s%n",
                error.getSQLState(),
                error.getErrorCode(),
                error.getMessage());
    }
    throw first;
}
```

If `executeUpdate()` threw `SQLException`, do not treat retrieving warnings as a substitute for error handling and rollback. When a write step in a transaction fails, the transaction-owning layer must decide whether to `rollback()`, retry, or propagate the error outward.

## 4. Complete Example: Multi-Row Query Reading Warnings at the Right Time

Suppose there is a table:

```sql
CREATE TABLE customer (
    id    BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
```

The following repository reads a list of emails using parameterized SQL. It checks warnings on `PreparedStatement` right after `executeQuery()`, and checks `ResultSet` **after reading each row's values**, before the next `next()` call:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLWarning;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class CustomerQueryRepository {
    private final DataSource dataSource;

    public CustomerQueryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<String> findEmailsFromId(long minId) throws SQLException {
        String sql =
                "SELECT email FROM customer WHERE id >= ? ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, minId);

            List<String> emails = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                logWarnings("PreparedStatement after executeQuery",
                        ps.getWarnings());
                logWarnings("ResultSet after executeQuery",
                        rs.getWarnings());

                int rowNumber = 0;
                while (rs.next()) {
                    rowNumber++;
                    String email = rs.getString("email");
                    emails.add(email);

                    // Must read before next() advances to the following row.
                    logWarnings("ResultSet row " + rowNumber,
                            rs.getWarnings());
                }
            }

            // Read before closing Connection; depending on driver, connection-level
            // warnings may differ from Statement warnings.
            logWarnings("Connection", connection.getWarnings());
            return emails;
        }
    }

    private static void logWarnings(String scope, SQLWarning first) {
        for (SQLWarning warning = first;
             warning != null;
             warning = warning.getNextWarning()) {
            System.out.printf(
                    "%s: state=%s, vendorCode=%d, detail=%s%n",
                    scope,
                    warning.getSQLState(),
                    warning.getErrorCode(),
                    warning.getMessage());
        }
    }
}
```

The example uses only standard JDBC APIs and core Java. `DataSource` provides the connection, `PreparedStatement` passes `minId` via `setLong`, `ResultSet` reads data, and `try-with-resources` closes objects in proper order.

Because `ResultSet` warnings can be cleared when reading a new row, calling `rs.getWarnings()` **only once after iterating through all rows** risks missing warnings raised on earlier rows. Similarly, if re-executing the same `PreparedStatement`, read warnings from the previous execution **before the next `execute...()` call**.

In production environments, replace `System.out.printf` with controlled logging/monitoring. Driver messages may contain SQL statements, data values, or system details; avoid exposing personal data, login parameters, and sensitive information.

## 5. Checking Warnings After Write Operations

`INSERT`, `UPDATE`, and `DELETE` operations usually use `executeUpdate()`. Some drivers may return the expected update count while still attaching warnings to the statement:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public void updateEmail(DataSource dataSource, long customerId, String newEmail)
        throws SQLException {
    String sql = "UPDATE customer SET email = ? WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, newEmail);
        statement.setLong(2, customerId);

        int updatedRows = statement.executeUpdate();
        JdbcWarningPrinter.printWarnings(
                "UPDATE statement", statement.getWarnings());
        JdbcWarningPrinter.printWarnings(
                "UPDATE connection", connection.getWarnings());

        if (updatedRows != 1) {
            throw new SQLException(
                    "Update must affect exactly one row, actual: "
                    + updatedRows);
        }
    }
}
```

This is a **method example** that can be placed inside a Java class; `JdbcWarningPrinter` is the utility class defined in section 3. The example assumes `DataSource` supplies a fresh connection with `autoCommit=true` and expects exactly one row updated.

**Update count and warning are two independent pieces of information:**

- `executeUpdate()` returns the affected row count per JDBC contract and how the DB/driver interprets the statement.
- `getWarnings()` returns warnings that did not cause `executeUpdate()` to fail along the normal exception path.
- `updatedRows == 1` does not automatically guarantee the written value is **business-correct**, was not unexpectedly truncated/normalized, or satisfies all application constraints.

If the application must **halt the transaction when a severe warning occurs**, define a warning evaluation policy and check it **before `commit()`** in an application-owned transaction. You cannot rely on warnings to automatically roll back an operation that already ran under `autoCommit=true`.

## 6. What Is `clearWarnings()` Used For?

Each of the three JDBC object types provides `clearWarnings()` to **clear the current warning chain on that object**:

```java
SQLWarning current = statement.getWarnings();
JdbcWarningPrinter.printWarnings("before clear", current);

statement.clearWarnings(); // Clear warnings attached to statement.
SQLWarning afterClear = statement.getWarnings(); // Normally null.
```

Similarly, you can call `connection.clearWarnings()` and `resultSet.clearWarnings()` while they remain open. Clearing warnings on `Statement` **does not mean** clearing warnings on `Connection` or `ResultSet`.

Distinguish clearly:

- **Reading:** `getWarnings()` does not imply acknowledgment and should not be treated as auto-clearing warnings.
- **Intentional clearing:** `clearWarnings()` only clears diagnostic information; it does not fix data, roll back, commit, or restore a lossy conversion.
- **Lifecycle auto-clearing:** JDBC states that `Statement` warnings are cleared on statement re-execution, `ResultSet` warnings are cleared when reading a new row, and `Connection` warnings are cleared when a new transaction begins.
- **Closed objects:** do not wait until `try-with-resources` has closed resources to call `getWarnings()` or `clearWarnings()`.

A read-then-clear pattern avoids duplicate logging:

```java
JdbcWarningPrinter.printWarnings("statement", statement.getWarnings());
statement.clearWarnings();
```

Clear only after processing or forwarding warnings to the appropriate diagnostic layer. In applications using connection pools or framework transaction managers, do not arbitrarily clear warnings on a connection owned by another layer if doing so causes monitoring layers to miss information.

## 7. Notable Warnings and Differences Across Drivers

### Data Truncation Warnings

`java.sql.DataTruncation` is a subclass of `SQLWarning` providing details about data truncation:

```java
import java.sql.DataTruncation;
import java.sql.SQLWarning;

for (SQLWarning warning = statement.getWarnings();
     warning != null;
     warning = warning.getNextWarning()) {
    if (warning instanceof DataTruncation) {
        DataTruncation truncated = (DataTruncation) warning;
        System.err.printf(
                "Truncation: index=%d, dataSize=%d, transferSize=%d%n",
                truncated.getIndex(),
                truncated.getDataSize(),
                truncated.getTransferSize());
    }
}
```

Fields of `DataTruncation` describe the relevant index and data lengths before/after conversion per the JDBC contract. Not every case of data truncation is returned by drivers as a `DataTruncation` accessible via `getWarnings()`: depending on read/write direction, the DB may **throw an exception** or apply DB-specific SQL rules. Thus, inspect exceptions, column constraints, parameter types, and driver behavior alike.

### How Should Warning Categories Be Handled?

| Observed Warning Type | Suggested Action |
| --- | --- |
| Truncation, precision loss, or type conversion | Verify before/after data; consider treating as a business error and rolling back if still inside a transaction |
| Syntax, compatibility, or DB feature warnings | Cross-reference driver/DB docs; review SQL and versions |
| Configuration or optimization warnings | Record alongside environment details, measure real performance if needed |
| Unclear vendor-specific messages | Save SQLState, vendor code, driver version; investigate before automatically ignoring or retrying |

Do not hardcode a rule like "always roll back on any `SQLWarning`." Some warnings are purely informational; others directly affect correctness. **Handling policy must depend on warning category and business requirements.**

Drivers and DBs may also omit certain server messages through JDBC or attach a warning to a different scope than expected. Therefore, warning capture implementations must be tested with the exact driver version, DB, and SQL queries, rather than relying on an assumption that all environments emit warnings identically.

## 8. Common Mistakes When Working with `SQLWarning`

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching only `SQLException` and never calling `getWarnings()` | Misses warnings when operations still succeed | Check warnings at meaningful points |
| Calling only `connection.getWarnings()` | Misses warnings specific to `PreparedStatement` or `ResultSet` | Read each relevant scope |
| Inspecting only the first warning | Misses subsequent warnings in the chain | Traverse `getNextWarning()` until `null` |
| Reading `ResultSet` warnings after calling `next()` to a new row | Previous row's warnings may already be cleared | Read after getters for the **current row** |
| Re-executing statement before reading warnings | Warning chain from previous run may be lost | Read right after `executeQuery/executeUpdate/execute` |
| Calling `getWarnings()` after resource close | May throw `SQLException` | Read inside `try-with-resources` while object is still open |
| Calling `clearWarnings()` to "fix an error" | Only deletes info, does not repair data | Classify and handle cause before clearing |
| Using only `getMessage()` string to branch business logic | Message wording can change by driver/version/locale | Check SQLState, vendor code, warning type, context |
| Logging raw warning messages to public logs | Can expose SQL or sensitive data | Restrict log access, mask data needing protection |
| Assuming no warnings means no data loss | Driver may not emit every expected warning | Independently validate data, schema, and business rules |

## 9. Practice with `DataSource` and Two Query Types

Test against the database and driver your project uses:

1. **Set up environment:** Create the `customer(id, email)` table as shown; record DB/driver name and version from `Connection.getMetaData()` for comparison.
2. **Multi-row query:** Insert a few records and call `findEmailsFromId(...)`. Verify the call order of `getWarnings()` after `executeQuery()`, after reading each row, and before ending `try-with-resources`.
3. **Write operation:** Run an `UPDATE` with `PreparedStatement`, recording both `executeUpdate()` and the statement/connection warning chains. Check `SQLState` and `vendorCode` if present.
4. **Intentional warning clearing:** Read current warnings, call `clearWarnings()`, and observe the result. Remember the result may be `null` from the start if the DB emits no warnings.
5. **Test a warning-producing scenario:** Consult driver documentation to pick a safe scenario, such as a type conversion with warning or a query emitting a diagnostic notice. **Do not force real data truncation** merely to generate a warning. Some cases will throw `SQLException` instead of creating `SQLWarning`.
6. **Observe auto-clearing:** In an environment that emits warnings, inspect the difference before/after re-executing a statement, reading the next row, or starting a new transaction.
7. **Classification:** Determine which warnings only need logging and which must be treated as business errors requiring rollback before commit when the application manages transactions.

**Self-check:**

- Why does `executeUpdate()` returning `1` not mean the result is completely free of warnings?
- Why can calling only `connection.getWarnings()` still miss warnings from a `ResultSet`?
- When is a warning raised while reading the first row lost, even if `ResultSet` has not closed yet?
- In what usage scenarios do `SQLWarning.getNextWarning()` and `SQLException.getNextException()` differ?
- Does `clearWarnings()` change an `INSERT` result or undo a transaction?
- Why can't you rely on a hardcoded SQLState/vendor code across all DB types?

**Remember:** In JDBC, warnings can exist even when an SQL statement succeeds. Read `getWarnings()` on the exact **`Connection`, `Statement`/`PreparedStatement`, or `ResultSet`** while the object is still open; traverse the entire chain via `getNextWarning()`; mind the auto-clearing lifecycle of each object. After observing them, classify warnings by business impact; `clearWarnings()` only clears diagnostic info and does not replace data validation or `SQLException` and transaction handling.
