# Executing DDL and Checking Transaction Impact by DBMS

In the **SQL Execution** chapter, an easily misunderstood question is: **if an application calls `Connection.setAutoCommit(false)`, executes `CREATE TABLE` or `ALTER TABLE`, and then calls `rollback()`, will the database structure changes be undone?** The answer depends on the database management system (DBMS), the specific DDL statement, and the session configuration.

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases. JDBC allows sending schema-definition statements via `Statement` and `Connection`, but **does not enforce uniform transaction behavior for DDL across all DBMSs**. Therefore, you must understand implicit commits, DDL rollback capability, metadata exposed by the driver, and how to test on the target server before designing migrations or schema changes.

## 1. What Is DDL, and Why Does It Affect Transactions?

**DDL (Data Definition Language)** is the group of SQL statements that define or alter data structures. Common statements include:

| Statement | Purpose | Example |
|---|---|---|
| `CREATE TABLE` | Create a table | `CREATE TABLE ...` |
| `ALTER TABLE` | Add, modify, or drop columns/constraints | `ALTER TABLE ... ADD ...` |
| `DROP TABLE` | Delete a table and its definition | `DROP TABLE ...` |
| `CREATE INDEX` | Create an index | `CREATE INDEX ... ON ...` |
| `DROP INDEX` | Drop an index | DBMS-dependent syntax |
| `CREATE VIEW` / `DROP VIEW` | Create/drop a view | `CREATE VIEW ... AS SELECT ...` |

DDL example:

```sql
CREATE TABLE inventory_items (
    item_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL
);

ALTER TABLE inventory_items ADD note VARCHAR(100);
```

By contrast, **DML (Data Manipulation Language)** normally refers to `INSERT`, `UPDATE`, and `DELETE`—operations that modify data rows. DDL can alter *schemas*, reference privileges, indexes, or DBMS-managed resources, so some database systems enforce different commit rules for DDL than for DML.

A DDL change does not affect only the application running the statement: it can force concurrent queries to wait on metadata locks, alter how the optimizer picks execution plans, or cause other applications to no longer find columns or tables as before.

## 2. Three Concepts to Distinguish: Commit, Rollback, and Atomic DDL

A **transaction** is a unit of work that the DBMS confirms with `COMMIT` or undoes with `ROLLBACK` as supported by the system. In JDBC, a typical DML flow looks like:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (Statement statement = connection.createStatement()) {
        statement.executeUpdate(
                "UPDATE inventory_items SET quantity = quantity + 1 WHERE item_id = 1");
    }

    connection.commit();
}
```

The snippet above illustrates only the success path; production code needs rollback on error, connection configuration management, and resource cleanup. When adding DDL to the same transaction, consider:

1. **Transactional DDL**: DDL executes as part of a transaction and can be rolled back together with earlier operations if supported by the DBMS/statement.
2. **Implicit commit**: The DBMS may automatically commit when executing DDL, even if Java code called `setAutoCommit(false)`. Some DBMSs commit **before** processing DDL, and in some cases also commit after DDL succeeds.
3. **Atomic DDL**: a DDL operation is guaranteed to remain consistent upon completion or server crash; this **does not mean** the user can call `ROLLBACK` to undo DDL along with a DML transaction.

For example, a DBMS may provide **atomic DDL** to recover consistent state after a crash, yet still have `ALTER TABLE` end a transaction and make it un-rollbackable via `Connection.rollback()`. Never use these two concepts interchangeably.

### 2.1. Is Disabling Auto-Commit Enough?

`connection.setAutoCommit(false)` instructs JDBC to manage transactions manually. This call is necessary to group multiple DML statements into one transaction, but **cannot override the implicit commit rules performed by the DBMS when encountering DDL**.

In particular, turning auto-commit back from `false` to `true` can cause the current transaction to be committed per the JDBC contract. Therefore, do not call `setAutoCommit(true)` before confirming the transaction has finished via a successful `commit()` or `rollback()`.

## 3. DDL Behavior Across Common DBMSs

The table below describes **typical tendencies**, not a guarantee for every command, version, or driver. Statements such as creating databases, modifying certain server-level properties, concurrent index operations, and DDL on special objects may have exceptions.

| DBMS | DDL in a Manual Transaction | What to Check |
|---|---|---|
| **PostgreSQL** | Many standard `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE` statements can be rolled back inside a transaction | `CREATE DATABASE` and `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block; check each command's requirements |
| **MySQL (InnoDB)** | Many DDL statements typically cause an implicit commit, so `rollback()` does not undo successful schema changes | Do not confuse MySQL's atomic DDL with transactional DDL; check special cases such as temporary tables |
| **Oracle Database** | Many DDL statements perform an implicit commit beforehand, and commit after DDL succeeds | A failing DDL can still leave earlier DML committed; check DDL type and transaction state |
| **Microsoft SQL Server** | Many standard DDL operations support transactions and rollback | Certain operations, such as changing database-level properties or specialized operations, are restricted in explicit transactions |
| **SQLite** | Standard DDL can be rolled back when inside an explicit transaction | `VACUUM` has its own restrictions and cannot run inside an active transaction |
| **H2 and other DBMSs** | Varies by specific statement and version | Read the documentation and test the exact DDL statement |

