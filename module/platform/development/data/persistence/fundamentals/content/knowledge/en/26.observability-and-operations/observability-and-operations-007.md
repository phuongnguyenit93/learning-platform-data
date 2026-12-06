# Limiting Sensitive Data in Logs and Metric Labels

## Learning Objectives

After completing this lesson, you will be able to:

- Explain why logs, metrics, traces, and alerts are **data copies requiring protection**, not exemptions from data security policy.
- Classify what may be recorded in Java persistence observability—operation codes, statuses, normalized SQLSTATEs, and durations—versus passwords, tokens, PII, query bind values, and personal identifiers.
- Design **allowlist-based logs**, avoiding `request.toString()`, parameterized SQL values, raw exceptions, or connection configs containing secrets.
- Design **low-cardinality metric labels**, estimate time-series counts, and eliminate dynamic tags like `userId`, `orderId`, emails, and raw URLs.
- Apply Java SLF4J/MDC and Micrometer patterns for repositories, connection pools, and transactions with a zero-sensitive-data policy.
- Spot layers that automatically capture SQL, URLs, headers, and exception messages; verify filtering across the application, instrumentation, collector, and storage layers.
- Build tests and incident runbooks for when sensitive data enters observability systems.

## 1. System Observability Does Not Mean Capturing All Data

A Java service backed by PostgreSQL hits an order-creation failure. To investigate, engineers need to know:

- Which phase failed in `create_order`: borrowing a connection, executing SQL, waiting on a lock, or committing?
- Was the error `unique_conflict`, `deadlock`, `connection_unavailable`, or `timeout`?
- How many requests were affected, when did it occur, and under what load?
- Are records stuck in `PENDING`, are transactions left with unknown outcomes, or is the connection pool full?

They rarely need **customer email addresses, login tokens, bank account numbers, DB passwords, SQL bind parameter values, or full order payloads**. Those values seldom make operational questions easier to answer, yet they introduce serious data-exposure risks.

Consider this logging pattern:

```java
// UNSAFE: inputs and exception details may contain PII and secrets.
log.error("Order failed. request={}", request, exception);
```

A default Java `record` prints all fields in `toString()`, and loggers print stack traces and exception causes that may contain SQL, table names, or offending constraint values. Those logs can flow from container stdout into collectors, search indexes, APMs, dashboards, tickets, alert emails, and backups.

**The right goal:** preserve **diagnostic power with minimal data**. That is where data security meets operations in `DATA_PERSISTENCE_FUNDAMENTALS`: persistence requires tracking queries, indexes, transactions, isolation, connections, performance, and recovery, without turning telemetry into a second customer database.

### 1.1. Three Signal Types Have Different Properties

| Signal | Basic unit | Strengths | Common risks |
| --- | --- | --- | --- |
| **Logs** | Timestamped event with level and fields | Explains a specific event or error | Printing full requests, exceptions, SQL, tokens, PII |
| **Metrics** | Numeric values with names and labels aggregated over time | Tracks rates, latency, saturation, SLOs | Labels holding personal IDs, series explosion, tenant-leaking dashboards |
| **Traces** | Span tree tied to a request/workflow | Finds wait bottlenecks across layers | Span attributes containing raw URLs, SQL text, DB args, exception messages |

Do not conflate these signal types: using `request_id` to look up a failure in logs/traces does **not** mean attaching `request_id` as a metric label. A metric label is part of the **time-series aggregation key**; a value unique to each request creates an unbounded number of series.

### 1.2. The Telemetry Data Path

```mermaid
flowchart LR
    A[Client / API] --> B[Java service]
    B --> C[JDBC / ORM]
    C --> D[(PostgreSQL)]
    B --> L[Application logs]
    C --> X[Driver / ORM diagnostics]
    D --> Y[DB statement / error logs]
    B --> M[Metrics / traces]
    L --> COL[Log / telemetry collector]
    X --> COL
    Y --> COL
    M --> COL
    COL --> STORE[(Index / TSDB / trace store)]
    STORE --> UI[Dashboard / alert / export / backup]
```

Fixing a single `log.info` in Java still leaves data exposed if JDBC proxies, Hibernate bind loggers, PostgreSQL statement logs, or trace exporters emit it. **Verify policy across the entire pipeline**, at every stage that creates a copy.

## 2. Data Classification for Observability

A baseline policy should define **data classes**, **observational purpose**, and **permitted destinations**. Exact legal or contractual rules depend on your organization and cannot be replaced by a generic technical table.

| Data category | Examples | Standard app logs | Metric labels | Trace attributes |
| --- | --- | --- | --- | --- |
| **Credentials / secrets** | Passwords, API keys, Bearer tokens, cookies, private keys, OTPs | **Do not log** | **Do not record** | **Do not record** |
| **Personal data (PII)** | Emails, phone numbers, addresses, birthdates, government IDs | Do not log raw by default | Do not record | Do not record raw by default |
| **Sensitive business data** | Balances, card numbers, contract prices, customer profiles | Do not log payloads | Do not record sensitive values/IDs | Do not record payloads |
| **Query details** | Raw SQL bind parameters, transaction bodies, JDBC URLs with credentials | Do not log verbatim | Do not record | Approved fingerprints/operations only |
| **Internal metadata** | DB hosts, schemas, internal table names, shards, network addresses | Role- and purpose-restricted | Approved low-cardinality labels only | Per internal policy |
| **Fixed operation codes** | `order_read`, `order_create` | Usually allowed | Allowed | Allowed |
| **Normalized error codes** | `DB_UNAVAILABLE`, `UNIQUE_CONFLICT` | Usually allowed | Allowed when bounded | Allowed |
| **Durations, statuses** | `elapsed_ms`, `outcome=timeout`, `rows=50` | As needed | Allowed | Allowed |
| **Correlation IDs** | Server-generated random `request_id` | Allowed in access-controlled logs | **Never one label per request** | Trace ID / approved IDs |

Even a `tenant_id` or `customer_id` can link actions to a specific organization or individual. When specific reconciliation is needed, use a dedicated access-controlled audit store or restricted logs—never assume those IDs are safe on broad dashboards.

### 2.1. Four Decision Rules

