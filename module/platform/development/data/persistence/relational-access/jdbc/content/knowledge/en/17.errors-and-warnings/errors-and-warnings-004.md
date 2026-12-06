# Classifying Connection, Syntax, Constraint, and Data Conversion Errors in JDBC

## 1. Why Classify Errors Instead of Just Printing `SQLException`?

When a Java application accesses a relational database via **JDBC**, a call such as `DataSource.getConnection()`, `PreparedStatement.executeUpdate()`, or `ResultSet.getInt()` can fail for many different reasons. Although usually represented as `SQLException`, the appropriate handling **is not the same**:

- Connection loss during execution: requires reviewing connection state, transaction state, and recovery options.
- Incorrect SQL or referencing a non-existent column: requires fixing the query/schema or deployment configuration.
- Violating unique keys, foreign keys, `NOT NULL`, or `CHECK`: reflects unsatisfied data conditions or business rules.
- Value cannot be converted to the target SQL or Java type: requires checking type contracts, lengths, value ranges, formats, or getters.

If every error is caught and retried identically, the application may resend requests that can never succeed, duplicate data writes, or hide programming bugs. If all errors are returned under a generic "database error" message, operators struggle to identify the exact place to fix.

This lesson belongs to the **Errors and Warnings** chapter within the scope of **JDBC**: connecting via driver and `DataSource`, parameterized SQL statements via `PreparedStatement`, reading `ResultSet`, performing CRUD, managing transactions, batching, and monitoring reliability. The objective is to identify the four main error groups—**connection, syntax, constraint, and data conversion**—use standard JDBC diagnostics, and choose appropriate handling.

> **Principle:** Java exception type, `SQLState` code, vendor-specific error code, message, and SQL statement context must be **read together**. No single field guarantees enough information to determine the cause across every driver and DBMS.

## 2. Structure of a JDBC Error

Key components of `java.sql.SQLException`:

| API | Meaning | Notes |
|---|---|---|
| `getMessage()` | Diagnostic message provided by driver/DB | May contain SQL, table/column names, or sensitive data; do not return verbatim to end users |
| `getSQLState()` | SQL status code, typically 5 characters | First two characters usually indicate the error class; some drivers may return `null` or proprietary codes |
| `getErrorCode()` | Integer error code specific to DB/driver | Do not compare this code across different DBMSs |
| `getNextException()` | Next exception in the JDBC diagnostic chain | Especially useful for batches or when the DB returns multiple errors |
| `getCause()` | Java cause in the `Throwable` chain | May hold network, driver, or lower-level exceptions |
| `getSuppressed()` | Errors raised during resource closing or cleanup, if attached | Common when using `try-with-resources`, rollback, and error handling |
| Subtype of `SQLException` | Error category represented by JDBC API, e.g., `SQLDataException` | Not all drivers classify specifically in the same way |

The `SQLState` code is commonly interpreted by **class**, i.e., the first two characters. For example, `23505` has class `23` (integrity constraint violation), while `22003` has class `22` (data exception). Specific codes such as `23505` or `22P02` below illustrate **PostgreSQL**; do not treat them as a complete list or universal guarantee across all DBs.

### Orientation Flowchart

```mermaid
flowchart TD
    A["SQLException caught"] --> B{"Has SQLState?"}
    B -->|Yes| C["Read first 2 characters"]
    C --> D{"SQLState Class"}
    D -->|08| E["Connection"]
    D -->|42| F["SQL syntax or access rule"]
    D -->|23| G["Integrity constraint"]
    D -->|22| H["Data and conversion"]
    D -->|Other| I["Other classification: transaction, timeout, auth..."]
    B -->|No| J["Check subclass, vendor code, cause, context"]
    E --> K["Determine transaction state and recovery action"]
    F --> L["Check SQL, column/table names, schema, permissions"]
    G --> M["Check data invariants or conflict"]
    H --> N["Check type, length, value range"]
    I --> J
```

## 3. Four Main Error Groups and Recognition Signals

