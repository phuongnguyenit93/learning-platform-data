# Collecting Warnings and Error Codes for Investigation

A Java application using **JDBC** may execute a valid SQL statement yet still receive warnings about how the driver or DBMS handled the data. When a query fails, `SQLException` provides far more than a message string: it carries **SQLState**, **vendor error codes**, chained SQL exceptions, root causes, and sometimes secondary errors raised during rollback or resource cleanup. Logging only `e.getMessage()` omits vital diagnostic facts; conversely, logging full `PreparedStatement` details and exceptions can leak SQL, bind values, or personal data.

In the **Operational Monitoring** chapter of the **JDBC** module, this lesson focuses on **collecting warnings and error codes for investigation** without distorting business behavior. We inspect `SQLWarning` across `Connection`, `Statement`, and `ResultSet`; analyze `SQLException`, `SQLState`, and vendor codes; traverse `getNextException()`, `cause`, `suppressed`, and `BatchUpdateException`; design structured log/metric/trace events; build Java examples using `DataSource`, `PreparedStatement`, and `ResultSet`; and test success, failure, and cleanup paths.

The goal is not logging as much as possible. **Effective operational diagnostics = sufficient technical detail to pinpoint causes, tied to context, without leaking sensitive data.** A `SQLWarning` does not automatically become a business error; conversely, a serious `SQLException` must never be swallowed merely because it was logged.

## 1. How Do Warnings, Errors, and Monitoring Events Differ?

| Signal | Typical JDBC API | Meaning | Normal action |
| --- | --- | --- | --- |
| **SQL warning** | `SQLWarning`, `getWarnings()` | Driver/DB reports a condition that does not necessarily stop results | Collect promptly, classify, and assess impact |
| **SQL failure** | `SQLException` from `executeQuery()`/`executeUpdate()` | JDBC operation did not complete normally | Preserve error; handle rollback/retry/fallback at the right layer |
| **Additional chained errors** | `SQLException.getNextException()` | Multiple SQL conditions accompanying one operation | Traverse with bounds and link to the same event |
| **Root or cleanup errors** | `getCause()`, `getSuppressed()` | Underlying driver/network error or failure during close/rollback | Preserve relationships; never let close errors mask primary failure |
| **Uncertain batch counts** | `BatchUpdateException` | One or more batch entries may have failed | Inspect update counts, transaction, and commit status |
| **System signals** | Pool metrics, query duration, DB server logs | Load, timeouts, connectivity, slow queries | Correlate for triage; never guess from one error code alone |

Not every warning belongs at `ERROR` log level. For example, a driver warning about an unsupported optional feature warrants verifying **actual behavior** and the application contract. Conversely, a connection-class `SQLState` failure demands a completely different response than invalid user input.

For APIs, distinguish **zero rows returned** from **a failed query** and **a successful query with warnings**. `ResultSet.next() == false` is not `SQLException`; having a `SQLWarning` does not by default invalidate SQL results.

## 2. Where Can SQLWarning Appear?

JDBC exposes warning inspection at three scopes:

| Origin | Getter method | Example context |
| --- | --- | --- |
| `Connection` | `Connection.getWarnings()` | Session- or connection-level warnings |
| `Statement` / `PreparedStatement` | `Statement.getWarnings()` | Warnings during SQL execution, statement config, or driver operations |
| `ResultSet` | `ResultSet.getWarnings()` | Warnings while reading/advancing cursor or converting data |

`SQLWarning` is a subclass of `SQLException`, yet plays a **warning** role and is rarely caught via `catch` as a failed query. Instead, the application must actively call `getWarnings()` on the open resource. Drivers may omit warnings for certain cases or attach them at a different scope depending on implementation.

Key points:

- `getWarnings()` returns `null` when no warning exists.
- One object can hold a **chain** of warnings; traverse the chain rather than reading only the head element.
- Warnings are not permanent history. JDBC defines `clearWarnings()`, and many operations/drivers automatically clear warnings when executing new commands or advancing cursors. **Collect near the point of occurrence**, before closing resources or issuing state-changing calls.
- Never retain `SQLWarning`/`Statement`/`ResultSet` references as “telemetry records” to inspect asynchronously after resources close. **Extract safe fields into plain Java values** inside the JDBC scope.
- `getWarnings()` itself can throw `SQLException`. If telemetry collection is best-effort, record observation errors separately instead of turning a successful query into a failure solely because warning inspection failed.

Scope example:

```java
try (Connection con = dataSource.getConnection();
     PreparedStatement ps = con.prepareStatement(
             "SELECT id, full_name FROM customers WHERE status = ?")) {

    ps.setString(1, "ACTIVE");
    try (ResultSet rs = ps.executeQuery()) {
        SQLWarning statementWarning = ps.getWarnings();
        // Read/extract warnings while statement remains open.

        while (rs.next()) {
            long id = rs.getLong("id");
            String name = rs.getString("full_name");
            // Process row; do not log PII by default.

            SQLWarning rowWarning = rs.getWarnings();
            // Collect early if row-level warnings require tracking.
        }
    }
    SQLWarning connectionWarning = con.getWarnings();
}
```

This illustrative snippet requires importing `java.sql.Connection`, `PreparedStatement`, `ResultSet`, `SQLWarning`, and an initialized `DataSource dataSource`. It **does not log warnings yet**; the following sections show safe extraction. Never retain warning references beyond scope assuming they represent durable history.

## 3. Properties to Extract from SQLWarning

A `SQLWarning` can provide:

- `getSQLState()`: five-character SQL state code if reported per convention; may be `null` or non-standard on some drivers.
- `getErrorCode()`: vendor warning/error `int` specific to DB/driver; `0` does not always mean “no problem”.
- `getMessage()`: textual description **with no safety guarantee for logging**.
- `getNextWarning()` or `getNextException()` chain: subsequent warnings and chained SQL items.

For safe collection, log fields such as `query_id`, `source=statement`, `sql_state`, `vendor_code`, `warning_index`, and duration. Never log `getMessage()` by default: drivers can embed SQL text, constraint-violating values, or database contents inside messages.

Technical note: `SQLWarning.getNextWarning()` is specified to walk chained `SQLWarning` instances. If an unexpected non-warning `SQLException` appears in the chain, `getNextWarning()` may throw an `Error` per API spec. A resilient diagnostic collector can walk via `getNextException()`, check each element's runtime type, bound iteration count, and flag anomalies rather than assuming every node in the chain is a warning.

