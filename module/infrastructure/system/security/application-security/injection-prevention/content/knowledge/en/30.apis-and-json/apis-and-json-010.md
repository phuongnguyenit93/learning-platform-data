# API errors without leaking queries

## Learning objectives

After this lesson, you will be able to:

- Explain why **API error responses** must never expose raw SQL/NoSQL queries, table/column names, internal schemas, connection strings, stack traces, account internals, bind parameter values, or sensitive data.
- Identify the boundaries **`untrusted input → query builder/driver → exception → HTTP/JSON serializer → caller`**, where internal diagnostics can accidentally become public output.
- Design a consistent **public error contract** with HTTP status codes, stable error codes, safe messages, field validations, `requestId` or `traceId`, and support mechanisms.
- Use **RFC 9457 Problem Details for HTTP APIs** when suitable, while distinguishing it from GraphQL, gRPC, and custom envelope error formats.
- Separate **internal error logs/telemetry** from client responses; govern redaction, sampling, retention, log-access permissions, and trace attributes.
- Implement illustrative central error handling in Node.js/Express, Python/FastAPI, Java/Spring, and GraphQL without leaking database driver or ORM queries.
- Distinguish **safe validation errors**, **authentication/authorization errors**, **not found**, **conflict**, **rate limits**, and **unexpected server failures**; prevent error-based enumeration.
- Test JSON responses, headers, debug modes, proxies/gateways, nested exception causes, logging, and error paths across GraphQL, mutations, and background jobs.

This lesson belongs to the **APIs and JSON** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module investigates injection when untrusted data is interpreted as queries, commands, or executable syntax—spanning SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—with defenses including parameterization, output encoding, testing, and context-aware controls. This topic focuses on **information disclosure through API errors**, not hiding errors to keep running unsafe queries. `SPECIAL_NOTE` for this lesson is empty.

## 1. Opening scenario: a query appears inside a JSON error

Suppose an order-lookup endpoint:

~~~http
GET /api/orders/o_123
Authorization: Bearer [token]
~~~

On an error path, an application might return:

~~~json
{
  "error": "DatabaseError",
  "message": "SQL failed: SELECT * FROM orders WHERE tenant_id = 't_1' AND order_id = 'o_123'",
  "stack": "Error: ... at OrderRepository.load (.../src/db/orders.js:42)",
  "databaseHost": "db-primary.internal"
}
~~~

**This is an anti-pattern.** Even when a SQL statement happens not to carry private secrets in one example, it exposes table structure, naming conventions, tenant-filtering logic, source file paths, and infrastructure topology. If the database driver includes bound parameters in exceptions, the response can leak PII, access tokens, or financial data.

A safer response for unexpected server failures:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Unable to process the request at this time.",
  "requestId": "req_8f3c2a"
}
~~~

The server keeps **detailed diagnostics inside an appropriately access-controlled observability system**, rather than forwarding raw exception objects into public JSON. `requestId` lets operators investigate incidents without publishing queries or stack traces.

**Remember:** Debuggability never requires showing clients SQL/NoSQL queries, stack traces, or connection details.

## 2. Nature of query disclosure through errors

**Query disclosure via API error** occurs when an API sends callers internal details about preparing, executing, or handling a query that callers do not need or have no permission to see.

Typical flow:

~~~mermaid
flowchart TD
  A["Untrusted request"] --> B["Validation / authorization"]
  B --> C["Repository / ORM / query builder"]
  C --> D["DB driver / datastore"]
  D --> E{"Error?"}
  E -->|"No"| F["Authorized data response"]
  E -->|"Yes"| G["Exception + cause + query + parameters"]
  G --> H{"Error handling policy"}
  H -->|"Raw serialization"| I["Public JSON leaks query / secrets"]
  H -->|"Sanitized mapping"| J["Safe HTTP status + error code + requestId"]
  H --> K["Restricted structured telemetry"]
  K --> L["Support/debugging via requestId"]
~~~

Errors can originate from any layer: parsers, resolvers, ORMs, drivers, databases, message brokers, or downstream services. **SQL syntax errors are not the only source leaking queries**; timeouts, constraint violations, deadlocks, permission denials, connection failures, and serialization errors can all carry internal details.

## 3. Information that must not appear in public errors

| Data inside exceptions/errors | Risk if made public | Handling |
| --- | --- | --- |
| SQL query text | Exposes tables/columns/filters and backend syntax | Omit; return public error code |
| NoSQL filters/aggregations | Exposes collection names, operators, internal query shape | Never return raw pipelines |
| Bind parameter values | May contain PII, secrets, tokens, tenant IDs | Omit; redact in logs |
| Connection strings / DSNs | May hold hostnames, usernames, passwords | Keep out of responses and uncontrolled logs |
| Table/column/index names | Exposes internal schema | Map to public business field names if needed |
| Stack traces / source paths | Reveals code layout, versions, and filesystem paths | Restricted internal telemetry only |
| ORM entity dumps | May expose hidden fields, tenant relations, and other records | Never serialize entities/exceptions |
| Nested exception causes | Frequently carry raw queries or secrets inside `cause` | Never expose cause chains |
| Request headers | Authorization/Cookie/API keys | Never copy raw headers into errors |
| Internal host/service addresses | Exposes network topology | Return public error codes |
| Driver/framework versions | Aids fingerprinting | Omit unnecessary debug metadata |
| PII from user input | Causes secondary exposure via responses/logs | Redaction and data minimization |

**Minimum disclosure principle:** Clients need to know **whether the request succeeded, what they can fix, and an incident reference**—not how the backend constructs queries or configures infrastructure.

## 4. API errors are an information sink

In injection lessons, we usually trace:

~~~text
Untrusted input → SQL/NoSQL query → Database
~~~

For error disclosure, also trace the return path:

~~~text
Untrusted input
   ↓
Query builder / execution
   ↓
Internal exception (SQL + params + stack)
   ↓
Global error handler / serializer
   ↓
HTTP JSON response to caller
~~~

Query text can be **sensitive metadata**, even when the SQL statement is safely parameterized.

Three independent boundaries:

1. **Query construction:** untrusted data never becomes unintended SQL/NoSQL syntax.
2. **Authorization:** valid queries never access unauthorized data.
3. **Error output:** internal exceptions never pass verbatim out over HTTP/JSON.

Blocking query leaks in errors **does not fix SQL injection** if code still concatenates strings; parameterizing queries **does not stop ORM loggers or API handlers from leaking queries**.

## 5. Failures that put queries into exceptions

Common cases:

- SQL syntax errors from malformed query generation.
- Missing tables/columns from out-of-sync schema migrations.
- Unique, foreign-key, or check constraint violations.
- Data type mismatches or overflows.
- Timeouts, deadlocks, lock waits, or transaction failures.
- Insufficient DB privileges.
- Malformed NoSQL filters, invalid aggregation stages, or bad indexes.
- Driver/ORM wrappers carrying `sql`, `query`, `parameters`, `original`, `parent`, or `cause` fields.
- GraphQL resolvers passing repository exceptions into `errors` or `extensions`.
- Logging middleware serializing full error objects and reusing them as responses.

An exception can wrap **multiple layers**, e.g., application error → ORM error → driver error. Deleting `error.message` while still JSON-serializing the whole `error` object does not stop leaks from nested properties.

## 6. From exception objects to JSON responses: anti-pattern

Node.js/Express:

~~~js
// UNSAFE: illustrates mistake to avoid.
app.get("/api/orders/:id", async (req, res) => {
  try {
    const order = await repo.findById(req.params.id);
    res.json(order);
  } catch (err) {
    res.status(500).json({
      error: err,
      message: err.message,
      stack: err.stack,
      cause: err.cause
    });
  }
});
~~~

Some ORM/driver exceptions include query text, parameters, or connection metadata. Depending on how serializers traverse properties, returning `err` directly exposes far more fields than intended.

**Never use `res.json(err)` or `JSON.stringify(error, Object.getOwnPropertyNames(error))` to debug directly in production responses.** Enumerating own property names readily leaks hidden/internal fields.

Solution: a **central error boundary** returning solely a **code-constructed public error DTO**, never copying arbitrary keys from exceptions.

## 7. What makes a safe public error contract?

A useful public error response typically contains:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process request.",
  "requestId": "req_8f3c2a"
}
~~~

Or uses Problem Details (Section 12).

Fields to consider:

| Field | Purpose | Rules |
| --- | --- | --- |
| HTTP status | Protocol-level error class | Follow standard 4xx/5xx semantics |
| `code` | Stable machine-readable client code | Server constant, never raw driver codes |
| `message`/`detail` | Safe, clear explanation | Never include queries, stacks, or secrets |
| `requestId` | Correlate incidents and logs | Opaque, server-generated |
| `fieldErrors` | Input validation failures | Only public contract field names |
| `retryAfter` | Retry guidance if appropriate | Never leak backend timing/topology |
| `documentationUrl` | Link to error documentation | Trusted server-owned URL |

Depending on the API, `type`, `title`, `status`, `detail`, and `instance` per RFC 9457 may fit. **Never put exception class names or raw error objects inside `details`** in the name of helpful debugging.

## 8. Distinguishing client errors from server errors

Example classification:

| Scenario | Suitable HTTP status | Public message |
| --- | --- | --- |
| Malformed JSON syntax | `400 Bad Request` | "Invalid JSON payload." |
| Input fails schema | `400` or `422` per contract | "Request data is invalid." |
| Unauthenticated | `401 Unauthorized` | "Authentication required." |
| Authenticated but unauthorized | `403 Forbidden` or `404` per anti-enumeration policy | "Access denied." |
| Resource does not exist | `404 Not Found` | "Resource not found." |
| Business conflict | `409 Conflict` | "Resource conflict." |
| Too many requests | `429 Too Many Requests` | "Rate limit exceeded." |
| Unexpected internal failure | `500 Internal Server Error` | "Unable to process request." |
| External dependency outage | `502`/`503`/`504` per architecture | "Service temporarily unavailable." |

**Not every database error must return `500`:** a unique constraint can be **explicitly mapped** to business error `409` when the API knows which operation collided—without echoing the raw constraint message.

HTTP statuses must reflect the contract and retry policy; avoid classifying errors via `message.includes("duplicate")` when drivers expose structured error codes.

## 9. Errors without leaking queries vs. "hiding everything"

Never respond to every error with:

~~~json
{"error": "Something went wrong"}
~~~

even when the user merely mistyped an email format. Overly vague error contracts frustrate users and clients needlessly.

Example safe input validation error:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Request data is invalid.",
  "fieldErrors": [
    {"field": "email", "code": "INVALID_FORMAT"}
  ],
  "requestId": "req_8f3c2a"
}
~~~

Conditions:

- `email` is a **public request-schema field**, not internal column `customers.email_normalized` or a raw ORM property path.
- Field errors disclose only information the caller is authorized to know.
- Do not reflect **input values** carrying tokens/PII in messages by default.
- Never return internal validator regexes, SQL constraints, or raw stacks.
- Provide actionable guidance using wording matched to sensitivity.

**Actionable client diagnostics** and **detailed operator debugging** are two distinct deliverables.

## 10. SQL errors: before and after sanitization

Illustrative raw exception:

~~~text
DatabaseError:
  SQL: SELECT ... FROM payment_methods WHERE tenant_id = $1
  parameters: ["tenant-42"]
  constraint: payment_methods_owner_fk
  at PaymentRepository...
~~~

Never expose publicly:

~~~json
{
  "error": "payment_methods_owner_fk",
  "sql": "SELECT ... FROM payment_methods WHERE tenant_id = $1",
  "parameters": ["tenant-42"],
  "stack": "at PaymentRepository..."
}
~~~

When a transaction endpoint hits an unexpected DB error, the public response needs only:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Request could not be completed. Please try again later.",
  "requestId": "req_45e21d"
}
~~~

Internal logs/traces can record **error category, operation/repository name, allowlisted DB vendor code, latency, and requestId**, without dumping full SQL or bind values into every log. For query performance profiling, store vetted **query templates/fingerprints** and metrics under strict access controls to avoid data leaks.

## 11. NoSQL/API query errors must be sanitized too

A MongoDB/Elasticsearch/search query might run:

~~~json
{
  "filter": {
    "tenantId": "t_1",
    "status": {"$in": ["ACTIVE"]}
  },
  "projection": {"internalMemo": 0}
}
~~~

If the driver reports a malformed aggregation or invalid operator, its message/stack can contain **collection names, pipeline stages, or query objects**. Returning raw exceptions to the API reveals internal filter policies, indexes, or unpublished fields.

Defenses:

- Never pass raw filters, projections, aggregation pipelines, or driver errors into responses.
- Build queries using **code-owned typed filter/sort allowlists**, never letting clients supply arbitrary operators.
- Validate value types and condition counts.
- Map known business errors → business codes; unknown errors → generic server errors.
- Log operation categories and metadata sufficient for triage, **never dumping full BSON/JSON filters** containing PII.
- Apply the same rule to LDAP/XPath, templates, command runners, and GraphQL resolvers: **one parser's query text must never become the public error of the next layer**.

## 12. RFC 9457 Problem Details: a contracted error structure

RFC 9457 defines **Problem Details for HTTP APIs**, typically served with media type `application/problem+json` and standard members:

~~~json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Invalid data",
  "status": 422,
  "detail": "One or more fields need correction.",
  "instance": "/problems/req_8f3c2a"
}
~~~

Key members:

- `type`: identifies the **problem type**, ideally a stable API-defined URI; `about:blank` may be used for generic problems.
- `title`: short summary, usually constant for the same problem type.
- `status`: matching HTTP status; the HTTP status line remains authoritative.
- `detail`: caller-appropriate explanation, **containing zero internal implementation details**.
- `instance`: reference to this specific occurrence; need not be a publicly dereferenceable URL.
- Can carry API-defined **extension members**, such as `requestId`, `code`, or `invalidParams`.

**Problem Details does not sanitize content automatically.** Putting a SQL exception into `detail` still leaks queries even though the JSON conforms to the RFC.

## 13. Safe and unsafe Problem Details examples

Safe for unexpected backend failures:

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Unable to complete the request at this time.",
  "requestId": "req_8f3c2a"
}
~~~

Unsafe:

~~~json
{
  "type": "https://api.example.test/problems/sql-error",
  "title": "SQL Error",
  "status": 500,
  "detail": "SELECT * FROM customers WHERE email = 'person@example.test' failed",
  "sql": "SELECT * FROM customers WHERE email = 'person@example.test'",
  "driver": "postgres",
  "stack": "at .../repositories/customer.js:71"
}
~~~

Even if an API documents problem types publicly, **an internal 500 error must never leak tenants, emails, schemas, or backend implementation details**.

If your API already has a custom error envelope, migrating everything to Problem Details immediately is not mandatory; what matters is a **stable contract, explicit mapping, and safe contents**.

## 14. Public error codes must not be verbatim DB error codes

A database driver may report:

~~~text
code=23505
constraint=users_email_key
detail=Key (email)=(...) already exists
~~~

An error mapper should never forward raw `constraint`, `detail`, or query text into responses.

Specific **known error codes** can map to business outcomes:

~~~text
DB unique violation while creating a slug
    ↓
Business error: SLUG_ALREADY_IN_USE
    ↓
HTTP 409 + safe message
~~~

Yet if a unique constraint involves **registration email**, returning "Email already exists" can enable **account enumeration**. In that case, privacy/authorization policies may call for generic messages or dedicated verification flows.

**Driver error codes are internal classification signals**, not default public API vocabulary.

## 15. Error mapper: permit only defined public errors

Concept:

~~~text
Known public domain errors:
  VALIDATION_ERROR
  AUTH_REQUIRED
  ACCESS_DENIED
  NOT_FOUND
  RESOURCE_CONFLICT
  RATE_LIMITED

Unknown exception:
  INTERNAL_ERROR
~~~

Do not attempt to "scrub" arbitrary exception messages by stripping `SELECT` or `SQL`. They can still contain differently formatted queries, parameters, or unredacted nested causes.

Instead:

1. Define application-controlled **business error types/codes**.
2. For known errors, map to HTTP status, public code, and safe title/detail.
3. For unknown errors, return a **generic 500**.
4. Attach a server-generated `requestId`.
5. Send original exceptions to **internal observability** with redaction and access controls.
6. Never copy arbitrary properties from exceptions into JSON.

**Allowlisting public fields and public error codes** is far safer than trying to blocklist "dangerous" keywords inside raw messages.

## 16. Central error handling: one public exit gate

A system may expose many endpoints:

~~~text
/api/users
/api/orders
/api/payments
/api/reports
/graphql
~~~

If each endpoint writes its own `catch` returning `error.message`, one route can leak queries even after other routes were fixed.

Recommended architecture:

~~~mermaid
flowchart TD
  R["Router / Controller / GraphQL resolver"] --> S["Service / Repository"]
  S --> D["Database / downstream"]
  D --> E["Application exception"]
  E --> M["Error classification"]
  M --> P["Public error DTO factory (allowlist)"]
  M --> L["Restricted telemetry + requestId"]
  P --> O["HTTP/JSON response"]
  E -. "Never serialize raw object" .-> X["Raw message / sql / stack / cause"]
~~~

Principles:

- The central handler accepts only **known public error types** or **unknown internal errors**.
- Unknown internal errors never copy `err.message` into responses.
- Public fields are **freshly constructed** from controlled constants/mappings.
- Domain exceptions count as safe **only when constructed with fixed templates**, never embedding raw data or driver causes in public messages.
- Every request path—including background jobs, GraphQL, and batches—needs an equivalent policy.
- `requestId` and audit/telemetry enable debugging without exposing implementation details.

## 17. Node.js/Express: defining controlled public errors

Express example:

~~~js
class PublicApiError extends Error {
  constructor(code, status) {
    super(code);
    this.name = "PublicApiError";
    this.code = code;
    this.status = status;
  }
}

const PUBLIC_ERRORS = Object.freeze({
  VALIDATION_ERROR: {
    status: 400,
    detail: "Request data is invalid."
  },
  ACCESS_DENIED: {
    status: 403,
    detail: "Permission denied for this request."
  },
  NOT_FOUND: {
    status: 404,
    detail: "Resource not found."
  },
  RESOURCE_CONFLICT: {
    status: 409,
    detail: "Resource conflict."
  }
});

function classifyPublicError(error) {
  if (error instanceof PublicApiError &&
      Object.hasOwn(PUBLIC_ERRORS, error.code) &&
      PUBLIC_ERRORS[error.code].status === error.status) {
    return {
      code: error.code,
      ...PUBLIC_ERRORS[error.code]
    };
  }

  return {
    code: "INTERNAL_ERROR",
    status: 500,
    detail: "Unable to process the request at this time."
  };
}
~~~

Here `PublicApiError` carries only a **fixed code**, never taking `sql`, `parameters`, or `stack` as public fields.

Note: an internal module could still throw `PublicApiError("NOT_FOUND", 404)` in the wrong context. Code review must ensure only **intentional business outcomes** instantiate public error types. Never classify errors using `if (err.message.includes("sql"))`.

## 18. Node.js/Express: `requestId` and end-of-chain error middleware

Continuing from above:

~~~js
const express = require("express");
const crypto = require("node:crypto");

const app = express();

app.use((req, res, next) => {
  // Generate ID server-side; never trust raw untrusted X-Request-ID.
  req.requestId = crypto.randomUUID();
  res.setHeader("X-Request-ID", req.requestId);
  next();
});

app.use(express.json({limit: "64kb"}));

app.get("/api/orders/:id", async (req, res, next) => {
  try {
    // req.principal/req.tenantId are assumed verified and set by auth
    // middleware, never from raw query/body.
    const order = await orderService.findVisible({
      id: req.params.id,
      principal: req.principal,
      tenantId: req.tenantId
    });

    if (!order) {
      throw new PublicApiError("NOT_FOUND", 404);
    }
    res.json(order);
  } catch (error) {
    // Compatible with Express 4 as well.
    next(error);
  }
});

