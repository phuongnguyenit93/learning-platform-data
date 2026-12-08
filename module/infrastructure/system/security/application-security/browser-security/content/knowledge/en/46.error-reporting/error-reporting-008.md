# Preventing internal information disclosure when reporting errors to clients

Web applications need to report errors clearly enough for users to know a request failed and for operations teams to find the cause. However, error responses are also a data egress channel. Returning raw exceptions, stack traces, SQL queries, server paths, service names, configurations, or request data can reveal how the system is built and give attackers information to prepare further attacks.

The core principle is separating client-facing information from internal diagnostic data. Clients receive a status code, a stable error code, an approved message, and a request ID to contact support. Internal logs/APM retain necessary technical details under proper access controls, redaction, and retention periods.

This lesson covers designing secure error responses, mapping exceptions to HTTP statuses, using Problem Details, protecting sensitive data in logs, handling auth/validation errors, configuring middleware, and testing to ensure production errors do not leak internal details.

## Learning objectives

After this lesson, you can:

- Explain why error responses are an information disclosure surface.
- Identify internal data that must never be sent to clients.
- Distinguish public messages from exceptions, stack traces, and internal logs.
- Map business errors to HTTP statuses and stable error codes.
- Design responses using RFC 9457 Problem Details.
- Generate request/correlation IDs to aid investigation without exposing system details.
- Scrub secrets, PII, and input data from logs.
- Prevent account enumeration and information leaks via validation/authentication errors.
- Configure secure error middleware in the backend and safe error handling in the frontend.
- Test 4xx/5xx errors, parser failures, timeouts, and dependency errors.
- Build an incident investigation workflow without leaking sensitive logs into public tickets.

## 1. Why can error messages become vulnerabilities?

An exception is usually created to help developers understand what went wrong. Its contents may contain details suitable only for operators.

Example of an unsafe response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

TypeError: Cannot read properties of undefined (reading 'id')
    at /srv/app/src/controllers/account.js:84:17
    at processTicksAndRejections (node:internal/process/task_queues:95:5)
Database: postgres://app_user:secret@db-prod-03.internal:5432/customer
SQL: SELECT * FROM users WHERE email = 'person@example.test'
~~~

This response exposes:

- Language/runtime and framework structure.
- Directory paths and source filenames.
- Database name, internal host, username, and potentially password.
- SQL query and personal data.
- Execution flow details that help attackers infer architecture.

In production, clients only need to know that the request failed and how to proceed or contact support. Stack traces and dependency details must go to a controlled internal diagnostic system.

### 1.1 What attackers can infer

Overly detailed errors assist reconnaissance:

- Library, framework names, and versions.
- File paths, class names, methods, and modules.
- Database schema, tables, columns, and queries.
- Bucket names, internal hostnames, IPs, or services.
- How authentication, authorization, and sessions are configured.
- Dependency, queue, cache, or storage types.
- Which inputs cause parsers or code paths to fail.

A single piece of information may not suffice for exploitation, but combining multiple responses can map out the system.

### 1.2 Error disclosure can leak secrets and personal data

Exception messages or validation errors sometimes contain:

- Passwords, OTPs, reset tokens, or access tokens.
- Cookies, `Authorization` headers, and CSRF tokens.
- API keys, connection strings, and private keys.
- Emails, phone numbers, addresses, or customer identifiers.
- Request body contents or uploaded files.
- Signed URLs, storage keys, and document paths.
- Data from third-party services.

Never send these values in responses or default logs. If an identifier is needed for investigation, pick an internal ID that confers no access rights and does not directly identify individuals.

### 1.3 Distinguishing expected errors from unexpected errors

| Error group | Example | How to respond |
|---|---|---|
| Invalid input | Malformed JSON, missing field | `400` or `422` with approved message |
| Unauthenticated | Missing/expired session | `401` with appropriate guidance |
| Insufficient permissions | User not allowed to access resource | `403` or `404` per anti-enumeration policy |
| Not found | Resource ID does not exist | `404` |
| Business conflict | Email already taken, version conflict | `409` with safe business error code |
| Overload/limit | Rate limit, payload too large | `429` or `413` |
| Dependency failure | Database, queue, or upstream timeout | `502`/`503`/`504` depending on role and cause |
| Unexpected error | Bug, invariant violation | `500` with generic message |

Do not turn every exception into `200` with `{ "success": false }`. HTTP statuses must reflect the outcome so browsers, proxies, monitoring, and clients handle them properly.

## 2. Classifying information: public vs. internal