## 4. Understanding SQLState: Two-Character Class and Three-Character Subclass

`SQLException.getSQLState()` typically returns a **five-character** code. The first two characters denote the **class**; the next three specify the condition. Standards conformance and driver support govern exact meanings. You can query `DatabaseMetaData.getSQLStateType()` to check whether the driver reports X/Open or SQL-standard conventions, though this does not guarantee universal adherence across every vendor code.

| SQLState class | Common meaning | Investigation direction |
| --- | --- | --- |
| `01` | Warning | Check timing, driver, config, and policy-approved truncation/downgrades |
| `02` | No data per SQLState convention | Check actual operation; do not treat every `02` as a severe exception |
| `08` | Connection exception | Network, DB server, pool, session, credentials/availability |
| `21` | Cardinality violation | Row count did not match operation expectations |
| `22` | Data exception | Type conversion, out-of-range value, division by zero, or overflow |
| `23` | Integrity constraint violation | PK, UNIQUE, FK, CHECK, NOT NULL |
| `24` | Invalid cursor state | Closed result set, cursor position, post-close access |
| `25` | Invalid transaction state | Transaction/commit/rollback and auto-commit state |
| `28` | Authorization/authentication issue per SQL convention | User/role/credentials and DB auth config |
| `40` | Transaction rollback | Deadlock, serialization failure, DB-initiated rollback |
| `42` | Syntax error or access rule violation per SQLState | SQL/DDL/schema/privileges; inspect vendor code |

For example, **PostgreSQL** uses `23505` for `unique_violation` and `40001` for `serialization_failure`. These are useful when the PostgreSQL driver emits matching SQLStates, **not a guarantee every DBMS uses those exact subcodes**. Class `08` points to connection faults, yet never authorize blind retries of write operations solely because class `08` appeared.

Analysis rules:

1. Retain the **full code** when valid to distinguish detailed error types.
2. Use the **two-character class** for aggregate dashboards and alerts without losing the full code in restricted investigation events.
3. Attach `db_alias`/driver/version and a stable `query_id`; the same vendor code can mean different things across DBs.
4. Never decide retries solely from `startsWith("40")`: check idempotency, whether the transaction already committed, and the specific fault.
5. When `null` or malformed, record `UNKNOWN`—never throw during observation.

**SQLState is not a business domain language.** The JDBC layer classifies storage failures; the application layer decides which API codes to return or what users can fix. Never leak vendor SQLState checks into domain entities.

## 5. Vendor Error Codes: Supporting Clues, Not Global Keys

`SQLException.getErrorCode()` returns a DBMS-specific integer. Paired with `SQLState`, it separates cases where SQLState is coarse. However:

- Never compare vendor codes from Oracle, PostgreSQL, SQL Server, and MySQL as if they shared one numbering table.
- Never use `getErrorCode() == 0` to ignore an exception.
- Never allow user-supplied driver names as free-form metric fields; use **preconfigured aliases**.
- Never attach raw `getMessage()` to events just because the error code seems sparse.

An investigation event should look like:

```text
event=jdbc.error
query_id=orders.reserve-stock.v1
db_alias=orders-primary
phase=execute
sql_state=23505
sql_class=23
vendor_code=0
trace_id=6dd694a7-96e1-4858-96e7-ccf2f3f6d608
```

These values illustrate the schema only—**not a claim that `23505` specifically fires on inventory reservation**. `query_id`, `db_alias`, and `phase` are application-controlled allowlist values, never taken verbatim from caller input.

## 6. Distinguishing SQLException Branches

JDBC defines exception subclasses hinting at recovery behavior:

| Class | Directional meaning | What to avoid |
| --- | --- | --- |
| `SQLTransientException` | Operation might succeed on retry once a transient condition clears | Never retry endlessly or replay ambiguous commits |
| `SQLNonTransientException` | Unlikely to succeed on immediate retry without fixing the cause | Never treat every failure as “brief disconnect” |
| `SQLRecoverableException` | Requires recovery steps, typically obtaining a new connection | Never keep using the broken connection as if healthy |
| `SQLTransientConnectionException` | Transient connection failure branch | Still inspect pool/network and transaction state |
| `SQLNonTransientConnectionException` | Non-transient connection failure branch | Check config/credentials/DB |
| `SQLTransactionRollbackException` | Driver reports transaction rolled back under conflict | Retry only if business logic supports it and full tx is safe |
| `SQLIntegrityConstraintViolationException` | Constraint violation per JDBC classification | Check input/schema; may be expected business conflict |
| `SQLTimeoutException` | Driver/JDBC-reported timeout | Never assume `commit()` definitely did not happen |
| `SQLFeatureNotSupportedException` | API/feature unsupported by driver | Implement fallback or adjust configuration |
| `BatchUpdateException` | Batch failed; provides update counts | Never assume all items rolled back |

These classes do not form a complete “retry vs. don't retry” decision tree. For instance, `SQLTransientConnectionException` can still invalidate the current connection; `SQLRecoverableException` demands connection recovery without telling you whether the business write is safe to replay.

**A sound strategy answers two separate questions:**

1. *Is the failure source recoverable?* — based on class, SQLState, vendor code, pool, and DB health.
2. *Is the unit of work safe to re-execute?* — based on idempotency, transaction boundaries, commit state, and side effects.

Never let the telemetry collector initiate retries itself. Telemetry emits signals; the application/transaction runner owns control flow.

## 7. Do Not Ignore getNextException(), Cause, and Suppressed

`SQLException` carries multiple error links:

```text
SQLException A (primary failure in executeBatch)
  ├─ getNextException() ---> SQLException B (batch item error)
  │                             └─ getNextException() ---> SQLException C
  ├─ getCause() ---------> Throwable D (underlying driver/network error)
  └─ getSuppressed() ----> SQLException E (ResultSet.close error)
                          SQLException F (Connection.close error)
```

`getNextException()` **is not the same as** `getCause()`. Chained SQL exceptions often carry distinct operational meaning, especially in batching. `getSuppressed()` commonly appears when `try-with-resources` encounters a primary exception and closing `ResultSet`, `PreparedStatement`, or `Connection` also fails.

