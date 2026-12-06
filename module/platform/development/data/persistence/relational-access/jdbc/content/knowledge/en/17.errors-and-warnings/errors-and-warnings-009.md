# Preserving SQL Context and Parameter Types Without Logging Secrets

## 1. The Problem: Needing Enough Information to Debug Without Exposing Data

In a Java application using **JDBC** to access a relational database, an operation typically passes through `DataSource`, `Connection`, `PreparedStatement`, the database, and sometimes `ResultSet`. When a statement fails, operations teams need to determine **which operation failed, what parameter shape was passed, which error group it belongs to, and in what transaction context it occurred**.

For example, a request to update an order status fails due to a data constraint. If you only log "Database error," investigators struggle to know where to look. Conversely, if you log the entire SQL statement with bound values and every driver message, the logs may contain names, emails, account numbers, tokens, or internal data.

The goal is to preserve **useful technical context** without turning logs into a copy of sensitive data:

- A fixed operation identifier such as `orders.update-status.v1`, used to look up the SQL template in source code.
- Statement shape: single-row `UPDATE`, expected to affect at most one row, parameter count, and **JDBC types by position**.
- Structured error information: `SQLState`, vendor error code, exception class, error position in the `SQLException` chain.
- Execution duration, update count, application-generated correlation ID, and transaction stage, if those fields are permitted to be logged.
- Warning information from `SQLWarning`, still applying the same secret-exclusion principles.

**Do not log by default**: values bound into `PreparedStatement`, SQL containing concrete values, `ResultSet` contents, connection passwords, connection strings containing credentials, full error messages, or unvetted stack traces.

After this lesson, you will be able to write parameterized JDBC code and safe logging helpers, interpret `SQLException`/`SQLWarning`, preserve context via statement IDs and parameter types, handle batch errors, and assess potential data leakage paths.

## 2. What Information Should Be Kept?

Consider the operation:

```sql
UPDATE orders
SET status = ?
WHERE id = ?
  AND tenant_id = ?
  AND status = 'PENDING';
```

The `?` placeholders are bound in JDBC, for example: position 1 is the new status, position 2 is order ID, position 3 is tenant ID. A safe log **does not need to know** the actual values; it needs to know which API operation was attempted and which parameter types were used.

| Field | Illustrative Example | Should It Be Logged? |
|---|---|---|
| Operation ID | `orders.update-status.v1` | Yes, if developer-defined rather than arbitrarily taken from user input. |
| Operation kind | `UPDATE` | Yes. |
| Parameter types by position | `p1:VARCHAR, p2:BIGINT, p3:BIGINT` | Yes, taken from the parameter-binding contract. |
| Parameter count | `3` | Usually useful; verify values are not accidentally logged. |
| Affected row count | `0` or `1` | Usually useful; interpret according to business logic. |
| `SQLState` | `23505` (example unique violation code in PostgreSQL) | Yes, after normalization and format validation. |
| Vendor error code | `getErrorCode()` | Yes, used together with driver/DB metadata to interpret. |
| Execution duration | `durationMs=18` | Yes, provided it does not reveal other restricted data. |
| Correlation ID | System-generated random request ID | Yes, per log retention and access-control policy. |
| Parameter values | Email, token, user ID, note text | Do not log by default. |
| Value-interpolated SQL | `... WHERE email = '...'` | Do not log. |
| Verbatim `SQLException.getMessage()` | May contain SQL, column names, offending data, or system info | Do not write to general log streams unvetted. |
| Connection string | JDBC URL may contain credentials or infrastructure details | Do not log verbatim. |

Example of a field-restricted diagnostic line:

```text
jdbc.error op=orders.update-status.v1 kind=UPDATE
  params=[p1:VARCHAR,p2:BIGINT,p3:BIGINT] elapsedMs=18
  sqlState=23505 vendorCode=0 exceptionType=SQLException
```

This is a **format illustration**, not output from a live database. Code `23505` is associated with PostgreSQL; other DBMSs may use different SQLStates or vendor codes. This log contains no ID values, status values, parameter-filled SQL, or original error message text.

**Distinguish two concepts:** "parameter type" is the SQL/JDBC type such as `VARCHAR`, `BIGINT`, `DECIMAL`, `TIMESTAMP`, or `BOOLEAN`; "parameter value" is the specific content passed by the program. Keeping **type and position** is usually enough to spot binding type mismatches without storing business data.

## 3. Using an Operation Identifier Instead of Verbatim SQL

