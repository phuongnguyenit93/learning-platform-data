# Exception Mapping

## Learning Objectives

After this lesson, you can:

- Explain **exception mapping** as translating errors from parsers, libraries, databases, infrastructure, or business logic into **API responses with stable semantics**, rather than merely renaming exceptions.
- Distinguish **validation failures, authentication failures, authorization failures, domain conflicts, dependency failures, transaction conflicts, and unexpected bugs**; choose appropriate HTTP/GraphQL/gRPC behaviors.
- Build a **public error catalog** with codes, statuses, titles, messages, retry guidance, and correlation IDs; never reflect SQL/NoSQL queries, stack traces, internal paths, secrets, tokens, or exception causes.
- Understand how to **map by error type + operation context + resource policy**, instead of inspecting `error.message` strings, trusting client-supplied `error.code`, or mapping every SQLSTATE error to one HTTP code.
- Apply **default-deny mapping** for unknown errors; avoid turning every error into `400` or catching exceptions to return fake successes.
- Design exception boundaries, wrapping/cause chains, transaction rollbacks, idempotent retries, cancellations, and timeouts.
- Implement examples in Node.js/TypeScript, Express, Python/FastAPI, SQLAlchemy, Java/Spring, GraphQL, and gRPC.
- Write unit/integration tests verifying **public responses, error logging, access controls, concurrency, caching, and error paths outside controllers**.
- Distinguish safe mapping from sink-level injection prevention: enforce SQL parameter binding, NoSQL operator allowlists, authorization, and contextual output handling **even when the API hides internal exceptions**.

This lesson belongs to the **Error handling** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; mitigations include parameterization, output encoding, testing, and context-specific defenses. **Exception mapping** sits at the boundary of **internal failure → external response**: it reduces detail leakage and helps clients handle errors, yet **never replaces** injection and authorization barriers at execution sinks. `SPECIAL_NOTE` was provided empty; there are no extra academic constraints.

## 1. Why Is Exception Mapping Needed?

Suppose a client calls:

~~~http
POST /api/reports
Content-Type: application/json
Authorization: Bearer [fake-token]

{"name":"Q4 Report","pageSize":20}
~~~

Within that single endpoint, any of these can occur:

- Unparseable JSON body.
- `pageSize` field has wrong type or exceeds limits.
- Expired session.
- User lacks permission to create reports in this workspace.
- Report name already exists per business rules.
- Repository hits a SQL unique violation or deadlock.
- PDF generation service is temporarily unresponsive.
- A bug triggers `TypeError`/`NullPointerException`.

If the API returns `exception.message` directly, clients have to guess framework/driver phrasing, and many branches will leak internal details.

**Exception mapping** provides a shared contract:

~~~json
{
  "code": "REPORT_NAME_CONFLICT",
  "message": "This report name is already in use in this workspace.",
  "requestId": "req_7f82c1"
}
~~~

Or for an unknown cause:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process the request at this time.",
  "requestId": "req_7f82c1"
}
~~~

Clients receive a **stable code and usable message**, while the server retains sufficient detail to investigate via the request ID.

## 2. Raw Exceptions Are Not API Contracts

Exceptions thrown by libraries can contain:

~~~text
type: QueryFailedError
code: 23505
constraint: uq_reports_workspace_name
detail: Key (workspace_id, name)=(w_12, Q4) already exists
sql: INSERT INTO reports ...
parameters: [...]
stack: src/repositories/ReportRepository.ts:83
cause: postgres driver error
~~~

These fields serve **internal diagnostics**. They must not automatically become the public JSON schema. An ORM upgrade can change `error.message` or `error.meta`; clients should never depend on those internals.

By contrast, error code `REPORT_NAME_CONFLICT` is part of the **public contract** intentionally maintained by the application across versions.

Separate the two objects:

~~~text
Internal exception:
  type + cause + diagnostic details + stack + driver codes

Public API problem:
  code + safe message + HTTP semantics + optional requestId
~~~

There is no requirement to serialize an entire internal exception merely because it was wrapped in a class named `ApiError`.

## 3. Trust Boundary Flow

~~~mermaid
flowchart TD
  A["Untrusted request / external event"] --> B["Parse + schema validation"]
  B --> C["Authentication + authorization"]
  C --> D["Business service"]
  D --> E["Repository / DB / third-party"]
  E --> F{"Success?"}
  F -->|"Yes"| OK["Approved result"]
  F -->|"No"| G["Internal exception + cause chain"]
  G --> H["Operation-aware classifier"]
  H --> I{"Known approved public condition?"}
  I -->|"Yes"| J["Public error catalog"]
  I -->|"No"| K["Generic internal/dependency response"]
  J --> L["HTTP/GraphQL/gRPC adapter"]
  K --> L
  G --> M["Restricted telemetry + correlation ID"]
  G -. "Never serialize raw error" .-> L
~~~

The security boundary lies between `G` and `L`: from **an exception carrying diagnostic data** to **a representation containing only permitted fields**.

Meanwhile, validation, authorization, and query safety before `G` must still be sound. **Hiding SQL messages does not make a string-concatenated query safe.**

## 4. Four Distinct Decisions

Do not conflate these questions:

| Decision | Answers | Example |
| --- | --- | --- |
| **Classification** | What type of failure occurred internally? | Unique violation, timeout, invalid JSON |
| **Public mapping** | What is the client allowed to learn? | `409 REPORT_NAME_CONFLICT` |
| **Recovery** | Should the system retry or roll back? | Bounded retry of full transaction |
| **Telemetry** | What do operators need to observe? | Operation ID, category, latency, `requestId` |

SQLSTATE `40001` indicates a transaction serialization failure; **it does not by itself decide** the HTTP status, public message, or whether retrying is safe.

An upstream `403` does not prove the end caller lacks permission: an internal service account may lack grants. Classify according to **the real operation and trust boundary**.

## 5. Components of an Exception Mapping Policy

At minimum, a policy should specify:

1. **The set of known domain error codes** clients are permitted to handle.
2. **HTTP/protocol statuses** for each code, aligned with the API contract.
3. **Safe messages** and localization rules; never copy raw driver messages.
4. **Authoritative decision source**: what constructs domain errors and which context proves validity?
5. **Default behavior** for unexpected exceptions.
6. **Error boundaries**: controllers, middleware, gateways, workers, GraphQL resolvers, streams.
7. **Retry/cancellation/rollback rules** by action and idempotency.
8. **Correlation/observability**: `requestId`, operation name, error category.
9. **Data classification** for logs, traces, and message templates.
10. **Positive/negative testing** for mapping and disclosure.
11. **Versioning/backward compatibility** of the public error contract.
12. **Permission boundaries**: avoid disclosing unauthorized user/resource existence.

