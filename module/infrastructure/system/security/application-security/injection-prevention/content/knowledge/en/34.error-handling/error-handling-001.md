# Do Not Expose SQL Errors

## Learning Objectives

After this lesson, you can:

- Recognize **SQL error disclosure** when errors from a database, driver, ORM, or query builder are reflected through HTTP/JSON, GraphQL, gRPC, logs, or other error paths.
- Explain why SQL error messages can contain **table/column names, constraints/indexes, SQL text, bind values, source paths, host/connection metadata**, and clues about data structure.
- Distinguish **preventing SQL injection** from **not exposing SQL errors**: prepared statements protect the data/syntax boundary; the error boundary enforces the diagnostic information boundary.
- Design a **public error contract** with stable error codes, appropriate HTTP statuses, safe descriptions, and a correlation ID; never copy raw exception fields into the response.
- Classify errors that can be mapped to known domain errors, such as unique constraint, foreign key, or invalid state; unknown errors must **fail closed** with a generic response.
- Understand the role of **SQLSTATE**, driver codes, and ORM error categories; avoid equating a single SQLSTATE code with one public message across every endpoint.
- Handle deadlocks, serialization failures, timeouts, and connection failures according to retry/idempotency policies instead of exposing the query or falsely reporting success.
- Write examples using PostgreSQL/Node.js `pg`, Python `psycopg`, SQLAlchemy, Java JDBC/Spring, and Prisma; test SQL errors end-to-end through an API.
- Distinguish client-facing errors from internal diagnostics, and verify logging, tracing, redaction, least privilege, authorization, and account enumeration.

This lesson belongs to the **Error handling** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—along with parameterization, output encoding, testing, and context-specific defenses. Here, the boundary to control is **SQL parser/driver exception → application → caller-readable output**. There are no additional requirements in `SPECIAL_NOTE`.

## 1. A Database Error Is Not a User-Facing Message

An invoice lookup endpoint:

~~~http
GET /api/invoices/inv_123
Authorization: Bearer [fake-token]
~~~

When the repository fails, the API must not return:

~~~json
{
  "error": "QueryFailedError",
  "message": "column invoices.internal_approval_status does not exist",
  "query": "SELECT * FROM invoices WHERE tenant_id = $1 AND id = $2",
  "parameters": ["tenant-alpha", "inv_123"],
  "table": "invoices",
  "column": "internal_approval_status",
  "stack": "at InvoiceRepository.find (.../src/db/invoice.ts:74)"
}
~~~

That message may be useful for **internal debugging**, but the caller does not need to know table/column names, tenant conditions, query text, parameters, or source files.

A safer public response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_7dc24f
~~~

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Unable to process the request at this time.",
  "requestId": "req_7dc24f"
}
~~~

**The goal is not to hide every error**, but to disclose only information the client is permitted to know and can act upon. Unexpected system errors must be handled with a generic message, while details remain in controlled telemetry.

## 2. What Is SQL Error Disclosure?

**SQL error disclosure** occurs when information generated from **query syntax, database schema, execution plan/driver, constraints, or parameter data** crosses a trust boundary to a caller who should not see it.

Examples of exposure paths:

- `catch (error) { return error.message; }` in a REST controller.
- A GraphQL resolver throws `QueryFailedError` directly, and the formatter keeps `originalError` or `extensions`.
- A web framework has debug stack traces enabled in production.
- gRPC status details contain raw SQL, which an API gateway converts into JSON.
- A logging/debug endpoint exposes the entire error object publicly.
- An ORM serializes `sql`, `parameters`, `parent`, `original`, or `cause` properties.
- A proxy/API gateway reflects detailed upstream error responses.

SQL injection does not need to exist for disclosure to happen. A migration missing a column or a legitimate constraint violation can also expose backend structure.

## 3. Data Flow: From SQL Exception to Public Output

~~~mermaid
flowchart TD
  R["Request / principal / resource ID"] --> V["Validate input + authorize"]
  V --> Q["Repository: parameterized SQL"]
  Q --> DB["Driver + database"]
  DB --> E{"Success?"}
  E -->|"Yes"| D["Approved response data"]
  E -->|"No"| X["Exception: SQLSTATE, message, query, params, cause"]
  X --> C["Classify by operation and known condition"]
  C --> P["Build public error DTO from allowlist"]
  C --> L["Restricted structured telemetry"]
  P --> H["HTTP/GraphQL/gRPC public response"]
  X -. "Do not copy raw object" .-> H
~~~

There are two independent paths from an exception:

1. **Public path:** HTTP status, business code, publishable message, request ID.
2. **Internal diagnostic path:** category, operation ID, correlation, latency, and allowlisted/sanitized information.

Do not allow a `debug`, `details`, or `meta` field to carry arbitrary properties of the exception around the public DTO construction step.

## 4. What Can a SQL Error Contain?

| Property or Content | Example | Risk |
| --- | --- | --- |
| SQL text | `SELECT ... FROM invoices ...` | Exposes tables, joins, permission conditions |
| Bind values | Email, tenant, token, transaction ID | PII/secrets and private data |
| Table/schema name | `private.invoice_items` | Exposes data model |
| Column name | `internal_risk_score` | Exposes unpublished fields |
| Constraint/index | `users_email_key` | Exposes uniqueness, relationships, and workflows |
| SQLSTATE/vendor code | `23505`, other driver errors | Provides internal error signals for inference |
| Data value in detail | `Key (email)=(...) exists` | Can leak data existence |
| Source location | `src/repositories/invoice.ts:74` | Exposes code structure |
| Database host/port | `db-internal:5432` | Exposes topology |
| Connection string | URI with user/password | Can expose credentials |
| Stack/cause chain | Driver → ORM → service | Exposes internals via nested properties |
| Timing/retry details | Deadlock, lock wait, host failover | Can aid inference/abuse |

**Do not confuse a SQL error with just a `message` string.** An object may contain non-enumerable fields, a nested cause, ORM metadata, or debug extensions automatically added by a framework.

## 5. Injection Prevention and SQL Error Masking Are Separate Layers

Unsafe query example:

~~~js
// UNSAFE: raw ID becomes SQL source.
const sql = "SELECT * FROM invoices WHERE id = '" + id + "'";
const result = await db.query(sql);
~~~

If the application only hides SQL errors, an attacker can still alter query logic or cause other side effects. Not seeing a syntax error **does not prove the query is safe**.

Correct approach:

~~~js
const result = await db.query(
  "SELECT id, status FROM invoices WHERE tenant_id = $1 AND id = $2",
  [trustedTenantId, validatedInvoiceId]
);
~~~

Error handling is still required: when a DB times out or a table is missing, the driver may attach the query string and bind values to the exception. Therefore:

- **Prepared statements/parameter binding**: stop data from becoming SQL syntax.
- **Tenant/owner/ACL predicates**: enforce which rows the caller may read or modify.
- **Safe error mapper**: do not reflect the query, driver details, or stack trace in public responses.
- **Least-privilege DB role**: reduce impact when a code path still has a bug.

Do not use "not exposing SQL errors" to cover up unfixed SQL injection.

## 6. Error-Based SQL Injection and Error Disclosure

In some vulnerable systems, the database can produce different error messages depending on expressions, data types, or query structure. If the application outputs the raw message externally, an attacker may receive **more detailed** signals about the backend and data than in normal responses.

Yet even when messages are obscured:

- SQL injection can still work through returned data results.
- Status or timing differences can create side channels.
- A query can still affect data even if the response returns a generic error.
- Other paths such as logs, exports, or caches can still leak information.

Defense prioritizes **eliminating injection at query construction**; error masking reduces information exposure and the usefulness of certain feedback channels, not execution itself.

There is no need to test exploit payloads against unauthorized systems to verify this: reviewing the query boundary and writing tests using fake sentinels/queries are sufficient for foundational practice.

