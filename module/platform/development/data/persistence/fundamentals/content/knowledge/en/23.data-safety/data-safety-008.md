# Masking Sensitive Information in Logs, Queries, and Errors

## Learning Objectives

After this lesson, learners can:

- Identify the types of data requiring protection when Java applications access persistence: login secrets, API keys, tokens, account numbers, personal identifiers, customer data, and internal system details.
- Distinguish **omission (data minimization)**, **masking**, **redaction**, **keyed pseudonymization**, **encryption**, and **access control**.
- Point out leak paths through HTTP logs, JDBC/ORM logs, SQL statements, query results, stack traces, error messages, metrics, and distributed tracing.
- Write Java examples using `PreparedStatement`, allowlist-based logging, exception mapping, and correlation IDs without spreading sensitive data.
- Design queries and DTOs returning only necessary data, enforce tenant authorization, and understand protection limits when using SQL views or database masking.
- Build tests and operational workflows to detect data exposure, prevent regressions, and respond when sensitive data enters logs.

## 1. Why Are Logs and Queries Also a Data Leak Surface?

A Java service receives a request to view customer information. Personal data in database tables may be encrypted on disk and readable only by the application account. Yet if a developer writes:

```java
// WRONG EXAMPLE: never put real sensitive data into logs like this.
log.info("Customer lookup: email={}, token={}", email, bearerToken);
```

then the **email and bearer token** can appear in application logs, container stdout, centralized collectors, dashboards, log backups, error messages pasted in chat, or support tickets. Database encryption **never protects copies created inside logs**.

Likewise, a SQL statement concatenated directly from input:

```java
// WRONG EXAMPLE: creates both SQL injection risk and data leakage.
String sql = "SELECT * FROM customer WHERE email = '" + email + "'";
log.debug("SQL: {}", sql);
```

introduces two **separate** issues:

1. **SQL injection:** user-supplied content can alter statement structure.
2. **Observability data leak:** the query string containing the email enters logs, traces, or diagnostic tools.

Switching to `PreparedStatement` eliminates most SQL injection risk by separating **SQL structure** from **parameter values**, yet **does not automatically prevent** bound values from being recorded by JDBC/ORM debuggers or database logs. Both risks must be controlled independently.

Within the **Data Safety** section of module `DATA_PERSISTENCE_FUNDAMENTALS`, this topic connects directly to Java persistence boundary design, connection security, transactions, queries, schemas, error handling, and operability. A system is safe only when sensitive data is protected **across the entire path**, not merely inside storage tables.

### Data Flow and Where Copies Can Appear

```mermaid
flowchart TD
    U[Client / user] --> HTTP[HTTP middleware / access logs]
    HTTP --> APP[Java service / application logs]
    APP --> JDBC[JDBC / ORM SQL logging]
    JDBC --> DB[(Database / query diagnostics)]
    APP --> TR[Metrics / tracing / APM]
    DB --> ER[SQLException / server error details]
    ER --> APP
    APP --> RESP[API error response]
    HTTP --> AG[Log agent / collector]
    APP --> AG
    JDBC --> AG
    AG --> SEARCH[(Log index / archive / backup)]
    TR --> SEARCH
```

**Core mindset:** the more places data is copied, the more permissions, retention periods, and propagation paths you must govern. Prioritize **never generating sensitive copies** in the first place rather than hoping downstream pipeline filters erase every trace.

## 2. Data Classification: What Is Allowed in Logs?

Systems handle data categories with different risk profiles. Exact rules depend on law, contracts, company policy, and system type; the table below is an **illustrative technical classification**, not a substitute for organizational data-protection policies.

| Data category | Examples | Default log/trace handling |
| --- | --- | --- |
| **Authentication secrets** | Passwords, private keys, API keys, refresh/access tokens, session cookies, OTPs | **Never log**, not even partial tokens without specialized policy; never put in URLs/tags |
| **Sensitive payment data** | Full card numbers, CVVs, banking details, payment keys | Never log raw values; approved metadata or substitute identifiers only |
| **Personal data (PII)** | Emails, phone numbers, addresses, national IDs, dates of birth | Do not log raw by default; use substitute IDs/masking only for permitted purposes |
| **Confidential business data** | Contract pricing, salaries, balances, transaction history, health records | Never log payloads; if audit needed, use dedicated minimal schema with separate access |
| **Internal details** | JDBC URLs, DB hosts, internal table names, parameterized SQL, stack traces | Never return to clients; restrict to authorized operational channels |
| **Low-sensitivity telemetry** | Fixed use-case names, outcome statuses, standardized error codes, durations, row counts | Usually safe after assessing risk and cardinality |
| **Correlation IDs** | Server-generated IDs linking request–log–trace | Safe when free of PII or secrets; still govern access/retention |

**Note:** a seemingly technical `customerId` can still qualify as personal data if it links directly to an individual. A `tenantId` may reveal customer identities or contract relationships. Never assume internal identifiers are automatically safe for broad logs.

### 2.1. Classify by Purpose of Use

A field can serve different operational purposes:

- **Technical diagnostics:** needs failing endpoint, database error class, duration, and trace ID; rarely needs email contents or access tokens.
- **Business auditing:** needs who performed what action, outcome, and timestamp; may require approved identifiers, signatures, or immutable records in a **separate audit system**.
- **Customer support:** might need the last 4 digits of a transaction code or a masked email, never full card numbers.
- **Abuse detection:** sometimes needs stable correlation across events; can use keyed pseudonymization under strict access controls.

**Never use debug logs as an audit ledger.** Audit logs have dedicated schemas, access controls, integrity guarantees, retention schedules, and collection purposes; they should also avoid unnecessary secrets.

## 3. Data-Hiding Techniques and Their Limits

| Technique | How it works | Best suited for | What not to misunderstand |
| --- | --- | --- | --- |
| **Omission (omit)** | Never include sensitive fields at all | Passwords, tokens, transaction payloads | Cannot recover value from logs later; usually the desired goal |
| **Redaction** | Replace whole value with `[REDACTED]` or drop field | Headers, bodies, error details not allowed to appear | Downstream pipeline filters can miss upstream copies |
| **Masking** | Reveal only part per policy | Support emails, approved last 4 digits | Revealed portion may still identify or allow inference |
| **Tokenization** | Replace raw value with random token mapped in separate vault | Controlled references to sensitive data | Token mapping vault remains a high-value target; not automatic encryption |
| **Keyed pseudonymization** | HMAC over normalized identifier for linking | Internal event correlation when permitted | Links events and remains protected data; key exposure harms privacy |
| **Encryption** | Protect stored/transmitted bytes with keys | Databases, backups, log archives when retention genuinely required | If plaintext was logged before storage encryption, secrets persist in logs |
| **Access control / retention** | Restrict readers, destinations, and lifespan | All logs/traces | Does not undo over-collection or sending data to wrong systems |