Before designing an error schema, decide which fields may leave the server.

| Information | Send to client? | Log internally? |
|---|---|---|
| HTTP status | Yes | Yes |
| Stable error code | Yes | Yes |
| Approved message | Yes | Yes |
| Random request ID | Yes | Yes |
| Allowlisted field validation | Yes, when safe | Yes, after filtering |
| Stack trace | No | Possible, in restricted sink |
| Raw exception message | No | Only after redaction and review |
| SQL query/connection string | No | Avoid logging; if mandatory, scrub |
| Internal hostname/IP/path | No | Only when needed and protected |
| Cookie/token/password | No | Never log values |
| Full request/response body | No | Only with clear need and after scrubbing |
| PII | Only when strictly needed for functionality | Minimize, mask, or pseudonymize |

### 2.1 Public messages must be application-controlled

Public messages should describe what the user can do next:

- "Invalid request. Please check the highlighted fields."
- "Your session has expired. Please sign in again."
- "You do not have permission to perform this action."
- "The service is temporarily unavailable. Please try again later."
- "Unable to complete your request. Please provide the reference code when contacting support."

Never pass `err.message` verbatim into responses. Messages can originate from user input, dependencies, or the runtime and have not been vetted for display.

### 2.2 Error codes must be stable

Example:

~~~json
{
  "errorCode": "PROFILE_UPDATE_CONFLICT",
  "message": "Profile information was just changed. Please reload and try again."
}
~~~

Clients can rely on `errorCode` to update UI or decide whether to retry. Do not use message text for programmatic logic because wording may change, be translated, or require edits.

Never put internal error codes such as class names, table names, database exception codes, or source line numbers into public error codes.

### 2.3 Do not reveal account or resource existence

In login, forgot-password, or member-invite flows, overly distinct responses can let attackers enumerate accounts.

Example of a unified message for both a nonexistent email and an email that received a reset request:

~~~text
If an account matches this address, next instructions will be sent.
~~~

Check status codes, response bodies, redirects, and processing times together. Avoid leaking account existence through a side channel such as error text or glaringly different timing.

## 3. HTTP status and error contracts

An error contract lets frontends, mobile clients, integrations, and monitoring interpret errors consistently.

### 3.1 Choose semantic status codes

| Status | Use when | Example public message |
|---|---|---|
| 400 Bad Request | Request syntax/structure is invalid | "Invalid request format." |
| 401 Unauthorized | Missing or invalid credentials | "You need to sign in to continue." |
| 403 Forbidden | Authenticated but insufficient permissions | "You do not have permission to perform this action." |
| 404 Not Found | Resource does not exist or existence must be hidden | "Resource not found." |
| 409 Conflict | Business state conflict | "Data has changed. Please reload." |
| 413 Content Too Large | Body exceeds limit | "Uploaded data is too large." |
| 415 Unsupported Media Type | Unsupported media type | "Unsupported content format." |
| 422 Unprocessable Content | Valid syntax but data fails rules | "Some fields are invalid." |
| 429 Too Many Requests | Exceeded rate limit | "You are acting too quickly. Please try again later." |
| 500 Internal Server Error | Unexpected application error | "Unable to complete request." |
| 502 Bad Gateway | Upstream returned invalid response | "Downstream service encountered an error." |
| 503 Service Unavailable | Service temporarily unavailable | "Service is busy. Please try again later." |
| 504 Gateway Timeout | Upstream did not respond in time | "Service responded too slowly." |

Exact statuses depend on the API contract and service role. Never return `500` for validation errors or `200` for server errors.

### 3.2 Retry-After and retry policies

For `429` or `503`, the server can send:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json
~~~

Clients should honor `Retry-After` and use backoff with jitter. Never retry indefinitely or automatically retry non-idempotent requests without an idempotency key and clear contract.

### 3.3 Do not let status and body contradict

Never return HTTP `200` while the body says `status: 500`. Monitoring, caches, browsers, and clients rely on the status line. When using Problem Details, the `status` field must match the HTTP status sent.

## 4. Problem Details with application/problem+json

RFC 9457 defines Problem Details for HTTP APIs using media type `application/problem+json`. It provides a consistent structure for describing errors without exposing internal exceptions in responses.

Example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Content-Type-Options: nosniff

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid input data",
  "status": 422,
  "detail": "Some fields need to be reviewed.",
  "instance": "/requests/req-8f2c"
}
~~~

### 4.1 Standard fields

