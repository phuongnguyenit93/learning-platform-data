# SQL syntax anomaly: monitoring query syntax anomalies for early detection of injection risks

## 1. What is a SQL syntax anomaly?

A **SQL syntax anomaly** is a signal indicating that a SQL statement was generated, parsed, or executed in a shape **unexpected by the application**. In systems at risk of **SQL injection**, such anomalies can be one sign that untrusted data entered **SQL syntax** rather than being passed as an isolated value. However, **a syntax anomaly does not equal an attack**, and a successful SQL injection **does not necessarily trigger a syntax error**.

Suppose an order-lookup feature is designed to run:

```sql
SELECT id, status
FROM orders
WHERE tenant_id = $1 AND order_id = $2;
```

If the backend uses a **prepared statement with bound parameters**, an input value containing quotes, semicolons, or SQL keywords remains the **value of `$2`**. Conversely, if code **concatenates raw input into SQL source**, the parser may throw a syntax error, or the query may change structure or produce unintended effects. The key monitoring signal is not just “an error occurred”, but **who constructed the SQL structure, what contract the statement shape belongs to, which DB privileges were used, and which request triggered that activity**.

Within the **Injection Prevention** module, monitoring is a **detection and response** layer complementing parameterization, dynamic-structure allowlisting, least privilege, authorization, and testing. Monitoring **does not fix injection vulnerabilities** and must never be used to justify string-concatenated dynamic SQL.

### Learning objectives

After this lesson, learners will be able to:

1. Classify **syntax errors, semantic resolution errors, query-shape drift, privilege anomalies, and abnormal load**.
2. Build telemetry by **query template ID, route/service, error group, principal context, and trace** without logging raw SQL parameters or secrets.
3. Recognize differences among **PostgreSQL SQLSTATE**, MySQL/MariaDB error codes, and SQL Server error numbers.
4. Understand the limitations of `pg_stat_statements`, DB logs, driver errors, query fingerprints, and distributed tracing.
5. Design alerts using baselines, error rates, minimum counts, rollout context, and multiple independent signals.
6. Investigate an anomaly chain from request → application → query builder/DB → response without assuming an attack when evidence is lacking.
7. Write safe unit and integration tests for classification, correlation, and detection rules.
8. Turn monitoring findings into **root-cause fixes**, regression tests, and appropriate access controls.

## 2. Anomaly classification: more than just “syntax error”

| Category | Symptom | Possible causes | Security certainty |
|---|---|---|---|
| **Parser syntax error** | DB cannot parse statement | SQL generation bug, incompatible rollout, raw input concatenated into SQL | Suspicious signal; **does not prove SQLi** |
| **Name/type resolution error** | Table/column/function or data type mismatch | Schema drift, search path, migration, query construction | May aid investigation; not a pure syntax error |
| **Query-shape drift** | New/rare query outside expected template set | New feature, dynamic identifier, raw query misuse, SQLi | Valuable when checked against contract |
| **Privilege anomaly** | Runtime account attempts ungranted operation | Service account bug, permission change, SQLi/logic abuse | Stronger if unexpected operation has a specific source |
| **Volume/latency anomaly** | Spike in queries, parse errors, or runtime | Retry storm, bot traffic, app bug, exploit, DB incident | Must correlate with load and system changes |
| **Cross-tenant/object anomaly** | Query/side effect touches out-of-scope resources | Missing authorization/RLS context, multi-tenant bug | Critical; **may have no syntax error** |

### Three questions to keep separate

- **Is the statement syntactically valid?** Answered by the DB parser.
- **Does the statement match application intent?** Answered by query contracts, tracing, and code review.
- **Is the statement authorized to affect that data?** Answered by authentication, authorization, DB roles, and domain invariants.

A SQL query can be **valid, match a known template, and still access the wrong tenant** if a parameter comes from an unauthorized client. Conversely, a `42601` error might simply be a bug in a new deploy.

## 3. Path from input to SQL anomaly signals

```mermaid
flowchart TD
    A["HTTP / queue / webhook: untrusted input"] --> B["Parser + schema + principal context"]
    B --> C["Service/query builder"]
    C --> D{"How is SQL source generated?"}
    D -->|"Fixed SQL + bind values"| E["Expected query template ID"]
    D -->|"Raw dynamic SQL"| F["Uncontrolled SQL structure"]
    E --> G["DB parse / execute"]
    F --> G
    G --> H["DB error codes + query observations"]
    B --> I["Request/trace metadata"]
    E --> J["App instrumentation: template ID"]
    F --> J
    H --> K["Correlate + baseline + detection"]
    I --> K
    J --> K
    K --> L["Triage: bug, abuse, injection, unknown"]
    L --> M["Fix root cause + regression tests"]
```

A tricky nuance: the DB may reject a SQL statement **at the parse stage**, before it ever appears in an extension's execution statistics table. Therefore, **monitoring only successfully executed queries misses part of the signal**. App-side driver error instrumentation is often a critical source for syntax errors.

### Multiple data sources, multiple meanings

| Source | What it knows | What it does not know on its own |
|---|---|---|
| Controller/API logs | Route, request ID, verified principal, validation result | How the DB parsed the SQL |
| Repository instrumentation | Query template ID, timing, rows affected, driver code | Caller's true intent if context isn't passed |
| DB error log | Error code, sometimes statement, user/database/session | HTTP principal behind a shared DB account |
| DB query statistics | Frequent queries, duration, calls, query identifiers | All parse failures or proper authorization |
| WAF/reverse proxy | Anomalous request patterns and ingress volume | Actual SQL statements generated by the server |
| Distributed trace | Relationships across services/spans | Trustworthiness of any field copied blindly from headers |

## 4. SQL injection can succeed without syntax errors

A dangerous misconception is **“no SQL syntax errors means no SQL injection.”**

If a query is improperly string-concatenated and the input alters **filter conditions or creates valid structure**, the DB parser still accepts it. The application may return extra rows, alter data, or call an unintended function **without emitting a `syntax_error` code**.

### Signals to combine

1. A query template meant to be **fixed**, yet observed SQL shape or command category changes unexpectedly.
2. DB operations like `UPDATE`/`DELETE`/DDL appear on read-only endpoints.
3. Rows returned/affected exceed expected business limits.
4. Runtime DB role hits **permission denied** attempting to touch out-of-scope schemas/objects.
5. Requests show validation rejects, auth failures, or repeated patterns around the time of query anomalies.
6. Cross-tenant/owner boundary access, audit events, or unauthorized data-exposure reports.

**Never treat any single indicator as sole proof.** Observed SQL shapes must be checked against deploys, migrations, feature flags, admin/batch jobs, BI queries, and logging policies.

### Why not block based solely on special characters?

Quotes, slashes, percent signs, parentheses, or the keyword `SELECT` can be valid data in prose, search queries, or technical documentation. SQL injection is prevented by **separating SQL source from data** via parameter binding and identifier allowlisting, not by banning all suspicious characters.

## 5. SQLSTATE and error codes: reading signals accurately

In PostgreSQL, errors are classified using a five-character **SQLSTATE** alongside a human-readable message. Use **structured codes** for detection rather than regexes against error message text that can vary by locale or version.

| PostgreSQL SQLSTATE | Typical name/group | Monitoring interpretation |
|---|---|---|
| `42601` | `syntax_error` | Parser rejected syntax; unusual spikes merit investigation |
| `42P01` | `undefined_table` | Wrong table/search path/schema; not a syntax error in the narrow sense |
| `42703` | `undefined_column` | Query builder/schema mismatch or unusual field selection |
| `42883` | `undefined_function` | Function/operator resolution; may stem from type/schema drift |
| `22P02` | `invalid_text_representation` | Type conversion error, usually invalid input/contract |
| `42501` | `insufficient_privilege` | Role lacks permission; check query/operation context |
| `57014` | `query_canceled` | Timeout/cancel; could be traffic, locks, or resource use |
| `23505` | `unique_violation` | Business conflict, not a SQL syntax anomaly by default |
| `40P01` | `deadlock_detected` | Concurrency/locking issue; not SQLi by itself |
| `08xxx` | Connection exception class | Infrastructure/connectivity; distinguish from parser errors |

### Error code meaning depends on context

- A `42601` from a **fixed query template** right after deploy usually indicates a new bug.
- Many `42601` errors on **an endpoint accepting user text** may signal raw input entering SQL source, though source-to-sink inspection is still required.
- A `42501` in API runtime requires checking whether the DB operation belongs to the use case. Least privilege may have **blocked impact** from an overreaching query.
- `22P02` may simply be a user sending a malformed UUID even with completely parameterized SQL; avoid labeling every invalid representation as SQL injection.

**Choose driver-structured errors:** PostgreSQL drivers typically expose `code`/`sqlState` or an equivalent property. Do not parse `error.message` just to infer the error code name.

## 6. Vendor-specific codes: do not copy PostgreSQL logic blindly to every DB

MySQL/MariaDB and SQL Server have different error metadata. The mappings below are for **grouped monitoring**, not a universal cross-vendor standard.

