# SQL Errors Without Exposing Schema

> **Chapter:** SQL injection  
> **Lesson:** SQL errors without exposing schema  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Explain why SQL errors can disclose table names, column names, constraints, query statements, and database configuration details.
2. Distinguish **SQL injection vulnerabilities** from **information disclosure via error messages**: hiding errors reduces leakage yet does not fix query concatenation flaws.
3. Identify leakage channels across HTTP, GraphQL, HTML, logs, APM, background jobs, and intermediate result systems.
4. Design an **error boundary** that keeps user-facing messages concise and stable while still providing correlation IDs for operations.
5. Use parameterized queries, database privilege controls, typed error handling, and safe observability.
6. Write tests verifying that failing inputs do not leak schemas, stack traces, raw SQL, sensitive parameters, or another tenant's data.

## 1. Meaning of "SQL Errors Without Exposing Schema"

A **schema** is the structural model of a database: tables, columns, data types, constraints, indexes, keys, and relationships between objects. In practice, a SQL error message can also leak information beyond the schema, such as:

- Full SQL statements, database names, schema names, or aliases.
- User parameter values, tokens, or secrets inadvertently logged alongside queries.
- Source code paths, stack traces, framework/driver names, and DBMS versions.
- Constraint details, unique keys, tables, or columns users are not supposed to know.
- Signals indicating existence of accounts, records, or sensitive resources via error codes and response timing.

The principle **"SQL errors without exposing schema"** requires applications never to return these internal details to unauthorized parties, even when a query fails.

Example of two response styles for the same internal error:

```text
UNSAFE — response sent to client:
HTTP/1.1 500 Internal Server Error
{
  "error": "SQLITE_ERROR: no such column: users.internal_notes",
  "query": "SELECT id, internal_notes FROM users WHERE ..."
}

SAFER — response sent to client:
HTTP/1.1 500 Internal Server Error
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Unable to process request.",
    "requestId": "e8d64f1bb1f24f4fa3a8d56db73c29da"
  }
}
```

The second response tells the user the request failed and provides a **request ID** for operations lookup, without exposing table/column structure or SQL statements. The format in this example is illustrative, not a mandatory standard for every API.

**Important:** Hiding error details is **reducing information disclosure**, not guaranteeing the application is free of SQL injection. If data is still concatenated into SQL statements, a SQLi flaw can exist even when responses only return "Internal error".

## 2. Why Can Error Messages Assist SQL Injection Exploitation?

In SQL injection, untrusted data is interpreted by the SQL parser as part of syntax rather than strictly as a value.

```python
# Unsafe: example to recognize the anti-pattern.
email = request.args.get("email", "")
query = "SELECT id, email FROM users WHERE email = '" + email + "'"
rows = connection.execute(query).fetchall()
```

If input makes the SQL string syntactically invalid, the database may emit diagnostic messages. Depending on the DBMS, driver, and configuration, errors can mention table names, columns, SQL snippets, or parser failure positions. If the application returns raw `str(error)` or stack traces to the client, that information crosses the boundary between server and user.

```mermaid
flowchart TD
    A[Untrusted input] --> B[Concatenate into SQL string]
    B --> C[Database parser / executor]
    C --> D{Execution outcome}
    D -->|Success| E[Data and query results]
    D -->|Error| F[Exception / SQL diagnostics]
    F --> G{Application error boundary}
    G -->|Return raw details| H[Leak schema / query / internals]
    G -->|Map public error| I[Safe message + request ID]
    I --> J[Protected operational logs]
```

Exposed details can assist an attacker:

1. **Technology fingerprinting:** error signatures differ across database engines and libraries.
2. **Structure inference:** table/column/constraint names suggest targets for follow-up queries.
3. **Understanding parser boundaries:** syntax position errors reveal where input was embedded.
4. **Distinguishing business states:** certain error types occur only when a record or constraint exists.
5. **Pinpointing dataflows:** stack traces and file paths reveal which API builds queries.

Not every error exposes a schema, and seeing a table name in an error does not automatically mean the entire database can be read. Actual severity must be judged on **what was truly disclosed, access permissions, and demonstrated exploitability**.

## 3. Types of Information Easily Leaked by Accident