| Field | Meaning | Security note |
|---|---|---|
| `type` | URI identifying the problem type | Use an application-controlled URI without secrets |
| `title` | Short summary of error type | Stable public message |
| `status` | Corresponding HTTP status | Must match the status line |
| `detail` | Explanation of specific instance | Do not copy exceptions or sensitive inputs |
| `instance` | URI referencing error occurrence | Use a request ID/URI not revealing internal paths |

Extensions like `errorCode` or `requestId` can be added if defined in the contract. Avoid putting stack traces, SQL, hostnames, class names, or configuration into extensions.

### 4.2 Bounded validation details

Validation responses can indicate which field failed when field names and messages are controlled:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid input data",
  "status": 422,
  "errorCode": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Email address format is invalid."
    }
  ]
}
~~~

Return only field names belonging to the public schema and predefined error codes. Never return the user-submitted field value, internal rules, complex regexes, SQL queries, or raw validator exceptions.

### 4.3 Do not use detail as a debug dump

Wrong:

~~~json
{
  "title": "Database error",
  "detail": "duplicate key value violates unique constraint users_email_key at /srv/app/db/users.js:91"
}
~~~

Right:

~~~json
{
  "title": "Unable to update information",
  "detail": "Data may have changed. Please reload and try again.",
  "errorCode": "UPDATE_CONFLICT",
  "requestId": "req-8f2c"
}
~~~

The client receives actionable information; operations uses the request ID to look up the corresponding internal event.

## 5. Data that must never appear in error responses

### 5.1 Stack traces and exception objects

Never serialize directly:

~~~js
res.status(500).json({
  error: err,
  stack: err.stack
});
~~~

Exception objects can contain messages, stacks, causes, request contexts, or dependency-attached fields. Some serializers even invoke getters or serialize complex objects unexpectedly.

Never return `err.stack`, `err.cause`, or raw exception objects to production clients.

### 5.2 Databases and infrastructure

Never return:

- SQL statements and bind parameters.
- Database, schema, table, or index names.
- Connection strings, usernames, passwords.
- Internal DNS, hostnames, private IPs, and ports.
- Cloud account IDs, bucket names, or storage paths.
- Internal queues/topics, service discovery names.
- File paths, deployment directories, and process environments.
- Cluster names, namespaces, or topologies.

These details can be retained in internal logs when needed, but must be access-restricted and scrubbed of credentials/PII.

### 5.3 Secrets and credentials

Never return or log the values of:

- `Authorization`, `Cookie`, `Set-Cookie`.
- Passwords, OTPs, access tokens, refresh tokens.
- API keys, client secrets, private keys.
- OAuth authorization codes, reset tokens, invitation tokens.
- Signed URLs or URLs with capability tokens.
- CSRF tokens and session identifiers.

If an error involves credentials, log only credential type, verification outcome, or a safely designed fingerprint. Do not use weak hashes of short tokens as public evidence; low-entropy tokens can be brute-forced from hashes.

### 5.4 PII and user-controlled input

Never place raw request bodies, form values, filenames, or queries verbatim into error messages. Input may contain PII, secrets, or log-control sequences.

If indicating an invalid field, return the field name and error code. If investigating a payload is needed, use test fixtures or redacted copies in a controlled store.

## 6. Secure logging: keeping evidence without duplicating secrets

Internal logs are where operations teams investigate. Yet logs are also sensitive data: they can be shipped through agents, collectors, SIEMs, APMs, cloud logging, and accessed by multiple teams.

### 6.1 Use structured logging

Prefer schema-driven events:

~~~json
{
  "timestamp": "2026-11-22T09:30:00Z",
  "level": "error",
  "event": "http.request.failed",
  "requestId": "req-8f2c",
  "route": "/api/profile",
  "method": "PATCH",
  "status": 500,
  "errorCode": "UNEXPECTED_ERROR",
  "errorType": "TypeError",
  "durationMs": 84
}
~~~

This event supports filtering by request, route, status, and error type without logging request bodies or credentials.

### 6.2 Allowlist log fields

Do not serialize entire `req`, `res`, or `err` objects. Select only needed fields:

- Server-generated request ID.
- Route template, method, status, and duration.
- Normalized error category/code and dependency name.
- Pseudonymous tenant/user ID when genuinely needed.
- Non-sensitive release/build version.
- Validated trace ID if distributed tracing is configured.

Avoid logging raw URLs when queries may contain tokens; use route templates or scrubbed URLs.

### 6.3 Redact before writing