| DB system | Signal | Example | Notes |
|---|---|---|---|
| PostgreSQL | SQLSTATE `42601` | Syntax error | Standard structured code |
| MySQL/MariaDB | Error number `1064` / `ER_PARSE_ERROR` | SQL syntax error | SQLSTATE `42000` can cover many syntax/access-rule errors |
| MySQL/MariaDB | `1054` / `ER_BAD_FIELD_ERROR` | Unknown column | Distinct from parser syntax failure |
| MySQL/MariaDB | `1142` | Command denied | Check privileges/operation |
| SQL Server | Error number `102` | Incorrect syntax | Do not use message text as classifier |
| SQL Server | Error number `207` | Invalid column name | Object/schema mismatch |
| SQL Server | Error number `208` | Invalid object name | Object resolution |
| SQL Server | Error number `229` | Permission denied | Role/permission anomaly |

### Verify library and version behavior

JDBC drivers may wrap codes in `SQLException.getSQLState()` and vendor codes via `getErrorCode()`; Python/Node libraries may expose `errno`, `number`, `code`, or `sqlState` differently. Frameworks can translate them into **generic exception classes**, stripping original metadata if not captured at the right layer.

**Never assume SQLSTATE `42000` always means “injection”:** in some vendors, it is a broad class covering syntax and access-rule errors. Capture the specific error number and operation context.

## 7. Query templates, normalized SQL, and fingerprints

An application codebase typically defines intentional **query templates**. For example:

```sql
SELECT id, status FROM orders WHERE tenant_id = $1 AND order_id = $2;
```

Multiple executions with different `order_id` values share the **same SQL structure**. Observing a template ID or normalized query shape separates **query logic** from parameters that may hold PII.

### Three types of identifiers not to equate

| Identifier | Created by | Stability / limitations |
|---|---|---|
| **App query template ID** | Developer-assigned static name, e.g., `orders.get_by_id.v1` | Generally stable across deploys if well governed |
| **DB query identifier/fingerprint** | DB/driver/monitoring tool normalizing queries | Depends on algorithm, DB version, config, and query type |
| **Raw SQL text hash** | Tool hashing statement bytes directly | Changes with whitespace/literals; does not strip PII automatically |

For primary application telemetry, **prefer app-owned template IDs** with registered service/operation names. DB fingerprints are useful for discovering new runtime structures, but **do not treat hashes as tamper-proof signatures or immutable IDs across upgrades**.

### What is query shape drift?

A service is supposed to run only `orders.get_by_id.v1` and `orders.list_by_status.v2`, yet suddenly a connection executes different statement categories or normalized shapes. This could be:

- A legitimate feature flag, deploy, or migration.
- An ORM changing SQL generation after a version update.
- Authorized reporting with dynamic filters.
- Misuse of raw SQL paths or dynamic identifiers.
- SQL source controlled by untrusted data.

**Do not auto-block every “new query fingerprint”:** legitimate changes are common in production. Establish baselines/ownership and correlate with deployments before escalating alerts.

## 8. Parameterized queries help both defense and monitoring

Instead of:

```js
// Anti-pattern for illustration only:
const sql = "SELECT id FROM orders WHERE order_id = '" + req.query.id + "'";
```

Use a fixed query template:

```js
const QUERY_ID = "orders.get_by_id.v1";
const SQL =
  "SELECT id, status FROM orders " +
  "WHERE tenant_id = $1 AND order_id = $2";

const result = await db.query(SQL, [principal.tenantId, validatedOrderId]);
```

Thanks to parameter binding, quotes or SQL characters inside `validatedOrderId` (if permitted by contract) do not become SQL grammar. The **query template ID** reflects the code path, not the raw user value.

### Key points to remember

- Prepared statements protect **values**, not table/schema/column names bound as values.
- Dynamic sorting/column selection requires **allowlist mapping** from business keys to code-owned SQL identifiers/clauses.
- Parameter binding does not replace **object-level authorization**: `principal.tenantId` must come from a verified context.
- Monitoring should not put bound parameters into metric labels or default logs.
- SQL queries **without syntax errors** still require DB privilege limits, RLS where appropriate, and tests.

## 9. Designing telemetry schemas that are investigable without leaking data

A **query failed** event should record **contract-defined identifiers**, never using raw SQL source or user values as event labels.

```json
{
  "eventType": "db.query.failed",
  "timestamp": "2026-11-30T08:00:00Z",
  "service": "order-api",
  "environment": "production",
  "operation": "orders.read",
  "queryTemplateId": "orders.get_by_id.v1",
  "dbSystem": "postgresql",
  "dbRoleGroup": "api_read",
  "errorCode": "42601",
  "errorGroup": "sql_syntax",
  "deploymentVersion": "order-api-42",
  "requestId": "req_6d2a",
  "traceId": "tr_820b",
  "durationMs": 13
}
```

This is an **illustrative event**; a fixed template like `orders.get_by_id.v1` should not routinely produce `42601`, so inspect source code/deploys if it appears. `requestId`/`traceId` are for **correlation in logs/traces**, not as labels on cardinality-bounded metrics.

### Separating fields by purpose

| Field | Meaning | Should it be a metric label? |
|---|---|---|
| `service`, `environment` | Workload/cluster | Yes, from a bounded list |
| `operation` / route group | Business function | Yes, if a normalized route template |
| `queryTemplateId` | Code-owned template | Conditionally; requires bounded registry/cardinality |
| `errorGroup` | `sql_syntax`, `resolution`, `privilege`, `data`, `other` | Yes, bounded |
| `errorCode` | Structured DB code | Conditionally; codes must be bounded |
| `deploymentVersion` | Rollout linkage | Use in logs/traces; metric labels depend on cardinality budget |
| `requestId`, `traceId` | Correlation | Never use as metric labels |
| `actorId`, `tenantId` | Identity/tenant context | Generally avoid in metric labels; log with redaction/access control |
| `sql`, `parameters` | May contain PII, secrets, user text | **Do not log by default** |

### Trustworthiness of metadata

Route groups must come from **router definitions** (e.g., `GET /orders/:id`), not raw paths like `/orders/user-supplied-value`. `dbRoleGroup` should come from verified datasource/DB config, not raw client headers. `queryTemplateId` should be a **code enum/literal**, never an attacker-controlled string in metric dimensions.

### One error event is not enough to assign intent

Do not tag `isAttack=true` simply because `errorCode=42601`. If a system uses risk scoring, separate **observed facts** (error code, template, frequency) from **assessment** (suspected injection) and enforce a verification process to curb bias.

## 10. Protecting SQL logs: what should not be recorded?

Some DBs/ORMs/drivers allow logging full SQL statements and bound parameters. In security monitoring, this is tempting but carries serious risks:

- SQL literals can contain **emails, addresses, tokens, account numbers, message bodies, or health data**.
- Bound values can contain secrets used for authentication or payments.
- Raw user input with newline/control characters causes **log forging** if not structured-serialized.
- Exception messages or query text can contain strings causing **HTML injection** in log viewers.
- Logs often have longer retention and broader read access than business systems.

### Minimal telemetry principle

```text
Prefer: eventType + queryTemplateId + DB error code + service + trace
Add when needed: route group + role group + deployment + response status
Avoid by default: raw SQL + bound parameters + full request body + credentials
```

During approved investigations, you can collect **sanitized statement shapes** or evidence with restricted access, TTL, and access auditing. **Do not treat hashing raw SQL as guaranteed PII anonymization**: input strings may be short/predictable, and hashes can still confirm the presence of a value.

### Log viewers are an output sink

If a dashboard renders error messages, SQL statements, or client-supplied text, use **HTML text binding/output encoding**. Never pass `error.message` into `innerHTML`. The monitoring pipeline must not become a new vector for stored XSS.

## 11. PostgreSQL: real signal sources and limitations

A PostgreSQL deployment typically has these signal groups:

1. **Application driver errors** providing SQLSTATE correlated with operation/request.
2. **PostgreSQL server logs** providing server-side error metadata depending on logging configuration.
3. **`pg_stat_statements`** supporting statistical analysis of tracked statements/query shapes.
4. **`pg_stat_activity`**, DB health metrics, and lock/latency stats helping distinguish app bugs from infrastructure issues.
5. **Audit extensions/tooling** if approved, providing structured activity while needing cost and data controls.

### Common logging options

PostgreSQL offers parameters such as `logging_collector`, `log_destination`, `log_line_prefix`, `log_min_error_statement`, `log_min_duration_statement`, and `log_statement`. Format/support details depend on version and infrastructure.

```conf
# Illustrative metadata format for PostgreSQL logs,
# NOT a configuration to apply verbatim to every production cluster.
log_line_prefix = '%m [%p] user=%u,db=%d,app=%a,session=%c,tx=%x '
```

Such a prefix helps link **database login, application_name, session/process, and transaction** to events. However, `application_name` is often client-set, so it **only assists correlation** and does not prove the HTTP principal or end-user authentication.

### Specific warning on statement logging

`log_min_error_statement` can log **the failing SQL statement**; `log_statement` or duration logs can log statements. If the app puts raw input into SQL or tools interpolate parameters, **logs can capture sensitive data**. Before enabling:

- Assess data classification, log destination, retention, and access permissions.
- Check server-side `log_parameter_max_length` and `log_parameter_max_length_on_error` if supported by your version, along with actual behavior.
- Ensure forwarding/redaction does not strip error codes/traces needed for investigation.
- Test volume/cost during error spikes and prevent log storms.
- Do not enable full-statement logging indefinitely just to “catch SQLi”.

### Do not rely solely on the string “ERROR: syntax error”