### 3.1. PostgreSQL: Many DDL Statements Can Roll Back

An illustrative example when running in PostgreSQL:

```sql
BEGIN;

CREATE TABLE demo_schema_rollback (
    id INTEGER PRIMARY KEY
);

ROLLBACK;

-- The newly created table does not exist after rollback.
```

The strength here is that several schema changes can be organized into a single transactional unit. However, do not conclude that **all** DDL operations or migration tools can run inside a transaction. For example, `CREATE INDEX CONCURRENTLY` is designed to reduce locking when creating indexes and has a rule prohibiting execution inside a transaction block.

If an SQL statement in a PostgreSQL transaction fails, the transaction can enter an aborted state and reject subsequent commands until rolled back (or handled via an appropriate savepoint). This must be considered when an application tries multiple consecutive DDL statements.

### 3.2. MySQL: Implicit Commit for Many DDL Statements

Suppose the `orders` table already exists and uses a transaction-supporting engine:

```sql
START TRANSACTION;

INSERT INTO orders (order_id, status) VALUES (101, 'NEW');

-- Many MySQL ALTER TABLE operations perform an implicit commit.
ALTER TABLE orders ADD COLUMN internal_note VARCHAR(100);

ROLLBACK;
```

Depending on the situation and actual syntax, `ALTER TABLE` can **commit the preceding INSERT change**, while the schema change also persists after `ROLLBACK`. Therefore, avoid putting DDL statements in the middle of a DML transaction if the business logic expects the whole operation to be rollbackable.

One exception to note: operations on **temporary tables** such as `CREATE TEMPORARY TABLE` may not cause an implicit commit, yet creating/dropping a temporary table is not necessarily rollbackable either. This shows that "no implicit commit" and "rollbackable" are two separate conclusions.

### 3.3. Oracle: DDL Can Commit Work Before It

Oracle Database typically performs an implicit commit before many DDL statements; when the DDL succeeds, the system also commits afterward. Thus:

```sql
-- Conceptual example on Oracle, run only on a test schema.
INSERT INTO audit_example (id) VALUES (10);

ALTER TABLE audit_example ADD note VARCHAR2(50);

ROLLBACK;
```

If `audit_example` exists and `ALTER TABLE` executes as standard DDL, the `INSERT` change before the DDL may already have been committed, and the subsequent `ROLLBACK` can no longer undo that row. Depending on the case, even a failed DDL cannot restore the DML transaction that was committed beforehand.

Do not write logic like "try ALTER; if it fails, roll back all DML" as a guarantee on Oracle.