Redaction must happen at the log emission point and again at the collector as defense in depth. Keys commonly requiring scrubbing include `authorization`, `cookie`, `set-cookie`, `password`, `token`, `secret`, `api_key`, `client_secret`, and system-specific aliases.

Do not rely solely on regexes for a few keys: secrets can live inside nested JSON, URLs, custom headers, form data, exception causes, or concatenated log strings. An allowlist is the safer default.

### 6.4 Stack traces only in controlled internal sinks

Stack traces aid investigation but can reveal source paths, modules, queries, and input values. Send them only to approved error trackers/log sinks that enforce:

- Authentication and role-based access.
- Encryption in transit and at rest.
- Redaction/scrubbing before ingestion.
- Retention and deletion policies.
- Access auditing.
- Environment and tenant isolation.
- Export/download controls.

Never send stack traces to general analytics or frontend telemetry without equivalent controls.

### 6.5 Do not log exception messages blindly

Exception messages can be built from user data or upstream responses. Log error type and error code first; log scrubbed messages/stacks in internal sinks only when investigation requires them. Never let loggers automatically serialize request contexts containing credentials.

### 6.6 Protect logs against log injection

Attackers can send newlines, control characters, or forged strings to make log entries appear as separate events. When logging user-controlled input:

- Use structured loggers instead of string concatenation.
- Encode/escape control characters.
- Cap field lengths.
- Do not trust arbitrary client-supplied `X-Request-ID`.
- Do not log raw bodies or unscrubbed headers.
- Preserve source metadata to distinguish server-generated events from user data.

## 7. Request IDs, correlation IDs, and tracing

A request ID gives users a reference code so support can locate the exact request. It does not need to contain information about the user, server, or system structure.

### 7.1 Generating IDs server-side

Express example:

~~~js
import { randomUUID } from "node:crypto";

app.use((req, res, next) => {
  req.requestId = randomUUID();
  res.setHeader("X-Request-ID", req.requestId);
  next();
});
~~~

Random IDs prevent clients from guessing or colliding with other events. If a gateway generates request IDs, validate trust boundaries and clearly define which component is authoritative for setting the value.

### 7.2 Do not trust client-sent headers blindly

Clients can send arbitrary `X-Request-ID` values. Using them directly allows attackers to cause collisions, spoof correlation, or inject content for log injection.

You can store a validated client request ID in a separate field, but generate a server-controlled internal request ID and log both under distinct names. For distributed tracing, validate W3C `traceparent` format at the trust boundary; never treat trace IDs as credentials or authentication proof.

### 7.3 Returning request IDs in error responses

Example:

~~~http
HTTP/1.1 500 Internal Server Error
X-Request-ID: 8f2c7b1e-...
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/internal",
  "title": "Unable to complete request",
  "status": 500,
  "detail": "An error occurred. Please try again later or contact support.",
  "requestId": "8f2c7b1e-..."
}
~~~

The request ID is only a reference code. Never allow users to arbitrarily look up logs simply by supplying an ID; support tools must require authentication and authorization.

### 7.4 Trace IDs and span IDs

In multi-service architectures, trace IDs link spans across gateways, APIs, queues, and dependencies. Never send full traces or internal span details to clients. Return only a publicly designed reference ID; keep topology and span attributes inside protected tracing backends.

## 8. Authentication, authorization, and validation errors

Authentication and authorization errors must balance usability with anti-enumeration.

### 8.1 Login and account enumeration

Do not return different messages for "email does not exist" versus "wrong password" if your threat model requires anti-enumeration. Use uniform responses, rate limiting, and monitoring for multi-account probing.

Never return existing usernames/emails from database constraint exceptions. Map unique constraint errors to public business codes only if product requirements call for conflict reporting, and evaluate whether revealing account status is acceptable in that flow.

### 8.2 Forgot password and OTP

Responses should not confirm whether an email/phone exists. Never return reset tokens, OTPs, or password reset links in error responses or logs. Rate-limit by account, IP, and relevant dimensions; avoid letting response timing reveal account existence.

### 8.3 401, 403, and 404

- `401`: credentials missing, expired, or invalid; may include a challenge per the authentication scheme.
- `403`: user is authenticated but lacks sufficient permissions.
- `404`: can be used when concealing whether a resource exists.

Choose a consistent policy. Never return internal role names, ACLs, policy expressions, or detailed reasons showing users how to bypass controls.

### 8.4 Validation errors

Return field-level errors when needed for UX, using only public fields and approved rules. Never return raw inputs or full validator contexts.

Example:

~~~json
{
  "errorCode": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "phone",
      "code": "INVALID_FORMAT",
      "message": "Phone number format is invalid."
    }
  ]
}
~~~

If a field holds a password, token, or sensitive data, never echo its value. Never return internal regexes or lists of registered accounts.

### 8.5 CSRF, CORS, and security policy errors

CSRF/CORS messages must not expose cookie values, expected/received tokens, or internal origin lists. You can return "Request not accepted" and log the internal policy/error category. Browser CORS errors sometimes withhold details from JavaScript; use server logs and request IDs to investigate.

## 9. Backend error handling: Express example

Centralized error middleware standardizes responses. The example below maps several known errors and uses a fixed public message for unexpected errors.

~~~js
function mapPublicError(err) {
  if (err?.code === "VALIDATION_FAILED") {
    return {
      status: 422,
      type: "https://api.example.test/problems/validation",
      title: "Invalid input data",
      detail: "Please check the highlighted fields.",
      errorCode: "VALIDATION_FAILED"
    };
  }

  if (err?.code === "NOT_FOUND") {
    return {
      status: 404,
      type: "https://api.example.test/problems/not-found",
      title: "Resource not found",
      detail: "The resource does not exist or you cannot access it.",
      errorCode: "NOT_FOUND"
    };
  }

  if (err?.code === "RATE_LIMITED") {
    return {
      status: 429,
      type: "https://api.example.test/problems/rate-limit",
      title: "Too many requests",
      detail: "Please wait a moment and try again.",
      errorCode: "RATE_LIMITED"
    };
  }

  return {
    status: 500,
    type: "https://api.example.test/problems/internal",
    title: "Unable to complete request",
    detail: "An error occurred. Please try again later.",
    errorCode: "UNEXPECTED_ERROR"
  };
}

app.use((err, req, res, next) => {
  if (res.headersSent) {
    return next(err);
  }

  const problem = mapPublicError(err);
  const requestId = req.requestId;

  logger.error({
    event: "http.request.failed",
    requestId,
    method: req.method,
    route: req.route?.path ?? "unmatched",
    status: problem.status,
    errorCode: problem.errorCode,
    errorType: err?.constructor?.name ?? "UnknownError"
  });

  res
    .status(problem.status)
    .type("application/problem+json")
    .set("Cache-Control", "no-store")
    .set("X-Content-Type-Options", "nosniff")
    .json({
      type: problem.type,
      title: problem.title,
      status: problem.status,
      detail: problem.detail,
      errorCode: problem.errorCode,
      requestId
    });
});
~~~

This example logs only selected metadata; real systems can send scrubbed stacks to a separate error tracker with proper access controls. Never add `err` or `err.message` to log payloads without scrubbing.

### 9.1 Middleware ordering

- Request ID middleware runs early enough that parser errors also receive an ID.
- Authentication/authorization middleware maps errors per contract.
- Body parser enforces size limits and has an error handler for malformed JSON.
- Route handlers never return stack traces themselves.
- Final error middleware normalizes responses.
- Errors from background jobs/queues follow the same principles, even without an HTTP response.

### 9.2 Do not swallow errors

Never write empty `catch` blocks or return fake success when dependencies fail. Log a scrubbed internal event, forward the error to the appropriate handler, and return the proper status. If response headers/body have already been sent, do not attempt to send another JSON error response; close/delegate per framework rules.

### 9.3 Timeouts and dependency errors

Never return raw errors from databases, payment providers, or identity providers. Map upstream failures to `502`/`503`/`504` or appropriate business codes. Keep provider responses, internal URLs, and credentials in controlled logs after scrubbing.

## 10. Production and development configurations

Development may show stack traces to developers, but such settings must never accidentally be enabled in production.

### 10.1 Disable public debug pages

Check framework-specific settings:

- Node/Express: do not use development error handlers in production.
- Django: `DEBUG = False` in production.
- ASP.NET Core: do not enable the Developer Exception Page for public production traffic.
- Spring Boot: do not expose sensitive stacktrace/message/binding errors in error responses.
- Reverse proxy/API gateway: do not return default error pages revealing upstream hostnames, paths, or versions.

Exact setting names depend on versions. Verify with real requests to error endpoints in a production-like environment.

### 10.2 Error detail configuration

Never enable options that include exception messages, stack traces, binding errors, or environment variables in public responses. If a framework offers settings like `include-message` or `include-stacktrace`, configure them to stay undisclosed in production and retest after upgrades.

### 10.3 Environment separation