Human-readable messages can include syntax positions, SQL statements, and input fragments. A collector should parse **structured fields/error codes** if the log format supports it. If infrastructure only produces text logs, regex rules are an interim layer requiring parser-version checks, and raw log text must never be rendered as unescaped dashboard HTML.

## 12. `pg_stat_statements`: useful query fingerprints, not omnipotent

PostgreSQL's `pg_stat_statements` extension aggregates statistics for tracked statements, potentially including **normalized queries**, calls, execution time, and query identifiers depending on version/config.

### A typical observation query

```sql
-- Run from an account with appropriate monitoring privileges.
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

This example assumes the extension is available and the version supports `total_exec_time`/`mean_exec_time` columns. Extension installation, preloading, statistics resets, and permissions to view query text are separate operational decisions; **do not grant superuser to the API runtime** just to read stats.

### Explicit limitations

- `pg_stat_statements` is not a complete recorder of **all parse failures**; malformed SQL can be rejected before the tracked execution path.
- Query normalization **does not guarantee** removal of all PII or masking of all literals in every case.
- `queryid`/fingerprints can change across versions, configurations, catalog/object metadata, or algorithms; do not use them as permanent business IDs.
- Dynamic SQL in functions, prepared statements, nested queries, or ORMs has config/version-dependent tracking behavior.
- Statistics can be reset, evicted, or capped by tracked statement limits; do not treat absence as proof a query never ran.
- New queries may be legitimate deploys/migrations, not injection by default.

### Combining three observation streams

```text
Driver SQLSTATE errors   ─┐
App query template IDs   ─┼──> correlation and triage
DB normalized statistics ─┘
```

If the application logs `42601` while `pg_stat_statements` has no corresponding entry, there is **no contradiction**: the SQL may have failed parsing or hit statistics tracking limits. Investigate via app/DB error logs by trace and timestamp.

## 13. MySQL/MariaDB and SQL Server: picking the right observation sources

### MySQL/MariaDB

For MySQL, sources may include **driver error numbers**, Performance Schema statement events/digests, application traces, and database error logs depending on version. An `ER_PARSE_ERROR` (typically error number `1064`) should be grouped separately from missing-column or permission-denied errors.

```text
db.system = mysql
vendorErrorNumber = 1064
errorGroup = sql_syntax
operation = orders.search
queryTemplateId = orders.search.v2
```

Performance Schema digests are helpful for viewing query shapes, but **do not guarantee capturing all parser failures across all versions/configs**. Before deploying alerts, verify that event consumers/summary tables are enabled and understand retention/ring-buffer behavior.

### SQL Server

For SQL Server, combine **application driver error numbers**, appropriately scoped/designed Extended Events sessions, Query Store, and SQL Server monitoring. Error number `102` typically relates to syntax; `207`/`208` reflect object resolution; `229` relates to permissions.

Query Store aids query performance/plan analysis but is **not a complete stream of all SQL parser failures**. Extended Events can observe server errors if configured; logging SQL text or input parameters must consider sensitive data and overhead.

### Unify the schema, not the error codes

A shared telemetry layer can normalize:

```text
errorGroup = sql_syntax | resolution | privilege | data_validation | transient | other
dbSystem   = postgresql | mysql | mssql | ...
vendorCode = SQLSTATE or vendor number
```

However, mappings must be **specific to each database and driver**. Do not treat MySQL `SQLSTATE 42000` as an exact equivalent of PostgreSQL `42601`.

## 14. Node.js/pg: instrumenting queries by fixed ID without logging parameters

The example below shows a wrapper recording **attempts, outcomes, and structured SQLSTATE**. `metrics` and `logger` are app-provided interfaces; they must not serialize raw parameters.

```js
const PG_CODE_GROUP = Object.freeze({
  "42601": "sql_syntax",
  "42P01": "resolution",
  "42703": "resolution",
  "42883": "resolution",
  "42501": "privilege",
  "22P02": "data_validation",
  "57014": "canceled",
  "40P01": "concurrency",
  "23505": "constraint",
});

function classifyPgCode(code) {
  if (typeof code !== "string") return "other";
  return PG_CODE_GROUP[code] ?? "other";
}

async function executeObservedQuery({
  client, sql, params, queryId, operation, metrics, logger, traceId
}) {
  // queryId/operation are literals owned by the calling code,
  // never taken from request JSON.
  metrics.inc("db_query_attempts_total", {
    operation,
    query_id: queryId,
  });

  try {
    const result = await client.query(sql, params);
    metrics.inc("db_query_results_total", {
      operation, query_id: queryId, outcome: "success",
    });
    return result;
  } catch (err) {
    const code = typeof err?.code === "string" ? err.code : "unknown";
    const group = classifyPgCode(code);

    metrics.inc("db_query_errors_total", {
      operation, query_id: queryId, error_group: group,
    });

    logger.warn({
      event: "db.query.failed",
      operation,
      queryTemplateId: queryId,
      dbSystem: "postgresql",
      errorCode: code,
      errorGroup: group,
      traceId,
      // Do not log err.message, sql, or params by default.
    });
    throw err;
  }
}
```

### Why does this wrapper need further review?

`queryId` and `operation` can become **high-cardinality labels** if callers pass arbitrary inputs. In production, validate them against a **bounded registry/enum**; otherwise map to `unknown` and emit a bounded event. `traceId` belongs in logs/tracing, **not** as a metric label.

### A proper call site

```js
const result = await executeObservedQuery({
  client: pool,
  sql: "SELECT id, status FROM orders " +
       "WHERE tenant_id = $1 AND order_id = $2",
  params: [principal.tenantId, validatedOrderId],
  queryId: "orders.get_by_id.v1",
  operation: "orders.read",
  metrics,
  logger,
  traceId,
});
```

`principal.tenantId` must already be authorized. The wrapper only observes; **it does not prevent SQL injection** if someone passes raw dynamic SQL in `sql`. Defense lives in query construction code, DB privileges, and policies.

### Transaction/retry notes

If called inside a transaction, use the **exact transaction client** rather than pulling a different connection from the pool. When a statement fails a transaction, the caller handles rollback. Avoid auto-retrying every database error inside the wrapper, since `42601` is normally a **permanent error** and retries amplify noise/DoS.

## 15. Java/Spring: logging errors via metadata instead of turning messages into query evidence

In Java/JDBC, `SQLException` exposes `getSQLState()` and `getErrorCode()`. Spring may translate errors into `DataAccessException`; traversing the **cause chain** may be required to extract JDBC metadata.

```java
import java.sql.SQLException;

public final class SqlErrorClassifier {
    public record SqlFailure(
        String sqlState,
        int vendorCode,
        String group
    ) {}

    public static SqlFailure classify(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof SQLException sql) {
                String state = sql.getSQLState();
                String group = "other";
                if ("42601".equals(state)) {
                    group = "sql_syntax";
                } else if ("42501".equals(state)) {
                    group = "privilege";
                } else if ("42P01".equals(state) ||
                           "42703".equals(state)) {
                    group = "resolution";
                }
                return new SqlFailure(
                    state == null ? "unknown" : state,
                    sql.getErrorCode(),
                    group
                );
            }
            current = current.getCause();
        }
        return new SqlFailure("unknown", 0, "other");
    }
}
```

This snippet illustrates grouping only for PostgreSQL. JDBC `vendorCode` differs across databases; use separate classifiers by `database product/driver` for MySQL/SQL Server. Note that `SQLException.getNextException()` can carry extra details beyond `getCause()` in some situations; if full coverage is needed, cap loop iterations and never log raw chain contents.

### At which layer to instrument?

- Repository/service operations hold the **query template ID** and principal/tenant context.
- JDBC/ORM diagnostics supply **duration, error code, and rows affected** where supported.
- Spring AOP/filters can attach verified request/trace metadata.
- ORM SQL debug logs **must not be enabled with bind values** in production without a PII review.

Do not use `DataAccessException.getMessage()` as a metric label. Even failed-query messages can contain SQL text, parameters, or sensitive table names.

## 16. Python/SQLAlchemy: classifying errors without printing statements/params

SQLAlchemy usually wraps DBAPI errors in `DBAPIError` and retains the original exception in `orig`. Example handling in a repository wrapper:

```python
import logging
from sqlalchemy.exc import DBAPIError

logger = logging.getLogger("db_observability")

def query_order(session, principal, order_id):
    template_id = "orders.get_by_id.v1"
    try:
        # Statement is built from fixed SQLAlchemy expressions;
        # order_id/tenant_id are bound values.
        return session.execute(
            order_query_statement,
            {"order_id": order_id, "tenant_id": principal.tenant_id},
        ).all()
    except DBAPIError as exc:
        # psycopg3 typically provides .sqlstate; other drivers differ.
        code = getattr(exc.orig, "sqlstate", None) or "unknown"
        group = {
            "42601": "sql_syntax",
            "42P01": "resolution",
            "42501": "privilege",
        }.get(code, "other")

        logger.warning(
            "db_query_failed",
            extra={
                "query_template_id": template_id,
                "error_code": code,
                "error_group": group,
            },
        )
        raise
```

`order_query_statement` is a SQLAlchemy statement defined in code; `principal` must carry verified tenant context. This is an illustration, not a standalone module. In particular, **do not log `str(exc)`, `exc.statement`, or `exc.params`** by default: depending on engine and configuration, they may contain SQL and sensitive data.

### Note on transaction state

After a DBAPI error, the `Session`/transaction may require a rollback before continuing. A monitoring wrapper must not swallow exceptions and keep querying inside a failed session. Follow the transaction lifecycle appropriate for your SQLAlchemy version and framework.

## 17. Distributed tracing: linking DB errors to requests and service paths

A system might have a flow:

```text
Browser → API Gateway → Orders API → Report Service → Database
                          └────────→ Queue Worker → Database