### 3.4. SQL Server and SQLite: Usually Rollbackable, with Exceptions

For many standard table operations, SQL Server and SQLite allow placing DDL inside an explicit transaction and rolling it back:

```sql
-- Illustrates the idea only; exact BEGIN/transaction syntax depends on the DBMS.
BEGIN TRANSACTION;

ALTER TABLE sample_items ADD extra_code INTEGER;

ROLLBACK;
```

However, some database administrative commands, maintenance tasks, or server-level changes are not permitted to run this way. Always check support for the **exact DDL statement** on the **exact version**.

## 4. Executing DDL in Java JDBC

JDBC provides methods such as `Statement.execute(String)`, `executeUpdate(String)`, and `executeLargeUpdate(String)`. DDL is SQL that does not return a typical row set; `Statement.execute(...)` is the general choice when you do not want to assume the SQL result type.

### 4.1. Example Sending `CREATE TABLE`

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import javax.sql.DataSource;

public final class DdlExample {
    public static void createProbeTable(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {

            // Run only on a test schema owned by the application.
            statement.execute(
                    "CREATE TABLE ddl_probe_example (id INTEGER PRIMARY KEY)");
        }
    }
}
```

The example assumes `DataSource` is configured and the `ddl_probe_example` table does not exist yet. On supporting DBMSs, `executeUpdate(...)` can be used for DDL; its return integer should not be interpreted as "number of data rows changed" in the same sense as `UPDATE`/`DELETE`. To verify whether the table actually exists, inspect metadata or run an appropriate query.

### 4.2. Why Not Use `PreparedStatement` to Bind a Table Name?

`PreparedStatement` uses `?` to bind **values**, not to substitute table names, column names, or SQL keywords:

```java
// Invalid: placeholders do not represent table names.
// PreparedStatement bad = connection.prepareStatement("CREATE TABLE ? (...)");

// For tests, use an application-generated and controlled table name.
String tableName = "ddl_probe_" + "a1b2c3d4";
String ddl = "CREATE TABLE " + tableName + " (id INTEGER PRIMARY KEY)";
```

When building dynamic SQL for identifiers, the application must **allowlist identifiers, validate DBMS naming rules, and quote identifiers using an appropriate mechanism**. Never concatenate user-supplied table or column names directly into DDL statements, as this can create SQL injection or operate on unintended objects.

## 5. Checking DDL Transaction Capabilities with `DatabaseMetaData`

JDBC provides `DatabaseMetaData` to query the driver about transaction capabilities. This is a useful starting point **before testing a DDL statement**:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DdlTransactionCapabilities {
    public static void print(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println("DBMS: "
                    + meta.getDatabaseProductName() + " "
                    + meta.getDatabaseProductVersion());
            System.out.println("Driver: " + meta.getDriverName()
                    + " " + meta.getDriverVersion());

            System.out.println("supportsTransactions: "
                    + meta.supportsTransactions());
            System.out.println("supportsDataDefinitionAndDataManipulationTransactions: "
                    + meta.supportsDataDefinitionAndDataManipulationTransactions());
            System.out.println("supportsDataManipulationTransactionsOnly: "
                    + meta.supportsDataManipulationTransactionsOnly());
            System.out.println("dataDefinitionCausesTransactionCommit: "
                    + meta.dataDefinitionCausesTransactionCommit());
            System.out.println("dataDefinitionIgnoredInTransactions: "
                    + meta.dataDefinitionIgnoredInTransactions());
        }
    }
}
```

Meaning of the methods:

| Method | Question Answered by the Driver |
|---|---|
| `supportsTransactions()` | Does the DBMS support transactions in general? |
| `supportsDataDefinitionAndDataManipulationTransactions()` | Does the DBMS support both DDL and DML inside a transaction? |
| `supportsDataManipulationTransactionsOnly()` | Is only DML supported in transactions, while DDL does not follow the same model? |
| `dataDefinitionCausesTransactionCommit()` | Does DDL executed inside a transaction cause the transaction to commit? |
| `dataDefinitionIgnoredInTransactions()` | Is DDL inside a transaction ignored by the DBMS? |

