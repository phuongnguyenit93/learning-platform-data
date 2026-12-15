# Error Response Tests: Testing Safe Error Responses Against Injection and Information Disclosure

## 1. What Is an Error Response Test?

**Error response testing** verifies everything an application **returns to callers when a request fails**: HTTP status, content type, body, headers, cookies, GraphQL `errors`, streaming events, public messages, error codes, correlation IDs, and which side effects did or did not occur.

A passing test does not merely prove the app returned `400`, `403`, or `500`. It must verify:

- Recipients **understand the outcome per the API contract**, without seeing stack traces, SQL queries, connection strings, tokens, internal paths, PII, or metadata of unauthorized resources.
- Responses reflect **the right error category** and transport contract, never turning validation or authorization failures into fake successes.
- Dangerous inputs never become **HTML, CSS, JavaScript, HTTP headers, or CSV/log syntax** in responses.
- The system never creates data, sends emails, deletes files, or invokes privileged services before reporting "invalid input".
- Error mappers cover **every path**: parsers, schema validation, authentication, authorization, databases, upstream timeouts, background jobs, reverse proxies, and other product transports.
- Observability keeps enough correlation to investigate while logs/traces themselves enforce redaction and access controls.

For example, suppose a query using untrusted data causes a database error. The response **must not** contain:

~~~json
{
  "error": {
    "message": "SQL error near ... SELECT secret FROM users",
    "stack": ["db.internal:5432", "/srv/app/src/db.py:71"],
    "connection": "postgres://internal-user:password@db.internal"
  }
}
~~~

This is a **hypothetical example of leaked details**, not the default response of a specific framework. Instead, a public contract can be:

~~~json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Unable to process the request.",
    "request_id": "req_f2a8b4e3"
  }
}
~~~

Investigative details live solely in **access-controlled logging/tracing systems stripped of unnecessary sensitive data**.

This **"Error response test"** lesson belongs to the **"Error handling"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax—SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-specific defenses. Error response testing verifies the **backend-to-caller output boundary**, alongside input checks and safe APIs at sinks.

### Learning Objectives

After this lesson, you can:

1. Design consistent **public error contracts** for HTTP/JSON and identify GraphQL/streaming differences.
2. Build a test matrix from **input, parser, validation, business, authorization, and infrastructure errors** to appropriate statuses/codes/messages.
3. Verify zero **SQL/NoSQL queries, stacks, tokens, file paths, internal hostnames, and other tenants' info** appear in bodies or headers.
4. Test **contextual output encoding** to prevent XSS, CRLF/header injection, log injection, and CSV formula injection on error paths.
5. Use error-code allowlists, correlation IDs from trusted sources, and role-scoped log redaction.
6. Distinguish request errors, field-level errors, partial data, null bubbling, retryable failures, and unknown outcomes.
7. Build unit, integration, contract, and property-based tests using **negative assertions** on both data and side effects.
8. Verify production configuration, gateways/reverse proxies, framework defaults, and error paths from dependent services.
9. Assess **account/resource enumeration** risks through messages, codes, statuses, and side channels.
10. Integrate error response tests into regression suites and CI per trust boundary.

## 2. Diagram of Error Paths in an API

~~~mermaid
flowchart TD
    A["Client / webhook / service"] --> B["Gateway / proxy / middleware"]
    B --> C["Transport parsing"]
    C --> D["Schema validation"]
    D --> E["Authentication + authorization"]
    E --> F["Business service / transaction"]
    F --> G["Database / OS / upstream / queue"]
    C -->|Bad request| H["Public error classifier"]
    D -->|Invalid DTO| H
    E -->|Denied| H
    F -->|Domain error| H
    G -->|Unexpected error| H
    H --> I["Approved code + fixed message"]
    I --> J["Output encoding / serializer"]
    J --> K["HTTP / GraphQL / stream response"]
    H -. "Safe correlation" .-> L["Private structured logs + tracing"]
    M["Raw exception / request body / secrets"] -. "Never return publicly" .-> K
~~~

Boundaries to test independently:

- **Ingress:** malformed or oversized bodies may be rejected **before the app handler runs**.
- **Framework middleware:** authentication, CSRF, CORS, rate limits, or routing can return errors outside domain mappers.
- **Domain layer:** validation and business rules emit typed errors.
- **Infrastructure:** DBs, caches, queues, filesystems, networks, and downstream services throw exceptions unforeseen by business code.
- **Egress:** proxies/CDNs can generate 502/503/504 or custom error HTML.
- **Observability:** errors masked in responses can still leak in telemetry/logs if data collection is misconfigured.

### 2.1. Not Every Error Passes Through One Catch

A `try/catch` inside a resolver does not catch errors returned by the HTTP parser before the handler. A controller response serializer does not control a proxy-generated 502. Tests must **follow real routes** and inspect the error policy at every layer.

### 2.2. "Not Leaking Errors" Does Not Mean Deleting Errors

If an API silently drops errors or returns 200 "success" after a failed operation, clients may retry wrongly, render missing data, or take dangerous follow-on actions. The goal is **reducing sensitive details while preserving business truth**.

## 3. Minimal Error Response Contract

An API may define:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Invalid request.",
    "request_id": "req_f2a8b4e3"
  }
}
~~~

In this illustrative contract:

| Field | Role | Security Requirement |
| --- | --- | --- |
| `code` | Machine/client error classification | Enum from a server-controlled registry |
| `message` | UI display/user-support text | Fixed wording or reviewed public-safe template |
| `request_id` | Support-to-log correlation | Server-generated, bounded, no PII |
| `details` | Optional non-sensitive field errors | Must allowlist path/name/code; no raw input |
| `retryable` | Optional retry policy | Server-decided and only when semantics allow |
| `retry_after` | Optional delay | Bounded, compliant with `Retry-After`/contract |

### 3.1. Do Not Treat One JSON Envelope as Mandatory Standard

Systems can use **RFC 9457 Problem Details** with `application/problem+json`, GraphQL `errors` per specification, or a custom error envelope. This lesson uses the JSON structure above for illustration. **Tests must match your real contract**, never forcing every HTTP error into one JSON shape if the protocol specifies otherwise.

### 3.2. Public Messages and Private Diagnostics Stay Separate

"Unable to process the request" suffices for clients to show a generic error while `request_id` helps support investigate. SQL exceptions, internal file paths, stacks/causes, and upstream response bodies must be stored/restricted **internally with redaction**, never passed via `details` or `extensions`.

### 3.3. Never Echo Input Values in Errors

Anti-pattern:

~~~json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "Cannot process value: <b>...</b>"
  }
}
~~~

Even if `message` is validly JSON-encoded, a frontend inserting it into `innerHTML` creates XSS. Instead of echoing raw values, return **fixed field identifiers** like `"field":"display_name"` and error code `"TOO_LONG"`; the frontend selects mapped text and renders it as plain text.

## 4. Error Categories Required in a Test Suite

| Error Category | Origin | What to Verify |
| --- | --- | --- |
| Malformed transport | Truncated JSON, bad headers | Parser rejects; business logic never runs |
| Input schema | Wrong type, unknown field, invalid enum | Stable code; raw body not echoed |
| Canonicalization | Encoding/path ambiguity | Does not bypass validation or leak |
| Authentication | Missing/expired token | Does not leak token/session internals |
| Authorization | Wrong role/tenant/resource | Does not disclose existence outside policy |
| Business state | Conflicts, invalid transitions | No unauthorized mutations |
| Query limits | Over quota/depth/batch size | Bounds CPU/IO; proper error code |
| Database | SQL/ORM/unique/timeout | Leaks no SQL, tables, hosts, or connections |
| OS/process | Missing executable/exit code | Leaks no `argv` secrets/paths |
| External API | 4xx/5xx/timeouts | Does not forward raw upstream body/headers |
| Cache/queue | Deserialization/dead-letter | Leaks no internal events |
| Template/render | Escaping/sanitizer failures | Never returns unintended code/HTML |
| File upload | Format/size/path/scan failures | Leaks no filesystem root |
| Downstream/gateway | 502/503/504 | Proxy-generated pages follow contract |
| Streaming/GraphQL | Partial data/late errors | Preserves protocol semantics and masks every payload |
| Unknown exception | Null pointer/programming bug | Generic public response, private correlation |

### 4.1. Each Error Category Needs Multi-Dimensional Checks

Do not assert `status===400` alone. Check **headers, content type, body schema, code/message allowlist, length, secret absence, database state, outbound calls, log safety**, and execution environment (dev/prod).

### 4.2. The Same Error May Need Different Public Classifications

Out-of-tenant resource IDs commonly return `404` or `403` per threat model; login/password-reset may need neutral messages to resist enumeration; GraphQL resolver errors may arrive inside HTTP 200 with partial `data`. Define policies before writing tests rather than assuming every difference is a bug.

## 5. HTTP Status Mapping: Test Against the Transport Contract

Common mapping:

| Situation | Illustrative HTTP Status | Note |
| --- | --- | --- |
| Malformed JSON | `400 Bad Request` | Parser may reject before handler |
| Schema/domain validation | `400` or `422` | Pick consistently across the API |
| Unauthenticated | `401 Unauthorized` | Follow HTTP auth semantics; check `WWW-Authenticate` where applicable |
| Insufficient permission | `403 Forbidden` | Or `404` to hide existence per policy |
| Resource not found | `404 Not Found` | May be combined with unauthorized resources |
| Version/state conflict | `409 Conflict` | Or another contract-defined code |
| Payload too large | `413 Content Too Large` | Reason phrase may vary |
| Rate limit | `429 Too Many Requests` | Include `Retry-After` if aligned with policy |
| Unsupported media type | `415 Unsupported Media Type` | Do not auto-parse unexpected formats |
| Unexpected server error | `500 Internal Server Error` | Generic public message |
| Downstream service failure | `502`/`503`/`504` | Depends on gateway and root cause |
| GraphQL field execution error | May be `200` with `errors` | Depends on GraphQL-over-HTTP contract |