```

A syntax error in Report Service is meaningful only when knowing **which operation type, version, and upstream request** triggered it. Distributed tracing connects spans across HTTP/gRPC/messaging, but **trace context is not authentication context**.

### Span/event attributes to include and avoid

| Span/event attribute | Purpose | Notes |
|---|---|---|
| `service.name` | Executing service | Trusted config value |
| `db.system.name` / semantic convention equivalent | DB vendor | Check OpenTelemetry version |
| `db.operation.name` / operation group | `SELECT`, `UPDATE`, etc. | Do not infer privileges from name alone |
| `db.query.summary` / application query ID | Shape summary | Should be bounded, no raw parameters |
| `error.type` / DB code | Error type | Check active semantic conventions |
| `http.route` | Route template | Never raw URL path with user IDs |
| `trace_id` / `span_id` | Correlation | Never put in metric labels |
| `db.query.text` / SQL statement | Can diagnose SQL | **PII risk**; do not record by default |

OpenTelemetry semantic conventions **may change names or stability status across versions**; examples here are conceptual, not a requirement that every SDK emit exact keys. Before enabling auto-instrumentation, check **package/collector versions, sanitizer settings, and suppression options**.

### Trace propagation across queues

A worker may process an event minutes after an HTTP request. Traces can be linked via messaging headers or trace links by design, but never treat client-sent `traceparent` as proof the publisher was authorized to emit the event. **Peer identity, message schema, and business authorization are separate layers**.

### Sampling must not erase errors

If only 1% of traces are sampled, rare anomalies may lack detailed distributed traces. Keep **full error counters**, bounded logs, and use error-triggered sampling/tail sampling if infrastructure supports it. Balance cost and PII policies; never solve it by capturing all SQL text.

## 18. Designing bounded-cardinality metrics

Counter/histogram metrics help detect rate changes, but poor label design can cause a **cardinality explosion** when attackers control paths, SQL text, or input values.

### Reference metric set

```text
db_query_attempts_total{service,operation,query_id}
db_query_errors_total{service,operation,query_id,error_group}
db_query_duration_seconds_bucket{service,operation,query_id,le}
request_validation_rejects_total{service,route_group,reason}
db_privilege_denials_total{service,db_role_group,operation}
```

These are **illustrative names** for custom instrumentation; if using standardized OpenTelemetry metrics, prefer current conventions for naming and labels to avoid duplication. `query_id` must come from a **bounded registry**, not a raw hash of dynamically generated SQL.

### Labels to exclude

```text
Do not attach to metrics:
  raw_sql, sql_parameters, request_body, email, token,
  actor_id, arbitrary_tenant_id, request_id, trace_id,
  raw_url_path, raw_db_error_message
```

When an incident requires analyzing a specific tenant, use **access-controlled, privacy-minimized traces/logs**, rather than generating separate metric series for millions of tenants.

### Metrics must compare against matching denominators

For example:

```text
syntax_error_rate =
    syntax_errors_in_window / all_query_attempts_in_same_window
```

If traffic increases 100x, absolute syntax error counts can rise even while the **rate stays flat**. Conversely, a low-traffic endpoint with one error yields a 100% rate; therefore, alerts need **minimum volume** and baselines.

### Avoid mismatched sample denominators

If the numerator counts errors on the PostgreSQL runtime pool while the denominator counts app-wide queries (including Redis, search index, or other DBs), the ratio becomes meaningless. An aggregation must use **compatible DB/service/operation and time windows**. Missing metrics due to samplers or instrumentation gaps must be flagged, never silently treated as zero errors.

## 19. Establishing baselines: timing, workloads, deploys, and operational cycles

A system without a baseline falls into two traps: **alerting on everything** or **missing critical signals**. Baselines should be split by workload/operation:

| Workload group | What can be normal |
|---|---|
| Public search API | High volume, regular low rate of invalid values |
| Internal scheduled report | Low frequency but very complex SQL; varies by version |
| Migration/deployment | Some new query shapes/DDL within change windows |
| ETL/import worker | Batch writes, data type/constraint errors from bad records |
| Interactive admin tool | Broader query shapes than standard APIs, but with RBAC/audit |
| Multi-tenant runtime | Same templates, but many tenants/authorized principals |

### Building a practical baseline

1. Record **service, operation, query ID, and DB role group** from code/registry.
2. Measure actual parser error counts by **time window** and traffic.
3. Distinguish **production steady state** from canary, migration, test/staging, and incident windows.
4. Track deployment history, ORM versions, schema migrations, and feature flags.
5. Collect enough data to measure daily/weekly cycles rather than extrapolating from one unusual day.
6. Define **known expected SQL shapes** and approved exceptions with owners/expiry.
7. Set a review policy when thresholds change; do not auto-“learn” a new baseline during an active incident.

### When historical baselines do not exist yet

Start in **observe-only** mode, defining rules on minimum counts, new template IDs, and privilege denials. Then calibrate alerts with real data, reviewing false positives and impact scope. Do not declare a threshold like “5 errors per minute = attack” as an industry-wide standard.

## 20. Detection rules: start simple, do not turn SQL errors into attack signatures

A basic rule can look for **anomalous spikes in the `sql_syntax` group** by service/route group or query template ID.

### Verbal condition example

```text
Window = 5 minutes
AND query attempts >= 100
AND syntax errors >= 10
AND syntax error ratio >= 5%
AND error rate higher than operation baseline
THEN create signal needing triage
```

These numbers are **illustrative test fixtures for detection logic**, not recommended thresholds to drop directly into production. Low-traffic systems or legitimate query migrations require different policies. Alerts carry higher value when paired with **query-shape drift, privilege denials, or authz anomalies**.

### Illustrative PromQL with compatible counters

```promql
sum by (service, operation) (
  increase(db_query_errors_total{error_group="sql_syntax"}[5m])
)
/
clamp_min(
  sum by (service, operation) (
    increase(db_query_attempts_total[5m])
  ),
  1
)
```

This expression computes only the **error ratio** (excluding minimum volume, baselines, or multi-signal correlation). A real alert needs attempt/error count gates, an appropriate `for` duration, environment filters, deploy noise suppression, and tests for metric naming/labels. `clamp_min(...,1)` avoids division by zero, **not making results reliable when traffic is near zero**.

### Rule for unfamiliar query template IDs

If an operation is only permitted to invoke `orders.get_by_id.v1` and `orders.list_by_status.v2`, an **unregistered query ID** should emit an event and trigger review. An attacker must never be able to “register a new query ID” by setting a request field; the registry must be controlled by reviewed code/config.

### Privilege anomaly rule

A read-only runtime API hitting permission errors while attempting DDL or writing to an admin schema warrants priority, **even if total error counts are tiny**. Check DB grants, caller, code path, deploy, and audit events. Do not wait for a high syntax error rate before investigating an obvious out-of-scope privilege attempt.

## 21. Correlation: combining independent signals

**Strong signals emerge when multiple independent observations point to the same source→sink path.** One view:

```mermaid
flowchart LR
    A["WAF / HTTP validation rejects"] --> C["Correlation: service + route + time + trace"]
    B["DB SQLSTATE 42601 or query-shape drift"] --> C
    D["AuthZ failures / tenant mismatch"] --> C
    E["DB privilege denied / rows anomaly"] --> C
    F["Deployment & schema change timeline"] --> C
    C --> G{"Evidence-based triage"}
    G -->|"Bug / rollout"| H["Fix query construction, migration, tests"]
    G -->|"Injection suspected"| I["Contain + review source-to-sink"]
    G -->|"Insufficient data"| J["Collect bounded evidence, review"]
