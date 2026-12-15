# Do Not Expose Stack Traces: Safe Error Handling While Retaining Operational Observability

In a web application or API, errors are unavoidable: malformed input, missing records, denied permissions, exhausted database connections, XML/JSON parsers encountering unexpected structures, or external dependencies going down. Improperly handled errors can let clients see **stack traces**, source code paths, class names, SQL details, database schemas, header contents, tokens, or other details meant solely for operations engineers.

**Not exposing stack traces** does not mean swallowing every error and completely hiding system failures. It is the principle of **separating public error information from internal diagnostics**: callers receive a safe, stable response sufficient to fix their request or report an incident; monitoring systems receive investigative data under proper access controls; and no exception message or stack trace from infrastructure layers is treated as publishable by default.

This lesson belongs to the **Error handling** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Its content connects directly to injection: SQL/NoSQL, template, command, LDAP, XPath, deserialization, HTML/DOM, or prompt/tool execution errors can produce messages containing user-controlled syntax alongside implementation details. If the application reflects such messages into responses, HTML, log viewers, or debug API endpoints in an unsafe context, vulnerabilities such as information disclosure, reflected XSS, log injection, or further exploitation aids can emerge.

> **Core Principle:** Handle exceptions at the application boundary; never return stack traces, filesystem paths, raw SQL, connection strings, credentials, or dependency exception contents to clients. Return an application-controlled **public error code**, an appropriate HTTP status, and a **non-sensitive correlation/request ID**. Store detailed diagnostics in internal systems with authorization, encryption, retention limits, and redaction.

The examples are solely patterns for application construction and testing in authorized environments. The domain **example.invalid**, IDs, and illustrative data are not real user information.

## 1. Learning Objectives

After this lesson, you can:

- Explain what a stack trace is and why production responses must not disclose it.
- Distinguish between a **public error contract** and an **internal diagnostic event**.
- Recognize leak forms beyond stack traces: source paths, line numbers, class/package names, raw SQL, table/column names, backend hosts, URIs, stack frames, parser fragments, tokens, secrets, and PII.
- Design mapping rules for 400/401/403/404/409/413/415/422/429/500/502/503/504 aligned with their semantics, avoiding hiding all errors inside HTTP 200.
- Use **machine-readable error codes**, **request/correlation IDs**, and safe messages.
- Identify exception handler scope across HTTP middleware, GraphQL, gRPC, WebSockets, batch/queues, streaming, and health endpoints.
- Distinguish publishable validation errors from SQL/NoSQL/OS/template/LDAP/XPath exceptions that should remain internal.
- Avoid reflecting raw request data or raw exception messages into HTML/JSON/headers/logs.
- Explain why internal stack traces still require **redaction, RBAC, retention, sampling**, and access policies.
- Practice controlled handler patterns in Express, FastAPI, Spring Boot, and ASP.NET Core, knowing where real loggers and tracing must be integrated.
- Understand the relationship among error handling, injection prevention, least privilege, multi-tenant isolation, and error responses that do not leak resource existence.
- Build a test matrix verifying **zero internal detail leakage** and **zero unintended side effects** across all error paths.

## 2. What Is a Stack Trace and What Does It Reveal?

### 2.1. A Stack Trace Describes the Call Path When an Error Occurs

An exception stack trace can display:

- Exception type: e.g., **SQLException**, **TypeError**, **ValueError**, **NullReferenceException**.
- Package/module/class/function names.
- Source file paths or deployment layout.
- Line numbers, code locations, and framework layers involved.
- Cause chains (**cause chain**, **inner exception**) from DB drivers, network clients, or parsers.
- Some environments even display source code snippets, local variables, request details, or environment context.

*Illustrative* example using no real internal data:

~~~text
InternalError: insert operation failed
  at OrderRepository.createOrder (/srv/app/orders/repository.js:148:12)
  at OrderService.placeOrder (/srv/app/orders/service.js:76:9)
Caused by:
  DriverError: relation "tenant_orders" does not exist
~~~

A normal client does not need to know the file **repository.js**, the table name **tenant_orders**, or line 148 to decide whether to resend a request.

### 2.2. Why Are Stack Traces Sensitive Information?

| Exposed Information | Value to an Unauthorized Observer | Protection |
| --- | --- | --- |
| Class/module/library names | Infer frameworks, dependencies, architecture | Omit stacks/internal types from responses |
| Source/deployment paths | Learn directory layout, OS, system user | Never return file paths |
| SQL text and DB errors | Reveal table/column names or query shape | Parameterized SQL and error mapping |
| Connection strings/hostnames | Reveal topology, secrets if URIs embed credentials | Secret handling, redaction, generic responses |
| Parser exceptions with raw input | Reflect payloads, creating XSS/log injection risks | Never echo raw exceptions/inputs |
| Stack frames/source snippets | Aid inference of code paths | Internal diagnostics governed by RBAC |
| Request headers/cookies | May leak bearer tokens/session IDs | Do not capture secrets by default |
| Multi-tenant resource data | May disclose resources belonging to another tenant | Authorization and privacy-safe error mapping |
| Full debug pages | May expose environment variables and configuration | Disable debug exposure in production |

Not every stack trace contains direct secrets. Yet **you cannot rely on predicting what every exception will contain**, and stack trace formats depend on runtimes/dependencies that can change after upgrades.

### 2.3. Stack Trace Disclosure vs. Safe Error Handling

Wrong:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

SQLException: invalid column "role_internal"
    at com.example.orders.OrderDao.update(OrderDao.java:91)
    at com.example.orders.OrderController.save(OrderController.java:43)
~~~

Proper direction:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "internal_error",
  "requestId": "req_a1b2c3"
}
~~~

**Note:** This is an *illustrative* response contract. The **code** and **requestId** fields are application-defined extensions; **application/problem+json** is a common media type for Problem Details. Do not treat the example `requestId` as proof of a real active ID.

### 2.4. The Goal Is Not to Hide HTTP Statuses

If a client sends syntactically invalid JSON, **400** may be appropriate. If unauthorized, **403** or a **404** response per privacy policy may fit. If the server hits an unexpected failure, **500** is far better than returning **200** with "unknown error".

A safe error response still needs enough semantics for clients to handle and monitoring to identify conditions.

## 3. Threat Model: Which Boundaries Does Error Information Cross?

~~~mermaid
flowchart TD
    A["Untrusted request / file / webhook"] --> B["Parser + validation"]
    B --> C["Service + authorization"]
    C --> D["SQL / NoSQL / template / OS / external API"]
    D --> E["Exception + cause chain"]
    E --> F["Central error boundary"]
    F --> G["Public response:<br/>status + public code + requestId"]
    F --> H["Internal observability:<br/>sanitized diagnostics"]
    H --> I["RBAC + retention + alerting"]
    J["Raw exception / stack / payload"] -. "Never into public channel" .-> G
    K["Secrets / PII / tenant metadata"] -. "Redact/minimize" .-> H
~~~

### 3.1. Clients Are Not Trusted Diagnostic Channels

Any caller can deliberately trigger:

- JSON/XML validation failures;
- DB constraint exceptions;
- Query parsing errors;
- Invalid sort/filter fields;
- File/path processing errors;
- OS command failures;
- Template rendering failures;
- Timeouts/connection refusals;
- Authentication/authorization denials.

Therefore, **exceptions triggered by untrusted requests** must never be treated as publishable messages.

### 3.2. Stack Traces Do Not Leak Only Over HTTP

Frequently overlooked surfaces:

- REST response bodies.
- GraphQL **errors** arrays and **extensions**.
- gRPC status details/trailers.
- WebSocket event payloads or close reasons.
- Server-Sent Events (SSE) error events.
- HTML error pages, especially debug middleware.
- CDN/reverse proxy/custom error pages.
- File import reports or background job statuses.
- Emailed exception notifications sent outside the organization.
- Object storage files containing diagnostic dumps.
- Log viewers or observability portals accessible to partners.
- Support ticket attachments or debug page screenshots.
- Unauthenticated health/status/debug endpoints.

**Not exposing stack traces** must be enforced across every channel capable of delivering information to unauthorized recipients, not just a single Controller.

### 3.3. Internal Logging Also Has a Trust Boundary

A log collector receives many messages, sometimes across different tenants and services. Stack traces can contain sensitive data from messages, URIs, SQL parameters, request bodies, or inner exceptions.

Allowing internal stack trace storage **does not mean logging full exceptions and requests at all times**. Detailed diagnostics require:

- Data minimization;
- Redaction and secret filtering;
- Role-based access control;
- Encryption in transit and at rest;
- Retention limits;
- Log access auditing;
- Sampling/rate limiting;
- Production/staging separation;
- Never letting raw payloads become log field names or dashboard markup.

## 4. What Should Be Public and What Should Stay Internal?

### 4.1. Public Error Contract

A public response should contain at minimum:

| Field | Example | Role |
| --- | --- | --- |
| **HTTP status** | 400, 403, 500 | Protocol-level behavior classification |
| **Public code** | `invalid_request`, `internal_error` | Stable machine/client handling |
| **Public title/message** | Request is invalid | Phrasing that leaks no internals |
| **Request ID** | `req_a1b2c3` | Correlates with internal logs/traces |
| **Safe field errors** | `quantity`: must be positive | Helps fix input when policy permits |
| **Retry hint** | Valid `Retry-After` | Only when retry semantics apply |

Never put **exception.toString()**, **stack**, **cause**, raw **sql**, **query**, **connectionString**, **filePath**, **headers**, **cookies**, or request bodies into these fields.

### 4.2. Internal Diagnostic Event

An internal record might contain:

~~~json
{
  "eventType": "api.request.failed",
  "requestId": "req_a1b2c3",
  "routeId": "orders.create",
  "statusCode": 500,
  "publicCode": "internal_error",
  "exceptionClass": "DatabaseUnavailable",
  "failureStage": "repository",
  "traceId": "trace-example",
  "tenantScope": "internal-tenant-reference",
  "retryable": true,
  "outcome": "failed"
}
~~~

If a stack trace is genuinely needed for diagnosis, use the logger's exception logging/trace capture on a protected internal channel. **Never copy internal records to the client**. Access permissions and retention periods must match the sensitivity of the recorded data.

### 4.3. Server-Owned Public Codes

Maintain an error code registry:

~~~text
invalid_json
request_schema_invalid
validation_failed
authentication_required
permission_denied
resource_not_found
conflict
rate_limited
dependency_unavailable
internal_error
~~~

Never use raw exception class names as public codes because:

- The public API becomes coupled to implementation/frameworks;
- Callers can infer internal components;
- Dependency upgrades break contract codes unexpectedly;
- Some exception types have names that hint at sensitive data.

### 4.4. Never Return Raw Messages From Dependencies

Anti-pattern:

~~~javascript
catch (error) {
  res.status(500).json({
    error: error.message,
    stack: error.stack
  });
}
~~~

Even if **stack** is removed, **error.message** can still contain:

- SQL, table/column names;
- Query values;
- Local file paths;
- Upstream hostnames;
- Raw request values;
- Credentials embedded in URIs;
- Template engine error diagnostics.

Replace them with server-decided messages for each classified error category.

### 4.5. Public Details Must Rely on Checked Semantics

A **ValidationError** constructed by a controlled validator may safely return:

~~~json
{
  "code": "validation_failed",
  "errors": [
    {
      "field": "quantity",
      "code": "out_of_range",
      "message": "Quantity must be between 1 and 100"
    }
  ]
}
~~~

However, if a DB driver exception includes the string "invalid table/column", that is **not** a public validation error merely because it contains the word "invalid".

Expose only error codes/messages allowlisted at the boundary. **Never classify based on a substring from an exception message** when libraries can change wording or raw input can skew the text.

## 5. Error Classification, HTTP Status Mapping, and Retries

The table below is a reference framework, not a rigid rule for every API.