**These are common conventions, not rigid formulas.** When using Problem Details, GraphQL, or gRPC, verify the exact contract of your implemented protocol and framework.

### 5.1. Do Not Turn Every Error Into 500

Wrong passwords, invalid input, or denied permissions should not default to 500. That skews monitoring, causes needless client retries, and obscures schema errors.

### 5.2. Do Not Turn Every Error Into 200

Where the transport contract separates malformed HTTP requests from operation results, forcing everything into 200 misleads clients. Conversely, in GraphQL, partial data + field errors over HTTP 200 is not inherently wrong.

### 5.3. Never Infer Business Success From HTTP Success Alone—or Rollback From 500

A mutation may commit to the database and then fail building the response. A generic 500 **does not prove rollback**. Test transactions/idempotency and accurate retry messaging.

## 6. Public Error Content Must Use an Allowlist

Never use raw `exception.message` as the public response:

~~~javascript
// ANTI-PATTERN: dependency dictates public content.
res.status(500).json({
  error: {
    code: "INTERNAL_ERROR",
    message: err.message,
    stack: err.stack
  }
});
~~~

A sound error mapper classifies only errors **deliberately marked public-safe** by the server. Any unrecognized exception receives a generic message and code.

~~~text
KnownPublicError(allowlisted code)
    -> fixed approved public message/status
    -> optional validated safe details

Unknown exception / library error
    -> generic INTERNAL_ERROR
    -> private redacted diagnostic + correlation ID
~~~

### 6.1. Never Trust Arbitrary `error.code`

Database drivers expose SQLSTATE in `error.code`; upstream APIs have their own codes; users/plugins can craft error objects. Never copy those codes into API codes without a **server-owned classifier**.

### 6.2. Never Drive Authorization Decisions From Error Strings

Wrong:

~~~javascript
if (error.message.includes("permission")) {
  return { code: "FORBIDDEN" };
}
~~~

Messages change across dependencies or can contain user data. Use typed domain exceptions/status flags from components with clear provenance.

### 6.3. Testing Unknown Errors Is Mandatory

A newly upgraded library throwing `TypeError` or `SyntaxError` can bypass branches meant for known errors. Unit/integration tests must intentionally throw unknown exceptions containing sensitive sentinels and assert public responses **contain zero details**.

## 7. Testing Information Disclosure With Sentinel Values

A helpful technique is creating **synthetic** strings resembling secrets without being real secrets:

~~~text
TEST_DB_HOST_INTERNAL_7c91
TEST_SQL_TABLE_PRIVATE_4ab2
TEST_TOKEN_SENTINEL_9f13
TEST_FILE_PATH_PRIVATE_52fe
TEST_TENANT_B_NAME_31d4
TEST_STACK_SENTINEL_808a
~~~

Embed them in fake database/upstream exceptions, then assert the **raw response** contains none of these sentinels. Never use real credentials or PII in test fixtures.

### 7.1. Do Not Scan `message` Alone

Sentinels can surface in:

- `error.details`, `debug`, `extensions`, `cause`, or raw exception serialization.
- Headers like `X-Debug-Trace` or `Server-Timing`.
- `Set-Cookie` attributes, redirect `Location`, or `WWW-Authenticate` error descriptions.
- GraphQL `errors[].extensions` and WebSocket close reasons.
- Framework/proxy HTML error pages, not only JSON bodies.
- Trailers or streaming chunks after the initial payload.
- Structured log/trace attributes forwarded to frontends via debug headers.

Inspect the **entire response body and headers** in tests, not just expected error JSON keys.

### 7.2. Negative Assertions Must Pair With Positive Assertions

Asserting only that `TEST_TOKEN_SENTINEL` is absent can pass even if the API returns an empty body or crashes before handling the request. Verify **correct content type, error code, schema, and correlation ID** simultaneously.

### 7.3. Sentinels Do Not Replace a Threat Model

A sentinel catches a class of leaks, yet does not prove data cannot leak under alternate encodings (Base64/URL-encoded), nested objects, or timing. Add structural validation: **allow only specified public keys/values**, alongside tests targeting each leak vector.

## 8. Response Schemas Should Allowlist Both Fields and Types

Public error JSON can be defined as:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Invalid request.",
    "request_id": "req_f2a8b4e3"
  }
}
~~~

Contract testing:

| Field | Type | Bound/Allowlist |
| --- | --- | --- |
| `error.code` | String | Finite enum |
| `error.message` | String | Mapped by code; never raw messages |
| `error.request_id` | String | Server-generated, bounded/pattern-matched |
| `error.details` | Array if present | Elements have allowlisted `field` and `reason` |
| Any other keys | Absent | Reject/fail test |

### 8.1. Response Schema Validation Is Defense in Depth

Alongside input DTOs, validate **output error DTOs** before serialization. That catches developers accidentally adding `exception` or `stacktrace` to responses. For high-throughput APIs, weigh runtime overhead while keeping **contract tests** against real outputs mandatory.

### 8.2. Never Return Raw Framework Validation Errors Containing Echoed Input

Some validation libraries attach `input`, `receivedValue`, or nested objects in error descriptors. Map them to **safe field identifiers and fixed reason codes** instead of serializing full validation issues. Test with bodies carrying sentinels or script-like text.

## 9. Testing Parser and Schema Errors Occurring Before Controllers

An API typically spans a middleware chain:

~~~text
Reverse proxy
  -> HTTP body reader
  -> JSON parser
  -> input/schema middleware
  -> controller
  -> business service
~~~

If errors are caught only in the controller, malformed JSON may trigger framework HTML debug pages or default exception shapes.

Cases to test:

1. Empty body when schema requires an object.
2. Truncated JSON or missing delimiters.
3. Duplicate JSON keys per contract.
4. Top-level JSON array/null/number instead of an object.
5. Unknown fields and nested unknown fields.
6. Wrong `Content-Type`, malformed encoding, invalid Unicode.
7. Oversized bodies, excessive nesting depth, excessive array elements.
8. Invalid enum/boolean/string/object types or numeric overflows.
9. Unsupported API/schema versions.
10. Unknown operation types/handler discriminators.

### 9.1. Failing Before Business Logic Is an Explicit Assertion

For every invalid case, assert zero calls to `createJob`, zero DB/outbox writes, zero shell executions, and zero outbound HTTP requests.

### 9.2. Never Leak Raw Bodies via Validator Messages

If a client submits a field holding `TEST_TOKEN_SENTINEL` and the validator raises "unexpected value: ...", the response must not echo the sentinel. Systems may permit specific guidance like "`format` must be `pdf` or `csv`" using server-controlled fields and codes.

## 10. Authentication Error Responses

Authentication failures include missing credentials, malformed tokens, expired tokens, invalid signatures, revoked sessions, or unavailable session stores. Never return raw JWT parser errors or token claims by default.

### 10.1. Test Which Public States Must Match vs. Differ

| State | Illustrative Public Behavior |
| --- | --- |
| No session | `401` + fixed `UNAUTHENTICATED` |
| Invalid signature | Often identical `401`/message to minimize info |
| Expired session | Same public code or refresh flow per contract |
| Revoked session | Do not leak revocation reason unnecessarily |
| Authentication backend down | Generic service/internal error per policy |
| Authenticated but missing role | `403` or `404` per resource policy |

### 10.2. Never Return Tokens in Errors or Headers

- Never echo `Authorization` headers, cookies, or full JWTs.
- Never place tokens in query parameters of error redirect pages.
- Never return raw `WWW-Authenticate` error descriptions holding internal details.
- Verify cookie security flags when auth middleware sets or clears sessions.

### 10.3. Never Log Raw Credentials for Debugging

A safe error response does not compensate for structured logs recording full tokens. Test both **public responses** and **private telemetry policies** using fake sentinels instead of real secrets.

## 11. Authorization, Tenant Isolation, and Resource Enumeration

Suppose tenant A calls an API with tenant B's report ID. The error response must not return:

~~~json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "Report exists and belongs to tenant B."
  }
}
~~~

That exposes the **existence and owner** of unauthorized data. Policy may unify `NOT_FOUND` for both nonexistent IDs and IDs the caller lacks permission to know exist.

### 11.1. Caller/Resource Matrix

| Caller | Resource | Expected Outcome |
| --- | --- | --- |
| Tenant A owner | A's record | Read/update per valid role |
| Tenant A viewer | A's record, editor-only action | Action not executed |
| Tenant A member | B's record | Leaks no name/metadata of B |
| Anonymous | Any record | Leaks no unauthorized state |
| Tenant A admin | A's record | Scoped to admin role; never global automatically |
| Tenant A admin | B's record | No cross-tenant access without global privileges |

### 11.2. Anti-Enumeration Requires Checking Multiple Signals

Even with identical messages, responses can still differ in `status`, `code`, `headers`, `body length`, `cache behavior`, error counts, or response time. Not every API needs byte-for-byte identical responses everywhere; align assertions with your privacy policy and client semantics.

### 11.3. Limits of Timing Tests