If code has dozens of `catch` blocks each crafting custom JSON, that signals the need for a **central public boundary** paired with intentional **domain error** classification.

## 6. Classify by Source Without Stereotyping

A baseline matrix:

| Error Category | Typical Signals | Reference Public Behavior |
| --- | --- | --- |
| HTTP/body parsing | Malformed JSON, unsupported content type | `400`/`415` per contract |
| Schema/field validation | Invalid type/range/enum | `400` or `422` |
| Authentication | Missing/invalid credentials | `401` |
| Authorization | Lacks permission for action/resource | `403`, sometimes `404` |
| Not found | Resource missing or invisible | `404` |
| Known business conflict | Duplicate slug, forbidden state transition | `409` where appropriate |
| Optimistic concurrency | Version/ETag mismatch | `409` or `412` per contract |
| Rate limiting | Quota exceeded | `429` |
| Unexpected DB/driver/ORM | Missing column, unknown SQLSTATE | Generic `500` |
| Upstream unavailable | Dependency failure, gateway failure | `502`/`503`/`504` per reality |
| Internal bug | `TypeError`, violated invariant | Generic `500` |
| Client canceled | Request/stream closed | Clean terminate/cancel; response channel may be gone |

**Status conveys API semantics**, not a copy of vendor error codes. Not every DB unique violation is a public `409`; not every database permission error is a user-facing HTTP `403`.

## 7. Public Error DTO: A Dedicated Data Type

Simple JSON form:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Request data is invalid.",
  "fieldErrors": [
    {"field":"pageSize","code":"OUT_OF_RANGE"}
  ],
  "requestId": "req_7f82c1"
}
~~~

Build a brand-new DTO from allowlisted properties; never do:

~~~js
// UNSAFE with driver/ORM error objects.
res.status(500).json({
  ...error,
  message: error.message,
  cause: error.cause,
  debug: error.stack
});
~~~

Principles:

- `code`: application-owned predefined code.
- `message`: safe catalog text, never raw error messages.
- `fieldErrors`: **public request field** names, never sensitive DB columns or relation paths.
- `requestId`: opaque, no PII, grants no permission to read logs.
- `status`: matches transport; clients must not guess from messages.
- `details`/`extensions` if any: reviewed fields only, never arbitrary objects.
- Never echo raw request bodies, headers, authorization tokens, SQL params, or stack traces.

## 8. RFC 9457 Problem Details

For REST/HTTP, one option is **RFC 9457 Problem Details for HTTP APIs**. Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/report-name-conflict",
  "title": "Report name already in use",
  "status": 409,
  "detail": "Please choose another name.",
  "code": "REPORT_NAME_CONFLICT",
  "requestId": "req_7f82c1"
}
~~~

Standard fields include `type`, `title`, `status`, `detail`, and `instance` (optional); `code` and `requestId` are extension members.

Key notes:

- Appropriate media type: `application/problem+json`.
- `type` is a **problem type identifier URI**, never a client-supplied link.
- The HTTP status line remains the response status; `status` inside the body must match.
- `detail` holds caller-appropriate information, never internal `error.message`.
- `instance` can carry an incident reference without having to be a publicly accessible URL.
- Problem Details **does not auto-sanitize**: putting SQL into `detail` still leaks SQL.

An API with its own stable error envelope need not switch formats overnight; the goal is a **clear, stable public contract**.

## 9. Known Errors vs. Unknown Exceptions

Instead of blacklisting library class names, enforce **default deny**:

~~~text
Known input error constructed by code:
  -> public validation code + field code

Permission denial confirmed by authz:
  -> public access/not-found policy

Business conflict confirmed by operation:
  -> approved domain code

Unknown DB/driver/service error:
  -> generic internal/dependency response + restricted telemetry
~~~

Distinguish **errors with a valid shape** from **errors from a trusted source**. A third-party package might throw an object with `code="BAD_USER_INPUT"` whose message is raw SQL. Never blindly trust `error.code` or `extensions.code` from any layer.

An internal exception may retain `cause` for investigation, yet **never serialize the cause chain** across the public error boundary.

## 10. Precedence Order When Mapping Errors

A sound design order:

1. If the request **cannot be parsed**: return the corresponding parser/public transport error.
2. If **validation** against the public schema fails: return approved input field codes.
3. If **unauthenticated**: return an authn error without calling repositories just to learn details.
4. If **unauthorized**: authz decides `403`/`404` per resource exposure policy.
5. If a **verified domain invariant** fails: return the known business error.
6. If downstream infrastructure fails: classify retryability and dependency status without exposing upstream internals.
7. For everything else: generic `500` and correlation ID.

This is a **logical ordering**, not a requirement to re-run every check after a DB throws. When a repository throws a unique violation, the handler checks **operation context** instead of inferring identity/authorization from SQL errors.

**Never fix authorization flaws by arbitrarily converting DB exceptions into "Forbidden" messages.** User permissions are decided by application authz, not database connection grants.

## 11. Exception Taxonomy by "Publishable or Not"

One way to categorize:

~~~text
PublicDomainError:
  server-created catalog code
  carries no raw driver details

ValidationFailure:
  public schema field codes
  does not echo raw input

DependencyFailure:
  category + retry policy
  internal cause stays private

UnexpectedFailure:
  unforeseen
  generic public response
  restricted diagnostic event
~~~

Never use an `isOperational=true` boolean to pass every message through: an "operational error" can still contain SQL, table names, or PII. Prefer **mapping into a fresh public descriptor** rather than letting errors format themselves.

## 12. Error Mapping Is Not Error Swallowing

Anti-pattern:

~~~js
try {
  await chargeCustomer();
  return {ok: true};
} catch {
  return {ok: true}; // WRONG: fake success.
}
~~~

Harm:

- Clients believe the action succeeded while the DB transaction rolled back.
- Systems can create duplicates when clients retry.
- Audits and reconciliation lose ability to determine true state.
- Security monitoring misses meaningful failures.
- External side effects may have partially occurred.

Right approach: **preserve failure semantics**, roll back/compensate as needed, return the accurate status, and **strip only internal details** from the public message. For operations that committed yet failed during response delivery, design idempotency/status lookups rather than returning fake success or retrying blindly.