Example:

```java
SQLException queryFailure = new SQLException("Query failed", "08006", 100);
SQLException cleanupFailure =
        new SQLException("Connection close failed", "08003", 101);
queryFailure.addSuppressed(cleanupFailure);

// Never log getMessage() in production if it may contain sensitive data.
System.out.println(queryFailure.getSQLState());
System.out.println(queryFailure.getErrorCode());
System.out.println(queryFailure.getSuppressed().length);
```

When handling errors, **never replace the primary exception just to log quickly**:

```java
try (Connection con = dataSource.getConnection();
     PreparedStatement ps = con.prepareStatement(sql)) {
    // ...
} catch (SQLException failure) {
    diagnosticCollector.record(failure);  // Do not throw a replacement error.
    throw failure;                        // Preserve root, next, and suppressed.
}
```

This is an illustrative snippet; `diagnosticCollector` and `sql` are defined by the application. When wrapping an exception into another type, preserve `cause` so SQLState and diagnostic links are not lost. Some drivers also implement `SQLException.iterator()` to walk linked exceptions; the example below traverses explicitly to **bound depth and identify link edges**.

**No unbounded traversal:** telemetry code must cap visited nodes, detect cycles, and tolerate abnormally deep cause/next/suppressed graphs. Likewise, never let the collector itself throw a new exception that masks the original SQL error.

## 8. Designing a Structured Event Schema

Instead of writing `logger.error("SQL failed: " + ps + e)`, define fixed fields:

| Field | Illustrative value | Origin/scope |
| --- | --- | --- |
| `event` | `jdbc.warning`, `jdbc.error`, `jdbc.query.completed` | Constant in code |
| `query_id` | `customers.lookup.v1` | Static query ID, never raw SQL |
| `db_alias` | `customer-primary` | Configured alias, never credentialed JDBC URL |
| `phase` | `borrow`, `prepare`, `execute`, `fetch`, `commit`, `close` | Allowlisted set |
| `origin` | `connection`, `statement`, `result_set` | Warning scope |
| `sql_state` | `08006`, `23505`, or `UNKNOWN` | Format-validated |
| `sql_class` | `08`, `23`, or `UNKNOWN` | Used for aggregation |
| `vendor_code` | Integer | Avoid putting into overly broad metric labels |
| `exception_family` | `TRANSIENT`, `RECOVERABLE`, `OTHER` | Stable classification |
| `warning_index` | `0`, `1`, `2` | Position in warning chain |
| `trace_id` | System-generated UUID | Link events of the same request |
| `duration_ms` | `82` | `System.nanoTime()` elapsed duration |
| `outcome` | `success`, `failure` | Confirmed outcome for the measured scope |

Fields **excluded from default logs**: bind parameters, passwords, tokens, emails, request bodies, `ResultSet` contents, `PreparedStatement.toString()`, raw JDBC URLs, data-bearing exception messages, and literal-interpolated SQL.

For tracing and metrics, **cardinality** matters just as much: `query_id` should come from a small catalog, `sql_class` stays small, and `trace_id` belongs only in **logs/spans**, never as a metric label. Parameters like `customer_id` or emails definitely must not become metric labels.

## 9. Java Example: Warning and Error Collector Without Sensitive Data Logging