**Masking reduces exposure yet does not mean anonymization.** Showing `a***@example.com` still reveals the domain, first character, and sometimes enough to identify someone. The last four digits of an account can also remain personal data. Mask data only after deciding **that partial visibility is genuinely required** for the task.

### 3.1. Why Regex Scrubbing Should Not Be the Sole Defense

A regex such as `replaceAll("\\d{16}", "[REDACTED]")` can:

- Miss card numbers with spaces, hyphens, or newer formats;
- Corrupt valid 16-digit timestamps, parcel codes, or non-sensitive numbers;
- Miss emails/tokens inside nested JSON, URL-encoded strings, or exception causes;
- Run only **after** sensitive data already existed in the initial log event.

Therefore, a **field allowlist** at the point logs are created is far more reliable than a blocklist of patterns to scrub. Collector-side redaction is a **backup layer** for unavoidable leaks, not an excuse to dump full requests and scrub later.

### 3.2. Plain Hashing Does Not Anonymize Predictable Identifiers

To correlate events by email, teams often log `SHA-256(email)` assuming the email is anonymized. Yet emails, phone numbers, and area codes occupy guessable spaces; anyone with candidate inputs can hash them and match against logs (dictionary attack).

A **keyed HMAC** resists offline guessing while the secret key stays protected. Still, identical inputs under the same key yield identical outputs, enabling tracking across events. It is **pseudonymization**, not full anonymization. Define purpose, key lifecycle, rotation, access controls, and retention.

## 4. Preventing Leaks Right Inside the Java Application

### 4.1. Never Log Whole Requests, Entities, or User Objects

Common mistakes:

```java
// WRONG EXAMPLE: toString() may include email, token, or address.
log.info("Received request: {}", request);

// WRONG EXAMPLE: JPA entity may hold sensitive fields,
// lazy relations, or full payment details.
log.debug("Updated customer: {}", customerEntity);

// WRONG EXAMPLE: logging raw response can spread additional PII.
log.info("Response: {}", responseBody);
```

Java `record`s generate `toString()` printing all component values unless overridden. With Lombok `@Data`, `@ToString`, or debug serializers, objects can even traverse nested relations. **Never rely on `toString()` as a security filter.**

Replace with intentionally constructed logs using **approved fields**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import java.util.UUID;

public final class CustomerLookupService {
    private static final Logger LOG =
            LoggerFactory.getLogger(CustomerLookupService.class);

    private final CustomerRepository repository;

    public CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    public CustomerSummary find(UUID tenantId, UUID customerId) {
        String operationId = UUID.randomUUID().toString();
        long started = System.nanoTime();
        LOG.info("customer_lookup_started operation_id={}", operationId);

        try {
            CustomerSummary result =
                    repository.findAuthorized(tenantId, customerId);
            LOG.info("customer_lookup_completed operation_id={} outcome=success",
                    operationId);
            return result;
        } catch (RuntimeException error) {
            LOG.warn("customer_lookup_failed operation_id={} error_type={}",
                    operationId, safeErrorCode(error));
            throw error;
        } finally {
            long elapsedMs = (System.nanoTime() - started) / 1_000_000L;
            LOG.debug("customer_lookup_duration operation_id={} elapsed_ms={}",
                    operationId, elapsedMs);
        }
    }

    private static String safeErrorCode(RuntimeException error) {
        if (error instanceof CustomerNotFound) {
            return "NOT_FOUND";
        }
        if (error instanceof PersistenceUnavailable) {
            return "PERSISTENCE_UNAVAILABLE";
        }
        return "UNEXPECTED";
    }
}
```

`CustomerRepository`, `CustomerSummary`, `CustomerNotFound`, and `PersistenceUnavailable` are illustrative application types; the snippet focuses on **logging policy**. In real code, ensure the repository verifies tenant authorization. Do not log `tenantId`/`customerId` if identifier classification policy forbids it; `operationId` is freshly generated for troubleshooting, never derived from emails or tokens.

**Watch error calls:** `LOG.error("Failure", error)` typically prints the entire stack trace and cause chain; an `SQLException` or validator error can contain SQL literals, parameters, table names, or user inputs. Passing an exception as the final logger argument does not automatically scrub its contents. When stack traces are needed, route them to **access-restricted diagnostic channels** with source-aware sanitization rather than broad access-log streams.

### 4.2. Correlation IDs and MDC Are Not Dumping Grounds for User Data

SLF4J `MDC` attaches fixed context fields like `request_id` and `trace_id` to logs. A clean pattern:

```java
import org.slf4j.MDC;
import java.util.UUID;

public void handleRequest() {
    String requestId = UUID.randomUUID().toString();
    try (MDC.MDCCloseable ignored = MDC.putCloseable(
            "request_id", requestId)) {
        executeUseCase();
    }
}
```

This uses MDC with a server-generated ID. On thread pools, clear MDC so context never bleeds across requests; in async/reactive code, context propagation depends on framework mechanisms—never assume `ThreadLocal` crosses threads automatically. **Never put `Authorization`, `Cookie`, email, or raw request bodies into MDC.**

### 4.3. Preventing Log Injection

Client-controlled values can contain newlines, timestamp-like text, or JSON syntax that forges log events. Never pass free-form input directly into log messages; when logging an allowed field is truly required, use structured loggers/encoders that escape properly, cap length, and whitelist characters semantically.

Never assume `{}` placeholders in a logger **sanitize content**: placeholders avoid manual string concatenation yet still print the entire passed value.

## 5. Querying Data: Select Only Needed Fields and Mask at the Right Boundary

### 5.1. Avoid `SELECT *` When a Use Case Needs Only a Few Fields

Suppose the `customer` table stores email, phone, shipping address, verification data, and a public identifier. A listing page only needs display name and account status.

```sql
-- AVOID for listing pages:
SELECT *
FROM customer
WHERE tenant_id = ?;

-- BETTER: load only the fields the screen actually needs.
SELECT public_id, display_name, account_status
FROM customer
WHERE tenant_id = ?
ORDER BY public_id
LIMIT ?;
```

In JDBC, `?` is bound via `PreparedStatement`. The second query cuts sensitive copies traveling through the driver, JVM heap, ORM entities, serializers, and tracing. It may also reduce network transfer, though performance gains should be benchmarked on real workloads.

**Data minimization** protects more reliably than running `SELECT *` and masking email right before HTTP serialization: sensitive fields were already loaded into the app and risk accidental logging at any intermediate step.

### 5.2. Use `PreparedStatement`, Never Splice Data into SQL Literals

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class CustomerStatusReader {
    private final DataSource dataSource;

    public CustomerStatusReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findStatus(UUID tenantId, UUID publicId)
            throws SQLException {
        String sql = """
                SELECT account_status
                FROM customer
                WHERE tenant_id = ? AND public_id = ?
                """;
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, tenantId);
            statement.setObject(2, publicId);

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next() ? rows.getString("account_status") : null;
            }
        }
    }
}
```