## 13. Validation Mapping: Put Only Public Field Names in Errors

Suppose an API receives:

~~~json
{
  "name": "Quarterly Report",
  "pageSize": 10000
}
~~~

If the published schema allows `pageSize` from 1 to 100, the error can be:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Request data is invalid.",
  "fieldErrors": [
    {"field":"pageSize","code":"OUT_OF_RANGE"}
  ]
}
~~~

Never return raw parser/ORM errors citing column `reports.internal_quota`, SQL statements, or the entire request body.

Principles:

- Validate against the **public request schema**, not DB tables/columns.
- `fieldErrors` contains only reviewed public fields and codes.
- Never echo raw inputs like passwords, access tokens, emails, or PII.
- Never include regexes, stack traces, or internal DTO paths in JSON.
- Distinguish malformed JSON (`400`) from schema-invalid data (`400`/`422` per contract).
- Validation **does not replace authentication or authorization**. A well-formatted `tenantId` does not mean it belongs to the caller.

## 14. Authentication Mapping Without Exposing Auth Internals

Wrong:

~~~json
{
  "message": "JWT signature check failed at auth.internal",
  "keyId": "kid_private_9",
  "userEmail": "someone@example.test"
}
~~~

Public direction:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/json
~~~

~~~json
{
  "code": "AUTH_REQUIRED",
  "message": "Authentication is required to continue."
}
~~~

`WWW-Authenticate` and the body must follow the authentication scheme and API contract; never attach raw tokens, JWT claims, or identity-service stacks to messages.

Signup, login, and password reset also risk **account enumeration**: identical public codes may be insufficient if statuses, timing, or response sizes vary with account existence. Handle according to each flow's threat model and abuse controls.

## 15. Authorization Mapping by Principal, Resource, and Action

An authenticated user requests `GET /api/projects/p_999` belonging to another tenant. `403` or `404` may be used per the resource-existence disclosure policy.

What not to do:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "Project p_999 belongs to tenant-b",
  "ownerId": "user-92"
}
~~~

What to do:

1. Establish principal/tenant/scope from **trusted server context**.
2. Enforce **per-resource/action permissions**, not merely "logged in".
3. For row-level data, bind tenant/owner/ACL predicates in repository queries where appropriate.
4. For field-level data, enforce DTO/projection/resolver authorization.
5. Pick public `403`/`404` based on policy, never `SQLSTATE 42501`.
6. Never allow error messages or caches to disclose unauthorized data existence.

**Exception mapping does not fix BOLA/IDOR** if SQL already returned unauthorized rows. It only ensures error outputs do not leak extra data.

## 16. Domain Errors: Owning Business Semantics

An API may let users pick a public slug:

~~~json
{
  "slug": "winter-campaign"
}
~~~

If the slug is already taken within the proper scope, the API can return:

~~~json
{
  "code": "WORKSPACE_SLUG_TAKEN",
  "message": "Slug is already in use."
}
~~~

Conditions to map:

- The operation truly is creating/updating a publishable slug.
- Duplication is confirmed by domain logic or a known DB constraint.
- The caller is permitted to learn that uniqueness fact.
- Codes and messages carry no raw SQL, keys, constraint names, or unauthorized data.

For unique email on signup, exposing "Email already exists" can leak account existence; mapping must consider **resource sensitivity**, not solely the database error category.

## 17. SQLSTATE/Driver Errors Need Operation-Aware Adapters

Common PostgreSQL codes:

| SQLSTATE | Error Category | Mapping Considerations |
| --- | --- | --- |
| `23505` | Unique violation | Operation/constraint and privacy policy |
| `23503` | Foreign key violation | Reference visibility, tenant, integrity |
| `23502` | Not-null violation | Public validation vs. server-managed field bug |
| `23514` | Check violation | Published domain rule vs. schema bug |
| `22001` | String data right truncation | Validator should check before DB |
| `22P02` | Invalid text representation | Parse typed value without exposing raw SQL |
| `40001` | Serialization failure | Retry full transaction if safe |
| `40P01` | Deadlock | Roll back, bounded retry per policy |
| `57014` | Query canceled | Timeout/cancel context; do not default to `504` |
| `42501` | Insufficient DB privilege | Never automatically turn into user `403` |
| `08006` | Connection failure | Dependency availability; hide DSN/hostname |

Adapter example strictly for slug creation:

~~~js
function classifyCreateWorkspace(error) {
  if (
    error?.code === "23505" &&
    error?.constraint === "uq_workspaces_tenant_slug"
  ) {
    return "WORKSPACE_SLUG_TAKEN";
  }
  return null;
}
~~~

Never share a blanket `23505 → WORKSPACE_SLUG_TAKEN` rule across other tables. In SQLite, MySQL, SQL Server, Prisma, or SQLAlchemy, error shapes and codes differ. Use dedicated adapters and test per vendor/version.

**SQLSTATE is diagnostic data**—never a public API error code by default.

## 18. NoSQL/Search Backend Errors Also Need Information Barriers

MongoDB, Elasticsearch, or search engines can raise exceptions containing collection/index names, filters, aggregation pipelines, query DSLs, shards/hosts, and internal fields.

Wrong:

~~~js
catch (error) {
  res.status(500).json({
    message: error.message,
    details: error
  });
}
~~~

Right direction:

- Validate input for field/operator/filter/sort keys.
- Use **structured query builders** with code-controlled operators.
- Repositories construct domain errors only for known conditions.
- Unknown driver errors go through the generic public mapper.
- Logs/traces never dump full filters or aggregation pipelines containing PII.
- Error UIs never reflect raw search syntax diagnostics.

Even valid parsed JSON filters can cause **NoSQL injection** if operator keys pass straight to the query engine. Exception mappers do not replace query-shape allowlists.

## 19. External Dependency Errors: Never Reflect Upstream Statuses Blindly

If object storage returns `403`, it may be because the **application's service credential** lacks permission, not because the end user lacks permission to generate a report.

Wrong:

~~~js
return res.status(upstream.status)
  .json(upstream.errorBody);
~~~

Similar traps:

- Upstream `404` means a missing internal resource.
- Upstream `429` reflects a service-account quota.
- Upstream `500` contains vendor debug fields.
- Gateway timeouts leave callers unsure if the operation committed.