app.use((error, req, res, next) => {
  // Minimal operational error event; see logging section.
  logSafeFailure({
    requestId: req.requestId,
    operation: "http.request",
    category: classifyPublicError(error).code,
    exceptionType: error?.constructor?.name ?? "Unknown"
  });

  if (res.headersSent) {
    return next(error);
  }

  const publicError = classifyPublicError(error);

  res.setHeader("Cache-Control", "no-store");
  res.status(publicError.status).json({
    code: publicError.code,
    message: publicError.detail,
    requestId: req.requestId
  });
});
~~~

`orderService`, `logSafeFailure`, and auth middleware are **business pseudocode**. In production, derive principal/tenant context from real authentication, authorize before repository queries, apply request limits, and configure logging. Error middleware must be registered **after all routes**.

**Never do this:**

~~~js
// Never put raw exception properties into public responses.
res.status(500).json({
  ...error,
  message: error.message,
  cause: error.cause
});
~~~

If headers were already sent during streaming and an error occurs mid-stream, **you cannot safely switch to a new JSON error response**; terminate/close the stream per framework rules, log internal telemetry, and design streaming protocols appropriately.

## 19. Node.js: isolating ORM/driver errors

A repository catching DB errors:

~~~js
async function createOrder(db, command, context) {
  try {
    return await db.query(
      "INSERT INTO orders (tenant_id, customer_id) VALUES ($1, $2) RETURNING id",
      [context.tenantId, command.customerId]
    );
  } catch (error) {
    // Never expose error.message/sql/parameters at the public boundary.
    // Without a safe business mapping, keep it an unexpected error.
    throw error;
  }
}
~~~

This **does not swallow driver errors inside the repository**; the central error middleware maps unknown errors to generic `500`. Deployments may wrap them in a custom internal error carrying a safe category:

~~~js
class RepositoryFailure extends Error {
  constructor(operationId, cause) {
    super("Repository operation failed", {cause});
    this.operationId = operationId; // server-defined, never SQL text.
  }
}
~~~

`cause` stays solely in-process or in restricted telemetry, **never exported to JSON**. Never implement a custom `toJSON()` that serializes the whole chain.

To map a unique constraint to `409`, map only when both the driver error code and **operation context** match a reviewed business case; never echo constraint names or unique values. For sensitive fields, `409` responses can be abused to enumerate accounts.

## 20. Python/FastAPI: public errors and unexpected exceptions

FastAPI example:

~~~python
from uuid import uuid4
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI(debug=False)

@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", "unavailable")

    # Record category + requestId into controlled telemetry.
    # Never reflect repr(exc), stack, SQL, or bind values into JSON.
    log_safe_failure(
        request_id=request_id,
        category="INTERNAL_ERROR",
        exception_type=type(exc).__name__
    )

    return JSONResponse(
        status_code=500,
        headers={"Cache-Control": "no-store",
                 "X-Request-ID": request_id},
        content={
            "code": "INTERNAL_ERROR",
            "message": "Unable to process the request at this time.",
            "requestId": request_id
        }
    )
~~~

`log_safe_failure` is a telemetry helper you implement. This is not a full application; middleware and exception handlers must be ordered properly with the framework/ASGI server. For `HTTPException`, request validation errors, and known domain errors, register dedicated exception handlers returning appropriate messages instead of turning everything into `500`.

**Important:** `debug=False` prevents default debug tracebacks, yet **does not replace proper handlers** if route code manually runs `return {"detail": str(exc)}`.

## 21. FastAPI: validation errors disclose only declared fields

For an API receiving:

~~~python
from pydantic import BaseModel, Field

class CreateReportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    max_rows: int = Field(ge=1, le=1000)
~~~

The framework returns validation errors automatically. Depending on stack/version, default error representations may include **input values**, locations, types, and validator messages. For APIs handling secrets or PII, configure a **custom validation error formatter**.

A minimal response:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Request data is invalid.",
  "fieldErrors": [
    {"field": "name", "code": "REQUIRED"},
    {"field": "max_rows", "code": "OUT_OF_RANGE"}
  ]
}
~~~

Before deploying a custom formatter, ensure:

- `field` is a **public DTO name**, never a stack frame or internal DB column path.
- Raw input values for passwords, tokens, PINs, or secrets are never echoed.
- Full model constraints are not disclosed if they reveal internal permission logic.
- API clients can still fix errors using stable codes and documentation.
- Unit/integration tests verify field paths and redaction on live APIs.

## 22. Java/Spring: `RestControllerAdvice` for unknown errors

In Spring MVC, a global error handler can emit solely a safe DTO:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import java.util.Map;

@RestControllerAdvice
public class ApiErrorAdvice {

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> unexpected(
        Exception exception, HttpServletRequest request
    ) {
        String requestId = (String) request.getAttribute("requestId");
        if (requestId == null) {
            requestId = "unavailable";
        }

        // Record error class/correlation ID to controlled telemetry;
        // never send exception.getMessage(), rootCause, or SQL.
        safeLog("INTERNAL_ERROR", requestId,
                exception.getClass().getSimpleName());

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"
            ))
            .body(Map.of(
                "type", "about:blank",
                "title", "Internal Server Error",
                "status", 500,
                "detail", "Unable to process request.",
                "requestId", requestId
            ));
    }

    private void safeLog(
        String category, String requestId, String exceptionType
    ) {
        // Placeholder: invoke structured logger/telemetry.
    }
}
~~~

Real-world requirements:

- `requestId` must be generated by a trusted servlet filter/middleware or tracing infrastructure.
- Define separate handlers for **known domain errors**, validation, and authorization per contract.
- Configure logging, proxies, and error pages consistently so stack traces never leak via another route.
- On Spring 6+, you may construct official `ProblemDetail` objects instead of Maps, per contract.
- `@ExceptionHandler(Exception.class)` does not catch errors thrown **outside the controller path**, such as security filter chains or gateways; audit the entire pipeline.

## 23. Spring Boot: inspect default framework errors

Beyond custom handlers, test errors occurring before controllers run:

- JSON deserialization failures.
- Missing/invalid query parameters.
- Oversized request bodies.
- Authentication/authorization inside the security filter chain.
- Unsupported content types or HTTP methods.
- Unhandled exceptions in controllers/services.
- Async requests, streaming responses, and downstream calls.
- Framework error servlets/paths and proxy errors.

Settings controlling **stack traces, exception messages, and binding errors** in default error attributes vary across versions and environments. Never enable verbose error attributes in production for troubleshooting and forget to disable them.