## 7. PostgreSQL SQLSTATE: A Structured Signal, Not a Public Message

PostgreSQL reports many errors using **SQLSTATE**, a 5-character code classifying SQL errors. Common examples:

| SQLSTATE | Situation Group | Handling Meaning |
| --- | --- | --- |
| `23505` | Unique violation | May be a business conflict; check constraint/action |
| `23503` | Foreign-key violation | May be an invalid resource reference or integrity issue |
| `23502` | Not-null violation | May be an app/schema bug or input missing validation |
| `23514` | Check violation | May relate to a domain rule or migration |
| `22001` | String data right truncation | Input too long or schema mismatch |
| `22P02` | Invalid text representation | ID/value has invalid format |
| `40001` | Serialization failure | Entire transaction can be retried per policy |
| `40P01` | Deadlock detected | Can perform bounded retry |
| `57014` | Query canceled | May be due to timeout/cancel; identify the source |
| `42501` | Insufficient privilege | Database role/permission config; not automatically HTTP 403 |
| `08006` | Connection failure | Dependency condition, not a client error |

These names/codes are PostgreSQL examples and **do not carry over identically to MySQL, SQL Server, or ORMs by default**. Libraries may wrap them into different types.

**SQLSTATE helps decide the internal handling branch**, but the same `23505` could be a public slug conflict or a sensitive email uniqueness check. Therefore, the error mapper must combine **operation context and data sensitivity policy**, not just the code.

## 8. Avoid Relying on Driver Message Text

A fragile and dangerous snippet:

~~~js
if (error.message.includes("duplicate key")) {
  return res.status(409).json({
    message: error.message
  });
}
~~~

It has three problems:

1. The driver can change wording across versions, locales, or DB vendors.
2. `message` may include the constraint name, email, or conflicting value.
3. A single business operation may have multiple unique constraints with different sensitivity levels.

Correct direction:

~~~text
Repository operation ID + structured driver code
              ↓
Expected domain condition?
              ↓
Reviewed public business error code
              ↓
Known message without raw DB details
~~~

For errors that do not match a reviewed case, choose a generic internal error and record an internal event. Do not try to use regexes to strip SQL keywords from text and return the remainder.

## 9. 4xx and 5xx Errors Must Reflect Their True Nature

| Situation | Typical Appropriate HTTP Status | Condition |
| --- | --- | --- |
| Malformed JSON request | `400 Bad Request` | Parser error, do not leak raw body |
| Input fails schema | `400` or `422` | Agreed API contract |
| Missing authentication | `401 Unauthorized` | Do not include auth backend details |
| Unauthorized | `403` or `404` | Consider anti-enumeration policy |
| Resource not found | `404 Not Found` | Do not leak other ownership/tenant |
| Intentional business conflict | `409 Conflict` | Do not leak sensitive values/constraints |
| Unexpected SQL/ORM failure | `500 Internal Server Error` | Generic server error |
| Dependency/database temporarily down | `503`/`502`/`504` depending on architecture | Do not expose internal host/topology |
| Rate limit | `429 Too Many Requests` | May include `Retry-After` per contract |

Seeing `23505` does not automatically mean `409`, `42501` does not mean `403`, and a timeout does not automatically mean `504`. HTTP status expresses **API semantics to the client**, whereas a database error is an **internal condition** that must be interpreted per operation.

## 10. Public Error Contract: Only Approved Fields

An error envelope:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process the request at this time.",
  "requestId": "req_7dc24f"
}
~~~

With validation, it may include:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Request data is invalid.",
  "fieldErrors": [
    {
      "field": "displayName",
      "code": "TOO_LONG"
    }
  ],
  "requestId": "req_7dc24f"
}
~~~

Rules:

- `code` is an **API-owned constant**, not a raw vendor error code.
- `message`/`detail` is a reviewed string, not copied from `error.message`.
- `fieldErrors` only contains field names **published in the request schema**.
- `requestId` is server-generated or validated from a trusted gateway; it must not carry PII.
- Do not create `details: error`, `debug: error.stack`, or `original: error.cause`.
- If the API supports localization, translated messages come from a public catalog, never by substituting raw DB messages.

This is **default-deny serialization**: construct only the required public properties.

## 11. RFC 9457 Problem Details for SQL Errors After Classification

If the API uses **Problem Details for HTTP APIs (RFC 9457)**, it can return:

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Unable to complete the request at this time.",
  "requestId": "req_7dc24f"
}
~~~

For a known business conflict:

~~~json
{
  "type": "https://api.example.test/problems/slug-conflict",
  "title": "Slug already in use",
  "status": 409,
  "detail": "Please choose another slug.",
  "code": "SLUG_ALREADY_IN_USE",
  "requestId": "req_a92e11"
}
~~~

`type` is the problem type identifier; `title`/`status`/`detail` must fit the contract. `requestId` and `code` are extension members. Only use documentation URLs **controlled by the API**.

**Problem Details does not automatically mask SQL**: if `detail` is the raw driver error, the response still leaks its contents. Security comes from the **mapper and public data structure**, not the JSON format itself.

## 12. Known Domain Errors Must Come From a Trusted Source

A `ValidationError` created by code with a **fixed error code** can be mapped to a 4xx error. However, if a developer writes:

~~~js
throw new PublicError("INVALID_INPUT", error.message);
~~~

then even though the error class is named "Public", the raw driver message is still exposed.

A safe domain error:

~~~js
class DomainError extends Error {
  constructor(publicCode) {
    super(publicCode);
    this.publicCode = publicCode;
  }
}

// Identify the condition using operation context + DB structured code.
throw new DomainError("SLUG_ALREADY_IN_USE");
~~~

For domain errors:

1. The constructor does not accept free-form public detail from a driver.
2. Only allow codes from a predefined registry.
3. Codes are only created when the business condition can be confirmed.
4. Do not attach raw params/SQL to an object that will be serialized externally.
5. If the original exception must be kept for investigation, store it in an internal **non-serialized** `cause`.

**Do not automatically trust every error carrying a specific class name or `extensions.code`** if multiple plugins or layers can construct them.

## 13. Unique Violation (`23505`): Map Only for the Exact Operation

Suppose a user creates a slug for a public page:

~~~sql
INSERT INTO public_pages (tenant_id, slug, title)
VALUES ($1, $2, $3);
~~~

If uniqueness of `(tenant_id, slug)` is part of the contract, `409` with `SLUG_ALREADY_IN_USE` can be returned, **but only when** it is certain which constraint was violated.

Handling model:

~~~text
Operation: publicPages.create
SQLSTATE: 23505
Constraint: uq_public_pages_tenant_slug (server-side allowlist)
        ↓
DomainError: SLUG_ALREADY_IN_USE
        ↓
HTTP 409 + server-defined message
~~~

Avoid:

~~~json
{
  "message": "duplicate key violates unique constraint uq_public_pages_tenant_slug",
  "detail": "Key (tenant_id, slug)=(tenant-a, summer) already exists"
}
~~~

The `constraint` field in the error is **internal correlation metadata** and must not be copied into public JSON. If there are multiple unique constraints on the same table or the error comes from another statement, do not assume `23505` is always a slug conflict.

Note: uniqueness must be enforced by the database via an index/constraint; application-side **check-then-insert** still suffers from race conditions under concurrent requests. Handling `23505` for a known slug case can be a normal part of the workflow.

## 14. Unique Violations Can Leak Account Existence

For a signup API, the database may have a unique index on email. If the direct response is:

~~~json
{
  "code": "EMAIL_ALREADY_EXISTS",
  "message": "An account already exists for person@example.test"
}
~~~

then the API can let outsiders probe which emails are registered. This is **account enumeration**; the query may already be properly parameterized, yet the error message still creates a privacy issue.

Options depending on the product:

- Signup or password reset uses a generic message that does not disclose account status.
- Send private instructions through a verified email channel.
- Only disclose existence to a user/role truly authorized to view it.
- Apply rate limiting, abuse detection, and probing monitoring.
- Consider response status, body size, and timing differences as well.

There is no universal rule forcing every API to hide every conflict. For example, a public slug may require `SLUG_ALREADY_IN_USE`, whereas an unverified email is usually more sensitive. **Error policy must match the sensitivity of the resource**.

## 15. Foreign-Key Violations (`23503`) Are Not Always User Errors

A command creating an invoice line:

~~~sql
INSERT INTO invoice_lines (invoice_id, product_id, quantity)
VALUES ($1, $2, $3);
~~~

If `product_id` does not exist, a foreign key can raise an error. However, returning raw driver details externally is inappropriate.

Different situations:

1. User selects a nonexistent product ID: may return `INVALID_PRODUCT` or `NOT_FOUND` if the caller is permitted to know.
2. Product exists but belongs to another tenant: must **not disclose unauthorized existence**.
3. Database hits a foreign-key error due to a bug/migration: may be `500`, not an invalid user request.
4. A deletion is blocked by an FK: may be a business conflict if the workflow exposes that condition.

Protections:

- Validate ID format and tenant/resource relationship before mutation.
- Keep FKs in the database as the final integrity barrier.
- Map `23503` only according to the **specific repository operation and policy**.
- Avoid exposing constraint names or key values in `detail`.
- When errors arise from race conditions, classify them according to the defined contract rather than turning every `23503` into HTTP `400`.

## 16. Not-Null, Check, Length, and Type Errors

Examples:

| PostgreSQL Code | Situation | Responsibility |
| --- | --- | --- |
| `23502` | NOT NULL violated | Validation/schema or internal mapping bug |
| `23514` | CHECK violated | May be a domain rule or bug |
| `22001` | Text longer than column limit | Check max length before DB |
| `22P02` | Invalid type representation | Parse/validate typed ID before query |

Do not return:

~~~text
value too long for type character varying(64)
null value in column "admin_approval_code" violates not-null constraint
invalid input syntax for type uuid: "..."
~~~

If the API schema specifies `displayName` up to 64 characters, the validator can return:

~~~json
{
  "code": "VALIDATION_ERROR",
  "fieldErrors": [
    {"field": "displayName", "code": "TOO_LONG"}
  ]
}
~~~

**Do not wait for the database to fail** and translate raw SQL messages into `fieldErrors`. Published fields are `displayName` as defined by the API schema, not DB column names that may differ or be sensitive.

If `23502` occurs on a server-managed column, it is usually an application or migration bug, so return a generic `500` rather than blaming the user.

## 17. Serialization Failures (`40001`) Require Retrying the Entire Transaction

In PostgreSQL, `40001` can appear when a transaction is aborted to preserve isolation/serialization semantics. This is not a syntax error and is unsuitable for returning SQL details to the client.

Principles:

- Only retry **operations identified as retry-safe**.
- Retry **the entire transaction** from the beginning, not just the last statement.
- Cap the number of attempts and use appropriate backoff and jitter.
- Do not send emails/payments/webhooks before commit and then retry the transaction, as that can duplicate side effects.
- For external side effects, use outbox/idempotency keys or another consistency strategy.
- When the retry budget is exhausted, return a transient error per the public API contract without leaking SQLSTATE or the query.
- Track retry rate metrics to detect contention instead of hiding every failure as "success".

Even if the caller is authorized to perform the action, that does not guarantee infinite transaction retries are safe; **business semantics** must be evaluated.

## 18. Deadlocks (`40P01`) and Bounded Retries

Deadlocks generally involve lock acquisition order or concurrency between transactions. The database may raise an error to roll back one transaction.

Do not send:

~~~json
{
  "message": "deadlock detected",
  "detail": "Process 12 waits for ShareLock on transaction...",
  "sql": "UPDATE invoices SET ..."
}
~~~

Instead:

1. Roll back the failed transaction.
2. If the action is idempotent/retry-safe, retry the entire transaction with a bounded limit.
3. If the error persists, return a temporary public error and `requestId`.
4. In restricted telemetry, record `operationId`, `errorCategory=DB_DEADLOCK`, `attempts`, and `latency`.
5. Investigate lock acquisition order, transaction duration, and index access patterns.
6. Do not place `transaction retry` in generic error middleware after external side effects have already occurred.

**Retry is an operational/transaction policy**, not a way to hide raw SQL errors behind an infinite loop.

## 19. Query Canceled (`57014`) and Timeouts

`57014` can relate to query cancellation, such as `statement_timeout`, a cancel request, or a system cancellation policy. Do not infer from this code alone that the response must be `504`.

Cases:

- Client canceled the request: there may no longer be a channel to send a response.
- API sets a query timeout to protect resources: may return generic `503`/`500` depending on contract.
- Gateway times out before the backend finishes: the gateway may generate `504`.
- Worker timeout: may require a queue retry/dead-letter policy.
- Error from an overly expensive query: requires query planning/indexing or workload limits.

Do not include the SQL statement, schema, or execution plan in the error body to explain why a timeout occurred. Operations teams can use **operation name, latency, DB metrics, and controlled query fingerprints** to optimize.

## 20. Connection Failures and Availability Errors

SQLSTATE class `08` covers connection-related errors; for instance, PostgreSQL `08006` is a connection failure. In some drivers, network errors occur **before the server returns a SQLSTATE**, so you cannot always rely on `error.code` having the same format.

Do not return:

~~~json
{
  "message": "Connection to db-prod-03.internal:5432 refused",
  "dsn": "postgresql://appuser:[secret]@db-prod-03.internal/app",
  "retryAddress": "db-prod-03.internal"
}
~~~

Handling approach:

- Separate database availability errors from validation/domain errors.
- Configure timeouts, circuit breakers, bounded retries, and backpressure where appropriate.
- Public messages should only state that the service is temporarily unavailable and suggest retrying if reasonable.
- Do not forward raw hostnames, usernames, DSNs, TLS details, or driver stacks to the API.
- In telemetry, classify dependency/operation and timing; restrict diagnostic channels containing real topology.
- Do not automatically retry non-idempotent POSTs without idempotency safeguards.

## 21. DB Insufficient Privilege (`42501`) Does Not Automatically Map to HTTP 403

An application using a least-privileged DB role may encounter:

~~~text
SQLSTATE=42501
permission denied for table internal_accounts
~~~

This is the **database connection's privilege**, not an authorization decision about the current user. If application logic determined the user is authorized yet the connection lacks `SELECT`, the error is likely an internal misconfiguration/bug.

Do not do this:

~~~js
if (error.code === "42501") {
  return res.status(403).json({message: error.message});
}
~~~

`403` for a user is only appropriate when **application authorization** confirms the principal is not allowed to perform the action. DB privileges and API permissions must be kept distinct. `42501` typically needs to be handled as an internal error—reviewing migrations, grants, and DB roles—rather than hastily widening DB permissions just to make the API stop failing.

## 22. Transaction Aborted State and Cascading Errors

In PostgreSQL, when a statement puts a transaction into an error state, subsequent statements in the same transaction continue to fail until rollback. Subsequent errors may have a code such as `25P02` (in failed SQL transaction).

Mistakes:

- Catching an exception and **continuing to execute queries in the failed transaction** without rolling back.
- Returning exception details from the second query when the root cause was the earlier statement.
- Retrying only a single statement while ignoring transaction state/locks.
- Emitting external events before commit, followed by a transaction rollback.
- Returning `200` because a handler swallowed the error even though the DB did not commit.

Requirements:

1. Define clear transaction boundaries.
2. Roll back the entire transaction on an unexpected DB error.
3. Classify the original cause for restricted telemetry.
4. Retry the entire unit of work if retry-safe.
5. Ensure the public status never reports success for a failed operation.
6. Test side effects and use a transactional outbox for sensitive workflows.