| Diagnostic Category | Example Information That May Appear | Risk |
| --- | --- | --- |
| Syntax error | Parser failure position, nearby query fragment | Reveals how the application embeds input into SQL |
| Missing table or column | `no such table: account_secrets` | Exposes object names or data model |
| Constraint violation | `UNIQUE constraint failed: users.email` | Exposes table/column names, may suggest duplicate data |
| Type/cast error | `invalid input syntax for type integer` | Exposes data types or conversion paths |
| Foreign key violation | Relationship, table, or constraint names | Suggests links between entities |
| Access permissions | `permission denied for relation ...` | Exposes table names and database privilege scope |
| Connection/driver | Driver name, DB host, port, or TLS details | Aids infrastructure mapping |
| ORM framework | Raw SQL, bind parameter lists, model names | Reveals query building and sometimes sensitive values |
| Stack trace | Modules, source directories, functions, and code lines | Exposes implementation details |
| Logs/tracing | `db.statement` attributes, bind values, or request bodies | Broadens who can access sensitive info |

Actual error messages depend on the engine/driver. This table describes **information categories** for learners to recognize, rather than asserting every database returns the exact sample strings.

## 4. Two Distinct Boundaries: SQL Parser and Error Boundary

Two independent layers need protection:

### Boundary A — Data Must Never Become SQL Syntax

Use **parameterized queries**:

```python
email = request.args.get("email", "")

rows = connection.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,),
).fetchall()
```

The example uses the `?` placeholder for SQLite. Placeholder syntax differs across drivers. Input containing quotes or SQL keywords is passed as a **value**, leaving the `WHERE` structure intact.

### Boundary B — Internal Errors Must Never Become Public Data

When the database encounters real errors due to configuration, schema migrations, connectivity, or valid queries, the application must **translate internal exceptions into stable public error codes**:

```text
Database exception (may contain private details)
    ↓
Error classifier / safe error handler
    ↓
Public API: code + generic message + requestId
    ↓
Internal observability: event code, timestamp, endpoint, requestId
```

During incidents, query details, parameters, and stack traces should only be used in **controlled internal diagnostic channels**, after evaluating whether they may contain secrets. Never assume "internal logs" are always safe: logs may be copied into dashboards, webhooks, tickets, or broadly accessible support channels.

**Foundational rule:** Parameterization reduces injection risk; safe error handling reduces disclosure when errors occur. **Both** are required.

## 5. Preventing Leakage in HTTP Responses

### 5.1. Anti-Pattern: Returning Raw Exceptions

```python
# Flask/Python — unsafe example, strictly for recognition.
@app.get("/users-unsafe")
def users_unsafe():
    try:
        rows = connection.execute("SELECT id FROM users").fetchall()
        return {"items": rows}
    except Exception as exc:
        return {
            "error": str(exc),
            "debug": repr(exc),
        }, 500
```

Even when an error originates in server-side code, responses containing `str(exc)` and `repr(exc)` can reveal table/column names and implementation details. Some frameworks also have development/debug modes that automatically render error pages with tracebacks and other details.

### 5.2. Flask + SQLite Example: Safe Error Handling

```python
import sqlite3
import uuid
from contextlib import closing

from flask import Flask, g, jsonify, request

app = Flask(__name__)

@app.before_request
def assign_request_id():
    # Server-generated ID; do not log client-supplied IDs verbatim.
    g.request_id = uuid.uuid4().hex

@app.get("/users/search")
def search_user():
    # Assumes auth middleware already populated g.principal,
    # and the account is authorized to look up users in its own tenant.
    principal = g.principal

    email = request.args.get("email", "")
    if not isinstance(email, str) or not (1 <= len(email) <= 254):
        return jsonify({
            "error": {
                "code": "INVALID_INPUT",
                "message": "Invalid search parameter.",
                "requestId": g.request_id,
            }
        }), 400

    try:
        with closing(sqlite3.connect("app.db")) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """
                SELECT id, display_name
                FROM users
                WHERE tenant_id = ? AND email = ?
                """,
                (principal.tenant_id, email),
            ).fetchone()
    except sqlite3.Error:
        # Log only safe metadata; DO NOT log raw SQL,
        # exception strings, or user data.
        app.logger.error(
            "event=db_query_failed action=search_user request_id=%s",
            g.request_id,
        )
        return jsonify({
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Unable to process request.",
                "requestId": g.request_id,
            }
        }), 500

    if row is None:
        return jsonify({"error": {"code": "NOT_FOUND"}}), 404

    return jsonify({
        "id": row["id"],
        "displayName": row["display_name"],
    })
```