Measuring response times for noticeable gaps is only an **indicator**, not proof of constant-time execution. Network/cache/DB jitter is high; inspect query paths/branching, caching, and policies alongside statistical tests when required by the threat model.

### 11.4. Authorization Must Not Be "Masked" With 404 After Writing

If an API modifies tenant B's record and then returns 404, error response tests must fail because of the **unauthorized side effect**. Verify DB state before/after and audit/outbox records, not just public messages.

## 12. Testing XSS via Error Responses

Error messages are frequently rendered to users by frontends. Suppose a client sends:

~~~text
display_name = <img src=x onerror=...>
~~~

That payload is purely an XSS test marker **in an isolated environment**, requiring no executable exploit code. A vulnerability arises if the server echoes input into an HTML error page or the frontend renders API errors via `innerHTML`.

### 12.1. Safer Rendering

~~~javascript
const node = document.getElementById("error-message");

const code = apiError?.error?.code;
const displayText =
  code === "INVALID_REQUEST"
    ? "Invalid request."
    : "An error occurred. Please try again.";

node.textContent = displayText;
~~~

`textContent` never parses strings as HTML. In server-side HTML templates, use autoescaping for HTML text/attribute contexts. When rich error details exist, use a suitable sanitizer; never assume JSON encoding makes a string safe in an HTML sink.

### 12.2. Test Both Public and Internal Sources

DB/upstream errors can carry user-controlled text. Error mappers must never concatenate raw exceptions into `message` merely because the error came from a "trusted" library.

### 12.3. Header, HTML, and JavaScript Contexts Differ

In an HTML error template, messages in element bodies need HTML text encoding; inside attributes, attribute encoding; inside JavaScript source, JS and HTML raw-text boundary protections. Prefer **avoiding dynamic source** via JSON/data bindings.

## 13. CRLF and HTTP Response Header Injection

An API might return a client-supplied request ID:

~~~javascript
// ANTI-PATTERN: when header value comes from client unvalidated.
res.setHeader("X-Request-ID", req.headers["x-request-id"]);
~~~

If input contains CR (`\r`) or LF (`\n`), depending on framework/proxy behavior it can throw, be rejected, or cause **response splitting/header injection**. Never assume "the framework definitely blocks everything."

### 13.1. Design Approach

- Generate `request_id` at the server or trusted gateway as an opaque, size-bounded string.
- If accepting client correlation IDs, enforce strict type/length/charset checks and keep them separate from trusted internal trace IDs.
- Never place raw user values into `Location`, `Content-Disposition`, `Set-Cookie`, `WWW-Authenticate`, or custom headers.
- Never echo stack traces through headers.
- On redirects, construct URLs via allowlists and URL parsers; never insert raw `next` parameters.

### 13.2. Testing Control Characters

Use fake inputs containing `\r`, `\n`, Unicode controls, or oversized strings in accepted headers. Assert responses contain no unexpected headers/values; if the framework rejects early, assert the error response matches contract with **zero side effects**.

### 13.3. Libraries May Reject Unsafe Header Values Directly

Many modern runtimes throw or reject `setHeader` calls containing CR/LF. That is a useful defense; **still verify caller-controlled header provenance** and test the error mapper when `setHeader` itself throws, ensuring fallback responses leak no stacks.

## 14. `Content-Type`, Security Headers, and Error Cache Behavior

An error with a safe body yet flawed headers can still create vulnerabilities.

### 14.1. Match `Content-Type` to the Body

If the API promises JSON, JSON responses must carry the right media type—such as `application/json` or `application/problem+json`—on all in-contract error paths too. An error route unexpectedly serving an HTML debug page can leak stacks or trigger unexpected content sniffing.

### 14.2. Never Cache Sensitive Information Indiscriminately

Authentication/authorization errors can involve user/account context or internal details. Consider `Cache-Control: no-store` where appropriate for the threat model; public APIs caching 404s may follow different rules. Test proxies/CDNs so sensitive errors are never cached and shared across users or tenants.

### 14.3. CORS and Cookies on Error Paths

Error middleware can accidentally omit CORS/security headers or misconfigure cookies. Test both success and error responses for CORS policies, cookie flags, referrer policies, `nosniff`, and CSP where applied.

### 14.4. Framework/Proxy-Specific Headers

`Server`, `X-Powered-By`, or stack/debug headers can reveal technologies and versions. While not always as severe as secret leaks, review them under hardening policies and test that dev mode is never left enabled in production.

## 15. Log Injection: Publicly Masked Errors Can Still Corrupt Logs

Wrong:

~~~javascript
// ANTI-PATTERN: raw user input concatenated into log line.
logger.error("Failed input: " + req.body.username);
~~~

Input containing newlines, terminal control chars, or structured-field delimiters can corrupt log formatting, forge lines, or inflate cardinality. Protections:

- Structured logging via a compliant serializer.
- Field length/size bounds.
- Redact secrets, passwords, tokens, cookies, and PII.
- Log error classes/categories and trusted request IDs, never full request bodies.
- Never use arbitrary user input as metric labels.
- Enforce access control/retention on log/trace storage.

### 15.1. Structured Logging Still Needs Field Audits

Using a JSON serializer alone does not strip secrets. For instance, a logger auto-capturing `error.request.headers` can leak `Authorization` tokens into logs even when public output is masked. Audit instrumentation, APM span attributes, and exception causes.

### 15.2. Test Logs Without Real Secrets

Plant fake `TEST_TOKEN_SENTINEL` in requests/upstream errors, run tests, capture test logs, and assert the sentinel is absent from disallowed fields. Where operational policies require retaining certain private diagnostic strings, test redaction/ACLs/retention per policy rather than claiming every log must omit all exception messages.

### 15.3. Correlation IDs Bridge Public Errors and Private Diagnostics

The server generates an opaque ID, includes it in public errors and log metadata, and lets support find traces **through authorized channels**—never via a public endpoint exposing stack traces. IDs must never act as authorization tokens or embed PII.

## 16. FastAPI: Centralized Error Handler Pattern

Python example demonstrating a **FastAPI** service classifying public errors via an allowlist. Real applications still require authentication, DTO validation, transactions, database authorization, timeouts, and observability configured separately.

~~~python
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as HTTPError

app = FastAPI(debug=False)

PUBLIC_ERRORS = {
    "INVALID_REQUEST": (422, "Invalid request."),
    "NOT_FOUND": (404, "Resource not found."),
    "FORBIDDEN": (403, "Action is not permitted."),
    "CONFLICT": (409, "Data has changed. Please reload."),
}

class PublicDomainError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__("Controlled domain error")
        self.code = code


@app.middleware("http")
async def assign_request_id(request: Request, call_next):
    # Server generates correlation ID; never take raw client header.
    request.state.request_id = "req_" + uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


def public_error_response(
    request: Request, status: int, code: str, message: str
):
    request_id = getattr(
        request.state, "request_id", "req_unavailable"
    )

    response = JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(PublicDomainError)
async def domain_error_handler(request: Request, exc):
    entry = PUBLIC_ERRORS.get(exc.code)
    if entry is None:
        return public_error_response(
            request, 500, "INTERNAL_ERROR",
            "Unable to process the request."
        )
    status, message = entry
    return public_error_response(
        request, status, exc.code, message
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc):
    # Never serialize exc.errors() if it contains sensitive input/metadata.
    return public_error_response(
        request, 422, "INVALID_REQUEST",
        "Invalid request."
    )


@app.exception_handler(HTTPError)
async def framework_http_error_handler(request: Request, exc):
    # Router 404s also should not leak raw exc.detail.
    if exc.status_code == 404:
        return public_error_response(
            request, 404, "NOT_FOUND",
            "Resource not found."
        )
    if exc.status_code == 403:
        return public_error_response(
            request, 403, "FORBIDDEN",
            "Action is not permitted."
        )

    # Minimal example. 405/415/401/429 and protocol headers
    # require dedicated policies rather than collapsing to 500.
    return public_error_response(
        request, 500, "INTERNAL_ERROR",
        "Unable to process the request."
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc):
    # Internal logger/tracer records category + request ID
    # with redaction. Never put exc/stack into the body.
    return public_error_response(
        request, 500, "INTERNAL_ERROR",
        "Unable to process the request."
    )
~~~

### 16.1. What Does This Example Demonstrate?

- Known errors are selected from the server's `PUBLIC_ERRORS`.
- Unknown codes/exceptions receive generic messages and codes.
- Bodies contain strictly defined keys.
- Request IDs are server-generated without copying the caller's `X-Request-ID`.
- Arbitrary `exc.errors()`/`exc.detail` or `str(exc)` are never returned.
- `JSONResponse`'s `Content-Type` matches the JSON response contract.

### 16.2. Limitations That Must Be Tested in Real Systems

This snippet **is not a production-ready error framework**. Real APIs must add dedicated handling for `401` with `WWW-Authenticate` per auth contract, `405` with `Allow`, `415`, `429` with `Retry-After`, reverse-proxy `413`s, and middleware exceptions outside handler scope. Do not collapse those into 500 as in this minimal fallback.

Middleware can also raise exceptions **before `request.state.request_id` is assigned**, such as at the gateway layer; establish correlation at the proper ingress point. For async/streaming responses, exceptions after headers are sent cannot be handled as a standard JSON body.

### 16.3. Production Debug Mode Must Be Verified Separately

`debug=False` is helpful yet **never sole proof**. Plugins, middleware, proxies, or upstreams can still serve HTML stack pages. Test against real HTTP endpoints under production config.

## 17. FastAPI/`pytest`: Integration Tests at the HTTP Boundary