Prefer **integration tests against the deployed stack**; source-code settings alone do not prove API gateways or filters sanitize all error responses.

## 24. GraphQL: resolver errors can surface inside `errors`

GraphQL typically wraps responses in an envelope:

~~~json
{
  "data": {
    "product": null
  },
  "errors": [
    {
      "message": "Unable to load product.",
      "path": ["product"],
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR"
      }
    }
  ]
}
~~~

Many GraphQL servers return HTTP `200` when execution hits a field error and partial `data` is returned; parse/validation/transport errors may return other statuses. **Never mechanically apply the REST rule "every internal error is HTTP 500" to GraphQL responses** without checking your GraphQL-over-HTTP contract.

Risks:

- Resolvers throwing ORM/driver exceptions containing raw SQL in `.message`.
- GraphQL servers automatically attaching `.stacktrace`, `.exception`, `.originalError`, or debug extensions.
- Field paths, error suggestions, or internal type names unintentionally exposing schemas.
- Nullable/non-null fields triggering **null bubbling** without stripping error details.
- Partial resolver `data` exposing fields lacking permission checks.

Protection requires a dedicated **GraphQL error formatter/masking layer** paired with field-level authorization inside resolvers.

## 25. Apollo Server: `formatError` creates a fresh public error

On Apollo Server versions supporting `formatError`, an illustrative policy:

~~~js
const {ApolloServer} = require("@apollo/server");

const ALLOWED_GRAPHQL_CODES = new Set([
  "BAD_USER_INPUT",
  "UNAUTHENTICATED",
  "FORBIDDEN",
  "NOT_FOUND"
]);

const server = new ApolloServer({
  typeDefs,
  resolvers,
  includeStacktraceInErrorResponses: false,
  formatError(formattedError) {
    const originalCode = formattedError.extensions?.code;
    const code = ALLOWED_GRAPHQL_CODES.has(originalCode)
      ? originalCode
      : "INTERNAL_SERVER_ERROR";

    const message = ({
      BAD_USER_INPUT: "Invalid input.",
      UNAUTHENTICATED: "Authentication required.",
      FORBIDDEN: "Access denied.",
      NOT_FOUND: "Resource not found.",
      INTERNAL_SERVER_ERROR: "Unable to process request."
    })[code];

    return {
      message,
      extensions: {code}
    };
  }
});
~~~

**Notes on the example:**

- `typeDefs`/`resolvers` and auth context must be provided by your application.
- Production may preserve `locations`, `path`, or `extensions.requestId` per client contract, while **never copying arbitrary `extensions`** from driver errors.
- Do not blindly trust `extensions.code` if untrusted resolvers/plugins can set `FORBIDDEN` or `BAD_USER_INPUT` alongside raw messages. Only errors **explicitly thrown by server code** count as public domain errors; unknown → generic.
- To preserve helpful GraphQL validation errors, build an explicit mapper and test syntax/names against your server version.
- `includeStacktraceInErrorResponses: false` curbs stack traces, **without guaranteeing `message`/`extensions` are safe**.

Never return raw `formattedError.message` when it could contain SQL/NoSQL queries.

## 26. GraphQL field paths and errors can leak indirectly

A GraphQL error may contain:

~~~json
{
  "message": "Database failure",
  "path": ["order", "customer", "privateNotes"],
  "locations": [{"line": 7, "column": 5}]
}
~~~

`path` is the query selection path tied to the error, not necessarily raw SQL. Yet if `privateNotes` should not be exposed, leaking it in the error path reflects a **schema exposure or authorization flaw**.

Check:

- Should the field even exist in the public schema?
- Does auth run **before reading data**?
- On field failure, does the API reveal internal resolver names or SQL columns?
- Do query validation suggestions and GraphQL errors obey disclosure policies?
- When clients use aliases, `path` uses the response key rather than backend column names.
- Can partial `data` return fields the user is unauthorized to view?

**Error masking never fixes missing field authorization**; both layers must exist.

## 27. gRPC and event/API errors must also separate metadata

In microservices, a DB error can traverse:

~~~text
Database → Service A → gRPC/HTTP Service B → API gateway → Client
~~~

If Service A puts raw exceptions into gRPC status `details`, Service B may forward those details into public JSON.

Establish inter-service contracts:

- Structured error codes from a **defined enum/set**.
- Human-readable public messages kept separate from internal diagnostics.
- Never embed query text or bind values inside gRPC status `details` visible to untrusted callers.
- Metadata/trailers must not hold secrets, DB credentials, or tokens.
- Gateways must never perform `detail = upstreamError.message` across protocol boundaries.
- Internally use `traceId`/`spanId` and service operation categories for debugging.

**One service calling another does not make the entire error chain trusted for public display.**

## 28. Correlation IDs: debugging without exposing internals

Each request generates:

~~~text
requestId: req_8f3c2a
traceId:   4a45...  (opaque trace identifier)
~~~

Public response:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Unable to complete request.",
  "requestId": "req_8f3c2a"
}
~~~

Internal telemetry:

~~~json
{
  "requestId": "req_8f3c2a",
  "service": "orders-api",
  "operation": "orders.read",
  "errorCategory": "DEPENDENCY_FAILURE",
  "durationMs": 245
}
~~~

Operators do not need raw SQL/queries in public responses to trace incidents via `requestId`.

Policies:

1. Server-generate `requestId`, or **validate/normalize** if received from a trusted gateway.
2. Never echo long or arbitrary attacker-chosen request-id strings, preventing log injection and header issues.
3. Return via `X-Request-ID` header and error body per contract.
4. Trace IDs must never embed PII, card numbers, emails, or request contents.
5. Logs/traces need access controls, retention limits, and redaction.
6. Distinguish **incident-lookup IDs** from **capability tokens**: knowing a `requestId` grants zero access to read logs.

## 29. Keeping queries out of APIs while still protecting logs

A generic public response is insufficient if internal logs dump:

~~~text
ERROR requestId=req_8f3c2a
sql="SELECT ... WHERE email = 'person@example.test'"
bindParameters="[SECRET-TEST-TOKEN]"
authorization="Bearer [token]"
connectionString="postgres://user:[password]@db-internal/..."
~~~

When logs are widely shared, shipped to external SaaS observability tools, exported to CSV, or retained indefinitely, data still leaks.

Classify outputs clearly:

- **Public responses:** public error code, reviewed message, `requestId`.
- **Application logs:** prefer operation ID, error category, duration, `requestId`, dependency category.
- **Restricted diagnostics:** where truly required, govern stacks/query templates with masking, strict ACLs, retention, and audits.
- **Metrics:** error counts by stable codes; never use raw queries or inputs as labels.
- **Incident evidence:** collect only necessary data under controlled processes.

