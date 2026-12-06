# Preventing Sensitive Data Exposure in SQL Logs and Parameters

In a **JDBC** application, using `PreparedStatement` and `?` parameters is an important step to prevent SQL injection. However, **SQL that is safe to execute does not mean it is safe to log**. A logger, JDBC driver, connection pool, SQL proxy, APM agent, or the database itself can record the SQL statement **along with parameter values**, connection details, error contents, or returned data. If parameters include emails, tokens, account numbers, verification codes, or customer data, a data leak can occur even when the query is completely valid.

This lesson belongs to the **Access Security** chapter of the **JDBC** module. Its goal is to design query observability without spreading secrets: tracing sensitive data flows through `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`; configuring logging layers; using **query IDs, technical metrics, and system-generated trace IDs** instead of raw SQL/values; preserving `SQLException` diagnostic capability; and testing for leaks across logs, traces, metrics, and storage systems.

An overarching principle: **a value may be necessary for the DB to process, yet unnecessary for logging to fulfill its purpose**. Logging must be designed around data minimization, not simply "log everything and try to mask it later."

## 1. Understand the Threat Model Properly: Logs Are a Data Egress Path

When executing the following statement:

```java
String sql = "SELECT id FROM accounts WHERE email = ? AND status = ?";
try (PreparedStatement ps = con.prepareStatement(sql)) {
    ps.setString(1, email);       // Personal information.
    ps.setString(2, "ACTIVE");
    try (ResultSet rs = ps.executeQuery()) {
        // Process results.
    }
}
```

The DB needs the `email` value to filter rows; logs usually only need to know **which query ran, how long it took, and whether it succeeded or failed**. If the author adds:

```java
logger.info("SQL=" + ps); // Unsafe: toString() depends on driver.
logger.info("Search email=" + email); // PII leak.
```

then an internal processing path has turned the email into data inside the observability system. Log copies can end up in many places: local files, container stdout, log collectors, search systems, dashboards, backups, alerting tools, support tools, and incident exports. Their access permissions and retention periods are often **broader** than read permissions on the original data table.

The risk is not limited to active attackers. A developer enabling DEBUG for performance troubleshooting, an APM agent automatically capturing bind parameters, or a support tool exporting raw logs can all create copies of data the organization never intended to store.

### Common Sources of Leaks

| Source | Data that may appear | Why easily overlooked |
| --- | --- | --- |
| Custom application logs | SQL parameters, DTOs, query results, request bodies | Developers wanting quick debugging |
| `PreparedStatement.toString()` / statement proxies | SQL and bind values depending on implementation | Assuming it only prints the `?` SQL template |
| JDBC driver logging/tracing | URL, SQL, parameters, protocol details, or errors | Enabling driver-level tracing |
| Connection pool / JDBC proxy | Slow SQL, borrow details, connection specifics | Observability plugins independent of DAOs |
| APM / distributed tracing | `db.statement`, query text, bind variables, baggage | Auto-instrumentation records attributes not set by the app |
| Database / slow query / audit logs | SQL text, literals, parameters, plans, and errors | Server-side logs outside Java logger control |
| `SQLException` and warnings | Messages containing column names, violating values, SQL fragments | Logging full throwables out of habit |
| `ResultSet` / mapper / debugger | Returned row contents and BLOB/CLOB | Logging objects or dumping full results |
| Monitoring / alerting systems | Log examples, query samples, metric labels | Data copied to external tools |

You must inspect **everywhere SQL/parameters pass through**, not just `logger.info(...)` calls inside repositories.

## 2. Classify Data Before Deciding What to Log

Depending on the business domain, sensitive data may fall into these categories:

| Category | Examples | Default logging policy |
| --- | --- | --- |
| **Authentication secrets** | Passwords, API keys, access/refresh tokens, OTPs, session cookies, private keys | **Never log raw values** |
| **Payment information** | Full card numbers, security codes, bank account numbers | Never log; only approved valid references |
| **Personal information** | Email, phone number, address, ID documents, name, date of birth | Do not log by default; only classified and approved fields |
| **Special sensitive data** | Health records, identity info, HR records | Never log; very strict access and purpose controls |
| **System information** | JDBC URL containing passwords, internal service names, schemas, failing SQL | Controlled; never assume always public |
| **Lower-risk operational info** | Static query ID, duration, error category, retry count, active pool count | May log after confirming no sensitive values included |

Even a `customer_id` can be identifying data, despite being "just a number." Do not log account/order IDs across all environments by default. A **randomly system-generated** trace ID—not derived from an email, token, or real ID—is usually a better choice for correlating events.

**Data present in SQL does not belong in logs.** Define upfront: which operational questions each event type must answer, which fields are genuinely needed, how long they are retained, and who has access.

## 3. PreparedStatement Prevents Injection, Not Parameter Exposure in Logs