This example uses **Java 17+** and `java.util.logging`, requiring no external logging dependencies. To stay safe, the collector logs only normalized codes and code-defined labels; it **never calls `getMessage()`**, never serializes throwables, and never writes SQL or bind values.

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLNonTransientException;
import java.sql.SQLRecoverableException;
import java.sql.SQLTimeoutException;
import java.sql.SQLTransactionRollbackException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLTransientException;
import java.sql.SQLWarning;
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Locale;
import java.util.Queue;
import java.util.Set;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class JdbcSafeDiagnostics {
    private static final int MAX_NODES = 24;

    private JdbcSafeDiagnostics() {}

    private record Node(Throwable error, String edge) {}

    public static String safeSqlState(String state) {
        if (state == null || !state.matches("[A-Za-z0-9]{5}")) {
            return "UNKNOWN";
        }
        return state.toUpperCase(Locale.ROOT);
    }

    public static String sqlClass(String state) {
        String normalized = safeSqlState(state);
        return "UNKNOWN".equals(normalized)
                ? "UNKNOWN" : normalized.substring(0, 2);
    }

    public static String family(SQLException sql) {
        if (sql instanceof SQLWarning) return "WARNING";
        if (sql instanceof SQLTimeoutException) return "TIMEOUT";
        if (sql instanceof SQLTransactionRollbackException) {
            return "TX_ROLLBACK";
        }
        if (sql instanceof SQLRecoverableException) return "RECOVERABLE";
        if (sql instanceof SQLTransientConnectionException) {
            return "TRANSIENT_CONNECTION";
        }
        if (sql instanceof SQLNonTransientConnectionException) {
            return "NONTRANSIENT_CONNECTION";
        }
        if (sql instanceof SQLFeatureNotSupportedException) {
            return "UNSUPPORTED_FEATURE";
        }
        if (sql instanceof BatchUpdateException) return "BATCH";
        if (sql instanceof SQLTransientException) return "TRANSIENT";
        if (sql instanceof SQLNonTransientException) return "NONTRANSIENT";
        return "SQL_EXCEPTION";
    }

    // Pass only queryId and origin from approved constant sets.
    public static void warnings(
            Logger log, String queryId, String origin, SQLWarning head) {

        Set<SQLException> seen =
                Collections.newSetFromMap(new IdentityHashMap<>());
        SQLException current = head;
        int index = 0;
        while (current != null && index < MAX_NODES
                && seen.add(current)) {
            String state = safeSqlState(current.getSQLState());
            String kind = current instanceof SQLWarning
                    ? "WARNING" : "CHAINED_EXCEPTION";

            log.log(Level.WARNING,
                    "event=jdbc.warning query_id={0} origin={1} "
                    + "warning_index={2} kind={3} sql_state={4} "
                    + "sql_class={5} vendor_code={6}",
                    new Object[] {
                        queryId, origin, index, kind, state,
                        sqlClass(state), current.getErrorCode()
                    });

            current = current.getNextException();
            index++;
        }
        if (current != null) {
            log.log(Level.WARNING,
                    "event=jdbc.warning_chain_truncated query_id={0} "
                    + "origin={1}", new Object[] {queryId, origin});
        }
    }

    // Traverse next, cause, suppressed without logging messages/stack traces.
    public static void error(
            Logger log, String queryId, String phase, SQLException root) {

        Queue<Node> pending = new ArrayDeque<>();
        Set<Throwable> seen =
                Collections.newSetFromMap(new IdentityHashMap<>());
        pending.add(new Node(root, "root"));
        int count = 0;

        while (!pending.isEmpty() && count < MAX_NODES) {
            Node node = pending.remove();
            Throwable failure = node.error();
            if (!seen.add(failure)) {
                continue;
            }
            count++;

            if (failure instanceof SQLException sql) {
                String state = safeSqlState(sql.getSQLState());
                log.log(Level.WARNING,
                        "event=jdbc.error query_id={0} phase={1} "
                        + "edge={2} sql_state={3} sql_class={4} "
                        + "vendor_code={5} family={6}",
                        new Object[] {
                            queryId, phase, node.edge(), state,
                            sqlClass(state), sql.getErrorCode(), family(sql)
                        });
                if (sql.getNextException() != null) {
                    pending.add(new Node(sql.getNextException(), "next"));
                }
            } else {
                log.log(Level.WARNING,
                        "event=jdbc.error_related query_id={0} "
                        + "phase={1} edge={2} kind=NON_SQL_THROWABLE",
                        new Object[] {queryId, phase, node.edge()});
            }

            if (failure.getCause() != null) {
                pending.add(new Node(failure.getCause(), "cause"));
            }
            for (Throwable suppressed : failure.getSuppressed()) {
                if (suppressed != null) {
                    pending.add(new Node(suppressed, "suppressed"));
                }
            }
        }

        if (!pending.isEmpty()) {
            log.log(Level.WARNING,
                    "event=jdbc.error_chain_truncated query_id={0} "
                    + "phase={1}", new Object[] {queryId, phase});
        }
    }
}
```

### Design Decisions and Limitations

- `Collections.newSetFromMap(new IdentityHashMap<>())` tracks **exact `Throwable` object identities**, preventing infinite loops on cyclic chains. `MAX_NODES` bounds log volume if an exception carries an unusually long chain.
- `SQLState` is validated to match 5 alphanumeric characters, falling back to `UNKNOWN` otherwise. `getErrorCode()` is logged numerically without interpreting vendor meaning out of context.
- `getNextException()`, `getCause()`, and `getSuppressed()` are distinguished via `edge` while **never** printing `getMessage()` on any node.
- `family()` produces labels from a finite set. Unrecognized exception classes map to `SQL_EXCEPTION` rather than using arbitrary class names as metric labels.
- Warning collection uses `getNextException()` so it never assumes every node is a `SQLWarning`; non-warning nodes are flagged `CHAINED_EXCEPTION`.
- Inputs `queryId`, `origin`, and `phase` **must be application constants/enums**, never raw request inputs. If mapping external values, validate against an allowlist before logging.
- In real deployments, apply rate limiting or aggregation by frequency and source so a warning repeating millions of times cannot flood log storage.

**This collector must never alter SQL behavior.** If a logger appender fails or stalls, whether to continue or fail-closed is a separate operational policy. Normally, isolate telemetry errors from business outcomes and never let logging exceptions mask the primary `SQLException`.

## 10. Integrating with DataSource, PreparedStatement, and ResultSet

A repository can invoke the collector after `executeQuery()`, during result reads, and on error paths. To prevent a failing `getWarnings()` from breaking business results, wrap **warning inspection** in a best-effort helper.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLWarning;
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class CustomerLookup {
    private static final String QUERY_ID = "customers.lookup-active.v1";
    private static final String SQL = """
            SELECT id FROM customers
            WHERE email = ? AND status = ?
            """;

    @FunctionalInterface
    private interface WarningReader {
        SQLWarning read() throws SQLException;
    }

    private final DataSource source;
    private final Logger log;

    public CustomerLookup(DataSource source, Logger log) {
        this.source = source;
        this.log = log;
    }

    private void inspectWarnings(
            String origin, WarningReader reader) {
        try {
            JdbcSafeDiagnostics.warnings(
                    log, QUERY_ID, origin, reader.read());
        } catch (SQLException inspectionFailure) {
            // Do not alter query outcome just because warning inspection failed.
            try {
                JdbcSafeDiagnostics.error(
                        log, QUERY_ID, "warning_inspection", inspectionFailure);
            } catch (RuntimeException loggingFailure) {
                inspectionFailure.addSuppressed(loggingFailure);
                // No fallback log sink guaranteed to work.
            }
        } catch (RuntimeException loggingFailure) {
            // Observation layer errors must not alter query results.
            // Logging/collector health should be monitored independently.
        }
    }

    public Optional<Long> findActiveCustomerId(String email)
            throws SQLException {

        long started = System.nanoTime();
        Optional<Long> result;
        try (Connection con = source.getConnection();
             PreparedStatement ps = con.prepareStatement(SQL)) {

            ps.setString(1, email);       // Never log email.
            ps.setString(2, "ACTIVE");
            ps.setQueryTimeout(10);       // Applied per driver support.

            try (ResultSet rs = ps.executeQuery()) {
                inspectWarnings("statement", ps::getWarnings);

                if (rs.next()) {
                    long id = rs.getLong("id");
                    if (rs.wasNull()) {
                        throw new SQLException("Unexpected NULL customers.id");
                    }
                    result = Optional.of(id);
                } else {
                    result = Optional.empty();
                }

                inspectWarnings("result_set", rs::getWarnings);
            }

            inspectWarnings("connection", con::getWarnings);
        } catch (SQLException failure) {
            try {
                JdbcSafeDiagnostics.error(
                        log, QUERY_ID, "query_or_cleanup", failure);
            } catch (RuntimeException loggingFailure) {
                failure.addSuppressed(loggingFailure);
            }
            throw failure; // Propagate failure to transaction/app layer.
        }

        long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
        try {
            log.log(Level.FINE,
                    "event=jdbc.query.completed query_id={0} duration_ms={1}",
                    new Object[] {QUERY_ID, durationMs});
        } catch (RuntimeException loggingFailure) {
            // Query and resource close already succeeded; log error does not invert result.
        }
        return result;
    }
}
```