**Scope limits of this example:** `g.principal` must be set by authentication middleware in a real application; lookup permission and user existence must be governed by contract. Connecting to `app.db` only illustrates SQLite and does not represent a production database configuration. In some products, differing responses between "not found" and "forbidden" can allow **enumeration**; 404/403 policies and response payloads must match business rules.

Safety highlights of the example:

- **Never concatenates** `email` or `tenant_id` into SQL syntax.
- Does not return `str(exc)`, raw SQL, table names, or stack traces to clients on database errors.
- Provides a server-generated **request ID** to aid error correlation.
- Logs **event code + action + request ID**, avoiding sensitive values by default.
- Separates input validation errors (**400**) from unexpected database failures (**500**).

In real systems, use centralized error handlers or a shared service layer so individual routes do not format errors inconsistently. Never expose interactive debuggers/consoles in public environments.

## 6. Designing Public Error Codes and Classifying Exceptions

An API should provide a **stable error contract** independent of database structure.

| Issue Category | Typically Appropriate Public Response | What to Avoid |
| --- | --- | --- |
| Missing field or mistyped input | 400 or 422, stating only field/validation rule | Returning SQL parser errors instead of validation |
| Authorized object not found | 404 per policy | Exposing IDs/table names or confirming existence of unauthorized data |
| Unauthorized action | 403 or 404 per anti-enumeration policy | Exposing owner/tenant or internal reasons |
| Legitimate business conflict | 409 with generic message, when appropriate | Printing raw unique constraint errors and conflicting values |
| Over quota/rate limit | 429 when appropriate | Collapsing everything into one generic SQL error |
| Unexpected database error | 500 with brief message and correlation ID | SQL text, bind parameters, stack traces, table/column names |
| Dependency temporarily unavailable | 503 when policy treats this as readiness failure | Naming DB host/port, credentials, or failover config |

Do not force every database exception into 400, as that misleads clients and hides real operational incidents. Never decide HTTP status codes arbitrarily from exception wording; use **explicit error types and business contracts**.

### Special Case: UNIQUE Errors and Account Enumeration

During registration, if the database returns a constraint error naming `users.email`, the application must never forward the raw error. However, **even the message "This email is already registered"** can sometimes disclose protected information.

Policies may differ:

- In authenticated internal management operations, 409 with a generic conflict message may be appropriate.
- In public registration, password reset, or account recovery, uniform responses and rate limiting may be needed to reduce enumeration risk.
- If business needs require confirming duplicates, explicitly evaluate what data is permitted to be disclosed.

**Hiding schemas** and **preventing account existence inference** are related yet distinct goals.

## 7. Appropriate Detail Levels per Channel

| Channel | Content to Include | Content to Restrict |
| --- | --- | --- |
| User response | Stable error code, generic message, request ID | Raw SQL, params, exception text, stack traces, DB version |
| Ordinary application logs | Event code, operation, request ID, timestamp, status | Secrets, full request bodies, SQL with bind values, unnecessary PII |
| Traces/APM | Safe span names, classified error codes, durations, approved metadata | Raw statements or sensitive values in `db.statement` and attributes |
| Ops dashboards | Error rates, error counts, request IDs, service/endpoint | Details exceeding dashboard viewers' authorization |
| Restricted diagnostic channels | Minimal details needed for investigation under elevated privileges, after scrubbing/redaction | Publicly sharing raw dumps or copying secrets |
| Tickets/support | Request ID, impact description, error code, timestamp | Unreviewed SQL/traceback dumps |

A logger may be configured to automatically attach tracebacks, exception chains, or request attributes. Hence, **you cannot judge safety by looking at a single log statement**. Inspect formatters, logging middleware, ORM logging, APM instrumentation, and log forwarding policies.

## 8. Useful Logging Without Raw Schemas or Secrets

Hiding errors from clients does not mean turning off observability. Services need to detect error spikes, isolate endpoints, and correlate requests.

### 8.1. Stable Event Codes

Instead of logging raw exceptions:

```python
# Risky: exception text may contain table names/SQL/bind values.
logger.error("Database failed: %s", exc)
```

