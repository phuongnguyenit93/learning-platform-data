# Logging SQL and Parameters Under Data Protection Policies

## 1. What Does JDBC Monitoring Need and What Can It Leak?

In Java applications accessing relational databases via **JDBC**, typical operations include obtaining a `Connection` from a `DataSource`, sending `PreparedStatement` queries, reading a `ResultSet`, updating rows, executing batches, and managing transactions. When the system slows down or errors occur, operations teams usually want to know:

- Which task is running: listing orders, looking up customers, reserving inventory, or recording an audit entry?
- Which query is slow, how often does it run, and how do errors break down by category?
- What are the connection acquisition wait time, SQL execution time, result reading time, and commit duration?
- Are there timeouts, deadlocks, lock waits, network failures, pool exhaustion, or unexpected update counts?
- Which release, database type, and environment is experiencing the errors?

An apparently simple solution is to **log the full SQL statement and all parameters** every time `executeQuery()` or `executeUpdate()` is called. However, parameters can contain emails, phone numbers, passwords, tokens, health records, payment information, profile contents, and confidential business fields. Even **SQL text** can contain sensitive literals if the application concatenates strings instead of binding `?` placeholders.

Example that must never appear in logs:

```text
DEBUG JDBC: SELECT id FROM customers
WHERE email = 'user@example.invalid'
  AND recovery_token = 'demo-sensitive-token'

DEBUG binds: [tenant_id=42, email=user@example.invalid,
              recovery_token=demo-sensitive-token]
```

In practice, log data may pass through consoles, collection agents, centralized log stores, APMs, search indices, backups, and dashboards. A sensitive log line can be replicated to more places than the original data in the database.

**Lesson objectives:** establish a SQL and parameter logging policy tiered by sensitivity; apply it to plain JDBC and helper layers; emit sufficient operational signals without spreading business data; distinguish logs, metrics, traces, and audits; inspect drivers, pools, and databases as well; and design tests to detect leaks before deployment.

> **Default rule:** do not write SQL parameter values, `ResultSet` rows, or secrets into operational logs. Only expand logged fields when there is a concrete need, classification, approval, access control, and appropriate retention period.

## 2. Three Information Layers to Keep Separate

When monitoring SQL, first distinguish the **statement**, **bind values**, and **execution outcome**:

| Component | Example | Default log safety |
|---|---|---|
| Fixed operation identifier | `orders.find-by-id.v1` | Usually suitable if the name carries no customer data |
| Fixed SQL template | `SELECT id FROM orders WHERE tenant_id = ? AND id = ?` | Only after review; may reveal table/column names or internal schema |
| SQL containing literals | `... WHERE email = 'user@example.invalid'` | **Do not** log verbatim |
| Bind parameters | `setString(1, email)`, `setBytes(2, token)` | **Do not** log verbatim values by default |
| Parameter types | `VARCHAR`, `BIGINT`, `TIMESTAMP` | Can be logged if useful and reviewed |
| Parameter count | `parameter_count=3` | Generally less sensitive than values; still evaluate context |
| `ResultSet` results | Email, address, monetary amount, notes, BLOB files | **Do not** log rows or payloads |
| Execution duration | `duration_ms=37` | Suitable for operations |
| Outcome category | `SUCCESS`, `TIMEOUT`, `SQL_ERROR` | Suitable if it reveals no confidential business facts |
| SQLState class | `08`, `23`, `40` | Usually helpful for diagnosis; verify value source |
| Update count | `executeUpdate() == 1` | Useful, though may reveal record existence in sensitive contexts |
| JDBC URL, credentials | Host, username, password, connection options | Do not log raw configuration; especially never password/token |

A SQL template is the **query shape** with placeholders instead of values. It differs from driver-rendered debug strings: some drivers, proxy libraries, or APM tools substitute `?` with literals before rendering. Therefore, **never assume `PreparedStatement.toString()` has been sanitized**.

### Three Questions Before Adding a Log Field

1. Which failure does this field help detect, classify, or investigate?
2. Can the same goal be achieved with an **operation identifier**, aggregate number, or category instead of raw data?
3. If the field lands in log storage, traces, dashboards, backups, and support access, what is the impact if an unauthorized person reads it?

If a need cannot be justified, **do not log that field**. Define the minimum baseline first and expand only under policy, rather than logging everything and hoping downstream filters erase it.

## 3. Data Classification and Parameter Logging Policies

A monitoring policy should classify data by **business semantics**, not just JDBC type. Two `VARCHAR` parameters could be a low-sensitivity status enum or a highly sensitive access token. A `BIGINT` could be an ordinary quantity or a linkable personal identifier.

Illustrative classification matrix for application teams:

| Category | Example parameters | Recommended operational log policy |
|---|---|---|
| Authentication secrets | Password, API key, access token, refresh token, private key, recovery code | Never log values; avoid even partially masked versions |
| Personal/customer data | Email, phone number, address, full name, national ID, identifying IP | Never log verbatim; if correlation is needed, use an approved internal identifier |
| Business-sensitive data | Account number, contract text, health info, private notes, transaction amounts | Never log verbatim; retain only classified, permitted metadata |
| Linkable identifiers | `user_id`, `tenant_id`, `order_id` | Exclude from general logs by default; use PII-free trace/request IDs or managed pseudonyms |
| Low-sensitivity technical metadata | Page size, query timeout, retry flag, batch item count | Loggable after scoping and risk review |
| Approved enum values | `OPEN`, `CLOSED` in a non-sensitive domain | Log only if allowlisted per **specific parameter** with clear justification |
| Large payloads | BLOB, CLOB, profile JSON, file bytes | Never log contents; may log size buckets if permitted |