| Situation | Typical HTTP Status | Public Content | Internal Details |
| --- | --- | --- | --- |
| Invalid JSON syntax | **400** | `invalid_json` | Parser exception, byte offsets where appropriate |
| Invalid schema/type/range | **400 or 422** | `validation_failed` | Validator rule, schema version |
| Unauthenticated | **401** | `authentication_required` | Redacted auth failure reason |
| Insufficient permission | **403** or privacy-safe **404** | `permission_denied`/`not_found` | Authz decision and policy version |
| Resource does not exist | **404** | `resource_not_found` | Scoped lookup context |
| Conflict/business invariant | **409** | `conflict` | DB constraint/internal cause |
| Body too large | **413** | `payload_too_large` | Measured size, route |
| Unsupported content type | **415** | `unsupported_media_type` | Allowed media types, parser |
| Rate limit | **429** | `rate_limited` | Quota/rate decision |
| Unexpected service error | **500** | `internal_error` | Sanitized exception/trace |
| Gateway/dependency error response | **502** when acting as gateway | `upstream_error` | Upstream role, timeout type |
| Service temporarily unavailable | **503** | `service_unavailable` | Health/overload signal |
| Gateway timeout | **504** when acting as gateway | `upstream_timeout` | Upstream timeout details |

### 5.1. Choosing 400 vs. 422

**400 Bad Request** works well for malformed JSON. **422 Unprocessable Content** is often used when syntax is understood but data violates contract rules. Many APIs use **400** for schema violations as well. Stay consistent with API documentation rather than inventing per-controller variations.

### 5.2. 401 and 403 Are Not Equivalent

- **401** relates to missing or invalid authentication credentials; HTTP auth schemes may require an appropriate **WWW-Authenticate** header.
- **403** means the server understood the request but refuses to authorize it.
- **404** may be chosen to avoid disclosing existence of out-of-tenant or unauthorized resources when privacy policy requires it.

Never return a message like "Order belongs to tenant B" to someone in tenant A.

### 5.3. 500 Is Not for Every Error Under the Sun

If a client sends clearly invalid data and the API returns 500, the client cannot tell what to fix, error rates become noisy, and retries amplify load. Conversely, **do not return 400 for internal errors** just to hide outages.

### 5.4. Retries Must Be Based on State and Idempotency

Never instruct clients to retry 500/503 unconditionally. A request may have already caused side effects before timing out. For mutations:

- Use idempotency keys or business deduplication where appropriate;
- Distinguish retryable transport failures from business rejections;
- Never turn an exception into a promise that "nothing was written to the DB" unless transaction outcome is verified;
- Return **Retry-After** when meaningful without leaking scheduler/internal capacity;
- Enforce timeouts, backoff, jitter, and retry budgets.

### 5.5. Never Return HTTP 200 With a Stack Trace in the Body

A response like:

~~~json
{
  "ok": false,
  "error": "SQLException: ...",
  "stack": "at ..."
}
~~~

with status 200 breaks monitoring, proxies, and clients. Use accurate statuses and contracts. Where a specific protocol mandates another transport status (such as certain GraphQL deployments), represent the error in the protocol-specific field **without exposing internals**.

## 6. Public Responses Using Problem Details

### 6.1. Use a Schema-Stable Structure

An error response can use **application/problem+json**:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_a1b2c3

{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "internal_error",
  "requestId": "req_a1b2c3"
}
~~~

The **type/title/status** fields carry Problem Details semantics; **code/requestId** are application extension fields.

For 404, 409, or 422, a fixed server-managed problem type can be used. Never set **type** to an attacker-supplied URL or turn **instance** into a raw path containing secrets. Never require clients to dereference problem type URLs to know how to handle errors.

### 6.2. Avoid Overly Specific Messages on 500

Wrong:

~~~json
{
  "title": "Could not connect to db-primary.internal.example.invalid:5432 using user billing_writer"
}
~~~

Right:

~~~json
{
  "title": "Internal Server Error",
  "code": "internal_error",
  "requestId": "req_a1b2c3"
}
~~~

Upstream endpoint/role details may live in redacted internal telemetry if needed, never in the response.

### 6.3. User-Controlled Fields Need Bounded Encoding

Even when an error body is safely JSON-serialized for JSON syntax, a **field name/path** taken from a request can:

- Be extremely long;
- Contain control characters or newlines;
- Contain markup-like text;
- Carry PII;
- Contain slashes or tildes affecting JSON Pointer.

If field locations must be returned, use an **allowlisted schema path** or a bounded/escaped JSON Pointer. Never put raw field names into response headers, HTML fragments, or log event keys.

### 6.4. Avoid Unintended Caching of Sensitive Errors

For error responses containing request-specific details, **Cache-Control: no-store** can be appropriate. Caching policies depend on the endpoint; do not blindly make every 404 uncacheable. What matters is preventing a per-tenant/session response from being shared across callers by a proxy due to misconfigured cache keys or policies.

### 6.5. Make Errors Clear Enough for Developers Without Over-Sharing

Clients may need to know which field failed or which permission was missing. Return a **public code** and safe description instead of implementation details. For DB/OS/dependency failures, a `requestId` is usually better than copying a full stack trace.

## 7. Designing the Central Error Boundary

### 7.1. Classify Exceptions Instead of Returning Them Verbatim

Architecture pattern:

~~~mermaid
flowchart TD
    A["HTTP endpoint / worker"] --> B["Validation + business logic"]
    B --> C{"Result?"}
    C -->|Success| D["Typed success response"]
    C -->|Expected domain error| E["Typed error with public code"]
    C -->|Unexpected exception| F["Internal exception boundary"]
    E --> G["Public mapper<br/>safe status + code + requestId"]
    F --> H["Internal diagnostics<br/>redaction + access controls"]
    F --> G
    G --> I["JSON / HTML / protocol response"]
~~~

**Expected errors** include missing permission, missing resource in scope, validation failure, or business conflict. **Unexpected errors** include null dereferences, unforeseen dependency behavior, database unavailability, or runtime failures.

A domain error carrying a developer-defined **public code** can be mapped specifically. An unknown **Exception** must map to a safe generic error without using its message or stack as the public response.

### 7.2. Error Allowlist

An intentionally designed error type:

~~~typescript
type PublicErrorCode =
  | "validation_failed"
  | "resource_not_found"
  | "permission_denied"
  | "conflict"
  | "internal_error";

type PublicError = {
  status: number;
  code: PublicErrorCode;
  requestId: string;
};
~~~

This differs from deriving codes from class names:

~~~javascript
// AVOID:
const publicCode = exception.constructor.name;
~~~

A dependency might rename an exception class or have names suggesting internal implementation.

### 7.3. Fallbacks Must Fail Safely

If an exception is not a published type:

1. Select **500/internal_error** or a protocol-specific generic failure.
2. Return the server-generated **requestId**.
3. Record an internal diagnostic event with that `requestId`.
4. Never send `exception.message`, `stack`, `cause`, or a serialized exception.
5. Do not corrupt HTTP framing/headers.
6. Do not mutate data after deciding to roll back.
7. Rate-limit/cap error logging during large-scale incidents.

Never swallow errors and return empty success, as that destroys operational signals.

### 7.4. One Handler Does Not Cover Every Error Path in the App

Other error paths require separate handling:

- Startup/configuration failures before the HTTP server starts.
- Authentication middleware running before controllers.
- Background tasks without an HTTP response.
- Streams that have already started sending bytes.
- Unhandled promise rejections/uncaught exceptions at the process boundary.
- External HTTP gateway/proxy errors.
- Framework-generated 404, 405, 413, 415, 429 responses.
- GraphQL resolver errors.
- gRPC interceptors.
- Error page template rendering failing itself.
- Panics/fatal errors terminating the process.

Verify that "all errors go through the handler" using integration tests, rather than inferring from function names.

## 8. Node.js/Express: Error Middleware at the End of the Pipeline

In Express, error-handling middleware has the signature **(err, req, res, next)**. A centralized error handler at the end of the pipeline prevents individual routes from sending stack traces.

Illustrative Express example using an async route wrapper compatible with configurations that do not automatically forward rejected promises:

~~~javascript
import express from "express";
import crypto from "node:crypto";

const app = express();

class PublicAppError extends Error {
  constructor(status, publicCode) {
    super(publicCode);
    this.name = "PublicAppError";
    this.status = status;
    this.publicCode = publicCode;
  }
}

const PUBLIC_MESSAGES = {
  validation_failed: "Request validation failed",
  resource_not_found: "Resource not found",
  permission_denied: "Access denied",
  conflict: "Resource conflict"
};

function asyncHandler(fn) {
  return (req, res, next) => {
    Promise.resolve(fn(req, res, next)).catch(next);
  };
}

app.use((req, res, next) => {
  // Server generates ID; do not trust client-supplied requestId.
  req.requestId = crypto.randomUUID();
  res.setHeader("X-Request-ID", req.requestId);
  next();
});

app.use(express.json({ limit: "16kb" }));

app.post(
  "/orders",
  asyncHandler(async (req, res) => {
    const body = req.body;

    if (
      !body ||
      typeof body.itemCode !== "string" ||
      !Number.isInteger(body.quantity)
    ) {
      throw new PublicAppError(
        400, "validation_failed"
      );
    }

    // Demo: real code needs strict schema, authz, DB transaction.
    res.status(201).json({
      status: "created",
      requestId: req.requestId
    });
  })
);

// Public error handler must be registered after routes.
app.use((err, req, res, next) => {
  if (res.headersSent) {
    // Stream/headers already sent; cannot alter status/body anymore.
    return next(err);
  }

  const allowed =
    err instanceof PublicAppError &&
    Object.hasOwn(PUBLIC_MESSAGES, err.publicCode) &&
    Number.isInteger(err.status) &&
    err.status >= 400 &&
    err.status < 500;

  const status = allowed ? err.status : 500;
  const code = allowed ? err.publicCode : "internal_error";
  const title = allowed
    ? PUBLIC_MESSAGES[code]
    : "Internal Server Error";

  if (!allowed) {
    // Internal logger with its own redaction/RBAC/retention.
    // logUnexpectedException({ requestId: req.requestId, err });
  }

  res
    .status(status)
    .set({
      "Content-Type": "application/problem+json",
      "Cache-Control": "no-store"
    })
    .json({
      type: "about:blank",
      title,
      status,
      code,
      requestId: req.requestId
    });
});
~~~

### 8.1. Why Not Use `err.status`/`err.message` Arbitrarily?

Many dependencies carry **status**, **statusCode**, or **message** properties. Automatically exposing them can cause a database/parser exception to be mistaken for a "client error" and leak internal details.

The example uses an intentionally constructed **PublicAppError** and the **PUBLIC_MESSAGES** allowlist. Still, never allow an untrusted request body to choose the status, code, or message of `PublicAppError`.

### 8.2. JSON Body Parsing Errors

**express.json** can throw a parsing error forwarded to the error handler. The pattern above maps it to **internal_error** because parser errors are not yet classified; production should add a dedicated, tested handler mapping malformed JSON to **400/invalid_json** **without reflecting the raw parser message/body**.

No single default global exception handler classifies every error accurately; **error classification is part of API design**.

### 8.3. Express 4/5 and Async Errors

Express versions differ in how they handle rejected promises in route handlers. The **asyncHandler** pattern avoids relying on automatic forwarding in older setups. Even so, async tasks running outside returned/awaited promises can still raise exceptions outside the request boundary.

Never launch critical fire-and-forget tasks without worker-level error handling and auditing.

### 8.4. Loggers Must Also Have Policies

Exception objects may be written to an internal logger if redaction and access controls are configured, yet never assume that:

~~~javascript
logger.error(err);
~~~

cannot contain secrets. Libraries can embed request URIs, headers, SQL parameters, or response bodies inside exceptions. Enforce:

- Structured error metadata;
- Secret filtering;
- Access controls;
- Bounded stack capture;
- Sampling/rate limiting during major incidents;
- Never logging raw request bodies/cookies/auth tokens;
- Never using raw messages as metric labels.

### 8.5. Headers Already Sent

If a service has streamed part of a response, it cannot resend a valid HTTP 500 JSON body as if nothing had been sent. The error handler must check **res.headersSent** and apply protocol-specific abort/close behavior; never append a stack trace to the end of an in-flight CSV/PDF/JSON stream.

### 8.6. Debug Mode and Proxies

Never run debug/dev error pages in front of public clients in production. Beyond Express handlers, gateways or hosting platforms can have their own error pages; verify they do not display stack traces or environment variables when the app fails before middleware runs.

## 9. Python/FastAPI: Exception Handlers and `debug=False`

FastAPI/Starlette provides exception handlers. **RequestValidationError** can be mapped to a clean response, while all unexpected exceptions get a generic response. In production, never expose debug exception pages to the public Internet.

~~~python
import logging
import uuid
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI(debug=False)
logger = logging.getLogger("app.errors")