| Group | Common `SQLState` Class | Typically Related JDBC Subclass | Example Situation | Primary Handling Direction |
|---|---|---|---|---|
| **Connection** | `08` | `SQLTransientConnectionException`, `SQLNonTransientConnectionException`; sometimes `SQLRecoverableException` | No available connections, network drop, DB closes session | Check infrastructure/connection pool; decide conditional retry with a new connection |
| **SQL Syntax / Access Rule** | `42` | `SQLSyntaxErrorException` | Invalid `SELECT` syntax, missing column/table, certain access permission errors | Fix SQL, schema, permissions; **do not retry blindly** |
| **Integrity Constraint** | `23` | `SQLIntegrityConstraintViolationException` | Duplicate `UNIQUE`, invalid `FOREIGN KEY`, `NOT NULL` or `CHECK` violation | Report data/business error, handle legitimate contention; do not hide the error |
| **Data / Conversion** | `22` | `SQLDataException` | String too long, numeric overflow, invalid date, impossible cast | Fix input or mapping, check SQL and Java types |

**Important notes on scope:**

- `42` covers more than **syntax typos**. This class can also include access and SQL object naming errors. Draw an exact conclusion only after inspecting the full code, message, and specific DB.
- `08` can occur both when acquiring a connection and while a statement has already been sent to the DB. For `INSERT` or `COMMIT`, the write status **may be indeterminate** if connection is lost before the client receives a response.
- Type conversion errors occurring in **Java code** such as `ClassCastException`, `NumberFormatException`, or `DateTimeParseException` may not be `SQLException`; do not catch only `SQLDataException` and assume all mapping errors are covered.
- JDBC also has many other error groups such as `SQLTimeoutException`, `SQLTransactionRollbackException`, `SQLInvalidAuthorizationSpecException`, and `SQLFeatureNotSupportedException`. The four groups in this lesson are a classification for diagnostics; they **do not encompass every JDBC error**.

## 4. Group 1: Connection Errors

### 4.1. Where Do They Appear?

```java
try (Connection connection = dataSource.getConnection()) {
    // May fail immediately when acquiring the connection.
    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT id FROM customers WHERE id = ?")) {
        ps.setLong(1, customerId);
        try (ResultSet rs = ps.executeQuery()) {
            // Connection may also drop during executeQuery()/next().
        }
    }
}
```

Here `dataSource` and `customerId` are variables supplied by calling code; `javax.sql.DataSource` and `java.sql.*` need to be imported. Connections can fail due to rejected credentials, unavailable DB, TLS errors, network timeouts, pool exhaustion, or DB session termination. **Not every cause in this list is returned by the driver with the same SQLState `08`**: authentication errors, for instance, may belong to the authorization group, while timeouts waiting for a connection from a pool may use pool-specific codes and exception types.

Useful subclasses:

- `SQLTransientConnectionException`: driver indicates a connection error that may be temporary; you still need to decide whether the operation should be retried.
- `SQLNonTransientConnectionException`: driver indicates an error not expected to resolve merely by retrying identically, such as invalid configuration.
- `SQLRecoverableException`: signals recovery may be possible after an appropriate action, such as re-establishing a connection. This class **does not** prove the actual error is always network-related nor authorize retrying the entire business operation without examining committed side effects.

### 4.2. Distinguishing Failures Before and After Sending SQL

| Timing | Certainty Level | Action |
|---|---|---|
| `getConnection()` fails before running any SQL | No statement executed on that connection | May consider connection-level retry under a bounded policy |
| Read-only query interrupted | Incomplete read result | Close old resources, acquire new connection, and retry when business rules allow |
| `INSERT`/`UPDATE` loses connection after sending | May not know how far DB applied the statement | Do not auto-resend without a clear idempotency/transaction strategy |
| Connection lost right at `commit()` | Commit outcome may be uncertain | Reconcile via business identifier, avoid retries causing duplicate writes |

**Common mistake:** sending `INSERT orders`, the DB commits, but the response is lost; the client catches SQLState `08` and recreates the order. Without a unique request key, the system may create two orders. Solutions belong to business design: a stable request key, `UNIQUE` constraint, checking persisted state, or controlled idempotency mechanisms.

Checking `connection.isValid(timeoutSeconds)` can be useful when checking connection health, but it does not guarantee the connection will not drop immediately afterward. When a pool manages validation and eviction of broken connections, the application should cooperate according to the pool's contract.

## 5. Group 2: SQL Syntax and Access Rule Errors

### 5.1. Typical Situations

```sql
-- Syntax error: missing FROM.
SELEC id customers WHERE id = ?;

-- Referencing a non-existent column under an assumed schema.
SELECT missing_column FROM customers WHERE id = ?;

-- Valid SQL, but DB user is not granted permission
-- to access the table, which can also cause access rule errors.
SELECT id FROM restricted_table;
```