```

### Example sequence worth investigating

```text
15:02  New deployment: none
15:04  Route /orders/:id shows abnormal validation rejects
15:04  Same service has 42601 errors in one query template
15:05  DB runtime role gets a new privilege-denied event
15:05  Request IDs correlate to one source group, volume rises
```

**Correct conclusion at this stage:** there is an **anomalous activity cluster** warranting investigation. You cannot yet declare data exfiltration, successful SQLi, or that a single IP is an attacker. Inspect the code path, DB behavior, and actual data.

### Data that can be lost along the correlation path

One HTTP request may execute many DB queries, a queue job may be detached from the live request, and a shared DB account does not natively carry the HTTP principal. Tracing headers can be spoofed by upstream clients. Rely on **trusted tracing contexts, application logs, and DB session metadata** per layer; never assume every log line maps automatically to one user.

## 22. Reducing false positives: knowing when errors are not SQL injection

Sudden parser errors often have legitimate causes:

- **Migration out of order:** code queries a column not yet deployed.
- **ORM/driver upgrade:** SQL dialect or identifier quoting changes.
- **Feature rollout:** a new SQL template untested against the production DB version.
- **Dynamic reporting:** valid reports generating varied SQL shapes.
- **Search data:** a query builder mishandling a filter/enum type.
- **Tenant schema drift:** one tenant DB/schema missing a migration.
- **Concurrency/load:** timeouts and retries mixing symptoms with real errors.
- **Permission rollout:** DB grants not deployed when service functionality changes.

### Noise-reduction techniques

1. Tag deploy/feature-flag/migration windows without **silencing all security alerts**.
2. Assign owners for query templates and service operations.
3. Split classifiers across `syntax`, `resolution`, `data_validation`, `privilege`, and `transient`.
4. Factor in minimum counts, rates, baselines, and data impact.
5. Limit duplicate alerts using incident grouping by operation/service.
6. Allow suppressions **with reason, expiry, and reviewer**; never allow “ignore forever”.
7. Inspect a representative sample of events instead of pulling raw payloads across all users.

### Do not discard 42601 just because it “often happens on deploy”

A post-deploy SQL syntax bug still needs fixing, as it hurts availability and masks other signals. Simply **classify and adjust response priority** rather than blinding all errors.

## 23. Sampling, alert fatigue, and high-volume handling

An attacker or bug can trigger thousands of SQL parser errors per second. If collectors record raw errors unboundedly, monitoring can become a **bottleneck** or leak sensitive data.

### Separate three tiers

| Tier | Recommendation |
|---|---|
| **Counters/histograms** | Record bounded-label aggregates; prioritize preserving coverage |
| **Structured logs** | Rate-limit/deduplicate appropriately; keep representative records with correlation IDs |
| **Detailed traces** | Tail/error sampling or controlled investigation; avoid logging raw params |

When sampling, explicitly log **sampling rate and reason** so analysts do not mistake a sampled subset for total traffic. Never drop counters just because logs are sampled.

### Preventing DoS at the source

Monitoring does not replace rate limiting/quotas, query timeouts, statement resource limits, connection pool bounds, or input size limits. Parser errors from invalid requests should be **rejected early via schema/type validation** where appropriate, without blocking valid characters solely to lower error counts.

### Be cautious with automatic IP bans

An IP can be a NAT, proxy, corporate gateway, or shared network. Never auto-ban or lock accounts solely on a few syntax errors without sufficient confidence and threat-model backing. If automated containment is permitted, enforce scoping, cooldowns, auditing, rollback capability, and impact assessment on legitimate users.

## 24. Triage playbook: from alert to root cause

When a `sql_syntax` or query-shape anomaly alert fires, follow a repeatable process.

### Step 1 — Verify signal quality

Check: are error codes mapped accurately for the vendor? Is the attempt denominator complete? Did a collector change version? Did traffic shift? Are query IDs code literals?

### Step 2 — Determine scope and impact

Group by service, operation, query template ID, deployment, DB role group, and timestamp. Review response error rate, latency, rows affected, and user-facing incident indicators. Do not label it “exploited” if only parser errors exist.

### Step 3 — Check against legitimate changes

Check deployments, DB migrations, feature flags, schema permissions, driver/ORM upgrades, and scheduled reporting. If matching an owned change, classify provisionally based on evidence while still verifying behavior.

### Step 4 — Trace the SQL source

Review the query-building code path: is there `execute(rawString)`, string concatenation, un-allowlisted dynamic identifiers, generic ORM `literal`, or raw client filters? Is parameter binding applied to every value? Are prepared statements genuinely active in the driver used?

### Step 5 — Check privileges and side effects

Does the DB account follow least privilege? Did any query succeed outside tenant/owner scope? Was data read/modified without authorization? **A SQL parser error proves neither that data is safe nor that it was compromised**.

### Step 6 — Decide response and remediation

If it is a deploy bug, hotfix/roll back per change procedures; if genuine injection indicators exist, isolate the endpoint, restrict privileges, block the raw SQL path per policy, and initiate incident response as needed. Add regression tests for the input→query boundary and update monitoring signals.

### Evidence to preserve

```text
Alert window + metric formula/version
Service / operation / query template ID
DB system + structured error code
Deploy/migration/feature flag timeline
Correlated request/trace IDs
Code path / query builder source review
Actual DB role/grants + data scope assessment
Observed impact vs suspected impact
Containment / fix / regression test links
```

Never store **full raw queries containing customer data** in public tickets or chat to investigate. Use redacted, access-controlled evidence.

## 25. Incident response: if genuine SQL injection is suspected

When evidence goes beyond “failing query” and points to **user-controlled SQL structure** or **unauthorized access**, transition from monitoring to incident response per organizational policy.

### Risk-appropriate actions

1. **Isolate the execution path**: which endpoint/worker/query builder concatenates untrusted data into SQL source?
2. **Reduce exposure**: disable the risky feature, apply routing/permission policies, or deploy a reviewed hotfix/rollback.
3. **Preserve minimal necessary evidence**: error codes, trace IDs, timestamps, DB audit metadata, and related system changes.
4. **Assess DB privileges**: does the role hold `SELECT`/`UPDATE`/`DELETE`/DDL/`EXECUTE`? Does it have owner/`BYPASSRLS`?
5. **Verify actual impact**: were any rows viewed, altered, deleted, or exported without authorization? Were there side effects on other systems?
6. **Handle secrets/credentials** if exposure is suspected, following practical rotation and session revocation plans.
7. **Fix root cause at source-to-sink**: parameter binding, identifier allowlists, tighter DB grants, and object authorization.
8. **Run regression/security tests** in an isolated environment without blasting sensitive payloads into production.
9. **Post-remediation monitoring**: syntax errors, query-shape drift, privilege anomalies, and data integrity.
10. **Follow notification procedures** if user data was impacted; do not jump to legal conclusions from a single log entry.

### Never “fix” by hiding errors

Do not change catch blocks to “on SQL syntax error return `200` and ignore”, disable DB error logs completely, or give the application admin credentials to bypass `permission denied`. Those only **mask signals or escalate privileges** without fixing SQL injection.

### Operational outages are not automatically security incidents

A bad migration causing an entire service to hit `42703` is an availability incident, not proof of an attack. However, if that error triggers a fallback to a less controlled query path, security risk rises. Classify by **impact and evidence**, not error name alone.

## 26. Log retention, access control, and sensitive data

DB monitoring is a **data processing system**. Poorly configured observation turns logs into copies of customer data with broad access, long retention, and external export paths.

### Minimum controls

| Objective | Practice |
|---|---|
| Minimize collection | Query template IDs + structured codes instead of raw SQL/params |
| Access | RBAC for logs/traces, separating environments and tenants as needed |
| Retention | Policy-driven TTL; keep raw evidence only during approved investigations |
| Redaction | Tokens, secrets, PII, SQL literal values, DSNs, cookies |
| Integrity | Distinguish app-emitted events from user-supplied fields; audit rule changes |
| Export | Restrict bulk log downloads; control incident ticket attachments |
| Viewer safety | Render logs/messages as **text**, never raw HTML |
| Availability | Bounded ingestion, sampling, rate limits, and backpressure |

### Redact early

If raw SQL/parameters travel from the app to a collector before redaction, sensitive data traverses **an extra component and network hop**. Whenever possible, instrument right inside the app using **template IDs and value-free error metadata**. If collector-side enrichment is needed, verify forwarding/backup/failed-message queues do not persist unredacted originals.

### Hashes and fingerprints do not automatically anonymize

A fingerprint of a **normalized query structure** differs from a hash of raw SQL text containing parameters. Hashing raw text is unsafe, especially when candidate values are guessable. For query identifiers, use app-owned IDs or DB normalization with dedicated privacy review.

## 27. Multi-tenant monitoring: scope, principal, and DB identity

In multi-tenant systems, connection pools often use a shared DB login such as `app_runtime`. Consequently, DB logs **do not natively know which HTTP user or tenant** caused a SQL error.

### Three identity layers to separate

```text
HTTP principal:        user-42 @ tenant-blue
Application operation: orders.search
DB login/current role: app_runtime
Transaction context:   tenant-blue (if set reliably)
```

Never take `tenant_id` from a raw request body and log it as “authorized tenant”. A request may claim tenant B while the principal belongs only to tenant A. Logs must separate **claimed tenant** (if collected under controls) from **authorized tenant from policy**.

### Limit spoofing in correlation

- `requestId`/`traceId` are correlation metadata, not caller authentication.
- `tenantId` in DB custom session variables is set by the application; it is not tamper-proof identity if SQL injection allows changing session variables.
- RLS only holds if the app DB role lacks bypass privileges and tenant context is set properly.
- A SQL syntax anomaly isolated to one tenant may be that tenant's schema drift/rollout.
- A query reading another tenant's data may produce **zero syntax errors**.

### Monitor data access beyond error codes

Where supported by the app, observe **authorization decisions, resource scope checks, unusual rows affected, and audit events**. Detecting a cross-tenant read/write can carry higher priority than an isolated parser error. Still, avoid placing raw tenant/user IDs into unbounded metric labels; store correlation in access-controlled logs/traces.

## 28. Stored procedures, functions, and dynamic SQL as potential blind spots

A service may always invoke a fixed statement:

```sql
CALL generate_report($1, $2);
```

Yet inside the procedure/function, it may **build dynamic SQL** from inputs or database fields. From the application's view, the query template ID remains `reports.generate.v1`, while actual SQL lives inside the DB routine.

### Signals to review

1. Do any functions/procedures use **dynamic SQL** or concatenation with `EXECUTE`?
2. Is user input or stored data injected as **table/column/function identifiers**?
3. Does the routine run under **invoker rights** or **definer rights**?
4. Do `SECURITY DEFINER` functions enforce safe search paths and `EXECUTE` privileges?
5. Are structured DB error codes propagated intact to the application?
6. Does DB audit/logging observe nested SQL adequately within privacy bounds?
7. Does query shape vary per parameter in a **business-approved way** or expand uncontrollably?

### PostgreSQL example using `format` for identifiers

```sql
-- Pseudocode in PL/pgSQL:
-- sql_text := format('SELECT count(*) FROM %I', approved_table_name);
-- EXECUTE sql_text INTO result;
```

`%I` quotes **SQL identifiers** per PostgreSQL grammar, but **does not authorize arbitrary table names**. `approved_table_name` must still come from a **trusted code/config allowlist**, and the runtime role must hold minimal permissions.

### Monitoring may miss nested execution

Tools watching only the outer `CALL` may miss SQL shapes constructed inside. Depending on DB/extension/config, nested statements may or may not be captured. **Verify instrumentation coverage** using fixtures rather than assuming from tool names.

## 29. Distinguishing SQL syntax anomalies from other injection languages

The Injection Prevention module covers multiple interpreters. A shared dashboard may group **injection-related anomalies**, yet cannot map every parser error to a SQLSTATE.

| Interpreter / sink | Signals | Root defense |
|---|---|---|
| SQL | Syntax errors, query shape drift, privilege denials | Parameterization, fixed query structure, least privilege |
| NoSQL/document query | Invalid operator/filter, unexpected query shapes | Typed query builder, operator allowlist |
| LDAP filter / DN | Parser errors, unexpected filters | LDAP-specific escaping/structured APIs |
| XPath/XQuery | Syntax/selection anomalies | Parameterized/structured query API, fixed expressions |
| OS command | Process exit/argument errors, unusual tool options | Fixed executable + argv, option policy, sandbox |
| Template | Template compiler errors, unexpected template selection | Trusted template source, render data only |
| HTML/DOM | Unintended DOM nodes/attribute behavior | Contextual encoding, safe DOM APIs, sanitization |
| LLM/tool prompt | Untrusted text attempting tool instruction | Role separation, tool authorization, action policies |

**This lesson focuses on SQL syntax anomalies.** Systems can add separate telemetry for the other sinks above, but **never use HTML escaping as SQL defense**, treat an LDAP parser error as PostgreSQL `42601`, or apply the same alert thresholds across all of them.

### SQL errors can also stem from routine invalid data

A malformed UUID can trigger `22P02` even when bound as a parameter. That is a **data validation signal**, not SQL grammar injection. The boundary to protect is **values not masquerading as syntax**, not forcing all inputs to make SQL succeed.

## 30. SQL syntax anomaly monitoring testing matrix

A good test suite verifies not only that “the DB can return an error”, but also that **errors are accurately classified, correlated, parameter-free, and free of false alerts**.

| Group | Fixture/action | Expectation |
|---|---|---|
| Standard query | Valid bound values | Attempts rise, successes rise, no syntax error |
| Quote in value | String data containing quotes | Query stays one template, does not become SQL source |
| SQL-looking text | String with SQL keywords as content | No syntax error if type/contract valid |
| Fixed syntax error | Static invalid SQL in lab | SQLSTATE `42601`, group `sql_syntax` |
| Unknown table | Static query pointing to missing table | `42P01` → `resolution` |
| Unknown column | Static query pointing to missing column | `42703` → `resolution` |
| Invalid UUID | Malformed UUID parameter | `22P02` → `data_validation` |
| Permission denied | Runtime role tries unauthorized op in lab | `42501` → `privilege` |
| Unique constraint | Duplicate key insert in fixture | `23505` → `constraint`, not `sql_syntax` |
| Query cancel | Controlled timeout/cancel | `57014` → `canceled` |
| Wrong driver shape | Error object missing `code` | Group `other`, monitor does not throw |
| Nested SQL error | Stored procedure builds invalid SQL in lab | Observe coverage; DB/vendor code retained if available |
| Successful unplanned shape | Unregistered query template added | Shape drift event, not auto-tagged “exploit succeeded” |
| Legitimate new feature | New registered query ID deployed | Baseline shifts with owner, no prolonged false alarm |
| Batch migration | DDL in change window | Correct account/operation; not forced into API baseline |
| High traffic | Requests rise while error ratio holds steady | No alert solely from absolute errors |
| Low traffic | One error on one query | No high-severity alert solely from 100% ratio |
| Sudden ratio spike | Errors cross min volume and baseline | Generates investigation signal |
| Privilege anomaly | Runtime pool hits `42501` on unusual action | Prioritize triage despite low counts |
| Correlated auth denies | Invalid requests + SQL errors on same route | Stronger signal, does not self-prove SQLi |
| Missing request trace | DB error without HTTP ID | Event still logs error code + service, flags correlation gap |
| Forged trace ID | Client supplies arbitrary ID | Does not become principal or metric label |
| Raw query disabled | Log config excludes parameters | No PII or secret leakage |
| Raw SQL in exception | Driver message holds query/values | Structured logger omits `message` |
| Metric label injection | Query ID taken from request body | Bounded fallback `unknown`, no series explosion |
| Duplicate errors | One error caught at 2 layers | Avoid double-counting attempts if metric is per-execution |
| Sampled traces | Trace sampled out | Error counters retain full coverage |
| Collector outage | Logs missing while app runs | Health alert on telemetry loss, never treat missing as zero |
| Retry storm | Invalid query retried indefinitely | Alert distinguishes retries, monitoring does not amplify load |
| Tenant-specific drift | Only tenant A schema unmigrated | Investigated at right scope, not blindly called SQLi |
| Cross-tenant read | Query succeeds with wrong permissions | Caught by authz/data audit; syntax monitor may miss it |
| pg_stat_statements gap | Parser error lacks stats entry | Driver error/correlation still recorded |
| Vendor mismatch | MySQL `1064`/MSSQL `102` | Classified via matching vendor map |
| Invalid error code | Unknown vendor code | Group `other`, do not guess SQLi |
| DB failover | Pool reconnects, error codes shift | Distinguish infrastructure from syntax |
| Data contract drift | API receives new/unknown field | Validation signal independent of DB error |
| Data retention | Event logs exceed TTL | Purged per policy, raw evidence not kept forever |
| Log viewer injection | Error text contains markup | Rendered as plain text, no script execution |
| Alert suppression | Maintenance window active | Has reason, owner, expiry, and audit |
| Regression after fix | String concatenation replaced with bind | No shape drift, accurate error signal and side effects |

### Classifying test outcomes

**Detector correctness:** maps errors accurately, counters/ratios are exact, no under/double-counting.

**Security relevance:** identifies **source-to-sink paths** and relevant privileges rather than inferring attacks from single characters.

**Operational usefulness:** alerts have owners, sufficient triage context, and low false positives.

**Data protection:** monitoring neither records sensitive data nor renders payloads in dashboards as HTML.

A test catching `42601` **only proves that specific instrumentation path works**, not that every SQL injection yields `42601` or that every database path is observed.

## 31. Node.js unit tests: SQLSTATE grouping and parameter-free logging

The example below uses `node:test` and `node:assert/strict`. `classifyPgCode` and `executeObservedQuery` are from section 14; in a real codebase, import the **same production implementation** rather than duplicating a copy for tests.

```js
import assert from "node:assert/strict";
import test from "node:test";