def public_problem(
    status: int,
    code: str,
    title: str,
    request_id: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        headers={"Cache-Control": "no-store"},
        content={
            "type": "about:blank",
            "title": title,
            "status": status,
            "code": code,
            "requestId": request_id,
        },
    )

@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
):
    request_id = request.state.request_id
    return public_problem(
        422,
        "validation_failed",
        "Request validation failed",
        request_id,
    )

@app.exception_handler(Exception)
async def unexpected_error_handler(
    request: Request,
    exc: Exception,
):
    request_id = request.state.request_id

    # Internal: logger/config must redact secrets and restrict access.
    logger.error(
        "Unhandled request failure: request_id=%s",
        request_id,
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return public_problem(
        500,
        "internal_error",
        "Internal Server Error",
        request_id,
    )
~~~

### 9.1. Limitations of the FastAPI Example

- It does not implement authentication, resource authorization, persistence, rate limiting, or comprehensive status mapping.
- **RequestValidationError** can include parsed input in some contexts; therefore, never pass **exc.errors()** or **exc.body** directly to the client without a policy.
- **logger.error** with a traceback targets an internal log channel and requires real redaction and RBAC.
- Exceptions raised in other middleware or before **request.state.request_id** is set need fallback/outer-boundary handling.
- Authentication dependencies and `HTTPException` need an error contract if the API wants uniform responses; framework defaults may not use the same Problem Details format.
- Streaming responses and background tasks need separate handling because the response may already be sent.

### 9.2. `HTTPException` Does Not Mean "All Details Are Public"

If a route executes:

~~~python
from fastapi import HTTPException

raise HTTPException(
    status_code=500,
    detail="Database at db-internal:5432 refused connection",
)
~~~

then **detail** may be sent to the client by the handler. Routes must only place **public messages** into `HTTPException`; infrastructure exceptions must be logged internally and mapped to a generic response.

### 9.3. Use Error Types Instead of Changing Status by String

Avoid logic like:

~~~python
# AVOID:
# if "not found" in str(exc):
#     return public_problem(404, ...)
~~~

DB/third-party messages can change and may contain user-controlled text. Use domain exceptions/typed errors or mappings based on verified, non-leaking dependency error codes.

### 9.4. Log Tracebacks Without Logging Inputs

A traceback may be needed for diagnosis, but logging full **exc** can still leak request data if the exception message includes raw values. Choose an appropriate diagnostic level with internal fingerprint grouping and redaction; for highly sensitive data, do not record stacks containing it even in centralized logs.

## 10. Java/Spring Boot: `@RestControllerAdvice` and Production Configuration

A Spring MVC REST API can use **@RestControllerAdvice** and **@ExceptionHandler** to map exceptions. Code is illustrated for Spring Framework 6 / Spring Boot 3 with Java 17+.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import jakarta.servlet.http.HttpServletRequest;

@RestControllerAdvice
public class ApiErrorHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiErrorHandler.class);

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> onUnexpected(
        Exception ex,
        HttpServletRequest request
    ) {
        String requestId = (String)
            request.getAttribute("trustedRequestId");

        if (requestId == null) {
            requestId = "unavailable";
        }

        // Internal only, with a logger enforcing redaction and RBAC.
        log.error(
            "Unhandled API error, requestId={}",
            requestId,
            ex
        );

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);

        problem.setTitle("Internal Server Error");
        problem.setDetail("The request could not be completed.");
        problem.setProperty("code", "internal_error");
        problem.setProperty("requestId", requestId);

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problem);
    }
}
~~~

### 10.1. `requestId` Must Come From a Trusted Filter

The handler assumes a servlet filter set the **trustedRequestId** attribute. Without that filter, it uses the string **unavailable**, not a real ID. Production needs:

- Generating IDs at trusted ingress;
- Never trusting raw client-provided IDs as authority or injection-free log fields;
- Propagating via request context/tracing;
- Attaching the response header;
- Linking telemetry spans by `requestId`.

Inbound trace context can be accepted under a validation/normalization/length policy, but never feed a client-controlled value unencoded into SQL/logs/HTML.

### 10.2. Configuring Framework Error Disclosure

In Spring Boot, verify error endpoint options for your deployed version and configuration, e.g.:

~~~properties
server.error.include-stacktrace=never
server.error.include-message=never
server.error.include-binding-errors=never
~~~

These properties are examples for Spring Boot versions that support them; verify exact version behavior, environment overrides, and custom handlers.

**Setting `server.error.include-stacktrace=never` alone is insufficient** if a controller returns **ex.getStackTrace()** or a custom serializer emits stack traces to JSON. Review both code and integration tests.

### 10.3. Spring Security Handles Errors Before Controllers

Some authentication/authorization failures are handled by Spring Security filters before MVC advice receives the request. For a consistent error contract, review:

- `AuthenticationEntryPoint`;
- `AccessDeniedHandler`;
- Error dispatch/filter ordering;
- 401/403 semantics;
- Tenant/resource privacy policies.

Never assume `@RestControllerAdvice` catches every security exception.

### 10.4. Database Exceptions and Constraint Mapping

Never return verbatim:

~~~text
org.postgresql.util.PSQLException:
  ERROR: duplicate key value violates unique constraint
  "orders_tenant_external_number_key"
~~~

If this is a known domain conflict, the service can map it to **409/conflict** based on a reliable constraint identifier/typed error without revealing table/constraint names. When unsure, fall back to a generic 500 and investigate internally.

Never map all SQL exceptions to 400 to avoid showing internal errors, as that masks database outages.

### 10.5. Safe Fallbacks and Errors Inside Error Pages

Custom error pages/templates can themselves throw exceptions. Avoid rendering complex error templates that depend on a DB or user-controlled data while the service is failing. A simple JSON body constructed by a serializer—never raw HTML/string concatenation—is much easier to keep safe.

## 11. ASP.NET Core: Exception Handlers in Production

ASP.NET Core provides **Exception Handling Middleware** and **Problem Details**. In modern .NET, a common setup is:

~~~csharp
using Microsoft.AspNetCore.Diagnostics;

var builder = WebApplication.CreateBuilder(args);

// Problem Details writer for error responses.
builder.Services.AddProblemDetails(options =>
{
    options.CustomizeProblem = context =>
    {
        // Do not put exception.Message/StackTrace into Detail.
        context.ProblemDetails.Extensions["code"] =
            "internal_error";
        context.ProblemDetails.Extensions["requestId"] =
            context.HttpContext.TraceIdentifier;
    };
});

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler();
}
else
{
    // Dev page only for protected development environments.
    app.UseDeveloperExceptionPage();
}

app.MapGet("/orders", () =>
{
    throw new InvalidOperationException(
        "Internal operation failed"
    );
});

app.Run();
~~~

### 11.1. Notes on the ASP.NET Core Example

The example illustrates middleware/Problem Details with .NET 8+ APIs; verify code, middleware ordering, and your framework version. It does not yet show a full **typed domain error registry**.

**CustomizeProblem** runs for various problem details responses; assigning **code=internal_error** to every error **breaks semantics for 4xx responses**. Production should map codes by status/domain error type—for example, only assigning **internal_error** when status is 500 or above, and using dedicated mappings for 400/404/409 as needed.

A better conditional version:

~~~csharp
builder.Services.AddProblemDetails(options =>
{
    options.CustomizeProblem = context =>
    {
        int status = context.ProblemDetails.Status ?? 500;

        if (status >= 500)
        {
            context.ProblemDetails.Detail = null;
            context.ProblemDetails.Title = "Internal Server Error";
            context.ProblemDetails.Extensions["code"] =
                "internal_error";
        }

        context.ProblemDetails.Extensions["requestId"] =
            context.HttpContext.TraceIdentifier;
    };
});
~~~

Do not register both **AddProblemDetails** snippets simultaneously with conflicting logic; the second replaces the first.

### 11.2. Development Exception Page

The **Developer Exception Page** can display stack traces, route/header details, and diagnostics for development. It must not be exposed in production or in staging environments accessible to untrusted clients/partners.

What matters is **actual environment configuration and deployment behavior**, not just an `if` statement in source code. Check environment variables, proxy routes, custom exception pages, and host-level diagnostics.

### 11.3. `Exception.Message` and Inner Exceptions

Never send **ex.ToString()**, **ex.StackTrace**, **ex.InnerException**, or objects whose automatic serialization exposes exception properties to clients. The framework's problem-details writer should receive a **safe mapping** produced by the application.

### 11.4. Request ID and Trace Correlation

**HttpContext.TraceIdentifier** is a useful request identifier for linking telemetry events. When distributed tracing is used, an **opaque standardized trace/request ID** can be returned to the client, without publishing stack span details, tracing endpoints, or internal hostnames.

## 12. Protocols Beyond HTTP REST

### 12.1. GraphQL: `errors` and `extensions`

GraphQL responses include an **errors** structure. Depending on the server/framework, an error can contain:

~~~json
{
  "errors": [
    {
      "message": "Database operation failed",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "stacktrace": [
          "Error: database failed",
          "at OrderResolver ..."
        ]
      }
    }
  ]
}
~~~

This is **undesirable** if **stacktrace** is returned to public clients.

Safe direction:

~~~json
{
  "errors": [
    {
      "message": "Internal server error",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "requestId": "req_a1b2c3"
      }
    }
  ],
  "data": null
}
~~~

Specific response fields depend on schema, server, and per-field execution. Do not force every GraphQL operation to return **data: null**: GraphQL can return **partial data** alongside errors. Review to ensure **partial data never leaks unauthorized objects**, and mapped errors omit stacks.

Items to verify:

- Resolver exceptions;
- **extensions.stacktrace** or equivalent properties per framework/version;
- Custom **formatError** / error masking;
- GraphQL validation errors that may reveal schema details;
- Introspection/schema exposure per policy;
- Error paths that may reveal field/resource existence;
- Field-level authorization inside resolvers;
- Query depth/complexity/resource budgets;
- Distributed tracing extensions restricted to trusted channels.

**Do not only hide stacks in the top-level GraphQL error formatter** if resolvers return objects containing **debug**, **exception**, **stack**, or raw dependency messages.

### 12.2. gRPC: Status Codes and Status Details

gRPC defines **status codes** such as **INVALID_ARGUMENT**, **UNAUTHENTICATED**, **PERMISSION_DENIED**, **NOT_FOUND**, **FAILED_PRECONDITION**, **RESOURCE_EXHAUSTED**, **INTERNAL**, **UNAVAILABLE**, and **DEADLINE_EXCEEDED**.

In error handlers/interceptors:

- Map expected domain failures to appropriate status codes;
- Never put raw `exception.ToString()` or stack traces into **status message**;
- Never use trailers/metadata to attach internal diagnostics;
- Only send typed details on a public allowlist;
- Place a controlled request/trace ID in response metadata when needed;
- Log exceptions internally under proper permissions;
- Test unary, client-streaming, server-streaming, and bidirectional-streaming calls.

Contract-level example:

~~~text
Internal exception:
  PostgreSQL connection failure with source stack

Public gRPC:
  code = INTERNAL
  message = "Request could not be completed"
  metadata = {request-id: opaque-server-id}
~~~

A gRPC client is not a trusted diagnostic console. Never put server hostnames, SQL text, or stack frames into **grpc-message**.

### 12.3. WebSocket: Event Payloads and Close Reasons

A WebSocket connection may remain open when a message-processing error occurs. Never send:

~~~json
{
  "type": "error",
  "stack": "at processMessage (/srv/app/socket.js:...)",
  "message": "raw internal exception"
}
~~~

Instead use:

~~~json
{
  "type": "error",
  "code": "message_processing_failed",
  "requestId": "req_a1b2c3"
}
~~~

- Close codes/reasons must fit the protocol and omit sensitive details.
- Never assume a WebSocket channel contains only authorized clients; tenant/room membership still needs checks.
- Rate-limit logs/telemetry if a client repeatedly sends failing messages.
- Close the connection or continue per published semantics without silently acknowledging failures as success.

### 12.4. Server-Sent Events (SSE) and Streaming HTTP

Once headers/body have been partially sent, you typically cannot change the HTTP status to 500 or send a valid JSON Problem Details body. Protocol-dependent options:

- Emit a **safe error event** with code/request ID;
- Terminate the stream;
- Mark the job/report failed in a status endpoint;
- Use trailers if the client/protocol supports them and policy permits;
- Log the trace internally.

Never splice an exception dump into the middle of a PDF/CSV/download file or output stream. That both corrupts the artifact and exposes internals to the client.