1. **Omit fields you do not truly need:** stick to structured event and error codes instead of dumping objects "just in case".
2. **Emit only allowlisted fields:** avoid helpers that accept an arbitrary `Map<String, Object>` from a request and serialize everything into logs.
3. **Use the right store for each job:** aggregate and alert in metrics; investigate events in access-controlled logs/traces; record business audits in a dedicated audit system.
4. **Govern retention, access, and export channels:** data safe inside internal restricted logs may still be forbidden in public dashboards or third-party SaaS tools.

## 3. Structured Logging: Design Fields Before Logging

Instead of free-form interpolation:

```java
// WRONG: raw payloads and SQL parameters embedded in a log message.
log.debug("customer={} sql={} params={}", customer, sql, parameters);
```

define a **log schema with bounded, explicit fields**:

| Field | Example type / value | Rule |
| --- | --- | --- |
| `event` | `persistence_operation_finished` | Fixed event vocabulary |
| `operation` | `read_customer_status` | Enum, never concatenated with user IDs |
| `outcome` | `success` / `conflict` / `timeout` / `failure` | Finite enum |
| `error_code` | `SERIALIZATION_FAILURE` / `DB_UNAVAILABLE` | Normalized code, no raw messages |
| `duration_ms` | `124` | Measured from a monotonic clock |
| `request_id` | Server-generated UUID | Restricted logs only; never a metric label |
| `pool` | `orders_read` | Approved logical name, never a JDBC URL |

### 3.1. Java Example with SLF4J

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import java.util.UUID;

enum PersistenceOperation {
    READ_ORDER, CREATE_ORDER, UPDATE_INVENTORY
}

enum PersistenceOutcome {
    SUCCESS, CONFLICT, TIMEOUT, UNAVAILABLE, FAILURE
}

public final class PersistenceEventLog {
    private static final Logger LOG =
            LoggerFactory.getLogger(PersistenceEventLog.class);

    private PersistenceEventLog() {}

    public static void finished(
            PersistenceOperation operation,
            PersistenceOutcome outcome,
            long elapsedNanos,
            UUID requestId) {
        long elapsedMs = Math.max(0L, elapsedNanos) / 1_000_000L;

        // operation/outcome are enums; requestId is system-generated.
        LOG.info(
                "event=persistence_finished operation={} outcome={} "
                + "duration_ms={} request_id={}",
                operation.name().toLowerCase(java.util.Locale.ROOT),
                outcome.name().toLowerCase(java.util.Locale.ROOT),
                elapsedMs, requestId);
    }
}
```

This API **cannot accept** emails, SQL, tokens, request bodies, or raw exceptions—preventing leaks **by API design**. In real deployments, `requestId` must be generated or validated by trusted middleware; never log an unvalidated client header directly. If organizational rules restrict correlation IDs, omit the field or use an approved opaque identifier.

### 3.2. `{}` Placeholders Do Not Filter Secrets

SLF4J parameterized logging improves formatting, yet:

```java
// WRONG: placeholders do not scrub raw sensitive values.
log.info("Authorization={}", authorizationHeader);
```

still logs the raw header value. Nor does a JSON encoder create a security policy; it only preserves structure and escaping. **Block sensitive values at the log call site**, adding encoder/collector filters as defense in depth.

### 3.3. MDC: Store Only Strictly Permitted Context

`MDC` conveniently attaches `request_id` or `trace_id` to every log in a request:

```java
import java.util.UUID;
import org.slf4j.MDC;

public void handleRequest() {
    String requestId = UUID.randomUUID().toString();
    try (MDC.MDCCloseable scope =
            MDC.putCloseable("request_id", requestId)) {
        processAuthorizedRequest();
    }
}
```

**Never put** `Authorization`, `Cookie`, emails, user objects, bank accounts, or raw payloads into `MDC`. On thread pools, always clear context after each request; in asynchronous or reactive code, use framework-supported context propagation rather than assuming `ThreadLocal` crosses threads automatically.

### 3.4. Error Codes Instead of Raw Exception Messages

`SQLException.getMessage()` may expose constraint names, tables, queries, duplicate values, and hostnames. Map **SQLSTATE**/failure classes to short internal codes:

| PostgreSQL SQLSTATE | Illustrative internal code |
| --- | --- |
| `23505` | `UNIQUE_CONFLICT` |
| `23503` | `REFERENCE_CONFLICT` |
| `40001` | `SERIALIZATION_FAILURE` |
| `40P01` | `DEADLOCK` |
| Class `08xxx` | `CONNECTION_FAILURE` |
| Other | `DB_FAILURE` |

Do not assume `23505` always means "email already exists" across every table: it is a generic unique constraint violation. Public error codes should also avoid confirming whether an identifier exists. When stack traces are required, route them to restricted-access diagnostic channels with tested cause/message sanitization rather than broad collectors or clients.

## 4. SQL, Connections, and Errors: Easy-to-Miss Automatic Log Sources

Java code may follow a strict log schema yet leak data via **debug-enabled libraries** or the database itself. Audit at least:

| Source | What may appear | Mitigation |
| --- | --- | --- |
| **Spring / web access logging** | Request URLs, query strings, headers, bodies | Normalize routes, block sensitive headers, disable body logging by default |
| **Hibernate ORM** | SQL, table/column names, bind parameter values | Never enable bind-value `TRACE` on real data; verify category names per version |
| **JDBC proxy / datasource instrumentation** | Parameterized SQL, durations, exceptions | Emit only approved operation/query fingerprints and durations |
| **Connection pool / startup** | JDBC URLs, usernames, credentials, properties | Never dump properties/`DataSource`; mask secrets from configuration |
| **PostgreSQL statement / error logging** | Statements, bind values, error details | Audit logging settings, retention, access permissions, and actual log output |
| **`pg_stat_activity` / `pg_stat_statements`** | Query text or normalized queries and stats | Prefer `queryid`/metrics; restrict raw SQL extraction |
| **Trace collector / APM agent** | `db.statement`, `url.full`, headers, exception messages | Enforce allowlists and test every auto-instrumentation plugin |

### 4.1. `PreparedStatement` Protects SQL Structure, Not Logs

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public boolean isActiveCustomer(
        Connection connection, UUID tenantId, UUID customerId)
        throws SQLException {
    String sql = """
            SELECT active
            FROM customer
            WHERE tenant_id = ? AND id = ?
            """;
    try (PreparedStatement statement =
            connection.prepareStatement(sql)) {
        statement.setObject(1, tenantId);
        statement.setObject(2, customerId);
        try (ResultSet result = statement.executeQuery()) {
            return result.next() && result.getBoolean("active");
        }
    }
}
```