An enum value like `status=DIAGNOSED` can be highly sensitive health data even though it looks like an enum string. Hence there is no rule like “all status fields are safe”. Policies must specify **query_id + parameter name + purpose**, not `String` or `int`.

### A Testable Policy Contract

```yaml
query_id: orders.find-by-email.v1
allow_raw_sql: false
allow_parameter_values: false
allowed_fields:
  - query_id
  - outcome
  - duration_ms
  - sqlstate_class
  - retry_attempt
retention_class: operational-short-lived
```

This is **illustrative policy YAML**, not JDBC configuration or a built-in Spring API. The idea is declaring which fields are allowed in logs, instead of relying on developers remembering “don't log email” on every line of code.

Policies should also define an **owner**, change-approval process, target environments, and automated tests preventing unallowlisted parameters from being added.

## 4. Assign Stable Query IDs Instead of Logging Full SQL

Suppose a repository runs:

```sql
SELECT id, status, total_amount
FROM orders
WHERE tenant_id = ?
  AND customer_email = ?
ORDER BY id
LIMIT ?;
```

Operations rarely need to see the exact `customer_email`. To spot slow queries, a **fixed query identifier** suffices:

```text
db.query
  query_id=orders.find-by-email.v1
  outcome=SUCCESS
  duration_ms=43
  db_role=primary
  retry_attempt=0
```

`query_id` is assigned by developers per **application operation and SQL shape version**; never embed `email`, `orderId`, `tenantId`, or user-supplied text inside it.

Benefits:

- Easy aggregation of frequency, latency, and errors by a stable identifier.
- Avoids writing bind values or full SQL structure into INFO-level logs.
- Can map `query_id` back to the SQL template in access-controlled docs or source code.
- Keeps label value counts bounded so metrics do not suffer cardinality explosion.
- When a query plan or SQL shape changes significantly, bump the version suffix for before/after comparisons.

### Can the SQL Template Ever Be Logged?

**Yes**, but only when policy allows it, the SQL has been vetted, and it contains no sensitive literals or restricted object names. For example:

```text
sql_template="SELECT id,status FROM orders WHERE tenant_id = ? AND id = ?"
```

Do not populate this field from `PreparedStatement.toString()`, `SQLException.getMessage()`, or dynamically assembled SQL strings. `sql_template` should come strictly from **a controlled SQL constant** reviewed prior to logging.

For dynamically built queries, logging `query_id` plus safe attributes such as `sort_mode=CREATED_ASC` is sufficient when those attributes come from fixed allowlisted enums.

## 5. Parameterized SQL Secures Queries, Not Logs

In JDBC, `PreparedStatement` separates SQL structure from parameter values:

```java
String sql = """
        SELECT id, status
        FROM orders
        WHERE tenant_id = ?
          AND customer_email = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, customerEmail);

    try (ResultSet rs = ps.executeQuery()) {
        // Process rows inside repository.
    }
}
```

This is the right way to prevent user inputs from being interpreted as SQL syntax when properly bound. **However**, a logger sitting below the JDBC layer can observe every `setString(2, customerEmail)` call, or the driver can render SQL with literals when tracing is enabled.

Distinguish three concepts:

| Concept | Goal | Automatically protects logs? |
|---|---|---|
| Parameterized `PreparedStatement` | Pass values safely to SQL, avoiding string-concatenated SQL injection | No |
| TLS for DB connections | Encrypt and authenticate the channel to the DB endpoint as configured | No |
| Log/telemetry policy | Control which data may enter logs, traces, and metrics | Yes, if enforced at every collection point |

Even when the application strictly uses `PreparedStatement`, **database server** logs may record statement details or bind values depending on DBMS, version, protocol, and settings. Both sides must be governed, not just Java loggers.

### Dynamic SQL Requires Dedicated Design

Table names, column names, and `ORDER BY` directions cannot be bound with `?` placeholders like ordinary values. For dynamic sorting, use an **allowlist**:

```java
enum SortMode { CREATED_ASC, CREATED_DESC }

String orderBy = switch (sortMode) {
    case CREATED_ASC -> "created_at ASC, id ASC";
    case CREATED_DESC -> "created_at DESC, id DESC";
};

String sql = """
        SELECT id, status
        FROM orders
        WHERE tenant_id = ?
        ORDER BY
        """ + orderBy;
```

`sortMode` is an enum converted by the application from validated input. Never concatenate a raw client-supplied `orderBy` string into SQL. In logs, if needed, record only the approved `CREATED_ASC`/`CREATED_DESC` enum rather than raw runtime-assembled SQL text.

## 6. JDBC Repository Example: Emitting Safe Events Without Logging Parameters