The clearest distinction:

```java
// Wrong: concatenating untrusted value directly into SQL.
String unsafe = "SELECT id FROM users WHERE email = '" + email + "'";

// Right for execution: pass value via JDBC parameter.
String safe = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement ps = con.prepareStatement(safe)) {
    ps.setString(1, email);
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

`PreparedStatement` makes the driver treat the value as **data**, not a user-controlled piece of SQL structure. Yet at the logging layer, three paths can still expose `email`:

1. A developer logs the Java variable `email` or manually interpolates values before logging.
2. A driver/proxy/agent logs parameters via `setString(1, email)` calls and reconstructs rendered SQL.
3. The database, profiler, or query log records literals/parameters according to its configuration.

Therefore:

- **Still use `PreparedStatement`** to prevent injection; never switch to concatenated SQL just to make logs easier to read.
- **Do not log `PreparedStatement` via `toString()`**: output is implementation-specific and may include bound values.
- **Do not use SQL parameters as metric labels/tags**. Turning an email into a metric label also causes high cardinality.
- **Do not embed secret literals in SQL comments**, e.g., `/* token=... */`. SQL comments can also appear in server logs and traces.
- When handling dynamic table names, column names, or `ORDER BY`, use only an **allowlist** of identifiers, since `?` cannot bind SQL identifier names. Do not use that as an excuse to interpolate sensitive data.

## 4. Designing a Log Contract: Query IDs Instead of Query Values

Treat logs as a **data API with a schema**. For each JDBC operation, log only approved attributes:

| Recommended field | Example | Security note |
| --- | --- | --- |
| `event` | `jdbc.query.completed` | Static event name defined in code |
| `query_id` | `accounts.find-active.v1` | Fixed ID from query catalog, **contains no user data** |
| `trace_id` | Server-issued random UUID | Do not use email/customer ID as trace ID |
| `duration_ms` | `27` | Technical measurement; can be aggregated |
| `result` | `success` / `failure` | Operational status |
| `sql_state` | `23505` | Normalized format, do not log raw message |
| `vendor_code` | `1062` | DB-specific numeric code; insufficient alone for policy decisions |
| `retry_attempt` | `2` | Attempt number, avoid logging payload |
| `rows_affected` | `1` | Helpful, yet watch for leakage via per-user queries |
| `connection_wait_ms` | `14` | Helps diagnose pool contention |

Do not include by default: `bind_values`, `request_body`, `access_token`, raw `jdbc_url`, `ResultSet`, `password_hash`, `sql_rendered_with_parameters`, or raw DTO objects.

Example of a safer operational event:

```text
event=jdbc.query.completed query_id=accounts.find-active.v1
trace_id=ddc19175-9947-437b-bb96-732b52b42ccf
duration_ms=27 result=success
```

And an error event:

```text
event=jdbc.query.failed query_id=accounts.find-active.v1
trace_id=ddc19175-9947-437b-bb96-732b52b42ccf
sql_state=23505 vendor_code=0
```

These values only illustrate the format. **Do not derive query IDs from user-submitted SQL.** With a catalog of fixed SQL statements in code, query IDs are assigned manually or at build time; this lets operators locate the corresponding query when debugging without putting the SQL or parameters into logs.

**Do not assume every count is harmless:** a "1 row found / 0 rows" outcome tied to a sensitive account can disclose information through overly granular logs or metric labels. When record-level investigation is unnecessary, prefer aggregating by query ID and time window.

## 5. Java Example: JDBC DAO Without Logging Email or SQL Parameters

The example uses `DataSource`, `PreparedStatement`, `ResultSet`, `SQLException`, and standard `java.util.logging`. The query looks up an account by email; **the email is only bound into SQL, never logged**. `traceId` is a UUID generated by the HTTP/service layer independently of user data.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class SafeCustomerDao {
    private static final String QUERY_ID = "customers.find-by-email.v1";
    private static final String FIND_CUSTOMER = """
            SELECT id, display_name
            FROM customers
            WHERE email = ?
            """;

    private final DataSource source;
    private final Logger logger;

    public record Customer(long id, String displayName) {}

    public SafeCustomerDao(DataSource source, Logger logger) {
        this.source = Objects.requireNonNull(source);
        this.logger = Objects.requireNonNull(logger);
    }

    public Optional<Customer> findByEmail(String email, UUID traceId)
            throws SQLException {
        Objects.requireNonNull(email);
        Objects.requireNonNull(traceId);
        long started = System.nanoTime();
        boolean succeeded = false;

        try (Connection con = source.getConnection();
             PreparedStatement ps = con.prepareStatement(FIND_CUSTOMER)) {

            ps.setString(1, email);
            ps.setQueryTimeout(10);
            try (ResultSet rs = ps.executeQuery()) {
                Optional<Customer> result;
                if (rs.next()) {
                    result = Optional.of(new Customer(
                            rs.getLong("id"),
                            rs.getString("display_name")));
                } else {
                    result = Optional.empty();
                }
                succeeded = true;
                return result;
            }
        } catch (SQLException failure) {
            // Do not log SQL, email, ps.toString(), or failure object.
            // SQLException.getMessage() and stack trace may contain values.
            logger.log(Level.WARNING,
                    "event=jdbc.query.failed query_id={0} "
                    + "trace_id={1} sql_state={2} vendor_code={3}",
                    new Object[] {
                        QUERY_ID, traceId,
                        safeSqlState(failure), failure.getErrorCode()
                    });
            throw failure; // Preserve root cause for the authorized handling layer.
        } finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            logger.log(Level.FINE,
                    "event=jdbc.query.finished query_id={0} "
                    + "trace_id={1} duration_ms={2} success={3}",
                    new Object[] {
                        QUERY_ID, traceId, durationMs, succeeded
                    });
        }
    }

    private static String safeSqlState(SQLException error) {
        String state = error.getSQLState();
        if (state == null || !state.matches("[A-Za-z0-9]{5}")) {
            return "UNKNOWN";
        }
        return state.toUpperCase(Locale.ROOT);
    }
}
```