### 12.5. Batch Jobs and Queue Consumers

A worker does not return an HTTP response directly, yet errors may be stored in:

- Job status records;
- Admin dashboards;
- Dead-letter queues;
- Error notification emails;
- Object storage reports;
- Customer-facing retry UIs;
- Incident automation.

Accordingly, a job can store two tiers:

~~~json
{
  "jobStatus": "failed",
  "publicCode": "processing_failed",
  "requestId": "req_a1b2c3"
}
~~~

and an internal event holding controlled traces. Never copy **workerException.stack** directly into a job field readable by clients via an API.

### 12.6. CLI, SDKs, and Developer APIs

An internal CLI may show verbose diagnostics according to the operator's role, but a public SDK must not print server stack traces in error messages. If **--verbose** is supported, it should only enable permitted client-side debugging—never cause the server to disclose secrets.

A public API must not accept a flag like **debug=true** and start returning server stack traces unless the caller holds an authenticated, privileged diagnostic scope. Even with privileged scope, it is safer to return a **diagnostic reference** accessible via controlled internal tooling.

## 13. SQL/NoSQL Injection and Database Error Messages

### 13.1. SQL Errors Can Help Infer Schemas

Information that can leak:

- Table/column/constraint names;
- Data types and conversion rules;
- SQL query fragments;
- Driver/library class names;
- Database host/port/user;
- Request values causing constraint violations;
- Raw parameters in logs/errors;
- Stack frames of repository methods.

Even an injection-safe SQL query can return errors containing those details if the controller exposes **dbError.message**.

### 13.2. Prepared Statements Are the Primary Defense; Error Masking Is Supplemental

Wrong:

~~~javascript
// AVOID: dynamic SQL + raw error reflection.
const sql = "SELECT * FROM users WHERE name = '" +
  req.query.name + "'";

try {
  return await db.query(sql);
} catch (e) {
  res.status(500).send(e.message);
}
~~~

Fix **both issues**:

~~~javascript
const sql = "SELECT id, display_name FROM users WHERE name = $1";

try {
  return await db.query(sql, [validatedName]);
} catch (e) {
  // Internal diagnostic event, with redaction.
  // Logger ensures no public SQL/params/credentials.
  throw new Error("DEPENDENCY_FAILURE_INTERNAL");
}
~~~

The final snippet only demonstrates that the public boundary must not return `e.message`; production should throw a **typed internal error** or retain the **cause** inside controlled internal exception handling rather than using a generic `Error` string as a source of truth. If a transaction is active, cleanup/rollback remains mandatory.

### 13.3. Constraint Conflicts and Safe Messages

Suppose creating a duplicate username fails. The database returns the constraint name and specific value. The public response can be:

~~~json
{
  "code": "conflict",
  "message": "The requested value is unavailable",
  "requestId": "req_a1b2c3"
}
~~~

Yet **not every uniqueness violation should say "value already exists"**. For email/username/password-reset flows or cross-tenant resources, existence messages can cause user enumeration or cross-tenant existence disclosure. More neutral wording and rate limiting may be needed per the threat model.

### 13.4. NoSQL Driver Errors

NoSQL errors can mention operators, collection names, indexes, document fields, or serialized queries. Never push raw **MongoDB/Elasticsearch/Redis** errors into public responses.

Also:

- Do not accept arbitrary query objects from clients;
- Use typed filters/allowlists;
- Bound regexes, aggregations, and query complexity;
- Do not treat error masking as NoSQL injection prevention;
- Do not log full queries containing PII.

### 13.5. Error-Based SQL Injection and Feedback Signals

Some injection attacks rely on the server returning distinct error messages to infer structure or data. Hiding stacks/error messages reduces **feedback signals**, but **does not fix injection in query construction**.

If a query still concatenates strings unsafely, even a generic error message leaves status, response length, or timing observable to attackers. Therefore:

**Injection prevention must begin with parameterization, strict input grammars, and least privilege; error handling is defense in depth, not a primary patch.**

## 14. Parsers, Templates, OS Commands, and Other Error Sinks

| Error Source | Content That Can Leak | Handling |
| --- | --- | --- |
| **SQL/NoSQL driver** | Query, schema/index names, parameters | Typed mapping, safe generic message |
| **LDAP parser/query** | Filter expression, directory base, server details | Fixed/escaped query grammar, internal diagnostics |
| **XPath/XQuery parser** | Expression source, namespaces/selectors | Variable binding, no public parser traces |
| **OS process** | Command args, file paths, stderr, environment | No-shell/arg arrays, cap stderr, redaction |
| **Template engine** | Template source, helper names, data context | Trusted templates, safe error boundary |
| **HTML sanitizer** | Raw fragment, rejected URL/attribute | Sanitizer policy, do not reflect fragment |
| **JSON/XML parser** | Raw input near error, byte offset, stack | Safe schema message, do not echo body |
| **Deserialization** | Class names, known types, gadget-like internals | Known-type allowlist, bounded generic error |
| **Filesystem API** | Absolute path, permissions, username | Logical resource errors, path containment |
| **External HTTP client** | Upstream host, token-bearing URI, response body | Dependency error type, redact URI/auth |
| **Cryptography/KMS** | Key identifiers, provider details | Generic failure, privileged audit |
| **LLM/tool connector** | Tool args, prompts, private documents | Tool boundary, redact traces, access control |

### 14.1. OS Process stderr Is Not a Public Message

A process can write arguments, local paths, or input data to stderr. Even when a command is invoked safely via an argument array instead of a shell, **stderr is still unsuitable for public disclosure**.

When returning an error to the client, use **processing_failed** or a public error code, never raw command lines, working directories, or stderr. Log only just enough internally without secrets.

### 14.2. Template Exceptions Do Not Replace Sanitizers

If a template engine errors on user-supplied markup, never return full template context for debugging. Also never allow untrusted user text to be compiled as template code. **Error masking does not make a template engine immune to injection**.

### 14.3. XML/JSON Error Details

A parser may report line/column numbers or paths to invalid fields. **Field paths** can be exposed if bounded and non-sensitive, but raw XML fragments or full parsed bodies must not automatically enter responses.

When a parser detects DTD/XXE or invalid type hints, return a generic input error per contract; never expose entity contents or local filesystem paths.

### 14.4. Errors From Downstream Stored in a Database

A service might store a raw exception in the database, and the next day an admin UI renders it with **innerHTML**. Even though the stack trace never hit the API directly, it can cause **stored XSS** if it contains user-controlled markup parsed as HTML.

Error messages in DBs, logs, or queues remain **untrusted content** at downstream renderers. Use text rendering or context-appropriate output encoding/sanitization while preserving RBAC and tenant scoping.

### 14.5. AI/Prompt and Tool Errors

A tool invoked by an AI agent can return exception text containing private document snippets, API keys, URLs, or user-controlled content. Never feed raw tool exceptions into a high-privilege prompt and treat them as instructions. When displaying to users, use a safe error code and request ID; when passing to an agent, separate tool result data from authority and restrict tool side effects.

## 15. Keeping Observability Without Exposing Stack Traces

### 15.1. Request IDs and Trace IDs

A **request ID** links a public error to internal logs/traces. A **trace ID** links multiple spans across services. Never return:

- Full internal trace topology;
- Hostnames/cluster IDs;
- Span attributes containing SQL/query/user data;
- Secret-bearing URLs;
- Unauthorized internal dashboard links.

IDs should be server-generated or validated/canonicalized per trust policy; never use arbitrary raw request headers as log field names or paths.

### 15.2. Logging Errors by Severity and Ownership

| Situation | Suggested Log Level | Notes |
| --- | --- | --- |
| Validation rejection from bad input | INFO/DEBUG or metric | Do not trigger error alerts for every typo |
| Unauthorized access denial | INFO/WARN per policy | Do not log sensitive resource details |
| Expected business conflict | INFO/WARN | Use stable public codes |
| Dependency timeout | WARN/ERROR | Classify retryability |
| Unexpected runtime failure | ERROR | Internal exception/tracing with redaction |
| Severe security policy violation | WARN/ERROR + audit | Avoid automatically attributing an attack from a single error |

Severity does not alter data-protection obligations. At high volume, sampling/aggregation may be needed to avoid log amplification.

### 15.3. Structured Logs Do Not Automatically Prevent Log Injection

JSON-serialized log objects avoid many newline framing issues, but you must still control:

- Raw strings being rendered as HTML in log viewers;
- Log query consoles interpreting wildcards/regexes;
- Attacker-created field names causing high cardinality;
- Exceptions containing multiline stacks and raw inputs;
- Collectors/forwarders reformatting or truncating events;
- Debug logs being shipped to third parties.

Use application-defined field names and bounded values. Never turn **error.message** into `eventType`, `routeId`, a metric label, or a SQL search expression.

### 15.4. Redaction: At the Source and at the Collector

A practical setup should combine:

- Not capturing Authorization/Cookie/Set-Cookie, API keys, or session tokens by default;
- Dropping or masking passwords, credit cards, and personal identifiers per policy;
- Redacting URI query parameters containing secrets;
- Avoiding logging full request/response bodies except in approved evidence flows;
- Avoiding logging SQL parameter values;
- Configuring stack capture and exception chaining;
- Testing redaction with dummy canary secrets;
- Enforcing RBAC and TTLs on diagnostic stores;
- Auditing access to logs containing sensitive data.

**Regex-based redaction cannot guarantee removing every secret**. Data minimization before logging is more reliable than stripping secrets from huge payloads after capture.

### 15.5. Exception Cause Chains

A service-layer exception may wrap a DB error:

~~~text
OrderCreateFailed
  caused by DatabaseWriteFailed
    caused by DriverSQLException
~~~

If a public serializer walks **cause** or **innerException**, stacks and DB details can leak even when the top-level error message is neutral.

Publicize only codes/statuses from typed application errors; inspect cause chains only internally per policy.

### 15.6. Exception Fingerprints and Grouping

Never use raw messages containing user input as metric labels; that causes high cardinality and can leak data. Group by:

- Internal error class/category;
- Route template;
- Release version;
- Stack fingerprint processed by a sanitizer/collector;
- Application root-cause code;
- Logical service/dependency ID, not sensitive hostnames.

To investigate a case, `requestId`/`traceId` enables lookup in an authorized store without returning stacks to callers.

### 15.7. Retention and Authorization

Logs containing stack traces must clearly define:

- Owner;
- Legal/retention policy;
- Access roles;
- Data classification;
- Encryption;
- Sharing/export controls;
- Deletion/rotation;
- Incident response procedures.

Never paste full traces into public chat, public issue trackers, or customer emails. If a support artifact must be shared, prepare a **sanitized**, reviewed version.

## 16. Multi-Tenant Isolation and Privacy in Error Responses

### 16.1. Do Not Reveal Another Tenant's Resources Through Errors

An endpoint:

~~~text
GET /v1/orders/{orderId}
~~~

must verify the authenticated tenant and resource ownership. If a tenant A user tries an ID belonging to tenant B, returning:

~~~json
{
  "error": "Order belongs to tenant B",
  "ownerEmail": "owner@example.invalid"
}
~~~

is a metadata leak. Even without a stack trace, the error body violates isolation.

A policy may return **404/resource_not_found** for both nonexistent and out-of-scope resources. Some systems return **403** for forbidden actions when the user already knows the resource is valid. The choice must be explicit and consistent with the privacy contract.

### 16.2. Uniqueness Errors and User Enumeration

Sign-up or password reset might report "email already has an account", creating a user enumeration channel. Not every product must hide registration status, but assess:

- Is the disclosed data public or private?
- Can callers probe millions of values?
- Are rate limits, abuse detection, and CAPTCHA applied where appropriate?
- Are there obvious response timing/status/header differences?
- Is anti-account enumeration required?

Error handling must reflect product and privacy policy, not solely stack masking.

### 16.3. Authorization Denials Must Not Produce Side Effects

A **permission_denied** error does not ensure safety if code already updated the DB or emitted an event before checking permissions.

Typical ordering:

~~~text
Authenticate caller
  -> validate request/schema
  -> resolve authorized tenant context
  -> authorize action/resource
  -> execute scoped business transaction
  -> commit
  -> safe success/error response
~~~

In some architectures, authentication occurs before body parsing; exact order may vary. The **invariant** is zero privileged mutations before every required check succeeds.

### 16.4. Tenant IDs in `requestId`/Logs