## 23. Parameterized SQL Can Still Raise Errors Containing Data

A well-written query:

~~~js
const result = await db.query(
  `INSERT INTO public_pages (tenant_id, slug, title)
   VALUES ($1, $2, $3)
   RETURNING id`,
  [trustedTenantId, validatedSlug, validatedTitle]
);
~~~

It separates values from SQL syntax. However, the driver/ORM or a detailed constraint can still report an error containing:

~~~text
Key (tenant_id, slug)=(tenant-a, summer) already exists.
~~~

**Do not conclude that "once parameterized, error messages can be made public."** One purpose of database exceptions is to help developers inspect query/constraint state; that content is not designed for anonymous API clients.

Parameterization, field/tenant authorization, error mapping, and log redaction must be applied **together**.

## 24. Node.js `pg`: Classify by Code, Never Return the Raw Message

Repository error-handling example for creating a public slug. `pg` in Node.js can expose `code` and `constraint` fields on PostgreSQL errors.

~~~js
class ApiDomainError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

function classifyCreatePageDbError(error) {
  if (
    error?.code === "23505" &&
    error?.constraint === "uq_public_pages_tenant_slug"
  ) {
    return new ApiDomainError("SLUG_ALREADY_IN_USE");
  }

  return null; // No known business error condition matched.
}

async function createPublicPage(db, principal, input) {
  try {
    const result = await db.query(
      `INSERT INTO public_pages (tenant_id, slug, title)
       VALUES ($1, $2, $3)
       RETURNING id`,
      [principal.tenantId, input.slug, input.title]
    );
    return result.rows[0];
  } catch (error) {
    const domainError = classifyCreatePageDbError(error);

    if (domainError) {
      // Public mapper will use catalog messages, not DB details.
      throw domainError;
    }

    // Unknown exception goes to the generic internal-error handler.
    throw error;
  }
}
~~~

Mandatory conditions outside the snippet:

- Input `slug/title` is validated for type/length against the API schema.
- `principal.tenantId` is authenticated and authorized to create pages in that tenant.
- The constraint name in code is a **reviewed internal configuration**, not accepted from the client.
- Not every `23505` is a slug conflict.
- Do not log `error.detail`, `error.query`, or `error.parameters` by default.
- If the driver/ORM changes error shapes, add regression tests and **fail closed**.

**The public code set differs from driver metadata**. The public mapper must not return `error.code="23505"` as a default API contract.

## 25. Node.js: Central HTTP Error Middleware

Continuing the example:

~~~js
const crypto = require("node:crypto");

const PUBLIC_ERRORS = Object.freeze({
  SLUG_ALREADY_IN_USE: {
    status: 409,
    message: "Slug is already in use."
  },
  VALIDATION_ERROR: {
    status: 400,
    message: "Request data is invalid."
  },
  ACCESS_DENIED: {
    status: 403,
    message: "Permission denied for this request."
  }
});

function publicErrorDescriptor(error) {
  if (error instanceof ApiDomainError &&
      Object.hasOwn(PUBLIC_ERRORS, error.code)) {
    return {
      code: error.code,
      ...PUBLIC_ERRORS[error.code]
    };
  }

  return {
    code: "INTERNAL_ERROR",
    status: 500,
    message: "Unable to process the request at this time."
  };
}

function attachRequestId(req, res, next) {
  // Server-generated ID; do not reflect untrusted raw X-Request-ID.
  req.requestId = crypto.randomUUID();
  res.setHeader("X-Request-ID", req.requestId);
  next();
}

function apiErrorMiddleware(error, req, res, next) {
  const descriptor = publicErrorDescriptor(error);

  // Record only approved metadata; do not serialize raw error object.
  recordSafeFailure({
    requestId: req.requestId,
    operation: req.route?.path ?? "unknown-route",
    category: descriptor.code
  });

  if (res.headersSent) return next(error);

  res.setHeader("Cache-Control", "no-store");
  return res.status(descriptor.status).json({
    code: descriptor.code,
    message: descriptor.message,
    requestId: req.requestId
  });
}
~~~

`recordSafeFailure` is a telemetry function that must be implemented; route middleware also needs to attach the principal from authentication middleware. In Express, **error middleware takes four parameters** and must be registered after routes. For asynchronous handlers, ensure errors are forwarded to the handler according to the framework version.

Do not expose `error.message`, `error.stack`, `error.detail`, `error.constraint`, `error.sql`, `error.parameters`, or `error.cause` in the response. If headers have already been sent, you cannot simply replace a streaming response with a new JSON error.

## 26. Python `psycopg`: Catch Errors by Type and Transaction Boundary

In `psycopg` 3, many PostgreSQL errors are represented as exception classes, with diagnostics accessible via `exc.diag`. Example handling a clearly identified slug conflict:

~~~python
import psycopg
from psycopg import errors

class DomainError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