test("PostgreSQL SQLSTATE is grouped intentionally", () => {
  assert.equal(classifyPgCode("42601"), "sql_syntax");
  assert.equal(classifyPgCode("42P01"), "resolution");
  assert.equal(classifyPgCode("42703"), "resolution");
  assert.equal(classifyPgCode("42501"), "privilege");
  assert.equal(classifyPgCode("22P02"), "data_validation");
  assert.equal(classifyPgCode("23505"), "constraint");
  assert.equal(classifyPgCode("99999"), "other");
  assert.equal(classifyPgCode(undefined), "other");
});

test("Database syntax error does not log raw SQL or params", async () => {
  const logged = [];
  const counters = [];
  const privateValue = "private-customer-note";

  const client = {
    query: async () => {
      const error = new Error("contains " + privateValue);
      error.code = "42601";
      throw error;
    },
  };

  const metrics = {
    inc: (name, labels) => counters.push({ name, labels }),
  };
  const logger = {
    warn: (entry) => logged.push(entry),
  };

  await assert.rejects(
    () => executeObservedQuery({
      client,
      sql: "SELECT * FROM orders WHERE note = $1",
      params: [privateValue],
      queryId: "orders.by_note.v1",
      operation: "orders.read",
      metrics,
      logger,
      traceId: "tr-test-1",
    }),
    /contains/
  );

  assert.equal(logged.length, 1);
  assert.equal(logged[0].errorCode, "42601");
  assert.equal(logged[0].errorGroup, "sql_syntax");
  assert.ok(!JSON.stringify(logged).includes(privateValue));
  assert.ok(!JSON.stringify(logged).includes("SELECT *"));
  assert.ok(counters.some(
    (item) => item.name === "db_query_attempts_total"
  ));
  assert.ok(counters.some(
    (item) => item.name === "db_query_errors_total" &&
              item.labels.error_group === "sql_syntax"
  ));
});