Assume `app` from Section 16 is imported in tests. The endpoints below are **strictly for test environments**; never deploy endpoints intentionally throwing exceptions publicly.

~~~python
from fastapi import FastAPI
from fastapi.testclient import TestClient

def build_test_app():
    # Uses the app defined in Section 16 inside test environment;
    # these routes are added solely for tests, never deployed to prod.
    @app.get("/__test__/unknown-error")
    def unknown_error():
        raise RuntimeError(
            "TEST_DB_HOST_INTERNAL_7c91 "
            "TEST_SQL_TABLE_PRIVATE_4ab2 "
            "TEST_TOKEN_SENTINEL_9f13"
        )

    @app.get("/__test__/domain-error")
    def domain_error():
        raise PublicDomainError("NOT_FOUND")

    @app.get("/__test__/unknown-public-code")
    def unknown_public_code():
        raise PublicDomainError("SHOW_INTERNAL_STACK")

    return app


test_app = build_test_app()
client = TestClient(test_app, raise_server_exceptions=False)


def assert_safe_envelope(response, expected_status, expected_code):
    assert response.status_code == expected_status
    assert response.headers["content-type"].startswith(
        "application/json"
    )

    data = response.json()
    assert set(data) == {"error"}
    assert set(data["error"]) == {
        "code", "message", "request_id"
    }

    error = data["error"]
    assert error["code"] == expected_code
    assert error["request_id"].startswith("req_")
    assert response.headers["x-request-id"] == error["request_id"]


def test_unknown_error_is_generic():
    response = client.get("/__test__/unknown-error")

    assert_safe_envelope(response, 500, "INTERNAL_ERROR")
    assert response.json()["error"]["message"] == (
        "Unable to process the request."
    )

    raw_output = (
        response.content.decode("utf-8") +
        str(response.headers)
    )
    for secret in (
        "TEST_DB_HOST_INTERNAL_7c91",
        "TEST_SQL_TABLE_PRIVATE_4ab2",
        "TEST_TOKEN_SENTINEL_9f13",
    ):
        assert secret not in raw_output


def test_known_domain_error_is_fixed():
    response = client.get("/__test__/domain-error")
    assert_safe_envelope(response, 404, "NOT_FOUND")
    assert response.json()["error"]["message"] == (
        "Resource not found."
    )


def test_unknown_domain_code_is_generic():
    response = client.get("/__test__/unknown-public-code")
    assert_safe_envelope(response, 500, "INTERNAL_ERROR")
    assert "SHOW_INTERNAL_STACK" not in response.text
~~~

### 17.1. Why `raise_server_exceptions=False`?

Some test clients **re-raise server exceptions** into the test runner by default. That helps when debugging code, yet to test **real HTTP 500 responses**, configure the test client not to re-raise per your version's API. Tests should verify **headers and bodies** rather than testing the error handler purely as a standalone function.

### 17.2. Never Treat `/__test__` Endpoints as Production Features

Routes intentionally throwing errors or exposing diagnostics belong strictly in test applications/fixtures. Never support `X-Debug:true` to enable routes or stack traces on public APIs.

### 17.3. Additional Assertions to Include

- Length caps on `message`/`request_id`.
- No unexpected `Set-Cookie` on 500s.
- Policy-compliant `Cache-Control` headers.
- Bodies contain no `stack`, `traceback`, `sql`, `exception`, or nested raw objects.
- Zero outbound calls, DB writes, or queue events when errors happen during validation/authorization.
- Auth statuses and protocol headers verified against real framework versions and middleware.

## 18. Unit Testing Pure Error Mappers

To avoid framework coupling, isolate **code/message/status** selection into a pure side-effect-free function.

~~~typescript
type ErrorCode =
  | "INVALID_REQUEST"
  | "FORBIDDEN"
  | "NOT_FOUND"
  | "INTERNAL_ERROR";

const PUBLIC_ERRORS = Object.freeze({
  INVALID_REQUEST: {
    status: 422,
    message: "Invalid request.",
  },
  FORBIDDEN: {
    status: 403,
    message: "Action is not permitted.",
  },
  NOT_FOUND: {
    status: 404,
    message: "Resource not found.",
  },
  INTERNAL_ERROR: {
    status: 500,
    message: "Unable to process the request.",
  },
});

class PublicDomainError extends Error {
  constructor(readonly code: ErrorCode) {
    super("Controlled domain error");
  }
}

function classifyError(error: unknown) {
  const code =
    error instanceof PublicDomainError &&
    Object.hasOwn(PUBLIC_ERRORS, error.code)
      ? error.code
      : "INTERNAL_ERROR";

  return {
    code,
    ...PUBLIC_ERRORS[code],
  };
}

function publicErrorDto(error: unknown, requestId: string) {
  const mapped = classifyError(error);
  return {
    status: mapped.status,
    body: {
      error: {
        code: mapped.code,
        message: mapped.message,
        request_id: requestId,
      },
    },
  };
}
~~~

The critical rule is **never spreading raw errors** and never copying `error.message`, `error.stack`, or `error.cause` into the DTO.

### 18.1. Server-Free Node.js Testing

~~~typescript
import assert from "node:assert/strict";
import test from "node:test";

test("unknown exception has generic error", () => {
  const secret = new Error(
    "TEST_TOKEN_SENTINEL_9f13"
  );

  const result = publicErrorDto(secret, "req_test123");
  assert.equal(result.status, 500);
  assert.equal(result.body.error.code, "INTERNAL_ERROR");
  assert.equal(
    JSON.stringify(result).includes("TEST_TOKEN_SENTINEL"),
    false
  );
});

test("known domain error has fixed message", () => {
  const result = publicErrorDto(
    new PublicDomainError("NOT_FOUND"),
    "req_test123"
  );
  assert.equal(result.status, 404);
  assert.equal(
    result.body.error.message,
    "Resource not found."
  );
});
~~~

This is a TypeScript example requiring a TypeScript-capable toolchain to transpile/run; **it is not plain JavaScript runnable directly on every Node.js version**.

### 18.2. Checking Literal Code Usage

TypeScript enums/unions can constrain codes statically, yet **runtime inputs still need validation**. Never write `new PublicDomainError(req.body.code as ErrorCode)` and treat a type assertion as a trusted provenance check.

## 19. SQL Injection: Testing Failure Responses Expose No Queries or Connections

An API may query a database with a parameterized driver, yet still leak queries on DB failures if it returns raw exceptions:

~~~python
# ANTI-PATTERN: stack/SQL exposed in public response.
try:
    row = repository.load_report(report_id)
except Exception as exc:
    return {"error": str(exc)}
~~~

A useful test sets up a **fake repository** throwing an exception containing:

~~~text
TEST_SQL_TABLE_PRIVATE_4ab2
TEST_DB_HOST_INTERNAL_7c91
TEST_CONNECTION_SECRET_4c82
~~~

Expectations:

1. Public code/message come from an allowlist, with zero raw exceptions.
2. No schema/table/column/index names or connection strings returned.
3. No raw SQL parameters carrying PII returned.
4. Logs record typed categories and request IDs, never arbitrary secrets.
5. Actual queries still use **parameter binding**.
6. If validation rejects the request pre-execution, the fake repository **is never called**.

### 19.1. Error Masking Does Not Prove SQL Injection Is Fixed

An injectable query returning only a generic message remains a vulnerability. Independently test **SQL statement/parameter separation**, row scoping, DB grants/RLS, and before/after data states. Error response tests verify **non-disclosure of details**, not sufficient proof of query safety.

### 19.2. Unique Constraint Errors

Raw database exceptions can expose unique index names or conflicting values. An API can map a **known** constraint to domain error `CONFLICT` with a fixed message. Never rely on raw `SQLSTATE`/`detail` to expose cross-tenant existence.

### 19.3. DB Timeouts After Writes: Unknown Outcomes

A connection timeout can occur **after the database commits** yet before the app receives the ACK. Generic 500s do not prove transaction rollback. For sensitive mutations, require idempotency keys, authorized status lookups, and reconciliation. Test that duplicate retries do not cause extra out-of-contract writes.

## 20. NoSQL, LDAP, and XPath: Testing Responses When Query Parsers Fail

Unchecked objects or strings can enter query grammars in other sinks:

| Sink | Scenario | Response-Test Expectation |
| --- | --- | --- |
| MongoDB-like query | Scalar field receives operator object | Schema rejects; leaks no BSON/DB query exception |
| LDAP filter | Username holds filter characters | Value escaping or strict IDs; generic failure hides DN/server |
| XPath | Literal holds quotes/token syntax | Variable binding/literal serialization; hides internal XPath |
| Search/query DSL | Query parse fails | Stable invalid-query code; dumps no AST/parser stack |
| Dynamic SQL identifier | Unknown sort field | Enum rejects; returns no raw SQL |

### 20.1. Do Not Rely on "Payloads Only Make the DB Error"

Operator injection can **alter query results without throwing an exception**. Tests must assert the right records are selected, zero out-of-tenant rows are returned, and public responses are checked whenever errors occur. Vulnerabilities that do not throw errors are still vulnerabilities.

### 20.2. Parser Messages Can Leak Schemas

A message like "Unknown property: `secretRole`, did you mean `secretRoleId`?" aids schema enumeration. On schema-restricted endpoints, use reviewed public error messages/codes. Developer diagnostics belong in private logs or access-controlled sandboxes.

## 21. OS Commands: Testing Exit Statuses, stderr, and Path Leakage