This code binds parameters, prevents SQL injection, and selects only the needed column. Still, if Hibernate, a JDBC proxy, or PostgreSQL logs bind parameters, `tenantId` and `customerId` can appear in telemetry. **Never infer "log-safe" solely from `?` placeholders in SQL.**

Also remember dynamic table/column names **cannot be bound as parameters**; map sort/filter inputs through an allowlist of permitted identifiers. Never log an SQL string concatenated from user input for debugging.

### 4.2. Audit PostgreSQL Settings for Your Exact Version

Database logging is controlled by settings such as `log_statement`, `log_min_duration_statement`, `log_min_error_statement`, and parameter-logging options. Parameters like `log_parameter_max_length` or `log_parameter_max_length_on_error` exist in supported versions; verify their **exact semantics and behavior on your running PostgreSQL version**. Disabling parameters in one log setting does not guarantee they won't appear in another channel or error detail.

Inspecting blocked transactions without pulling the `query` column:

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

Even these columns remain **internal metadata** requiring restricted access. With `pg_stat_statements` enabled, aggregate by `queryid` and timing/calls rather than exporting raw `query` text into general dashboards. View names, columns, privileges, and features differ across PostgreSQL versions; never enable extensions or verbose loggers on production just for exercises.

### 4.3. Never Log `DataSource` Secrets

Avoid expressions like:

```java
// All three patterns can leak secrets or internal metadata.
log.info("datasource={}", dataSource);
log.debug("database properties={}", configurationProperties);
log.error("Cannot connect to jdbcUrl={}", jdbcUrlWithCredentials);
```

Log an **approved target identifier** instead, such as `db_target=orders_primary`, normalized error category, and timestamp. Supply secrets via a secret manager or secure config mechanism supporting rotation and revocation—never hardcode passwords in source files or tickets.

### 4.4. API Error Contracts and Operational Logs Are Separate

On a database failure, clients might receive:

```json
{
  "code": "PERSISTENCE_UNAVAILABLE",
  "message": "Unable to complete the request right now.",
  "requestId": "f0c59521-8987-419f-826a-6be5acacdd84"
}
```

Never return `SQLException.getMessage()`, stack traces, SQL, database names, hostnames, or raw constraint values. Internal logs record `requestId`, operation type, duration, and classified `error_code`. When a write times out right at `COMMIT`, the outcome may be **unknown**; use idempotency keys and status reconciliation rather than blindly retrying writes just because no response arrived.

## 5. Metric Labels: Value Count Is a Resource and Security Constraint

In time-series monitoring, **each distinct combination of metric name and label values** generally creates its own time series. A seemingly harmless metric:

```text
persistence_query_duration_seconds{
  user_id="u-123",
  order_id="ord-999",
  sql="SELECT ... WHERE email='...'"} ...
```

both exposes data and triggers explosive daily series creation. Failures do not just hit Java heap; Prometheus, remote-write pipelines, and metric backends must index, sample, and store all label combinations.

### 5.1. Cardinality Multiplies via Cartesian Product

Suppose a duration histogram carries these labels:

| Label | Expected distinct values |
| --- | ---: |
| `operation` | 8 |
| `outcome` | 5 |
| `shard_group` | 4 |
| `environment` | 2 |

The theoretical ceiling is `8 × 5 × 4 × 2 = 320` **label combinations** for one metric name (if all combinations occur). Adding `user_id` with 100,000 values jumps the ceiling to **32,000,000 combinations**. Classic histograms also multiply series across buckets (`le`), `_sum`, and `_count`, yielding far more series depending on exporter and backend.

**Not every combination occurs in practice**, so treat this as a **design budget**, not the exact observed series count. Monitor real cardinality in the backend and metric registry, especially across deployments, new labels, and traffic shifts.

### 5.2. Which Labels Are Safe?

| Label | Recommended? | Safer alternative |
| --- | --- | --- |
| `operation=read_order` | Yes | Fixed enum |
| `outcome=success / timeout` | Yes | Standardized status set |
| `db_pool=orders_read` | Conditionally | Bounded configured pool name |
| `sqlstate_class=23` | Conditionally | Finite error grouping; no raw messages |
| `shard=shard-001...` | Depends on scale and access | Shard groups or bounded labels budgeted upfront |
| `tenant_id` | Usually no | Aggregate by tenant tier/type or approved cohort |
| `user_id`, `order_id`, `request_id` | No | Look up in access-controlled logs/traces via request ID; omit from metrics |
| `email`, `phone`, `token` | **Never** | Exclude from all telemetry |
| `url=/orders/1234` | No | Framework route template `/orders/{id}` |
| `sql=SELECT ... params` | No | Operation enum or approved query fingerprint |
| `exception.message` | No | Finite exception category / error code |

Even a low-cardinality label like `tenant_tier=enterprise` can be sensitive if dashboards are shared broadly. **Low cardinality alone does not make data publishable**; evaluate both **sensitivity** and **value count**.

### 5.3. Setting a Concrete Cardinality Budget

Metric design steps:

1. Define the operational question, e.g., "What is the p95 latency of order creation per environment?"
2. Pick the minimal labels required for that grouping.
3. Calculate combinations today and 12 months ahead, including histogram buckets and instance/pool counts.
4. Configure **alerts** for sudden new-series spikes or label counts exceeding budgets.
5. Review every new label in PRs and inspect runtime library auto-instrumentation.
6. When debugging one specific request, **pivot to access-controlled logs/traces using an ID**, rather than adding per-request labels to metrics.

Never hash `userId` (`hash(userId)`) as a metric label to "anonymize" it: every user still produces a distinct series, cardinality remains unbounded, and static hashes still allow behavioral correlation.

## 6. Java Micrometer: Enforce Enums and Label Bounds at Creation

Micrometer builds `Counter`, `Timer`, and histograms with tags. Good API design prevents business code from easily passing arbitrary user values as tags:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

enum DbOperation {
    READ_ORDER, CREATE_ORDER, RESERVE_INVENTORY
}

enum DbOutcome {
    SUCCESS, CONFLICT, TIMEOUT, FAILURE
}

public final class PersistenceMetrics {
    private final MeterRegistry registry;