Design **dependency adapters** specifying operation, expected statuses, retryability, idempotency, and safe failure categories. Emit only API-owned public statuses/messages; never forward raw upstream hostnames, error messages, credentials, or internal URLs.

## 20. Retries Cannot Be Inferred Solely From Exception Classes

An apparently transient error does not make retrying automatically safe:

~~~text
DB serialization failure:
  roll back transaction -> unit of work may be retried

GET object storage timeout:
  usually safe for bounded retry

Payment POST timeout:
  unclear if charge processed -> requires idempotency/reconciliation

Create order timeout:
  may have committed -> do not recreate blindly
~~~

Principles:

1. Bounded attempts, exponential backoff/jitter, and time budgets.
2. Retry only operations confirmed retry-safe.
3. For PostgreSQL serialization/deadlocks, retry **the whole transaction**, not just the final statement.
4. Never emit external side effects before commit and then retry.
5. Never stack retries across client/gateway/service/SDK into a retry storm.
6. When budget runs out, public mapping must still match contract/state.
7. Telemetry records attempt counts/categories without raw SQL/headers/PII.

Never rely solely on `message.includes("timeout")` to decide.

## 21. Transaction Rollback and Unknown Outcomes

Distinguish:

- **Definitely rolled back:** server confirmed the transaction did not commit.
- **Definitely committed:** application received commit confirmation.
- **Unknown outcome:** connection lost or timed out sending commit/command; unsure if external side effects completed.

For sensitive transactions, you may need:

- Stored idempotency keys scoped by actor/operation.
- Transactional outboxes for events/notifications.
- Authorized status lookup endpoints.
- Audited reconciliation workflows.
- Dedicated public codes for "status pending verification" if supported by client contracts.

**Mapping to a generic `503` + "please retry" may be inadequate** when the request might have succeeded. Defining outcome/retry semantics is a distinct business responsibility, not merely an error message.

## 22. Typed Public Error Catalog in TypeScript

A design helping prevent accidental raw messages:

~~~ts
const PUBLIC_ERRORS = {
  VALIDATION_ERROR: {
    status: 400,
    message: "Request data is invalid."
  },
  AUTH_REQUIRED: {
    status: 401,
    message: "Authentication required."
  },
  ACCESS_DENIED: {
    status: 403,
    message: "Permission denied for this request."
  },
  NOT_FOUND: {
    status: 404,
    message: "Resource not found."
  },
  WORKSPACE_SLUG_TAKEN: {
    status: 409,
    message: "Slug is already in use."
  },
  REPORT_NAME_TAKEN: {
    status: 409,
    message: "Report name is already in use."
  }
} as const;

type PublicCode = keyof typeof PUBLIC_ERRORS;

class DomainFailure extends Error {
  constructor(readonly publicCode: PublicCode) {
    super(publicCode);
    this.name = "DomainFailure";
  }
}

function mapFailure(error: unknown) {
  if (
    error instanceof DomainFailure &&
    Object.hasOwn(PUBLIC_ERRORS, error.publicCode)
  ) {
    const item = PUBLIC_ERRORS[error.publicCode];
    return {
      status: item.status,
      code: error.publicCode,
      message: item.message
    };
  }

  return {
    status: 500,
    code: "INTERNAL_ERROR",
    message: "Unable to process the request at this time."
  };
}
~~~

This illustrates mapping **known domain errors**. `DomainFailure` must only be instantiated by trusted service/repository adapters after verified conditions. If third-party code could construct this class with inappropriate codes, tighten boundaries and audit instantiation sites.

No constructor accepts free-form public `message` text from drivers; unknown errors fail closed. TypeScript checks compile-time types only—runtime checks must still guard values coming from plugins or JavaScript.

## 23. Business-Specific Adapters Instead of Global SQLSTATE Mapping

A report-creation function using a PostgreSQL driver:

~~~ts
async function createReport(
  db: DbClient,
  principal: Principal,
  input: {name: string}
) {
  // Validation and assertCanCreateReport(principal) already ran.
  try {
    const result = await db.query(
      `INSERT INTO reports (workspace_id, name)
       VALUES ($1, $2)
       RETURNING id`,
      [principal.workspaceId, input.name]
    );
    return result.rows[0];
  } catch (error: unknown) {
    const pg = error as {
      code?: unknown;
      constraint?: unknown;
    };

    if (
      pg?.code === "23505" &&
      pg.constraint === "uq_reports_workspace_name"
    ) {
      throw new DomainFailure("REPORT_NAME_TAKEN");
    }
    throw error;
  }
}
~~~

`DbClient`/`Principal` are application interfaces to define per project. This short snippet emphasizes **operation-specific interpretation**:

- `23505` becomes `REPORT_NAME_TAKEN` solely in the report-creation repository operation matching that constraint.
- Never return constraint names, SQL queries, or `error.detail` over HTTP.
- `workspaceId` must be a trusted authorization scope, never accepted from raw body authority.
- If the driver emits a different error structure, the fallback stays generic.
- Never reuse `REPORT_NAME_TAKEN` for unique email errors or internal quotas.

## 24. Errors Outside Business Controllers Also Need Mapping

Exceptions can arise anywhere along the stack:

~~~text
Client
  v
HTTP parser / proxy / body limit
  v
Authentication / rate middleware
  v
JSON parser / schema validator
  v
Controller / service / repository
  v
Response serializer / stream
~~~

Inspect:

- Invalid JSON and oversized bodies.
- Unsupported HTTP methods/media types.
- Auth middleware and rate-limiter denials.
- GraphQL document parse/validation errors.
- ORM transaction cleanup/connection pooling.
- Response serializer failures or headers already sent.
- WebSocket/subscription operation errors.
- Async jobs, webhook callbacks, or gateway fallbacks.

**A single `catch` in a controller does not mean all public error paths are mapped.** Add framework/gateway adapters and test over the deployed transport.

## 25. Node.js/Express: Central Error Boundary

Using `mapFailure()` from Section 22, Express can place middleware at the end of the chain:

~~~ts
import express from "express";
import {randomUUID} from "node:crypto";

const app = express();

app.use((req, res, next) => {
  // Generate request ID server-side.
  res.locals.requestId = randomUUID();
  res.setHeader("X-Request-ID", res.locals.requestId);
  next();
});

app.use(express.json({limit: "64kb"}));

// Register routes and authentication middleware here.