These methods describe capabilities **declared by the driver**. Do not infer that `true` means **every** DDL statement can be rolled back, or that `false` guarantees no DDL operation causes a commit. A database may distinguish `CREATE TABLE`, `ALTER TABLE`, `CREATE INDEX`, temporary-object DDL, and database-level operations. Always verify directly with a safe test for the specific DDL statements the application intends to run.

## 6. Controlled Experiment: DML → DDL → Rollback

To verify actual behavior on a DBMS, create a **dedicated test object**, run DML before DDL, roll back, and then check again **on a new connection**. Inspecting both types of changes helps distinguish implicit commits from transactional DDL.

### 6.1. Preparing the Scenario and Expected Outcomes

Run on a test database/schema using an account that only has privileges on the exercise objects:

1. Create a dedicated `ddl_probe_<code>` table with an `id` column, and commit the baseline using auto-commit.
2. Open **another connection**, calling `setAutoCommit(false)`.
3. `INSERT` a row with `id = 1` into the test table.
4. `ALTER TABLE` to add the column `extra_flag`.
5. Call `rollback()`.
6. Open a **new connection**, count rows with `id = 1`, and check whether `extra_flag` exists.
7. Clean up the exact test table created by the program.

```text
                  Test table created and committed first
                              |
                  BEGIN JDBC transaction
                              |
                    INSERT id = 1
                              |
                  ALTER TABLE ADD COLUMN
                              |
                         ROLLBACK
                              |
                 New connection checks:
                   - Is row id=1 still there?
                   - Is column extra_flag still there?
```

Common outcomes:

| Observation After Rollback | Interpretation |
|---|---|
| Row gone, column gone | Both DML and DDL were rolled back in the test scenario |
| Row present, column present | DDL may have caused an implicit commit; both earlier DML and the schema change persisted |
| Row gone, column present | The DBMS has specific DDL/transaction rules; consult documentation and the specific statement |
| DDL throws error | Cannot conclude from the test; inspect syntax, privileges, transaction restrictions, and connection state |

Note: DML may have been committed **before the DDL failed** in some DBMSs. When testing DDL failures, inspect the post-error state in the test schema; never assume calling rollback in Java always restores the initial state.

### 6.2. Practical Java Verification Program

The following example uses Java 11+, a JDBC driver on the runtime classpath, and three environment variables: `JDBC_URL`, `JDBC_USER`, `JDBC_PASSWORD`. It uses only standard DDL and builds the table name from program-generated data. **Do not run in production or schemas containing important data**.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