In PostgreSQL, `42601` is an example of a syntax error, `42P01` typically relates to an undefined table, `42703` is an undefined column, and `42501` is insufficient privilege. They belong to or relate to class `42`, though coding schemes and wording differ across DBs/drivers.

This group usually reflects **code or deployment bugs**:

- Column renamed in a migration while old SQL was not updated.
- Typo in table name, alias, or statement structure.
- Table-creation migration not yet run before service startup.
- Database user lacks permissions corresponding to the operation.
- Using DB-specific syntax, such as `RETURNING`, when running on a DBMS that does not support it.

**Remediation:** fix SQL, migration process, schema configuration, and permissions. Retrying the exact same unchanged SQL usually just creates extra load; if the system recently ran asynchronous migrations, address the deployment ordering cause rather than masking the error with retries.

### 5.2. PreparedStatement Does Not Automatically Fix Bad SQL

`PreparedStatement` parameterizes **values**, not syntactic correctness:

```java
String sql = "SELECT full_name FROM customers WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

If the `full_name` column was renamed or the `customers` table does not exist, the query still fails. Passing data via `?` avoids concatenating user values directly into SQL, but it does not replace query testing, migrations, or access permissions.

Errors such as **missing parameters**, wrong parameter index, or wrong statement call mode can also cause `SQLException` with an SQLState outside class `42`; diagnosis must rely on the actual error.

## 6. Group 3: Data Constraint Violations

A database can reject a syntactically valid write command when the result violates schema invariants.

### 6.1. Example Schema

Suppose tables are created on PostgreSQL as follows:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    age INTEGER CHECK (age >= 18)
);

CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id)
);
```

The tables have these constraints:

| Constraint | Error Example | Illustrative PostgreSQL Code |
|---|---|---|
| `PRIMARY KEY`/`UNIQUE` | Inserting two customers with the same `email` | `23505` |
| `FOREIGN KEY` | Creating an order with a non-existent `customer_id` | `23503` |
| `NOT NULL` | Writing `email = NULL` | `23502` |
| `CHECK` | Writing `age = 12` when minimum age is 18 | `23514` |

All examples above belong to SQLState class `23`. These are **PostgreSQL-specific codes**, not a mandatory code catalog identical across every driver or DB.

### 6.2. Pre-Checking in Java Is Still Not Enough

```text
Request A: SELECT email => does not exist
Request B: SELECT email => does not exist
Request A: INSERT email => succeeds
Request B: INSERT email => UNIQUE violation
```

Due to concurrent contention, checking "does email already exist?" before `INSERT` cannot replace a `UNIQUE` constraint at the DB. Check early at the application layer for good messages, **and** handle constraint errors returned by the DB.

Appropriate responses depend on the constraint type:

- Duplicate email or order code: return the corresponding API/business conflict result; do not silently alter it to another email.
- Missing foreign key: report the missing referenced entity or fix data write ordering.
- `NOT NULL`/`CHECK`: review validation or update logic; if input violates rules, reject/fix the request.
- Violated due to a race condition: adjust concurrent flow, controlled UPSERT, or business conflict-handling strategy.

**Do not infinitely retry class `23` errors.** Most errors will repeat until data, statement, or business state changes.

### 6.3. A Transaction Can Enter an Error State After a Statement

In some DBs like PostgreSQL, a statement failing due to a constraint inside an explicit transaction can cause **the entire transaction to be marked failed** until rollback (or rollback to a valid savepoint). Catching `SQLException` and continuing to run SQL on the same connection without handling transaction state can cause further errors.

In plain JDBC, the layer owning the `Connection` must take responsibility for `rollback()` or valid recovery. A repository must not commit/roll back on its own if the connection was supplied by the caller.

## 7. Group 4: Data Conversion and SQL/Java Type Errors

### 7.1. Errors Where the DB Rejects Values

SQLState class `22` commonly covers errors where values do not fit type, length, or range:

| Situation | Example | Illustrative PostgreSQL Code |
|---|---|---|
| String exceeds length | `VARCHAR(10)` receives a string longer than the limit | `22001` |
| Numeric overflow | Value exceeds limits of the numeric type/column | `22003` |
| Invalid date/time value | Converting a non-date string to `DATE` | `22007` in corresponding contexts |
| Text cannot be cast to target type | `CAST('abc' AS INTEGER)` | `22P02` in PostgreSQL |