def create_page(conn, tenant_id, slug, title):
    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public_pages
                      (tenant_id, slug, title)
                    VALUES (%s, %s, %s)
                    RETURNING id
                    """,
                    (tenant_id, slug, title),
                )
                return cur.fetchone()[0]
    except errors.UniqueViolation as exc:
        # Diagnostic metadata used only for internal classification.
        if exc.diag.constraint_name == "uq_public_pages_tenant_slug":
            raise DomainError("SLUG_ALREADY_IN_USE") from None

        # Other unique errors are not confirmed as public business cases.
        raise
~~~

Safety points:

- Do not send `str(exc)`, `repr(exc)`, or `exc.diag.message_detail` over HTTP.
- Map only **reviewed constraints** for the right operation.
- Do not print the exception chain into public JSON.
- The transaction context manager helps manage commit/rollback; verify the semantics of the actual connection and framework.
- `tenant_id` must be a **trusted scope**, not taken directly from client JSON.
- Validate `slug/title` and verify permissions before the operation.

If the error does not match a known constraint, the global error handler must return a generic `500` and log controlled metadata. For migration/schema errors, **do not silently convert them into validation errors**.

## 27. FastAPI: Handler Returning a New Public DTO

Illustrative example of an HTTP error boundary:

~~~python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from uuid import uuid4

app = FastAPI(debug=False)

PUBLIC_ERRORS = {
    "SLUG_ALREADY_IN_USE": (
        409,
        "Slug is already in use."
    ),
    "VALIDATION_ERROR": (
        400,
        "Request data is invalid."
    ),
}

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request.state.request_id = uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    status, message = PUBLIC_ERRORS.get(
        exc.code,
        (500, "Unable to process the request at this time.")
    )

    return JSONResponse(
        status_code=status,
        headers={"Cache-Control": "no-store"},
        content={
            "code": exc.code if exc.code in PUBLIC_ERRORS
                    else "INTERNAL_ERROR",
            "message": message,
            "requestId": request.state.request_id,
        },
    )

@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    # Can record category/operation/requestId in restricted telemetry.
    # Never return raw SQL, str(exc), repr(exc), or trace.
    return JSONResponse(
        status_code=500,
        headers={"Cache-Control": "no-store"},
        content={
            "code": "INTERNAL_ERROR",
            "message": "Unable to process the request at this time.",
            "requestId": getattr(
                request.state, "request_id", "unavailable"
            ),
        },
    )
~~~

This example assumes `DomainError` is defined as in Section 26. In production, authentication, request validation exceptions, `HTTPException`, dependency injection, and response validation need dedicated handlers; check the actual behavior of the ASGI server and middleware.

`debug=False` does not replace a mapper, because a route can still explicitly write `return {"detail": str(exc)}`. Testing must cover paths **before the controller**, such as JSON parse errors and authentication failures.

## 28. SQLAlchemy: `IntegrityError` Typically Wraps the DBAPI Exception

In SQLAlchemy, database errors can be wrapped into `sqlalchemy.exc.IntegrityError` or `DBAPIError` subtypes, holding `.orig` as the underlying DBAPI exception. Many wrappers also carry `.statement` and `.params`.

A service/repository pattern:

~~~python
from sqlalchemy.exc import IntegrityError

def create_public_page(session, tenant_id, slug, title):
    try:
        with session.begin():
            page = PublicPage(
                tenant_id=tenant_id,
                slug=slug,
                title=title,
            )
            session.add(page)
            session.flush()  # Force constraint check inside transaction.
            page_id = page.id
        return page_id
    except IntegrityError as exc:
        original = exc.orig

        if (
            getattr(original, "sqlstate", None) == "23505"
            and getattr(
                getattr(original, "diag", None),
                "constraint_name", None
            ) == "uq_public_pages_tenant_slug"
        ):
            raise DomainError("SLUG_ALREADY_IN_USE") from None

        raise
~~~

This snippet is intended for PostgreSQL/DBAPIs with compatible `sqlstate`/`diag` and assumes `PublicPage` is defined by the model. Some DBAPIs provide `pgcode`, `code`, or other fields; do not treat the example as an adapter compatible with every driver.

**Do not do this:**

~~~python
# UNSAFE with SQLAlchemy output.
return {
    "error": str(exc),
    "statement": exc.statement,
    "params": exc.params,
}
~~~

These fields can contain SQL text and sensitive data values. **Hide parameter formatting in SQLAlchemy logs**, and still use a public handler so error messages are not exposed.

## 29. Prisma: ORM Codes Are Not Default HTTP Codes

Prisma provides standardized ORM-level error codes; for example, `P2002` commonly represents a unique constraint failure. Still, proper mapping depends on the model/operation.

TypeScript example:

~~~ts
import { Prisma } from "@prisma/client";

class PublicDomainError extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

async function createPublicPage(
  prisma: PrismaClient,
  principal: Principal,
  input: { slug: string; title: string }
) {
  try {
    return await prisma.publicPage.create({
      data: {
        tenantId: principal.tenantId,
        slug: input.slug,
        title: input.title
      },
      select: {id: true, slug: true}
    });
  } catch (error: unknown) {
    if (
      error instanceof Prisma.PrismaClientKnownRequestError &&
      error.code === "P2002" &&
      isApprovedSlugConflict(error.meta)
    ) {
      throw new PublicDomainError("SLUG_ALREADY_IN_USE");
    }

    throw error;
  }
}
~~~

`PrismaClient`/`Principal` and `isApprovedSlugConflict` are types/functions that must be defined according to the actual schema/version; the helper must match **known model fields/unique constraints** reviewed in code rather than fragilely comparing raw metadata and exposing it publicly.

Do not serialize:

~~~js
res.status(500).json({
  code: error.code,
  meta: error.meta,
  message: error.message
});
~~~

`error.meta` or `message` can contain field/constraint names and SQL-adjacent internals. `P20xx` codes are ORM metadata, not a public error catalog safe for every endpoint.

## 30. Java JDBC: `SQLException` Should Not Be Serialized

In JDBC, `SQLException` provides members such as:

- `getSQLState()` — SQLSTATE code if provided by the driver.
- `getErrorCode()` — vendor-specific code.
- `getMessage()` — driver/server text.
- `getNextException()` and `getCause()` — exception chain.

A mapping approach in the service layer:

~~~java
import java.sql.SQLException;

public final class DbErrorClassifier {
    public static String classifyCreateSlug(SQLException ex) {
        if ("23505".equals(ex.getSQLState())) {
            // Still need to verify the exact constraint/operation via a
            // reviewed database-specific adapter.
            return "POTENTIAL_SLUG_CONFLICT";
        }
        return "UNEXPECTED_DB_ERROR";
    }
}
~~~

**Do not return `POTENTIAL_SLUG_CONFLICT` directly to the API as a business error**; it is only an internal state because SQLSTATE `23505` alone does not identify which constraint failed. If there is no reliable way to distinguish it, return a generic error and let the UI handle it per contract, or perform an authorized business check query inside a transaction if appropriate.

Do not use `ex.toString()` or strings concatenated from `getSQLState()`/`getMessage()` as the HTTP body.

## 31. Spring: Database Exception Translation Does Not Automatically Mask Responses

Spring can translate `SQLException` into exceptions in its data-access hierarchy, such as `DataIntegrityViolationException`, `DuplicateKeyException`, or `DataAccessException`, depending on the driver and translator.

An unsafe exception handler:

~~~java
// UNSAFE.
@ExceptionHandler(DataAccessException.class)
public ResponseEntity<String> error(DataAccessException e) {
    return ResponseEntity.status(500)
        .body(e.getMostSpecificCause().getMessage());
}
~~~

Better approach: repository/service layers classify known business cases, while unknown failures pass through a global handler:

~~~java
@RestControllerAdvice
public class PublicErrorAdvice {

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> unexpected(
        Exception exception,
        HttpServletRequest request
    ) {
        String requestId = (String) request.getAttribute("requestId");
        if (requestId == null) {
            requestId = "unavailable";
        }

        // safeTelemetry logs error category/requestId,
        // without outputting getMessage()/rootCause/SQL to the response.

        return ResponseEntity.status(500).body(
            Map.of(
                "code", "INTERNAL_ERROR",
                "message", "Unable to process the request.",
                "requestId", requestId
            )
        );
    }
}
~~~

This is a **structural snippet**; imports/framework setup and handlers for known domain/validation/auth exceptions must be added. Also check errors from Spring Security filters and the default error endpoint—they may sit outside `@RestControllerAdvice`.

Do not enable verbose stacktrace/message/binding-errors on public deployments. Default error attribute configuration varies across Spring Boot versions; inspect actual responses rather than relying on a single property name.

## 32. Differences Among PostgreSQL, MySQL, and SQL Server

Database management systems have distinct error codes and driver shapes:

- PostgreSQL: structured SQLSTATE and diagnostic fields.
- MySQL: vendor codes, SQLSTATE, and messages varying by server/driver; the same situation can have different codes from PostgreSQL.
- SQL Server: error numbers/severity/state and TDS/driver metadata; not identical to PostgreSQL SQLSTATE.
- SQLite: result/extended result codes depending on API; messages can include table/index names.
- ORMs: may wrap driver errors or define their own codes.

Do not write policy like:

~~~js
if (error.code === "23505") {
  // Handle every database and every ORM.
}
~~~

if the application runs across multiple DB vendors. Use per-database/driver adapters, corresponding unit tests, and **default-deny mapping**. What remains consistent across DBs is the **API-owned public error vocabulary**, not vendor codes.

## 33. Stored Procedures: Exceptions and `RAISE` Are Also an Output Boundary

A stored procedure can use exceptions/raises for business errors. In PostgreSQL, for example:

~~~sql
CREATE FUNCTION reserve_slot(p_slot_id uuid)
RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
  -- Actual business logic omitted.
  IF p_slot_id IS NULL THEN
    RAISE EXCEPTION USING
      ERRCODE = 'P0001',
      MESSAGE = 'slot_id must be provided';
  END IF;
END;
$$;
~~~

**Do not automatically treat messages raised by a procedure as safe public text.** A stored function may include internal data or be written for DBAs rather than clients. With dynamic SQL, procedure errors can even expose SQL source.

Options:

1. Have the stored function return a well-defined status/result code if appropriate for the use case.
2. Application verifies the caller/action and translates **known codes** into public domain errors.
3. Unexpected `RAISE EXCEPTION` errors are still masked into generic errors.
4. Do not let clients choose stored function names or SQL fragments from raw input.
5. Separately audit grants, `SECURITY DEFINER`, `search_path`, and least privilege.

**Not exposing SQL errors does not mean swallowing stored procedure errors and continuing the transaction**; handle rollback/state accurately.

## 34. GraphQL: `errors` Can Contain SQL Inside `extensions`

A failing GraphQL resolver can produce:

~~~json
{
  "data": {
    "invoice": null
  },
  "errors": [
    {
      "message": "relation internal_invoice does not exist",
      "path": ["invoice"],
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "sql": "SELECT * FROM internal_invoice"
      }
    }
  ]
}
~~~

Unlike REST, GraphQL execution can return partial `data` and `errors` simultaneously; the HTTP status depends on the GraphQL-over-HTTP transport and error type. However, **even when status is `200`**, `errors[].message`, `extensions`, `originalError`, and debug stacks are still public data if sent to the client.

An illustrative Apollo Server formatter approach:

~~~js
const SAFE_CODES = new Set([
  "BAD_USER_INPUT",
  "UNAUTHENTICATED",
  "FORBIDDEN",
  "NOT_FOUND"
]);

function formatPublicGraphqlError(formattedError) {
  const rawCode = formattedError.extensions?.code;
  const code = SAFE_CODES.has(rawCode)
    ? rawCode
    : "INTERNAL_SERVER_ERROR";

  const messages = {
    BAD_USER_INPUT: "Invalid data.",
    UNAUTHENTICATED: "Authentication required.",
    FORBIDDEN: "Access denied.",
    NOT_FOUND: "Resource not found.",
    INTERNAL_SERVER_ERROR: "Unable to process the request."
  };

  return {
    message: messages[code],
    extensions: {code}
  };
}
~~~

**Security limitation:** If resolvers/plugins are allowed to attach `extensions.code="BAD_USER_INPUT"` with sensitive details, a formatter that relies solely on the raw code may misclassify it. Production must trust **controlled domain error types**, preserve `path`/`locations` when required by the contract, and apply error masking appropriate to the framework version.

Do not copy `formattedError.extensions`, `originalError`, stack traces, or SQL queries verbatim into public JSON.

## 35. Gateway/gRPC: Errors Can Be Transformed a Second Time

In microservices:

~~~text
DB → Orders Service → gRPC/HTTP Service → API Gateway → Client
~~~

Service A may return `details` containing raw SQL; Service B/gateway then automatically sets `message=upstream.details`, exposing the query. Therefore:

- Each service boundary must separate **public domain status** from internal diagnostics.
- Do not send raw SQL in gRPC status details/trailers to untrusted consumers.
- Do not let the gateway copy `cause.message` or an uninspected upstream body into public responses.
- Avoid internal headers that reveal DB hostnames, driver info, or trace attributes.
- Use operation IDs/request IDs across services, but do not put secrets into trace propagation.
- For gateway timeouts, message/status/cache policy must be tested independently of the app handler.

**A service being called "internally" does not mean its error messages can be published verbatim.**

## 36. Structured Logging: Enough Observability Without Recording Raw Queries

A minimal event:

~~~json
{
  "requestId": "req_7dc24f",
  "operationId": "publicPages.create.v1",
  "errorCategory": "DB_UNEXPECTED_FAILURE",
  "dependency": "primary-database",
  "durationMs": 286,
  "attempt": 1
}
~~~

Log only **allowlisted fields**, instead of:

~~~js
// AVOID if the logger serializes the entire exception.
logger.error({error, requestBody, headers}, "db failed");
~~~

Some loggers have a special serializer for `Error` that automatically puts `message`, `stack`, and nested causes into logs. For telemetry that may be broadly accessible, you need:

- Operation IDs from code, not SQL text.
- Stable internal category codes (`DB_TIMEOUT`, `CONFLICT`, `UNEXPECTED`).
- Timing, retry attempts, correlation ID.
- Never log `Authorization`/`Cookie`/API keys/passwords.
- Do not record raw input/query params or tenant PII unnecessarily.
- If stack/query templates are needed, use a **restricted diagnostic channel** with retention, auditing, and redaction.
- Check collectors/exporters, not just the application logger.

**Not exposing SQL in the API while dumping all SQL and bind values into a broadly accessible dashboard is still a data leak.**

## 37. APM/Tracing: Inspect `db.statement` and SQL Attributes

Some observability agents collect DB statements, spans, query text, or connection metadata. These fields help with optimization but can contain:

- SQL literals or comments with user information.
- Bind values/credentials in certain drivers/configurations.
- Table names and internal DB structure.
- DB host/connection details.
- Query fragments concatenated from raw input in legacy code.

A safe policy:

1. Evaluate the **actual running agent/SDK**, rather than assuming every SQL statement is normalized.
2. Prefer **query fingerprints or application operation names** with data minimization.
3. Disable capturing sensitive bind parameters/SQL literals unless there is a justified need and policy.
4. Configure short retention and role-based access for restricted traces.
5. Apply redaction at both exporters/collectors and the observability backend.
6. Do not copy span attributes into public HTTP headers or GraphQL `extensions`.
7. Test fake canary strings in staging to confirm they are not accidentally recorded/exported.

SQL error disclosure applies to the **entire diagnostic data pipeline**, not just the `catch` block in a controller.

## 38. Authorization, RLS, and Error Messages: Do Not Reflect Unauthorized Information

A caller must not read another tenant's invoice. If a SQL query errors, the application must not return:

~~~json
{
  "message": "invoice inv_900 belongs to tenant-blue",
  "sql": "SELECT * FROM invoices WHERE id = 'inv_900'",
  "ownerUserId": "user-92"
}
~~~

Even without SQL injection, this is **information disclosure/authorization**. Error handling must not reveal which tenant a record belongs to, whether it exists, or its internal state if the caller is unauthorized.

With PostgreSQL Row-Level Security (RLS), roles/grants/policies can help restrict rows, but:

- RLS does not automatically filter driver error messages.
- A DB role with RLS-bypass privileges can still leak data if the repository is flawed.
- `tenantId` in the application context must be a trusted scope.
- Failing queries still must not output raw SQL/params to public responses.
- A `403`/`404` anti-enumeration policy must be defined at the business layer, not inferred from DB `42501`.

**Blocking SQL error disclosure does not solve BOLA/IDOR**; every resource access still requires proper authorization.

## 39. Response Status, Cache, Retry, and Public Information

A database error may prompt a user to retry, but public errors should not describe internal DB operations.

Example of a transient retryable error, if permitted by the API contract:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 30
X-Request-ID: req_7dc24f
~~~

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "The service is temporarily unavailable. Please try again.",
  "requestId": "req_7dc24f"
}
~~~

`Retry-After` is a protocol hint **decided by the API**, not a value copied from database wait times or internal failover schedules.

Important:

- Do not encourage retries for validation/authorization errors that cannot succeed without changing the request.
- For writes, only retry when an idempotency policy exists; avoid creating duplicate records or double-charging.
- Do not allow CDNs/shared proxies to cache errors containing user/tenant info; use appropriate cache directives.
- If an error occurs after streaming headers/body have begun, you cannot arbitrarily inject a brand-new JSON error into the stream.
- A generic `500` is information-safe but does not fully describe commit status; APIs need rules for handling **unknown outcomes** on critical transactions.

## 40. SQL Error Mapping Matrix: Do Not Map Mechanically by Code

| DB Signal | Application Context | Reference Public Outcome | Must Keep Internal |
| --- | --- | --- | --- |
| `23505` | Creating public slug, matching unique constraint | `409 SLUG_ALREADY_IN_USE` | Constraint name/duplicate value |
| `23505` | Sensitive email signup | Anti-enumeration appropriate message | Email existence/constraint |
| `23505` | Unexpected unique constraint | Generic `500` | Schema/migration details |
| `23503` | Invalid/invisible product ID | `400`/`404` per contract | FK name and unauthorized records |
| `23503` | Internal relation failure | Generic `500` | Schema integrity/debug |
| `23502` | Missing known public field | Validation error at API layer | DB column name |
| `23502` | Missing server-managed value | Generic `500` | Internal code bug |
| `23514` | Clearly declared domain rule | Domain/validation error if accurately mapped | Raw CHECK expression |
| `22001` | Public input exceeds limit | Validate before DB; safe field code | SQL type/column |
| `22P02` | Malformed typed ID | `400` if validated early | Raw SQL/type details |
| `40001` | Retry-safe transaction | Bounded retry; generic error if retries exhausted | Serialization internals |
| `40P01` | Deadlock | Bounded retry if appropriate | Lock graph/process IDs |
| `57014` | Server query canceled/timeout | Temporary failure per policy | Query text/timing internals |
| `08006` | Connection failure | Dependency unavailable | Host/DSN/TLS internals |
| `42501` | DB role missing GRANT | Generic internal error | Table/role permissions |
| `25P02` | Transaction already in failed state | Rollback, generic internal error | Original driver exception |
| Unknown | Any operation | Default `500`, `requestId` | Limited diagnostic metadata |

**A SQLSTATE code is a signal, not a complete authorization or HTTP response decision.** "Validation error at API layer" means **the API validates the schema before DB**; if the DB still returns an unexpected `23502`, do not coerce it into a user error just to avoid `500`.

## 41. Unit Test: Node.js Mapping Does Not Reflect Raw DB Errors

Using `node:test` and `node:assert/strict` with functions from Sections 24–25:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("known slug conflict maps to safe code", () => {
  const raw = Object.assign(new Error(
    'duplicate key value violates unique constraint'
  ), {
    code: "23505",
    constraint: "uq_public_pages_tenant_slug",
    detail: "Key (slug)=(secret-tenant-slug) already exists"
  });

  const mapped = classifyCreatePageDbError(raw);
  assert.ok(mapped instanceof ApiDomainError);
  assert.equal(mapped.code, "SLUG_ALREADY_IN_USE");

  const publicValue = publicErrorDescriptor(mapped);
  assert.deepEqual(publicValue, {
    code: "SLUG_ALREADY_IN_USE",
    status: 409,
    message: "Slug is already in use."
  });
});

test("does not map unique violation of another constraint", () => {
  const raw = Object.assign(new Error("internal info"), {
    code: "23505",
    constraint: "uq_users_private_email",
    detail: "Private email exists"
  });

  assert.equal(classifyCreatePageDbError(raw), null);
  assert.deepEqual(publicErrorDescriptor(raw), {
    code: "INTERNAL_ERROR",
    status: 500,
    message: "Unable to process the request at this time."
  });
});

test("DB permission error does not become API forbidden", () => {
  const raw = Object.assign(new Error(
    "permission denied for table secrets"
  ), {code: "42501"});

  const mapped = publicErrorDescriptor(raw);
  assert.equal(mapped.status, 500);
  assert.equal(mapped.message.includes("secrets"), false);
});

test("raw SQLSTATE and stack are absent from public DTO", () => {
  const raw = Object.assign(new Error(
    "SELECT * FROM private_table"
  ), {
    code: "57014",
    sql: "SELECT * FROM private_table",
    parameters: ["SECRET-TEST-TOKEN"]
  });

  const publicText = JSON.stringify(publicErrorDescriptor(raw));

  for (const secret of [
    "SELECT", "private_table", "SECRET-TEST-TOKEN",
    "57014", "parameters", "stack", "sql"
  ]) {
    assert.equal(publicText.includes(secret), false);
  }
});
~~~

These are **pure mapping tests**; they do not prove every HTTP code path, framework default response, or proxy is safe. Use fake test values, never production queries/credentials.

## 42. HTTP Integration Test: Injected DB Error Still Returns Safe JSON

A test seam:

~~~js
const request = require("supertest");
const test = require("node:test");
const assert = require("node:assert/strict");

// createApp({repository, recordSafeFailure}) is the project's
// app factory, with the real central error handler configured.

test("raw SQL exception does not leak through API response", async () => {
  const dbFailure = Object.assign(
    new Error("relation private_invoices does not exist"),
    {
      code: "42P01",
      query: "SELECT * FROM private_invoices WHERE email=$1",
      parameters: ["SECRET-TEST-TOKEN"],
      detail: "schema=internal",
      cause: new Error("db-private-host:5432")
    }
  );

  const app = createApp({
    repository: {
      findVisibleInvoice: async () => {throw dbFailure;}
    },
    recordSafeFailure: () => {}
  });

  const response = await request(app)
    .get("/api/invoices/inv_test");

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const entireResponse = JSON.stringify(response.body);
  for (const secret of [
    "SELECT", "private_invoices", "SECRET-TEST-TOKEN",
    "db-private-host", "schema=internal",
    "42P01", "cause", "stack"
  ]) {
    assert.equal(entireResponse.includes(secret), false);
  }
});
~~~

`createApp`/endpoint is a **hypothetical test factory** that needs integration into the project. Check response **headers** and server error serialization too, not just `response.body`. For streaming/gateways, test at the actual layer callers use.

If the app has authorized known business conflicts, add an integration test verifying the client receives `409` with a stable code **without the unique constraint name or duplicate value**.

## 43. Python Test: Underlying Exception Must Stay Out of the Response

With FastAPI/SQLAlchemy/psycopg, an equivalent test can use dependency overrides so the repository raises a controlled fake error.

Criteria to verify:

~~~text
Input request:
  GET /api/pages/private-id

Injected exception:
  message = "SELECT ... FROM internal_pages"
  sqlstate = "23505"
  constraint = "uq_private_users_email"
  params = ["SECRET-TEST-TOKEN"]
  cause = "db-internal:5432"

HTTP response:
  status = 500 (unknown internal error)
  body.code = INTERNAL_ERROR
  body.requestId = nonempty
  body does not contain SQL/params/constraint/host/stack
~~~

With FastAPI's `TestClient`, configure the test to **receive the HTTP response of an unhandled exception** (for example, `raise_server_exceptions=False` when using `TestClient` in versions that support it); if the test client simply re-raises the exception to the test runner, that is **not** proof the HTTP response was masked.

Test the following steps:

- JSON deserialization/validation before the route.
- Auth/security middleware.
- Exceptions in transaction management and dependency cleanup.
- Error handler of the framework/ASGI server.
- Responses sent through a reverse proxy in staging.
- Logs/traces do not record canary secrets outside policy.

## 44. Database Integration Test: Verify Real Transactions and Constraints

Mocking errors helps test serialization, but does not prove DB behavior. With an isolated test database:

1. Create fixtures with a known unique constraint and fake data.
2. Intentionally trigger a conflict inside a test transaction.
3. Verify the repository receives the expected structured code/constraint for the driver version.
4. Verify mapping to the public business error in the **exact operation**.
5. Trigger a different unique constraint and confirm it does **not** mis-map as a slug conflict.
6. Verify transaction rollback and no remaining partial writes.
7. If retrying `40001`/`40P01`, use a controlled test harness; do not attempt to induce deadlocks in production.
8. Verify retry metrics, idempotency, and no duplicate external side effects.
9. Test with a database role having **production-like privileges**, not only superuser/migration roles.
10. Verify JSON responses through the API gateway if applicable.

Do not try to provoke "real" errors by concatenating raw SQL from untrusted strings. Tests can use **fixtures and fixed statements** to trigger deterministic scenarios.

## 45. Controlling Debug Mode and Production Configuration

Places where SQL errors easily resurface:

- Framework "show detailed error" or verbose exception pages.
- ORM debug SQL logging and parameter logging.
- GraphQL `includeStacktraceInErrorResponses`/debug extensions.
- Background queue dashboards exposing serialized exceptions publicly.
- Admin support portals reflecting raw driver errors.
- API gateway/proxy default error templates.
- Sentry/APM/trace exporters capturing raw SQL/params without access control.
- Query builder exceptions with overly broad custom `toJSON()`.
- Frontend SDKs automatically displaying `error.response.debug`.

Verification workflow:

~~~text
Configuration review
     ↓
Staging with production-like settings
     ↓
Inject fake DB error with canary strings
     ↓
Inspect public HTTP/GraphQL/gRPC responses
     ↓
Inspect restricted logs/traces with approved access
     ↓
Confirm no metadata leakage or regressions
~~~

**Do not check only a single flag like `NODE_ENV=production`.** Negative integration tests are needed because a controller might still write `res.json(error)` regardless of framework debug mode.

## 46. When SQL Error Disclosure Is Detected: Response Procedure

If an application has already returned raw SQL messages/queries/params externally:

1. **Identify the affected boundary:** API endpoint, GraphQL field, gateway, debug page, or log endpoint?
2. **Assess the data:** only table/column names/SQL templates, or also PII, tokens, credentials, and bind values?
3. **Stop further exposure:** fix public handlers, remove raw exception serialization, disable verbose debug, fix proxy fallbacks.
4. **Review traces/CDN/logs:** was the error cached, stored, or forwarded outside policy?
5. **Handle credentials if needed:** rotate/revoke per incident response policy; do not treat fixing the response alone as sufficient.
6. **Check SQL injection/authorization in parallel:** query-exposing errors may indicate code also builds unsafe queries or lacks proper scoping.
7. **Fix root cause:** choose framework error mappers, repository exception adapters, and reviewed known business errors.
8. **Add tests:** canary raw SQL, nested `cause`, constraint names, account enumeration, and response headers.
9. **Audit similar endpoints:** ORMs/drivers/shared middleware on the same path may also be exposed.
10. **Update runbooks:** request ID, category, operation ID, and authorized diagnostic channels.

Do not place raw queries containing real data into public issue trackers. Share only approved, controlled evidence with the incident response team.

## 47. Scenarios for Self-Analysis

**Scenario A — An API returns PostgreSQL `error.message`.**

*Analysis:* May leak SQL, table/constraint names, data in details, or stack traces. Use a central mapper to construct a new public DTO.

**Scenario B — Prepared statements are correct, but the API returns `error.detail`.**

*Analysis:* Query binding prevents injection in value context, but does not stop disclosure through exceptions; an output boundary is needed.

**Scenario C — `23505` on email signup returns "Email already exists".**

*Analysis:* Risk of enumeration. Choose a response aligned with the threat model and verification channel.

**Scenario D — A `23505` on a public slug is mapped to `500`.**

*Analysis:* Still safe against disclosure, though UX may suffer; if the exact operation/constraint is known, it can be safely mapped to `409`.

**Scenario E — The DB role lacks `SELECT`, and the driver reports `42501`.**

*Analysis:* Do not turn this into user `403`; it is usually a DB permission/configuration defect requiring internal investigation.

**Scenario F — A transaction deadlocks, and the API retries infinitely.**

*Analysis:* Requires rollback, bounded retries with backoff, and idempotency. Do not expose lock details.

**Scenario G — GraphQL `errors[].extensions` contains raw SQL.**

*Analysis:* Even if HTTP status is `200`, the response still leaks the query. Apply `formatError`/error masking.

**Scenario H — An admin debug dashboard displays full SQL and bind values.**

*Analysis:* Still data exposure if dashboard permissions, retention, or ACLs are inadequate. Apply data minimization and restricted telemetry.

**Scenario I — The API returns `404` for another tenant, but an FK error names the record.**

*Analysis:* The error path can bypass privacy policy. Avoid raw FK/owner details and enforce resource permissions.

**Scenario J — A new ORM version changes `.orig`/`.meta`, causing the mapper to miss it.**

*Analysis:* Never fall back to returning the raw error; add regression tests and default-deny generic responses.

**Scenario K — The backend returns safe JSON, yet a CDN still caches an old error with a stack trace.**

*Analysis:* Check caches, gateway error pages, and incident cleanup—not only application code.

**Scenario L — A uniqueness check runs before insert, so `23505` "can never happen".**

*Analysis:* Concurrent requests can still trigger a uniqueness race. Database constraints are authoritative; handle known conflicts intentionally.

## 48. Code Review and Implementation Checklist

- [ ] Input values are parameterized; raw user data is not concatenated into SQL.
- [ ] Queries enforce tenant/owner/ACL scope; do not confuse authorization with injection prevention.
- [ ] Do not include `error.message`, `error.sql`, `error.query`, `error.params`, or `error.parameters` in public JSON.
- [ ] Do not expose SQLSTATE/vendor codes or constraint/index/table/column names by default.
- [ ] Do not serialize full exceptions/causes or ORM `parent`, `original`, `meta`, or `stack`.
- [ ] Maintain a public error catalog and **default-deny mapper**.
- [ ] Known business errors rely on operation + structured code + known constraint when appropriate.
- [ ] Do not automatically map `23505` to one message across all cases.
- [ ] Sensitive unique conflicts do not cause account/resource enumeration outside policy.
- [ ] Foreign-key/check/not-null/data errors are not turned into false-positive validation responses.
- [ ] Transaction failures roll back properly without continuing inside an aborted transaction.
- [ ] Serialization/deadlock retries are bounded and limited to retry-safe operations.
- [ ] Writes use idempotency/outbox if external side effects could be retried.
- [ ] Do not automatically map DB privilege errors to API authorization status codes.
- [ ] Connection timeout/availability errors do not reveal DSNs/hosts/topology.
- [ ] Logs/traces capture bounded operation ID, error category, request ID, and duration.
- [ ] Do not log raw SQL/bind values/tokens via default telemetry.
- [ ] Restricted diagnostics enforce access control, masking, retention, and auditing.
- [ ] API errors follow contract for HTTP status, public code, safe detail, and `requestId`.
- [ ] If using RFC 9457, extensions are also reviewed and sanitized.
- [ ] GraphQL `errors[].message/extensions` do not copy ORM/driver internals.
- [ ] gRPC/gateways/proxies do not reflect raw upstream errors.
- [ ] Framework debug settings, ORM SQL logging, and default error pages are actually verified.
- [ ] Error responses are not cached across principals/tenants.
- [ ] Unit tests cover known/unknown mapping and vendor version changes.
- [ ] Integration tests against a real database verify constraints/transaction behavior.
- [ ] Negative tests check response bodies/headers for canary SQL/secrets/hosts/stacks.
- [ ] Pre-controller paths, nested resolvers, and streaming errors are tested.
- [ ] Monitoring tracks error rates and retry saturation without exposing SQL.
- [ ] An incident runbook exists for cases where queries or credentials have leaked.

## 49. Key Takeaways

- **Not exposing SQL errors** is the principle of keeping database query, schema, driver, constraint, bind value, and stack information in **controlled diagnostic channels** rather than returning them directly in API errors.
- **SQLSTATE is an internal signal, not a public API contract.** Operation, constraint, and data sensitivity must be considered; unknown errors default to generic responses.
- **SQL injection prevention, authorization, and error masking are three distinct layers.** Prepared statements do not replace authorization, and error masking does not fix dangerous string-concatenated queries.
- **Constraint violations do not equal user errors:** a unique slug may become `409`, whereas a unique email can cause enumeration; DB privilege `42501` does not automatically mean user `403`.
- **Deadlocks, serialization failures, and timeouts require rollback, bounded retries, and idempotency policies**, not hiding errors via infinite retries or exposing lock/query internals.
- **Public responses are constructed from an allowlist of fields/codes; internal observability must enforce data minimization.** Correlation IDs enable debugging without leaking raw SQL.
- **Test at the public boundary**, covering REST, GraphQL, gateways, framework defaults, headers, logs, and traces—including errors occurring before the controller or after the response begins.
- A resilient architecture combines **parameterized queries + resource authorization + least-privilege DB roles + structured error classification + generic fallbacks + negative end-to-end tests**.