public final class DdlRollbackProbe {
    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + key);
        }
        return value;
    }

    private static Connection connect(String url, String user, String password)
            throws SQLException {
        return DriverManager.getConnection(url, user, password);
    }

    private static void runExperiment(
            String url, String user, String password, String table)
            throws SQLException {

        try (Connection connection = connect(url, user, password)) {
            boolean originalAutoCommit = connection.getAutoCommit();
            boolean transactionFinished = false;
            connection.setAutoCommit(false);

            try {
                try (Statement statement = connection.createStatement()) {
                    statement.executeUpdate(
                            "INSERT INTO " + table + " (id) VALUES (1)");

                    // Uses common ADD syntax; DBMS may require adjustment.
                    statement.execute(
                            "ALTER TABLE " + table
                                    + " ADD extra_flag INTEGER");
                }

                // Intentionally roll back to test DDL and DML undo capability.
                connection.rollback();
                transactionFinished = true;
            } catch (SQLException error) {
                try {
                    connection.rollback();
                    transactionFinished = true;
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Re-enable auto-commit only if the transaction finished safely.
                if (transactionFinished) {
                    connection.setAutoCommit(originalAutoCommit);
                }
            }
        }
    }

    private static void inspect(
            String url, String user, String password, String table)
            throws SQLException {

        // Use a new connection: inspect visible state after rollback.
        try (Connection connection = connect(url, user, password);
             Statement statement = connection.createStatement()) {

            try (ResultSet rows = statement.executeQuery(
                    "SELECT COUNT(*) FROM " + table + " WHERE id = 1")) {
                rows.next();
                System.out.println("Remaining id=1 rows: " + rows.getLong(1));
            }

            // SELECT returns zero rows, yet ResultSetMetaData still contains columns.
            try (ResultSet columns = statement.executeQuery(
                    "SELECT * FROM " + table + " WHERE 1 = 0")) {
                ResultSetMetaData meta = columns.getMetaData();
                boolean extraFlagPresent = false;
                for (int i = 1; i <= meta.getColumnCount(); i++) {
                    if ("extra_flag".equalsIgnoreCase(meta.getColumnName(i))) {
                        extraFlagPresent = true;
                    }
                }
                System.out.println("Column extra_flag still present: "
                        + extraFlagPresent);
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        String url = requireEnv("JDBC_URL");
        String user = requireEnv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (password == null) {
            throw new IllegalArgumentException("Missing JDBC_PASSWORD");
        }

        // Contains only lowercase letters, digits, and underscores;
        // short name for compatibility across DBMS identifier limits.
        String table = "ddl_probe_"
                + UUID.randomUUID().toString().replace("-", "").substring(0, 8);
        boolean created = false;

        try {
            try (Connection setup = connect(url, user, password);
                 Statement statement = setup.createStatement()) {
                setup.setAutoCommit(true); // Baseline takes effect before test.
                statement.execute(
                        "CREATE TABLE " + table
                                + " (id INTEGER PRIMARY KEY)");
                created = true;
            }

            runExperiment(url, user, password, table);
            inspect(url, user, password, table);
        } finally {
            // Delete only the object successfully created by this program.
            if (created) {
                try (Connection cleanup = connect(url, user, password);
                     Statement statement = cleanup.createStatement()) {
                    cleanup.setAutoCommit(true);
                    statement.execute("DROP TABLE " + table);
                } catch (SQLException cleanupError) {
                    System.err.println(
                            "Could not drop test table " + table + ": "
                                    + cleanupError.getMessage());
                }
            }
        }
    }
}
```

**How to read the test:**

- If the program prints `Remaining id=1 rows: 0` and `Column extra_flag still present: false`, the test indicates both DML and DDL were undone.
- If it prints `1` and `true`, a common explanation is that DDL caused an implicit commit, keeping the previously inserted data intact.
- If `ALTER TABLE` is disallowed inside a transaction or the syntax is unsupported, the program throws `SQLException` and skips the inspection step; adjust the test to the DBMS and check whether data could have been committed before the error.
- If cleanup fails, the message contains the **specific test table name** so the operator can remove it with appropriate privileges. The program never deletes any other table.

**Limitations of the program:** the test suits DBMSs supporting `CREATE TABLE`, `INSERT`, `ALTER TABLE ... ADD <column> <type>`, and `DROP TABLE` with the illustrated syntax; syntax, privileges, schema, or test object may need adjustment per DBMS. The result confirms **one specific operation on one DBMS version/configuration**, not a certification that all DDL statements share the same behavior.

The test account needs permissions to create, alter, and drop tables in a dedicated schema, avoiding table names that collide with important data. Do not expose `JDBC_PASSWORD` in commands or public logs. When working alongside production data services, use a staging/ephemeral database to avoid schema impacts and locks affecting real users.

## 7. Reading Results and Handling DDL Errors in JDBC

### 7.1. `execute()`, `executeUpdate()`, and Update Counts

`Statement.execute(sql)` returns `true` when the first result is a `ResultSet`; for standard DDL, the first result is normally not a dataset. `Statement.executeUpdate(sql)` is designed for DML and SQL that does not return a `ResultSet`, including some DDL, but the returned integer for DDL does not carry the same modified-row meaning as `UPDATE`.

```java
try (Statement statement = connection.createStatement()) {
    boolean hasResultSet =
            statement.execute("CREATE TABLE ddl_example (id INTEGER)");

    System.out.println("Has ResultSet: " + hasResultSet);
    System.out.println("Update count: " + statement.getUpdateCount());
}
```

If the API returns `0` or `-1` depending on execution mode, **do not use that value to conclude the table was created or rolled back successfully**. To verify structure, inspect `DatabaseMetaData.getTables(...)` / `getColumns(...)` or run a safe query on a new connection, paying attention to DBMS schema naming and case sensitivity.

### 7.2. Does a Failing DDL Roll Back Earlier DML?

No single rule applies everywhere. Some DBMSs may commit DML before attempting to run DDL; in that case, even if the DDL fails due to syntax or an already-existing object, calling `rollback()` after the error cannot undo the committed DML. Conversely, on a DBMS with transactional DDL, an error can require the transaction to roll back.

A reasonable Java error-handling pattern:

```java
try {
    // Send DDL under conditions verified for the DBMS.
    statement.execute(ddlSql);
    // If the DBMS supports transactions for DDL, commit as planned.
    connection.commit();
} catch (SQLException error) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        error.addSuppressed(rollbackError);
    }
    throw error;
}
```

This is a **JDBC error-handling pattern**, **not a guarantee that rollback takes effect for all DDL**. On DBMSs with implicit commit, the server's own behavior determines which changes were committed.

When analyzing errors, inspect `SQLException.getSQLState()`, `getErrorCode()`, and messages per vendor documentation. Do not log passwords, tokens, or sensitive information in error logs.

### 7.3. Metadata Does Not Replace Integration Tests

A driver may report general transaction support for DDL while a specific statement remains restricted. Behavior also depends on privileges, table engines, object types, operating modes, server versions, and migration tools.

Therefore, the best verification usually consists of **three layers of evidence**: JDBC metadata, official DBMS documentation for the running version, and a practical test on a test schema.

## 8. Designing Safe Migrations and Schema Changes

A migration may add columns, create indexes, migrate data, and then change constraints. You must know precisely which statements commit and which can roll back:

```text
Migration:
  1. ALTER TABLE add column
  2. UPDATE migrating data
  3. CREATE INDEX
  4. ALTER TABLE add constraint