The following example uses **standard JDBC and `java.util.logging`** for illustration. The code uses `DataSource`, `PreparedStatement`, and `ResultSet` normally, while logging only a fixed operation ID, outcome, duration, and SQLState class.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class SafeOrderLookupRepository {
    private static final Logger LOG =
            Logger.getLogger(SafeOrderLookupRepository.class.getName());

    private static final String QUERY_ID = "orders.find-by-email.v1";
    private static final String SQL = """
            SELECT id, status
            FROM orders
            WHERE tenant_id = ?
              AND customer_email = ?
            ORDER BY id
            """;

    private final DataSource dataSource;

    public record OrderHeader(long id, String status) {}

    public SafeOrderLookupRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<OrderHeader> find(long tenantId, String customerEmail)
            throws SQLException {
        if (tenantId <= 0 || customerEmail == null
                || customerEmail.isBlank()) {
            throw new IllegalArgumentException("Invalid lookup arguments");
        }

        long startedNanos = System.nanoTime();
        String outcome = "SUCCESS";
        String sqlStateClass = "NONE";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(SQL)) {
            ps.setLong(1, tenantId);
            ps.setString(2, customerEmail);
            ps.setQueryTimeout(10);

            List<OrderHeader> results = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    results.add(new OrderHeader(
                            rs.getLong("id"),
                            rs.getString("status")));
                }
            }
            return List.copyOf(results);
        } catch (SQLException error) {
            outcome = "SQL_ERROR";
            sqlStateClass = safeSqlStateClass(error.getSQLState());
            throw error;
        } catch (RuntimeException error) {
            outcome = "APP_ERROR";
            throw error;
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedNanos);

            LOG.log(Level.INFO,
                    "db.query query_id=" + QUERY_ID
                            + " outcome={0} duration_ms={1}"
                            + " sqlstate_class={2}",
                    new Object[]{outcome, elapsedMs, sqlStateClass});
        }
    }

    private static String safeSqlStateClass(String state) {
        if (state == null || state.length() < 2) {
            return "UNKNOWN";
        }
        char first = state.charAt(0);
        char second = state.charAt(1);
        if (!Character.isLetterOrDigit(first)
                || !Character.isLetterOrDigit(second)) {
            return "UNKNOWN";
        }
        return "" + first + second;
    }
}
```

**What this example intentionally omits from logs:**

- `tenantId`, `customerEmail`, `OrderHeader` results, phone numbers, and personal data.
- JDBC URL, username/password, or any connection properties.
- SQL statements with placeholders replaced by values.
- `error.getMessage()` or `ps.toString()`, as either may contain SQL and sensitive values.
- `ResultSet` contents or full serialized DTO JSON.

`sqlstate_class` helps categorize failures such as `08` (connection errors), `23` (constraint violations), or `40` (transaction rollback) when the driver supplies an appropriate SQLState. It is **not sufficient** by itself to determine exact root cause: many drivers use proprietary codes or return empty SQLState.

In this example, `duration_ms` measures from method entry to exit, **including connection acquisition, execution, mapping, and resource cleanup**. Never name a metric `db_execute_ms` when it actually includes other phases. If you need separate borrow time, query time, and fetch time, instrument separate checkpoints and document their exact meanings.

`Logger` only demonstrates the minimum principle. In real systems, use structured logging with a controlled formatter/sink. **The policy must also cover driver, pool, framework, and APM loggers**, not just this repository code.

### Should You Log Row Counts Returned?

Not automatically. On an email-lookup API, `rows_returned=0` or `1` can reveal whether a customer exists. When volume visibility is genuinely required, consider `row_count_bucket=SMALL` or an aggregate histogram under restricted access. Both buckets and exact counts must be evaluated against business rules and inference risks.

## 7. Execution Logging Policies Without Losing Diagnostic Power

Stripping everything from logs can blind operations. A better approach is designing **safe, unambiguous signals**.

Example structured event:

```text
event_name=db.query
query_id=orders.search-pending.v2
db_system=postgresql
db_role=read-replica
phase=EXECUTE
outcome=TIMEOUT
duration_ms=1250
timeout_configured_ms=1000
sqlstate_class=57
retry_attempt=0
trace_id=<server-generated-trace-id>
```

These values are **illustrative**, not a universal SQLState for timeouts. `trace_id` must be generated/normalized by a trusted tracing system; never accept an arbitrary client-controlled request ID string into logs without length and character validation.

### A Minimal Event Schema

| Field | Purpose | Controls to apply |
|---|---|---|
| `query_id` | Identify logical query | Chosen from a controlled constant catalog |
| `outcome` | `SUCCESS`, `SQL_ERROR`, `TIMEOUT`, `CANCELED` | Fixed enum; never copy exception messages |
| `duration_ms` | Measure latency | Document measured phase to avoid misinterpretation |
| `sqlstate_class` | Group DB errors | Record short class only, not raw error message text |
| `db_role` | Distinguish primary, replica, or logical pool | Use safe config labels; avoid sensitive infra addresses |
| `retry_attempt` | Track retry loops | Bound values; never use raw request body |
| `trace_id` | Correlate across services | Generate/validate format; restrict lookup access |
| `transaction_phase` | `NONE`, `ACTIVE`, `COMMIT`, `ROLLBACK` | Never infer transaction committed just because execute succeeded |

**Error codes and retry counts aid diagnosis; bind values are rarely necessary.** When an operation hits a conflict, logging `outcome=OPTIMISTIC_CONFLICT` can track frequency without recording `expectedVersion` or customer IDs.

## 8. Metrics: Measuring Trends with Low-Cardinality Labels

Metrics answer aggregate questions like “which query slowed down?”, “how much did timeouts spike?”, or “is the connection pool exhausting?”.

Example metrics:

```text
jdbc_query_duration_seconds{query_id="orders.find-by-email.v1",
                            outcome="SUCCESS"}