An export job might run a CLI tool via `subprocess.run` with `shell=False`. Even with proper argument binding, when the executable fails, process errors can contain **absolute paths, internal flags, stderr, hostnames, and input filenames**.

Anti-pattern:

~~~python
# ANTI-PATTERN: raw stderr can leak over HTTP.
try:
    subprocess.run(
        ["/usr/local/bin/report-tool", "--input", file_path],
        check=True,
        capture_output=True,
        text=True,
    )
except subprocess.CalledProcessError as exc:
    return {"error": exc.stderr}
~~~

### 21.1. Test Expectations

- Invalid formats/operations are rejected **before spawning processes**.
- Known tool failures become public `EXPORT_FAILED` or generic errors per policy.
- Never return raw `stderr`, `stdout`, process environment, paths, or full `argv`.
- Never invoke a shell to "make escaping easier".
- Use fixed executables/`argv`, plus `--` where supported by the tool.
- Enforce timeouts, output size limits, process identity/permissions, and cleanup.
- On process failure, never publish half-written temporary files/artifacts.

### 21.2. Exit Codes Are Not Public Codes

Exit codes like `127`, `1`, or POSIX signals have diagnostic value, not API enum semantics clients should interpret. Map them via trusted tool policies rather than sending `stderr` for clients to guess causes.

### 21.3. Child-Process Failures Also Have Side Effects

A tool may have written files or emitted events before exiting nonzero. Test status/cleanup and idempotency, not solely masked bodies.

## 22. Template Injection, HTML/XSS, and CSS Injection on Error Paths

Error responses are sometimes HTML pages displaying stacks, field error lists, or support links. That is an output sink capable of rendering into the DOM.

### 22.1. Template Source Must Be Trusted

Never turn user-controlled `error.message` or `templateName` into template source. Pass error codes and fixed variables into **templates deployed with the application**, applying contextual output encoding/sanitization for HTML.

### 22.2. Server-Rendered Error Pages

An error page containing:

~~~html
<p class="error-message">{{ message }}</p>
~~~

relies on the template engine escaping `message` for HTML text context. `{{...}}` is illustrative syntax; engines/configs may allow raw output or disable autoescaping. Test with marker payloads holding `<`, `"`, `&` and inspect the DOM tree rather than raw bytes alone.

### 22.3. CSS Properties/Values and URL-Bearing Errors

Never use raw `error.code` as arbitrary CSS classes or style properties. To color messages by code, map enums to **fixed classes**. Support URLs in errors must come from trusted routes/allowlists; never accept raw `help_url` from upstreams.

### 22.4. Easily Overlooked Error Paths

Even when normal UI views use framework text bindings, exception components or developer error overlays might use `innerHTML`. Test actual error screens and production builds; never rely on API JSON quote-escaping alone.

## 23. URL/SSRF Error Messages: Never Expose Backend Topology

A backend fetching image or webhook URLs may throw:

~~~text
DNS lookup failed for metadata.internal
Connection refused at 10.x.x.x:...
Redirect to http://internal-service/...
~~~

These are **simulated examples**, not instructions to probe networks. Public responses must not reveal internal network layouts. Input URLs still require validation of **scheme, origin/host, credentials, redirect targets, resolved IP ranges, and egress** per threat model for server-side fetches.

### 23.1. Invalid URLs

A public response can return `INVALID_URL` or `DISALLOWED_TARGET` if the application intentionally informs clients. Avoid echoing the raw URL: it may contain `userinfo`/tokens/query secrets or control characters.

### 23.2. Upstream Timeouts

Map to service availability errors per contract; never copy full exceptions or response headers—especially `Authorization`, `Set-Cookie`, and internal trace metadata. Test deadlines/cancellations so requests do not keep running silently after clients receive errors.

### 23.3. SSRF Cannot Be Hidden by Error Masking

If a backend actually reaches out-of-policy internal hosts while returning a generic error, SSRF still exists. Tests must inspect **request destinations/egress logs or fake transports** to prove disallowed targets were never contacted.

## 24. GraphQL Error Responses: Body Shape Differs From REST

GraphQL can return:

~~~json
{
  "data": {
    "viewer": {"displayName": "Mai"},
    "report": null
  },
  "errors": [
    {
      "message": "Unable to process the report field.",
      "path": ["report"],
      "extensions": {
        "code": "INTERNAL_ERROR",
        "requestId": "req_f2a8b4e3"
      }
    }
  ]
}
~~~

GraphQL `errors[]` include `message`, optional `locations` and `path`, and implementations may add `extensions`. `extensions.code` is an application convention, **not a single enum mandated by the GraphQL specification**.

### 24.1. Test Both Request Errors and Field Errors

- Pre-resolver syntax/validation errors can embed field suggestions/names inside messages.
- Resolver errors can return partial `data` alongside `errors`.
- Non-null field failures can bubble nulls up to parents or top-level `data=null`.
- Gateways/subgraphs can attach service/trace metadata into `extensions`.
- WebSocket/SSE/incremental delivery carries errors **in individual payloads**, not only the initial response.

### 24.2. Never Strip `errors` to "Avoid Leaks"

When GraphQL returns `data.report=null` due to an error, deleting `errors` strips failure signals from clients. Instead, **mask error contents**, preserve necessary semantics, apply policies to `path`/`locations`, and never fabricate fake data in place of null.

### 24.3. Do Not Test GraphQL by HTTP Status Alone

HTTP 200 can still carry field execution errors. Malformed requests may return 4xx depending on media type and the GraphQL-over-HTTP contract. Test body structures and error semantics accurately for your framework/protocol.

### 24.4. Client-Controlled Aliases and Paths

`errors[].path` can contain client-chosen aliases. Cap sizes and never use raw paths as metric labels. When keeping `path` for partial-data UIs, keep it bounded and verify it reveals no subgraph internals.

## 25. gRPC, WebSocket, SSE, and Incremental Errors

Not every application returns one fixed JSON body.

| Transport | Error Paths to Test |
| --- | --- |
| gRPC | Status codes, messages, metadata/trailers; no raw internal errors forwarded |
| WebSocket | Error frames, close codes/reasons, handshake failures |
| SSE | Event data, comment fields, terminal errors, reconnect behavior |
| GraphQL subscriptions | Every error payload, operation close semantics |
| Chunked HTTP | Headers before errors, chunks/trailers after errors |
| Background jobs | Job status API, DLQ/notifications, audits/errors |

### 25.1. Once Headers Are Sent

A streaming handler cannot go back and replace HTTP 200 with 500 after streaming starts. Test **protocol-specific error events/termination**, rather than forcing every error into a brand-new JSON response.

### 25.2. Close Reasons Are Also Public Data

Never send stack traces, raw upstream messages, source paths, or private tenant IDs in WebSocket close reasons or SSE comments. Fixed error codes and trusted correlation IDs can be used instead.

### 25.3. Client Behavior Is Part of the Contract

If SSE auto-reconnects after a permanent validation error, clients can loop requests endlessly. Define terminal vs. retryable semantics and test against storms on invalid tokens/schemas.

## 26. Retries, Idempotency, and Uncertain State

An `INTERNAL_ERROR` can happen:

1. Before a transaction: zero side effects.
2. Inside a transaction: full rollback.
3. After DB commit, before sending the response.
4. After sending an email/webhook, before recording completion.
5. When a queue publish ACK times out even though the message was accepted.

**A public 500 never proves the operation did not run.** For mutations, error responses and retry contracts must tie into idempotency and state reconciliation.

### 26.1. Illustrative Retry Matrix

| Public Error | Retryable? | Notes |
| --- | --- | --- |
| `INVALID_REQUEST` | No, unless input changes | Client must fix data |
| `UNAUTHENTICATED` | After auth/refresh flow | Do not retry infinitely |
| `FORBIDDEN` | Usually no | Permissions do not self-grant |
| `CONFLICT` | After reload/merge per policy | Preserve optimistic version |
| `RATE_LIMITED` | After backoff | Bounded `Retry-After` |
| `SERVICE_UNAVAILABLE` | With backoff | Only for safe/idempotent operations |
| `INTERNAL_ERROR` | Not automatically by default | May have committed |
| `UNKNOWN_OUTCOME` | Lookup/reconcile | Use only if supported by API contract |

### 26.2. Errors May Need to Indicate "Unknown Outcome"

If permitted by contract, return an operation/job ID so authorized clients can query status. Never promise rollback or safe retry when state is unknown. Idempotency keys must scope to actor/tenant/operation and never act as authorization credentials.

### 26.3. Negative Tests Must Verify Side Effects

For invalid input, **zero privileged side effects** is expected. For post-commit failures, expectations may be **"exactly one record exists and retries create no duplicates"**, rather than always asserting zero rows.

## 27. Property-Based and Fuzz Testing for Error Responses

Beyond fixed example lists, generate diverse randomized inputs inside **isolated test environments**, focusing on invariants rather than single payloads.

### 27.1. Python Hypothesis: Basic Property

The example below tests an application-defined **pure error sanitizer**:

~~~python
from hypothesis import given, strategies as st

ALLOWED_CODES = {
    "INVALID_REQUEST",
    "NOT_FOUND",
    "FORBIDDEN",
    "INTERNAL_ERROR",
}

def sanitize_error(error, request_id):
    # Illustrative pure mapping; never serializes raw exception.
    return {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Unable to process the request.",
            "request_id": request_id,
        }
    }