Verify transaction boundaries for each step per DBMS.
```

Key principles:

1. **Identify the actual DBMS and version.** The same script may roll back completely on one DBMS while committing in stages on another.
2. **Separate business transactions from DDL when needed.** On systems with implicit commit, do not place DDL in the middle of a DML transaction where business logic requires atomicity.
3. **Name migrations and record execution history.** Use tools such as Flyway/Liquibase in supported configurations, without assuming the tool can make DDL transactional on a DBMS that does not support it.
4. **Prepare forward/backward plans.** For non-rollbackable DDL, prepare corrective or *compensating migrations* to restore the schema, typically backed by backups and an approved procedure.
5. **Minimize lock duration.** DDL can hold metadata/schema locks. Test on realistic data volumes, estimate duration, and schedule an appropriate deployment window.
6. **Check application compatibility.** Adding, dropping, or renaming columns can affect running application versions. Consider expand-and-contract schema rollout strategies.
7. **Never use arbitrary input for identifier names.** For dynamically generated DDL, allowlist schemas/tables/columns and verify privileges to avoid SQL injection or affecting wrong resources.
8. **Gather post-run evidence.** Verify tables, columns, indexes, and constraints using metadata and simple queries; do not rely solely on a JDBC call not throwing an error.

### Notes on Using Savepoints

`Savepoint` allows marking a rollback point inside a supported transaction, for example:

```java
connection.setAutoCommit(false);
Savepoint beforeChange = connection.setSavepoint("before_schema_change");