    public PersistenceMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public void record(
            DbOperation operation,
            DbOutcome outcome,
            long elapsedNanos) {
        if (elapsedNanos < 0) {
            throw new IllegalArgumentException("Invalid duration");
        }

        // Names and labels are fixed or derived from finite enums.
        Timer.builder("persistence.operation.duration")
                .description("Time spent in a persistence use case")
                .tag("operation",
                        operation.name().toLowerCase(Locale.ROOT))
                .tag("outcome",
                        outcome.name().toLowerCase(Locale.ROOT))
                .publishPercentileHistogram()
                .maximumExpectedValue(Duration.ofSeconds(30))
                .register(registry)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

**Why this works:** the API accepts only `DbOperation` and `DbOutcome`, with no parameters for `email`, `userId`, or `sqlParams`. The two enums allow at most `3 × 4 = 12` tag combinations (before global/resource labels and histogram buckets). Tune `maximumExpectedValue` and histogram settings to your workload; these values are illustrative and do not fit every SLO automatically.

### 6.1. Never Build Dynamic Tags from User Input

Dangerous patterns:

```java
// WRONG: each ID creates a time series and leaks data.
Timer.builder("persistence.operation.duration")
        .tag("customerId", customerId.toString())
        .register(registry);

// WRONG: exception messages may contain URLs, SQL, tokens, or values.
registry.counter(
        "persistence.errors", "reason", error.getMessage());
```

Use finite error codes instead: `reason=connection_failure`, `reason=deadlock`, `reason=constraint_conflict`, `reason=other`. If error categories proliferate by table name, schema, user code, or SQL literal, they still blow budgets and leak data.

### 6.2. Meter Filters Are Only a Fallback

Micrometer `MeterFilter` can enforce rules on meter names, tags, or total registrations, such as `maximumAllowableTags(...)` or denying unapproved meters. However:

- If a sensitive string is constructed and passed to instrumentation **before the filter runs**, it may still appear in debuggers or other hooks.
- Tag limits cause new series to be **dropped**, blinding monitoring right when thresholds are hit.
- Cardinality spans beyond a single `MeterRegistry` once instance, pod, node, and exporter labels multiply series.
- Never use filters as an excuse to skip reviewing tags in code and auto-instrumentation.

If meters get dropped due to limits, fire an alert and fix the offending tag source rather than assuming monitoring remains complete.

### 6.3. Measuring Pools and Transactions Without PII

Useful Java/persistence metrics:

- Connection pool: active, idle, pending, acquisition duration, usage duration, timeouts.
- SQL/use-case duration histograms grouped by normalized `operation`.
- Error counters by bounded `outcome` or `sqlstate_class`.
- Transaction duration, commit/rollback counts, lock waits, and retry counts.
- PostgreSQL: throughput, WAL, CPU/I/O, deadlocks, replica lag, and backlogs.
- Outbox/inbox: pending events, queue age, retries, and deduplicated events.

These signals detect exhausted pools, slow queries, lock contention, and connectivity failures **without ever** embedding raw SQL parameters or customer identifiers in metric labels. Deep-dive a single request via request/trace IDs in access-controlled stores.

## 7. URLs, Headers, Trace Attributes, and Exemplars

### 7.1. Normalize URL Paths

An HTTP endpoint `GET /orders/{id}` receives calls like:

```text
/orders/7ee0cd4c-fbf4-413e-87cc-3eeefb8538a7
/orders/4e178956-782d-4a3e-ab22-6e4f4c57eed2
```

Putting the **raw** path in a `uri` metric label explodes series counts and leaks order IDs. Use framework-resolved route **templates** (`/orders/{id}`). For unmatched routes or arbitrary paths, emit bounded fallback labels like `UNKNOWN`/`NOT_FOUND` rather than raw paths.

Especially avoid putting **query strings** into labels, logs, or span names if they carry tokens, emails, or sensitive params. A URL like `/reset-password?token=...` can hit reverse proxies, access logs, browser histories, and edge traces before reaching Spring controllers. Cleaning only one Java metric never makes the whole stack clean.

### 7.2. Sensitive HTTP Headers

Headers to block or restrict per policy:

- `Authorization`, `Proxy-Authorization`
- `Cookie`, `Set-Cookie`
- Custom headers carrying API keys, OTPs, or session tokens
- Headers carrying PII or personal payloads
- `Referer` headers whose URLs contain tokens or sensitive query strings

Even when `DEBUG` logs help troubleshooting, **never log all headers by default**. For routing diagnostics, log HTTP method, route template, status, normalized user-agent family, or a server-generated request ID—never credentials.

### 7.3. Traces: Follow Requests Without Copying Payloads

Traces clarify timing chains:

```text
HTTP POST /orders            220 ms
  order.create               204 ms
    connection.acquire        45 ms
    db.insert_order          115 ms
    transaction.commit        29 ms
```

Span names and attributes should use **fixed operation names**. Attributes such as `db.statement`, `db.query.text`, `url.full`, `http.request.header.*`, or `exception.message` (exact names vary by instrumentation version) can leak sensitive data if captured unrestrictedly. Never assume example attribute names match your stack—inspect **actual exported telemetry payloads**.

Keep `db.system=postgresql`, operation name, duration, status, and bounded error codes; when query identification is required, use an **approved fingerprint or query ID**. Even query fingerprints can reveal schema structure or business workload, so govern trace access internally.

### 7.4. Baggage and Exemplars Are Not Budget Loopholes

In distributed tracing, **baggage** propagates across service boundaries and sometimes network headers. Never place tokens, emails, account numbers, or sensitive data into baggage, as it spreads across services beyond the original trust zone.

An **exemplar** links a metric observation to a `trace_id` so operators can jump from a histogram spike to a concrete trace. This cleanly **keeps metric labels low-cardinality** while preserving deep drill-down. However, linked traces still require separate access controls and must remain payload-free; exemplars do not bypass authorization or security.

### 7.5. Sampling Reduces Volume, Not Risk

Even with 1% trace sampling, a kept trace can still capture a real bearer token or customer email. Sampling cannot replace redaction or data minimization. For rare incidents, sampling can also **miss the event entirely**—pair broad-coverage aggregate metrics with well-defined event logs rather than turning on "capture all payloads" to compensate.

## 8. Designing a Safe Telemetry Pipeline

Multiple layers participate in control:

```mermaid
flowchart TD
    A[Java application: allowlisted events / metric tags] --> B[SDK / Encoder: escaping, bounded fields]
    B --> C[Collector: fallback filtering / redaction]
    C --> D[Metrics / logs / traces backends]
    D --> E[Dashboards / Alerts / Exports]
    E --> F[Tickets, ChatOps, Archives, Backups]
    G[JDBC / PostgreSQL logs] --> C
```

**Priority principle:** prevent emitting raw secrets at the application/driver **first**, using encoders and collectors as secondary validation **afterward**. Once data reaches a debug log or ingestion endpoint before the collector, downstream redaction cannot erase earlier copies.

### 8.1. Inventory Where Data Originates

For each Java service, maintain an inventory:

| Component | Audit questions |
| --- | --- |
| Application logger | Do message templates or arguments receive raw DTOs, requests, SQL, or exceptions? |
| ORM / JDBC | Are bind-value logging, result-value logging, or proxy debug logs enabled? |
| HTTP server / gateway | Do access logs capture raw paths, query strings, headers, or bodies? |
| PostgreSQL | Do statement/error logs write parameters or literals to disk? |
| Agent / SDK | Which span attributes does auto-instrumentation capture? |
| Collector | Do retry queues, dead-letter stores, raw buffers, or debug logs store events pre-redaction? |
| Backend | Who can query logs, view traces, read metric labels, and run bulk exports? |
| Notifications | Do alerts paste raw logs, SQL, URLs, or payloads into chat or email? |
| Archives / backups | Where are copies stored, for how long, and how are they purged? |

A commonly missed leak: **failures inside the collector/exporter itself**. When ingestion fails, exporters sometimes log the entire failed telemetry batch for debugging, creating a sensitive copy on a side channel. Test failure paths, not just happy-path delivery.

### 8.2. Defending Against Log Injection and Control Characters

Client-controlled inputs can include newlines, control characters, fake log levels/timestamps, or malformed JSON. Whenever logging an approved external string is unavoidable, **escape**, truncate, and normalize it; structured JSON encoders properly separate fields from messages. Still, keeping raw user input out of logs remains the strongest defense.

Never rely on a single regex to scrub all secrets. Regexes miss URL-encoded strings, nested JSON, base64 blobs, or new token formats, while accidentally corrupting valid data. Collector filtering is **defense in depth**, not license to log entire requests assuming redaction will catch everything.

### 8.3. Access Scope, Permissions, and Retention

Separate access by role and need:

- **Aggregate dashboards:** developers/on-call inspect SLOs, error rates, and pool saturation without needing PII.
- **Detailed logs:** only authorized teams inspect correlation IDs and operational events, with access auditing.
- **Business audits:** dedicated system with appropriate schemas, controls, and retention—never repurpose debug logs as a ledger.
- **Traces and exports:** restrict wide access to spans containing internal metadata; govern third-party integrations and bulk exports.

A multi-hour chart grouped by `tenant_tier` may be safe aggregate data, whereas per-`tenant_id` charts can expose customer activity. **Access control remains necessary** even when metric labels have low cardinality.

### 8.4. Storage and Retention Span Multiple Locations

Do not check retention only on the primary search index. Account for:

- Agent and collector buffers.
- Message queues, retry queues, and dead-letter stores.
- Backend raw object stores and cold archives.
- Snapshots, backups, data lakes, notebooks, and CSV/JSON exports.
- Alert payloads stored in chat, email, and ticketing systems.
- Local downloads on authorized operators' machines.

Retention policies must define how data expires across every copy. When a credential leaks, **deleting logs does not replace revoking/rotating it**; the secret may already have been read or copied before deletion.

## 9. Designing Alerts and SLOs Without User IDs

An effective persistence dashboard answers:

- Are `read_order` and `create_order` p95/p99 latencies rising?
- Is `connection.acquire` slow due to rising Hikari pending, or is server-side SQL execution slow?
- Are errors `timeout`, `deadlock`, `serialization_failure`, or `unavailable`?
- Are WAL/commits, lock waits, replica lag, and outbox backlogs climbing?
- Following an incident, are overdue `PENDING` workflows draining down?

All of these rely on **aggregated operations and outcomes**, requiring neither `orderId` nor `customerEmail` in metric dimensions.

### 9.1. Example Safe Metric Set

| Illustrative metric name | Type | Recommended labels | Notes |
| --- | --- | --- | --- |
| `persistence.operation.duration` | Timer / histogram | `operation`, `outcome` | Fixed enums, buckets aligned to SLO |
| `persistence.errors` | Counter | `operation`, `error_class` | No raw exception messages |
| `db.connection.acquire` | Timer | Approved `pool` | No JDBC URL or DB username |
| `db.transactions` | Counter | `operation`, `result` | Separate commit/rollback from business outcome |
| `outbox.pending` | Gauge | `service`, `event_family` | No event IDs |
| `recovery.reconciliation.mismatch` | Gauge / counter | `check_type` | No record IDs or personal amounts |

Metric names in this table are **design examples only**. Micrometer, HikariCP, and exporters apply differing naming and unit conventions; verify actual exported series and never create conflicting custom names.

### 9.2. PromQL Examples Without Personal Identifiers

If Prometheus receives a **classic histogram** with `operation`, `outcome`, and `persistence_operation_duration_seconds_bucket`, compute p95 via:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(persistence_operation_duration_seconds_bucket[5m])
  )
)
```

This example is conditional: actual names, buckets, units, and labels depend on Micrometer/Prometheus configuration, and native histograms use different queries. Never assume registering a `Timer` emits histogram buckets unless configured.

To monitor error ratio, use **error and total counters** with bounded labels ensuring all outcomes are counted:

```promql
sum(rate(persistence_operation_count{outcome="failure"}[5m]))
/
clamp_min(sum(rate(persistence_operation_count[5m])), 1)
```

This assumes a dedicated `persistence_operation_count` counter capturing all defined outcomes in the denominator. If your registry exports only a `Timer` producing a `_count` series under another name, adjust the query to match real exported metrics rather than pasting placeholder names blindly.

### 9.3. When Metrics Cannot Debug a Single Request

That is expected by design. When p99 spikes:

1. Dashboards isolate `operation=read_order` and `outcome=timeout` in the affected window.
2. From a metric exemplar or restricted log search, pick a representative `request_id` or trace ID.
3. Inspect `connection.acquire`, `db.select_order`, lock waits, or retries in the trace.
4. Correlate with `pg_stat_activity` and `pg_stat_statements` by `queryid` and timestamp.
5. If customer record inspection is genuinely needed, follow an authorized, audited access workflow rather than stuffing PII into every log or metric.

This keeps **metrics low-cardinality and fast to aggregate**, while supporting deep single-request triage inside controlled channels.

## 10. Testing Against Leaks and Cardinality Growth

Tests must prove two properties:

1. Sensitive data **never appears** in prohibited observability channels.
2. Varying inputs **never create unbounded metric series** from dynamic tags.

Reading logging code without inspecting **actual output** from encoders, exporters, and collectors is insufficient. JDBC/ORM error paths often behave very differently from happy paths.

### 10.1. Use Synthetic Canaries, Never Real Secrets

Define unmistakable mock values:

```text
email = canary_user_123@example.invalid
token = SYNTHETIC_TOKEN_DO_NOT_LOG_67890
tenant = synthetic-tenant-A
order = synthetic-order-991
```

In tests, exercise:

- Successful HTTP requests with mock customer payloads.
- Requests failing validation.
- `INSERT` triggering a unique violation on mock data.
- JDBC connection timeouts and lost responses during test transactions.
- Queries with mock bind parameters under expected logger levels.
- Auto-instrumentation generating spans/metrics on failed requests.

Capture outputs from **every layer**: app logs, web/proxy logs, ORM/JDBC logs, PostgreSQL statement/error logs, span payloads, collector debug/retry queues, and metric labels. Assert the canary **never appears in prohibited channels**. Where authorized audits intentionally store identifiers, verify proper purpose and access controls rather than allowing unrestricted logging.

### 10.2. Java Test: Log Allowlist

JUnit 5 + Logback example inspecting logger events using a synthetic token:

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import java.util.UUID;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class PersistenceEventLogTest {
    @Test
    void logsOnlyApprovedFields() {
        Logger logger =
                (Logger) LoggerFactory.getLogger(PersistenceEventLog.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        try {
            PersistenceEventLog.finished(
                    PersistenceOperation.CREATE_ORDER,
                    PersistenceOutcome.CONFLICT,
                    5_000_000L,
                    UUID.fromString(
                            "11111111-2222-3333-4444-555555555555"));

            String output = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .collect(Collectors.joining("\n"));

            assertTrue(output.contains("operation=create_order"));
            assertTrue(output.contains("outcome=conflict"));
            assertFalse(output.contains("SYNTHETIC_TOKEN"));
            assertFalse(output.contains("password="));
            assertFalse(output.contains("sql_params="));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

**Limitation:** this tests only formatted messages of one logger on one path; it does not verify JSON encoders, MDC, exception stacks, collectors, or ORM loggers. Asserting `assertFalse` on a token never passed into the method is merely a tiny regression check, **not** end-to-end proof. Integration tests must pass real canary inputs through controllers and repositories and inspect outputs across the whole pipeline.

If using an SLF4J backend other than Logback, adapt the appender test accordingly. In parallel test suites, attaching `ListAppender` to a shared logger can capture cross-thread noise; isolate loggers, requests, and runtimes.

### 10.3. Micrometer Test: Tag Combinations Do Not Scale with Customers

Using `PersistenceMetrics` above with an in-memory registry to verify tags:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class PersistenceMetricsTest {
    @Test
    void onlyBoundedOperationOutcomeLabelsAreCreated() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            PersistenceMetrics metrics = new PersistenceMetrics(registry);
            for (int i = 0; i < 1000; i++) {
                metrics.record(
                        DbOperation.READ_ORDER,
                        DbOutcome.SUCCESS,
                        1_000_000L + i);
            }

            List<Meter> meters = registry.getMeters().stream()
                    .filter(m -> m.getId().getName().equals(
                            "persistence.operation.duration"))
                    .toList();
            assertEquals(1, meters.size());

            Meter.Id id = meters.get(0).getId();
            assertEquals("read_order", id.getTag("operation"));
            assertEquals("success", id.getTag("outcome"));
            assertNull(id.getTag("userId"));
            assertNull(id.getTag("orderId"));
        }
    }
}
```