In source code, define a stable identifier for each significant SQL template:

```java
private static final String OPERATION = "orders.update-status.v1";
private static final String SQL = """
        UPDATE orders
        SET status = ?
        WHERE id = ?
          AND tenant_id = ?
          AND status = 'PENDING'
        """;
```

Investigators can search for `OPERATION` in the repository to read the SQL template, inspect bind positions, and trace changes across code versions. This allows logs to record only `orders.update-status.v1`, rather than copying SQL into logs.

A good identifier is: constant in source code, unique within the application scope, descriptive of the action, and versioned when the SQL template changes meaningfully. Avoid using user-supplied strings, uncontrolled dynamic table names, or data field values as `operationId`.

**Even SQL templates with `?` placeholders are not guaranteed safe to log.** A template may contain literals, comments, internal resource names, or dynamically built SQL. If logging SQL templates is needed for debugging in a restricted environment, evaluate and strip sensitive parts first using a separately authorized mechanism. The default approach is to log only the **query ID** and approved technical fields.

```text
operationId="orders.update-status.v1"
SQL template: looked up in source code or version control
Log: stores only operationId + permitted metadata
```

## 4. Preserving **Parameter Types** Right at the Binding Site

`PreparedStatement` passes values using typed setters:

```java
ps.setString(1, newStatus);  // p1: VARCHAR
ps.setLong(2, orderId);     // p2: BIGINT
ps.setLong(3, tenantId);    // p3: BIGINT
```

The application should declare metadata matching the SQL contract:

```java
import java.sql.JDBCType;
import java.util.List;

private static final List<JDBCType> PARAMETER_TYPES = List.of(
        JDBCType.VARCHAR,
        JDBCType.BIGINT,
        JDBCType.BIGINT
);
```

With this structure, logs capture `p1:VARCHAR, p2:BIGINT, p3:BIGINT` without retaining objects holding bound values. If the SQL or setter order changes, update the corresponding metadata. You can design a binding helper that pairs types and values in one shared place; this simple example uses a static list for clarity.

### Why Not Rely Entirely on `ParameterMetaData`?

JDBC has `PreparedStatement.getParameterMetaData()` with methods like `getParameterCount()` and `getParameterType(int)`. However, metadata support varies by driver and SQL query, and may even throw `SQLFeatureNotSupportedException`. In some cases, the driver cannot determine exact types prior to execution.

Therefore, when the goal is reliable logging, **expected types declared by the application alongside binding** are usually clearer. `ParameterMetaData` can supplement checks where the driver supports it, but should not be the sole source for building all diagnostics.

### `NULL` Parameters and Special Types

For nullable columns, pass null with the appropriate JDBC type:

```java
import java.sql.Types;

if (approvedAt == null) {
    ps.setNull(4, Types.TIMESTAMP);
} else {
    ps.setTimestamp(4, approvedAt);
}
```

Metadata in error logs can still be `p4:TIMESTAMP`. **There is no need to log whether a parameter was null** if that fact could reveal a private state. For `DECIMAL`, `BLOB`, `CLOB`, or JSON data, log the agreed type name—never read or stringify contents "for debugging."

If using `setObject(index, value)`, specify the expected SQL type per the query contract (or use the `setObject` overload taking `SQLType` where appropriate). `value.getClass().getSimpleName()` only indicates the object's Java class and may not accurately reflect the SQL column type. When `value` is null, calling `getClass()` also throws an error.

## 5. Reading Structured Error Context from `SQLException`

JDBC provides many useful signals without logging the entire exception:

```java
import java.sql.SQLException;

String sqlState = error.getSQLState();
int vendorCode = error.getErrorCode();
String exceptionType = error.getClass().getSimpleName();
SQLException next = error.getNextException();
```

- `getSQLState()` returns the SQL error state code per the convention supplied by the driver, typically five characters; the value may be `null` if not provided.
- `getErrorCode()` returns the DBMS/driver-specific error code; may be `0` when no specific code applies. Do not interpret the code without DB context.
- `getClass().getSimpleName()` can indicate JDBC error classes like `SQLIntegrityConstraintViolationException`, `SQLTimeoutException`, `SQLTransactionRollbackException`; exact type depends on the driver.
- `getNextException()` chains multiple `SQLException`s, such as when the driver provides additional server errors or during batch runs. Do not ignore this chain during analysis.
- `getCause()` returns the cause per `Throwable` chaining, sometimes useful for internal diagnostics. However, its message and stack trace can also contain sensitive information.