Example:

```sql
-- PostgreSQL: error casting text to integer.
SELECT CAST('not-a-number' AS INTEGER);

-- May cause length error if DB does not apply another truncation rule.
INSERT INTO products (sku) VALUES ('an-extremely-long-sku');
```

The second example only applies when `products.sku` has a limit shorter than the string and other required columns are validly supplied; truncation, warning, or rejection behavior must be verified per DB. Do not infer that every value-related error uses class `22`: `NOT NULL`, `CHECK`, and `UNIQUE` belong to the constraint group (`23`).

### 7.2. ResultSet Reading Errors Can Come from the Driver or Java Code

Suppose column `total_amount` has SQL type `DECIMAL(18,2)`. Reading with `getBigDecimal` preserves decimal semantics; reading with `getInt` can lose fractional digits, overflow, or cause `SQLException` depending on driver and data.

```java
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;

static BigDecimal readAmount(ResultSet rs) throws SQLException {
    BigDecimal value = rs.getBigDecimal("total_amount");
    if (value == null) {
        throw new SQLException("total_amount must not be NULL");
    }
    return value;
}
```

The snippet above requires `ResultSet` to be positioned on a valid row. `getBigDecimal()` can return `null` when SQL is `NULL`; meanwhile primitive getters like `getInt()` or `getLong()` return default values on SQL `NULL`. When using primitive getters, call `rs.wasNull()` **immediately after the getter** to distinguish a valid zero from SQL `NULL`.

A casting error caused by the application may **not** be an `SQLException`:

```java
// May cause ClassCastException if driver returns a different type.
Object raw = rs.getObject("total_amount");
Integer amount = (Integer) raw;
```

If parsing a string from API input using `Integer.parseInt(...)`, an invalid value throws `NumberFormatException` **before** JDBC runs the query. If using `LocalDate.parse(...)`, format errors belong to `DateTimeParseException`. These are conversion errors **in Java**, requiring validation and appropriate messages at the input/mapping boundary rather than lumping everything into "SQL data error."

### 7.3. Be Consistent When Binding Parameters

```java
String sql = "INSERT INTO invoices (amount, issued_on) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new BigDecimal("120.50"));
    ps.setDate(2, java.sql.Date.valueOf(java.time.LocalDate.now()));
    ps.executeUpdate();
}
```

`setBigDecimal` and `setDate` clearly express target data types. `java.math.BigDecimal` needs to be imported. When `LocalDate` represents business date information, consider time zones if converting to `TIMESTAMP` or `TIMESTAMP WITH TIME ZONE`; do not collapse these types into an ambiguous date string.

A `PreparedStatement` **does not automatically validate** whether values fit column length, `DECIMAL` range, or DB constraints; it passes parameters strongly typed and more safely than concatenating values into SQL.

## 8. Writing an SQLException Classifier in the Application

### 8.1. Classifying by SQLState, Then Using Subclass as a Secondary Signal

The snippet below is a **simple classifier for diagnostics**, based on the four common classes. It does not replace business conditions or driver-specific error handling:

```java
import java.sql.SQLException;
import java.sql.SQLDataException;
import java.sql.SQLIntegrityConstraintViolationException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLSyntaxErrorException;
import java.sql.SQLTransientConnectionException;

public final class JdbcErrorClassifier {
    public enum Group {
        CONNECTION,
        SYNTAX_OR_ACCESS,
        CONSTRAINT,
        DATA_CONVERSION,
        OTHER
    }

    private JdbcErrorClassifier() {}

    public static Group classify(SQLException failure) {
        if (failure == null) {
            throw new IllegalArgumentException("failure must not be null");
        }

        // The causal error may lie in the subsequent JDBC chain.
        // This example assumes a valid, finite error chain.
        for (SQLException e = failure;
             e != null;
             e = e.getNextException()) {
            String state = e.getSQLState();

            if (state != null && state.length() >= 2) {
                String errorClass = state.substring(0, 2);
                switch (errorClass) {
                    case "08":
                        return Group.CONNECTION;
                    case "42":
                        return Group.SYNTAX_OR_ACCESS;
                    case "23":
                        return Group.CONSTRAINT;
                    case "22":
                        return Group.DATA_CONVERSION;
                    default:
                        break;
                }
            }
        }

        if (failure instanceof SQLTransientConnectionException
                || failure instanceof SQLNonTransientConnectionException) {
            return Group.CONNECTION;
        }
        if (failure instanceof SQLSyntaxErrorException) {
            return Group.SYNTAX_OR_ACCESS;
        }
        if (failure instanceof SQLIntegrityConstraintViolationException) {
            return Group.CONSTRAINT;
        }
        if (failure instanceof SQLDataException) {
            return Group.DATA_CONVERSION;
        }

        return Group.OTHER;
    }
}
```