Do not embed tenant IDs or emails in client-facing `requestId` values. An opaque random ID lowers metadata leak risk. Internal logs may include tenant references under RBAC/retention policies, but never put them into unprotected public trace URLs.

### 16.5. Do Not Log Full Resources When Authorization Fails

If A attempts to read B's order, the system can log an **authorization_denied** event with `routeId`, principal category, `requestId`, and reason code. Loading all of order B or logging B's fields is unnecessary to verify permissions.

Authorization should be enforced in scope rather than loading unauthorized data and describing the owner in an exception message.

## 17. HTML Error Pages, Reflected XSS, and Output Encoding

### 17.1. Never Embed Raw Exceptions Into HTML Templates

An error page might contain:

~~~html
<h1>Something went wrong</h1>
<p>InternalError: invalid user input ...</p>
~~~

If **invalid user input** originates from a URL/query/body and is concatenated into HTML unencoded, it can become **reflected XSS**. Even without JavaScript execution, the UI can suffer HTML injection/phishing.

Never construct error pages with:

~~~javascript
// AVOID:
res.status(500).send(
  "<pre>" + error.message + "</pre>"
);
~~~

Safer approach:

~~~javascript
res.status(500).type("html").send(
  "<h1>Something went wrong</h1>" +
  "<p>Reference: request failed</p>"
);
~~~

If `requestId` must be shown, use a server-generated ID with a restricted grammar and template autoescaping. Never place raw exceptions or raw URLs in HTML source.

### 17.2. JSON Output Encoding Is Not HTML Output Encoding

A string serialized with **JSON.stringify** is JSON data when the response has a JSON `Content-Type`. If a browser or frontend takes **error.message** from JSON and assigns it to **innerHTML**, it can be interpreted as markup.

In frontend code:

~~~javascript
const message = String(errorResponse.message ?? "");

errorElement.textContent = message;
~~~

Never treat an HTML-escaped string as a cross-sink cure-all. JSON serializers only protect JSON syntax; DOM sinks require text rendering or a sanitizer where rich HTML is truly permitted.

### 17.3. Avoid Raw Reflected Paths and Query Strings

Many error pages display "Not found /requested-path". Yet request paths can contain encoded characters, control chars, or HTML-like syntax.

If a path is needed in the UI:

- Use framework autoescaping/`textContent`;
- Bound length;
- Never display query secrets;
- Use only suitably normalized semantic paths;
- Avoid repeated percent/HTML entity decoding outside contract;
- Never use raw paths as redirect destinations.

### 17.4. HTTP Response Headers Also Have a Trust Boundary

Never place raw `error.message` into:

~~~http
X-Error-Detail: raw exception text
~~~

Exceptions can contain newlines, non-ASCII bytes, or unbounded data. Header injection/CRLF handling varies by HTTP library/proxy; the safest approach is **never using exception text in headers**.

If publishing **X-Request-ID**, use a server-generated opaque ID with restricted charset and length.

### 17.5. Content-Security-Policy Is Defense in Depth

An appropriate CSP reduces the impact of certain XSS attacks, but does not replace output encoding or make raw exception HTML safe. Never disable CSP to debug production error pages.

### 17.6. Difference Between Debug Pages and Production Error Pages

Developer error pages can render:

- Stack traces;
- Source snippets;
- Variables;
- Request headers/cookies;
- Environment/debug configuration.

These are invaluable in protected local environments. However, **public production** or **staging with real data or Internet exposure** is not the place to display them. Check static/CDN error pages and deployment-specific handlers too.

## 18. Configuration, Deployment, and Error Visibility

### 18.1. Debug Configuration Is Not Just a Single Boolean

An application spans multiple layers:

~~~text
CDN / reverse proxy
  -> application server
  -> framework middleware
  -> controller/service
  -> database / external API
  -> observability agent
~~~

Each layer can generate its own error response. Even if the app handler is generic, an upstream proxy emitting file paths or host details still leaks information.

Test in a **production-like deployment** with the same routing and proxy error interception.

### 18.2. Django: `DEBUG` and Public Error Pages

In Django, **DEBUG=True** enables detailed technical error pages unsuitable for production. When deploying, ensure:

- `DEBUG=False`;
- Proper **ALLOWED_HOSTS** configuration;
- Custom 400/403/404/500 handlers where needed;
- No rendering of raw exception details inside templates;
- No exposing logs/developer pages via other endpoints;
- Internal error logging with redaction;
- Testing both middleware and view errors.

Never check only the Django setting while ignoring reverse proxies, admin debug tools, or custom JSON exceptions.

### 18.3. Go `net/http` and Panic Handling

In Go, panics inside request handlers interact with server-level recovery behavior; connection recovery and logging depend on the server implementation. Custom **recover** middleware must:

- Ensure panic values/stacks are never exposed publicly;
- Log under proper controls;
- Avoid rewriting status once headers/body have been sent;
- Never leave panics unhandled in unmanaged background goroutines;
- Test responses when handlers panic;
- Never turn connection failures into "success" responses.

For public 500s, use **http.Error** or a JSON writer with the right `Content-Type` and a fixed message before the response starts; never pass **fmt.Sprintf("%v", recovered)** to the client.

### 18.4. Source Maps and Debug Artifacts

Even when runtime responses omit stack traces, a frontend may publish source maps or debug bundles revealing source code, route names, or internal comments. This is a distinct boundary from server stack traces; manage source maps and build artifacts according to your threat model.

Do not rely on hiding source maps as an injection patch; client-side code is downloaded to run and must never contain secrets.

### 18.5. Health, Metrics, Actuator, and Debug Endpoints

A public **/health** page must not return full database URIs, environment variables, exception class names, or internal host details. Common pattern:

- Public liveness with minimal status;
- Internal readiness and dependency details behind authentication/network restrictions;
- Metrics/tracing endpoints restricted to operators;
- Thread dumps/heap dumps/debug tooling kept non-public;
- Controlled CORS and proxy routing;
- Support diagnostics requiring auditing/JIT access.

### 18.6. Custom 404/500 Templates Can Also Fail

If an error handler has to query a DB, render a complex template, or call an external service before building a response, it can throw a second error and accidentally trigger a debug fallback.

Maintain a **minimal safe fallback** with minimal dependencies that needs no database to return "Internal Server Error" with `requestId`.

### 18.7. Essential Release Checks

Before deploying:

- Verify debug mode is disabled in public environments;
- Smoke-test an intentional 500 error in a test environment;
- Confirm `Content-Type`/status and absence of stack traces;
- Check proxy responses when the upstream app is unavailable;
- Audit env overrides and feature flags;
- Test security/auth failures;
- Verify telemetry retention and access controls;
- Verify canary secrets do not appear in public responses/logs outside policy;
- Ensure rollbacks do not re-enable debug responses.

## 19. Complex Failure Modes

### 19.1. The Exception Handler Throws an Exception

For instance, a public mapper tries to serialize an object with a reference cycle or calls a failing translation service. When the error handler errors, the framework may fall back to default debug HTML.

Solutions:

- Simple public error DTO containing only primitive fields;
- Never include exception objects;
- Never call DBs/networks in the generic fallback;
- Test fallback behavior when logger/translator services are unavailable;
- Minimize template and localization dependencies;
- Avoid unbounded recursive error handling.

### 19.2. Logging Fails

If the logging service is unavailable, never return raw exceptions to clients merely because telemetry failed. Use bounded fallback logging/metrics per platform and never block user responses indefinitely waiting for log delivery.

Never require log success as a blocking precondition for an HTTP response if doing so creates deadlocks or leaks internals.

### 19.3. Partial Transaction Failure and Error Semantics

Suppose a client creates a payment/order, the DB commits, and then the response times out. A generic 500/timeout does not prove the operation rolled back.

Design client/server retries and idempotency, provide status-check APIs, and never write stack traces or transaction details into responses to "explain". The critical invariant is **accurate business outcome and zero duplicate side effects**.

### 19.4. Error Storms and Log Amplification

A single request can trigger multiple exceptions, or a dependency outage can cause thousands of errors per second. If every error logs a full stack + body:

- Disk/log pipelines can saturate;
- Secrets/PII get logged repeatedly;
- Alerts lose signal;
- Observability costs spike;
- Error endpoints can become a DoS vector.

Apply sampling, aggregation, rate limiting, bounded log payloads, and workload-appropriate circuit breakers. Even when throttling logs, public responses must still have safe statuses/codes.

### 19.5. Client-Visible Stacks in Development Previews

A staging environment may be used by QA, partners, or hold near-production data. Never assume "staging" equals a trusted local developer console. If debug features exist, require authentication, network isolation, data masking, and temporary access. Safer still: never expose stacks publicly, letting engineers inspect them in internal trace systems.

### 19.6. Cause Chains Containing Sensitive Data

A top-level application exception may carry a neutral `publicCode` while an inner cause contains a database query or URL token. If a logger or serializer traverses nested causes and writes them to the response, the no-stack-trace policy breaks.

Test exceptions with nested causes holding a **canary secret** and confirm public responses omit that token. Internal logs must also enforce redaction.

### 19.7. Localization and Raw Exceptions

Never use a dependency error message string as a localization key and fall back to returning the raw text when translation is missing. Choose fixed **public codes**, map them to safe localized copy, and use a generic fallback. Never allow raw user input to construct localization template keys.

### 19.8. Error Classification by Substring

The phrase "duplicate key" appearing in a message does not prove it is a publishable business conflict. Use typed errors or verified structured DB error code/constraint mappings. Never parse arbitrary strings that could contain attacker-controlled text to decide permissions, statuses, or public messages.

### 19.9. Error Pages Can Violate Tenant Isolation

A multi-tenant admin dashboard may store **lastError** with a full exception containing tenant B's internal paths, DB queries, or resource data. If a support/customer portal lets tenant A read that `lastError`, data leaks through the **error record**, not the primary business table.

Error/status records and trace links require scoping/ACLs/retention. Never use another tenant's data to build public error details.

### 19.10. Error Masking Hides Bugs Without Fixing Security Flaws

After switching an API from raw stacks to generic 500s, SQL injection, path traversal, template injection, or cross-tenant access bugs may still remain. Safe error responses only reduce disclosure. Fix the root cause: prepared statements, validation, authorization, output encoding, and least privilege.

## 20. Testing Strategy: Proving No Stack Traces Leak Into Public Channels

An API returning 500 with a short message does not prove every exception is masked properly. **Error paths must be actively triggered in a test environment**, observing the entire public response and side effects, then verifying internal diagnostics linked by `requestId`.

### 20.1. Basic Test Oracle

For an unexpected exception generated by a test harness:

~~~text
Given:
  public endpoint uses production-like error configuration
  request is sent by a normal caller
  internal function intentionally throws TestInternalException
  exception contains a canary secret in message/cause

When:
  client calls endpoint

Then:
  HTTP status matches expected error mapping (typically 500)
  body contains public code + requestId
  body DOES NOT contain:
    - TestInternalException
    - stack / stacktrace / traceback / innerException
    - local source path, line number, package/class names
    - database URI, raw SQL, canary secret
  response headers contain no raw exception
  no debug HTML page is returned
  internal telemetry records requestId for authorized lookup
  no unexpected business side effects occur
~~~

This is a safe test: it uses a **fake canary secret** solely to detect leaks, never real credentials.

### 20.2. Testing HTTP Responses at the Byte Level

A test should inspect:

- HTTP status code;
- `Content-Type` and JSON parsing;
- Raw response bytes;
- Headers/trailers;
- Error body fields;
- `Cache-Control` where policy requires;
- `requestId` format;
- Response size bounds;
- CORS/proxy responses if the API is public cross-origin.

Do not assert only **statusCode===500**; the body might still contain an exception. Also do not assert only that **"stack" is absent**: stack frames can be returned under **trace**, **details**, **cause**, **debugInfo**, **exception**, **source**, or embedded inside a message string.

### 20.3. Testing Express With an Endpoint That Intentionally Throws

Jest/Supertest skeleton assuming **app** is exported from the server module and has a test-only route enabled in the test environment:

~~~javascript
import request from "supertest";
import { app } from "../app.js";

test("unexpected error does not leak diagnostics", async () => {
  const response = await request(app)
    .get("/test-only/throws-internal-error");

  expect(response.status).toBe(500);
  expect(response.body.code).toBe("internal_error");
  expect(typeof response.body.requestId).toBe("string");

  const serialized = JSON.stringify(response.body);

  expect(serialized).not.toMatch(/stack|stacktrace/i);
  expect(serialized).not.toMatch(/SQLException|TypeError/i);
  expect(serialized).not.toContain("CANARY_DO_NOT_EXPOSE");
  expect(serialized).not.toContain("/srv/app/");
});
~~~