This uses Java supporting `Stream.toList()` and matching Micrometer APIs. `SimpleMeterRegistry` inspects meter IDs in unit tests, yet **does not simulate Prometheus/remote-write histogram overhead** or exporter-injected labels. Real verification should inspect HTTP scrape payloads or exporter output with multiple instances/pods, including buckets/`le` and resource labels.

### 10.4. Testing Sensitive Leaks on SQL Errors

Trigger a unique constraint conflict with a mock email on test PostgreSQL and verify:

1. HTTP response omits the mock email, table name, constraint details, and stack trace.
2. Application log contains only `operation`, `outcome`, `error_code`, and permitted request ID.
3. Hibernate/JDBC logging emits no bind values.
4. PostgreSQL error/statement logs under production-equivalent settings emit nothing beyond policy.
5. Traces and metrics omit the email from attributes and tags.
6. Collectors do not dump raw events when exporters fail.

If the test finds the mock email inside a **database error log** in an authorized diagnostic environment, check actual policy: is PII strictly banned everywhere, or are restricted-access channels allowed partial details? Never strip vital audit details from an authorized audit log merely to make every `contains(email)` assertion pass; align tests with explicit classification and purpose rules.

### 10.5. Controlling Library and Agent Upgrades

Upgrading Spring Boot, Hibernate, JDBC drivers, Micrometer, OpenTelemetry agents, or collectors can:

- Rename metrics or add new default labels/attributes.
- Start capturing SQL statements or headers in debug paths.
- Change exception stack formatting.
- Emit raw data on a new error code path.
- Break existing dashboards or alerts.

Include **telemetry schema, cardinality, and canary checks** in CI/CD and pre-production when upgrading libraries, not just functional API tests. When metric names change, update dashboards and alerts before rollout so visibility never vanishes mid-incident.

## 11. Real-World Scenario: Metric Label Containing `customer_id`

A Java app reports persistence failures using:

```java
// ANTI-PATTERN: one time series per failing customer.
registry.counter(
        "persistence.failure",
        "operation", "update_customer",
        "customer_id", customerId.toString(),
        "error", error.getMessage())
        .increment();
```

During a traffic surge:

- Distinct customers generate hundreds of thousands of `customer_id` values.
- `error.getMessage()` varies by SQL, user input, connection, and constraint, leaking PII.
- The TSDB retains huge numbers of sparse series, spiking memory, index, and ingestion cost.
- Shared dashboards allow viewers to see which customers are failing.
- High cardinality slows SLO queries or triggers ingestion rejections, causing **monitoring blindness** right when triage is urgent.

### 11.1. Redesigned Version

```java
// RIGHT DIRECTION: keep only finite operational enums.
registry.counter(
        "persistence.failure",
        "operation", "update_customer",
        "error_class", "conflict")
        .increment();

// Trace specific requests in access-controlled logs.
log.warn("event=customer_update_failed request_id={} "
        + "operation=update_customer error_code=CONFLICT", requestId);
```