app.use((
  error: unknown,
  req: express.Request,
  res: express.Response,
  next: express.NextFunction
) => {
  const mapped = mapFailure(error);

  safeTelemetry({
    requestId: res.locals.requestId,
    operationId: "http.request",
    category: mapped.code
  });

  if (res.headersSent) return next(error);

  res.setHeader("Cache-Control", "no-store");
  return res.status(mapped.status).json({
    code: mapped.code,
    message: mapped.message,
    requestId: res.locals.requestId
  });
});
~~~

`safeTelemetry` is an internal helper to implement without dumping raw exceptions. Route handlers and authentication/authorization are omitted here. Four-argument error handlers must be registered **after routes**; async error propagation must align with Express 4/5 or whichever framework version is used.

Wrong:

~~~ts
res.status(500).json({
  ...error,
  message: error.message,
  stack: error.stack
});
~~~

That turns internal exceptions into the API contract. Once streaming headers are sent, you cannot safely turn an in-flight response into a fresh JSON error; terminate/close the stream per protocol and emit separate telemetry.

## 26. Parser Errors in Express: Map Intentionally

JSON parsers, upload middleware, authentication, and rate limiters can throw **before the controller**. Never map all of them to generic `500`, yet never return raw messages or raw request bodies.

A framework-specific adapter can return:

~~~json
{
  "code": "INVALID_JSON",
  "message": "Invalid JSON content."
}
~~~

For `413 Payload Too Large`, `415 Unsupported Media Type`, `405 Method Not Allowed`, and `429 Too Many Requests`, define public messages and appropriate headers.

The classifier must inspect **documented types/codes/statuses from the actual running middleware**, not `error.message.includes("Unexpected token")`. Watch out for exceptions carrying `.body`, `.expose`, or `.status`: never automatically copy arbitrary properties into responses. Test malformed JSON containing fake canary strings to ensure responses do not echo raw input.

## 27. Python/FastAPI: Mapping Domain Exceptions and Unknown Exceptions

FastAPI example:

~~~python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from uuid import uuid4

app = FastAPI(debug=False)

PUBLIC_CATALOG = {
    "VALIDATION_ERROR": (400, "Invalid data."),
    "ACCESS_DENIED": (403, "Permission denied."),
    "REPORT_NAME_TAKEN": (409, "Report name is already in use."),
}