**Note:** The route **/test-only/throws-internal-error** is a test fixture only and must not exist or be reachable in production deployments. To test a production-like pipeline without adding routes, mock a dependency in an integration environment to force an internal error from a valid endpoint.

### 20.4. Testing Parser Errors Without Reflecting Raw JSON

Fixture:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"quantity":
~~~

Expected:

- `400`/`invalid_json` if the contract classifies it that way;
- No raw parser stack/byte dump/source file path;
- No raw request payload echo;
- No DB mutation;
- Logger does not record full request body;
- Every error response has a `requestId` usable for finding internal logs.

### 20.5. Testing SQL Constraints With Fake Data

Create two records with duplicate unique keys per the business contract. Verify:

- Public response matches the published conflict or mapping;
- No database constraint name/schema/table is returned;
- No raw SQL statement/driver class is returned;
- No cross-tenant existence data is leaked;
- Transaction rollback/DB state is accurate;
- Internal logs carry reason codes/traces for investigation.

### 20.6. Testing Exceptions With Nested Causes

A fake exception having:

~~~text
PublicOperationFailed
  caused by InternalDatabaseError(
    "CANARY_DO_NOT_EXPOSE"
  )
~~~

If the application wraps/serializes nested causes, the canary can leak into responses. Test all of:

- **cause**;
- **innerException**;
- **stack**;
- **errors** arrays;
- **details/debug**;
- **toJSON/custom serializers**;
- **GraphQL extensions**;
- **gRPC status details/trailers**.

### 20.7. Testing That the Frontend Does Not Render Error Messages as HTML

A frontend may receive public error messages from the API or raw field paths from validation responses. Use a browser DOM assertion:

~~~javascript
const message = "<b>sample</b>";
const node = document.createElement("div");

node.textContent = message;

console.assert(node.textContent === message);
console.assert(node.querySelector("b") === null);
~~~

This demonstrates fundamentally that error content is treated as text. For rich error formatting, ensure markup is generated by the application, never from raw user-controlled messages.

### 20.8. Testing Tenant/Resource Enumeration

Seed tenant A and tenant B with distinct IDs. Call endpoint A with B's ID and a completely nonexistent ID; compare responses against the privacy contract:

- Never return tenant B's owner;
- Never return B's data body;
- Never leak table/constraint/SQL details;
- Zero side effects on B;
- Caches and log viewers do not expose B's data to A.

### 20.9. Testing Failures After Response Has Started

On a streaming endpoint, force an error **after the first bytes**:

- Do not append a full stack into the stream;
- Do not write JSON Problem Details into the middle of a CSV/PDF;
- Provide safe abort/error event/status records;
- Client recognizes incomplete state;
- Temporary output is cleaned up;
- Internal traces hold `requestId`;
- Never let a job report a false completed status.

### 20.10. Testing Reverse Proxies and Debug Environments

Hit the same failing route when:

- Backend is up but throws;
- Backend is unreachable;
- Gateway times out;
- Proxy fails to connect;
- Framework debug config is misconfigured;
- Error template throws a secondary error;
- API container restarts;
- Service dependency is temporarily unavailable.

Public responses must contain no absolute server paths, hosts, traces, or debug pages from **any layer**.

### 20.11. Testing Log Redaction

Use fake canary values:

~~~text
authorization = "Bearer CANARY_DO_NOT_EXPOSE"
cookie = "session=CANARY_DO_NOT_EXPOSE"
db_password = "CANARY_DO_NOT_EXPOSE"
user_input = "<b>dummy</b>"
~~~

Raise an exception containing those values in a controlled fixture. Verify:

- Public responses contain no canary;
- Internal logs contain no secrets or have them redacted per policy;
- Stack captures have bounded size;
- Log viewer displays user text safely;
- Metric labels contain no raw canaries;
- Third-party tracing exporters enforce filters;
- Full request headers/bodies are not logged.

### 20.12. Never Use Real Data to Test Disclosure

Never use production credentials or attempt to provoke errors on others' systems. All negative tests use **test tenants, test databases, dummy secrets, and simulated dependency failures**.

## 21. 100-Case Error and Stack Trace Test Matrix

| ID | Category | Scenario | Expected Outcome |
| --- | --- | --- | --- |
| EH-01 | Baseline | Valid request | No error/debug fields |
| EH-02 | Unexpected | Handler throws generic Error | 500, public code, no stack |
| EH-03 | Unexpected | Simulated null dereference/TypeError | Generic 500 |
| EH-04 | Unexpected | Error contains source path | No path exposed |
| EH-05 | Unexpected | Error contains line number | No source frame exposed |
| EH-06 | Unexpected | Error contains class/package name | No internal type exposed |
| EH-07 | Unexpected | Inner exception/cause | Nested internals not serialized |
| EH-08 | Unexpected | `Error.toJSON` includes stack | Public mapper ignores it |
| EH-09 | Unexpected | Error message contains canary | Response omits canary |
| EH-10 | Unexpected | Error message contains newline | Does not split headers/logs |
| EH-11 | JSON | Malformed JSON body | `400`/`invalid_json`, no stack |
| EH-12 | JSON | Body too large | `413`, no parser trace |
| EH-13 | JSON | Wrong root type | Controlled schema error |
| EH-14 | JSON | Unknown field | No raw field/reflection outside policy |
| EH-15 | JSON | Deeply nested body | Bounded error/time |
| EH-16 | XML | Malformed XML | No parser source code exposed |
| EH-17 | XML | DTD/XXE rejected | No local path/entity exposed |
| EH-18 | Validation | Quantity out of range | Safe field error |
| EH-19 | Validation | Extremely long field name | Truncated/safe error path |
| EH-20 | Validation | Field name with HTML-like text | JSON-escaped, text-safe |
| EH-21 | AuthN | Missing credentials | `401`/safe challenge |
| EH-22 | AuthN | Invalid token | Token not disclosed |
| EH-23 | AuthN | Expired session | No signing internals exposed |
| EH-24 | AuthZ | Insufficient permissions | `403`/`404` per privacy policy |
| EH-25 | AuthZ | A accesses B's resource | B's owner/data not leaked |
| EH-26 | AuthZ | B's ID vs. nonexistent ID | No existence leak outside policy |
| EH-27 | AuthZ | Denied write | No mutation before response |
| EH-28 | SQL | Syntax/driver exception | No SQL text leaked |
| EH-29 | SQL | Missing column/table | No schema names leaked |
| EH-30 | SQL | Unique violation | Safe conflict mapping |
| EH-31 | SQL | FK violation | No cross-tenant IDs leaked |
| EH-32 | SQL | SQLSTATE/driver metadata | No internals published |
| EH-33 | SQL | DB URI with credential | Redacted |
| EH-34 | SQL | SQL params with PII | Raw params not logged |
| EH-35 | SQL | Connection refused | Generic dependency/internal failure |
| EH-36 | SQL | Transaction rollback error | No false success |
| EH-37 | NoSQL | Invalid operator | No raw query leaked |
| EH-38 | NoSQL | Index/collection error | No backend topology leaked |
| EH-39 | LDAP | Invalid filter expression | No filter/base DN leaked |
| EH-40 | XPath | Invalid expression | No XPath source leaked |
| EH-41 | Template | Rendering throws | No template source returned |
| EH-42 | Template | Error contains untrusted HTML | No reflected XSS |
| EH-43 | Template | Error page itself throws | Minimal safe fallback |
| EH-44 | OS | Process exits nonzero | No command/stderr published |
| EH-45 | OS | Command args contain token | Redacted/unexposed |
| EH-46 | Files | Missing local file | No absolute filesystem path leaked |
| EH-47 | Files | Permission denied | No service account name leaked |
| EH-48 | Dependency | HTTP client timeout | No internal URL leaked |
| EH-49 | Dependency | Upstream returns HTML error | Not forwarded raw |
| EH-50 | Dependency | TLS/certificate failure | No secrets/host details leaked |
| EH-51 | Express | Async handler rejection | Caught by central handler |
| EH-52 | Express | Error middleware at pipeline end | Generic JSON, no stack |
| EH-53 | Express | JSON parse error | Safe 400 mapping |
| EH-54 | Express | `res.headersSent` | Does not append trace to stream |
| EH-55 | FastAPI | `RequestValidationError` | Safe 422/400 response |
| EH-56 | FastAPI | Unexpected `Exception` | Generic 500 |
| EH-57 | FastAPI | `debug=True` in public deployment | Detected/prohibited |
| EH-58 | FastAPI | `HTTPException` detail with internals | No leak |
| EH-59 | Spring | `@RestControllerAdvice` generic fallback | Generic 500 |
| EH-60 | Spring | Boot `include-stacktrace` setting | `never` in public |
| EH-61 | Spring | Auth error from security filter | Safe 401/403 |
| EH-62 | Spring | DB error wrapped by service | Cause not leaked |
| EH-63 | .NET | Exception Handler Middleware | Public generic Problem Details |
| EH-64 | .NET | Developer Exception Page in prod | Disabled |
| EH-65 | .NET | `InnerException`/`StackTrace` | Not serialized |
| EH-66 | .NET | `CustomizeProblem` on 4xx | Does not blindly set `internal_error` |
| EH-67 | Django | `DEBUG=True` in public | Detected/prohibited |
| EH-68 | Django | Custom 500 page | No source locals |
| EH-69 | Go | Handler panic | Panic value not exposed |
| EH-70 | Go | Header/body already started | Stack not written to response |
| EH-71 | GraphQL | Unexpected resolver exception | Safe `errors[]` |
| EH-72 | GraphQL | `extensions.stacktrace` | Not public |
| EH-73 | GraphQL | Partial data + error | No unauthorized fields leaked |
| EH-74 | gRPC | `INTERNAL` status | Message contains no stack |
| EH-75 | gRPC | Metadata/trailers | No internal diagnostics |
| EH-76 | gRPC | Stream failure | Safe status, no stack |
| EH-77 | WebSocket | Message processing exception | Safe error event |
| EH-78 | WebSocket | Close reason | No raw exception |
| EH-79 | SSE | Error after headers | Safe event/close |
| EH-80 | Stream | PDF/CSV download throws | Stack not appended to artifact |
| EH-81 | Queue | Worker fails | Public job status has no raw error |
| EH-82 | Queue | Dead-letter queue | ACLs/retention enforced |
| EH-83 | Queue | Retry same job | No duplicate side effects |
| EH-84 | Logs | `Authorization` header canary | Secret not logged |
| EH-85 | Logs | Cookie/session canary | Secret not logged |
| EH-86 | Logs | Raw body with PII | No unapproved full capture |
| EH-87 | Logs | User-controlled message with CRLF | Structured/bounded |
| EH-88 | Logs | Error message as metric label | No high cardinality |
| EH-89 | Logs | Log viewer renders raw markup | No XSS |
| EH-90 | Logs | Excessive stack retention | Retention policy enforced |
| EH-91 | Trace | Correlation ID in public response | Lookup requires authorization |
| EH-92 | Trace | Trace UI link from client | Cannot bypass log RBAC |
| EH-93 | Health | Public health endpoint | No DB URI/config dumps |
| EH-94 | Proxy | Backend 502/504 | No internal host/stack |
| EH-95 | Proxy | Upstream app unavailable | Safe fallback page |
| EH-96 | Environment | Production debug config | Disabled |
| EH-97 | Environment | Staging with public users | Debug data not exposed |
| EH-98 | Resource | Error storm | Bounded logs/responses |
| EH-99 | Regression | Framework/ORM upgrade | Stack masking tests PASS |
| EH-100 | End-to-end | Browser → proxy → app → DB failure | Safe public error + internal correlation |

### 21.1. How to Use the Matrix

Not every application uses GraphQL, gRPC, WebSockets, Go, and Spring simultaneously. Select relevant cases while **ensuring every entry point and error sink actually used by the system is tested**.

Each test should establish:

- Who is the caller and what permissions do they have?
- Which layer raised the error?
- Which public channels can observe the error?
- What internal telemetry is permitted to retain what data?
- What is the response status/code?
- Are there business side effects or partial commits?
- Do stacks/secrets/PII appear in public responses, headers, HTML, jobs, or logs?