try {
    statement.execute(ddlSql);
} catch (SQLException error) {
    connection.rollback(beforeChange);
    throw error;
}
```

**Do not use this pattern if the DBMS may implicitly commit when executing DDL.** Once the transaction has committed, the savepoint may no longer be valid; `rollback(beforeChange)` may fail. Savepoints are only meaningful within the DBMS's actual transaction capabilities and DDL behavior.

## 9. Common Misconceptions

| Misconception | Accurate Knowledge |
|---|---|
| "`setAutoCommit(false)` makes all DDL rollbackable." | DBMS implicit commit rules still apply. |
| "`CREATE TABLE` and `ALTER TABLE` behave identically on all DBMSs." | Each DBMS and each DDL type has its own rules. |
| "Atomic DDL means transactional DDL." | Atomic DDL can guarantee crash recovery without allowing client-requested rollback. |
| "If DDL fails, earlier DML definitely hasn't committed." | On DBMSs with implicit commit before DDL, prior DML may already be confirmed even if DDL fails. |
| "`supportsTransactions() = true` means DDL can roll back." | That method describes transactions in general; inspect DDL-specific metadata methods and run tests. |
| "`executeUpdate()` returning 0 means CREATE failed." | Affected row count is not the way to verify structure after DDL. |
| "Rolling back on the old connection suffices to prove the schema didn't change." | Verify independently on another connection and inspect actual metadata/state. |
| "Migration tools guarantee entire scripts are atomic on all DBMSs." | Rollback capability depends on the server, DDL statements, and migration configuration. |

## 10. Practice Exercises and Self-Check

**Exercise 1.** Why is `Connection.setAutoCommit(false)` insufficient to guarantee `ALTER TABLE` can roll back on every DBMS?

**Answer hint:** JDBC only controls transactions per the connection contract; the DBMS can perform its own implicit commit when processing DDL.

**Exercise 2.** An `INSERT → ALTER TABLE → rollback()` test produces "row still present, new column still present." What is the most reasonable conclusion?

**Answer hint:** In the test, changes were confirmed and not rolled back; this behavior matches a DBMS that performs an implicit commit during DDL. Cross-check the exact DBMS documentation.

**Exercise 3.** Which `DatabaseMetaData` method directly asks whether DDL causes a transaction commit?

**Answer:** `dataDefinitionCausesTransactionCommit()`.

**Exercise 4.** Can you use `PreparedStatement` with `CREATE TABLE ? (id INTEGER)` and bind the table name to `?`?

**Answer:** No. Placeholders in JDBC are for values, not for substituting SQL identifiers. Table names must be application-controlled and constructed per DBMS identifier rules.

**Exercise 5.** Why should you open a new connection to inspect the schema after `rollback()`?

**Answer hint:** Observing from an independent session confirms the state visible to other connections after the transaction ends, reducing confusion with session/cursor state retained on the test connection.

**Exercise 6.** When upgrading MySQL and the migration tool mentions "atomic DDL," can you skip DDL rollback testing procedures?

**Answer:** No. Atomic DDL and transactionally rollbackable DDL are two distinct properties; review documentation and verify on the specific server version.

**Exercise 7.** A migration runs fine on PostgreSQL but commits step by step when moved to another DBMS. What needs to change?

**Answer hint:** Re-evaluate transaction boundaries for each DDL statement, isolate non-rollbackable steps, design compensating/recovery migrations, and verify post-deployment structure on the new DBMS.

## 11. Takeaways

In JDBC, **executing DDL** means sending schema-definition SQL via `Statement`/`Connection`; **transaction impact** is determined by the DBMS and each DDL statement. Record server name/version with `DatabaseMetaData`, query DDL transaction capabilities, consult official documentation, and test `DML → DDL → rollback()` on a dedicated table. Only when you know precisely what commits can you design migrations, error handling, and database recovery on solid evidence.