Log a structured event with bounded details:

```python
logger.error(
    "event=db_operation_failed operation=save_invoice request_id=%s",
    request_id,
)
```

Request IDs should be generated with sufficient unpredictability when used as lookup keys, and contain no personal data. If clients may supply correlation IDs, validate type/length/characters and never use untrusted values verbatim in sensitive systems; in the main example, the server proactively generates its own ID.

### 8.2. When Operations Need More Root Cause Detail

You can log **classified error codes**, an approved set of SQLSTATEs, or reviewed exception types, without automatically returning them to clients. SQLSTATE/driver error codes help observability, yet some codes reveal constraint types or internal operations; logging policies must define permitted scope.

If detailed tracebacks are necessary:

- Enable them only on **restricted-privilege channels** for approved cases.
- Apply sensitive-data filtering before output and verify how drivers/ORMs format exceptions.
- Enforce appropriate retention, access controls, encryption, and access auditing.
- Avoid sending full SQL bind values, tokens, passwords, health/financial data, or user payloads to default observability systems.

**Important note:** `logger.exception(...)` typically appends a traceback. In some stacks, exception messages or tracebacks can hold sensitive data. Never assume `logger.exception` is safe simply because logs are not shown over HTTP.

### 8.3. Reviewing SQL Logging Configuration

Some ORMs and frameworks have debug modes logging SQL statements and parameters. Settings equivalent to `echo=True` or "log bind parameters" (names vary by library) must be reviewed before production use.

Recommended practices:

- Keep debug logging **disabled by default in public environments**.
- Never log raw SQL containing user data or sensitive bind parameters.
- Use verified redaction mechanisms rather than relying solely on keyword blacklists.
- Never automatically forward sensitive records to third parties unless data policies permit it.

## 9. Frequently Overlooked SQL Error Channels

### 9.1. GraphQL

GraphQL can return errors in the `errors` field even with HTTP status 200. If resolvers let database exceptions bubble up to a framework configured to expose details, SQL schemas or stack traces can appear in `message`, `extensions`, or development metadata.

```json
{
  "data": null,
  "errors": [
    {
      "message": "Unable to process operation.",
      "extensions": {"code": "INTERNAL_ERROR", "requestId": "req-42"}
    }
  ]
}
```

The `req-42` example is illustrative. Check the error formatter/masking of the GraphQL framework in use and avoid placing raw exceptions into `extensions.originalError` or debug fields that might be returned externally.

### 9.2. HTML Error Pages and Templates

Error handler pages might embed `error.message` into HTML. Beyond stripping schema details, apply proper output encoding so untrusted details cannot become markup/XSS. Disable interactive debuggers in production.

### 9.3. REST and File Export Endpoints

Errors can surface in JSON, XML, CSV, PDF report exports, or partially streamed downloads. In streaming responses, exceptions occurring after headers are sent require defined failure behavior—never "handle" them by appending a stack trace to the end of the file.

### 9.4. Background Jobs and Message Queues

A worker running queries might save `str(exception)` into a job status table, push it to a dead-letter queue, or show it in a job-monitoring UI. If users can view job status, this is a **leakage path independent of the initial HTTP error**.

### 9.5. Reverse Proxies and Error Middleware

Errors can be converted by a framework into default HTML or handled by reverse proxy debug pages. Inspect **unhandled error paths** too, not just main handler logic.

### 9.6. Telemetry and Support Systems

Sentry/APM/tracing may automatically capture stack traces, database statements, user context, and headers. Sensitive data does not become public just by sitting in observability tools, yet viewer access can be broader than database operators. Define collection scopes, scrub before transmission, and enforce access controls.

## 10. Hiding Schemas Does Not Mean Hiding Every Error

A helpful API still needs to report **errors users can fix**, such as:

- `email` field mistyped or too long.
- ID list exceeding allowed bounds.
- `sort` parameter outside the list of options.
- An action disallowed by business policy.
- A business conflict permitted to be disclosed.

These errors should be **caught at the input validation / business logic layer**, rather than relying on database errors to infer the API contract. Public messages need not mention SQL column names, constraint names, tables, or failed queries.