This Java 17+ example assumes table `customers(id, email, status)` and a DB account with `SELECT` privileges. `CustomerLookup` puts neither `ResultSet` values nor `email` into events, and rethrows `SQLException` rather than turning DB errors into `Optional.empty()`. `try-with-resources` closes `ResultSet → PreparedStatement → Connection` on completion or error.

**Be clear on the scope of this example:**

1. `inspectWarnings("statement", ...)` checks warnings after execution; `inspectWarnings("result_set", ...)` checks after reading the row. If your app must capture warnings **per `rs.next()` step**, call it inside the loop before the next cursor move clears prior warnings.
2. `Connection.getWarnings()` runs while the connection is still open, not after `close()`. If the connection emitted an early warning that was cleared by a later call, the final read cannot reconstruct it.
3. `WarningReader` decouples observation from business logic. If `getWarnings()` fails, the code logs a safe diagnostic event while preserving the query result; if an application treats warnings as mandatory failures, define an explicit policy instead.
4. `result` is returned only after the entire `try-with-resources` block closes cleanly. If `close()` throws `SQLException`, the method does not log “completed” and return false success.
5. Without a uniqueness constraint in the DB, SQL could match multiple rows for the same email/status. If the contract demands exactly one row, enforce constraints/queries and tests accordingly; this example illustrates reading the first row.
6. `trace_id` is omitted here because it must arrive from a safe application/request context; never derive correlation IDs from `email`.

## 11. BatchUpdateException: Diagnosing Individual Entries Without Leaking Payloads

When `PreparedStatement.executeBatch()` or `executeLargeBatch()` fails, JDBC throws `BatchUpdateException`. Beyond `SQLState` and vendor codes, it exposes **update counts**:

| Value | Meaning | How to record |
| --- | --- | --- |
| Number `>= 0` | Affected rows reported by driver for that entry | Aggregate if appropriate; never treat as proof of commit |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Entry executed without reliable row count | Count in a separate bucket |
| `Statement.EXECUTE_FAILED` (`-3`) | Entry reported failed while driver continued processing | Count in a separate bucket |
| No corresponding array entry | Driver may have stopped on first error or reported partially | Mark remainder **unknown**; never assume success |

Safe statistics extraction example:

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;

public final class BatchDiagnostics {
    private BatchDiagnostics() {}

    public record BatchSummary(
            int reportedEntries,
            int knownSuccess,
            int successNoInfo,
            int failedEntries,
            int unrecognizedCodes,
            int notReported) {}

    public static BatchSummary summarizeBatch(
            BatchUpdateException error, int submitted) {
        if (submitted < 0) {
            throw new IllegalArgumentException("submitted must be non-negative");
        }
        long[] counts = error.getLargeUpdateCounts();
        if (counts == null) {
            counts = new long[0];
        }
        int success = 0;
        int noInfo = 0;
        int failed = 0;
        int unrecognized = 0;

        for (long count : counts) {
            if (count >= 0) {
                success++;
            } else if (count == Statement.SUCCESS_NO_INFO) {
                noInfo++;
            } else if (count == Statement.EXECUTE_FAILED) {
                failed++;
            } else {
                unrecognized++;
            }
        }

        // Unreported count does not mean entry definitely failed.
        int notReported = Math.max(0, submitted - counts.length);
        return new BatchSummary(counts.length,
                success, noInfo, failed, unrecognized, notReported);
    }
}
```

`BatchDiagnostics` is a standalone illustrative class; `getLargeUpdateCounts()` comes from modern JDBC. When using `executeBatch()` on older drivers, verify support or fall back to `getUpdateCounts()` with `int[]`. Unrecognized values in `unrecognizedCodes` and omitted items in `notReported` require investigation—**never classify them as certain success or failure**. Watch out for large row counts, drivers returning `SUCCESS_NO_INFO`, and whether a driver stops or continues on batch errors.

**Never log** bound parameter arrays, customer email/ID lists, `PreparedStatement.toString()`, or per-row `SQLException.getMessage()`. Log only static `batch_id`, submitted size, reported count length, failed/no-info counts, and error codes. Even counts can be business-sensitive depending on context; consider job-level aggregation only.

**Critical boundary:** items marked “executed successfully” in update counts **do not prove the transaction committed**. If the batch sits inside a transaction that rolls back on error, executed statements are undone. If `commit()` later drops connectivity, apply idempotency/reconciliation rather than drawing conclusions from `updateCounts`.

## 12. Transactions, Connection State, and Retryability

When analyzing an exception, never separate it from transaction state:

```text
execute DML succeeds
  |
  +-- commit returns success  -> record transaction completed
  |
  +-- commit throws net error -> commit outcome may be unknown
  |
  +-- rollback succeeds       -> rollback requested on transaction
  |
  +-- rollback also throws    -> state cannot be confirmed from client