When support needs to see which customer was affected, use **authorized business/audit lookup workflows** keyed by request ID instead of indexing every customer in metric labels. Backend resource pressure recovers only after reducing cardinality **and** waiting for old series to expire or be cleaned up per retention; fixing code does not delete historical series instantly.

### 11.2. Before vs. After Comparison

| Criterion | Before | After |
| --- | --- | --- |
| Debugging a single request | Look up `customer_id` in metrics | Look up `request_id`/`trace_id` in restricted logs, linked to business records when authorized |
| Aggregating error rate | Fragmented across thousands of series | Cleanly grouped by `operation` and `error_class` |
| PII risk | High due to customer IDs and raw messages | Reduced via data minimization |
| Telemetry cost | Scales unboundedly with customers | Bounded by enum definitions |
| Correctness proof | Still needed checking real errors | Still requires logic, timeout, and failed-transaction tests |

**Never conclude "low-cardinality labels are automatically harmless".** Even a fixed label like `environment=production` is internal metadata; enforce access controls and retention consistently across all telemetry.

## 12. Incident Response When Sensitive Data Has Already Been Logged

Suppose an access token appears in application logs and flows into the APM. Remediation must address **both the emitting source and all existing copies**:

1. **Triage and contain:** identify data type, severity, affected channels, and time window; never paste the raw token into chat or incident tickets.
2. **Stop further emission:** fix code or disable the offending logger/agent setting, blocking unauthorized exports.
3. **Revoke/rotate secrets:** exposed tokens, keys, and passwords must be revoked/rotated per policy—deleting logs alone is never enough.
4. **Audit access:** determine who could query indexes/traces/exports and check for unauthorized viewing or exfiltration.
5. **Map all copies:** stdout, collector buffers, TSDBs, log archives, trace backends, alerts, tickets, backups, and exports.
6. **Remediate stored copies:** coordinate security, operations, and legal teams to preserve required forensic evidence and execute approved deletion, redaction, or retention shortening.
7. **Verify non-recurrence:** add canary regression tests, audit loggers/drivers/agents, and inspect live output after rollout.
8. **Notify and review:** evaluate regulatory or contractual notification duties and update runbooks and owners.

Personal data cannot simply be "rotated" like a password; evaluate user rights, retention limits, and long-term impact. Even hashed or HMAC'd IDs/pseudonyms can link activity over time and remain protected data.

### 12.1. Preserving Visibility While Tightening Telemetry

If tightening logs after an incident threatens to blind debugging:

- Keep counters/histograms by `operation` and `outcome`.
- Keep normalized `SQLSTATE` error classes without raw messages.
- Keep `request_id`/trace IDs in authorized channels.
- Track pool pending, acquire duration, transaction age, lock waits, and WAL/replica lag.
- Enable extra targeted diagnostics only temporarily, under approval, using synthetic test inputs whenever possible.

Telemetry safety does not mean **turning off all signals**. The goal is removing unnecessary sensitive data so remaining signals still drive accurate incident decisions.

## 13. Case Studies and Self-Check Questions

**Question 1 — Logging a DTO.** An endpoint receives `CreateCustomerRequest(email, phone, password)` as a Java `record`. On validation error, the controller calls `log.info("invalid {}", request)`. What data leaks, and what event log should replace it?

**Question 2 — Parameterized SQL.** A developer claims that using `PreparedStatement` eliminates any need to check Hibernate bind logging settings. Is that right? Why or why not?

**Question 3 — Cardinality.** A metric has 12 operations, 6 outcomes, and 3 regions. Compute the maximum label combinations assuming all appear. If you add 20,000 `user_id` values, what is the new ceiling? What happens with a 15-bucket histogram?

**Question 4 — Route Names.** An API defines `/orders/{id}` but emits raw paths like `/orders/12345` as a metric label. Describe the issue and fix.

**Question 5 — Error Messages as Tags.** A counter uses `tag("exception", error.getMessage())`. Besides long tag values, what risks does this create?

**Question 6 — Hibernate Debug.** An on-call team turns on full ORM/JDBC `TRACE` logging in production for 24 hours to hunt slow queries. Propose narrower alternatives and safe observational metrics/queries.

**Question 7 — `request_id`.** Why is a random request ID fine in access-controlled logs, yet a bad choice as a label on every histogram?

**Question 8 — HMAC Instead of Email.** Engineers compute `HMAC(email)` and attach it as a metric label to "anonymize and track per-user metrics". Does this solve cardinality and privacy risks?

**Question 9 — Collector Redaction.** The collector strips tokens before writing to the backend, yet a proxy already logged raw `Authorization` headers and the exporter dumps full payloads on error. Is the pipeline safe?

**Question 10 — SQLSTATE `23505`.** A user-creation transaction returns `23505`, and the controller logs raw `SQLException.getMessage()` while returning "Email already exists". What two risks must be addressed?

**Question 11 — Trace Baggage.** To correlate saga steps, a developer puts `customerEmail` and `apiKey` in baggage across services. What is wrong, and what should replace it?

**Question 12 — Rejected Metrics.** After setting `maximumAllowableTags`, the registry drops series and dashboards lose data. Is the system safely protected now? What must you do?

**Question 13 — Secret Leak in Logs.** An API token appeared in the trace store 12 hours ago. The code is patched and dashboards no longer show the token. What response steps remain mandatory?