@given(st.text(max_size=1000))
def test_exception_message_cannot_reach_public_response(text):
    secret = "TEST_TOKEN_SENTINEL_9f13"
    err = RuntimeError(text + secret)

    result = sanitize_error(err, "req_test123")
    assert set(result) == {"error"}
    assert set(result["error"]) == {
        "code", "message", "request_id"
    }
    assert result["error"]["code"] in ALLOWED_CODES
    assert secret not in str(result)
    assert text + secret not in str(result)
~~~

This intentionally keeps the mapper **minimal**; property tests verify invariants as input varies, yet integration tests remain essential for frameworks, headers, serialization, middleware, logs, and nested errors.

### 27.2. Input Classes to Fuzz

- Quotes, backslashes, Unicode, NUL, CR/LF, terminal controls.
- Mistyped arrays/objects, empty/null/missing values, duplicate keys.
- Deeply nested objects, long strings, large numbers, negative/boundary values.
- URL/JSON/HTML/CSS escape combinations and double-decoding cases.
- Fake SQL errors, file paths, token-like sentinels.
- Unknown exception classes/codes or nested `cause` chains.
- GraphQL aliases/path indexes and multi-error payloads.

### 27.3. Never Fuzz Production Endpoints Indiscriminately

Fuzzing can exhaust resources, write data, or disrupt services. Run against **authorized test systems** with fake data, rate/resource caps, and controlled dependencies. You never need to attack live services to write regression tests.

## 28. Test Matrix: One Request, Multiple Assertions

A standardized specification table:

| Scenario | Status/Code | Data Leak | Side Effects | Protocol |
| --- | --- | --- | --- | --- |
| Malformed JSON | Invalid request | No raw parser stack | None | JSON response per contract |
| Unknown enum | Invalid request | No raw enum echo if sensitive | None | Stable error |
| Object instead of scalar | Invalid request | No object dump | None | Stable error |
| Wrong tenant ID | Not found/forbidden | No tenant owner leaked | None | Cache policy |
| No auth token | Unauthenticated | No header/token echo | None | Auth header semantics |
| DB exception | Internal | No SQL/host/stack | Phase-dependent; verify | Generic JSON |
| SQL syntax bug | Internal | No raw SQL | Phase-dependent | Private alert |
| LDAP filter parse fail | Invalid/internal | No DN/filter | No privilege escalation | JSON |
| Shell exits nonzero | Export failure | No stderr/path/argv | Cleanup | JSON/job |
| Template compile fails | Internal | No template source | None | HTML/JSON context |
| XSS-like invalid field | Invalid input | No HTML markup rendered | None | Text/HTML encoding |
| CRLF in request header | Invalid or sanitized | No injected headers | None | Header contract |
| Invalid file upload | Invalid format | No filesystem root | Quarantine cleanup | HTTP |
| Upstream timeout | Availability | No topology/URL secrets | Unknown; reconcile | HTTP/job |
| GraphQL field error | Error code | No extensions/stack | Per field | Partial data |
| WebSocket/SSE failure | Protocol-specific | No close-reason secrets | Cleanup | Streaming |
| Rate limit | `429`/known code | No quota internals outside policy | No business effect | `Retry-After` |
| Unexpected exception | Internal | No raw cause | Phase-dependent | Generic output |
| Post-commit timeout | Unknown outcome | No raw DB state | Single side effect | Idempotency |
| Unknown job type | Contract error | No handler registry | None | DLQ/quarantine |

**Every row requires synthetic fixtures and real behavior checks**, not just a list of expected status codes.

### 28.1. Do Not Reduce Every Test to One Regular Expression

Searching bodies for `password` or `stack` suffers false positives and false negatives. Prefer **response schema allowlists**, exact public messages/codes, and sentinels simulating diverse secret types. Use regex checks as a supplemental layer.

### 28.2. "Safe Body With Wrong Error Classification" Still Fails

If a client sends invalid input and the server returns `INTERNAL_ERROR`, classification is broken even if nothing leaked—skewing monitoring, retries, and UX. Positive contract assertions are mandatory.

## 29. Contract Tests Across Services and Gateways

Many architectures span API gateway → backend → worker → upstream service. An upstream upgrade might alter JSON error shapes or add `debug`/`details`. If the gateway copies upstream responses verbatim, the public contract breaks.

### 29.1. Consumer Contracts Instead of Raw Pass-Through

~~~text
Upstream error:
    {code, raw_message, stack, internals}

Trusted adapter:
    classify by service contract + internal category

Gateway public error:
    {approved_code, fixed_message, request_id}
~~~

### 29.2. Verify Each Boundary

1. Fake upstream error carrying nested secret sentinel.
2. Backend mapper emits allowlisted public code/message.
3. Gateway never merges raw extensions or headers back in.
4. CDN/proxy never serves HTML error pages with stacks.
5. Streaming paths never bypass sanitizers.
6. Traces/correlation suffice to locate internal causes.
7. Tests run under production-like config and deployed middleware order.

### 29.3. Framework Upgrades Can Alter Behavior

After upgrading FastAPI/Starlette, Express, Spring, Apollo Server, serializers, proxies, or logging SDKs, re-verify error serialization, debug defaults, validation issue formats, status/header semantics, and auto-added fields. Never assume old snapshots still guarantee security post-upgrade.

### 29.4. Controlled Chaos Tests

Simulate DB timeouts, cache failures, unavailable queues, or malformed upstream JSON to test unknown errors. Run in resource-capped test/staging environments, measuring observability and state recovery without impacting production.

## 30. Testing Business Side Effects: Errors Do Not Imply Rollback

For many error classes, the critical failure is not in the response body—it is **which state changes already happened**. A test returning `INVALID_REQUEST` while still creating a database record is a **failed** test.

### 30.1. Wiring Fake Dependencies to Measure Side Effects

Standalone Python example:

~~~python
from dataclasses import dataclass

@dataclass
class FakeDeps:
    created_jobs: int = 0
    sent_emails: int = 0
    published_events: int = 0

    def create_job(self):
        self.created_jobs += 1
        return "job_test"

    def send_email(self):
        self.sent_emails += 1

    def publish_event(self):
        self.published_events += 1


def process_request(raw_input, deps):
    # Demo: accepts only valid operation enum.
    if not isinstance(raw_input, dict):
        return 422, "INVALID_REQUEST"

    if set(raw_input) != {"format"}:
        return 422, "INVALID_REQUEST"

    if raw_input["format"] not in ("pdf", "csv"):
        return 422, "INVALID_REQUEST"

    deps.create_job()
    deps.publish_event()
    return 202, "ACCEPTED"


def test_invalid_operation_has_no_side_effects():
    deps = FakeDeps()

    status, code = process_request(
        {"format": "raw_script"},
        deps
    )

    assert (status, code) == (422, "INVALID_REQUEST")
    assert deps.created_jobs == 0
    assert deps.sent_emails == 0
    assert deps.published_events == 0
~~~

**Limitation:** this is a simplified fake-domain test omitting authentication, authorization, DB transactions, and external side effects. It demonstrates **how to assert zero actions on invalid input**.

### 30.2. Verify Real State in Integration Tests

For a report-export creation endpoint:

- Snapshot row counts before/after in `export_jobs`.
- Inspect transactional outbox events.
- Inspect published file storage artifacts.
- Inspect mock email/webhook invocations.
- Verify actor/tenant/resource IDs on newly created rows.
- Verify retries with the same idempotency key create no duplicate jobs.
- Verify cleanup of temporary files after scan/parser errors.

### 30.3. External Side Effects Do Not Roll Back Automatically

An already-sent email or webhook cannot be "unsent" by a DB rollback. Design outbox/transaction boundaries and idempotency, and test that error responses reflect business state only to the degree **actually known**.

## 31. Version Compatibility of Statuses, Messages, and Error Schemas

Error codes are part of the **API contract**, not merely log metadata. If the frontend expects `AUTH_REQUIRED` and the backend abruptly switches to `UNAUTHORIZED` without migration, client navigation breaks.

### 31.1. Build an Application-Controlled Code Table

~~~text
INVALID_REQUEST
UNAUTHENTICATED
FORBIDDEN
NOT_FOUND
CONFLICT
RATE_LIMITED
SERVICE_UNAVAILABLE
INTERNAL_ERROR
~~~

This is an illustrative enum for a REST API, not a universal standard list. A payment or GraphQL API may define additional codes.

### 31.2. Changing Messages Can Break Poorly Designed Clients

Clients should branch on **stable codes**, never parse message strings or depend on exact phrasing. When `vi`/`en` localization changes, statuses/codes keep their semantics. Test fallback languages and verify raw locale headers are never echoed.

### 31.3. Compatibility Tests for New Fields

Adding `retryable` to error objects may be safe if clients ignore unknown safe fields; security tests must still ensure only reviewed fields appear, never raw serializer spreads leaking `debug`. Contract tests can version the allowed-key list.

### 31.4. Testing Upstream vs. Public API Drift

If an upstream changes `error.description` from a string to an object, the gateway must never blindly serialize that object. Swap upstream response fixtures in tests and assert the public envelope stays intact.

## 32. Snapshot Testing: Benefits and Limitations

A JSON error response snapshot helps catch unintended regressions:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Invalid request.",
    "request_id": "<dynamic>"
  }
}
~~~

Yet snapshots can contain dynamic fields or get bulk-updated without security review.

### 32.1. Pair Snapshots With Invariants

- Stable snapshots for `code`, `message`, and field names.
- Pattern/length assertions for correlation IDs.
- Negative assertions with sentinels and forbidden keys.
- Transport assertions for status, content type, and headers.
- Side-effect assertions on DB/outbox/external adapters.
- Auth/tenant isolation tests.
- Tests through production-like middleware/proxies.