```

If `SQLException` happens **before** a transaction starts, code only needs to handle connection validity and cleanup. If an error happens mid-transaction, the application/transaction owner normally rolls back, preserves the failure, and restores connection state only once the transaction has safely ended.

Operational signals to connect:

- `SQLState class 08` or `SQLRecoverableException`: check connection health; never blindly reuse the old connection or replay a write with an ambiguous outcome.
- `SQLTransactionRollbackException` or class `40`: classify rollback/deadlock/serialization; verify whether the **entire transaction** can retry, never just the final statement.
- `SQLIntegrityConstraintViolationException` or class `23`: may be expected input/business conflict, or a schema regression or race; check `query_id` and rate.
- `SQLTimeoutException`: query timeout and network timeout have different scopes; if raised at commit, reconcile.
- `rollback()` or `close()` errors: attach as suppressed if a primary error exists, and route suspect connections to the pool/driver invalidation mechanism per provider contract.

Telemetry should emit **`phase=execute/commit/rollback/close`** instead of a flat “SQL error”. The exact same `08006` during borrow versus during commit carries drastically different business risk.

**Never shut down the entire pool because one query threw an exception.** Connection pools manage validation and eviction internally. Repositories/services simply close their logical handles and propagate errors; only the lifecycle owner closes the pool on app shutdown.

## 13. Distinguishing Expected Errors from Actionable Operational Alerts

Not every `SQLException` merits paging on-call. Constraint violations from bad user inputs may be routine business errors, whereas consecutive connection failures signal a DB outage.

| Signal | Can it be normal behavior? | Investigate or alert when |
| --- | --- | --- |
| `23` / `23505` | Duplicate record creation handled per contract | Unusual spike post-release or unexpected conflicts |
| `22` | Bad input types/ranges before validation | Sudden spike or system generating corrupt data |
| `40` | Expected transaction retries under write contention | Deadlocks/serialization errors climb and retries exhaust |
| `08` | Rare transient network glitch | Multiple instances failing, pool saturating, DB unavailable |
| `28` | Misconfigured credentials/roles | Post-rollout failure to authenticate new connections |
| `42` | SQL/schema/permission drift | Immediately after migration/deploy, a `query_id` starts failing |
| `01` / SQLWarning | Known and accepted warning | New warning type appears, repeats endlessly, or indicates truncation/downgrade |
| Timeout | Client-configured cancellation/limit | Rises alongside p95/p99 latency, connection waits, DB active queries |

**Alerts must reflect measured signals and service objectives**, never one rigid threshold applied across all systems. A service handling millions of queries may see a few constraint errors per minute normally, while an hourly job warrants attention on a single error.

Do not equate **warning count** with **queries having warnings**: a single query can emit multiple warnings, and drivers may surface warnings across multiple calls. To compute the percentage of “queries with warnings”, deduplicate by request/operation ID.

## 14. Metrics for Trend Detection

Useful metrics:

| Suggested metric | Type | Recommended labels |
| --- | --- | --- |
| `jdbc_query_total` | Counter | `query_id`, `outcome`, `db_alias` |
| `jdbc_query_duration_seconds` | Histogram | `query_id`, `db_alias` |
| `jdbc_sql_warning_total` | Counter | `query_id`, `origin`, `sql_class` |
| `jdbc_sql_error_total` | Counter | `query_id`, `phase`, `sql_class` |
| `jdbc_batch_failure_total` | Counter | `batch_id`, `sql_class` |
| `jdbc_transaction_rollback_total` | Counter | `db_alias`, `reason_family` |
| `jdbc_pool_active_connections` | Gauge (pool-provided) | `pool_alias` |
| `jdbc_pool_pending_requests` | Gauge | `pool_alias` |
| `jdbc_pool_connection_wait_seconds` | Histogram | `pool_alias` |

Metric names are design examples only; HikariCP, Micrometer, OpenTelemetry, and other frameworks follow their own conventions. **Never put emails, account keys, dynamic query text, SQL messages, trace IDs, or vendor messages into labels**, as they leak data and explode cardinality.

When vendor-code detail is needed, rely on **safe event logs carrying `trace_id`**, or map a small curated code list. Vendor error codes are integers and not necessarily bounded across every DBMS. Aggregate dashboards typically need only `sql_class`, `family`, and `phase`.

**Never turn metrics into a “copy of query data”.** For instance, per-operation `rows_affected` paired with an ID could reveal an account's state; stick to per-query histograms/aggregates or omit if not operationally needed.

## 15. Tracing: Propagate Context Without Duplicating Sensitive Data

Distributed tracing connects HTTP request → service → repository → JDBC → DB. A JDBC span should carry:

- Fixed operation name like `jdbc.customers.lookup-active.v1`.
- Approved DB/pool alias—not a password-bearing JDBC URL.
- Duration and success/failure status.
- Normalized `SQLState` or error family where appropriate.
- System-generated technical trace/span IDs, never derived from customer data.

Avoid attaching:

- `PreparedStatement.toString()`.
- SQL with literals, bind parameters, BLOB/CLOB, or emails/addresses/phone numbers.
- Raw `SQLException.getMessage()` or full stack traces if trace storage lacks strict data controls.
- Arbitrary request/response values inside cross-service baggage.

**Auto-instrumentation may capture differently than your DAO code.** Audit JDBC agents, SQL proxies, APM collectors, and database server configurations. A DAO logging only error codes does not prevent an external agent from capturing bind values.

A clean, actionable diagnostic trace looks like:

```text
trace_id=<generated>
  HTTP POST /reservations           420 ms
    ReservationService.place         390 ms
      JDBC query orders.reserve.v1   370 ms
        sql_class=40
        phase=commit
```

This reveals the **execution path** and **failure stage** without exposing product IDs, customer IDs, or SQL parameters. Class `40` at `phase=commit` signals checking transaction semantics and DB logs—not an invitation to auto-retry blindly.

## 16. Correlating with Connection Pool and Database Logs

A lone error code rarely pinpoints a root cause. Cross-check multiple sources:

```mermaid
flowchart LR
    App[JDBC DAO: query_id, SQLState, phase] --> Obs[Observability]
    Pool[Pool: active, idle, pending, timeouts] --> Obs
    Driver[Driver: connectivity, timeouts, version] --> Obs
    DB[Database: sessions, locks, errors] --> Obs
    Obs --> Triage[Triage by trace and timestamp]