### Key Points

1. `FIND_CUSTOMER` is static SQL containing `?`. There is no concatenation of `email` into SQL and no logging of the `email` variable.
2. `QUERY_ID` is an application-defined constant containing no request data. Operators can look it up in the catalog to find the matching SQL.
3. `traceId` should be randomly generated internally or strictly validated at ingress. Never take a raw client header that may contain newlines/secrets and write it straight into logs.
4. The error event uses only `SQLState` validated as 5 alphanumeric characters and `getErrorCode()`. It does not log `failure.getMessage()`, `failure.toString()`, or the throwable.
5. `throw failure` preserves the full error for upper layers; **this does not mean data inside the exception has been sanitized**. If the API framework automatically logs unhandled exceptions with stack traces, control that layer too.
6. `try-with-resources` still closes `ResultSet`, `PreparedStatement`, and `Connection` on failure. Errors from `close()` can surface as `SQLException` and be logged with the same safe schema.
7. Standard `Logger` uses MessageFormat placeholders `{0}`, `{1}` instead of concatenating sensitive values. Placeholders **do not protect data on their own**; the allowlist of permitted fields is the actual security barrier.

In the example, `succeeded` is set to true after reading results successfully, before closing all resources; an error during `close()` afterward is still caught and logged, while the `success=true` metric may reflect query execution rather than the entire scope. If the system requires overall status covering cleanup as well, emit the outcome event after the resource scope closes rather than relying solely on `succeeded`.

## 6. Exceptions and Warnings Are Subtle Leak Sources

`SQLException` carries much useful diagnostic information:

| API | Diagnostic value | Risk if logged verbatim |
| --- | --- | --- |
| `getSQLState()` | SQL status class/code | Usually safe to log after format validation |
| `getErrorCode()` | Vendor code | Usually safe to log as a number, per policy |
| `getMessage()` | DB/driver error description | May contain SQL, constraint-violating values, table/column names, or connection details |
| `getNextException()` | Chained/batch SQL errors | May carry other sensitive messages |
| `getCause()` | Root exception | Message/cause may carry unauthorized data |
| `getSuppressed()` | Errors from rollback/close/cleanup | May contain connection URLs or SQL fragments |
| `SQLWarning.getMessage()` | Warnings during SQL execution | Not guaranteed to be scrubbed of data values |

For example, a `UNIQUE(email)` violation on some DBs may include the duplicate email value in the message. Calling:

```java
logger.log(Level.SEVERE, "Create user failed", sqlException);
```

allows the formatter to print the stack trace, message, cause, and suppressed exceptions; the logger itself **does not know `email` is PII**. A `BatchUpdateException` can contain `getNextException()` chains from many failing rows, exposing bulk data.

Instead of logging everything by default:

- Log **error category events**, `query_id`, `SQLState`, vendor code, and non-identifying trace ID.
- Translate DB error codes into **safe application codes** at the API layer, e.g., `ACCOUNT_ALREADY_EXISTS`, `DATABASE_UNAVAILABLE`; never return raw DB messages to clients.
- Keep the original exception in control flow via `throw` or as `cause` on an appropriate error type, **while preventing default loggers from dumping the throwable to public sinks**.
- When deep forensics is required, use an access-controlled, purpose-specific, time-bound diagnostic process rather than turning DEBUG on across production.
- Do not let a cleanup failure mask the primary business exception; still use `try-with-resources` and `addSuppressed()` to preserve error structure, even though that full structure is not emitted to routine logs.

**Do not confuse "don't log the message" with "swallow the exception."** The DAO must still throw, the service must still manage transactions, and the API must still return an appropriate error. Safe logging policy is separate from business logic; it never permits returning fake success.