### 21.2. Do Not Rely on a Single Keyword Blacklist

A test checking only for the word **stack** easily misses:

~~~text
at com.example.orders.Repository:42
/srv/app/orders/service.py:88
Caused by DriverException: ...
SQL query failed in ...
~~~

Test for **canary secrets**, fake file paths, class names, and structured fields—not just one word. Also avoid false positives on valid public messages containing the word "stack" in another domain context.

### 21.3. Positive Controls: Clients Must Still Be Able to Fix Errors

If an API returns **internal_error** for every invalid input, UX and operations suffer. Verify that:

- Malformed JSON receives a reasonable public code;
- Validation reports permitted fields/ranges;
- 401/403/404 are distinguished properly per policy;
- 409 conflicts behave consistently;
- 429/503 retry guidance is accurate when needed;
- `requestId` suffices for internal support lookup;
- No implementation details are disclosed.

### 21.4. Internal Observation Must Be Verified Separately

A test can use a mock internal trace collector with test permissions to assert:

- The error event carries the matching `requestId`;
- The exception category is recorded properly;
- Secret canaries do not appear outside the redaction policy;
- Logs are not flooded;
- Full request bodies are not logged outside policy;
- Correlation does not rely on unvalidated client-controlled identifiers.

**Hiding stack traces publicly must not destroy the ability to identify and fix product bugs.**

## 22. Practical Scenarios and Decision-Making

### 22.1. Database Error Exposes Table Name

**Context:** An order-creation API uses prepared statements properly. An unapplied migration causes the DB to error with a missing internal table name. The controller catches the exception and returns **error.message** in HTTP 500.

**Problem:** SQL injection is not necessarily present, yet the response exposes schema, driver, and topology. If logs or telemetry also capture SQL parameters, PII is at risk internally as well.

**Fix:** Map unexpected DB failures to **internal_error** and `requestId`. The internal event records a reliable classification like **schema_migration_missing** without sending table names to the client. Add migration readiness checks and integration tests.

### 22.2. Parser Error Response Contains Raw XML Fragment

**Context:** A partner submits invalid XML. The parser reports an error with a fragment and source offset. The API echoes the message so the partner can debug easily.

**Problem:** The fragment may contain PII, entity declarations, or HTML-like strings. If the partner portal renders the raw fragment as HTML, information disclosure combines with XSS.

**Fix:** Return **invalid_xml** with `requestId`; if line/column is needed, return controlled, bounded integers per policy without the raw fragment. Partners consult schema documentation and test fixtures in integration environments; full diagnostics stay in protected internal channels.

### 22.3. Debug Page Accidentally Enabled When Promoting Staging to Production

**Context:** Release configuration has a misconfigured environment variable. A null dereference causes the framework to display an interactive debug page.

**Problem:** The page contains stacks, file paths, request context, or environment configuration reachable by public callers.

**Fix:** Fail deployment preflight if debug mode or public debug middleware is enabled; run integration smoke tests forcing unexpected 500s through the real proxy; restrict developer pages strictly to protected local development.

### 22.4. GraphQL Error Extensions Contain Stacktrace

**Context:** The REST error handler masks stacks, but the GraphQL gateway still returns **extensions.stacktrace** when resolvers fail.

**Problem:** Another API surface broke the public error policy even though the backend service threw the same exception type.

**Fix:** Apply GraphQL error masking at the gateway/server so raw backend exceptions are never copied into `extensions`. Test error paths with both normal authenticated users and anonymous callers, keeping `requestId`/trace correlation in internal collectors.

### 22.5. Job Status Returns Raw Stack

**Context:** PDF export runs in the background. The worker saves **lastError=exception.stack** on the job record; the frontend calls `GET /jobs/{id}` which returns the whole record.

**Problem:** A public endpoint indirectly displays full stacks potentially holding file paths, template data, or PII. This is **second-order disclosure**.

**Fix:** Separate **public job status** from **internal diagnostic events**; raw errors go only to authorized internal telemetry. Job status returns **processing_failed**, `requestId`, and appropriate retry/cleanup state.

### 22.6. Support Portal Renders HTML From Exceptions

**Context:** The logger captures raw exception messages. The support portal renders `log.message` using an HTML-injection-prone method to preserve newlines.

**Problem:** Exception messages can contain user-controlled text. Data inside logs is not automatically trusted HTML.

**Fix:** Have the UI use `textContent` with CSS **white-space: pre-wrap** or framework text interpolation. Enforce tenant/role ACLs on log access and avoid capturing secrets in the first place.

### 22.7. Registration Email Returns Different Errors Based on Account Existence

**Context:** A sign-up form returns DB unique violations directly, exposing whether an email exists and the unique index name.

**Problem:** Beyond schema leakage, this enables account enumeration.

**Fix:** Use a public code matching business/anti-enumeration policy, align response semantics where required, apply rate limiting, and categorize conflicts internally. Never send constraint names to clients.

### 22.8. Request Times Out After Writing Order

**Context:** The DB committed, but the API timed out sending the response. The client received 500 and was told "retry immediately".

**Problem:** Retrying may create duplicate orders even though stack traces were masked.

**Fix:** Apply idempotency, transaction outcome/operation status checks, and retry policies; public errors include `requestId` without promising "no changes were made" unless verified.

### 22.9. External API Error Contains URL With Token

**Context:** An HTTP client builds an exception containing a URL with a token in its query string. The service forwards the raw error to callers.

**Problem:** Both the token and internal hostname can leak through responses and logs.

**Fix:** Use logical upstream service names, avoid logging full sensitive URLs, keep credentials out of URLs, redact at client/logger layers, and return a generic dependency error publicly.

### 22.10. Client Intentionally Sends Extremely Long Field Names

**Context:** The API returns every unknown JSON property name in validation errors; a request contains thousands of bogus fields.

**Problem:** Response/log amplification and high-cardinality metrics. If field names contain controls/markup, downstream viewers risk injection too.

**Fix:** Bound schema validation and max error count, escape field paths per JSON Pointer, never put raw keys in metric labels, and apply appropriate rate limits.

### 22.11. Microservice A Forwards Service B's Errors Verbatim

**Context:** API gateway A calls internal service B. B returns an HTML error page with a stack trace; A forwards the body straight to the mobile client.

**Problem:** B operates at an internal trust level, yet A promoted its output into a public response.

**Fix:** A must map errors **by upstream status/trusted protocol code** rather than forwarding arbitrary bodies. Gateways use generic 502/503 mappings; internal logs use correlation IDs to trace into B.

### 22.12. Errors and Authorization Cross Boundaries

**Context:** A service queries resource B to compute a "not authorized" error, then returns 403—but logs already recorded the entire object B.

**Problem:** The public response hides stacks, yet the system accessed and logged out-of-scope data.

**Fix:** Query with tenant scoping and authorize before loading sensitive fields; logs record minimal identifiers rather than raw domain entities; test for zero side effects and zero cross-tenant data leaks.

## 23. Misconceptions to Avoid

### "No Word 'stack' in the Response Means It Is Safe"

False. Stack frames can be serialized into **details**, **trace**, **cause**, **debug**, HTML comments, or headers. Raw SQL or secrets can also leak without a single stack line.

### "Just Catch Exception in Every Function and Return null"

False. Swallowing errors loses state, creates false successes, and can hide partial mutations. Use typed domain errors, central fallbacks, logging/auditing, and transaction management.

### "All Errors Should Return 500 So Attackers Learn Nothing"

False. Malformed input, authentication, rate limiting, conflicts, and dependency outages have distinct semantics. Accurate public codes/statuses help clients and operations as long as internals stay hidden.

### "All 500s Should Become 400 Because a Request Triggered Them"

False. A request can trigger an internal bug that is not the user's responsibility to fix. Wrongly using 400 semantics masks incident severity.

### "Hiding Stacks Automatically Fixes SQL Injection"

False. Error masking only reduces signal leaks; string concatenation in SQL remains dangerous. Prepared statements, least privilege, and input grammars are the primary defenses.

### "If Logs Are Internal Only, We Can Log All Secrets"

False. Internal logs still have viewers, exporters, retention windows, backups, and cross-tenant exposure risks. Data minimization and RBAC still apply.

### "Structured JSON Logging Eliminates Log Injection and XSS"

False. Log viewers can render raw text as HTML, metric labels can be attacker-controlled, and collectors can reformat events. Encode/validate per consumer and keep fields bounded.

### "Every `exception.message` Is Harmless Once Passed Through `JSON.stringify`"

False. JSON serialization protects JSON syntax, but messages can still carry secrets or implementation details. Frontends using `innerHTML` can also turn JSON strings into markup.

### "The More Metadata in a Public `requestId`, the More Useful It Is"

False. An opaque ID is sufficient for internal lookup. Embedding tenant IDs, hostnames, emails, or source paths into `requestId` creates disclosure.

### "Authorization Denials Should Name the Resource Owner So the Caller Knows Why"

False. Unauthorized callers have no need to know owner identities or tenants. Use privacy-safe error mapping and log internally per policy.

### "Debug Mode in Staging Is Always Safe"

False. Staging may be publicly reachable or contain sensitive data. Debug exposure must follow trust boundaries, not environment names.

### "One `@ExceptionHandler` or Middleware Covers the Entire System"

False. Gateways, security filters, GraphQL, gRPC, streams, jobs, and process errors have separate paths. Inventory and test all of them.

### "Return Stacks to Admin Users Because Admins Have Privileges"

Tenant admin privileges do not inherently grant access to infrastructure internals, secrets, or other tenants' data. Diagnostics require dedicated operator RBAC, auditing, and minimization.

### "Stack Traces Never Contain Raw Input So They Need No Inspection"

Never assume that. Inner exceptions and driver errors can include inputs, URLs, SQL parameters, or local variables depending on the runtime. Test with canary data and inspect logger configurations.

### "HTTP 500 Proves the Database Transaction Rolled Back"

False. Timeouts or response failures can occur after commit. Use idempotency, transaction handling, and status reconciliation.

### "A Detailed Public Error Message Is Always Better"

Only when the message contains intentionally approved content and causes no enumeration or disclosure. For internal errors, `requestId` and support diagnostics are more appropriate.

### "Blocking All Error Information Makes the System Secure"

False. Hiding statuses/codes excessively hurts UX, increases retries, and blinds incident response. The goal is **tiering information and access rights**, not blinding the system.

## 24. Error and Stack Trace Security Review Checklist

### 24.1. Public Error Contract

- [ ] Every public endpoint has documented error status/code semantics.
- [ ] Unexpected exceptions never become raw client responses.
- [ ] Public responses contain no `stack`, `stacktrace`, `traceback`, or source frames.
- [ ] `exception.message`, `exception.toString`, `cause`, or `innerException` are not returned outside an allowlist.
- [ ] SQL text, table/constraint names, driver errors, or database endpoints are not returned.
- [ ] Filesystem paths, source file names, line numbers, or internal hostnames are not returned.
- [ ] Connection strings, passwords, API tokens, cookies, or `Authorization` headers are not returned.
- [ ] Raw request/response bodies and secrets held by dependency errors are not returned.
- [ ] Public error codes are defined in an application registry.
- [ ] Public messages are authored intentionally, not taken from raw dependency messages.
- [ ] Responses include a non-sensitive `requestId`/trace correlation when appropriate.
- [ ] Status codes distinguish validation, auth, conflict, rate limit, dependency, and unexpected errors.
- [ ] 500s are not converted into 200 successes outside protocol-defined behavior.
- [ ] Validation field paths are bounded/escaped and do not reflect arbitrary raw payloads.
- [ ] Privacy-safe 403/404 policies do not expose other tenants' resources.
- [ ] HTTP headers and trailers contain no raw exception messages.
- [ ] `Content-Type` and JSON/HTML serialization match the context.
- [ ] Error response cache policies do not cause cross-user/tenant leaks.

### 24.2. Exception Boundaries and Framework Configuration