```python
SORT_KEYS = {"name", "created"}

sort_key = request.args.get("sort", "created")
if sort_key not in SORT_KEYS:
    return {
        "error": {
            "code": "INVALID_SORT",
            "message": "Invalid sort value.",
        }
    }, 400
```

Letting the database receive an unchecked column name and return "unknown column" creates both injection risk and information leakage. It is far better to map selection keys to server-controlled constants before building the query.

## 11. Preventing Injection at the Source: Do Not Rely on Error Masking

### 11.1. Parameterized Queries

```python
account_id = request.args.get("id", "")
if not account_id.isdecimal():
    raise ValueError("Invalid id")

rows = connection.execute(
    "SELECT id, name FROM accounts WHERE id = ? AND tenant_id = ?",
    (int(account_id), principal.tenant_id),
).fetchall()
```

Data must be bound values, while tenant scope comes from verified context. Input checks and parameter binding are **complementary** controls, not substitutes for each other.

### 11.2. Dynamic SQL Identifiers: Use Allowlists

Column names, table names, or sort directions cannot act as value placeholders in many drivers. Map request selections:

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
column = SORT_COLUMNS.get(request.args.get("sort", "created"))
if column is None:
    raise ValueError("Invalid sort")

# Only server-side constants enter SQL syntax.
query = f"SELECT id, display_name FROM users ORDER BY {column}"
```

### 11.3. Least Privilege and Data Minimization

Use least-privilege database accounts. Accounts serving ordinary read queries should not hold administrative privileges, arbitrary access to secrets tables, or permission to invoke unnecessary database tasks. Queries should select only required columns and rows; results must enforce tenant/user authorization.

**Read-only privileges do not eliminate disclosure risk:** if an account can read tables with sensitive info, a logic flaw or injection can still leak data. Scope permissions strictly to actual needs.

## 12. Why Hiding Error-Based SQL Injection Alone Is Not Enough

An application can display zero SQL errors yet still have an injection vulnerability.

| Impact Type | Requires Exposed SQL Error? | Meaning |
| --- | --- | --- |
| Query returns too many rows | Not necessarily | `WHERE` condition altered, response still succeeds |
| True/false inference via response | No | Results, status, or response length may depend on secret data |
| Timing inference | No | Processing duration may differ by condition |
| External channel | No | Systems with network/file features can be abused within granted privileges |
| Errors displaying SQL structure | Yes, in specific cases | Diagnostic details guide attacks or leak internals |

Returning the same generic message never proves "no SQLi". Inspect **actual query construction**, access control, API behavior, and perform scoped testing. When testing timing differences, distinguish them from network latency and random load; run only under controlled conditions in authorized environments.

## 13. Handling Database Constraints Without Exposing Schema

Some database errors reflect valid business conditions, such as duplicate key creation or referencing a nonexistent object.

**Do not** forward constraint names verbatim into responses:

```text
UNIQUE constraint failed: customers.private_identity
FOREIGN KEY constraint failed: invoices.internal_owner
```

Instead, define **valid business flows** and map errors based on known operations or constraints **on the server**, rather than echoing raw error messages.

```python
# Pseudocode illustrating a business error contract.
try:
    repository.create_subscription(principal, input_data)
except KnownBusinessConflict:
    return {
        "error": {
            "code": "CONFLICT",
            "message": "Operation could not be completed due to a data conflict."
        }
    }, 409
except DatabaseUnexpectedError:
    return {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Unable to process request."
        }
    }, 500
```

In real implementations, the adapter/repository must translate specific driver exceptions into **controlled application error types**. Never catch every unexpected error as a business conflict; doing so masks bugs or broken migrations.

If using SQLSTATE/driver error codes for classification, consult official DBMS/driver documentation and test on the exact version in use. Never expose table or constraint names parsed from exceptions as public content.

## 14. Designing a Unified Error Boundary

In a multi-tier system, errors may pass through:

```text
HTTP / GraphQL / Job caller
          │
      Input schema
          │
   Business service
          │
Repository / ORM / SQL driver
          │
       Database