## 7. Two Useful Strategies: Allowed Fields and Transformed Data

The logging layer should use one of two approaches as needed:

**Preferred approach – field allowlist:** emit only technical fields defined in the schema such as `query_id`, `duration_ms`, `sql_state`, and `trace_id`. Never emit a free-form "details map" taken from requests or exceptions.

**Controlled approach – data transformation:** only when correlating multiple events for the same entity is genuinely required, consider **pseudonymized** identifiers using an approved mechanism, such as HMAC with a dedicated secret key for logs. Access permissions and re-identification risks must still be evaluated.

| Handling method | Pros | Limitations |
| --- | --- | --- |
| Omit sensitive fields | Lowest risk, simplest | Cannot search by raw value |
| Static `[REDACTED]` placeholder | Prevents leaking secrets in known positions | Loses ability to distinguish values |
| Keep only last 4 characters | Can aid reconciliation in approved scenarios | **Still data**; identity may be inferred in small domains |
| Unkeyed hash (SHA-256) | Same value yields same digest | Emails/phone numbers can be brute-forced from candidate lists |
| HMAC with dedicated secret key | Harder to guess while key stays secret | Still a pseudonym; requires key protection and rotation |
| Post-log regex redaction | Can catch some known patterns | Easy to miss/mis-redact; never the primary barrier |

A small transformation before the logger can protect **a known field type**; it does not replace classifying data sources. If error messages contain free-form text and varied data formats, "regex to strip emails and tokens" cannot guarantee filtering out every secret.

### Never Use `Object.toString()` on Sensitive DTOs

A Java record by default has a `toString()` containing its fields. For example:

```java
record LoginRequest(String email, String password) {}

// Never log: logger.info("Request: " + request);
// toString() may include the password too.
```

Especially avoid `logger.debug("{}", object)` or automatically serializing request/response bodies in middleware when objects hold tokens, credentials, or PII. For authentication data, never include secrets in loggable objects just for debugging; if an object must be logged, follow a separate schema-based logging rule.

## 8. Dynamic SQL: Identifier Allowlists, Never Parameterize Column Names

`PreparedStatement` binds only **values**, not table/column/`ORDER BY` names. When dynamic sorting is needed, a safe and log-controllable approach is mapping choices from a finite set:

```java
enum OrderSort {
    NEWEST, OLDEST
}

String sql = switch (sort) {
    case NEWEST -> """
        SELECT id, amount FROM orders
        WHERE customer_id = ?
        ORDER BY id DESC
        """;
    case OLDEST -> """
        SELECT id, amount FROM orders
        WHERE customer_id = ?
        ORDER BY id ASC
        """;
};

try (PreparedStatement ps = con.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    // executeQuery; do not log customerId.
}
```

Assign separate query IDs for the two variants, e.g., `orders.by-customer.newest.v1` and `orders.by-customer.oldest.v1`. **Do not** directly log the request `sort` string or an arbitrary column name as a query ID.

Preventing SQL injection and reducing log data leakage are complementary problems: identifiers require allowlists to prevent altering SQL structure; bind values must be kept out of observability systems. If a branch still builds dynamic SQL with interpolated literals (e.g., builder/proxy), inspect both the generated SQL and how every layer logs it.

## 9. Auditing Logging Layers Outside the DAO

Even when the DAO has no `logger.debug(...)`, parameters can still pass through observability tools. Audit the **end-to-end path**:

```mermaid
flowchart LR
    A[HTTP/job] --> B[JDBC DAO]
    B --> C[DataSource + pool]
    C --> D[Driver / SQL proxy]
    D --> E[(Database)]
    B -.-> L[Application logs]
    C -.-> P[Pool metrics/logs]
    D -.-> T[Driver traces/APM]
    E -.-> S[DB query/slow/audit logs]
    L --> O[Central log storage]
    P --> O
    T --> O
    S --> O
```

### 9.1. JDBC Driver

Drivers may have their own trace, debug, protocol logging levels, and configuration properties. Higher log levels may record generated SQL or bind values. Check documentation for the **exact driver version** and deployed configuration—never assume `INFO` in driver A means the same as `INFO` in driver B.

JDBC `CommonDataSource.setLogWriter(PrintWriter)` attaches a writer via API; if an application routes that writer to stdout or a centrally collected file, anything written by the driver/DataSource must be treated as **potentially containing sensitive info**. Calling `setLogWriter(null)` or omitting a writer may suppress one channel depending on the implementation, yet **does not guarantee all internal driver logging is disabled**.

Do not print `dataSource.toString()`, full JDBC URL properties, or driver `Properties` in startup logs. A URL like:

```text
jdbc:vendor://db.internal:1234/shop?user=***&password=***
```