test("Successful query emits no error event", async () => {
  const events = [];
  const metrics = { inc: () => {} };
  const logger = { warn: (e) => events.push(e) };
  const client = { query: async () => ({ rows: [{ id: 1 }] }) };

  const result = await executeObservedQuery({
    client,
    sql: "SELECT id FROM orders WHERE id = $1",
    params: ["order-1"],
    queryId: "orders.by_id.v1",
    operation: "orders.read",
    metrics,
    logger,
    traceId: "tr-test-2",
  });

  assert.deepEqual(result.rows, [{ id: 1 }]);
  assert.equal(events.length, 0);
});
```

### Limitations of pure mock tests

Mocking `client.query` only proves **how the wrapper handles an error object**; it does not prove the real DB returns `42601`, binds parameters properly, or that PostgreSQL server logging captures sufficient details. Integration tests against a **real driver/database in an isolated environment** are required.

### Do not log raw errors at other layers

Passing wrapper tests does not guarantee a global exception handler, ORM debug logger, or APM agent won't log `err.message`/params elsewhere. Run **end-to-end privacy regression tests across the entire telemetry pipeline**, including exporters/collectors and log viewers.

## 32. Safe PostgreSQL integration test for parser errors and bound values

In a **dedicated test database**, you can run static malformed SQL to verify the driver receives `42601`. No exploit payloads or production data reads are needed.

```js
import assert from "node:assert/strict";
import { after, test } from "node:test";
import { Pool } from "pg";

if (!process.env.TEST_DATABASE_URL) {
  throw new Error("TEST_DATABASE_URL_REQUIRED");
}

const pool = new Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 2,
});

after(async () => {
  await pool.end();
});

test("Static malformed SQL returns SQLSTATE 42601", async () => {
  await assert.rejects(
    () => pool.query("SELECT ("),
    (error) => error?.code === "42601"
  );
});

test("Text with SQL tokens remains a bound parameter", async () => {
  const userText = "A&B ' SELECT -- is text";
  const result = await pool.query(
    "SELECT $1::text AS echoed_value",
    [userText]
  );
  assert.equal(result.rows[0].echoed_value, userText);
});
```

**What is verified:** parser errors yield structured codes in the **real driver**, and bound strings are returned intact logically by the DB without becoming syntax. It **does not simulate** malicious data executing SQL or prove all ORM/repository methods parameterize properly.

### Practical notes

- Use an **ephemeral/staging DB** with dedicated credentials, never production credentials.
- Ensure `TEST_DATABASE_URL` points to the test environment; the test runner must guard against connecting to production.
- Static malformed SQL needs neither data writes nor privileged routines.
- Add separate unit/integration tests for **route → repository wrapper → metrics exporter/log collector**.
- Collectors may drop metadata or fail redaction; inspect the final emitted metrics/logs payloads too.
- If instrumenting per query attempt, verify queries in tests are counted exactly once, not doubled on framework retries.

## 33. Testing detection rules as finite-input functions

Before deploying alerts to Prometheus, SIEM, or an observability platform, test **decision logic** with synthetic inputs. An illustrative rule:

```js
function needsSqlSyntaxReview({
  attempts,
  syntaxErrors,
  expectedBaselineRate,
  privilegeDenials,
  queryShapeDrift,
}) {
  if (!Number.isSafeInteger(attempts) || attempts < 0 ||
      !Number.isSafeInteger(syntaxErrors) || syntaxErrors < 0 ||
      syntaxErrors > attempts ||
      !Number.isFinite(expectedBaselineRate) ||
      expectedBaselineRate < 0 || expectedBaselineRate > 1) {
    throw new Error("INVALID_METRICS");
  }

  // The following thresholds illustrate test logic only.
  const syntaxSpike =
    attempts >= 100 &&
    syntaxErrors >= 10 &&
    syntaxErrors / attempts >= 0.05 &&
    syntaxErrors / attempts > expectedBaselineRate * 3;

  // Privilege/shape drift signals still need independent triage.
  return syntaxSpike ||
    (privilegeDenials > 0 && queryShapeDrift === true);
}
```

Some test scenarios:

```js
import assert from "node:assert/strict";
import test from "node:test";

test("Single error on low traffic does not trigger ratio alert", () => {
  assert.equal(needsSqlSyntaxReview({
    attempts: 1,
    syntaxErrors: 1,
    expectedBaselineRate: 0.01,
    privilegeDenials: 0,
    queryShapeDrift: false,
  }), false);
});

test("Error spike with sufficient volume and above baseline", () => {
  assert.equal(needsSqlSyntaxReview({
    attempts: 200,
    syntaxErrors: 20,
    expectedBaselineRate: 0.01,
    privilegeDenials: 0,
    queryShapeDrift: false,
  }), true);
});

test("Privilege anomaly combined with shape drift needs review", () => {
  assert.equal(needsSqlSyntaxReview({
    attempts: 20,
    syntaxErrors: 0,
    expectedBaselineRate: 0.01,
    privilegeDenials: 1,
    queryShapeDrift: true,
  }), true);
});