Never turn on broad ORM parameter logging or SQL tracing in production just to debug a minor issue. If raw evidence is ever needed, scrub and restrict viewer permissions; **never promote it into public responses**.

## 30. Operation IDs and query fingerprints

An internal event can record:

~~~json
{
  "requestId": "req_8f3c2a",
  "operationId": "orders.findVisibleById.v2",
  "errorCategory": "DB_TIMEOUT",
  "durationMs": 1200
}
~~~

In large systems, query fingerprints or normalized templates help group failures by call site. However, some APM tools automatically capture literal values, stored-procedure arguments, comments, or full SQL statements. **Never assume library-generated fingerprints automatically scrub all PII.**

Rules:

1. Prefer server-code-defined operation names/IDs.
2. When storing query templates, verify scrubbing on your actual agent version.
3. Never use query text as high-cardinality metric labels.
4. Never store bind parameters or full request bodies by default.
5. Restrict log/trace viewing access and enforce retention/expiry.
6. Never include query fingerprints or trace details in public errors without valid justification.

## 31. Structural redaction instead of keyword replacement

A weak measure:

~~~js
// INSUFFICIENT: tries to mask only one password pattern inside message.
const safe = error.message.replace(
  /password=[^\s]+/i,
  "password=[REDACTED]"
);
~~~

Secrets can live inside bind arrays, SQL literals, JSON parameters, nested `cause`, ORM `original`, headers, Cookies, connection strings, `toJSON`, or user-triggered exception messages.

Lower-risk option:

~~~js
const allowedEvent = {
  requestId: trustedRequestId,
  operationId: "orders.read.v2",
  category: "DB_FAILURE",
  durationMs: Math.max(0, durationMs)
};

restrictedLogger.warn(allowedEvent);
~~~

**Never pass raw error objects to structured loggers hoping formatters will strip sensitive fields.** When stacks must enter restricted diagnostic channels, mask against real data formats, cap length, check nested properties, restrict access, and test collector/export pipelines. Redaction is defense in depth; **not collecting sensitive data in the first place** is stronger.

## 32. Error-based enumeration without leaking SQL text

An API may hide SQL completely yet still reveal user/resource existence through differing responses:

~~~text
Input A → 404 NOT_FOUND
Input B → 403 ACCESS_DENIED
Input C → 409 "Email already exists"
Input D → 500 with different message
~~~

This can create **account/resource enumeration** or side channels depending on the API.

Check:

- Is the caller authorized to know whether the record exists?
- Should signup or password-reset disclose whether an email is registered?
- Are unique constraints on private fields mapped to overly specific messages?
- Do HTTP status, response size, or latency vary with sensitive data?
- Are tenant/owner filters included in the query before returning results?
- Are rate limiting and multi-request probing detection active?

Not all APIs must collapse every error: internal admin tools may legitimately return detailed conflicts to authorized staff. Yet policies **preventing unauthorized existence disclosure** must be designed alongside hiding queries.

## 33. Timing and error status belong to the disclosure surface too

An endpoint may return identical `404` for nonexistent records and another tenant's records, yet one code path calls extra services, creating measurable latency differences.

Mitigations:

1. Push tenant/owner constraints directly into repository queries where appropriate.
2. Perform authorization checks before loading unnecessary data.
3. Avoid conversions, casts, or schema errors that trigger only when an ID belongs to another tenant.
4. Enforce quotas, rate limits, and probing alerts.
5. Never promise strict constant-time guarantees at HTTP/DB scale when architecture cannot sustain them.

**A response containing zero SQL does not guarantee zero information disclosure through status or timing.**

## 34. Gateways, proxies, and caches can emit different errors from handlers

A stack may look like:

~~~text
Client → CDN → API gateway → service → ORM → DB
~~~

Easy-to-miss leaks:

- Gateway reflecting raw `upstreamError.message`.
- Reverse proxy serving default error pages with versions or internal hostnames.
- CDN caching an error containing Tenant A's data and serving it to Tenant B.
- WAF injecting raw queries or bodies into error pages.
- APM agents injecting SQL statements or internal topology into tracing headers.
- Frameworks dumping stack traces when middleware throws before controllers.
- Streaming responses that already flushed headers and cannot switch to safe JSON errors.

**Test at the public entry point** seeing exactly what clients see: status, headers, body, content type, cache directives, default error pages, and all exception paths. For sensitive or authenticated responses, consider `Cache-Control: no-store` per contract.

## 35. Errors before the controller still need a disclosure policy

Layers that can raise exceptions:

~~~text
HTTP parser
   ↓
Router / auth middleware / JSON parser
   ↓
Schema validation
   ↓
Controller / resolver
   ↓
Repository / driver / downstream
~~~

Outside controllers, failures also arise in:

- Malformed JSON, invalid encodings, oversized bodies.
- Invalid JWTs, expired sessions, CORS/CSRF denials.
- Route/method not found, upload parsers.
- Rate limiting and gateway timeouts.
- GraphQL parse/validation errors.
- WebSocket/subscription operations.
- Streaming errors after response start.
- Background task callbacks or webhook responses.

Every error need not return `500` with an identical body, yet every public error path must avoid leaking raw queries, stacks, or secrets. `debug=false` helps, but does not replace testing and safe error mapping.

## 36. Never echo raw input inside validation errors

Raw request example:

~~~json
{
  "email": "person@example.test",
  "accessToken": "[secret]",
  "filter": "example"
}
~~~

A naive validator emitting:

~~~text
Invalid request: {"email":"person@example.test","accessToken":"[secret]"}
~~~

leaks PII and tokens into responses or logs. Replace with:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Request data is invalid.",
  "fieldErrors": [
    {"field": "accessToken", "code": "INVALID"}
  ]
}
~~~

Return solely **public DTO field names** and reviewed error codes. Avoid echoing raw values, regexes, or DB column names. If a UI genuinely needs to reflect input for user correction, do so deliberately with schemas and contextual output encoding.

## 37. Errors from other parsers must stay internal too

| Backend subsystem | Sensitive exception contents |
| --- | --- |
| OS command runner | `argv`, `stderr`, file paths, environment |
| LDAP | Filters, DNs, bind principals, directory layout |
| XPath/XQuery | Expressions and document paths |
| Template engine | Template source, file paths, engine internals |
| Downstream GraphQL | Resolver names and service errors |
| Search/index service | Query DSL, internal fields/index names |
| Cloud storage SDK | Bucket names, keys, endpoints |
| Deserializer | Class/type names, source data |
| SQL/NoSQL driver | Queries, parameters, tables/collections |