**Characteristics and limitations:**

- Prioritizes `SQLState` on the first error and errors linked via `getNextException()`. If only a subclass is available, uses the subclass as a fallback signal.
- If the error chain contains **multiple errors across multiple classes**, such as in a batch, a single `Group` result only indicates the first recognized class, **not all failed statements**. The batch layer must inspect individual errors and `BatchUpdateException.getUpdateCounts()`.
- An `SQLException` may be a timeout, authorization, transaction rollback, or unsupported feature error outside the four groups; `OTHER` is a valid state, not a classifier bug.
- Drivers may return `SQLState = null`, codes outside common conventions, or unspecific subclasses. In those cases, analyze vendor code, cause, and context further.
- If an exception chain comes from a library with unusual structure, protect traversal with an element limit or a visited-object set to prevent infinite loops.

**Do not treat `Group.CONNECTION` as an instruction to "retry immediately."** It only names the diagnosed error group, not whether a write operation is safe to repeat.

### 8.2. Using the Error Group in the Right Place

Example of a service calling a repository and converting certain data conditions into business errors:

```java
try {
    customerRepository.insert(connection, email);
} catch (SQLException failure) {
    JdbcErrorClassifier.Group group =
            JdbcErrorClassifier.classify(failure);

    if (group == JdbcErrorClassifier.Group.CONSTRAINT) {
        // Check specific code/constraint name and business context
        // before conclusively stating email is duplicate.
        throw new CustomerConflictException(
                "Cannot create customer due to data constraint",
                failure);
    }

    // Let the transaction coordinator layer handle other groups.
    throw failure;
}
```

This snippet illustrates the handling flow: `customerRepository`, `connection`, `email`, and `CustomerConflictException` are application-defined components. **Do not lump every class `23` error into "email already exists"**, because it could be a foreign key, `CHECK`, or `NOT NULL`.

Additionally, the `SYNTAX_OR_ACCESS` group can include missing privileges; access permission errors should be handled in security configuration, avoiding returning raw SQL content or DB schema to users.

## 9. Proper Logging and Diagnostic Collection

### 9.1. One Error Can Carry Multiple Diagnostic Parts

For batches or drivers sending multiple errors, do not log only `e.getMessage()`. You can log structured information for each exception:

```java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class JdbcDiagnostics {
    private static final Logger LOG =
            Logger.getLogger(JdbcDiagnostics.class.getName());

    private JdbcDiagnostics() {}

    public static void log(
            String operation, SQLException failure
    ) {
        int index = 0;
        for (SQLException e = failure;
             e != null && index < 32;
             e = e.getNextException(), index++) {
            LOG.log(
                    Level.WARNING,
                    "JDBC operation={0}, chainIndex={1}, sqlState={2}, "
                            + "vendorCode={3}, exceptionType={4}",
                    new Object[] {
                            operation,
                            index,
                            e.getSQLState(),
                            e.getErrorCode(),
                            e.getClass().getSimpleName()
                    }
            );
        }

        // Log stack trace per observability policy:
        // LOG.log(Level.WARNING, "JDBC operation failed: " + operation,
        //         failure);
        // Use only when log channels are controlled and content is safe.
    }
}
```

The snippet intentionally avoids logging full SQL or input parameter values directly. In practice, you can also log a request ID, stable operation name (`createCustomer`, `findOrders`), timestamp, DB/driver version, and retry count. Do not log passwords, connection strings with credentials, tokens, or sensitive personal values.

Diagnostics must preserve the **root cause**:

- When wrapping an exception, pass `failure` as `cause`.
- When rollback or resource closing also fails, do not overwrite the first error; use `addSuppressed(...)` when needed.
- Distinguish JDBC errors from Java mapping/validation exceptions.
- Limit logging volume inside retry loops to avoid log storms when the DB is unavailable.

### 9.2. `SQLWarning` Differs from `SQLException`