```

Typical scenarios:

1. **`08` rising alongside pool pending:** check DB availability, network, connection count, and borrow time.
2. **`40` rising alongside transaction latency:** check deadlocks, lock contention, isolation, and table update ordering.
3. **`42` spiking right after deploy:** check migrations and DB role privileges; find which `query_id` mismatches the schema.
4. **`23` rising during batch import:** inspect source data and constraints without logging PII records during triage.
5. **Driver capability warnings rising after upgrade:** inspect driver behavior, result set types, bind types, and API usage rather than silencing warnings.

Systems often have multiple pools and DBs. Use **configured** `db_alias` or `pool_alias` values, not raw hostnames or secret-bearing connection strings as labels.

## 17. Runbook for Investigating an SQLException Spike

When the system detects abnormal JDBC errors, follow a minimum workflow:

1. **Determine scope:** service, deploy version, time window, DB alias/pool, `query_id`s, and affected request counts.
2. **Read error codes:** SQLState class, full SQLState (if valid), vendor code, exception family, and failure phase.
3. **Check warnings:** did `SQLWarning` precede the error? Are new warning types appearing?
4. **Correlate pool/DB:** active/pending/idle, connection wait, query latency, deadlocks, DB uptime, and server errors.
5. **Separate business conflicts:** distinguish an expected `UNIQUE` constraint rejection from an outage or schema regression.
6. **Check transaction boundary:** did failure happen before `execute`, during `execute`, after `commit`, or at `close`? Is there risk of an ambiguous commit outcome?
7. **Execute recovery:** bounded safe retries, disable failing path, rollback/reconcile, restore DB, or fix configuration.
8. **Document and prevent recurrence:** root cause, trigger conditions, regression tests, needed alerts/metrics, and ensuring no sensitive data leaks during investigation.

If raw exception messages are genuinely required to diagnose an obscure vendor error, use an **authorized, narrow-scoped, time-bounded, data-controlled diagnostic procedure**. Never turn on raw SQL/bind logging across all of production to inspect one request.

## 18. Unit Testing Error Collectors and Chain Traversal

To test the collector, use JUnit 5 with an in-memory `java.util.logging.Handler`. Tests require no real DB yet must confirm **warning/error traversal is bounded, invalid SQLStates normalize to UNKNOWN, and secrets inside messages never appear**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.SQLException;
import java.sql.SQLWarning;
import java.util.ArrayList;
import java.util.List;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import org.junit.jupiter.api.Test;

class JdbcSafeDiagnosticsTest {
    private static final class CaptureHandler extends Handler {
        final List<LogRecord> records = new ArrayList<>();

        @Override public void publish(LogRecord record) {
            records.add(record);
        }
        @Override public void flush() {}
        @Override public void close() {}
    }

    @Test
    void errorChainDoesNotLogSecrets() {
        Logger logger = Logger.getLogger("jdbc-diagnostics-test");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);
        CaptureHandler handler = new CaptureHandler();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);
        try {
            SQLException root = new SQLException(
                    "email=private@example.invalid", "23505", 10);
            SQLException next = new SQLException(
                    "SECRET_TEST_TOKEN", "08006", 20);
            SQLException cleanup = new SQLException(
                    "password=do-not-print", "08003", 30);
            root.setNextException(next);
            root.addSuppressed(cleanup);

            JdbcSafeDiagnostics.error(
                    logger, "customers.insert.v1", "execute", root);

            String all = handler.records.stream()
                    .map(r -> {
                        StringBuilder b = new StringBuilder(r.getMessage());
                        Object[] args = r.getParameters();
                        if (args != null) {
                            for (Object value : args) {
                                b.append(' ').append(value);
                            }
                        }
                        return b.toString();
                    })
                    .reduce("", (a, b) -> a + "\n" + b);

            assertTrue(all.contains("23505"));
            assertTrue(all.contains("08006"));
            assertTrue(all.contains("suppressed"));
            assertFalse(all.contains("private@example.invalid"));
            assertFalse(all.contains("SECRET_TEST_TOKEN"));
            assertFalse(all.contains("do-not-print"));
            assertEquals("UNKNOWN",
                    JdbcSafeDiagnostics.safeSqlState("not-valid"));
        } finally {
            logger.removeHandler(handler);
        }
    }

    @Test
    void warningChainIsCapturedWithoutRawMessage() {
        Logger logger = Logger.getLogger("jdbc-warning-test");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);
        CaptureHandler handler = new CaptureHandler();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);
        try {
            SQLWarning first =
                    new SQLWarning("secret warning one", "01000", 12);
            SQLWarning second =
                    new SQLWarning("secret warning two", "01004", 13);
            first.setNextWarning(second);

            JdbcSafeDiagnostics.warnings(
                    logger, "reports.export.v1", "statement", first);

            assertEquals(2, handler.records.size());
            assertTrue(handler.records.stream().noneMatch(
                    r -> r.getMessage().contains("secret warning")));
        } finally {
            logger.removeHandler(handler);
        }
    }
}
```

In real tests, inspect `LogRecord.getParameters()` as well, because formatters interpolate those arguments into final log lines. Above, the error test inspects both message and parameters; the warning branch passes only **validated codes and labels**, never warning message strings.

**Unit test limitation:** this proves the collector never logs `getMessage()`, not that JDBC drivers, proxies, APMs, or DB servers lack separate logging channels. Integration tests matching your production setup are required next.

## 19. Integration Testing: Real Drivers, Pools, and Databases

An integration suite should use production-representative drivers, DBMSs, and connection pools. Tools like Testcontainers with JUnit 5 can spin up PostgreSQL or MySQL cleanly without harming production databases.

| Scenario | What to verify |
| --- | --- |
| Clean query with no warnings | `getWarnings()` may return null; no spurious warning events emitted |
| Driver actually raises a warning | Warning captured before being cleared, with accurate origin and code |
| Calling `Statement.clearWarnings()` | Warning chain clears per driver contract |
| Known constraint violation (e.g. PostgreSQL unique) | Driver-accurate SQLState and vendor code; no duplicate data logged |
| SQL syntax error | Actual class `42`/vendor code recorded with accurate `query_id` |
| Invalid connection or brief DB disconnect | Error origin classified, broken connection evicted by pool, zero leaks |
| Query/fetch timeout | Actual SQLState/class and exception subclass; connections released |
| Failing batch entries | `BatchUpdateException` and counts read cleanly; rollback verified in DB |
| Error in `ResultSet.next()` plus `close()` error (mock/proxy) | Primary read error preserved, cleanup error attached as suppressed |
| Commit timeout/disconnect | Never assumes rollback; supports reconciliation by request ID |
| Driver and pool upgrades | Metric/log names stay bounded; warnings preserved or deliberately updated |
| SQL proxy/APM/DB slow logs | Synthetic canary PII/tokens never appear in unauthorized sinks |

**Warnings often depend on DB, driver, and session settings.** Never assert “every driver must emit warning X for the same SQL” without vendor documentation and reproducible conditions. Unit-test synthetic `SQLWarning`s to verify collector mechanics, then integration-test warnings explicitly supported by your target environment.

A simple diagnostic check on test PostgreSQL:

```sql
CREATE TABLE users_for_test (
    id BIGINT PRIMARY KEY,
    email VARCHAR(120) NOT NULL UNIQUE
);

INSERT INTO users_for_test VALUES (1, 'test@example.invalid');
INSERT INTO users_for_test VALUES (2, 'test@example.invalid');
-- Second insert violates UNIQUE in PostgreSQL,
-- typically SQLState 23505. Never log the email in production.
```