This assumes the app resolved and verified `tenantId` from auth context. In practice, `null` may become `Optional` or a domain result distinguishing missing vs. unauthorized; database errors are handled at the error boundary. The focus here is **parameterized SQL, tenant filtering, and omitting unneeded sensitive columns**.

#### What Does SQL Parameterization Solve?

| Mechanism | Risk reduced | What remains unprotected |
| --- | --- | --- |
| Bind `?` via `PreparedStatement` | Reduces SQL injection by passing inputs as data | JDBC/ORM loggers can still record bound values |
| Never print `sql + params` | Cuts sensitive copies in app logs | DB/query diagnostics may still record statements and params |
| Select only needed columns | Prevents transporting unneeded sensitive columns into Java | Columns still exist in DB and need access/backup controls |
| Filter by tenant | Reduces accidental cross-tenant reads | Still requires auth/authz and securing write paths |
| Mask DTO or response | Limits value exposed to clients | Does not erase raw data already loaded or logged upstream |

For dynamic table names, column names, or `ORDER BY`, **bound parameters cannot substitute for identifiers**. Never concatenate raw input into identifiers; map through a fixed server-side allowlist.

### 5.3. Mask in SQL Projections When Callers Only Need a Hint

A customer support screen only needs to confirm which phone number is on file using **the permitted trailing digits**:

```sql
-- PostgreSQL: assumes support agent already passed tenant authorization.
SELECT
    public_id,
    CASE
        WHEN phone IS NULL THEN NULL
        WHEN length(phone) > 4
            THEN repeat('*', length(phone) - 4) || right(phone, 4)
        ELSE '[REDACTED]'
    END AS phone_hint
FROM customer
WHERE tenant_id = ?
  AND public_id = ?;
```

This query **never returns the raw `phone` column** for this use case. Still, it reads the source column inside the database to transform it, and `phone_hint` reveals partial info. Column names, revealed character counts, and display rights must follow business policy. For phones with `+`, spaces, or dashes, standardize normalization before masking if needed.

If using a masked SQL view, grant **least privilege**: the role should access only the view/approved columns without direct `SELECT` on the underlying raw table. Test as the actual DB role. **Never assume a view is a complete security boundary by default**: in PostgreSQL, permissions and Row-Level Security behavior through views depend on owner, view options, and version; verify with DBAs rather than guessing from `CREATE VIEW`.

### 5.4. Query Results and Pagination Can Still Leak

When a query returns thousands of rows with emails or addresses:

- Logging/debugging a full `ResultSet` dumps bulk data into logs;
- Mapper exceptions can include raw row contents in conversion errors;
- APM tools can capture SQL statements, bound values, or response bodies;
- Bulk export queries can create unprotected CSV/JSON files;
- BI tools or notebooks often save **query results** in histories, caches, and downloads.

Therefore, govern **projections, row limits, tenant scope, query permissions, retention, and export channels** before focusing solely on log masking.

## 6. PostgreSQL and ORM Tools: Where Else Can Queries Appear?

Even if Java never calls `LOG.debug("SQL ...")`, query details can still be recorded elsewhere. Review these locations for your exact configurations and **versions**:

| Observability source | Can contain | Recommended control |
| --- | --- | --- |
| **Hibernate SQL logger** | Emitted SQL, potentially including literals or schema info | Disable unneeded SQL debug/trace; control log access |
| **Hibernate JDBC bind logger** | Bound parameter values, including emails/tokens used in queries | Never enable bind-value TRACE in production with real data unless verified scrubbing exists |
| **JDBC proxy/logger** | SQL + parameters + timings | Configure to suppress raw params; use query/op IDs instead of printing values |
| **PostgreSQL statement/error logs** | SQL statements, some parameter values/error details depending on config | Audit `log_statement`, `log_min_duration_statement`, `log_min_error_statement`, and logging settings |
| **`pg_stat_activity`** | `query` text and active backend info | Restrict stats read privileges; avoid verbatim query copying |
| **`pg_stat_statements`** | Normalized SQL templates, query IDs, stats | Normalization is not guaranteed PII sanitization for every statement |
| **`auto_explain` / plan logs** | Query plans and predicates in some configs | Assess sensitivity, sampling, and log storage |
| **APM / trace collectors** | DB statements, tags, query args, exception events | Capture only reviewed attributes; restrict payload capture/sampling |
| **SQL consoles/history** | Ad-hoc manual queries and exported files | Govern query practices, workstation controls, and history retention |

### 6.1. Disabling SQL Bind Logging Is a Security Measure, Not Just Noise Reduction

In Hibernate, logger names and bind-value logging vary across major versions. Some versions use categories like `org.hibernate.orm.jdbc.bind` at `TRACE` level. Enabling it for debugging turns:

```sql
SELECT id FROM customer WHERE email = ?;
```

into a log entry exposing **the bound email value**, even though the SQL uses a placeholder. In environments with real data, check exact enabled categories, where logs forward (stdout/collector), retention, and who can read them.

**Never turn on full ORM `TRACE` in production** as a routine latency debugging step. Usually timings, query counts, plans, `queryid`, and pool metrics suffice without capturing raw parameters. When diagnosing sensitive-data issues, use synthetic environments or tightly scoped, time-bound, approved diagnostic procedures.

### 6.2. PostgreSQL Logging Settings to Audit

Relevant PostgreSQL parameters include:

- `log_statement`: controls which statement classes are logged.
- `log_min_duration_statement`: logs statements exceeding a duration threshold.
- `log_min_error_statement`: can log statements triggering errors above a severity threshold.
- `log_parameter_max_length` and `log_parameter_max_length_on_error`: on supported versions, control how much of bound parameter values is logged in those contexts.
- `log_line_prefix`: adds correlation metadata; never put user payloads into app-supplied prefixes.

**Warning:** semantics, applicability, defaults, and mutability vary by PostgreSQL version and managed service. Never copy an internet snippet and assume log streams are clean. DBAs should inspect documentation/`SHOW` on the running version, test with **synthetic values** in an isolated environment, and check what log files/collectors actually receive.

No single server flag protects copies created by applications, proxies, JDBC drivers, query consoles, and tracing.

### 6.3. Observing Locks and Connections Without Fetching Raw SQL Text

When investigating slow queries or hung transactions, a diagnostic query can select strictly operational fields:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY xact_start NULLS LAST;
```

This query **omits the `query` column**, lowering the risk of pasting literal SQL into tickets. Still, `pid` and stats remain internal operational data; restrict access by role. Similarly, when `pg_stat_statements` is enabled, prefer `queryid`, `calls`, `total_exec_time`, and `shared_blks_read` to rank cost without printing raw `query` text:

```sql
-- Run only if extension/version supports these columns.
SELECT
    queryid,
    calls,
    round(total_exec_time::numeric, 2) AS total_exec_ms,
    shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