Never return raw `stderr`, parser errors, or expression text from another backend to callers. Remember that **error boundaries do not replace sink defenses**: SQL still needs parameter binding, NoSQL needs allowlists, LDAP/XPath need contextual escaping, CLI needs safe APIs, and templates need template/data separation.

## 38. Auth, retry, and rate-limit errors need their own contracts

An authentication failure should never say:

~~~json
{
  "message": "JWT signature failed; expectedAudience=internal-admin; keyId=kid_17"
}
~~~

Instead return:

~~~json
{
  "code": "AUTH_REQUIRED",
  "message": "Authentication credentials are invalid or expired."
}
~~~

Never expose raw JWTs, signing-key internals, internal identity providers, or username lookup SQL.

For `429` or retryable `503` responses, guide clients with `Retry-After` when suitable:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Type: application/json
~~~

~~~json
{
  "code": "RATE_LIMITED",
  "message": "Rate limit exceeded.",
  "requestId": "req_8f3c2a"
}
~~~

Never disclose internal rate-limiter keys, DB/Redis topology, or quota bypass rules. Never encourage infinite retries on validation or authorization errors that cannot succeed without changing the request.

## 39. Minimal structured logging event

Illustrative internal event:

~~~json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "requestId": "req_8f3c2a",
  "operationId": "orders.read.v2",
  "errorCategory": "DB_TIMEOUT",
  "httpStatus": 500,
  "durationMs": 1180,
  "dependency": "orders-database"
}
~~~

Omit fields like:

~~~text
sql
bindParameters
rawRequestBody
authorizationHeader
cookie
password
connectionString
stackDump
~~~

To keep events safe:

- Take `operationId` and `errorCategory` from code-managed sets.
- Generate or verify `requestId` server-side.
- Keep raw queries out of metric labels and default log attributes.
- Bound string lengths, event counts, and retention.
- For `dependency`, use a service identifier or category rather than internal IPs.
- When stack traces are needed during investigations, send them to restricted diagnostic channels with masking and ACLs.
- Audit log exporters and collectors too, not just the application logger call.

**If the logger fails, the API must still return a safe error.** Never fall back to sending raw exceptions to clients.

## 40. Unit test: raw SQL/parameters never appear in HTTP JSON

Assuming the application exposes a test seam:

~~~js
const {createApp} = require("./app");
const request = require("supertest");
const test = require("node:test");
const assert = require("node:assert/strict");

test("database error does not leak query or secrets", async () => {
  const error = new Error(
    "Query failed: SELECT * FROM internal_accounts"
  );

  error.sql =
    "SELECT * FROM internal_accounts WHERE api_key = $1";
  error.parameters = ["SECRET-TEST-TOKEN"];
  error.cause = new Error("db-internal.example.test:5432");

  const app = createApp({
    repository: {
      loadOrder: async () => { throw error; }
    },
    logSafeFailure: () => {}
  });

  const response = await request(app)
    .get("/api/orders/o_123");

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const responseText = JSON.stringify(response.body);
  for (const forbidden of [
    "SELECT",
    "internal_accounts",
    "SECRET-TEST-TOKEN",
    "db-internal.example.test",
    "parameters",
    "stack",
    "cause"
  ]) {
    assert.equal(responseText.includes(forbidden), false);
  }
});
~~~

`createApp` is a **hypothetical test factory** wired into your project's app structure; Section 18 would similarly be structured to inject repositories and loggers. Use **synthetic canary strings**, never real credentials or emails.

Tests should inspect responses through **real HTTP serialization**, as frameworks may serialize `Error` objects and nested properties differently from unit mappers. Scanning a few forbidden substrings catches known regressions rather than proving universal safety across all exceptions.

## 41. Unit test: mapping known and unknown errors

For `PublicApiError` and `classifyPublicError` from Section 17:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("known validation error maps to public code", () => {
  const mapped = classifyPublicError(
    new PublicApiError("VALIDATION_ERROR", 400)
  );

  assert.deepEqual(mapped, {
    code: "VALIDATION_ERROR",
    status: 400,
    detail: "Request data is invalid."
  });
});

test("unknown driver exception becomes generic error", () => {
  const error = new Error(
    "SELECT * FROM accounts WHERE password = '[secret]'"
  );

  assert.deepEqual(classifyPublicError(error), {
    code: "INTERNAL_ERROR",
    status: 500,
    detail: "Unable to process the request at this time."
  });
});

test("forged error-code objects are not trusted", () => {
  const fake = {
    code: "VALIDATION_ERROR",
    status: 400,
    message: "raw SQL details"
  };

  assert.equal(
    classifyPublicError(fake).code,
    "INTERNAL_ERROR"
  );
});

test("mismatched status error code cannot bypass mapping", () => {
  const error = new PublicApiError("NOT_FOUND", 500);

  assert.equal(
    classifyPublicError(error).status,
    500
  );
});
~~~

This verifies **default-deny mapping**, not a tokenizer or SQL-keyword regex. Beyond unit tests, test paths handled by frameworks, gateways, security middleware, and streams.

## 42. GraphQL error regression test

For GraphQL APIs, use a **mock resolver** throwing DB errors and execute it through the real GraphQL server formatter. Verify:

~~~text
Raw exception:
  message = "SELECT ... FROM internal_table"
  sql = "... WHERE tenant_id = $1"
  parameters = ["SECRET-TEST-TOKEN"]
  cause = "internal-host:5432"

Public GraphQL response:
  data = null/partial, per nullability contract
  errors[].message = generic or public domain error
  errors[].extensions.code = approved value
  no sql, parameters, originalError, stacktrace, or cause
~~~

Also test:

- Nested resolver errors and aliases.
- GraphQL validation errors and unknown-field suggestions.
- `path`/`locations` under your disclosure policy.
- Custom `extensions` metadata added by plugins or datasources.
- Resolver failures in queries vs. mutations, including side effects/transaction rollbacks.
- HTTP status semantics of your actual GraphQL-over-HTTP stack.
- GraphQL errors passing through gateways/federation without leaking raw subgraph exceptions.

An error formatter emitting generic messages does not replace **field-level authorization**. Check any partial `data` returned as well.

## 43. Test matrix for API errors without leaking queries