merely illustrates where credentials can appear. In production logs, prefer a static data-source alias such as `orders-primary`; do not emit raw URLs hoping the logger masks passwords.

### 9.2. Connection Pools and SQL Proxies

HikariCP, DBCP, or `DataSource` wrappers have their own logging/metrics. A JDBC proxy (e.g., slow-SQL monitors) can intercept `prepareStatement`, `setXxx`, and `execute` to reconstruct bind values. Pools can also include configuration details in diagnostic dumps.

Policies to establish:

1. Define default log levels and the specific logger names permitted to be elevated.
2. Disable or strip **raw bind values** and **SQL literals** in SQL proxies.
3. When logging slow queries, prefer query IDs or normalized SQL **without personal data**, along with duration and row count.
4. Check driver plugins, DataSource wrappers, and interceptors across test/staging/production profiles; do not look only at DAO logger configs.
5. Never pass exceptions or `PreparedStatement` objects to another logger without controlling its formatting.

**There is no universal standard JDBC API called "mask all parameters."** Each library and driver toggles logging differently. Design the system starting from **never emitting sensitive data**, then confirm via testing, rather than trusting a global sanitization toggle.

### 9.3. APM and Auto-Instrumentation

An APM agent can automatically add span attributes like DB name, SQL statement, SQL operation, server address, or error info. Tools vary in how they **record SQL parameters**, query samples, result sets, and exception events.

Configuration rules:

- Keep only attributes needed for performance: query ID/operation, duration, status, DB service alias, and controlled trace info.
- Disable capturing raw queries/bind variables unless an approved security exception exists.
- Do not put PII/tokens into `span.setAttribute(...)`, span events, log correlation, baggage, or metric tags.
- Audit exceptions automatically captured by APM: stack traces/messages may carry secrets even when the app logger stays silent.
- Audit sampling, export, and access permissions. **Sampling does not protect secrets**: sensitive data can still appear in sampled traces.

In multi-service architectures, trace IDs should be technical random identifiers; never use email, username, request payload, or `customer_id` instead.

## 10. Database Server Logging Can Still Leak

Even when the app logs no parameters, the database has its own channels:

- Slow SQL logs, all-statement logs, or query history.
- SQL audit logs, monitoring extensions/modules, profilers, and query tuning tools.
- Query plans, performance snapshots, diagnostic bundles, and session state captures.
- Failing SQL with literals, bind variables, or constraint-violating values depending on DB.
- Logs from migration tools, backup/restore, or operational scripts running SQL with literals.

There is no single standard SQL command to disable all these sources. Controls must match the **exact DBMS and operational policy**. DB logs are also frequently shipped to centralized storage, so they remain subject to minimization, access control, retention limits, access auditing, and scheduled deletion.

Pay special attention to SQL with literals:

```sql
-- Wrong if built as SQL from request data:
SELECT id FROM customers WHERE email = 'example@private.test';

-- JDBC approach:
SELECT id FROM customers WHERE email = ?;
```

Do not put sensitive values into `EXPLAIN` or query history when debugging performance issues. Use synthetic data or approved samples stored in isolated environments. The database receiving bind parameters does not guarantee **every** server setting masks those values in diagnostic logs.

## 11. Pay Special Attention to Batch, Transaction, and CRUD Errors

Batch operations amplify exposure: one `executeBatch()` call can send thousands of parameter sets; rendered SQL logs can expose **an entire customer list**.

Example:

```java
try (PreparedStatement ps = con.prepareStatement(
        "UPDATE accounts SET verified = ? WHERE email = ?")) {
    for (String email : emails) {
        ps.setBoolean(1, true);
        ps.setString(2, email);
        ps.addBatch();
    }
    int[] counts = ps.executeBatch();
    // Do not log emails, ps.toString(), or parameter lists.
    // Aggregate only item count, duration, and valid status.
}
```

On failure, `BatchUpdateException.getUpdateCounts()`/`getLargeUpdateCounts()`, `getSQLState()`, and `getErrorCode()` assist diagnostics **without printing payloads**. However, `getNextException()` or messages can contain specific values; never dump full exception chains into default logs.

For transactions:

- Business audit records (e.g., **who approved a permission** or that a transaction was confirmed) may require specific details under legal/business policies, yet must be built as a dedicated **audit system with its own scope, access control, and retention**—not "borrowed" from SQL debug logs.
- `rollback()` or `commit()` failures still must be detected and reported safely; do not log raw SQL/binds to explain failures.
- When `commit()` loses its response, transaction outcome can be indeterminate. Query/reconcile by request ID/idempotency key in the business system without logging raw transaction contents.
- Multi-row `INSERT/UPDATE/DELETE` statements need metrics grouped by **query category**, avoiding email or customer ID labels.
- Do not log data from `ResultSet` or `getGeneratedKeys()` without a classification policy; generated keys can also be sensitive IDs.