`queryid` identifies statement templates rather than guaranteeing no sensitive data exists. For certain statements, table names, identifiers, or literals may still appear in plans/logs. Stripping text from diagnostic `SELECT`s is **one defense layer**.

### 6.4. `EXPLAIN` Also Requires Access Control

`EXPLAIN` can display filter conditions, table/index names, and literals or stats related to queries. Never paste plans containing real data or sensitive SQL into public issues. `EXPLAIN ANALYZE` **actually runs the SQL**, so never execute it on production writes/deletes just to "check performance" without understanding side effects and permissions.

Database admin, migration, and backup tools also maintain their own logs/histories; apply the same data-classification policy across those channels.

## 7. Database and HTTP Errors: Informative Yet Free of Internal Leaks

Errors can originate across many layers:

```text
Client input -> Validation -> Service -> JDBC/ORM -> PostgreSQL
                                      |
                                      v
                                SQLException
                                      |
                            Error mapping boundary
                                      |
                        Stable code + safe response
```

Avoid code like:

```java
// WRONG EXAMPLE: vendor message may expose SQL, columns, values, or hostnames.
catch (SQLException error) {
    return ResponseEntity.status(500).body(error.getMessage());
}
```

Database messages may reveal constraint/table names, duplicate values, query snippets, hostnames, connection errors, or parameters. They exist for DBMS diagnostics, **not as safe end-user messages**.

### 7.1. Classifying Errors from Structured Signals

In PostgreSQL, `SQLSTATE` enables error classification without exposing raw `SQLException.getMessage()`:

| Example SQLSTATE | Common meaning | Appropriate handling |
| --- | --- | --- |
| `23505` | Unique violation | Map to business conflict if matching expected constraint; never leak duplicate value |
| `23503` | Foreign-key violation | Handle invalid reference; avoid disclosing existence of unauthorized resources |
| `23502` | Not-null violation | Fix validation/schema; never expose internal column names |
| `40001` | Serialization failure | Roll back and consider bounded **full-transaction** retry |
| `40P01` | Deadlock detected | Roll back, controlled retry, and investigate lock ordering |
| `08xxx` class | Connection errors | Report temporary unavailability; verify commit outcome before retrying side effects |

**Do not map every `23505` to "Email already exists"**: the same SQLSTATE can come from another unique constraint. Map to a specific business message only when the adapter knows **which exact operation and constraint** failed and disclosing it is permitted; never extract constraint names/values from raw errors for clients.

Timeouts right at `commit()` are especially tricky: losing a response does not prove the transaction failed to commit. For order creation or money transfers, use idempotency keys and status-lookup endpoints rather than blindly retrying after HTTP 500.

### 7.2. Structured API Error Responses Separating Internal Details

A clean response contract:

```json
{
  "code": "PERSISTENCE_UNAVAILABLE",
  "message": "Unable to complete the request at this time.",
  "requestId": "4ed37b44-9bc7-4e9e-89ea-3eb8403a7f74"
}
```

`requestId` is an illustrative server-generated trace ID—never an email, card number, or token. HTTP status reflects the category (e.g., `503` for temporarily unavailable backend) without revealing connection URLs, database names, DB users, SQL queries, or stack traces.

A pure Java mapper enforces a clean boundary:

```java
public record PublicError(
        String code, String message, String requestId) {}

public final class PublicErrorMapper {
    private PublicErrorMapper() {}

    public static PublicError map(
            RuntimeException error, String requestId) {
        if (error instanceof CustomerNotFound) {
            return new PublicError(
                    "NOT_FOUND", "Resource not found.", requestId);
        }
        if (error instanceof DataConflict) {
            return new PublicError(
                    "CONFLICT", "Request conflicts with current state.",
                    requestId);
        }
        if (error instanceof PersistenceUnavailable) {
            return new PublicError(
                    "PERSISTENCE_UNAVAILABLE",
                    "Unable to complete the request at this time.", requestId);
        }
        return new PublicError(
                "INTERNAL_ERROR", "A system error occurred.", requestId);
    }
}
```

`CustomerNotFound`, `DataConflict`, and `PersistenceUnavailable` represent **intentionally defined application exceptions**. Controllers or Spring `@RestControllerAdvice` translate `PublicError` to matching HTTP statuses/bodies. Distinguishing `403` vs. `404` follows authorization policy; never reveal resource existence merely to aid debugging.

### 7.3. Preserve Causes Internally Without Blindly Logging Them

An adapter can retain `SQLException` as the `cause` on an internal exception for diagnostics; **that does not permit** printing the whole exception to broad logs or responses. Define logging rules where errors are caught and propagated:

- Log standardized error codes, fixed operation names, `requestId`, and safe stats.
- When stack traces are needed, use an access-restricted diagnostic channel with verified sanitization, or reproduce in a synthetic environment.
- Never splice `exception.getMessage()`, `getNextException()`, raw SQL, parameters, or entity `toString()` into responses.
- Bound lengths and neutralize control characters on any external strings entering logs.

A **helpful** error message can remain safe: "Order not found" or "Request conflicts with version" gives clients enough to act, while JDBC, pool, and schema details belong in restricted internal observability.

## 8. Metrics and Distributed Tracing Are Not User-Identifier Stores

When troubleshooting persistence latency, teams collect HTTP, HikariCP, JDBC, and PostgreSQL metrics. Putting personal data in metric labels creates both security leaks and severe **high-cardinality** resource cost.

### 8.1. Safe Tags vs. Dangerous Tags

| Metric/trace field | Example | Assessment |
| --- | --- | --- |
| `operation=list_customer` | Fixed use-case name | Generally acceptable |
| `outcome=success / timeout / conflict` | Short enum list | Generally acceptable |
| `db.system=postgresql` | Database product type | Often permitted; still internal metadata |
| `db.statement_fingerprint=...` | Parameter-free query template | Useful when generated securely per policy |
| `customer.email=...` | Email from request | Never place in metric tags or default traces |
| `authorization=Bearer ...` | HTTP token | **Never record** |
| `tenant.id=...` | Per-tenant value | Can reveal customer relationships and raise cardinality; evaluate separately |
| `url.full=/reset?token=...` | URL with token query param | Never capture verbatim; strip/redact sensitive query params |
| `db.connection_string=...` | URI with host/user/password | Never send full connection strings to telemetry |

Keep metric labels within **small, bounded sets** such as `operation`, `outcome`, normalized `pool`, and policy-approved `shard_group`. Never attach `userId`, `email`, `orderId`, SQL bind values, or exception messages as labels—they spawn millions of time series and spread into backups/dashboards.