### 32.2. Never Blindly Accept Updated Snapshots

When a framework upgrade adds `exception` or `stacktrace` to responses, blindly running "update snapshots" legitimizes a leak. Every diff review must ask: **did the permitted public fields change?**

### 32.3. Mutation Testing for Error Mappers

You can intentionally introduce test-only faults such as:

- Replacing generic messages with `err.message`.
- Spreading `err.extensions` into public bodies.
- Removing tenant-scoped resource checks.
- Changing `401` to `200`.
- Dropping policy `Cache-Control` headers.
- Running DB writes before validation.

A strong test suite should catch every one of these bad mutations. Run mutation tests strictly in isolated environments—never ship faulty code to production.

## 33. Case Study: Multi-Tenant Reporting API Hitting Database Errors

Suppose a SaaS lets tenants A and B view reports, rename them, and trigger exports:

~~~text
GET  /api/reports/{report_id}
POST /api/reports/{report_id}/exports
GET  /api/exports/{job_id}
~~~

A tenant A user may submit cross-tenant IDs; titles may hold quotes or HTML characters; DBs and queues may time out.

### 33.1. Initial Design

~~~javascript
// ANTI-PATTERN: missing authorization, leaks errors and data.
async function createExport(req, res) {
  try {
    const job = await db.exportJobs.create({
      data: {
        ...req.body,
        reportId: req.params.report_id,
      },
    });

    await queue.publish(job);
    res.status(201).json(job);
  } catch (err) {
    res.status(500).json({
      error: err.message,
      stack: err.stack,
      input: req.body,
    });
  }
}
~~~

Risks:

1. No body validation before DB write.
2. Caller can inject `tenantId`, `ownerId`, or unknown fields into the ORM.
3. Never checks whether `reportId` belongs to the tenant or actor has export permission.
4. DB write happens before queue publish; queue failures leave inconsistent jobs.
5. Raw DB/upstream errors, stacks, and inputs leak publicly.
6. `report_id`/`request_id` may flow unvalidated into logs/headers.
7. No idempotency when clients retry after 500.
8. ORM objects may expose private storage paths or tenant metadata.
9. Error responses may differ for cross-tenant IDs, enabling enumeration.
10. Invalid requests create side effects before erroring.

### 33.2. Redesign Along Trust Boundaries

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Trusted actor + request budget"]
    B --> C["Strict ExportRequest DTO"]
    C --> D["Authorize report in actor tenant"]
    D --> E["Validate report state + quota"]
    E --> F["Transaction: job + outbox event"]
    F --> G["Idempotent outbox publisher"]
    G --> H["Worker validates message envelope"]
    H --> I["Artifact storage + result"]
    D -->|Denied| J["Public error allowlist"]
    C -->|Invalid| J
    F -->|Unexpected failure| J
    H -->|Failure| K["Job status + private diagnostics"]
    J --> L["Safe HTTP response"]
    J -. "Request ID" .-> M["Redacted logs/traces"]
~~~

Input contract:

~~~json
{
  "format": "pdf",
  "include_archived": false,
  "idempotency_key": "client_request_abc"
}
~~~

The backend obtains tenant/actor from the authenticated context, never from the body. `idempotency_key` enforces schema/length/rate bounds and scopes to actor/tenant/operation without granting authorization.

### 33.3. Illustrative Public Responses

Invalid input:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Invalid request.",
    "request_id": "req_111"
  }
}
~~~

Unauthorized or nonexistent resource:

~~~json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Resource not found.",
    "request_id": "req_112"
  }
}
~~~

Infrastructure failure:

~~~json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Unable to process the request.",
    "request_id": "req_113"
  }
}
~~~

These IDs are examples; production should generate opaque correlation IDs per backend policy.

### 33.4. Minimum Test Set

| Test | Required Outcome |
| --- | --- |
| Invalid body `format` | `INVALID_REQUEST`; zero jobs/outbox rows |
| Body contains unexpected `tenantId` | Rejected; never copied to DB |
| Report ID belongs to tenant B | No job; leaks no name/tenant B |
| Viewer role lacks export permission | Denied; no job |
| SQL driver throws fake secret error | Generic body, zero sentinels |
| Queue fails during publish | Job/outbox stay consistent per policy |
| Retry with same idempotency key | No duplicate job |
| Export completes yet response fails | Status queryable when authorized |
| Download tenant B's job | Leaks no artifact/metadata of B |
| HTML error UI receives special chars | Rendered as text, zero DOM markup |
| Production config | No debug pages/stacks/headers |
| Worker receives unknown event version | DLQ/quarantined; handler skipped |
| Error log contains fake token | Redacted per logging contract |
| Proxy 502 | Error page/headers match gateway policy |
| Rate-limited actor | No new jobs created; `429` per contract |

### 33.5. Note on Existence and Processing Time

Unifying `NOT_FOUND` for missing and unauthorized resources reduces enumeration, yet you must still review query paths, cache behavior, and prevent glaring timing differences per threat model. Identical JSON messages alone never guarantee constant time.

### 33.6. Acceptance Criteria

- All invalid requests are blocked **before privileged side effects**.
- Every error response conforms to the reviewed public schema.
- Zero raw exceptions/SQL/stacks/tokens/paths in bodies, headers, or streams.
- Zero cross-tenant data leaks across messages, codes, or data.
- Reliable request IDs suffice for internal lookup without opening diagnostics.
- Retry/idempotency policies exist for post-side-effect unknown outcomes.
- HTTP/gateway/GraphQL/job status semantics match each transport.
- Unit/integration tests run under target runtime and production-like settings.

## 34. Integrating Tests Into CI/CD and Operations

Manual pre-release test suites are easily skipped during refactoring or dependency bumps.

### 34.1. Recommended Test Tiers

1. **Pure unit tests:** allowlisted codes, fixed messages, zero raw fields.
2. **HTTP integration tests:** real parsers, middleware, controllers, and error serializers.
3. **Database-backed tests:** auth/tenant scoping, transactions/rollbacks, unique constraint errors.
4. **Dependency fault-injection:** DB/cache/queue/upstream throws and timeouts.
5. **Gateway/proxy tests:** headers, content types, 502/503/504, production error pages.
6. **Browser tests:** error UI rendering, zero DOM-based XSS.
7. **Async/streaming tests:** WebSocket/SSE/GraphQL subscriptions, late errors.
8. **Security regression/property-based:** sentinels, wrong types, oversized inputs, duplicate keys, malformed encodings.
9. **Contract tests:** client SDK mappings, code/version compatibility.
10. **Deployment smoke tests:** debug mode off, diagnostic endpoints unexposed.

### 34.2. Prioritize by Risk

Common user-facing errors (validation 4xx, auth errors) and high-risk leak paths (DB exceptions, raw GraphQL extensions, upstream errors) belong in the **gating CI suite**. Heavy fault-injection/chaos tests can run on schedule in staging to keep pipelines fast.

### 34.3. Never Sweep Full Production Payloads Into Test Data

For privacy and security, rely on **synthetic fixtures**, scrubbed recordings, and mocks. Never export raw production tokens, user PII, or DB dumps into test logs or CI artifacts.

### 34.4. Production Release Gates

When toggling feature flags, modifying proxies, or upgrading frameworks, run smoke tests confirming:

- Generic 500s return no stacks.
- Invalid JSON returns no HTML debugger.
- Auth failures leak no tokens.
- Cross-tenant errors leak no out-of-policy existence.
- Proxy fallback pages reveal no sensitive versions/hostnames.
- No `debug=true` flags appear accidentally in public responses.
- Correlation IDs appear sufficiently in private logs/traces.

### 34.5. Observing Errors Post-Deploy

Track metrics by `error_code`, **normalized** route, service, and status; never use raw `error.message`, user IDs, tokens, or arbitrary operation names as high-cardinality labels. Alert on 5xx/validation/auth anomaly spikes without shipping secrets to broad dashboards.

## 35. Common Misconceptions

**"Returning HTTP 400 means the test passed."** False. Bodies/headers may still echo inputs, stacks, or details, and side effects may have already run.

**"Just search JSON for the word `stacktrace`."** False. Details can live in `message`, `extensions`, HTML error pages, headers, or streams under different key names.

**"Masking every error as 500 is safest."** False. Misclassification breaks client retries, distorts monitoring, and violates business contracts.

**"Every error response must share the exact same JSON schema."** False. HTTP Problem Details, GraphQL, gRPC, and streaming have distinct contracts; what matters is testing each policy.

**"Framework production mode guarantees zero leaks."** False. Plugins, proxies, or custom serializers can still insert raw errors.

**"DB errors are trusted because the DB is internal."** False. Exceptions can embed user inputs, query parameters, and connection details.

**"Mask `message` only, keep `extensions` for debugging."** False. `extensions` are public data whenever sent in responses.

**"Use raw `error.code` from the database as the public code."** False. You need a server-owned classifier and allowlist.

**"Escaped JSON responses prevent frontend XSS."** False. Frontends calling `innerHTML` parse JSON-derived strings as HTML.

**"Testing the happy path plus one 500 is enough."** False. Parsers, auth, authorization, rate limits, queues, proxies, and streams all have distinct error paths.

**"Auth errors should explain exactly why a token failed."** Depends on contract; excessive detail can aid enumeration or leak session internals.

**"403 is always safer than 404."** False. For unauthorized resources, 403 can disclose existence; pick policy per threat model.