## 12. Subtle Leaks Through Non-"SQL" Values

Several overlooked points:

| Data passing through JDBC | Where it can be logged | Prevention |
| --- | --- | --- |
| `BLOB`, `CLOB`, `byte[]` | Hex/base64 dumps, `Arrays.toString(...)`, response capture | Log byte counts processed where appropriate; never log contents |
| JSON stored in `VARCHAR/JSON` | Object mapper / debug output | Do not log body/payload; permit only technical fields |
| Password hashes/salts | DTO mappers, SQL parameter binds | Never log; password hashes are still sensitive data |
| OTPs / access tokens | Exception messages, request headers, bind parameters | Never log/echo; keep out of trace baggage too |
| JDBC URL, connection properties | Startup diagnostics, exceptions, `toString()` | Use static aliases, manage secrets separately |
| Email / phone / address | Query samples, SQL proxies, application events | Query IDs and aggregated metrics |
| SQL identifiers / tenant names | Dynamic schema names, error messages | Restrict via allowlists and assess sensitivity |
| Generated keys / row IDs | Logging after `getGeneratedKeys()` | Emit only when specifically required and permitted |

Log injection is also a concern: if request values contain newlines, delimiters, or strings resembling log levels, logging them verbatim can forge log events. **Structured logging** and field allowlists reduce risk, yet fail if arbitrary strings are allowed into named fields. For trace IDs, generate/normalize technical identifiers at ingress.

A subtle leak is **PII in metric labels**. Instead of:

```text
jdbc_query_count{email="somebody@private.test",query="find-customer"} 1
```

use:

```text
jdbc_query_count{query_id="customers.find-by-email.v1",outcome="success"} 1
```

Even if metrics do not store DB row contents, labels can be replicated across many systems with long retention.

## 13. Logging Minimal Data While Preserving Diagnostics

Not logging parameters does not mean abandoning observability. A well-designed pipeline can answer:

| Investigation question | Needed data, unneeded data |
| --- | --- |
| Which query is slow? | `query_id`, duration, DB alias, execution count |
| Is the pool exhausted? | Active/idle/pending connections, borrow latency |
| More deadlocks occurring? | `SQLState`, vendor code, retry count by query ID |
| Which request needs business review? | Random trace ID and access-controlled business status table |
| Which query hits constraint errors? | Query ID + error category + error count, **not** duplicate key values |
| Batch of queries failing after deploy? | Service version, database alias, query ID, time window |
| Where did an import fail? | Technical job ID, chunk index, status, and approved checkpoint |

When correlating logs with a business record is genuinely necessary, prefer **looking up business data from the trace ID in an access-controlled system**, rather than embedding personal info in every log line. Define retention and access controls for that mapping table.

A system can use metrics/traces for **high-volume queries** and reserve controlled detailed logs for **rare exceptions**. Never automatically enable SQL literal logging on errors, because error moments are precisely when sensitive values most often appear in exceptions.

## 14. Environment-Specific Safe Configuration Workflow

Establish **safe-by-default** configs in every environment with a restricted diagnostic escalation workflow:

1. **Production:** disable logging of bind values and raw SQL with literals across app, driver, proxy, APM, and database unless specifically approved; log query IDs, latency, and controlled errors.
2. **Staging/test:** use synthetic/dummy data, never copy unmasked production data; verify log, exception, trace, and export paths.
3. **Local development:** never use real secrets in demo queries. When enabling debug, use a test DB and dummy data; reset/disable debug afterward.
4. **Incident investigation:** every elevation of logger level/query capture has an owner, expiration time, narrow scope, dedicated storage, and recorded viewer access; consider skipping parameter logging even during debugging.
5. **Post-investigation:** restore default configuration, audit exposed data, clean log copies if needed, and document root cause.

Do not inspect only the application's config file. Audit driver settings in JDBC URLs/properties, logger hierarchies, proxy instrumentation, startup-attached agents, sidecar collectors, dashboards, and database servers. A single environment variable or deployment override can enable logging against repository defaults.

**Never place secrets in system properties, command-line arguments, or SQL comments** for debugging convenience. These channels can appear in process listings, container diagnostics, crash dumps, and support bundles. Manage credentials with proper secret/config mechanisms and restrict read access.

## 15. Testing to Detect Leaks Instead of Just Reading Code

Logging policies need **output-observation tests**, because many leak sources sit outside the DAO. Use **synthetic canary data** with easily recognizable strings rather than real passwords/tokens:

```text
PII_TEST_EMAIL_4f8e2@example.invalid
SECRET_TEST_TOKEN_49ac1f7c_DO_NOT_LOG
```

Test scenario:

1. Run the app with driver, pool, SQL proxy/APM, and exporters matching the target environment as closely as possible.
2. Use canaries as bind parameters in `INSERT`, `SELECT`, `UPDATE`, and a batch.
3. Trigger success, constraint violations, SQL syntax errors, timeouts, and closed connections to exercise exceptions/traces.
4. Collect **every observable sink**: app logs, container stdout, driver traces, pool logs, APM spans, exporter payloads, DB logs, and metric labels.
5. Search for canary strings and common encodings (such as JSON escaping or base64 if a channel can produce them).
6. Require **zero canary occurrences** in any sink unauthorized to store that value. Verify query ID, SQLState, and duration are still present for debugging.
7. Re-verify when upgrading drivers/proxies, changing logger levels, and letting the framework log unhandled exceptions.

### Test Case Matrix

| Test case | Desired outcome |
| --- | --- |
| Successful query with canary email | Log has query ID/duration, no email |
| Current driver's `PreparedStatement.toString()` | Never sent to logs; reviews do not depend on its format |
| `SQLException` containing email in message | No email in app logs / API responses / APM |
| `BatchUpdateException` with multiple failing rows | No bind values leaked in logged message, cause, or next exceptions |
| Failing connection close emitting suppressed error | Cleanup raw exception never dumped to unauthorized sinks |
| DEBUG enabled on repository | No sensitive parameters emitted |
| Driver/proxy tracing enabled in test env | Identify risks; production has config guards |
| DB slow-query log | No literals/bind values beyond approved policy |
| APM span error | Contains no passwords, tokens, literal queries, or raw exception messages |
| Metrics and labels | No emails, customer IDs, tokens, or SQL parameters |
| BLOB/JSON | Payloads not logged; only counts/valid job identifiers emitted |
| Input containing newlines/control chars | Does not forge log records or interpolate request values |
| Error response on SQL failure | Exposes no SQL text, sensitive table names, connection URLs, or constraint values |

**Canary testing does not prove every piece of data is forever safe.** It verifies the paths and modes tested. Log schema reviews, periodic configuration audits, and checks upon driver/agent/DB upgrades remain necessary.

### Unit Testing the DAO Logger

Attach a `java.util.logging.Handler` capturing only message events emitted by the DAO, call `SafeCustomerDao.findByEmail(...)` with a canary email, and assert the output lacks the canary while including the query ID. When the example calls `logger.log(Level.WARNING, format, params)`, check **`LogRecord.getParameters()`** as well as the unformatted `getMessage()`, because formatters combine both.

When the DAO throws an error, do not pass `logger.log(..., exception)` in unit tests and wave it through just because `getMessage()` looks harmless; another driver or DB may emit different messages. Also test the path where frameworks/global loggers handle the exception.

## 16. When Sensitive Data Is Found in Logs

If tokens, passwords, PII, or other sensitive data are found in real logs, treat it as **a data security incident**, not merely a formatting bug:

1. **Stop ongoing capture:** disable the offending capture point or update the leaking config/log path.
2. **Restrict access scope:** identify sinks, dashboards, exporters, alerts, support bundles, and who has read access.
3. **Assess impact:** classify data, timeframe, volume, and replication destinations; never reprint secrets in tickets/chats/logs during investigation.
4. **Handle credentials:** if tokens/passwords/keys leaked, rotate/revoke per security process and assess unauthorized usage if needed.
5. **Handle stored data:** work with log system administrators to purge/tighten retention per policy and applicable obligations; inspect backups, indexes, and replicas.
6. **Prevent recurrence:** add canary tests, event allowlists, defensive driver/proxy/DB/APM configurations, and access reviews.

Deleting a log line on a source host **does not prove** copies in central storage, backups, or alerts were addressed. Establish an owner-driven workflow with completion evidence. For data subject to security/privacy obligations, coordinate with legal/information security teams per applicable rules.

## 17. Common Anti-Patterns

| Anti-pattern | Risk | Solution |
| --- | --- | --- |
| Using `PreparedStatement` then logging `ps.toString()` | Driver/proxy may render bind values | Log static query ID |
| Logging `getMessage()` of every `SQLException` | May contain constraint values/SQL/URL | Log SQLState/vendor code, preserve exception in control flow |
| Logging full `BatchUpdateException` | May expose batches of parameters | Log only safe metadata, aggregate counts |
| Logging arbitrary `CustomerDto` / Java records | `toString()` may include PII/secrets | Use field-allowlisted event schemas |
| Disabling app logger while forgetting DB slow-query log | DB still logs SQL/params | Audit DB and exporters |
| Leaving driver TRACE enabled in production indefinitely | Increases sensitive data and log volume | Narrow scope, owner, and deadline |
| Using email/customer ID as trace ID | Personal data appears in every span/log | Random technical UUID |
| Hashing emails with SHA-256 assuming anonymity | Vulnerable to dictionary attacks | Do not log, or keyed HMAC when approved |
| Regex stripping everything looking like an email | Misses other tokens/PII or corrupts data | Never emit sensitive sources in the first place |
| Putting SQL values into metric labels | PII exposure and high cardinality | Query ID, outcome, aggregates |
| Printing raw JDBC URL in startup logs | URL may hold passwords and internal details | Static DataSource alias |
| Returning raw DB error to HTTP client | Leaks schema/constraint values | Safe API error code, trace ID |
| Testing only DAO logger and declaring safety | Driver/APM/DB have separate log paths | Integration-test all sinks |
| Swallowing `SQLException` to avoid log leaks | Breaks error/transaction handling | Keep error in control flow, restrict logging |
| Enabling masking only at the log collector | Data already traversed network/queues unmasked | Prevent capture at source, supplement with sink filtering |