test("Rejects nonsensical metrics", () => {
  assert.throws(() => needsSqlSyntaxReview({
    attempts: 5,
    syntaxErrors: 10,
    expectedBaselineRate: 0.01,
    privilegeDenials: 0,
    queryShapeDrift: false,
  }));
});
```

### Limitations of the illustrative rule

This function omits maintenance windows, seasonal baselines, missing metrics, sampling bias, or multiple-testing effects. `privilegeDenials`/`queryShapeDrift` flags must come from **normalized evidence**, not raw user claims. Production systems require tuning, alert ownership, routing, acknowledgement, and detection pipeline replay tests.

### Do not turn detectors into SQL keyword blocklists

A rule grounded in error counts and context is more useful than scanning raw HTTP bodies for semicolons or `UNION` and jumping to conclusions. Users may submit SQL queries as academic prose; database parameterization ensures that prose remains **data**.

## 34. Real-world scenarios: interpreting signals without speculation

### A — `42601` spike right after deployment

Order API deploys a new version; minutes later, all requests to `orders.list.v4` fail with `42601`. No significant changes in WAF/authentication.

**Analysis:** Suspect a **query construction bug or SQL dialect mismatch** first. Check commits, migrations, and DB version. If a raw input path remains, review it source-to-sink, but do not conclude an attacker is present simply because syntax errors spiked. Roll back/hotfix per operational procedures.

### B — Many syntax errors on a public endpoint, no deploy

A search API accepts free-form strings. `42601` error ratio spikes concurrently with multiple input validation failures; the codebase contains an old raw SQL helper.

**Analysis:** High-priority signal to investigate **SQL injection possibility**. Locate the query builder and value binding, comparing against expected queries. Verify DB roles/side effects and fix the code; **do not fire destructive payloads at production**.

### C — No parser errors, but returned row count spikes

An API should return at most 20 rows per page; DB logs show no `42601`, yet monitoring shows delivered rows and response size jumping abnormally.

**Analysis:** Could be a pagination bug, query logic abuse, or SQLi generating valid SQL. Inspect **query shape, authorization, tenant scope, and limit enforcement**. Never conclude “no injection” just because the parser stayed silent.

### D — `22P02` rises on a UUID lookup endpoint

Customers submit malformed UUIDs; the query is parameterized, and the DB returns `22P02`.

**Analysis:** Usually a **data validation/schema issue**, not SQL syntax injection. Validate identifiers before the DB for UX and noise reduction, while keeping bound parameters. Alert separately under `data_validation`.

### E — `42P01` appears only for one tenant

A multi-tenant app uses a schema per tenant. One tenant schema missed a migration; all related requests report an undefined table.

**Analysis:** Scope is **schema drift**. Check migration state and schema name routing/permissions. Also verify dynamic schema resolution uses an identifier allowlist; never elevate the database runtime role to owner “to make it work”.

### F — Runtime role hits `42501` attempting DDL

A web API meant only for `SELECT`/`UPDATE` receives insufficient privilege on an out-of-scope DDL statement.

**Analysis:** Could be a wrong code path, a migration run via the runtime pool, raw query misuse, or SQLi. Prioritize inspecting DB statement category and role grants. Least privilege likely prevented side effects; **do not grant DDL rights** to silence the error.

### G — Only new query fingerprints after ORM upgrade

An ORM upgrade alters SQL generation/aliasing, producing many new database query IDs; app query template IDs stay unchanged.

**Analysis:** Likely **ORM-induced shape drift**. Compare version, performance, and actual semantics, updating expected baselines after review. Do not delete the anomaly detector or label every new fingerprint an attack.

### H — Monitoring tool logs raw SQL and passwords

A team enables broad statement logging to “catch SQL injection”. DB logs capture raw literals holding private info and forward them to an observability vendor.

**Analysis:** Monitoring is creating a **data exposure risk**. Assess containment/retention/redaction, turn off unnecessary capture, and replace with template IDs/error codes and restricted access. Good detection never justifies excessive secret collection.

### I — Log viewer uses `innerHTML`

SQL error messages from the DB are stored in a log store; the admin dashboard reads the message and assigns `innerHTML`.

**Analysis:** This can cause **stored XSS in the monitoring system** if messages hold untrusted data. Render with text binding, configure output encoding, and never treat error text as trusted HTML.

### J — Dashboard metrics suffer series explosion

A developer puts raw SQL query text or `req.path` into metric labels. Under heavy traffic, the monitoring database fills up with series.

**Analysis:** Metrics require bounded dimensions from code/route templates. Query template IDs, services, and error groups need a registry/cardinality budget. Move raw details to retention/redaction-controlled logs when genuinely required.

### K — One error is counted three times

The driver wrapper, repository, and controller all increment `db_query_errors_total` for one execution; the detector reports an error ratio over 100%.

**Analysis:** Define metric ownership as “counted once per DB query attempt”; upper layers can emit distinct error events or trace links without double-counting. Test numerator/denominator parity with fixtures.

### L — User submits SQL snippet to search lessons

A student searches for documentation containing `SELECT ... FROM ...`. The WAF flags it as an attack, yet the database query uses bound parameters and returns valid results.

**Analysis:** Academic prose can legally carry SQL syntax as **data**. Do not block solely on keywords; rely on source-to-sink semantics, parameterization, and DB shape. Tune WAF signals to reduce false positives.

### M — `pg_stat_statements` misses parser errors

Application logs show `42601`, yet `pg_stat_statements` shows no matching statement.

**Analysis:** No contradiction. Queries can be rejected before statistics tracking. Use app driver error metadata and controlled DB logs; do not assume logs are wrong when the extension lacks an entry.

### N — Shared DB login hides actor identity

DB logs show only `app_runtime` for all requests. An analyst attributes every error on that login to an arbitrary user account.

**Analysis:** A DB login is not an HTTP principal. Combine trusted app traces, principal/tenant context, and request IDs; flag uncertainty when correlation is missing. Never treat client-controlled `X-User-Id` as proof.

### O — Query after queue job loses HTTP trace

A worker executes an event hours after the producer received the HTTP request. A SQL syntax error in the worker lacks the original request span.

**Analysis:** Messages need correlation IDs, producer identity, and event/version metadata. Use trace links if infrastructure supports them, without assuming HTTP auth remains valid; the consumer must authenticate and authorize the operation.

### P — Errors spike during DB failover

After failover, the service hits connection errors, timeouts, and some resolution errors alongside a retry storm.

**Analysis:** Separate infrastructure vs syntax classification, monitoring DB health, pool reconnects, and schema routing. Never fix by skipping transaction/auth checks or widening permissions.

### Q — SQL syntax logs omit raw payloads; analyst asks to enable full capture

A syntax alert involves a customer. An analyst wants full bound-parameter logging enabled for all production requests.

**Analysis:** Start with query template ID, SQLSTATE, trace, rollout metadata, and code review. If deeper evidence is needed, use **approved minimal collection** with strict time/access limits, never sending secrets into broad logs.

### R — Stored procedure uses dynamic SQL

The API invokes only a fixed `CALL`, yet the DB routine concatenates filters or table names from upstream data.

**Analysis:** App-level query IDs may obscure inner SQL. Review dynamic SQL inside routines, definer rights, search paths, and nested query coverage; enforce identifier allowlists and bound values inside DB code.

### S — Error rate drops after disabling monitoring

After turning off DB query logs, the dashboard reports zero syntax errors. The team concludes injection is patched.

**Analysis:** **Lack of observation data does not prove the risk vanished.** Check alert pipeline health, query/error counter tests, and inspect remediation code directly. Fixes are never measured by blinding detectors.

### T — Issue occurs only in cross-tenant export

A report returns tenant B's data to a tenant A user with zero SQL parser errors or query-shape drift.

**Analysis:** This is an **authorization/cross-tenant security issue**, potentially independent of SQL injection. Investigate data scope and DB grants, enforcing object authorization/RLS as appropriate. SQL syntax monitoring is only **one layer** and does not replace access-control observability.

## 35. Implementation and code review checklist

### Coverage and taxonomy

1. Are all SQL sinks inventoried: HTTP services, GraphQL resolvers, queue workers, batch jobs, stored procedures, and admin tools?
2. Are `syntax`, `resolution`, `data_validation`, `privilege`, `constraint`, `canceled`, and `transient` separated?
3. Does the error classifier use structured SQLSTATE/vendor numbers rather than regexes on raw error messages?
4. Are invalid syntax errors distinguished from syntactically valid queries that **violate authorization/business semantics**?
5. Are driver/DB versions and exception wrapping checked in the real application?
6. Is there coverage for **parse errors** beyond statistics of executed queries?
7. Are stored procedures/functions with dynamic SQL reviewed and covered with sufficient telemetry for investigation?

### Query structure and privileges

8. Do SQL values use bound parameters rather than raw string concatenation?
9. Do dynamic identifiers/order fields use allowlist mapping or identifier-safe APIs?
10. Are query template IDs code-defined and reviewed, never taken from raw requests?
11. Does the runtime database role use least privilege rather than owner/superuser/migration pools?
12. Are DB routines/`SECURITY DEFINER`/views/search paths with indirect privileges reviewed?
13. Are object-level authorization and tenant context enforced rather than relying on query success?
14. Are permission denials/rows affected/cross-tenant anomalies monitored alongside syntax errors?

### Telemetry schema and privacy

15. Do attempt/success/error metrics have explicit units and bounded cardinality?
16. Do numerators and denominators share the same DB/service/operation/time window?
17. Is double-counting avoided when errors are caught across multiple layers?
18. Is there a registry/limit for `operation`, route group, and `queryTemplateId`?
19. Are raw SQL, params, tokens, full request bodies, and arbitrary tenant IDs barred from metric labels?
20. Do logs retain structured error codes, template IDs, deployment info, and trace correlation?
21. Are `error.message`/`exc.params`/raw SQL excluded from default production logs?
22. Is DB server logging reviewed against privacy, performance, and retention policies?
23. Is APM/ORM auto-instrumentation configured not to capture SQL parameters/secrets?
24. Do log viewers use HTML text encoding rather than `innerHTML` on untrusted error text?
25. Do logs/traces enforce RBAC, TTL, redaction, access auditing, and evidence export procedures?

### Detection and response

26. Are baselines broken down by operation/workload, deployment version, and time?
27. Do alerts incorporate minimum counts, error rates, baselines, and data-impact dimensions?
28. Are privilege anomalies/forbidden operations prioritized even at low error counts?
29. Are validation errors, query-shape drift, auth failures, and DB role context correlated?
30. Are telemetry loss, collector outages, and missing denominators alerted on?
31. Are logs rate-limited/deduplicated to avoid monitoring-induced DoS?
32. Do suppressions carry owner/reason/expiry rather than disabling alerts indefinitely?
33. Do alerts include routing/owner/runbook and a workflow separating bugs from suspected injection?
34. Are automatic IP/account bans based solely on SQL syntax errors avoided?
35. When SQLi is suspected, are source-to-sink paths, DB grants, affected data, and root-cause fixes reviewed?
36. Are dedicated incident response and evidence-handling workflows ready for cross-tenant access/data leaks?

### Testing and maintenance

37. Do unit tests cover classifiers for `42601`, `42P01`, `42501`, `22P02`, and unknown codes?
38. Is the wrapper tested not to log SQL/parameters/raw error messages in telemetry?
39. Is static malformed SQL run against an isolated DB to confirm driver SQLSTATE?
40. Are bound values with quotes/SQL characters tested to remain data without changing statement shape?
41. Are ratio/counts, low traffic, baseline shifts, and privilege/drift correlation tested?
42. Are metric cardinality guards, trace sampling, and double-count prevention tested?
43. Are DB error log/`pg_stat_statements` gaps and real parser/crawler versions tested?
44. Are new releases/ORM upgrades and schema migrations tested as false-positive sources?
45. Are queue producer/consumer paths and async trace correlation verified?
46. Is user/tenant authorization verified in final-state tests rather than inferred from syntax errors?
47. Is **exporter/collector/log-viewer privacy** tested end-to-end?
48. When upgrading DB/driver/ORM/APM versions, are regression tests rerun and mappings reviewed?
49. Do incident reports clearly separate observations, suspicions, confirmations, and impact?
50. Are remediation results recorded and detection rules updated without losing coverage?

## 36. Summary

**SQL syntax anomaly monitoring** detects **unexpected SQL statements** using structured DB errors, query template IDs, normalized shapes, privilege/context anomalies, and related application signals. It is especially valuable for catching **sudden regressions, overlooked raw SQL paths, or post-deployment bugs**, though it is not a complete SQL injection detector.

Core principles:

1. **Read error codes accurately:** `42601` is a PostgreSQL syntax error; object resolution, privilege, data representation, and DB connectivity errors require separate categories. Error codes vary by vendor.
2. **Keep SQL source and data separate:** parameterize values, allowlist SQL identifiers, validate permissions, and restrict DB privileges. Monitoring does not replace sink-level prevention.
3. **Observe query shapes in context:** app-owned template IDs, trace correlation, deploy/schema-change timelines, and DB query statistics are complementary inputs, not absolute proof.
4. **Protect telemetry data:** never log raw SQL/parameters or PII-laden error messages by default; use structured events and bounded metric labels.
5. **Alert on rate, volume, baselines, and multi-signal context:** avoid inferring attacks from a single parser error, yet never ignore privilege anomalies or unauthorized access just because syntax error rates are low.
6. **Address blind spots:** parse errors may bypass query stats, stored procedures can hide inner SQL, shared DB logins obscure user identities, and sampling can drop traces.
7. **Triage and verify impact:** rely on source-to-sink reviews, DB privileges, actual state, and regression tests in isolated environments.

**Remember:** *Syntactically invalid SQL is a signal, not a verdict; syntactically valid SQL is not proof of safety.* Durable injection defense combines **safe query construction, authorization, least privilege, context-aware monitoring, and evidence-based response processes**.