Some common `SQLState` classes:

| First Two Characters of SQLState | Commonly Related Error Group | Action to Consider |
|---|---|---|
| `08` | Connection error | Determine connection and transaction state; consider possibility of unknown commit outcome. |
| `22` | Data value / conversion error | Check data type contract, validation, and SQL. |
| `23` | Integrity constraint violation | Check foreign key, unique, not-null; do not log offending values. |
| `40` | Transaction rollback / concurrency conflict | Analyze deadlock, serialization, and transaction retry policy. |
| `42` | Syntax error or DBMS access permission error | Check schema version, SQL, and granted permissions. |

This table is general guidance; actual SQLState and specific code interpretations depend on DB/driver. For example, `40001` often represents a serialization error, yet retry strategy must depend on business context and safe repeatability.

**Do not log `error.getMessage()`, `error.toString()`, `printStackTrace()`, or pass `Throwable` directly to a logger in shared logs** without appropriate data-masking controls. Database error messages can embed the exact rejected value, verbatim SQL, file paths, or server details.

## 6. Implementing a Safe Logger Using Standard Java APIs

The following example intentionally uses `java.util.logging.Logger` to illustrate without external logging libraries. It logs only pre-approved fields: operation ID, statement kind, parameter types, duration, `SQLState`, vendor code, and exception class name.

```java
import java.sql.JDBCType;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class SafeJdbcLog {
    private static final Logger LOG =
            Logger.getLogger(SafeJdbcLog.class.getName());
    private static final int MAX_CHAIN_ENTRIES = 5;

    private SafeJdbcLog() {}

    public static void logFailure(
            String operationId,
            String statementKind,
            List<JDBCType> parameterTypes,
            SQLException error,
            long elapsedNanos) {

        // Pass only application-managed constants for operationId/statementKind.
        String types = describeTypes(parameterTypes);
        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                Math.max(0L, elapsedNanos));

        SQLException current = error;
        int chainIndex = 0;
        while (current != null && chainIndex < MAX_CHAIN_ENTRIES) {
            String state = safeSqlState(current.getSQLState());
            String exceptionType =
                    current.getClass().getSimpleName();

            LOG.log(Level.WARNING,
                    "jdbc.failure op={0} kind={1} params={2} " +
                    "elapsedMs={3} chainIndex={4} sqlState={5} " +
                    "vendorCode={6} exceptionType={7}",
                    new Object[]{
                            operationId,
                            statementKind,
                            types,
                            elapsedMs,
                            chainIndex,
                            state,
                            current.getErrorCode(),
                            exceptionType
                    });

            current = current.getNextException();
            chainIndex++;
        }
    }

    private static String describeTypes(List<JDBCType> types) {
        List<String> parts = new ArrayList<>();
        for (int index = 0; index < types.size(); index++) {
            parts.add("p" + (index + 1) + ":" + types.get(index).getName());
        }
        return "[" + String.join(",", parts) + "]";
    }

    private static String safeSqlState(String state) {
        if (state == null || !state.matches("[A-Z0-9]{5}")) {
            return "UNAVAILABLE";
        }
        return state;
    }
}
```

Properties to preserve in this method:

1. **Accepts no list of bound values**, so nothing from business parameters can be printed accidentally.
2. Parameter types come from the code-defined `JDBCType` enum; not from `toString()` of data-holding objects.
3. `SQLState` is format-checked and length-bounded; if no valid value is present, the log records `UNAVAILABLE`.
4. The `getNextException()` chain is read up to five elements to prevent oversized logs or abnormal cases; vendor code and chain index support investigation.
5. Does not log `getMessage()`, `getCause()`, raw SQL, or the `SQLException` object itself. Exceptions remain intact for upper layers to handle per application protocol.
6. `operationId` and `statementKind` **must be vetted constant strings**; if arbitrary input from HTTP or a database were ever accepted, corresponding bounding/normalization would be required.

Production application loggers may be SLF4J, Log4j, or an observability platform. Regardless of library, the principle remains declaring **allowlisted fields**, passing structured values, and avoiding mechanisms that automatically serialize entire error objects, requests, or parameters.

## 7. Integrating Safe Logging into a JDBC Repository

Consider updating an order by `tenant_id` and `PENDING` status:

```java
import java.sql.Connection;
import java.sql.JDBCType;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderRepository {
    private static final String OPERATION = "orders.update-status.v1";
    private static final String STATEMENT_KIND = "UPDATE";
    private static final List<JDBCType> PARAMETER_TYPES =
            List.of(JDBCType.VARCHAR, JDBCType.BIGINT, JDBCType.BIGINT);

    private static final String UPDATE_SQL = """
            UPDATE orders
            SET status = ?
            WHERE id = ?
              AND tenant_id = ?
              AND status = 'PENDING'
            """;

    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public boolean updateStatusIfPending(
            long orderId, long tenantId, String newStatus)
            throws SQLException {

        long startedAt = System.nanoTime();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(UPDATE_SQL)) {

            ps.setString(1, newStatus);
            ps.setLong(2, orderId);
            ps.setLong(3, tenantId);

            int affectedRows = ps.executeUpdate();
            if (affectedRows > 1) {
                // With primary key id, this is an abnormal result.
                throw new SQLException("Unexpected update count", "HY000");
            }

            // Do not log newStatus, orderId, or tenantId.
            return affectedRows == 1;
        } catch (SQLException error) {
            SafeJdbcLog.logFailure(
                    OPERATION,
                    STATEMENT_KIND,
                    PARAMETER_TYPES,
                    error,
                    System.nanoTime() - startedAt);
            throw error;
        }
    }
}
```

Callers of `updateStatusIfPending(...)` receive:

- `true` if SQL reports one row updated;
- `false` if no row matched `id`, `tenant_id`, and `PENDING` status together;
- `SQLException` if database access failed or the result was abnormal.

**Do not treat `affectedRows == 0` as an SQL error requiring warning logs** in all cases: it may be a normal business outcome, such as the status already having changed. When tracking rejected updates is needed, emit a separate business event with a normalized outcome code without adding parameter values.

The method above illustrates **a standalone statement**, assuming connections are provided in an appropriate auto-commit mode. If using a multi-step transaction, `executeUpdate()` returning `1` does not prove the whole business operation committed; the transaction owner must handle commit/rollback and record the final outcome.

`throw error` preserves the exception so the caller can decide transaction handling, API mapping, or retry classification. However, those layers should also avoid automatically logging the raw exception through shared middleware/handlers if the goal is to prevent information leakage. Apply safe logging policies end to end.

## 8. `SQLWarning`: Keeping Diagnostics Without Mistaking Them for Errors

Beyond `SQLException`, JDBC has `SQLWarning` to represent warning conditions from a connection, statement, or result set. Depending on the driver, warnings may relate to truncated data, conversion behavior, or issues that did not immediately fail the statement.

Relevant APIs:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLWarning;

// Read statement warnings after execution:
SQLWarning warning = statement.getWarnings();

// Read connection-scoped warnings:
SQLWarning connectionWarning = connection.getWarnings();

// When appropriate, clear processed warnings:
statement.clearWarnings();
connection.clearWarnings();
```

`SQLWarning` inherits from `SQLException`, so it exposes `getSQLState()`, `getErrorCode()`, and can have a warning chain via `getNextWarning()`. When logging, apply the same allowlisted fields: **operation ID, warning source location, SQLState, vendor code, and warning class**, without logging the raw message. Bound the number of warning chain elements logged to avoid oversized log events.

Example helper logging each warning in a bounded loop:

```java
import java.sql.SQLWarning;
import java.util.logging.Level;
import java.util.logging.Logger;

final class SafeWarningLog {
    private static final Logger LOG =
            Logger.getLogger(SafeWarningLog.class.getName());

    private SafeWarningLog() {}