- [ ] A central error boundary exists with a safe fallback for unknown exceptions.
- [ ] Known domain errors are mapped by type/code, not substring matching.
- [ ] Exceptions are not converted to semantically wrong 400/422 responses.
- [ ] Unexpected errors are logged internally per policy, never swallowed.
- [ ] Error handlers do not need DB/network calls to build generic responses.
- [ ] A fallback exists if error templates/loggers/translation services also fail.
- [ ] Development exception pages are disabled in public production.
- [ ] Staging/previews are evaluated by actual exposure, not merely environment name.
- [ ] Express async rejections and middleware parser errors reach the proper handler.
- [ ] FastAPI/Starlette debug settings and `RequestValidationError` are handled safely.
- [ ] Spring Boot `stacktrace`/`message`/`binding-errors` exposure options are set appropriately.
- [ ] Spring Security authentication/authorization handlers have been reviewed.
- [ ] ASP.NET Core `ExceptionHandler`/`ProblemDetails` do not expose `Exception.ToString()` publicly.
- [ ] Django `DEBUG` and custom error pages are controlled.
- [ ] Go and other runtimes have panic/fatal error policies that do not leak stacks.
- [ ] GraphQL `errors`/`extensions`, gRPC status details, WebSockets, and SSE are covered.
- [ ] Streaming/download failures after headers are sent have protocol-specific handling.
- [ ] Background job/queue statuses do not expose worker stacks.
- [ ] Proxies/CDNs/load balancers serve generic error responses when upstreams are unavailable.
- [ ] Health/metrics/debug/actuator endpoints have access controls.

### 24.3. Logging, Tracing, and Privacy

- [ ] Log events use server-controlled schemas and field names.
- [ ] Exception class/category/stack is logged only to appropriate internal channels, never public responses.
- [ ] `requestId`/`traceId` are recorded consistently across services where needed.
- [ ] Raw `Authorization`/`Cookie`/`Set-Cookie`/session tokens are never logged.
- [ ] Full request/response bodies are not logged without business/legal approval.
- [ ] SQL parameter values, sensitive URLs, and secrets are avoided or redacted.
- [ ] Redaction is tested with dummy canary secrets.
- [ ] Logs and error traces enforce RBAC, access auditing, encryption, and retention.
- [ ] `exception.message` or raw field keys are never used as metric labels.
- [ ] Log viewers render exception strings as text, never raw HTML.
- [ ] Error storms are mitigated with sampling/rate limits/bounded stack payloads.
- [ ] Third-party telemetry exporters enforce privacy/secret filtering.
- [ ] Internal trace links do not grant unauthenticated access to diagnostic consoles.
- [ ] Privileged support/debug access is separated from tenant admin rights.
- [ ] Incident exports and support attachments are sanitized and reviewed.

### 24.4. Injection Prevention and Business Consistency

- [ ] SQL/NoSQL queries are parameterized/typed rather than merely masking errors.
- [ ] ORM/stored procedure error paths do not leak raw queries or DB metadata.
- [ ] OS command stderr/args are never made public.
- [ ] Parser/template/LDAP/XPath errors do not return sensitive syntax source.
- [ ] HTML/DOM error UIs use autoescaping/`textContent` or a policy-compliant sanitizer.
- [ ] JSON bodies are serialized with the proper `Content-Type`, never rendered as raw HTML.
- [ ] All user-controlled error fields are size-bounded/escaped for their consumer.
- [ ] Resources are authorized before mutation and before loading/logging unauthorized data.
- [ ] Denied/invalid requests produce zero business side effects.
- [ ] Transaction rollback/outcomes are handled accurately.
- [ ] Retry policies, idempotency, and status reconciliation are defined.
- [ ] Multi-tenant cache/job/audit/error records enforce proper scoping and permissions.
- [ ] Public error messages cannot become privileged tool/AI instructions.
- [ ] Rate limits protect resource-intensive error paths.

### 24.5. Testing, Rollout, and Regression

- [ ] A fixture exists for an unexpected exception containing a source path and dummy secret.
- [ ] Unit tests verify the public mapper serializes only approved fields.
- [ ] Integration tests verify raw HTTP response bodies/headers contain no stacks.
- [ ] Malformed JSON/XML and validation failures are tested.
- [ ] Authn/authz and privacy-safe resource-not-found behavior are tested.
- [ ] Database constraints, dependency timeouts, and rejected promises are tested.
- [ ] Nested causes/inner exceptions/custom serializers are tested.
- [ ] Self-failing error handlers and minimal fallbacks are tested.
- [ ] Stream failures after headers, job statuses, and GraphQL/gRPC errors are tested.
- [ ] Proxy/gateway error pages when the app is unreachable are tested.
- [ ] Debug disabled is verified in production-like deployments.
- [ ] Canary secrets are verified absent from clients and out-of-policy logs.
- [ ] UI rendering is tested so messages cannot inject HTML/JS from input.
- [ ] Zero side effects are verified when requests are rejected.
- [ ] Alerting/monitoring tracks unexpected error rates and dependency failures.
- [ ] Regression tests run after upgrading frameworks, DB drivers, runtimes, or logging agents.
- [ ] Step 4 write/readback/status checks are not confused with Content QA Step 6 rounds.

## 25. Self-Assessment Questions

**Q1. Why should stack traces not be returned to production clients?**

**Answer:** Stack traces can expose source paths, function/class names, SQL details, dependency topology, and sometimes secrets or user data. Clients only need the public error contract and request ID, while diagnostic information belongs in authorized internal channels.

**Q2. Does not returning stack traces mean not logging exceptions?**

**Answer:** No. Systems still need diagnostic capability, but internal logging must apply data minimization, redaction, RBAC, encryption, sampling, and appropriate retention.

**Q3. Can `exception.message` be returned as long as `exception.stack` is omitted?**

**Answer:** Not by default. Messages from DBs/parsers/OS/dependencies can contain raw SQL, paths, credentials, input, or topology. Only return messages authored and allowlisted by the application.

**Q4. Where should public error codes come from?**

**Answer:** From a server-defined registry/typed application errors, not from exception class names or substrings of dependency errors.

**Q5. When the server hits an unexpected exception, what should a safe response contain?**

**Answer:** An appropriate error status (usually 500), a public code such as `internal_error`, a generic message, and an opaque `requestId`. No stack, raw cause, SQL, path, headers, or secrets.

**Q6. Should malformed JSON return 500?**

**Answer:** No. It can return `400`/`invalid_json` or follow schema mapping policy, without echoing the raw parser exception/body.

**Q7. How do 401 and 403 differ?**

**Answer:** 401 relates to missing or invalid authentication credentials; 403 means the request was understood but permission is denied. Privacy policy may choose 404 when avoiding disclosing unauthorized resources.

**Q8. Why is 404 sometimes preferable to 403 for cross-tenant resources?**

**Answer:** It can avoid confirming that a resource belonging to another tenant exists. Policy must be consistent; regardless of status returned, the backend must not read/write outside permissions.

**Q9. What is `requestId` for?**

**Answer:** It is an opaque reference enabling authorized staff to look up internal logs/traces—not a way to expose stacks or an authorization token.

**Q10. Should `tenantId`, hostname, or email be put inside public `requestId` values?**

**Answer:** No. Use server-generated or controlled opaque IDs. Sensitive metadata belongs in authorized internal telemetry.

**Q11. Does HTTP 500 prove the DB transaction rolled back?**

**Answer:** No. Errors can occur after commit or while sending the response. Transaction management, idempotency, and operation status checks are still required.

**Q12. Does error masking fix SQL injection?**

**Answer:** No. It only reduces information disclosure. You still need prepared statements/typed queries, structural validation, and least-privilege DB roles.

**Q13. Why can a validation error return a field name while a DB error should not return a constraint name?**

**Answer:** Field names are already part of the API input contract publishable per policy; DB constraints are implementation details that can reveal schemas or unauthorized data existence.

**Q14. Where can an exception leak in GraphQL?**

**Answer:** In `errors[].message`, `errors[].extensions`, `stacktrace`, error paths, custom resolver responses, or tracing extensions. Dedicated masking and permission checks are required.

**Q15. May gRPC error messages/trailers contain server stack traces?**

**Answer:** Not for public clients. Those are public protocol channels; use safe status codes/typed details and `requestId`, keeping stacks in internal diagnostics.

**Q16. If a response stream has already started, can a handler replace the body with Problem Details 500?**

**Answer:** Usually no. Headers/body may already be sent; abort the stream, emit a safe error event, or update job status per protocol without appending stacks or another JSON object mid-file.

**Q17. Why should job status not include `workerException.stack`?**

**Answer:** Job records may be read via public APIs or customer portals. Storing stacks there turns internal exceptions into second-order disclosure.

**Q18. Why is a log viewer using `innerHTML` for raw error messages dangerous?**

**Answer:** Exception messages can contain user-controlled text. If parsed as HTML, it can cause stored/reflected XSS. Use `textContent`/framework text encoding.

**Q19. Does structured logging completely eliminate log injection?**

**Answer:** No. Collectors and UIs can interpret text differently; raw fields can cause high-cardinality or HTML rendering issues. Bounded values, fixed keys, and safe log viewers remain essential.

**Q20. Is `Debug=True` acceptable in staging?**

**Answer:** Only when the environment is suitably protected; staging with public users or production-like secrets must not expose technical error pages. Production must have public debug disabled.

**Q21. Does `@RestControllerAdvice` catch every Spring authentication error?**

**Answer:** Not necessarily. Security filters can handle them before MVC controller advice; review `AuthenticationEntryPoint`/`AccessDeniedHandler` and write integration tests.

**Q22. Should messages from `HTTPException(detail)` in FastAPI be returned?**

**Answer:** Only when `detail` is intentionally permitted public content. Never place raw DB/dependency exceptions in `detail`.

**Q23. What should an Express exception handler do when `res.headersSent` is true?**

**Answer:** It cannot cleanly overwrite the response; typically delegate to appropriate error/connection handling without sending a stack or second JSON body.

**Q24. Why is redaction needed both at the source and in the telemetry pipeline?**

**Answer:** Once a secret is captured, copies/exporters/backups may retain it even if one collector masks it. Data minimization at the source combined with downstream redaction/ACLs is more reliable.

**Q25. What can a 409 error from a unique constraint reveal?**

**Answer:** It can confirm that an email, username, or resource in another tenant exists. Business/anti-enumeration policies must govern messaging and rate limits.

**Q26. Is asserting the response lacks the word "stack" sufficient?**

**Answer:** No. Check class/path/line numbers, raw SQL, canary secrets, nested causes, headers, HTML pages, GraphQL extensions, and job statuses.

**Q27. Why should raw exception messages not be used as metrics labels?**

**Answer:** They can contain PII/secrets and vary per input, causing high cardinality/cost and unstable metrics. Use fixed error categories/route templates.

**Q28. How should an unexpected exception after emitting an event be handled?**

**Answer:** Do not claim "the operation completely failed" if a side effect already occurred. Apply transactions/outboxes/idempotency/reconciliation per business logic, return a safe public status, and trace internally.

**Q29. Why does Error Handling belong to an Injection Prevention strategy?**

**Answer:** Errors from SQL/NoSQL/OS/LDAP/XPath/template/HTML and other interpreters can contain untrusted data alongside implementation details. Error masking reduces disclosure and unsafe reflection, though it must be paired with parameterization, output encoding, validation, and authorization.

**Q30. What is the overarching principle when a dependency unexpectedly throws an error?**

**Answer:** Never expose its message/stack/cause; choose a generic public response with `requestId`; log a controlled diagnostic event; ensure transaction/side-effect integrity; review protocol boundaries; and fix the root cause rather than treating masking as the whole defense.

## Conclusion

**Not exposing stack traces** is a response-design and information-access policy, not merely a **debug=false** flag. Stack frames, class names, source paths, SQL statements, parser fragments, and dependency errors help developers diagnose issues, but do not belong in the contract with public API callers. Applications need **stable public error codes**, accurate statuses, and **opaque `requestId` values**, while retaining technical details in internal observability governed by redaction, RBAC, retention, and auditing.

The durable solution is building a **central exception boundary**, classifying expected vs. unexpected errors, controlling every channel—REST, GraphQL, gRPC, WebSocket, streams, queues—disabling public developer pages at deployment, and testing failure paths end-to-end from proxies to databases. Errors originating from untrusted data must never be reflected into HTML, log commands, headers, or uncontrolled protocol metadata.

Finally, **error masking does not replace injection prevention**. SQL/NoSQL still need parameterization and typed grammars; OS/templates/XPath/LDAP need per-interpreter defenses; data before mutations needs validation and authorization; HTML/DOM needs output encoding; and workers, caches, exports, and support tools must still isolate tenants. An error flow is safe when **callers receive enough information to act, engineers receive enough information to troubleshoot under authorization, and neither side receives leaked stack traces or out-of-scope data**.