JDBC also provides `SQLWarning`, a subtype of `SQLException` used to **report warning conditions**. A warning does not mean an operation failed. Drivers may store warnings on `Connection`, `Statement`, or `ResultSet` and expose them via `getWarnings()` instead of throwing a regular exception.

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLWarning;

static void inspectWarnings(PreparedStatement statement)
        throws SQLException {
    for (SQLWarning warning = statement.getWarnings();
         warning != null;
         warning = warning.getNextWarning()) {
        System.out.printf(
                "SQLWarning: state=%s code=%d%n",
                warning.getSQLState(),
                warning.getErrorCode()
        );
    }
}
```

For example, call `inspectWarnings(ps)` **after the statement has executed** and before closing it. `getWarnings()` may return `null` when there are no warnings. When processing a `ResultSet`, you can check `rs.getWarnings()` while the result set remains open; similarly for connection.

`clearWarnings()` clears the stored warning list per the API contract; do not use it in place of handling the cause. Many drivers/DBs do not generate warnings for the same situation, so do not rely on `SQLWarning` as the sole mandatory mechanism to detect data truncation or precision loss. Promoting an `SQLWarning` to a business exception must be an intentional choice.

## 10. Handling Errors in Transactions and Batches

### 10.1. Rollback by the Connection-Owning Layer

Suppose the service disabled `autoCommit` and passed the same `Connection` to multiple repositories. When one step fails, the service or transaction manager must consider **rolling back the entire unit**:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

static void runUnitOfWork(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        boolean originalAutoCommit = connection.getAutoCommit();
        if (!originalAutoCommit) {
            throw new SQLException(
                    "This example requires an initial connection at autoCommit=true");
        }

        connection.setAutoCommit(false);
        boolean resolved = false;

        try {
            // Execute repositories with the same Connection here.
            // Do not create a new connection per step.
            executeBusinessSteps(connection);

            connection.commit();
            resolved = true;
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
                resolved = true;
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        } finally {
            if (resolved) {
                connection.setAutoCommit(originalAutoCommit);
            }
        }
    }
}
```

`executeBusinessSteps(Connection)` is an application-defined business method. The example illustrates transaction ownership, not a complete utility for all pool/driver states. If `rollback()` fails, `resolved` stays `false`; the code avoids changing `autoCommit` because turning on auto-commit while a transaction is unresolved can commit remaining changes. If `commit()` reports an error due to connection loss, the outcome may be indeterminate, requiring an appropriate reconciliation/idempotency mechanism.

**Note:** Adding a `SELECT` before `INSERT` does not by itself eliminate race conditions; DB constraints and isolation levels determine actual consistency.

### 10.2. BatchUpdateException and Partial Write Possibility

When using `addBatch()`/`executeBatch()`, an item failure can be represented via `BatchUpdateException`. This exception provides `getUpdateCounts()`, where the driver may return updated row counts or constants `Statement.SUCCESS_NO_INFO` and `Statement.EXECUTE_FAILED`; the number of reported items and whether the driver continues after an error depend on the driver.

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;