    static void logWarnings(
            String operationId, String location, SQLWarning first) {
        int index = 0;
        for (SQLWarning current = first;
             current != null && index < 5;
             current = current.getNextWarning(), index++) {
            String state = current.getSQLState();
            String safeState = state != null && state.matches("[A-Z0-9]{5}")
                    ? state : "UNAVAILABLE";
            LOG.log(Level.WARNING,
                    "jdbc.warning op={0} source={1} index={2} " +
                    "sqlState={3} vendorCode={4} warningType={5}",
                    new Object[]{
                            operationId,
                            location,
                            index,
                            safeState,
                            current.getErrorCode(),
                            current.getClass().getSimpleName()
                    });
        }
    }
}
```

`location` must also be a constant value like `statement` or `connection`. Per JDBC, warnings may be cleared or replaced when executing the next statement; read them at the right time. Do not assume every driver produces warnings for every abnormal data situation.

**Warnings differ from exceptions:** an SQL warning does not automatically mean rollback. The application must evaluate the warning's meaning per DB and business rules to decide whether to proceed, return a result, or treat it as a halting condition.

## 9. Transactions, Batches, and Signals to Include in Context

### 9.1. Transaction Stage

For business flows with multiple SQL statements, the same exception has different meanings depending on timing:

```text
operation=orders.place.v2 stage=reserve-stock   result=FAILED
operation=orders.place.v2 stage=insert-order    result=NOT_EXECUTED
operation=orders.place.v2 stage=rollback        result=SUCCEEDED
```

Here `stage` and `result` are values from fixed constant sets. They determine whether the transaction rolled back without logging purchase quantities, IDs, or SQL parameter values.

Notes:

- `executeUpdate()` returning `1` only means SQL affected one row at that moment; the transaction can still roll back.
- If `commit()` fails due to connection loss, there are cases where you cannot be certain whether the DB committed or not. Log **UNKNOWN** status and use an appropriate reconciliation mechanism; do not assume "rolled back."
- Do not log raw `Connection`, `DataSource`, JDBC URLs, or transaction objects; their `toString()` output can leak connection details.
- If logging a request ID, use a system-generated ID with controlled format and length; do not use cookies, session tokens, or access tokens as correlation IDs.

### 9.2. `BatchUpdateException` and Executed Statement Counts

With `PreparedStatement.addBatch()` and `executeBatch()`, on error JDBC may throw `BatchUpdateException`. In addition to `SQLState` and vendor code, it holds `getUpdateCounts()` reporting results of statements the driver indicates were processed.

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;

try {
    statement.executeBatch();
} catch (BatchUpdateException error) {
    int[] counts = error.getUpdateCounts();
    int reported = counts.length;
    int failed = 0;
    int successWithoutCount = 0;

    for (int count : counts) {
        if (count == Statement.EXECUTE_FAILED) {
            failed++;
        } else if (count == Statement.SUCCESS_NO_INFO) {
            successWithoutCount++;
        }
    }

    // Only aggregate counts approved by policy are logged;
    // do not log individual batch contents or bound values.
    // reported, failed, successWithoutCount
    throw error;
}
```

Drivers may stop at the failing statement or continue executing other statements in the batch. Therefore, `reported` does not necessarily equal the total number of statements added via `addBatch()`, and you cannot infer how many operations actually committed solely from the counts. In transactions requiring all-or-nothing, roll back when any statement fails to meet requirements.

If the processing unit needs batch statistics logged, log aggregate counts like `batchSize` and `reportedCounts` per policy; do not log lists of per-record values or exception messages containing offending data.

## 10. Beyond Application Code: Other Places That Can Log Secrets

Even if the repository logs only metadata, data can still appear in:

- JDBC drivers or connection pools when debug/trace modes are enabled to log SQL and bound values.
- Application Performance Monitoring (APM) tools, tracing, SQL profilers, or database proxies that automatically capture query parameters.
- DB server logs when options to log statements, parameters, or failing values are turned on.
- HTTP middleware automatically logging request bodies, query strings, authorization headers, or exceptions with messages.
- The application accidentally logging domain objects, DTOs, `ResultSet`, or `DataSource` details via `toString()`.
- Exception contents returned directly in API responses, support emails, or ticketing systems.

Therefore, **not logging secrets** must be enforced across the data path: JDBC/driver configuration, repository code, service-layer exception handling, loggers, log aggregation platforms, and log access permissions. One safe logger function cannot control automatic capture mechanisms of other systems.

Practical measures:

1. Disable logging of bound values and full SQL by default in environments with real data; review configuration before enabling debug.
2. Allow only defined metadata fields; do not serialize whole objects containing business data or exceptions into general logging systems.
3. Restrict who can read logs, retention periods, and log forwarding destinations; perform access audits.
4. Test with dummy data containing a secret marker string to confirm that string never appears in application logs, APM, or API output.
5. If storing special data for investigation is strictly required, use an approved workflow with dedicated security controls rather than adding parameter-value logs in normal code.

### Why Replacing Values with `***` Is Not Enough?

Regex filtering after logs already contain full data is often unreliable: emails, tokens, binary data, and SQL formatting can appear in many shapes; information may already have been forwarded before the filter runs. It is far better to **design diagnostic data from the start with only safe fields**, so no secret values are ever passed to logging functions.