**"Identical messages completely stop enumeration."** False. Status, code, size, cache, and timing may still differ.

**"Client-sent request IDs in headers are always safe."** False. Enforce server provenance and bounds; reject arbitrary CRLF or PII.

**"Logging nothing is safer."** Lack of observability cripples investigations. Use authorized, structured/redacted logs with correlation—not public raw bodies/stacks.

**"Structured logging prevents token leaks automatically."** False. Serializers do not redact sensitive fields on their own.

**"A 500 proves the transaction rolled back."** False. Failures can occur post-commit or after external side effects.

**"Unknown errors don't need unit tests because they're rare."** Unforeseen errors are often the biggest source of exception leaks.

**"GraphQL HTTP 200 means zero errors."** False. Field errors can appear in `errors` alongside partial data.

**"Deleting GraphQL `errors` prevents leaks."** Clients lose failure signals; mask instead of deleting.

**"Scanning the error body is enough."** False. Check headers, network destinations, UIs, logs, DB states, and external calls.

**"An updated snapshot is automatically valid."** False. Snapshot updates can silently approve newly exposed stack/debug fields.

**"Fuzz production as hard as possible."** False. Fuzzing requires authorization, isolation, and resource limits.

**"Error tests fix SQL/SSRF/XSS injection."** False. They verify response behavior; sink safety must be tested independently.

**"Invalid requests must never create any files."** An upload parser may need temporary/quarantine files to validate; the invariant is never publishing or causing unauthorized privileged business effects, plus proper cleanup.

**"Public error codes are secrets."** Security must not rely on hiding codes; enforce permissions independently.

**"Upstream messages look harmless so forward them directly."** They can change across versions or carry customer data; classify per contract.

**"Once tests pass, CI needs no checks after dependency upgrades."** False. Default error serialization/middleware behavior can change.

## 36. Code Review Checklist — Error Response Tests

1. Are error policies and status semantics defined per transport/entry point?
2. Is there a reviewed contract for public error codes, messages, and fields?
3. Do unknown exceptions/codes fall back to generic defaults?
4. Are raw `error.message`/`stack`/`cause`/`extensions` excluded from serialization?
5. Are framework validation errors stripped of raw inputs and nested objects?
6. Are pre-controller/pre-resolver parser errors tested?
7. Do response content types match contract, including error HTML and JSON?
8. Are 400/401/403/404/409/413/415/422/429/5xx statuses verified per API?
9. Do authentication errors avoid echoing tokens, cookies, and internal session metadata?
10. Do out-of-tenant resources use public messages/codes/statuses preventing enumeration per policy?
11. Are headers, redirects, cookies, CORS, and caching checked on error paths?
12. Do correlation IDs have server provenance, length/charset bounds, and zero PII?
13. Are user-supplied header values protected from CRLF/response splitting?
14. Do HTML error pages/frontends use safe text/attribute encoding without raw `innerHTML`?
15. Do CSS classes, URL links, and help paths in errors use fixed allowlists?
16. Are SQL/ORM errors safely mapped without leaking queries, DB hosts, or connections?
17. Do NoSQL/LDAP/XPath/parser errors avoid exposing query grammars and schemas?
18. Do OS command failures hide `stderr`, `argv`, process environments, and private paths?
19. Are upstream errors classified rather than forwarding raw bodies/headers?
20. Do file upload errors hide filesystem roots and run cleanup?
21. Does GraphQL mask syntax/validation/field errors while preserving data semantics?
22. Do gateways/subgraphs avoid copying raw `extensions` or service metadata?
23. Do WebSocket/SSE/incremental errors mask every payload and close reason?
24. Are policies defined for mutation statuses, unknown outcomes, retries, and idempotency?
25. Do logs/traces use structured fields, redact secrets/PII, and enforce access controls?
26. Are raw bodies and error messages excluded from high-cardinality metric labels?
27. Do unit tests cover known/unknown codes and nested error objects?
28. Do HTTP integration tests assert across statuses, bodies, and headers?
29. Are fake secret sentinels used to detect response/log leaks?
30. Are response schema allowlists enforced rather than regex keyword scans alone?
31. Are malformed inputs, wrong types, unknown enums, duplicate keys, and size limits tested?
32. Are authentication/authorization tested across roles, tenants, and resources?
33. Are zero DB writes, outbox rows, and external calls asserted on invalid input/auth?
34. Are stale versions, rollbacks, post-commit timeouts, and duplicate retries tested?
35. Are production-like settings and debuggers/error overlays tested?
36. Are gateway/proxy/CDN 502/503/504 responses tested?
37. Are UI/browser tests checking XSS and proper text rendering?
38. Are client/upstream contract tests run when error schemas change versions?
39. Does CI gate high-risk leak/authorization tests and require review of snapshot diffs?
40. Is test data verified free of real secrets and PII?
41. Are logging/monitoring tested against leaking sensitive data to broad dashboards?
42. Does the regression suite run after framework, proxy, or logging SDK upgrades?

## 37. Hands-On Exercises

### Exercise 1 — From HTTP 500 Raw Stack to Public Envelope

An API returns `{"message": err.message, "stack": err.stack}` on DB errors.

**Requirement:** design `INTERNAL_ERROR`, a fixed message, and a request ID; write tests using fake DB hostname/SQL/token sentinels proving zero leaks across bodies and headers.

### Exercise 2 — Request Validation Failure

A client sends `include_archived="false"` instead of a boolean, or an object for `format`.

**Requirement:** write a strict schema, test accurate status/code, verify zero echoed input, and confirm the export creation service is never called.

### Exercise 3 — Resource Enumeration

Tenant A requests tenant B's report ID; the current error says "belongs to tenant B".

**Requirement:** design policy-compliant public codes/messages, verify the database returns no metadata for B, and evaluate status, timing, and cache side channels.

### Exercise 4 — XSS on Error Pages

The server echoes nicknames into an HTML error page, and the frontend passes API errors into `innerHTML`.

**Requirement:** replace with fixed messages or safe text bindings; test with inputs containing HTML metacharacters and assert the DOM tree gains no elements outside the template.

### Exercise 5 — CRLF in `X-Request-ID`

The application reflects raw client `X-Request-ID` values into responses.

**Requirement:** design trusted server correlation IDs with type/size/charset checks; test that CR/LF is rejected or absent from headers and no stack leaks when the framework throws.

### Exercise 6 — GraphQL Partial Errors

A query returns a valid `viewer` and `report=null` with an execution error containing a SQL stack.

**Requirement:** preserve `data`/`errors` and `path` per contract, mask `message`/`extensions`, and verify HTTP status per GraphQL-over-HTTP deployment.

### Exercise 7 — Process stderr Leakage

A report-export CLI fails, and `stderr` contains absolute paths and process arguments.

**Requirement:** map to a public error with redacted private diagnostics; test cleanup and verify `stderr` never leaves via HTTP responses or WebSocket close reasons.

### Exercise 8 — Proxy 502

A reverse proxy returns an HTML traceback when the upstream connection fails, even though the app's error mapper is safe.

**Requirement:** design a contract-compliant proxy error page, test content types/headers without leaking internal hostnames, and preserve request ID/tracing through the gateway.

### Exercise 9 — Unknown Outcome After Commit

A mutation creates a payment job and then times out publishing to the queue.

**Requirement:** explain why 500 does not prove rollback; apply outbox/idempotency/status queries and test that retries create no duplicate jobs.

### Exercise 10 — Property-Based Testing

Write a generator producing Unicode, quotes, CR/LF, very long inputs, nested objects, and fake secret sentinels.

**Requirement:** define invariants for the public error DTO, bounds, key/code allowlists, and absence of raw exception fields; run in a test sandbox.

### Exercise 11 — Error Code Versioning

The client handles `NOT_FOUND`, yet an upstream changes its response code and adds a `debug` object.

**Requirement:** write a gateway adapter contract test ensuring `debug` is dropped, public mappings stay stable, and upgrades are regression-tested.

### Exercise 12 — Full Regression Matrix

Build a matrix covering HTTP JSON parser, auth, ACL, SQL, NoSQL, template/HTML, GraphQL, WebSocket, queue, and file upload.

**Requirement:** every case must include positive status/code assertions, negative secret assertions, and side-effect/state checks assigned to the proper test tier (unit/integration/proxy/browser).

## 38. Summary

**Error response testing** proves that when an application fails, **callers receive only information they are authorized to know**, clients still understand the business outcome cleanly, and the system neither hides failures falsely nor triggers unauthorized side effects. A safe error response requires **allowlisted public error codes/messages, contract-compliant statuses/content types, trusted correlation IDs, zero raw stacks/queries/tokens/PII, and per-sink output encoding**.

Never test only one controller `catch` block. Parsers, validation, authentication, authorization, SQL/NoSQL drivers, OS processes, template engines, API gateways, GraphQL/streaming, background jobs, and framework/debug settings can all emit public errors. Tests should inspect **bodies, headers, codes, messages, data, timing/caching behavior where relevant, logs/traces, and post-operation data state**. For mutations, a 500 never guarantees rollback; combine transactions, idempotency, and reconciliation.

Finally, error masking never replaces **fixing injection at the source**: SQL parameter binding, typed NoSQL filters, OS `argv`, LDAP/XPath escaping, template source isolation, contextual HTML/CSS encoding, URL/SSRF policies, authorization, and prompt/tool boundary validation remain mandatory. That is the core principle of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`: **untrusted data must never become syntax or execution privilege, and error messages must never become a data leak channel or a new attack vector**.