```

The error boundary should unify these rules:

1. **Catch and classify** internal exceptions at the proper boundary, never letting raw exceptions reach clients.
2. **Exclude debug details** from production responses; support public error codes and request IDs.
3. **Generate request IDs within trusted systems**; never blindly trust client-supplied IDs.
4. **Log safe operational events**, keeping raw SQL, bind values, and secrets out of default logs.
5. **Define distinct responses** for input errors, business errors, and database errors.
6. **Guard uncaught exceptions** using global handlers and secure framework settings.
7. **Restrict access to logs/traces**, retention, third-party forwarding, and personal data.
8. **Test real failure paths**, including errors after partial results are generated.

```mermaid
flowchart LR
    A[Database error] --> B[Repository adapter]
    B --> C[Application error classifier]
    C --> D[Public response: stable code + request ID]
    C --> E[Private event: request ID + operation + safe category]
    E --> F[Restricted observability]
```

In multi-service architectures, intermediate tiers must not simply copy a downstream tier's `message` upward. Establish inter-service error contracts so internal messages do not turn into public disclosures after multiple hops.

## 15. Testing SQL Errors Without Exposing Schema

Test exclusively in authorized environments with sample data. Create a mock schema with recognizable column/constraint names, such as `customers.private_flag`, then deliberately induce **controlled** errors at the test layer. Never use real data or perform unauthorized exploitation.

### Testing Matrix

| Scenario | How to Induce Test Condition | Expected Result |
| --- | --- | --- |
| Mistyped parameter | Send out-of-schema input | 400/422 with public validation message, no SQL text |
| Broken query from internal bug | Repository queries nonexistent column in fixture | Generic response, no table/column names |
| Unique key collision | Create duplicate data in test environment | No constraint name returned; conflict policy applied |
| Foreign key violation | Invalid reference data | Does not reveal relationship structure or unauthorized IDs |
| Database connection loss | Simulate unavailable dependency | Safe response; request ID; no host/password leaked |
| Value containing SQL syntax | `' OR '1'='1` in search field | Remains a parameter value; does not alter SQL |
| ORM exception | Driver mentions raw SQL or bind value | Does not appear in HTTP body, GraphQL errors, or UI |
| Default error page | Trigger uncaught exception at test endpoint | No interactive debugger/traceback in production config |
| Background job failure | Worker stores failure state | Job UI shows no SQL/stack trace/secrets |
| Logs/tracing | Trigger DB error and inspect observability | Safe event; no bind params or secrets outside policy |
| Tenant permission check | User A looks up B's ID | Returns no data or confirmation outside permissions |
| Differential responses | Compare error and not-found cases | Creates no side channel inferring sensitive data against policy |

### Testing the API with Flask Test Client

The example below assumes the test app has the `/users/search` route from earlier and a fixture able to trigger a database error:

```python
def test_database_error_does_not_leak_schema(client, force_db_failure):
    # force_db_failure swaps the test-layer adapter to raise
    # a DB exception containing a synthetic column name.
    force_db_failure("no such column: users.private_flag")

    response = client.get(
        "/users/search",
        query_string={"email": "alice@example.test"},
    )

    assert response.status_code == 500
    body = response.get_data(as_text=True).lower()
    assert "private_flag" not in body
    assert "select " not in body
    assert "traceback" not in body
    assert "sqlite" not in body
    assert response.json["error"]["code"] == "INTERNAL_ERROR"
    assert response.json["error"]["requestId"]

def test_sql_input_remains_data(client):
    response = client.get(
        "/users/search",
        query_string={"email": "' OR '1'='1"},
    )
    # Per test contract, string is not found; does not broaden results.
    assert response.status_code == 404