Do not hash sensitive values by default to "both hide and look up": for small value spaces, hashes can be guessed via dictionary attacks; even stable hashes can correlate users across requests. When correlation identifiers are needed, use a random system-generated ID per request.

## 11. Classifying Errors Without Losing Context

Development teams need enough information to resolve issues, even with secrets stripped from logs. It can be broken down as:

| Needed Context | How to Store or Handle |
|---|---|
| Which SQL failed? | Log `operationId`; SQL template lives in source code. |
| Were bindings the right types? | Log parameter position and `JDBCType` from statement contract. |
| Which error group is it? | Log SQLState, vendor code, and `SQLException` class. |
| Was the error inside a batch or transaction? | Log stage, transaction status, and policy-approved aggregate counts. |
| Is the error recurring? | Use system-issued request/correlation ID, timestamp, bounded attempt count. |
| Should we retry? | Decide based on error type, transaction state, idempotency, and business rules; not solely on message. |
| Need to know the offending value? | Reproduce on test data or use an authorized investigation workflow; do not turn on bulk value logging. |

For data errors, parameter types only reveal **part** of the cause. For instance, logging `p1:VARCHAR` does not show whether a string was too long or malformed. This is an accepted trade-off of the default log stream; to pinpoint an exact offending value, reproduce with test data and authorized DB access tools.

Do not swallow every `SQLException` and return success just because it was logged. Error handling and diagnostics are separate responsibilities: repositories can rethrow exceptions so the orchestration layer rolls back or returns appropriate responses, while loggers record only permitted fields.

## 12. Verifying Implementation with Concrete Scenarios

In a test environment, use dummy data and a marker string such as `TEST_SECRET_MARKER_7F3` in a `VARCHAR` parameter. This string acts as a leakage test; **never use real secrets**.

1. **Successful command:** update an order with `PreparedStatement`; verify `executeUpdate()` result is handled per business rules and logs contain no bound values.
2. **Command returning 0 rows:** run an update with an unmatched `WHERE` condition; confirm the application does not equate `0` with a connection error or exception.
3. **Constraint violation:** use test data to trigger a `UNIQUE` or foreign key error. Check that logs contain `operationId`, parameter type list, and SQLState/vendor code, without the offending value, verbatim `getMessage()`, or the marker string.
4. **Wrong data type:** test invalid binding or a value unconvertible by the DB; ensure logs indicate the expected position/type via the contract without printing data content.
5. **Batch error:** create a batch with one failing item. Verify the code reads `BatchUpdateException.getUpdateCounts()` safely and does not print per-item parameter values.
6. **Warnings:** if the driver supports a case producing `SQLWarning`, verify location, SQLState, and error code are logged without saving message or data. Do not assume all drivers always emit warnings.
7. **Automatic logging paths:** review driver, pool, APM, and DB log settings to check whether full SQL/bind values are logged automatically; a test inspecting only Java logs is insufficient.

Example test criteria for a safe log line:

```text
Must contain:
  op=orders.update-status.v1
  params=[p1:VARCHAR,p2:BIGINT,p3:BIGINT]
  sqlState=<valid code or UNAVAILABLE>

Must NOT contain:
  TEST_SECRET_MARKER_7F3
  tokens, passwords, JDBC URLs with credentials
  value-interpolated SQL, ResultSet data, unvetted exception messages
```

### Self-Assessment Questions

- Why shouldn't `SQLException.getMessage()` be placed verbatim into shared logs by default?
- How does keeping `p1:VARCHAR` differ from storing the string content passed to `setString(1, ...)`?
- When an error occurs in a batch, why does `getUpdateCounts()` not prove the entire transaction committed?
- Why can an SQL template with `?` placeholders still contain information that shouldn't be logged?
- If you need to trace errors within a request without logging user IDs, what kind of correlation ID should you use?
- Besides the repository logger, what other components might automatically record bound values?

### Key Takeaways

With JDBC, a good diagnostic record should answer **"which statement, what parameter types, which error group, at which stage?"** without needing to know **"which specific values did the user pass?"** Preserve the operation identifier, parameter order and `JDBCType`, `SQLState`, vendor code, normalized transaction/batch info, and an appropriate correlation ID. Use `PreparedStatement` to parameterize SQL, classify `SQLException` and `SQLWarning`, and protect the entire logging pipeline from error messages, SQL with literals, result data, and uncontrolled automatic capture. Sensitive details needed for investigation must go through a separate authorized process, not appear by default in operational logs.