- Use separate data and credentials across dev/staging/production.
- Never put production secrets into staging logs.
- Never leave debug endpoints public.
- Restrict access to admin/diagnostic endpoints.
- Do not expose health details or dependency topology to all clients.
- Ensure CDNs/gateways do not cache user-specific error responses.

### 10.4 Security headers on error responses

Error responses also need proper policies. For sensitive APIs, consider `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, and accurate media types. If an error page is HTML, apply CSP/frame policies just like other pages. Do not assume error responses do not need security headers.

## 11. Frontend: displaying errors without leaking more data

Frontends typically receive error responses and display a toast, dialog, or inline validation. Never render raw responses or exception objects directly into the DOM.

### 11.1 Display public messages as text

Example:

~~~js
async function submitProfile(payload) {
  const response = await fetch("/api/profile", {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/problem+json, application/json"
    },
    credentials: "same-origin",
    body: JSON.stringify(payload)
  });

  if (response.ok) {
    return response.json();
  }

  const contentType = response.headers.get("content-type") || "";
  let problem = null;

  if (contentType.includes("application/problem+json")) {
    problem = await response.json().catch(() => null);
  }

  const message =
    typeof problem?.detail === "string"
      ? problem.detail
      : "Unable to complete request.";

  document.querySelector("#error-message").textContent = message;

  const requestId = problem?.requestId;
  if (typeof requestId === "string") {
    console.info("Support reference:", requestId);
  }

  throw new Error(problem?.errorCode || "REQUEST_FAILED");
}
~~~

In production, do not log the entire `problem` or payload. `textContent` renders text without interpreting messages as HTML. Clients should check types and enforce length limits before displaying.

### 11.2 Do not render raw HTML from errors

Never do:

~~~js
errorContainer.innerHTML = responseText;
~~~

If the response contains HTML or attacker-controlled content, this can cause DOM XSS. Use `textContent` or auto-escaping component bindings; if rich text is required, use a maintained allowlist sanitizer.

### 11.3 Do not put error details in URLs

Never redirect to:

~~~text
/error?message=database-password-or-token
~~~

URLs enter browser history, logs, analytics, and `Referer` headers. Use a short, non-sensitive error code/request ID, or appropriate in-memory state.

### 11.4 Do not let frontend telemetry collect raw responses

Browser error monitoring should not automatically capture full request headers, response bodies, form values, or DOM snapshots without redaction and appropriate consent/policy. Pick specific events and fields, and scrub before sending.

## 12. Error reporting, monitoring, and alerting

A safe public response does not mean operations loses visibility. Separate the two streams:

- **Client response:** status, public error code, safe message, request ID.
- **Internal telemetry:** exception category, scrubbed stack, trace, dependency timing, release version, and minimal needed context.

### 12.1 Group errors using safe fingerprints

Error trackers can group by exception type, normalized stack frame, or application error code. Avoid fingerprints containing user input, tokens, or URL queries. Audit automatic tags such as username, email, request URL, and database statement.

### 12.2 Alert on behavior, not secrets

Alerts should be based on:

- 5xx rates by route/service.
- Spikes in 401/403/429.
- Dependency timeout/error rates.
- Error budgets and latency.
- Release/build version.
- Trace/request IDs for investigation.

Never send tokens, passwords, or full request bodies through Slack/email notifications. Alerts should contain only a summary and a link to an authenticated dashboard.

### 12.3 Access control and retention

Logs and error trackers can hold stack paths, tenant IDs, and operational data. Apply least privilege, access audits, appropriately short retention, encryption, and export/deletion workflows. Do not grant broad access to production logs merely for debugging convenience.

### 12.4 Error spikes can signal attacks

A wave of malformed JSON, parser errors, 401/403s, 404 enumeration, or 5xx responses may reflect a bug, bad deploy, or scanning activity. Retain enough metadata to distinguish causes, while avoiding unbounded logging of raw attacker payloads. Controlled rate limiting and sampling prevent log flooding.

## 13. Testing error disclosure

Testing must verify both responses and logs. Checking status codes alone is not enough.

### 13.1 Test matrix

| Scenario | Public expectation | Internal verification |
|---|---|---|
| Malformed JSON | `400`, generic message | Error category and request ID |
| Field validation failure | `422`, allowlisted field/code | Raw secret inputs not logged |
| Unauthenticated | `401`, consistent message | Scrubbed auth failure event |
| Unauthorized | `403` or `404` per policy | Authorization decision |
| Nonexistent account | Message does not confirm account | No obvious timing/status difference |
| Unique constraint | `409` or `422` per contract | No SQL/index names exposed |
| Database unavailable | `503`/`500` per role | Dependency health, scrubbed exception |
| Upstream timeout | `504` or `503` | Trace and upstream category |
| Unhandled exception | Generic `500` | Stack appears only in internal sink |
| Rate limit | `429`, `Retry-After` if applicable | Internal counters/rules not public |

### 13.2 Inspecting response bodies

Use `curl` in a test environment:

~~~bash
curl -i https://api.example.test/api/debug-error
~~~

Confirm responses do not contain strings like `at /srv/`, `SELECT * FROM`, internal hostnames, connection strings, stack traces, or mock secret markers.

Never hit destructive endpoints in production. Create a test route strictly in a lab or use harmless validation errors without side effects.

### 13.3 Inspecting logs

Use mock markers:

~~~text
TEST_SECRET_DO_NOT_USE
TEST_PASSWORD_DO_NOT_USE
person@example.test
~~~

Submit markers in controlled fields, then verify logs/telemetry scrubbed them properly. Never use real credentials as markers. Confirm the request ID links events without logging bodies.

### 13.4 Testing account enumeration

For test login/reset flows, compare:

- Status codes.
- Response schema and message.
- Redirects.
- Response sizes.
- Processing time across multiple runs.

The goal is avoiding unnecessary differences that allow guessing account existence. Evaluate timing statistically in a test environment; a single measurement does not prove safety.

### 13.5 Testing frontend rendering

Use a test message containing mock HTML such as `<img src=x onerror=alert(1)>`. Confirm the UI displays it as text without creating elements or executing scripts. Never run malicious payloads against production accounts.

## 14. Common implementation mistakes

### 14.1 Returning err.message directly

Messages can contain inputs or dependency details. Map errors to approved public codes/messages.

### 14.2 Returning stack traces to help users

Stack traces are internal data. Return a request ID for support to look up logs instead of returning stacks.

### 14.3 Using the same error handler for dev and production

Development pages can reveal source paths and environments. Configure production separately and test error responses after deployment.

### 14.4 Logging entire requests on error

Requests can contain passwords, tokens, and PII. Use allowlists, redaction, and request IDs.

### 14.5 Logging raw upstream exceptions

Upstream errors can contain URLs, credentials, or response bodies. Normalize error categories and scrub before logging.

### 14.6 Returning different errors for existing vs. nonexistent accounts

This aids account enumeration. Use consistent messages/statuses/flows per threat model and rate limits.

### 14.7 Using 200 for every response

Clients and monitoring fail to detect errors accurately. Choose appropriate HTTP status codes.

### 14.8 Returning error objects to the frontend and rendering with innerHTML

Responses can contain HTML or untrusted content. Validate schemas and render as text.

### 14.9 Client-controlled request IDs

Attackers can cause collisions or log injection. Generate IDs server-side; store validated client IDs only in separate fields.

### 14.10 Error trackers collecting excessive context

DOM, forms, headers, and responses can contain secrets. Disable unneeded default capture, configure scrubbing, and inspect transmitted artifacts.

### 14.11 Caching personal error responses

Proxies/CDNs may serve user-specific errors to other requests. Apply appropriate cache policies, typically `no-store` for sensitive responses.

### 14.12 Health endpoints exposing topology

Public health checks should not return database hosts, queue names, dependency versions, or configs. Separate minimal public liveness/readiness checks from authenticated internal diagnostic endpoints.

## 15. Pre-production review checklist

- [ ] No exception objects, stack traces, or raw exception messages returned.
- [ ] Error responses use semantically accurate HTTP statuses.
- [ ] Public error codes are stable and contain no internal details.
- [ ] Messages are vetted, clear, and do not echo raw inputs.
- [ ] Uses `application/problem+json` if the API contract adopts RFC 9457.
- [ ] Field validation uses only public schemas and allowlisted messages.
- [ ] No SQL, schema, connection strings, hostnames, IPs, or filesystem paths exposed.
- [ ] No passwords, cookies, tokens, API keys, private keys, or signed URLs exposed.
- [ ] No PII exposed in messages or request dumps.
- [ ] Request IDs are generated/validated at trust boundaries and carry no secrets.
- [ ] Clients can provide request IDs to support without arbitrary log lookup.
- [ ] Structured logs use allowlists and redaction.
- [ ] Stack traces go only to internal sinks with appropriate access controls and retention.
- [ ] Logs cannot be forged via newlines/control characters.
- [ ] Authentication/reset flows mitigate account enumeration.
- [ ] Backend maps dependency errors to safe public responses.
- [ ] Frontend displays messages as text, not `innerHTML`.
- [ ] Frontend telemetry does not send raw bodies/headers/DOM outside policy.
- [ ] Debug pages and verbose error settings are disabled in production.
- [ ] Error responses include appropriate security/cache headers.
- [ ] Health/diagnostic endpoints do not expose topology publicly.
- [ ] Tests cover `400`/`401`/`403`/`404`/`409`/`413`/`415`/`422`/`429`/`5xx`.
- [ ] Marker tests verify responses and logs do not leak secrets.
- [ ] Revoke/rotate and incident response procedures exist if leaks are detected.

## 16. Practice exercises

Run these in a lab or staging application with mock credentials. Never create public debug endpoints in production.

### Exercise 1: Compare error responses

Create a test endpoint that intentionally throws an error. Compare development and production responses. Confirm production returns only generic Problem Details, while the stack stays in controlled internal logs.

### Exercise 2: Error mapping

Trigger validation, not-found, conflict, and rate-limit errors. Map them to `422`, `404`, `409`, and `429` with stable error codes. Confirm exceptions are never serialized directly.

### Exercise 3: Request ID

Generate a request ID with `randomUUID` in middleware. Trigger an error request, extract the ID from response headers/body, and find the matching event in logs. Send a spoofed `X-Request-ID` header to confirm the server does not trust it as the internal ID.

### Exercise 4: Redaction

Send mock marker `TEST_SECRET_DO_NOT_USE` in lab headers and bodies. Verify the logger does not record the value, including inside nested fields or exception contexts.

### Exercise 5: Account enumeration

Build a mock password reset flow. Compare responses for accounts present and absent in fixtures. Keep status, message, and redirects consistent; test rate limiting.

### Exercise 6: Frontend error rendering

Return a test `detail` containing an HTML string. Confirm the frontend uses `textContent` and the string renders strictly as plain text.

### Exercise 7: Dependency failure

Simulate a database or upstream timeout in a test environment. Ensure the server returns an appropriate `503`/`504`, without returning connection strings, hostnames, or raw provider responses.

### Exercise 8: Error tracker review

Trigger a test error with synthetic data and inspect the event after scrubbing. Confirm headers, URL queries, form values, stacks, and breadcrumbs retain no sensitive markers.

## 17. Self-check questions

**1. Why should stack traces not be returned in production responses?**

Because stacks can expose source paths, frameworks, dependencies, system structure, and data embedded in exceptions.

**2. What should clients receive when a 500 error occurs?**

HTTP status, a public error code, a generic message, and a request ID to contact support.

**3. What is application/problem+json used for?**

The Problem Details response format per RFC 9457, providing a unified structure for HTTP errors.

**4. Why should err.message not be returned directly?**

Messages can contain inputs, SQL, hostnames, secrets, or dependency details not approved for public disclosure.

**5. Is a Request ID a credential?**

No. It is a reference code for locating internal events and must never grant access to logs.

**6. Why should Request IDs be generated server-side?**

To prevent client spoofing/collisions and provide reliable correlation across responses and logs.

**7. Should entire requests be logged when an error occurs?**

No. Requests can contain passwords, cookies, tokens, and PII; use allowlists and redaction instead.

**8. How do you mitigate account enumeration?**

Use consistent responses and flows for existing and nonexistent accounts, combined with rate limiting and timing controls.

**9. Why should frontends not render errors with innerHTML?**

Error content can contain HTML or attacker-controlled input, leading to DOM XSS. Use `textContent` or auto-escaping bindings.

**10. When a log or error response is found to contain a secret, what step takes priority?**

Identify the credential type and exposure scope, revoke/rotate or invalidate the credential, review audit logs, and handle copies per incident policy.

## Key takeaways

Error responses are part of the security boundary. Clients receive only approved information: status, error code, safe message, and request ID. Stack traces, exceptions, SQL, hostnames, paths, secrets, and PII must stay out of public responses; internal logs also require allowlists, redaction, access controls, and retention. Test both responses and telemetry so errors never become a channel disclosing system structure or data.

## References

- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [OWASP: Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html)
- [OWASP: Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP: Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP: Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [OWASP: Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [MDN: HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)
- [Express: Error handling](https://expressjs.com/en/guide/error-handling.html)
- [W3C: Trace Context](https://www.w3.org/TR/trace-context/)