```

The `force_db_failure` fixture and caller principal are components to implement in a real project's test suite; this illustrates testing **security behavior**, not a standalone runnable snippet. Different frameworks format database errors differently, so test against the actual driver/ORM in use.

### Checking Logs and Traces

Beyond responses, check:

- Is a `request_id` or event code recorded for correlation?
- Do logs contain tokens, passwords, customer data, or SQL parameters?
- Do the ORM/driver automatically log SQL statements when debug is enabled?
- Does APM capture `db.statement` or sensitive exception attributes?
- Do dashboards and tickets automatically copy error stacks to broader-access locations?
- Does redaction run **before sending data to observability systems**?

**Do not rely only on single-keyword searches.** JSON escaping, multiline logs, truncated stack traces, or driver variants can leak data in alternate forms. Use tagged sample data to trace the entire path.

## 16. Response Process When Discovering Information-Leaking SQL Errors

1. **Identify the leakage channel**: HTTP, GraphQL, UI, logs, job status, APM, or exported files.
2. **Assess what actually leaked**: schema names, queries, bind parameters, sensitive info, secrets, or metadata only.
3. **Block unauthorized exposure** using an error boundary and disabling public debug mode—never merely hide messages with CSS.
4. **Find the deeper root cause**: is input concatenated into SQL, are raw queries/ORM fragments used, is authorization missing?
5. **Fix at the sink** with parameterized queries/allowlists and access control protection.
6. **Audit logs and telemetry** to see where data was stored or sent; trigger appropriate incident procedures if secrets leaked.
7. **Add regression tests** for expected errors, unexpected errors, and observability channels.
8. **Evaluate residual risk** for inference flaws or logic data exposure—never declare SQLi fixed just because errors are hidden.

If there is evidence that tokens or credentials leaked, follow incident response procedures and rotate secrets appropriately. Never paste raw secrets into test reports or tickets to "prove" leakage.

## 17. Misconceptions to Avoid

| Misconception | What Is Actually True |
| --- | --- |
| "Just turning off stack traces stops SQL injection." | SQLi happens when data alters SQL syntax; error masking does not fix query structure. |
| "If no table names appear, there is no leakage." | Query values, hosts, frameworks, constraints, and differential responses can also disclose info. |
| "All database errors must return 400." | Validation, business, and system errors must be classified per the API contract. |
| "Use `str(exc)` but rename the JSON field from `error` to `message`." | Exception content still leaks regardless of field name. |
| "Internal logs are always safe; we can print all SQL parameters." | Logs have broad readership and may forward to third parties; enforce bounds, redaction, and retention. |
| "`logger.exception` is always safe since it stays on the server." | Tracebacks and exception text can contain SQL, parameters, and secrets; govern strictly. |
| "Prepared statements eliminate all SQL errors." | Migrations, connectivity, permissions, constraints, and business errors can still occur. |
| "A generic error page prevents all side channels." | Results, timing, status codes, or content differences can still reveal info. |
| "With a read-only SQL user, authorization isn't needed." | Overly broad read access can still disclose sensitive data. |
| "Blocking `'` is enough to stop SQL errors." | SQL has many contexts; NoSQL and other injections have their own grammars. |
| "Hiding GraphQL errors means REST and workers are safe too." | Each channel has its own error handler and output path. |

## 18. Synthesis Scenario: Searching Invoices in a Multi-Tenant Application

A service looks up invoices by reference number:

1. **Input:** receives `reference` from request; API validates type and length.
2. **Query:** uses a prepared statement; `tenant_id` comes from the verified principal, never arbitrarily from query parameters.
3. **Read scope:** database account holds least privileges; query selects only fields meant to be returned.
4. **User errors:** invalid parameters return a generic validation code without naming database columns or SQL types.
5. **Unexpected database errors:** repository/classifier generates `INTERNAL_ERROR` and a request ID; never sends raw exceptions to clients.
6. **Observability:** emits only event code, operation, request ID, and approved metrics; detailed tracebacks stay strictly in controlled diagnostic channels if needed.
7. **Background tasks:** if invoice export fails, the status screen displays only the public error code, never worker stack traces.
8. **Testing:** deliberately induce missing-column errors, constraint errors, and search strings carrying SQL characters to verify responses expose no schema, logs expose no secrets, and queries do not change scope.

Here **one database error** can touch multiple boundaries: SQL parser, error handling, telemetry, and UI. Staying safe is not just masking one message line on one endpoint—it means preserving **confidentiality of internal diagnostics across every output channel**.

## 19. Key Takeaways

**SQL errors without exposing schema** requires protecting database diagnostics from unauthorized parties. Never return raw exceptions, stack traces, SQL statements, bind values, table/column/constraint names, or connection details in public responses. Use **stable error codes, appropriate messages, and request IDs**, while protecting logs/APM and error paths across GraphQL, workers, exported files, and middleware.

However, **hiding error messages is only one layer of defense**. Preventing SQL injection requires **parameterized queries**, **allowlists for dynamic syntax**, **pre-query validation**, **server-side authorization**, **least-privilege database permissions**, and **realistic behavioral testing**. The ultimate goal is keeping untrusted data from controlling SQL statements while preventing internal failures from inadvertently disclosing system structure and data.