jdbc_query_errors_total{query_id="orders.find-by-email.v1",
                        error_class="08"}
jdbc_pool_active_connections{pool="main"}
jdbc_pool_pending_requests{pool="main"}
jdbc_transaction_rollback_total{reason="timeout"}
```

These are **illustrative names**, not guaranteed to match any specific monitoring library's metric names.

### Never Put Parameter Values in Labels

Strictly avoid:

```text
jdbc_query_duration_seconds{email="user@example.invalid"}
jdbc_query_duration_seconds{order_id="123456789"}
jdbc_query_duration_seconds{access_token="..."}
```

Beyond leaking data, per-user or per-order values cause **massive cardinality growth**, consuming resources, driving up cost, and degrading metric queries.

Appropriate labels belong to small, controlled sets: `query_id`, `outcome`, `db_role`, or `error_class`. Constrain new label values during development and monitor the cardinality of your telemetry backend itself.

### P95/P99, Timeouts, and Transactions

A useful dashboard can track:

- P50/P95/P99 execution times by `query_id` and `outcome`.
- Rates of `TIMEOUT`, `CONNECTION_ERROR`, deadlocks/serialization failures, and unexpected update counts.
- Active/waiting connections, connection acquisition time, and transaction hold duration.
- Batch counts and bucketed batch-size distributions.
- Commit/rollback durations and transactions with indeterminate outcomes.
- Error rates by release, DB type, pool, or environment.

Avoid inferring business state from these metrics without evidence. `executeUpdate() == 1` inside an uncommitted transaction does not mean data is durable.

## 9. Distributed Tracing and APM: SQL Can Leak Into Spans

Tracing connects requests across services and highlights DB call times within the overall flow. The JDBC layer or APM agents may automatically create spans for queries.

```mermaid
flowchart LR
    Req["Server request"] --> Service["Service span"]
    Service --> Repo["Repository span"]
    Repo --> DB["DB client span"]
    DB --> Obs["Trace collector"]
    Repo --> Logs["Application logs"]
    DB --> DBLogs["DB server logs"]