Do not expect this SQL snippet to emit a warning: it throws an **exception**. When testing via `PreparedStatement` with `autoCommit=false`, roll back after the error before issuing further statements in PostgreSQL.

## 20. Common Anti-Patterns

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Logging only `SQLException.getMessage()` | Loses SQLState/next/suppressed; can leak PII | Log error codes, `query_id`, and phase |
| Reading only the first warning | Misses subsequent warnings on the same operation | Traverse warning chain with bounds |
| Reading warnings after closing the statement | Information is no longer accessible | Collect within statement/result set scope |
| Waiting until end of request for `ResultSet.getWarnings()` | Warnings may clear during subsequent fetches | Collect promptly at the right checkpoints |
| Treating `SQLWarning` as a failed SQL exception | False errors or discarding valid results | Classify warnings separately |
| Treating zero warnings as proof of DB perfection | Driver may not emit or support that warning | Combine with tests and DB metrics |
| Ignoring `getNextException()` in batches | Loses per-item errors and context | Traverse next/cause/suppressed |
| Calling `logger.error("failed", exception)` everywhere | Can expose sensitive values in message/cause/suppressed | Log via schema-safe collector |
| Putting `PreparedStatement.toString()` in traces | Drivers may render bind values | Use fixed `query_id` |
| Using `trace_id` or email as metric labels | High cardinality and data exposure | Use bounded labels only |
| Treating `getErrorCode() == 0` as harmless | Vendor code 0 can accompany serious failures | Combine SQLState, phase, and exception type |
| Assuming class `08` makes write retries safe | Write may already have committed | Idempotency and reconciliation |
| Treating update counts as commit confirmation | Batch counts do not prove transaction outcome | Verify commit/rollback independently |
| Closing the entire pool on one `SQLException` | Breaks all concurrent requests | Let the pool/driver evict broken connections |
| Alerting on every `23` error at high severity | Alert fatigue and operator noise | Alert on baseline deviations and `query_id` |
| Letting telemetry throws mask query errors | Loses the primary failure cause | Best-effort collection preserving original failure |
| Dumping unbounded exception graphs | Data leaks, memory pressure, bloated logs | Bounded traversal with allowlisted fields |

## 21. Practice Exercises

**Exercise 1 — Collecting Warnings:** Write a method reading warnings from `Connection`, `PreparedStatement`, and `ResultSet` after a query. If the driver emits none, pass a fake multi-item `SQLWarning` chain in a unit test to confirm every element is captured.

**Exercise 2 — Classifying SQLState:** Given `01004`, `08006`, `22001`, `23505`, `40001`, `42000`, and `null`, write a function normalizing SQLState and returning its two-character class or `UNKNOWN`. Explain why subcodes vary across DBs.

**Exercise 3 — SQLException Graph:** Build an `SQLException A` with `nextException B`, `cause C`, and two `suppressed D/E`. Run the collector from section 9 to record all nodes without raw messages. Test traversal bounds, cycles, and zero logging of canary emails/tokens.

**Exercise 4 — Batch Failures:** Simulate a `BatchUpdateException` whose `getLargeUpdateCounts()` mixes row counts, `SUCCESS_NO_INFO`, and `EXECUTE_FAILED`. Generate `BatchSummary` and explain which entries remain unknown and why commit state cannot be inferred.

**Exercise 5 — Dashboard:** Design counters by `query_id`, `sql_class`, and `phase`, plus latency histograms. Compute class `08` error rate over a time window and propose alert criteria grounded in an application's baseline rather than arbitrary global thresholds.

**Exercise 6 — Incident Response:** Post-deploy, multiple `query_id`s begin returning `42` while pool pending rises. Outline how to separate SQL/schema/privilege breakage from connectivity issues, which data to pull from app and DB logs, and how to avoid exposing bind values.

**Exercise 7 — Commit Timeout:** Simulate `commit()` throwing class `08` `SQLException` after the server may have committed. Design an event carrying `phase=commit` and a request-ID reconciliation check prior to any retry.

**Exercise 8 — Canary Log Audit:** Plant **synthetic** emails and tokens inside `SQLException.getMessage()` and a `SQLWarning`. Audit app logs, proxies, APMs, and DB logs to confirm secrets never enter unauthorized sinks.

## 22. Operational and Implementation Checklist

- [ ] Collect `SQLWarning` promptly from `Connection`, `Statement`, and `ResultSet` when needed?
- [ ] Traverse warning/`getNextException()` chains with element limits and cycle protection?
- [ ] Distinguish warnings, SQL exceptions, causes, and suppressed errors instead of flattening into one message?
- [ ] Record normalized full `SQLState`, two-character class, and vendor code where appropriate?
- [ ] Attach `query_id`, DB alias, phase, origin, technical trace ID, and duration for triage?
- [ ] Exclude raw SQL bind values, `PreparedStatement.toString()`, credentialed JDBC URLs, PII, and raw exception messages?
- [ ] Ensure telemetry collectors never mask the original `SQLException`, trigger retries, or alter transactions?
- [ ] Inspect `BatchUpdateException` counts while distinguishing execution counts from commit outcomes?
- [ ] Flag indeterminate outcomes on commit/rollback failures or class `08` connection losses?
- [ ] Keep metric labels bounded by `query_id`/error class/phase with zero per-request labels?
- [ ] Correlate JDBC error codes with pool state, DB server health, latency, and deployment version on dashboards?
- [ ] Separate expected business errors (`23`) from operational incidents (`08`, `28`, `42` spikes)?
- [ ] Maintain runbooks covering impact assessment, error origin, transaction state, and safe recovery?
- [ ] Maintain unit tests for warnings/chains/suppressed errors and integration tests against real DB/driver/pool?
- [ ] Verify SQL proxies, driver logs, APMs, and DB logs using synthetic canary values?
- [ ] Enforce retention, access controls, rate limiting, and protection against warning-storm log floods?

In **JDBC**, reliable investigation stems from **preserving technical context**: where and when a warning surfaced, which SQLState and vendor code returned, which exception was primary, which errors chained or occurred during cleanup, and which transaction phase was active. Pairing those codes with fixed query IDs, pool/DB metrics, and safe traces accelerates root-cause analysis without logging sensitive data. Above all, **collecting warnings and error codes is an observational activity**—it never replaces proper exception handling, rollbacks, connection management, and idempotency in application code.