**Question 14 — Multi-Tenant Dashboard.** A chart has a `tenant_id` label for enterprise customers. Cardinality is low, yet the dashboard is shared company-wide. What risk remains?

**Question 15 — Missing Test Layer.** Unit tests confirm service logs exclude mock emails. In live environments, PostgreSQL still logs query parameters of failed statements into statement logs. How should tests improve?

**Question 16 — Debugging Pool Exhaustion.** HikariCP `pending` spikes, while security policy bans logging raw SQL bind values. Which signals still suffice to pinpoint root cause?

### Answer Hints

1. `record.toString()` prints email, phone, and password. Emit `event=customer_validation_failed`, `operation=create_customer`, `error_code=VALIDATION_FAILED`, duration, and a validated `request_id`—never raw DTOs or validation values.
2. **Incorrect.** Bind parameters protect SQL structure against injection, yet ORM/driver/DB loggers can still emit **values**. Audit configs, privileges, and actual outputs.
3. `12 × 6 × 3 = 216` combinations; adding `20,000 user_id`s raises the ceiling to `4,320,000`. With a 15-bucket classic histogram, each combination spawns bucket series plus `_count`/`_sum` depending on exporter—multiplying series drastically. This is a design ceiling; actual counts depend on observed combinations.
4. Each ID spawns a new label value, exposing order IDs and exploding cardinality. Use router-normalized `/orders/{id}` and a bounded fallback for unmatched routes.
5. Messages can leak SQL literals, PII, or hostnames, vary per request, explode series, and prevent clean aggregation. Map to approved enums/codes.
6. Never enable broad bind `TRACE` on live data; use SQL timings, Hikari acquire/usage, `pg_stat_activity` without raw queries, `pg_stat_statements` by `queryid`, `EXPLAIN` on test data, payload-free trace spans, and approved short-lived diagnostics.
7. Request IDs have high uniqueness to trace single events in **restricted logs**, whereas metrics aggregate across groups. Putting per-request IDs on metrics breaks aggregation and explodes cost.
8. **No.** HMAC hides raw input only if the key remains secret, yet still allows tracking individuals across time and still gives every person a separate label—doing nothing for cardinality and keeping data in scope for protection.
9. **No.** Proxies and SDKs already wrote copies before redaction. Filter at the source and audit debug paths, collector buffers, retention, and export access.
10. Raw `SQLException` messages can leak personal data; returning "email already exists" can enable **user enumeration** depending on the use case. Map errors cleanly, return approved messages, and log internal error codes.
11. Baggage travels across services and network headers, spreading secrets and PII widely. Propagate only opaque operation/trace IDs and approved non-credential business metadata.
12. **No.** Filters cap series in one registry without stopping leaks elsewhere and silently break visibility. Alert on dropped meters, fix the offending code or auto-instrumentation, and verify exporters and dashboards.
13. Revoke/rotate the token, inventory all copies, audit who viewed/exported it, confirm source remediation, handle archives/backups per policy, add canary tests, and assess notification obligations.
14. **Exposing customer/tenant relationships** and improper access control remain risks despite low cardinality. Enforce clear purpose, RBAC, and approved label grouping.
15. Run integration tests against PostgreSQL, drivers, and loggers matching production settings, trigger failures using **synthetic canary data**, inspect DB/JDBC/collector outputs, and assert compliance on every channel.
16. Measure pool active/idle/pending, acquire/usage durations, transaction age, normalized SQL duration, lock waits, `pg_blocking_pids`, JDBC error codes, CPU/I/O, retries, and trace IDs—none of which require raw emails or bind values.

## 14. Pre-Deployment Checklist for Persistence Logging and Metrics

- [ ] Catalog secrets, PII, sensitive business fields, and internal metadata for the service.
- [ ] Define separate purposes for **logs, metrics, traces, and audits**; never overload one channel for all needs.
- [ ] Log via **allowlists**: event/operation/outcome/error code/duration; never dump requests, entities, or responses.
- [ ] Never log passwords, tokens, cookies, OTPs, card numbers, raw bodies, JDBC URLs with secrets, or SQL bind values.
- [ ] Never pass raw `Throwable`s to broad-access loggers without sanitizing causes and stack traces.
- [ ] Use `PreparedStatement` for SQL values and select only needed columns; audit ORM, JDBC proxy, and database logging too.
- [ ] Never use `tenant_id`, `user_id`, `order_id`, emails, tokens, raw URLs, or exception messages as metric labels.
- [ ] Use route templates, operation/query codes, and outcome enums, with a bounded fallback for unrecognized routes.
- [ ] Calculate cardinality budgets (including histogram buckets and resource labels) before introducing any new label.
- [ ] Alert when series/tag counts spike unexpectedly or registries/backends reject metrics.
- [ ] Define units, scopes, outcomes, and SLO buckets clearly for every metric and timer.
- [ ] Never average per-instance p95s; use mergeable histograms or proper distributions for multi-instance aggregation.
- [ ] Limit trace attributes to approved fields; keep PII/secrets out of baggage, exemplars, and span names.
- [ ] Audit HTTP/access logs, reverse proxies, ORM bind logging, PostgreSQL statement/error logs, and APM auto-instrumentation.
- [ ] Treat collector redaction as a **secondary layer**; avoid emitting sensitive data from the application/driver in the first place.
- [ ] Escape, bound length, and guard against log injection on any permitted external strings.
- [ ] Enforce RBAC, encryption, retention, backups, archives, exports, and chat/email alert payloads.
- [ ] Never trust unverified client-supplied request IDs; clear MDC/context after requests and across async boundaries.
- [ ] Test with **synthetic canaries** across success, validation, conflict, timeout, SQL error, and exporter-failure paths.
- [ ] Verify meter counts/tags, scrape/export payloads, and library-added metric labels in tests.
- [ ] Maintain a runbook for secret revocation/rotation and cleaning leaked data from logs, traces, and archives.
- [ ] After framework or agent upgrades, verify telemetry schemas and access controls did not drift unexpectedly.

**Key Takeaway:** Safe persistence operations require seeing **which operations are slow, which resources are waiting, which transactions fail, and which errors recur**—without recording customer identities or access secrets at every step. **Allowlist logs, bound metric label values, restrict trace attributes, treat collectors as defense in depth, and govern access and retention across every copy.** A single SQL debug flag, dynamic ID label, or raw-payload exporter error can undermine your entire observability security posture.