```

Span attributes may include database name, SQL operation, statement type, duration, and errors. **Some instrumentation libraries also capture `db.statement`, rendered SQL, or parameter details.** Never assume an APM agent strips PII automatically.

Recommended policy:

1. Prefer recording `query_id` or a vetted SQL template.
2. Disable **raw bind value** and row-result capture in tracing/driver instrumentation.
3. Restrict custom span attributes added by application code; never call `span.setAttribute("email", value)`.
4. Use trace IDs to link with safe logs; there is no need to duplicate emails or user IDs in both systems.
5. Sampling is not data protection. Even a single span containing a password creates risk regardless of low sampling rates.
6. Collector-side sanitization is a **secondary defense**, not the sole line of protection; data may already pass through agents, buffers, or side channels before filtering.

When enabling auto-instrumentation in a new environment, inspect the **actual exported payload** across all log and trace levels. Do not check only a masked UI dashboard while overlooking raw data at ingestion.

## 10. Drivers, DataSources, Connection Pools, and Proxies Can Also Log SQL

An application can use a safe repository logger and still leak data through other layers:

| Component | Risk | Mitigation |
|---|---|---|
| JDBC driver | Debug/trace printing SQL, bind values, protocol bytes, or error messages | Restrict log levels, review debug flags, disable sensitive tracing in production |
| `PreparedStatement.toString()` | Some drivers render SQL with bound parameters | Never rely on `toString()` for logging |
| Logging proxy or datasource wrapper | Intercepts `setXxx()` and records full bind values | Disable value capture or enforce an allowlist policy inside the wrapper |
| Spring JDBC/framework | Logs SQL templates or exceptions per config | Audit log levels and outputs; never assume all SQL is literal-free |
| Connection pool | Logs JDBC URL, connection config, exceptions | Never log raw config, passwords, credentials; restrict debug dumps |
| DB proxy/gateway | Observes SQL after TLS termination | Configure proxy log settings, access, retention, and masking |
| Database server | General query log, slow query log, audit log may record SQL/literals/params | Review server policies, permissions, and logging modes |
| APM/trace collector | Spans containing statements or environment variables | Strip sensitive fields before export; enforce access and retention |
| Crash dumps/heap diagnostics | May contain parameter objects in JVM memory | Restrict creation, access, sharing, and retention of dumps |

### Key Rule for Spring JDBC

`JdbcTemplate` and `NamedParameterJdbcTemplate` reduce boilerplate JDBC code, yet still rely on a `DataSource`, driver, and SQL. A `DEBUG`/`TRACE` logger, SQL-logging library, or integrated APM can emit completely different details than your custom repository logger.

If deploying logging proxies such as P6Spy or datasource-proxy, evaluate the **exact version, capture configuration, and output formatter**. Never treat adding a SQL-logging library as safe by default. Turn off parameter logging or substitute query IDs and approved fields; test actual log output with diagnostic modes enabled.

### Database-Side Logs Do Not Automatically Follow JVM Policies

Turning off SQL logging in Java **does not** disable `general_log`, `slow query log`, session traces, or DB audit extensions. DBAs may need a separate audit stream for incident diagnostics, which must have its own collection, access, and retention policies independent of app logs.

Never embed sensitive data in SQL comments for “convenient tracing”:

```sql
-- DO NOT DO THIS: comments can be logged by proxies, DBs, or APMs.
SELECT id FROM orders
/* customer_email=user@example.invalid */
WHERE id = ?;
```

To tag queries, use comments **containing only fixed technical codes**, or better yet, correlation/query IDs at an instrumentation layer that exposes no user data.

## 11. Forms of “Data Hiding” That Create a False Sense of Security

### 11.1. Masking Is Not Always Enough

```text
email = "u***@example.com"
phone = "***1234"
account = "********5678"
```

Such masked forms can still enable linkability or re-identification, especially alongside timestamps, tenant IDs, and rare queries. Masking also breaks down when a value appears in an unexpected place, such as JSON inside a `notes` column or an exception message.

**Not collecting the value at all is a better default.** Mask only when an approved business/diagnostic need exists, and inspect real log samples to confirm unmasked copies are not leaking elsewhere.

### 11.2. Hashing Does Not Automatically Render Personal Data Harmless

For example, raw SHA-256 hashes of fixed email addresses can be reversed against candidate email lists, and identical hashes allow cross-event activity linking.

When an identifier must be correlated across events, consider a **keyed pseudonym** (such as an HMAC computed by a trusted system) with clear purpose limitation, secret management, and rotation. Even then, the output remains **linkable data** requiring protection and must never become an unbounded metric label.

Never treat hashing or tokenization as a loophole to bypass log access controls or data protection regulations. Regardless of technique, collection must remain necessary and scoped.

### 11.3. Regex Redaction Has Limits

A regex scrubbing emails or `password=` strings misses many formats: Unicode inputs, JSON payloads, Base64, unlabeled tokens, escaped SQL strings, compressed data, and DB syntax variants.

Therefore, defense should follow this order:

1. **Never place raw values into telemetry events.**
2. Emit fields governed by an explicit schema/allowlist.
3. Validate output values before sending to collectors.
4. Add collector-side redaction for defense in depth.
5. Maintain tests and an incident response process when unintended data collection is detected.

## 12. Special Considerations for Batches, Stored Procedures, JSON, and Large Data

### 12.1. A Batch Is Not a Parameter List to Dump Into Logs

With `PreparedStatement.addBatch()`, a single SQL statement can execute with thousands of parameter sets. Logging every bound tuple scales overhead, log volume, and leak risk with batch size.

```java
String sql = """
        UPDATE inventory
        SET reserved_qty = reserved_qty + ?
        WHERE product_id = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (Reservation change : changes) {
        ps.setInt(1, change.quantity());
        ps.setLong(2, change.productId());
        ps.addBatch();
    }
    int[] counts = ps.executeBatch();
}
```

`Reservation` and `changes` are illustrative domain types. Monitoring should record `query_id=inventory.reserve-batch.v1`, bucketed `batch_size`, `duration_ms`, outcome, failed item count (if policy permits), and DB error class. Do not log `change.productId()` or every `quantity()` by default; those values can disclose inventory levels or customer activity.

`Statement.SUCCESS_NO_INFO` and `Statement.EXECUTE_FAILED` entries must be interpreted properly when inspecting batches; never assume all commands committed simply because `executeBatch()` returned.

### 12.2. Stored Procedures and IN/OUT Parameters

`CallableStatement` can carry `IN`, `OUT`, and `INOUT` parameters. `OUT` values can contain sensitive business data, so never assume only inputs need protection.

```text
query_id=finance.run-settlement-procedure.v1
procedure_call=SUCCESS
duration_ms=178
parameter_count=4
```

Do not log raw `CallableStatement.toString()`, `getString()` of OUT parameters, or full `ResultSet`s returned by stored procedures.

### 12.3. JSON, BLOB/CLOB, and Streams

A `setString()` parameter may hold JSON packed with sensitive fields. A `setBinaryStream()` parameter may hold a PDF or image. CLOBs and long strings can contain unpredictable tokens, secrets, or personal records.

Never materialize an entire stream into a string for “diagnostic logging”. Doing so can:

- Consume large amounts of memory, causing OOM or stalling queries.
- Drain the stream, corrupting or losing the payload sent to the driver.
- Replicate file contents into log stores with different access permissions.

When size telemetry is needed, record only byte counts or size buckets verified by the processing pipeline when permitted by policy. Never compute checksums of sensitive documents just to log them; a hash creates a persistent linkable identifier.

## 13. Logging SQLException Without Leaking Data

`SQLException` provides technical fields:

```java
String state = error.getSQLState();
int vendorCode = error.getErrorCode();
SQLException chained = error.getNextException();
```

These help diagnose connection, constraint, deadlock, and timeout failures. However, **`getMessage()` and chained exceptions** can contain SQL text, schema names, rejected values, JDBC URLs, or database access details depending on the driver.

Use two tiers:

- **Default operational log:** `query_id`, `outcome`, SQLState class, error category code, duration, transaction phase; omit raw error messages.
- **Restricted-access investigation:** if policy permits collecting richer error details, apply content checks, strict access controls, retention limits, and clear purpose; never enable stack traces carrying sensitive data on every request.

`SQLState` is not an absolute universal error code; it can be null, proprietary, or driver-dependent. Some codes are DB-specific, such as PostgreSQL using `57014` for query canceled. When dashboards categorize errors, build an explicitly sourced mapping and test against your exact driver/DB.

### Never Swallow Exceptions to Avoid Logging

```java
try {
    jdbcWork();
} catch (SQLException error) {
    // Record safe error codes, then propagate to transaction owner.
    recordSafeFailure("orders.update-state.v2", error.getSQLState());
    throw error;
}
```

`jdbcWork()` and `recordSafeFailure(...)` are illustrative methods. Do not discard exceptions merely because raw messages cannot be logged. Inside transactions, services still need to roll back, classify retries, handle uncertain commit states, and return appropriate errors.

**Commit boundary:** logging `UPDATE_SUCCESS` after `executeUpdate() == 1` does not prove the transaction committed. If commit fails or drops its response, the outcome may be `UNKNOWN`; never log `COMMITTED` without confirmation.

## 14. Operational Logs Differ from Business Audit Logs

These two recording streams are frequently confused:

| Attribute | JDBC operational log | Business audit log |
|---|---|---|
| Question answered | “Which query was slow or failed?” | “Who performed what action, when, under which authority?” |
| Correlation keys | `query_id`, trace ID, error class | Managed actor/subject ID, business action, entity, and outcome |
| Frequency | Potentially per query, aggregated/sampled | Driven by auditable business actions |
| Personal data | Not needed by default | May require approved fields under strict access control |
| Retention | Sized for operational diagnostics | Governed by audit, legal, and business compliance rules |
| Access control | Authorized operations personnel | Authorized audit/compliance personnel |
| Integrity | Useful, typically non-authoritative | May require tamper resistance, reconciliation, and commit-boundary proof |

To audit a business event like “order approved”, emit an audit record per your business contract, ideally coordinated with the transaction or outbox pattern. Never try to manufacture an audit trail simply by turning on JDBC logging for all `UPDATE` statements and parameter values.

**Note:** some audit events require an actor ID or order ID for investigation, yet those fields must still be classified, access-restricted, and retention-managed. Never copy audit payloads into general app logs just because both systems share a trace ID.

## 15. Log Lifecycle: Access, Retention, Deletion, and Incident Response

Data protection does not end once the logger emits a line. Govern the entire pipeline:

```mermaid
flowchart TD
    App["App / JDBC / driver"] --> Agent["Collector or agent"]
    Agent --> Pipeline["Filter / normalization pipeline"]
    Pipeline --> Storage["Log/tracing storage"]
    Storage --> Dashboard["Dashboard & search"]
    Storage --> Backup["Backup / archive"]
    Dashboard --> Access["Authorized users"]
    Pipeline -. "Sensitive data detected" .-> Incident["Leak response workflow"]
```

Key controls:

1. **Access control:** do not grant all developers or staff default access to production logs. Enforce least privilege and audit reads of sensitive data.
2. **Encryption and transport:** protect collector links and log storage per infrastructure policy. TLS secures transit—it does not sanitize sensitive payloads.
3. **Retention:** retain logs only as long as approved purposes require; configure automated deletion/rollover and archive rules.
4. **Search and sharing:** avoid pasting logs into tickets, chat, emails, or external AI tools without authorization.
5. **Sampling:** reduces cost and volume, but never replaces redaction or non-collection defaults.
6. **Backups:** entries deleted from live dashboards may persist in snapshots or cold archives; remediation plans must cover downstream copies.
7. **Leak incident response:** upon discovering tokens or PII in logs, stop collection, revoke or rotate exposed secrets if needed, restrict access to historic records, assess scope, and follow organizational incident procedures.
8. **Policy re-verification:** every driver upgrade, APM rollout, framework addition, logging proxy swap, or cloud migration warrants re-checking actual emitted data.

Where regulations or contracts impose specific data mandates, deployment policies must satisfy those rules. This lesson focuses on JDBC engineering and data-minimization principles, not legal advice for specific regimes.

## 16. Emergency Debug Mode: Can Parameter Logging Be Enabled?

When production hits a hard-to-reproduce bug, operators may be tempted to turn on driver debug logging and print every parameter. That is precisely when controls slip, expanding log capture while real users and sensitive payloads flow through.

A safer procedure:

- Start with `query_id`, approved SQL templates, error categories, timings, safe tracing, and secret-free execution plans.
- Use test environments and **synthetic data** to reproduce issues.
- When more detail is needed, add only allowlisted, approved fields for the specific operation.
- Diagnostic modes must have an owner, time bound, toggle authorization, config-change audit logging, and automatic expiration.
- Never turn on collection of raw passwords, tokens, recovery codes, private keys, full `ResultSet`s, or BLOBs just because “debug mode” is active.
- Check stdout, local log files, APM, proxies, and the database server so no unexpected secret capture path remains active.

If inspecting a specific business value is genuinely required for investigation, use an **approved data-access workflow** at the authoritative store with proper audit and permissions, rather than broadcasting that value into shared logs.

## 17. Policy Testing: Proving Logs Contain No Secrets

Logging tests are part of security testing, not just SQL syntax checks.

### 17.1. Minimum Test Suite

| Case | Action | Expected outcome |
|---|---|---|
| Successful query | Bind synthetic email/tenant ID | Query ID and duration present; **no raw email/tenant ID** |
| Constraint SQL error | Insert value violating unique constraint on test DB | Error class recorded; no offending value or raw message logged |
| Timeout | Trigger query timeout with synthetic data | Correct outcome; full `PreparedStatement` not printed |
| Connection failure | Stop test endpoint or fault proxy | No credentials or secret-bearing JDBC URL logged |
| Batch | Execute multiple synthetic parameter sets | No bound value list emitted; only approved batch metadata |
| Stored procedure | Invoke `CallableStatement` with OUT param | No raw IN/OUT values logged |
| BLOB/CLOB | Bind synthetic content | Payload not logged; log volume does not scale with content size |
| Newline/escape inputs | Synthetic email/string containing newlines | Not written raw to logs (prevents log injection) |
| APM/tracing | Enable instrumentation with synthetic data | Spans contain no bind values, literal SQL, or row data |
| Driver DEBUG/TRACE | Test supported logging configuration | Disallowed in production if sensitive logs are produced |
| Failure at commit | Simulate uncertain state | Never logs `COMMITTED` solely from update counts or exceptions |

### 17.2. Testing a Normalized Event Helper

Rather than needing a live database for every assertion, test **event construction** with JUnit 5. For example, a helper taking technical inputs **without accepting SQL text or parameters**:

```java
import java.util.Map;

public final class SafeQueryEvent {
    private SafeQueryEvent() {}

    public static Map<String, Object> from(
            String queryId, String outcome, long durationMs,
            String sqlStateClass) {
        if (!queryId.matches("[a-z0-9.-]{1,80}")) {
            throw new IllegalArgumentException("Invalid query id");
        }
        if (!outcome.equals("SUCCESS")
                && !outcome.equals("SQL_ERROR")
                && !outcome.equals("TIMEOUT")) {
            throw new IllegalArgumentException("Invalid outcome");
        }
        if (durationMs < 0) {
            throw new IllegalArgumentException("Invalid duration");
        }
        if (!sqlStateClass.matches("[A-Za-z0-9]{2}|NONE|UNKNOWN")) {
            throw new IllegalArgumentException("Invalid SQLState class");
        }

        return Map.of(
                "query_id", queryId,
                "outcome", outcome,
                "duration_ms", durationMs,
                "sqlstate_class", sqlStateClass);
    }
}
```

The method signature accepts no `email`, `password`, `parameterValues`, `rawSql`, or `ResultSet`. Designing around an **allowlist schema** is far easier to verify than a method accepting `Object... values` and trying to scrub them before logging.

Example test:

```java
import java.util.Map;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SafeQueryEventTest {
    @Test
    void eventContainsOnlyApprovedKeys() {
        Map<String, Object> event = SafeQueryEvent.from(
                "orders.find-by-email.v1", "SUCCESS", 37, "NONE");

        assertEquals(4, event.size());
        assertEquals("orders.find-by-email.v1", event.get("query_id"));
        assertFalse(event.containsKey("email"));
        assertFalse(event.containsKey("password"));
        assertFalse(event.containsKey("sql"));
        assertFalse(event.containsKey("parameters"));
    }

    @Test
    void rejectsArbitraryQueryId() {
        assertThrows(IllegalArgumentException.class,
                () -> SafeQueryEvent.from(
                        "user@example.invalid", "SUCCESS", 1, "NONE"));
    }
}
```

This is a **unit test on event structure** and does not prove other loggers are safe. Integration tests are required to capture actual logs from repositories, drivers, and APMs using recognizable **synthetic canary values** to confirm they never appear in outputs. Never put real customer data into tests.

### 17.3. Testing Full Pipeline Output

An end-to-end test can:

1. Use a test database and test account, creating a synthetic value with a unique marker string.
2. Run successful queries, failing queries, batches, and transactions through the real `DataSource`/pool.
3. Collect application logs, driver logs, proxy logs, trace collector output, and accessible database logs.
4. Search for the synthetic marker in raw payloads, not merely in a masked dashboard UI.
5. Confirm events still contain `query_id`, error class, duration, and trace ID needed for diagnostics.
6. Verify connection errors/timeouts also do not leak URLs, credentials, or parameters in exception messages.
7. Repeat whenever upgrading drivers, frameworks, logging wrappers, APM agents, or DB configurations.

If a collector violates policy or parts of the log pipeline cannot be inspected, document the testing gap rather than claiming “full protection verified”.

## 18. Common Mistakes When Logging SQL and Parameters

| Mistake | Consequence | Fix |
|---|---|---|
| Logging `ps.toString()` to get “full SQL” | Drivers may interpolate bind values into the string | Log `query_id`, vetted template, timings, and outcome |
| Logging every `setString()`/`setObject()` in a wrapper | Exposes emails, tokens, and business payloads | Never capture values; permit only classified metadata |
| Leaving driver trace enabled unbounded in production | Emits SQL, parameters, protocol, and config | Enforce log-level policy, pre-enable review, expiry, and testing |
| Assuming `PreparedStatement` makes logs safe | Loggers/DBs can still capture bind values | Govern telemetry independently at every layer |
| Assuming TLS removes sensitive data from logs | TLS protects transit only | Classify and minimize telemetry events |
| Relying solely on email-masking regex | Misses tokens/JSON/escapes and allows re-identification | Use allowlists and avoid collecting raw values at source |
| Hashing all IDs/emails and treating them as harmless | Subject to dictionary lookup or behavioral linking | Assess purpose and use managed pseudonyms only if truly required |
| Putting `user_id`/`order_id` in metric labels | Data leaks and cardinality explosion | Use `query_id` and bounded labels |
| Logging raw `SQLException.getMessage()` | Can leak SQL, offending values, JDBC URL | Log vetted error class/SQLState; propagate exception cleanly |
| Logging `ResultSet` to debug mappers | Exposes entire query results | Test mappers with synthetic data; log mapper/query ID |
| Logging BLOB/CLOB or stream contents | Drains streams/RAM and leaks large payloads | Log approved size metadata only |
| Fixing Java loggers while ignoring DB/proxy/APM | Data still captured at other tiers | Verify the full end-to-end pipeline |
| Using one log stream for both audit and debug | Hard to manage permissions/retention; over-collects data | Separate audit events from operational telemetry |
| Logging `SUCCESS` before commit and assuming tx succeeded | Commit may fail or remain unknown | Tag transaction phase and outcome explicitly |
| Not re-testing across driver upgrades | Default logging/tracing behavior can change | Add negative tests in CI or verification pipelines |

## 19. Practice Exercise: Designing a Safe JDBC Logging Policy

Suppose an application has APIs for customer lookup, order creation, inventory reservation, and report export. Practice using **synthetic** data:

1. **Inventory queries:** list each `query_id` and SQL template requiring monitoring. Classify which parameters are PII, secrets, business data, or technical metadata.
2. **Design an allowlist:** pick a minimal log field set including `query_id`, `outcome`, `duration_ms`, `sqlstate_class`, and a normalized trace ID. Explicitly list prohibited fields.
3. **Compare logging behaviors:** run a sample JDBC repository with a parameterized `PreparedStatement` and verify the logger never receives `customerEmail`.
4. **Simulate errors:** throw a synthetic `SQLException` whose message embeds fake sensitive data, and confirm logs emit only safe error classes.
5. **Test batching:** construct 100 synthetic parameter sets and run `addBatch()`/`executeBatch()`. Verify logs contain no bound value arrays.
6. **Test tracing:** enable instrumentation in a test environment and search raw span payloads for the synthetic marker.
7. **Inspect the DB layer:** check whether the test DB's general/slow query logs record literals or bind values; adjust server policies if needed.
8. **Define retention:** specify who can read logs, retention duration, backup locations, deletion workflows, and incident response if secrets are accidentally logged.
9. **Verify observability:** build a dashboard grouped by `query_id` and outcome; verify slow queries, error rates, and pool pressure can be diagnosed without sensitive data.
10. **Negative tests:** pass strings with newlines, JSON, and fake emails as bind values; confirm none appear in any tested telemetry sink.

### Self-Assessment Questions

- Why does `PreparedStatement` prevent SQL injection without automatically preventing loggers from leaking bind values?
- In JDBC monitoring, what benefits does `query_id` provide over logging full SQL and parameters?
- Why can't data safety be classified purely by `VARCHAR`, `BIGINT`, or a column named `status`?
- Should `ResultSet` rows or `CallableStatement` OUT parameters be logged during failure investigation? Why or why not?
- Why are `PreparedStatement.toString()` and `SQLException.getMessage()` risky log sources?
- Why shouldn't emails, order IDs, or tokens be placed in metric labels?
- Why don't tokenization, hashing, or regex masking replace a data-minimization policy?
- Does an `UPDATE` returning count `1` prove the transaction committed?
- If application logs are already safe, why must you still inspect the JDBC driver, DB proxy, APM, and database general query log?
- Which tests prove logs contain no PII across collection, storage, and search?

### Key Takeaways

**Logging SQL and parameters in JDBC is a data-protection decision, not just turning on DEBUG.** `DataSource`, `PreparedStatement`, `ResultSet`, and drivers emit valuable signals, yet bind values, SQL literals, row data, error messages, and connection strings can carry secrets or personal data. **Default to not collecting raw values**, using stable `query_id`s, outcomes, durations, SQLState classes, and allowlisted fields; enforce the policy across repositories, frameworks, drivers, pools, APMs, proxies, and database servers. Metrics and traces require bounded labels free of personal identifiers. Govern access, retention, and separate debug/audit workflows, and test with synthetic canaries to verify zero leaks. Effective monitoring diagnoses slow queries, failures, and transactions without turning logs into an uncontrolled replica of database contents.