| Error source | Synthetic sensitive content in test | Expected on public API |
| --- | --- | --- |
| SQL syntax | SQL text, tables/columns | Never return query |
| Bind values | Email, canary token | Never return values |
| ORM wrapper | `parent`, `original`, `cause` | Never serialize nested exceptions |
| Constraint violation | Internal constraint/index | Mapped business code only when appropriate |
| NoSQL | MongoDB filter/pipeline | Never return query object |
| LDAP/XPath | Filter/expression | Never return backend syntax |
| Shell | `argv`/`stderr`/`env` | Never return commands/secrets |
| Deserializer | Class/type names | Never leak internals |
| Malformed JSON | Raw request with token | Never echo full input |
| Validation | Invalid password/PIN field | Public field name and code only |
| Authentication | Invalid JWT/claims | Never expose token/key details |
| Authorization | Out-of-tenant record | Never disclose unauthorized existence |
| GraphQL resolver | Driver error | `errors`/`extensions` masked |
| GraphQL validation | Type/field suggestions | Follows disclosure policy |
| Dependency timeout | Internal URL/hostname | Generic retry guidance |
| CDN/proxy/gateway | Upstream stack error | Never reflect internals |
| Caching | User A's error response | Never served to User B |
| Logging | Raw exception with secrets | Never pushed to public logs |
| APM | DB statements/attributes | Redaction and access controls |
| Debug mode | Verbose exception output | Disabled in public deployments |
| Streaming | Error after headers sent | Never appends broken JSON |
| Batch request | One item triggers driver error | Never leaks that item's query |
| HTTP method | GET/POST/other paths | Consistent disclosure rules |

Use **synthetic sentinel values** like `SECRET-TEST-TOKEN`; never put production data into regression tests.

## 44. Integration testing at the public boundary

A complete workflow:

1. Use a test/staging environment matching production configuration.
2. Have a fake repository or test DB throw SQL/NoSQL/timeout errors with synthetic sensitive strings.
3. Send requests through the **same gateway/reverse proxy** real callers traverse.
4. Capture status, response headers, body, content type, and cache directives.
5. Verify the public error schema and `requestId`.
6. Assert absence of raw SQL, parameters, stacks, connection strings, hostnames, and canary secrets.
7. Test malformed JSON, oversized bodies, invalid auth, rate limiting, and 404/405/415 paths.
8. Test GraphQL `errors`, nested `extensions`, and partial `data` if applicable.
9. Test streams, WebSockets, batches, and async callbacks if supported.
10. Verify logs and trace data linked to `requestId` under appropriate read permissions.
11. Verify debug flags, default error pages, and error mappings on the real deployment.
12. Re-run after upgrading frameworks, ORMs, drivers, gateways, or error serializers.

**A passing unit test on a mapper does not prove proxies or secondary routes don't leak queries.** Always test at the public HTTP boundary.

## 45. When query leakage is discovered: handle it as an incident

If an API returned raw queries or bind values to unauthorized callers:

1. **Determine scope:** environments, endpoints, timeframe, response counts, and potentially exposed data.
2. **Stop further exposure:** deploy safe error boundaries, disable verbose debug flags, fix gateways/formatters.
3. **Classify exposed data:** schema internals only, or PII, secrets, credentials, and tokens?
4. **Rotate/revoke** potentially exposed secrets per incident policy.
5. **Check caches/logs/APM/CDNs:** were error responses cached or shared unintentionally?
6. **Find root cause:** raw exception serialization, debug fallback, ORM/GraphQL/HTTP mapper.
7. **Fix underlying query/authorization flaws** if the endpoint also had string concatenation or access-control bugs.
8. **Add negative regression tests** with canary queries, params, and nested causes.
9. **Audit sibling endpoints** sharing the same handlers or framework config.
10. **Update runbooks** and monitor recurrence via `requestId` and error categories.

Never paste raw SQL containing real user data into public tickets. Share evidence solely with authorized incident responders.

## 46. Final checklist

- [ ] Public error contract defines stable codes, safe messages, and `requestId`.
- [ ] Unknown exceptions default to generic server errors.
- [ ] SQL/NoSQL query text, bind values, constraint names, and schema internals are never returned.
- [ ] Stack traces, source paths, connection strings, and backend topology never appear in responses.
- [ ] Raw exceptions, `cause`, `original`, `parent`, or custom error objects are never serialized directly.
- [ ] Central handler covers all routes, framework middleware, and gateway error paths.
- [ ] Known domain errors map to approved codes/fields rather than copying driver errors.
- [ ] Validation errors never echo raw request bodies, PII, or tokens.
- [ ] Authentication errors never leak JWT key/claim internals or off-policy account enumeration.
- [ ] Authorization is enforced independently across tenant, resource, field, and action.
- [ ] Queries use parameterized binding; identifiers and NoSQL operators come from allowlists.
- [ ] 4xx/5xx HTTP statuses match the contract with proper retry guidance.
- [ ] Problem Details `detail` and extension members are controlled.
- [ ] GraphQL `errors`/`extensions` omit driver messages, stacks, SQL, and params.
- [ ] GraphQL partial `data` never exposes unauthorized fields.
- [ ] `requestId` is generated or validated by trusted middleware, never raw user strings.
- [ ] Logs/traces enforce allowlisted fields, masking, retention, and access controls.
- [ ] APM tools do not capture SQL literals/bind parameters off-policy.
- [ ] Raw queries are never used as metric labels or error keys.
- [ ] Raw Authorization headers, Cookies, tokens, and user-entered secrets are never logged.
- [ ] Gateway/CDN/proxy default error pages are audited.
- [ ] Caching policies never serve one user/tenant's private errors to another.
- [ ] Rate limits, timeouts, quotas, and abuse monitoring are configured.
- [ ] Unit tests cover the mapper: known, unknown, nested causes, and forged error codes.
- [ ] Integration tests verify real HTTP JSON responses, headers, and framework defaults.
- [ ] Canary tests inject fake SQL/secrets/hostnames/source paths.
- [ ] Tests cover malformed input, auth failures, GraphQL/resolver errors, and streaming paths.
- [ ] Regression tests re-run after upgrading frameworks, drivers, ORMs, proxies, SDKs, or schemas.
- [ ] An incident response runbook exists in case PII or credentials ever leak through errors.

## 47. Key takeaways

- **API errors without leaking queries** means **separating internal diagnostics from public JSON/GraphQL responses**: never emit SQL/NoSQL text, bind values, stacks, schemas, credentials, or topology.
- **Do not try to filter a few keywords from `error.message`.** Build a **fresh public error DTO** from approved codes and fields; unknown exceptions → generic response.
- **RFC 9457 Problem Details** standardizes HTTP error envelopes without guaranteeing safety automatically; `detail` and extension members still need strict control.
- **Correlation IDs replace raw queries in responses** to support debugging; internal observability must enforce data minimization, masking, permissions, and retention.
- **Query parameterization, authorization, and error masking are three independent layers.** Hiding SQL fixes neither SQL injection nor unauthorized data reads.
- **Real error paths extend beyond controllers:** GraphQL, HTTP parsers, security middleware, gateways, caches, streams, and downstream dependencies must all be verified.
- Good design returns **enough guidance for clients to fix inputs or retry**, without leaking queries, private data, or implementation details to unauthorized callers.