### 8.2. Spans/Traces Should Describe Actions, Not Copy Payloads

A trace for reading an order might look like:

```text
HTTP GET /orders/{id}      142 ms
  order.read                133 ms
    connection.acquire      11 ms
    db.select_orders       101 ms
    dto.mapping             14 ms
response serialization       9 ms
```

Route names are **normalized**; never embed real IDs, emails, or tokens from URLs into `span.name`. Durations and row counts (when appropriate) usually suffice to separate slow queries, pool contention, and heavy mapping.

Some SDKs/instrumentations auto-capture `db.statement`, `url.full`, `http.request.header.*`, or `exception.message`. **Never assume default SDK settings are safe for real data.** Inventory:

- Which attributes are captured automatically, including on error spans;
- Which attributes exporters send before processors scrub them;
- What collectors process before storing in dashboards, archives, or third-party SaaS;
- Whether span events/exceptions attach stack/causes or SQL text;
- Whether sampling changes only frequency rather than captured content.

Sampling **reduces copy count**, not leak severity: even one trace capturing a token is an incident.

### 8.3. Micrometer Example: Measure Only Approved Events

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class PersistenceMetrics {
    private final Counter conflictCount;

    public PersistenceMetrics(MeterRegistry registry) {
        this.conflictCount = Counter.builder("persistence.conflicts")
                .description("Number of expected data conflicts")
                .tag("operation", "create_customer")
                .tag("reason", "unique_conflict")
                .register(registry);
    }

    public void recordConflict() {
        conflictCount.increment();
    }
}
```

The example uses **fixed** operation and reason tags rather than conflicting emails or unapproved constraint names. To investigate a specific event, look up `requestId` in access-controlled logs rather than putting individual customer IDs on metrics.

## 9. Secrets in Configuration, Connection URLs, and Startup Errors

Right from opening a `DataSource`, connection details can leak when apps log configs or exceptions:

```text
UNSAFE EXAMPLES:
  logger.info("jdbc config={}", allProperties);
  logger.error("Cannot connect to {}", jdbcUrlWithCredentials);
  supportTicket.attach(fullStartupLogs);
```

Risks include:

- Passwords inside JDBC URLs, env vars, CLI args, or dumped properties;
- Pools/drivers printing configs under debug mode;
- Container stdout shipped to broadly readable log stores;
- CI/CD recording secrets in build logs or shell history;
- Exceptions revealing hosts, users, certificate paths, keystore paths, or TLS settings;
- APMs capturing `db.connection_string` and exporting it to third parties.

### 9.1. Rules for Managing Connection Secrets

1. **Never hardcode secrets** in source, test snapshots, stack traces, shared URLs, or docs.
2. Supply secrets via platform-appropriate mechanisms: secret manager, workload identity, injected secret files, or secured config channels.
3. Only the `DataSource` initialization component should read secrets; never pass raw connection properties through business layers.
4. Never log `DataSource`/properties objects whose `toString()` could emit secret values.
5. Use least-privilege DB roles, separating app, migration, and admin accounts.
6. Prepare **rotation and revocation**: a password/token leaked in logs must be revocable rather than permanently fixed.
7. Restrict log and alert permissions: a "connection failed" alert can display error code, pool name, failure class, and `requestId` without passwords or full URLs.

If endpoint identification is needed for troubleshooting, log an **approved stable logical identifier** such as `db_target=orders-primary` instead of a URL with host/user/pass. Even internal DB addresses and resource names can be sensitive internal metadata, so restrict read access.

### 9.2. HTTP Query Strings and Headers Are Also Leak Paths

URLs like `/reset-password?token=...` enter browser history, HTTP access logs, reverse proxies, CDNs, APMs, and `Referer` headers. Protocol design should avoid placing auth secrets in query strings unnecessarily; enforce appropriate header, cookie, and logging rules.

Never log `Authorization`, `Cookie`, `Set-Cookie`, OTP codes, login passwords, or raw HTTP request bodies. A reverse proxy can log them **before requests ever reach Java**; fixing only Spring controller loggers is insufficient.

### 9.3. Protect Files and Backup Copies Too

Logs and traces often persist across more locations and longer durations than the database itself. Know:

- Where log indexes and object archives reside, and how encryption/access are controlled;
- Which backups, snapshots, exports, or tickets hold copies;
- Whether retention policies apply across all copies and log processors;
- Who can query indexes, download bulk exports, or edit redaction pipelines.

If sensitive records must be retained for compliance auditing, build a **purpose-built audit store**, never turn up debug logging across the entire service.

## 10. When Stable Correlation Is Needed: Policy-Governed Substitutes

Many persistence investigations need to link related requests without revealing raw emails. The simplest option is usually a system-issued **internal opaque ID** approved for logging. If even that ID cannot appear in telemetry, generate a keyed HMAC tag for an approved linkable identifier.

### 10.1. Java HMAC-SHA256 for Controlled Pseudonymization

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class CorrelationTagger {
    private final SecretKey secretKey;

    // secretKey comes from secret manager/keystore, NEVER hardcoded.
    public CorrelationTagger(SecretKey secretKey) {
        this.secretKey = Objects.requireNonNull(secretKey, "secretKey");
    }

    public String tagTrustedInternalId(String internalId) {
        Objects.requireNonNull(internalId, "internalId");
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secretKey);
            byte[] digest = mac.doFinal(
                    internalId.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException cryptoFailure) {
            // Never log the key, input, or exception details.
            throw new IllegalStateException("Correlation tag unavailable");
        }
    }
}
```

This uses JDK's `javax.crypto.Mac` without external crypto dependencies. A fresh `Mac` is instantiated per call so mutable state is never shared across threads. Keys must have suitable length/purpose, come from secret management, and rotate on schedule.

**Unavoidable limitations:**

- HMAC helps only while `secretKey` remains truly secret; never use a constant in source code.
- If input is an email/phone, specify exact normalization rules; wrong normalization merges distinct valid values. Never silently alter identifier semantics merely for correlation convenience.
- Same input plus same key produces the same output, enabling **long-term tracking**; tags may still constitute protected data under policy.
- Key rotation changes tags for the same ID; plan overlap and correlation windows rather than keeping old keys forever.
- Never use per-user HMAC tags as **metric labels**; cardinality remains high even without raw emails.
- HMAC does not replace encryption when data must be decrypted, does not authorize access, and does not fix leaks at other sources.

For routine diagnostics, a **random request ID** usually suffices. Use HMAC only when business requirements genuinely demand linking events for an entity without logging raw identifiers and with explicit approval.

## 11. Multi-Layered Redaction Design

A sound policy maps cleanly to a layered pipeline:

```mermaid
flowchart TD
    A[Request and business data] --> B[Application: emit only allowlisted log fields]
    B --> C[Logger/Encoder: structured, escaped, length-bounded]
    C --> D[Collector: defensive redaction, metadata filtering]
    D --> E[Storage: RBAC, encryption, retention]
    E --> F[Dashboard/Export: least privilege + access audit]
    A --> G[DB: parameterized SQL + minimal columns]
    G --> H[Controlled DB statement/error logging]
    H --> D
```

**No single layer replaces the rest.** An operator with database log access can see details unseen by application loggers; an HTTP proxy can log headers before controllers execute; a log pipeline can retain raw events in buffers or dead-letter queues even if the main index redacts them.

### 11.1. Log Schema Design Principles

Define fixed schemas rather than arbitrary message strings:

| Field | Example value | Source |
| --- | --- | --- |
| `event` | `customer_lookup_failed` | Code constant |
| `request_id` | Opaque server-generated UUID | Validated middleware |
| `operation` | `read_customer_status` | Approved enum |
| `outcome` | `timeout` / `denied` / `success` | Enum |
| `error_code` | `PERSISTENCE_UNAVAILABLE` | Error mapper |
| `elapsed_ms` | `37` | Monotonic timer |
| `db_role` | `app_readonly` | Approved config label |

Never casually add `sql_params`, `request_body`, `customer_email`, `bearer_token`, or `exception_message` to the schema simply because structured JSON logging supports arbitrary fields.

### 11.2. Log Access Control and Lifecycle

Logs are not public data. Organizations often segment access:

- Developers view **aggregate metrics** and logs with safe fields;
- On-call engineers get scoped detailed logs for incident investigation;
- Security/audit teams have a dedicated store for policy-approved identifier events;
- Third-party tools receive only minimized, approved fields.

Retention should reflect diagnostic value, legal/contractual obligations, and deletion feasibility; copies in backups, snapshots, data lakes, and tickets must be counted. **Short retention does not excuse accidentally logging a critical secret**, though it reduces exposure windows during incidents.

### 11.3. Security-by-Default for Debug Logs

When enabling debug logging:

1. Prefer staging/test environments with synthetic data.
2. Enable only the specific component, for a short window, by authorized personnel.
3. Before enabling, test actual logger output using **fake** values representing emails, tokens, SQL binds, and validation errors.
4. Ensure collectors/dropboxes/tracing do not persist raw payloads outside intended scope.
5. Disable afterward, verify output, and record config changes and access exercised.

An unchecked "debug flag" can turn every persistence query parameter into long-lived log archives. Never let systems auto-enable ORM `TRACE` on request errors.

## 12. Automated Testing: Proving Secrets Do Not Leak on Forgotten Paths

Tests must verify more than "JSON response has no password". Secrets can still enter logs even when responses are clean. Test **success paths, validation errors, database errors, timeouts, conflicts, and unexpected exceptions**.

### 12.1. Testing Log Policy with Synthetic Data

Suppose an app has an auth failure helper:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeAuthEvents {
    private static final Logger LOG =
            LoggerFactory.getLogger(SafeAuthEvents.class);

    private SafeAuthEvents() {}

    public static void invalidToken(String requestId, String suppliedToken) {
        // suppliedToken may be used for validation in the auth layer;
        // NEVER pass it into the log event.
        LOG.warn("authentication_rejected request_id={} reason=invalid_token",
                requestId);
    }
}
```

In tests, use a **synthetic token**, never a real environment token:

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class SafeAuthEventsTest {
    @Test
    void rawTokenMustNotAppearInApplicationLog() {
        Logger logger =
                (Logger) LoggerFactory.getLogger(SafeAuthEvents.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        String canary = "SYNTHETIC_SECRET_NOT_FOR_LOGS_123";

        try {
            SafeAuthEvents.invalidToken("test-request-1", canary);
            String captured = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .collect(Collectors.joining("\n"));
            assertFalse(captured.contains(canary));
            assertTrue(captured.contains("authentication_rejected"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

This uses JUnit 5 + **Logback classic**. It will not run if the app uses another SLF4J backend; adapt to the corresponding test appender. It verifies policy on **one logger/one path** and inspects only formatted messages—it **does not prove** structured arguments, MDC, stack traces, JSON encoders, or collectors are leak-free. For parallel tests, avoid sharing unisolated loggers/appenders.

### 12.2. Only End-to-End Tests Catch Leaks Outside the App

An integration test should seed fake data with recognizable markers, then exercise **all emission paths**:

1. Send a valid request holding a fake protected email/identifier.
2. Send a validation-failing request producing `400`/`422` per API contract.
3. Trigger a unique or foreign-key error using **fake** data.
4. Simulate a database timeout or connection pool acquisition timeout.
5. Enable planned diagnostic modes and execute queries with fake bound parameters.
6. Collect HTTP responses, app logs, proxy/access logs, ORM/JDBC logs, database logs, and trace exporters in the **test environment**.
7. Verify sensitive markers never appear in unauthorized channels while `requestId` and error codes remain helpful.

Illustrative test assertions:

```text
response.body DOES NOT CONTAIN synthetic_password_marker
response.body DOES NOT CONTAIN synthetic_access_token_marker
application_log DOES NOT CONTAIN synthetic_email_marker
jdbc_log DOES NOT CONTAIN synthetic_email_marker
db_statement_log DOES NOT CONTAIN synthetic_email_marker
trace_payload DOES NOT CONTAIN synthetic_access_token_marker
metric_labels CONTAIN ONLY allowed low-cardinality tags
```

These lines express **test criteria**, not runnable code. In test failures, never print real markers if those markers could ever be real secrets. Use strictly synthetic test data so security tests never create an exposure incident themselves.

**Key point:** testing one endpoint does not cover middleware. Check reverse proxies, load balancers, gateways, exception handlers, ORM plugins, collectors, and any debug modes permitted in production. Different databases/drivers also log parameters and errors differently.

### 12.3. Testing SQL Authorization and Masking

Cover at least three groups:

- **Right tenant, right role:** support use cases receive only masked columns, never raw email/phone unless required.
- **Wrong tenant:** same `publicId` or guessed IDs reveal neither raw data nor excessive info about record existence.
- **Restricted DB role:** attempt direct reads on raw tables, views, and JPA/JDBC paths; verify the role sees strictly what the contract grants. If using RLS, test with the exact role, owner, and PostgreSQL version deployed.

A unit test on `maskPhone()` cannot substitute for authorization integration tests: the mapper might work while another endpoint runs `SELECT *` or a serializer dumps the full entity.

### 12.4. Limits of Secret Scanning and Canaries

In CI/CD, run **secret scanning** on source/config, lint logger configs, scan for known sensitive patterns, and check outputs for test canaries. However:

- Regexes miss encoded, split, or novel secrets/PII;
- Scanners produce false positives requiring triage rather than blanket ignores;
- New tokens/identifiers can fall outside existing patterns;
- Never post raw matched secrets into issue trackers or chat just to "report a finding".

Scanning is **defense in depth**, not a substitute for safe log generation at the source.

## 13. When Sensitive Data Already Entered Logs: Incident Response

Suppose a service account's access token was printed in shared logs. Fixing one Java line and redeploying **does not end the incident**: copies may already live in many downstream stores.

### Response Workflow by Impact

1. **Confirm and contain:** identify data types, locations, and exposure window; stop pasting raw tokens into team chats or tickets.
2. **Stop the source:** disable leaky loggers/debug flags, patch code/config, and block collectors from ingesting sensitive fields where possible.
3. **Revoke/rotate secrets:** for leaked passwords, API keys, access/refresh tokens, or certs/private keys, execute revocation/rotation immediately; never just delete log lines and assume secrets remain safe.
4. **Scope all copies:** app logs, container stdout, log agents, central indexes, archives, backups, traces, APMs, alert payloads, and downloaded exports.
5. **Assess access:** audit log read permissions and query/export history for signs of unauthorized access.
6. **Handle stored data:** coordinate with security/legal/ops to redact, delete per policy, or lock down copies while preserving required forensic evidence rather than wiping blindly.
7. **Prevent recurrence:** add canary tests, check ORM/DB log configs, review log sites, and adjust permissions/retention.
8. **Notify if required:** evaluate stakeholder notification obligations under policy, contracts, and applicable rules without guessing legal thresholds from technical examples.

**Fixing future logs does not scrub old copies.** An index might be redacted while raw events persist in object archives, collector buffers, search replicas, backups, or downloaded exports. For authentication secrets, **rotation/revocation is usually the single most effective step** to cut off reuse.

### Differences Between PII Exposure and Credential Exposure

- **Credentials:** prioritize invalidating the leaked value's access and auditing for abnormal activity; credentials can usually be replaced/revoked.
- **PII:** emails, addresses, and personal identifiers cannot simply be "rotated" like tokens; focus on stopping collection, locking down copies, impact assessment, policy-driven remediation, and supporting data subjects as required.
- **Internal info:** hostnames, schemas, SQL, and stack traces assist attackers when chained with other flaws; classify by combined exploitability.

Never downplay severity simply because "these logs are internal": collectors, monitoring vendors, broad employee read permissions, CI tokens, and exports often widen the real audience.

## 14. End-to-End Case Study: Customer Creation Error Leaks Email

A `POST /customers` API accepts new emails. The database has a unique constraint on `(tenant_id, email)`. A user submits an already-registered email and PostgreSQL returns `23505`. Initial implementation:

```java
// WRONG EXAMPLE:
try {
    customerRepository.create(request);
} catch (Exception error) {
    log.error("Create customer failed request={}", request, error);
    return http500(error.getMessage());
}
```

At least four leak paths exist:

1. `request.toString()` can emit email, phone number, and other fields.
2. Logging `error` can print cause/SQL/constraint names or duplicate values.
3. The HTTP response returns the internal error message to the client.
4. If JDBC/ORM bind logging was on, the email was already logged **before** `catch`.

### Redesigning the Boundary

```mermaid
sequenceDiagram
    participant Client
    participant API as Java API
    participant Repo as Repository Adapter
    participant DB as PostgreSQL
    participant Logs as Restricted Diagnostics
    Client->>API: POST /customers
    API->>API: Validate + authorize tenant
    API->>Repo: create(command)
    Repo->>DB: INSERT ... VALUES (?, ?, ...)
    DB-->>Repo: SQLSTATE 23505
    Repo-->>API: DataConflict (stable code)
    API->>Logs: event=create_customer_failed + requestId + code
    API-->>Client: 409 / generic conflict + requestId