## 18. Practice Exercises

**Exercise 1 – Data path inventory.** A service uses a HikariCP `DataSource`, a JDBC SQL proxy, and APM. Trace the path of an `email` parameter from the API to the DB and every place it could be written. Assign static query IDs for two read/write queries and list the configs to inspect.

**Exercise 2 – Fixing unsafe logging.** A DAO contains:

```java
logger.info("Running " + ps + " for user " + email);
try (ResultSet rs = ps.executeQuery()) {
    // ...
} catch (SQLException e) {
    logger.log(Level.SEVERE, "Query failed", e);
    throw e;
}
```

Rewrite it to log only approved `query_id`, `trace_id`, `duration_ms`, `sql_state`, and `vendor_code`. Explain why still using `PreparedStatement` **is not enough** to prevent exposing `email` in the original code.

**Exercise 3 – Leak testing.** Create a canary email and a dummy token, using them as bind values in queries and a batch. Collect app logs, SQL proxy/driver logs, APM spans, and DB logs. Check where canaries still appear, including exceptions on constraint failures.

**Exercise 4 – Dynamic SQL.** An API accepts `sortBy` and `customerId`, currently concatenating both into SQL. Convert `sortBy` to an allowlist enum and `customerId` to `?`. Define a query ID containing no request values.

**Exercise 5 – Log classification.** Given fields `query_id`, `trace_id`, `email`, `SQLState`, `rows_affected`, `password_hash`, `elapsed_ms`, `access_token`, and `jdbc_url`: choose which should be logged by default, which must never be logged, and which require review based on sensitivity/statistics.

**Exercise 6 – Incident response.** A DB server log is found to contain a password from a literal-interpolated SQL query. Write the action sequence: stop capture, copy scope, access restriction, secret rotation, retention cleanup, and regression tests. Never include real passwords in the report.

## 19. Production Readiness Checklist for JDBC

- [ ] Are all external values passed properly via `PreparedStatement`/`CallableStatement`, with dynamic SQL identifiers drawn solely from allowlists?
- [ ] Are `PreparedStatement.toString()`, rendered SQL with bind values, and SQL containing sensitive literals absent from logs?
- [ ] Is there a fixed `query_id` catalog, an allowlisted log schema, and technical trace IDs not derived from PII?
- [ ] Are parameters, request/response bodies, DTOs, `ResultSet`, BLOB/CLOB, and generated keys excluded from logs unless authorized?
- [ ] Are `SQLException`, `BatchUpdateException`, `SQLWarning`, cause/next/suppressed blocked from raw dumping to ordinary sinks?
- [ ] Do error logs still provide SQLState/vendor code, query ID, duration, and correlation without swallowing exceptions?
- [ ] Are database errors returned to clients mapped to safe application codes without leaking messages/schemas/params?
- [ ] Have JDBC driver logging, pool/proxy interceptors, `setLogWriter`, and their configuration sources been audited?
- [ ] Have DB slow-query/audit/query-history logs, query plans, and diagnostic exports been audited?
- [ ] Have APM tracing, span attributes, exception capture, baggage, and metric labels been audited?
- [ ] Are credentials absent from logged JDBC URLs, startup dumps, system properties, process arguments, and SQL comments?
- [ ] Do log access controls, encryption, retention, deletion, and backups match the data permitted inside logs?
- [ ] Are there synthetic canary tests covering SQL errors, batches, cleanup, DEBUG mode, and log export pipelines?
- [ ] Are there owners and expiration deadlines for elevated log levels, with post-diagnostic checks?
- [ ] Is there an incident response procedure for secrets/PII found in logs, including intermediate copies?

In **JDBC**, **parameterized queries protect SQL structure**, while **field-allowlisted logging policies protect data from unnecessary duplication**. Preventing sensitive data leaks requires simultaneously governing Java code, how `PreparedStatement` and `SQLException` are surfaced, driver/pool/proxy settings, APM, database servers, and log storage sinks. Designing query IDs, trace IDs, safe metrics, and synthetic canary tests enables diagnosing errors, performance, and transactions without turning observability into an unintended vault of secrets.