class DomainFailure(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(DomainFailure)
async def known_error(request: Request, exc: DomainFailure):
    if exc.code in PUBLIC_CATALOG:
        status, message = PUBLIC_CATALOG[exc.code]
        code = exc.code
    else:
        status, message = 500, "Unable to process request."
        code = "INTERNAL_ERROR"
    return JSONResponse(
        status_code=status,
        headers={"Cache-Control": "no-store"},
        content={
            "code": code,
            "message": message,
            "requestId": request.state.request_id,
        },
    )

@app.exception_handler(Exception)
async def unknown_error(request: Request, exc: Exception):
    # Internal telemetry logs category/requestId; never publish str(exc).
    return JSONResponse(
        status_code=500,
        headers={"Cache-Control": "no-store"},
        content={
            "code": "INTERNAL_ERROR",
            "message": "Unable to process request.",
            "requestId": getattr(request.state, "request_id", "unavailable"),
        },
    )
~~~

This snippet illustrates building a **fresh public response**. Production needs specific handlers for `HTTPException`, request validation/Pydantic errors, security middleware, and pre-router error paths. `debug=False` does not stop a route from explicitly returning `{"detail": str(exc)}`. Verify framework versions and actual HTTP responses.

## 28. SQLAlchemy/`psycopg`: Adapter Before the Public Boundary

SQLAlchemy can wrap DBAPI errors into `IntegrityError`, with `.orig` holding the underlying cause and `.statement`/`.params` potentially containing queries/values.

~~~python
from sqlalchemy.exc import IntegrityError

def create_report(session, principal, input_data):
    try:
        with session.begin():
            report = Report(
                workspace_id=principal.workspace_id,
                name=input_data.name,
            )
            session.add(report)
            session.flush()
            report_id = report.id
        return report_id
    except IntegrityError as exc:
        original = exc.orig
        sqlstate = getattr(original, "sqlstate", None)
        diag = getattr(original, "diag", None)
        constraint = getattr(diag, "constraint_name", None)

        if (
            sqlstate == "23505" and
            constraint == "uq_reports_workspace_name"
        ):
            raise DomainFailure("REPORT_NAME_TAKEN") from None

        raise
~~~

`Report` is an ORM model and `session` is application-managed; this example relies on a PostgreSQL DBAPI providing compatible diagnostics. Real code needs proper transaction semantics, permissions, input validation, and integration tests.

Never return:

~~~python
return {
    "message": str(exc),
    "statement": exc.statement,
    "params": exc.params,
}
~~~

If the driver lacks the expected diagnostic attributes, the mapper must **never guess from raw messages**—let the generic fallback handle it. Suppressing params in ORM logging is a separate control and does not replace the public error mapper.

## 29. Java/Spring: Exception Translation Does Not Automatically Mask Information

Spring can translate JDBC errors into `DataAccessException`, `DataIntegrityViolationException`, or `DuplicateKeyException`. These still carry root causes and SQL metadata.

Wrong:

~~~java
// UNSAFE.
@ExceptionHandler(DataAccessException.class)
public ResponseEntity<String> leak(DataAccessException e) {
    return ResponseEntity.status(500)
        .body(e.getMostSpecificCause().getMessage());
}
~~~

Safer approach with `@RestControllerAdvice`:

~~~java
@RestControllerAdvice
public class ApiErrorAdvice {
    @ExceptionHandler(DomainException.class)
    public ResponseEntity<Map<String, Object>> known(
        DomainException exception, HttpServletRequest request
    ) {
        PublicProblem problem = catalog.lookup(exception.getCode());
        String requestId = trustedRequestId(request);

        return ResponseEntity.status(problem.status()).body(Map.of(
            "code", problem.code(),
            "message", problem.message(),
            "requestId", requestId
        ));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> unexpected(
        Exception exception, HttpServletRequest request
    ) {
        return ResponseEntity.status(500).body(Map.of(
            "code", "INTERNAL_ERROR",
            "message", "Unable to process request.",
            "requestId", trustedRequestId(request)
        ));
    }
}
~~~

Types/helpers/imports here are **structural pseudocode**; implement them and make `catalog.lookup` fail closed on unknown codes. Spring 6+ provides `ProblemDetail` when using RFC 9457. Check out-of-controller paths like Spring Security's filter chain and the default error endpoint too.

## 30. GraphQL: Handling `errors` and `extensions`

GraphQL execution can return partial data alongside errors:

~~~json
{
  "data": {"report": null},
  "errors": [{
    "message": "Unable to load report.",
    "path": ["report"],
    "extensions": {"code": "INTERNAL_SERVER_ERROR"}
  }]
}
~~~

The hazard is raw resolver exceptions surfacing in `errors[].message`, `extensions`, `originalError`, or stacktraces. An Apollo-style formatter:

~~~js
function formatPublicGraphQLError(formattedError) {
  const messages = {
    BAD_USER_INPUT: "Invalid data.",
    UNAUTHENTICATED: "Authentication required.",
    FORBIDDEN: "Access denied."
  };

  // Production must verify trusted domain/validation error provenance.
  const candidate = formattedError.extensions?.code;
  const code = Object.hasOwn(messages, candidate)
    ? candidate
    : "INTERNAL_SERVER_ERROR";

  return {
    message: messages[code] ?? "Unable to process request.",
    extensions: {code}
  };
}
~~~

**This example does not verify trusted error provenance by itself.** If any resolver/plugin can attach a public-looking code onto an internal exception, add policies to classify accurately. Retain `path`/`locations` if required by the client contract, without copying raw `extensions` or ORM queries. GraphQL-over-HTTP has its own status semantics; a field error arriving in an HTTP `200` response must still be masked.

## 31. gRPC/Gateway: Internal Statuses Are Not Automatically Public Statuses

gRPC defines codes such as `INVALID_ARGUMENT`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `ALREADY_EXISTS`, `FAILED_PRECONDITION`, `RESOURCE_EXHAUSTED`, `UNAVAILABLE`, `DEADLINE_EXCEEDED`, and `INTERNAL`.

An upstream service might return `PERMISSION_DENIED` because a **service account lacks bucket read permissions**. If the gateway forwards that verbatim as user `403`, it confuses **service identity privileges** with **end-user permissions**.

Safe mapping requires:

1. Identifying the operation and service boundary.
2. Separating domain errors the caller may know from dependency failures.
3. Never reflecting raw upstream `details`, trailers, SQL, hostnames, or credentials.
4. Keeping controlled request/trace IDs for investigation.
5. Evaluating retry/idempotency before turning a timeout into a retry prompt.
6. Testing HTTP → gRPC → repository → gRPC → HTTP across the public gateway.
7. Never assuming every gRPC code maps 1:1 to an HTTP status in every architecture.

**Errors from internal services can still hold data unsuitable for the public Internet.**

## 32. Correlation IDs Instead of Stack Traces in Responses

Public response:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process request.",
  "requestId": "req_7f82c1"
}
~~~

Restricted telemetry:

~~~json
{
  "requestId": "req_7f82c1",
  "operationId": "reports.create.v2",
  "errorCategory": "DB_UNEXPECTED",
  "durationMs": 218,
  "attempt": 1
}
~~~

Principles:

- Generate IDs server-side, or accept only IDs verified by a trusted gateway with bounded length/charset.
- Never reflect raw `X-Request-ID` containing newlines or attacker-controlled content.
- `requestId` is a **correlation key**, not authorization to read logs.
- Never use emails, usernames, secrets, SQL, or input bodies as request IDs.
- For async workers, track trace/causation IDs while still verifying actor/scope independently.
- Never emit debug SQL/hosts/stacks in response headers under `X-Debug-*`.
- Even if logging fails, public error handlers must still return safe responses.

## 33. Logging: Minimal Metadata, Never Dump Exception Objects

Avoid:

~~~js
logger.error({
  error,
  requestBody,
  headers,
  sql: error.sql
});
~~~

Loggers may automatically serialize `error.message`, `stack`, and nested `cause`. Replace with an allowlisted event:

~~~js
safeLogger.error({
  operationId: "reports.create.v2",
  requestId: trustedRequestId,
  category: "DB_CONFLICT_UNEXPECTED",
  durationMs: Math.max(0, durationMs)
});
~~~

Observability risks:

- ORM SQL logging capturing bind parameters, tokens, and PII.
- APM/tracing capturing DB statements, raw query literals, or connection metadata.
- Metric labels containing messages/URLs/user IDs causing high cardinality and data leaks.
- Log exports to CSV/HTML creating output injection in viewers.
- Dashboards granting broader read permissions than the data they contain.
- Retention/replication/third parties keeping sensitive data alive longer than expected.

When stacks or query fingerprints are genuinely required, keep them in a **restricted diagnostic channel** with redaction, access control, auditing, and retention—never public APIs.

## 34. Redaction Is More Than Replacing the Word "password"

An overly narrow approach:

~~~js
const safe = rawMessage.replaceAll(
  "password=",
  "password=[REDACTED]"
);
~~~

It misses secrets inside SQL literals, bind arrays, nested JSON, `cause`, cookies, `Authorization` headers, DSNs, file paths, or driver-specific metadata.

Solutions:

1. **Avoid collecting raw sensitive fields** upfront wherever possible.
2. Allow only application-defined telemetry attributes.
3. Bound event lengths, field counts, and nesting depth.
4. Mask at logging SDKs, collectors, and backends as needed.
5. Separate public error DTOs from internal diagnostic objects.
6. Test with fake canary strings in staging.
7. Govern permissions and retention on observability backends.

**Never run an exception through a "sanitizing" regex and send it to clients.** Construct a new public error DTO from the catalog.

## 35. Side Channels and Enumeration

Even with SQL text hidden, APIs can still leak information through:

- `404` vs. `403` for out-of-tenant resources.
- `409` email-already-exists on signup.
- Errors that appear only when an ID genuinely exists.
- Body sizes or response times differing across branches.
- Caches serving one principal's error body to another.
- `Retry-After` or special index/constraint errors tied to specific records.

Reduce risks by:

- Enforcing authorization across principal/tenant/resource/action.
- Enforcing API existence-hiding policies.
- Keeping public errors free of unauthorized owner/tenant names.
- Rate limiting and monitoring probing.
- Isolating caches so sensitive responses are never mis-shared.
- Testing cross-user/cross-tenant scenarios, not only happy paths.

Mapping is one layer in **information disclosure prevention**; it never replaces tenant-scoped queries, field-level authorization, or sink-level injection defenses.

## 36. Unit Tests: Known Errors and Unknown Fallbacks

Using `DomainFailure`/`mapFailure` from Section 22:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

test("known error returns public descriptor", () => {
  assert.deepEqual(
    mapFailure(new DomainFailure("REPORT_NAME_TAKEN")),
    {
      status: 409,
      code: "REPORT_NAME_TAKEN",
      message: "Report name is already in use."
    }
  );
});

test("unknown driver error does not leak query", () => {
  const raw = Object.assign(
    new Error("SELECT * FROM private_reports"),
    {
      code: "23505",
      sql: "SELECT * FROM private_reports",
      parameters: ["SECRET-TEST-TOKEN"],
      cause: new Error("db-internal:5432")
    }
  );

  const result = mapFailure(raw);
  assert.equal(result.status, 500);
  assert.equal(result.code, "INTERNAL_ERROR");

  const body = JSON.stringify(result);
  for (const value of [
    "SELECT", "private_reports", "SECRET-TEST-TOKEN",
    "db-internal", "23505", "parameters", "stack"
  ]) {
    assert.equal(body.includes(value), false);
  }
});

test("self-declared public code object is not trusted", () => {
  const fake = {
    publicCode: "REPORT_NAME_TAKEN",
    message: "raw SQL from driver"
  };

  assert.equal(mapFailure(fake).code, "INTERNAL_ERROR");
});
~~~

These illustrate **pure mapping tests**; run them with your project's module system and TypeScript toolchain. Never use real credentials in canary exceptions.

## 37. Testing SQLSTATE Mapping Must Verify Exact Constraint and Operation

Using `classifyCreateWorkspace()` from Section 17:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("matching slug constraint is recognized", () => {
  assert.equal(classifyCreateWorkspace({
    code: "23505",
    constraint: "uq_workspaces_tenant_slug"
  }), "WORKSPACE_SLUG_TAKEN");
});

test("unique email does not become slug conflict", () => {
  assert.equal(classifyCreateWorkspace({
    code: "23505",
    constraint: "uq_users_email",
    detail: "person@example.test exists"
  }), null);
});

test("unknown error does not rely on raw message", () => {
  assert.equal(classifyCreateWorkspace({
    code: "UNKNOWN",
    message: "duplicate key for slug"
  }), null);
});
~~~

These verify **default deny** in the adapter without replacing DB integration tests. After upgrading ORMs/drivers or changing migrations/constraint names, re-run tests against the new error shapes.

## 38. HTTP Integration Test: Verify Responses After Serialization

A test factory injects a fake repository to simulate failure:

~~~js
const request = require("supertest");
const test = require("node:test");
const assert = require("node:assert/strict");

// createApp({repository, safeTelemetry}) is the app's test seam;
// not a built-in helper.

test("DB error does not leak through API response", async () => {
  const raw = Object.assign(
    new Error("relation private_reports does not exist"),
    {
      sql: "SELECT * FROM private_reports",
      parameters: ["SECRET-TEST-TOKEN"],
      cause: new Error("db-private-host:5432")
    }
  );

  const app = createApp({
    repository: {
      createReport: async () => {throw raw;}
    },
    safeTelemetry: () => {}
  });

  const response = await request(app)
    .post("/api/reports")
    .send({name: "Quarterly report"});

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const body = JSON.stringify(response.body);
  for (const secret of [
    "SELECT", "private_reports", "SECRET-TEST-TOKEN",
    "db-private-host", "sql", "cause", "stack"
  ]) {
    assert.equal(body.includes(secret), false);
  }
});
~~~

`createApp` is a dependency-injected test app implemented by the project. Verify response **headers**, caching policies, auth middleware, proxies/gateways, and default error pages too.

Unit-testing a mapper alone does not prove GraphQL/gRPC, framework parsing, or streaming paths are safe.

## 39. Exception Mapping Test Matrix

| Error Path | Signal | Expected Public Behavior |
| --- | --- | --- |
| JSON parser | Malformed body containing canary | `400`, no body echo |
| Schema validation | Field out of range | Public field code |
| Authentication | Invalid/expired token | `401`, no JWT internals leaked |
| Authorization | Another tenant's record | `403`/`404` per policy |
| Business conflict | Duplicate report name | Known `409` where appropriate |
| Other SQL unique | `23505` unknown constraint | Generic error |
| SQL FK/NOT NULL | Unexpected `23503`/`23502` | Schema hidden |
| SQL deadlock | `40P01` | Bounded retry/rollback |
| Serialization | `40001` | Retry full transaction if safe |
| DB role | `42501` | Never auto-map to API `403` |
| DB unavailable | Connection failure | Safe dependency status |
| NoSQL | Filter/collection in exception | No raw query |
| Upstream service | Internal `403` | Never blindly echo as user `403` |
| GraphQL | Raw resolver exception | Mask message/extensions |
| gRPC | Detailed status/trailers | No metadata leaks |
| Gateway/proxy | Default error page | No internal hosts/versions |
| Cache | Tenant A's error | Never served to tenant B |
| Stream | Error after headers | Never inject invalid protocol JSON |
| Worker | Job failure | Status/audit accurate for actor |
| Telemetry | SQL/secret canary | Redaction/ACLs enforced |
| Unknown error | Arbitrary object | Generic default |
| Deployment | Debug toggled | No public stack/query |

Beyond status/body, check database state and external side effects after mutation failures to catch **"catch and return success"**.

## 40. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong |
| --- | --- |
| `res.json(error)` | Dumps exception internals |
| `message=error.message` | Exposes SQL, PII, stacks |
| Global `23505 → 409` | Ignores constraints and privacy |
| `42501 → user 403` | DB grants differ from user permissions |
| Upstream `403 → public 403` | Confuses service identity with end user |
| Catch all errors → `400` | Blames client wrongly |
| Catch and return `200 OK` | Fake success |
| Infinite retry after timeout | Duplicate side effects / retry storms |
| Strip `SELECT` from messages | Inadequate for queries/causes/params |
| Only disabling debug mode | Custom handlers can still leak |
| Assuming `Public*` class name is safe | Can still carry raw data |
| Trusting GraphQL `extensions.code` from any source | Easy misclassification |
| Accepting arbitrary user `requestId` | Log/header injection and correlation spoofing |
| Logging full errors + headers | Exposes PII/tokens/SQL |
| Mapping only in controllers | Misses proxies, parsers, auth, streams |
| Unit-testing only the mapper | Does not prove public HTTP responses |
| Treating error mapping as authorization | Leaves BOLA/IDOR intact |
| Treating error mapping as prepared SQL | Leaves SQL injection intact |

## 41. Scenarios for Self-Analysis

**A — API returns PostgreSQL `error.message`.**

*Analysis:* Driver messages can hold SQL/constraints. Unknown internal errors must use a generic public response and correlation ID.

**B — Email signup throws `23505`.**

*Analysis:* May cause account enumeration or come from another constraint. Map by operation/constraint and privacy policy.

**C — Object storage returns `403`.**

*Analysis:* Service credentials may be wrong rather than the user lacking permission. Use a dependency adapter.

**D — Payment times out after sending command.**

*Analysis:* Outcome is unknown; use idempotency and reconciliation rather than blind retries.

**E — GraphQL formatter trusts any `extensions.code`.**

*Analysis:* Verify domain/validation error provenance and build a fresh public response instead of copying raw extensions.

**F — Error about another tenant's project includes `ownerId`.**

*Analysis:* Leaks unauthorized resource metadata. Enforce authz and existence-hiding policy.

**G — Handler turns failure into `200 OK`.**

*Analysis:* Never mask failure semantics. Check commit/rollback and report accurate state.

**H — Transaction hits serialization failure.**

*Analysis:* Perform bounded retries of the entire unit of work after rolling back, not just the failing statement.

**I — Team disables debug pages, yet a route still runs `res.json(err)`.**

*Analysis:* Public boundary tests still catch the leak; fix the handler.

**J — Logger writes all SQL params to a shared dashboard.**

*Analysis:* Safe responses are insufficient. Bound telemetry data and viewing permissions.

**K — Proxy emits errors with internal hostnames before reaching routes.**

*Analysis:* Mapping must cover reverse proxies and default error templates too.

**L — ORM upgrade changes constraint metadata.**

*Analysis:* Fallbacks must stay generic while updating adapters/regression tests—never expose raw messages to work around it.

## 42. Code Review Checklist

- [ ] Public error catalog defines codes, statuses, safe messages, and versioning.
- [ ] Unknown exceptions default to generic responses.
- [ ] Raw errors, stacks, causes, SQL/NoSQL queries, params, and secrets are never serialized.
- [ ] Mapping distinguishes parsers, validation, authn, authz, domain, dependencies, and bugs.
- [ ] Domain errors originate strictly from trusted server code and operation context.
- [ ] SQLSTATE/ORM codes are never copied into public messages.
- [ ] Unique conflicts map only when matching known constraints and resource privacy policies.
- [ ] Database permission errors never determine HTTP `403` for end users.
- [ ] Upstream HTTP/gRPC statuses/details are never blindly reflected.
- [ ] Authz by principal/tenant/resource/action runs independently of exception mapping.
- [ ] SQL values use bound parameters; identifiers and NoSQL operators use allowlists.
- [ ] RFC 9457 `detail` and extensions hold only approved data.
- [ ] GraphQL `errors`/`extensions` are masked without leaking ORM/driver internals.
- [ ] Transactions roll back properly with no fake successes.
- [ ] Retries are bounded and align with idempotency/unknown outcomes.
- [ ] Parser/auth/filter/gateway/streaming paths all enforce error policies.
- [ ] `requestId` is opaque, server-generated/validated, and not a capability token.
- [ ] Logging/tracing uses approved fields, redaction, ACLs, and retention.
- [ ] Raw bodies/`Authorization`/cookies/SQL bind values are not logged by default.
- [ ] Unit tests cover known/unknown mappings and spoofed public errors.
- [ ] Integration tests verify SQLSTATE/driver semantics where needed.
- [ ] Negative HTTP/GraphQL/gRPC tests verify canary SQL/stacks/secrets stay hidden.
- [ ] Database state and external side effects are checked after exceptions.
- [ ] Caches are tested against cross-tenant leakage and proxy default error pages.
- [ ] Framework/ORM/driver upgrades trigger regression tests.
- [ ] Runbooks exist for credential/PII disclosure incidents.

## 43. Rolling Out and Versioning Exception Mapping

Mapping changes can break clients relying on HTTP statuses or public codes. Suggested workflow:

1. Inventory consumers and currently used public codes.
2. Define schema/contract tests for status, code, and optional fields.
3. Review privacy/authorization and retry semantics for each code.
4. Add negative tests with canary SQL, secrets, and nested causes.
5. Test in staging with the exact intended framework/gateway config.
6. Monitor known-vs-unknown error rates and retry saturation.
7. Roll out via versioning/canary with a rollback plan.
8. Never enable public debug output just to resolve client mismatches.
9. Update SDK docs and support runbooks.

## 44. When Exception Mapping Is Found to Leak Data

If an API has exposed queries, stacks, tokens, or internal URLs:

1. Identify affected boundaries: endpoints, HTTP/GraphQL/gRPC, gateways, or logs.
2. Assess what could have leaked: schema metadata only vs. PII/credentials.
3. Stop leaks with a safe mapper and remove raw exception serialization.
4. Audit CDN/proxy caches, telemetry exports, logs, and dashboards.
5. Rotate/revoke secrets when incident policy requires.
6. Fix root causes in controllers, frameworks, ORMs, or formatters.
7. Independently audit SQL injection and authorization on the same paths.
8. Add regression tests containing fake canary strings.
9. Review sibling endpoints sharing the error mapper.
10. Share evidence via restricted channels; never paste raw secrets into public tickets.

## 45. Key Takeaways

- **Exception mapping** translates internal errors into a **public error contract**, rather than reformatting `error.message`.
- **Classify by error type and operation context**; never blindly copy SQLSTATE/ORM vendor codes or upstream statuses.
- **Known domain errors** become public only when confirmed by policy; **unknown exceptions default to generic responses**, keeping SQL/params/stacks/PII in access-restricted diagnostics.
- **RFC 9457** standardizes HTTP error structure but does not automatically make `detail` or extensions safe.
- **Retries, rollbacks, and idempotency** are distinct business/transaction decisions; mapping must never emit fake successes or duplicate side effects.
- **REST, GraphQL, gRPC, gateways, middleware, and workers** have distinct error paths that must be tested at real boundaries.
- **Correlation IDs and minimal structured telemetry** enable operations support without leaking exception internals.
- **Injection prevention, authorization, and exception mapping are independent layers.** Durable design combines **safe query APIs + proper permissions + typed domain errors + default-deny public mapping + data-minimized observability + end-to-end negative tests**.