```

When mapping errors, return `409 Conflict` only if it is a conflict the client **is allowed to know**. In some signup flows, returning "this email already exists" enables **user enumeration**; the app may instead return a neutral response paired with email verification. That is a security decision at the **application boundary**, not derived mechanically from SQLSTATE.

### Layered Fixes

| Layer | Action |
| --- | --- |
| HTTP | Do not log raw bodies/headers; return only allowed code, message, and request ID |
| Application | Separate DTOs/commands from entities; log only allowlisted fields |
| Repository | `PreparedStatement`, tenant scope, defined SQLSTATE/constraint mapping |
| ORM/JDBC | Keep bind-value loggers off in environments with real data |
| PostgreSQL | Audit statement/error parameter logging and stats read privileges |
| Metrics/tracing | No emails in tags; traces omit raw bodies/exception messages |
| Audit | Record only approved event types and identifiers with separate access/retention |
| Tests | Cover unique violations, validation errors, timeouts, and synthetic canaries |

After fixing, verify users still receive actionable messages, metrics still separate unique conflicts from backend outages, and zero layers leak the email. **Redaction should never blind diagnostics**, instead replacing sensitive details with classified diagnostic signals.

## 15. Practice Questions and Scenarios

**Question 1 — Is `PreparedStatement` enough?** An app uses `PreparedStatement` with `WHERE email = ?` and claims emails can no longer appear in logs. Right or wrong? What else must be checked?

**Question 2 — PostgreSQL errors.** An `SQLException` has SQLSTATE `23505` and a vendor message containing the duplicate email. The controller plans to return `error.getMessage()` so users can fix it. Propose a safe response and warn about user enumeration.

**Question 3 — Debugging a tricky request.** An engineer proposes turning on Hibernate bind-value `TRACE` across production for three days to find a buggy query. Why is that risky? What alternative signals aid diagnostics?

**Question 4 — Does HMAC anonymize?** A team logs `SHA-256(email)` claiming full anonymization. What is the weakness? What does keyed HMAC solve, and what limits remain?

**Question 5 — Tenant and view boundaries.** A reporting role should see only masked emails, yet still holds direct `SELECT` on the `customer` table. Has the SQL view protected the data? What should be tested?

**Question 6 — Logging payloads via `toString()`.** A Java `record CreateOrderRequest(...)` holds shipping address and account number. A developer logs the whole record on validation failures. What is the risk? What should be logged instead?

**Question 7 — Stack traces.** An error handler returns generic JSON to clients while calling `log.error("Database failed", exception)`. Have internal/sensitive details been hidden?

**Question 8 — Tracing attributes.** APM automatically emits `url.full` containing `?token=...` and `db.statement`, while metrics exclude tokens. Is the system safe? Why or why not?

**Question 9 — Metric tags.** Ops adds `userId` as a tag on SQL latency metrics. State two major problems and an alternative.

**Question 10 — Copies already exist.** A real API key appeared in central logs for 24 hours. Code is patched and the main log index redacted. Can the incident close now? What steps remain?

**Question 11 — Regex redaction.** A filter replaces all 16-digit numbers with `[REDACTED]`. Is it sufficient for emails, tokens, phones, addresses, and passwords? Why can it fail in both directions?

**Question 12 — Timeout after commit.** Java calls `connection.commit()` and loses the connection before receiving the reply. Internal logs record `error_code=DB_TIMEOUT` and the API returns a generic error. If the client retries order creation, what mechanism prevents duplicates?

**Question 13 — Audits vs. debug logs.** Why shouldn't debug logs holding full request bodies serve as audit logs? What properties do audits require?

**Question 14 — Preserving diagnostics.** A team turns off all persistence logging to prevent leaks. When pools exhaust and transactions wait on locks, nobody knows why. Which safe fields/metrics allow investigation without raw PII?

**Question 15 — Controller-only tests.** Unit tests assert JSON responses contain no emails, yet production leaks emails into PostgreSQL logs. Why was the test insufficient? Describe a proper integration test.

### Suggested Answers

1. **Wrong.** `PreparedStatement` separates SQL from values to curb SQL injection; JDBC proxies, Hibernate bind loggers, database statement/error logging, tracing, and query consoles can still record parameters. Verify actual configs and outputs at every layer using fake data.
2. Never return raw vendor messages. Map to permitted error codes and neutral messages with `requestId`; disclose "email already exists" only if business/security policy permits, due to account enumeration risk.
3. `TRACE` can emit all bind values into stdout, collectors, backups, and monitoring SaaS. Prefer `queryid`, SQL timing, lock waits, pool histograms, correlation IDs, synthetic datasets, and tightly scoped debugging.
4. Plain `SHA-256` on emails falls to dictionary attacks over guessable email lists. Keyed HMAC resists offline guessing while the key stays secret; however, it still enables stable correlation rather than full anonymization and needs access/retention/rotation rules.
5. **No.** Anyone with privileges on the raw table bypasses the view. Test as the exact DB role, verify `GRANT`/`REVOKE`, check RLS if used, and verify view owner/security semantics.
6. `record.toString()` exposes sensitive components on error paths. Log only event name, operation, outcome, fixed validation codes, duration, and a non-PII request ID.
7. **Not yet.** Raw exceptions/stacks/causes can include SQL, conflicting values, hostnames, or parameters. Enforce exception logging policies, error classification, access-restricted diagnostics, and encoder/collector output tests.
8. **No.** Traces are another data store. URLs with tokens and SQL statements travel to collectors/third parties; drop/redact attributes at the source, normalize routes, and restrict payload/error capture.
9. `userId` can be personal data and causes extreme metric cardinality, inflating time-series storage/memory. Use bounded `operation`/`outcome` tags; inspect specific requests via `requestId` in access-controlled logs.
10. **No.** Revoke/rotate the API key, audit for unauthorized use, hunt copies in archives/backups/exports/traces, tighten access, follow incident data cleanup, evaluate notifications, and add regression tests.
11. **No.** A 16-digit regex misses other sensitive formats or encodings while corrupting legitimate numbers. Use source field allowlists, structured logging, multi-layered redaction, and classification-driven tests.
12. Timeout does not prove rollback. Require an idempotency key or unique business operation ID saved **in the same transaction**, paired with a status-lookup endpoint so retries never repeat side effects.
13. Debug logs typically have broad read permissions, capture unneeded payloads, and lack integrity guarantees or proper retention. Audits need approved schemas, proper attribution, actors, actions, outcomes, reliable timestamps, access control, retention, and tamper evidence where needed.
14. Log operation codes, request IDs, outcomes, SQLSTATE categories, pool acquire/hold durations, transaction ages, lock waits, pending connection counts, latency histograms, and parameter-free query fingerprints. You do not need raw requests or SQL bind values to diagnose pool or lock bottlenecks.
15. Controller tests observe only HTTP responses; PostgreSQL logs are a separate pipeline. Trigger a `23505` error with a synthetic canary email in an integration environment, capture **database error/statement logs** under production-like settings, and assert the canary never appears in unauthorized channels.

## 16. Pre-Deployment Checklist for a Persistence Flow

- [ ] Clearly classify secrets, PII, sensitive business data, internal identifiers, and loggable metadata.
- [ ] Prioritize **omission**: never log raw requests/responses, entities, JDBC URLs, or exception messages.
- [ ] Log only **allowlisted** fields; cap lengths, escape control characters, and never trust `toString()`.
- [ ] Every query binds values; dynamic identifiers come from allowlists, never raw input concatenation.
- [ ] `SELECT` only needed columns; bound result sets, tenant scope, and DB read/write privileges.
- [ ] For SQL masking/views, verify base-table role grants, RLS behavior, and residual exposure through masked output.
- [ ] Keep JDBC/ORM bind-value `TRACE` off in real-data environments unless specifically controlled.
- [ ] Audit PostgreSQL statement/error/parameter logging and query/plan history tools.
- [ ] Error mappers use standardized codes; HTTP responses omit stack traces, raw SQL, constraint details, and connection info.
- [ ] Never print raw exceptions/causes to broad access logs; use restricted, verified channels when stacks are needed.
- [ ] Keep tokens, cookies, passwords, keys, and payment data out of URLs, MDC, metrics, traces, and log payloads.
- [ ] Metrics use low-cardinality tags; tracing captures allowlisted span attributes without sensitive parameters.
- [ ] Correlation IDs are never derived from emails/tokens; use HMAC/tokenization only with explicit purpose, key management, and retention.
- [ ] Govern access to logs, exports, archives, backups, and third-party monitoring platforms.
- [ ] Maintain rotation/revocation and incident response plans if secrets enter logs.
- [ ] Test success paths, validation errors, unique violations, timeouts, mapper failures, and unexpected exceptions.
- [ ] Run **synthetic** canary tests across app, HTTP proxies, JDBC/ORM, PostgreSQL, APM, and collectors.
- [ ] Inspect JSON encoders, MDC, stack traces, and upstream events created prior to collector redaction.
- [ ] Preserve helpful operational signals such as duration, SQLSTATE category, pending pool counts, query fingerprints, and request IDs.
- [ ] Re-verify logging policies whenever upgrading libraries, ORM versions, drivers, APMs, or log collectors.

**Takeaway:** Protecting persistence data does not stop at table permissions or `PreparedStatement`. Sensitive values can copy into Java logs, SQL strings, bind loggers, PostgreSQL diagnostics, HTTP errors, metrics, and distributed traces. Reliable protection comes from **minimizing collection upfront, allowlist-based logging, tight access control, stable error codes, multi-layered redaction, and full-path testing**. Once sensitive data spreads, remediate stored copies and revoke exposed secrets systematically rather than editing a single log statement.