static void inspectBatch(BatchUpdateException failure) {
    int[] counts = failure.getUpdateCounts();
    for (int i = 0; i < counts.length; i++) {
        int value = counts[i];
        if (value == Statement.SUCCESS_NO_INFO) {
            System.out.println("Batch index " + i + ": ran, row count unknown");
        } else if (value == Statement.EXECUTE_FAILED) {
            System.out.println("Batch index " + i + ": failed");
        } else {
            System.out.println(
                    "Batch index " + i + ": updateCount=" + value);
        }
    }
}
```

**Do not infer that the entire batch rolled back just because `executeBatch()` threw an exception.** When atomicity is needed, use an explicit transaction and perform rollback per policy. If auto-commit is still enabled, batch statements that succeeded may already have committed before the exception occurred.

When working with thousands of records, a `23` error may involve only one item violating `UNIQUE`, whereas `08` can break the entire processing pass. Save batch context, execution attempt counts, and business keys to determine which data must be reprocessed.

## 11. When Should You Retry?

The following table is a **decision guide**, not an automatic command:

| Group/Situation | Retry? | Mandatory Conditions |
|---|---|---|
| Transient connection acquisition failure **before sending SQL** | Possible | Backoff, retry limit, pool and timeout controls |
| Read-only `SELECT` query interrupted | Possible | Tolerates data changes between runs; open a new connection |
| `INSERT`/update loses connection after sending | Not by default | Check transaction, idempotency, and persisted state |
| Syntax/missing column error `42` | No | Fix SQL/schema first |
| `UNIQUE`/`CHECK`/`FOREIGN KEY` violation `23` | Not by default | Re-run only if data or conflict strategy has validly changed |
| Type/value error `22` | No | Fix input, data types, and mapping |
| Deadlock/serialization (usually class `40`) | Possible | Roll back **entire transaction**, use a new transaction, bounded retry, ensure business safety |
| Timeout with unclear write progress | With caution | Must know whether operation completed or have idempotency/reconciliation |

Do not use `if (e instanceof SQLTransientException) retry();` as an absolute rule. Subclasses are only signals of potential error transience, **not confirmation that replaying a write operation is safe**. For non-idempotent operations, retrying when commit outcome is unclear can cause duplicate writes.

## 12. Test Scenarios and Exercises

### 12.1. Testing Against Target DB/Driver

You can set up a dedicated test database and test the four groups:

| Test | SQL or Action | Expected Observation |
|---|---|---|
| Syntax error | Execute misspelled `SELECT` SQL | `SQLException`; record actual `SQLState`, subclass, and error code |
| Non-existent column | Select wrong column name | Observe difference between parse error and undefined column |
| `UNIQUE` duplicate | Insert two rows with same email | Class `23` or equivalent signal per DB/driver |
| Invalid `FOREIGN KEY` | Create order for non-existent customer | Constraint error; row is not inserted |
| `CHECK` violation | Insert age below schema threshold | Constraint error; do not treat as conversion error |
| Cast error | `CAST('abc' AS INTEGER)` on a supporting DB | Data error or DB-specific code |
| Numeric range overflow | Write number exceeding column limit | Observe whether data is rejected or produces a warning per DB |
| Connection drop | Use test environment/controlled fault injection | Inspect SQLState, transaction state, and chained error info |
| Batch with one failed item | Send batch containing a `UNIQUE` conflict | Observe `BatchUpdateException`, update counts, and rollback status |
| Wrong Java mapping | Cast `getObject()` to incompatible Java type | May receive `ClassCastException`, not `SQLException` |
| DB warnings | Execute operation where target driver may warn | Check `getWarnings()` in appropriate scope, including `null` cases |

Tests must run against the **same DB type and JDBC driver** as the intended environment, because exception classification, SQLState length, warning support, and batch policies may differ. Do not treat PostgreSQL example codes as a universal oracle for everything.

### 12.2. Hands-On Exercise

Build a repository that inserts customers using:

```java
String sql = "INSERT INTO customers (email, age) VALUES (?, ?)";
```

Requirements:

1. Use `DataSource` to obtain a connection, `PreparedStatement` and `setString`/`setInt` to pass parameters; close statement/connection using `try-with-resources`.
2. Catch `SQLException`, classify using `JdbcErrorClassifier.classify`, and record at least SQLState and vendor code in controlled logs.
3. Intentionally trigger a `UNIQUE` error, a `CHECK` error, an SQL invalid column name error, and a cast error in an appropriate query.
4. For the `UNIQUE` error, add a check on **specific code or constraint name** before returning the business error "email already exists"; do not rely solely on class `23`.
5. Try a multi-step write operation in a transaction, intentionally fail the last step, and prove rollback by querying via a new connection.
6. Record the differences among `SQLException.getNextException()`, `Throwable.getCause()`, and `getSuppressed()` in cases with additional details.

## 13. Key Takeaways

- `SQLException` is not a single cause. Classify by **SQLState, subclass, vendor code, and statement context**.
- Four useful SQLState classes: **`08` connection**, **`42` syntax/access rules**, **`23` constraints**, **`22` data/conversion errors**.
- `42` can indicate schema or permission issues; `23` can result from multiple constraint types; do not guess detailed causes solely from the first two characters.
- Distinguish conversion errors reported by the DB/driver as `SQLException` from parse/cast errors arising directly in Java.
- Retry only after verifying **business safety**, transaction state, idempotency level, and actual cause.
- Keep enough diagnostic info without exposing sensitive data; check `SQLWarning` when observing warnings is needed.
- Test regular operations, batches, and mid-transaction errors against a real DB/driver, especially situations where commit outcome is uncertain.
