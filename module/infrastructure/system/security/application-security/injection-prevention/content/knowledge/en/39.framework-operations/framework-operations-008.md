# Error handling defaults — controlling framework default error handling to prevent injection

> **Chapter:** Framework operations  
> **Lesson:** Error handling defaults  
> **Module:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Scope:** Safe error handling across frameworks, middleware, gateways, APIs, templates, browsers, and background jobs. The focus is preventing untrusted data, internal exceptions, or execution details from turning into privileged content or information leaks when errors occur.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **default error-handling behavior**, **production configuration**, **custom exception handlers**, and **proxy/downstream error paths**.
2. Identify risks of **debug tracebacks, exception messages, request echoes, SQL/NoSQL errors, filesystem paths, template source, and secrets** leaking through errors.
3. Design a public error response contract comprising **HTTP status**, **stable error code**, **correlation ID**, and neutral message.
4. Classify 400/401/403/404/409/413/422/429/500/502/503/504 errors per contract instead of hiding everything as 200/500.
5. Separate **returning client errors** from **internal error logging**, ensuring structured logs, data minimization, and zero log injection.
6. Review the **throw → handler → serializer → reverse proxy → browser** flow, including errors occurring before or after response headers are sent.
7. Read and apply examples in **Express, Fastify/NestJS, Django/DRF, Flask, FastAPI/Starlette, Spring Boot, ASP.NET Core, and Go**.
8. Audit exception handlers so SQL, NoSQL, command, LDAP/XPath, template, XSS, or prompt/tool errors never become second-order injection.
9. Write **integration tests for both development/production**, error negotiation, authentication/authorization, logging, middleware ordering, and failure paths.
10. Operate secure configurations with deployment checklists, monitoring, and rollback plans across framework upgrades.

## 1. What are “Error handling defaults”?

Every web framework must decide what to do when a handler throws an exception, a parser hits invalid input, or a dependency fails. **Defaults** can govern:

- Which status code and body are returned.
- Whether an HTML page or JSON/Problem Details is emitted.
- Whether exception messages, tracebacks, file paths, or stacks are included.
- Whether exceptions are logged automatically.
- Whether Content-Type/Content-Length constraints apply.
- Whether validation failures become 400 or 422.
- Which middleware/filters run on error.
- Whether behavior differs across `development`, `testing`, or `production`.

**There is no single “default error behavior” shared across all frameworks, versions, hosting modes, and middleware stacks.** This lesson presents control patterns and examples; when reviewing real products, verify the **running version, deployment configuration, and actual error paths**.

## 2. Why is error handling directly tied to injection?

A feature can use safe APIs on the normal path yet introduce injection when handling errors:

```javascript
// UNSAFE: the error path passes an untrusted value into HTML.
app.get("/search", (req, res) => {
  const sort = req.query.sort;
  if (!["recent", "popular"].includes(sort)) {
    return res.status(400).type("html").send(
      "<p>Invalid sort: " + sort + "</p>"
    );
  }
  res.json({ items: [] });
});
```

Input was **rejected by the validator**, yet still entered the browser's HTML interpreter. Other paths include:

- SQL driver exceptions containing queries and bind values; API returns raw `err.message`.
- Template compiler errors printing user-supplied template names/source snippets.
- Shell subprocess stderr concatenated into HTML errors/logs/tickets.
- JSON parser errors echoing partial bodies containing tokens/PII.
- Another service returning an HTML error page that the frontend assigns to `innerHTML`.
- An incident-remediation bot reading logs with prompt injection and executing tool actions.

**A validation exception does not erase the untrusted nature of data.** Error paths must be reviewed as independent source→sink paths.

## 3. Threat model: what can an attacker influence?

Untrusted sources can enter exceptions/errors from many places:

| Source | Example | Risk area |
| --- | --- | --- |
| URL/query/path | `sort`, `search`, `next` | Echo, redirect, template |
| JSON/form fields | Username, filter, nested object | Validation errors, logs |
| Headers/cookies | User-Agent, Referer, client request ID | Error headers, logs |
| File upload | Filename, MIME, file content | Paths, parsers, downloads |
| Webhook/external API | Error text/body from external services | Retries, log viewers |
| Database | Previously stored user records, DB errors | Stored error echoes |
| SQL/NoSQL filters | Query values/operator objects | Driver exceptions |
| LDAP/XPath/template | Filter/expression source | Parser errors, SSTI |
| OS process | Arguments/stdout/stderr | Command text, error pages |
| AI/retrieved content | External prompts/tool outputs | Tool and incident workflows |

An attacker does not need to control an entire exception to cause harm: **even a fragment of a message, filename, field name, or stack context** reaching an unsafe sink suffices.

## 4. From input to the framework default handler

```mermaid
flowchart TD
    A[Untrusted request] --> B[Gateway / proxy]
    B --> C[Framework parser and middleware]
    C --> D[AuthN / AuthZ / validation]
    D --> E[Application and downstream]
    C --> F[Framework error path]
    D --> F
    E --> F
    F --> G{Public response serialization}
    G --> H[JSON / Problem Details]
    G --> I[HTML error page]
    G --> J[Proxy-generated error]
    F --> K[Internal logs / traces]
    H --> L[Browser or API consumer]
    I --> L
    J --> L
    K --> M[SIEM / dashboard / ticket]
    N[Safe schema + policy + response headers] --> G
    O[Redaction + ACL + retention] --> K
```

A complete review must determine **whether the framework receives the exception**, which middleware runs, and whether a proxy replaces the response with its own error page.

## 5. Splitting errors into two independent contracts

### Public error contract

Callers need to know how the request failed and whether to retry or fix input. Responses may include:

```json
{
  "code": "INVALID_SORT",
  "message": "Tham số sắp xếp không hợp lệ.",
  "requestId": "req-481"
}
```

Public responses should include:

- Appropriate HTTP status.
- Stable application-owned error code.
- Neutral message, optionally localized.
- Field/rule identifier **chosen from schema**, never echoing raw values.
- Opaque request ID for support correlation.
- Zero tracebacks, queries, internal object states, secrets, or stacks.

### Internal diagnostic contract

```json
{
  "event_type": "api.request_rejected",
  "error_code": "INVALID_SORT",
  "route_id": "GET /api/invoices",
  "request_id": "req-481",
  "service_id": "billing-api",
  "outcome": "rejected",
  "field_code": "sort"
}
```

Internal logs can include duration, safe operation IDs, and dependency/error classes; yet **never log raw request bodies, Authorization headers, SQL bind values, or `exception.message` by default**.

**Public minimality and internal observability must coexist** rather than using one `err.toString()` string for both.

## 6. Classifying HTTP statuses and security semantics

| Status | Common case | Notes |
| --- | --- | --- |
| 400 | Malformed JSON or request | Never echo raw parser fragments |
| 401 | Unauthenticated or invalid credential | Never disclose tokens/passwords |
| 403 | Authenticated but unauthorized | Do not leak out-of-scope resources |
| 404 | Not found, or hiding existence per policy | Watch 403/404 differences carefully |
| 405 | Unsupported method | Avoid stack/debug pages |
| 409 | Business contract conflict/duplicate | Do not leak other tenants' identities |
| 413 | Oversized HTTP body/file | Reject before unbounded buffering |
| 415 | Unsupported Content-Type | Clear parser/decoder policy |
| 422 | Body parses yet violates semantic schema | Never echo raw field values |
| 429 | Rate/quota limit | Bound log amplification |
| 500 | Unexpected internal error | Generic public response; schema-driven log |
| 502 | Gateway received invalid upstream response | Avoid leaking raw upstream errors |
| 503 | Service/dependency unavailable | Appropriate retry policy |
| 504 | Upstream timeout | Never attach raw URLs/headers |

Examples are not a mandatory mapping standard. **Choose according to the actual API contract, framework, and gateway.** Notably, FastAPI validation errors commonly return 422 by default whereas other frameworks return 400.

### Anti-pattern: “Every error returns 200”

```json
{"success":false,"error":"Database failed"}
```

with HTTP 200 breaks client semantics, retry policies, monitoring, and caching. Some specialized protocols envelope errors inside 200 per spec, yet never apply that pattern arbitrarily to REST APIs.

## 7. Distinguishing expected errors from unexpected exceptions

**Expected/domain errors:**

- Schema validation failures.
- Not found, permission denied.
- Duplicate business key.
- Rate limits, unsupported media types.
- Quota/replay limits.

**Unexpected/internal errors:**

- Null pointer bugs or invariant violations.
- DB connection failures, timeouts.
- Internal template compilation failures.
- Process/tool runner crashes.
- Dependency failures or data store corruption.

Design typed errors with **server-owned public codes/statuses**; never let clients supply `status=500`, `code=ADMIN_APPROVED`, or `severity=critical`.

Note: **Not every DB unique constraint error is a 409**; map to a domain conflict only after verifying the exact constraint/operation and ensuring it leaks no unauthorized data existence.

## 8. Exception messages are not public API data

`err.message` or `str(exception)` can contain:

- SQL query text and parameter values.
- Table/column names, stack paths, hostnames.
- Internal HTTP URLs with credentials.
- Raw JSON/XML/LDAP/XPath snippets.
- File paths/permissions.
- Full command arguments and stdout/stderr.
- Template source expressions and helper names.
- Validation input values containing PII.
- Secrets or request headers attached to exceptions by libraries.

Therefore:

```javascript
// UNSAFE:
res.status(500).json({ error: err.message, stack: err.stack });
```

Instead:

```javascript
// For unclassified internal errors:
res.status(500).json({
  code: "INTERNAL_ERROR",
  requestId: context.requestId
});
```

**Never serialize raw error objects**, because library/framework serializers can emit unpredictable fields.

## 9. Development vs production: debug defaults and environment drift

In development, frameworks often provide highly detailed error displays to aid debugging. Production must treat **debug pages, traceback endpoints, server headers, and log verbosity** as part of the threat model.

Differences to check:

- `DEBUG=true` or equivalents.
- Developer exception pages / traceback overlays.
- Verbose error serializers.
- SQL/ORM debug logging and bind parameters.
- Source maps/public stack frames.
- Web framework development servers.
- Hot reload/HMR/debug endpoints.
- Misconfigured environment variables.
- Proxy/gateway “friendly error pages” replacing backend responses.
- Pre-app-middleware errors (TLS, body parser, load balancer).

**Never assume an environment named “production” turns on all protections automatically.** Verify empirically via integration tests on the built deployment configuration.

## 10. Fallbacks when an error handler throws

An error inside the error handler itself can occur when:

- Loggers/serializers encounter circular objects or unexpected types.
- The database is down yet the handler queries the DB to translate errors.
- An error-page template fails to compile.
- Correlation context is missing.
- I18n/message formatters throw.
- Audit logging is unavailable.

**Public fallback responses should be minimal and independent of the failed resource.** Prefer literal codes/messages and already-created request IDs rather than querying template DBs, external services, or reflecting on exception objects in fallbacks.

If an error occurs after the response has started, **you cannot safely emit a fresh complete JSON response**. Middleware must check `headersSent`/connection state and let the framework handle it per contract.

## 11. Error-handling boundaries: parser, framework, route, worker, proxy

| Origin | Example | Who handles? |
| --- | --- | --- |
| Reverse proxy | Body limit, upstream unavailable | Proxy/gateway policy |
| HTTP parser | Invalid headers, malformed request line | HTTP server, possibly before app |
| Body parser | Invalid JSON, oversized payload | Middleware/framework |
| Auth middleware | Invalid token, missing permission | Auth exception/filter |
| Validation | Wrong type, field too long | Framework validator/route |
| Domain handler | Not found/conflict | Typed domain error mapping |
| SQL/NoSQL | Constraint/timeout/driver error | Service adapter → central handler |
| OS process | Timeout/exit code/stderr | Tool runner with typed result |
| HTML/template | Render exception | Template layer/error fallback |
| Async worker | Queue/job failure | Worker retry/DLQ + audit |
| Streaming response | Exception after headers/chunks | Stream close/error protocol |
| Browser UI | Fetch failure/invalid JSON | Client error boundary |
| AI tool | Tool denied/unavailable | Backend authorization + tool status |

**Registering one app-level error handler does not guarantee all error sources pass through it.** Requests blocked at the gateway or container/proxy faults may never reach the application.

## 12. Content-Type and output context of error responses

A value safe under JSON serialization can be dangerous when concatenated into HTML:

```javascript
res.status(400).json({ code: "INVALID_REQUEST" });
```

Compared with:

```javascript
res.status(400).type("html").send(
  "<p>Invalid: " + req.query.value + "</p>"
);
```

Focus on:

- Fixed error response media types per API contract.
- Response headers never receiving raw untrusted values.
- HTML error pages using trusted templates + autoescaping.
- Clients never calling `innerHTML` to render API error `message`s.
- When serving both HTML and JSON, each renderer protects its own context.
- Never rely on `X-Content-Type-Options: nosniff` as a substitute for contextual encoding.
- JSON/HTML embedded inside `<script>` needs HTML-aware serialization.

**Encoding is meaningful only when you know the exact final interpreter.**

## 13. HTTP Problem Details: schema and limits

Some frameworks support **Problem Details for HTTP APIs** (RFC 9457), commonly using `application/problem+json`:

```json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "Yêu cầu không hợp lệ.",
  "instance": "/errors/req-481"
}
```

This is merely **one contract format**, not mandatory. `instance`, if included, should be server-controlled and omit raw URLs/queries with tokens. `detail` is public text, not a dumping ground for `exception.message`.

Distinguish:

- `type` identifies the problem category per policy.
- `title` is a short phrase revealing no internals.
- `status` reflects the real HTTP status.
- `detail` contains safe information only.
- `instance`/`requestId` serves correlation, not authorization.
- Extension fields use a fixed schema; never embed raw requests or stacks.

**Using a clean JSON standard does not prevent leaks** if fields are populated from raw exceptions.

## 14. Preventing disclosure of unauthorized identity/tenant existence

Error responses sometimes reveal resource existence:

```text
GET /tenants/B/invoices/123
→ "Invoice 123 exists but belongs to tenant B"
```

Even without XSS, this can be **information disclosure**. Review:

1. Principal/tenant comes from AuthN context.
2. Object-level AuthZ runs before disclosing metadata.
3. 403/404 statuses follow a consistent existence-hiding policy.
4. Never return raw SQL constraint messages exposing existing emails or usernames unless required.
5. Never put another tenant's resource names/owners/scopes into tenant-visible logs.
6. Ensure timing/status/body differences do not leak sensitive data beyond contract.

**Returning errors properly is part of access protection, not just JSON formatting.**

## 15. Correlation IDs: sufficient for investigation, never secrets or authority

A response:

```json
{"code":"INTERNAL_ERROR","requestId":"req-481"}
```

lets users supply an ID when reporting issues. Requirements:

- Issued or validated in format/provenance by server/trusted gateway.
- Bounded length and character set.
- Never used as a bearer token to read raw logs/data.
- Never log raw untrusted `X-Request-ID` headers as privileged identity.
- Prevent attackers from forging IDs to entangle logs across requests.
- Correlate across queues/workers using verified job/event IDs.
- Logs may record the ID without copying raw request bodies.

You do not need to mint UUIDs in every service if trusted tracing already exists; **choose one canonical source and preserve the trust boundary**.

## 16. Express: default error handler and middleware ordering

Express receives errors via `next(err)` or route/middleware exceptions per version semantics. **Express 5 automatically forwards rejected promises from async handlers to the error pipeline; Express 4 lacks that guarantee for async route Promises**, requiring `next(err)`/wrappers or helper libraries.

Key points:

1. Error handlers have a **four-parameter** signature `(err, req, res, next)`.
2. Register after body parsers and protected routes.
3. Parser errors can occur **before any route matches**.
4. When `res.headersSent` is true, never write a new status/body; delegate per contract.
5. Gateway or HTTP server errors can occur before Express runs.
6. Default handlers and verbose output depend on version/mode; test the production build rather than assuming from dev behavior.
7. Never put `err.stack`/`err.message` or raw `req.body` into error responses.

### Express pattern with classification and minimal public response

```javascript
import express from "express";
import { randomUUID } from "node:crypto";

const app = express();

app.use((req, res, next) => {
  req.requestId = randomUUID();
  res.setHeader("X-Request-Id", req.requestId);
  next();
});

app.use(express.json({ limit: "16kb" }));

app.post("/api/notes", (_req, res) => {
  res.status(201).json({ code: "CREATED" });
});

app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);

  const oversized = err?.type === "entity.too.large";
  const badJson = err?.type === "entity.parse.failed";

  const status = oversized ? 413 : badJson ? 400 : 500;
  const code = oversized ? "BODY_TOO_LARGE"
    : badJson ? "INVALID_JSON" : "INTERNAL_ERROR";

  // Log only code-controlled metadata.
  console.warn(JSON.stringify({
    event_type: "api.request_failed",
    error_code: code,
    status,
    request_id: req.requestId,
    route_id: req.route?.path ?? "unmatched"
  }));

  res.status(status).json({
    code,
    requestId: req.requestId
  });
});
```

**Example limitations:** Not a complete production app; still needs AuthN/AuthZ, schema validation, rate limits, a structured logger, 404 handling, tests, and version-appropriate async error plumbing. `console.warn` only illustrates event shape and may not fit every logging pipeline.

### Never log raw parser errors

A body parser error may carry `body`/`message` containing input. Never forward the raw `err` object to loggers or clients out of habit.

## 17. Express: 404 is not a 500 exception

An unmatched route is normally **not found**, and does not automatically enter the exception error handler.

```javascript
// Place after routes and before the error handler.
app.use((req, res) => {
  res.status(404).json({
    code: "NOT_FOUND",
    requestId: req.requestId
  });
});
```

**Note:** If adding this to the section 16 app, place it **before** the error handler middleware and **after** all routes. Never call `next()` after sending a response.

A default HTML 404 page or message can reflect the URL path. For APIs, a consistent JSON schema prevents clients from unexpectedly receiving HTML.

However, a `404` emitted by **business AuthZ** may intentionally hide object existence; never blindly replace all 404s with `403` in a global handler when policy hides resource existence.

## 18. Express async routes: Promise rejection pitfalls

Unsafe in Express 4 deployments lacking error forwarding:

```javascript
app.get("/api/items", async (_req, res) => {
  const items = await repository.list(); // May reject.
  res.json({ items });
});
```

In Express 5, rejected promises route to the error pipeline; in Express 4, apps need explicit forwarding/wrappers. Illustrative wrapper:

```javascript
const asyncHandler = fn => (req, res, next) => {
  Promise.resolve(fn(req, res, next)).catch(next);
};

app.get("/api/items", asyncHandler(async (_req, res) => {
  const items = await repository.list();
  res.json({ items });
}));
```

**Never wrap a Promise and keep writing a response after `next(err)`**; return immediately on error. Express 5 may not require this wrapper, so check your version and middleware stack beforehand.

Testing async errors matters more than “spotting `try/catch` in routes” because code may contain callbacks, timers, or worker jobs outside the framework's Promise chain.

## 19. Fastify: error handler, validation, and reply serialization

Fastify provides `setErrorHandler`, route schema validation, and reply lifecycle hooks per version/config. Never assume clients always see one JSON error shape when plugins are added.

Simple template:

```javascript
import Fastify from "fastify";

const app = Fastify({ logger: true });

app.setErrorHandler((error, request, reply) => {
  const validationFailure = Array.isArray(error.validation);
  const knownErrors = new Map([
    [400, "INVALID_REQUEST"],
    [401, "UNAUTHENTICATED"],
    [403, "FORBIDDEN"],
    [404, "NOT_FOUND"],
    [405, "METHOD_NOT_ALLOWED"],
    [409, "CONFLICT"],
    [413, "BODY_TOO_LARGE"],
    [415, "UNSUPPORTED_MEDIA_TYPE"],
    [422, "INVALID_INPUT"],
    [429, "RATE_LIMITED"]
  ]);
  const candidate = error.statusCode;
  const status = validationFailure ? 400
    : knownErrors.has(candidate) ? candidate : 500;
  const code = validationFailure
    ? "INVALID_REQUEST" : knownErrors.get(status) ?? "INTERNAL_ERROR";

  request.log.warn({
    event_type: "api.error_response",
    error_code: code,
    status,
    request_id: request.id
  }, "Request failed");

  reply.code(status).type("application/json").send({
    code,
    requestId: request.id
  });
});

app.setNotFoundHandler((request, reply) => {
  reply.code(404).send({
    code: "NOT_FOUND",
    requestId: request.id
  });
});
```

This template accepts only a **classified list of HTTP statuses** and falls back to 500 for unknown errors. Production must still map **by trusted error types/codes**, never trusting `statusCode` from client-supplied objects; add domain codes, request identity, and plugin behaviors for AuthN/AuthZ/body parsing.

Fastify uses serializers and plugins to log requests/errors. Review which fields are logged automatically (headers/body/error cause) and redaction settings. If `request.id` uses a header per config, verify provenance.

## 20. NestJS: exception filters and validation messages

NestJS provides `HttpException` and exception filters. Unhandled exceptions map to internal responses, while HTTP exceptions can carry bodies shaped by developer-supplied data.

Illustrative filter for unexpected errors:

```typescript
import {
  ArgumentsHost,
  Catch,
  ExceptionFilter,
  HttpException,
  HttpStatus,
} from "@nestjs/common";
import { Request, Response } from "express";

@Catch()
export class SafeExceptionFilter implements ExceptionFilter {
  catch(exception: unknown, host: ArgumentsHost) {
    const ctx = host.switchToHttp();
    const request = ctx.getRequest<Request>();
    const response = ctx.getResponse<Response>();

    // Take status only from known framework exception types.
    const isHttp = exception instanceof HttpException;
    const status = isHttp
      ? exception.getStatus()
      : HttpStatus.INTERNAL_SERVER_ERROR;

    const codes: Record<number, string> = {
      400: "INVALID_REQUEST",
      401: "UNAUTHENTICATED",
      403: "FORBIDDEN",
      404: "NOT_FOUND",
      409: "CONFLICT",
      413: "BODY_TOO_LARGE",
      422: "INVALID_INPUT",
      429: "RATE_LIMITED",
    };

    const code = codes[status] ?? "INTERNAL_ERROR";

    // Never return exception.getResponse() or exception.message
    // without a reviewed public error schema.
    const requestId = (
      request as Request & { requestId?: string }
    ).requestId;

    response.status(status).json({ code, requestId: requestId ?? null });
  }
}
```

**Deployment prerequisite:** `requestId` in this sample must be minted and attached by **trusted middleware/trace providers**, never read directly from a raw client header. The example emphasizes not copying raw `exception.getResponse()`; it still omits logging, AuthN/AuthZ, and handling `headersSent`/streaming per actual adapter.

### ValidationPipe and error metadata

`ValidationPipe`/DTO decorators can emit messages containing field names/constraints or developer-supplied details. Review:

- Are raw `value`/`input` contents included in responses?
- Do custom validators embed input into messages?
- Are nested schemas/internal class names exposed?
- Do transform/whitelisting options align with policy?
- Is the HTTP adapter Express or Fastify? Does the filter match the adapter?

**Never classify all framework errors as “safe” solely because the response code is 400.**

## 21. Next.js and SSR: route/API errors differ from UI error boundaries

In a Next.js application:

- Server route handlers can return typed JSON errors.
- React error boundaries display fallback UI when rendering fails.
- Server rendering, route transitions, and client hydration have separate error paths.
- Development tooling can show stacks/overlays unlike production.
- Edge/runtime adapters/proxies can emit error responses before handlers.

Illustrative route handler:

```typescript
import { NextResponse } from "next/server";

export async function GET() {
  try {
    return NextResponse.json({ items: [] });
  } catch (_error) {
    return NextResponse.json(
      { code: "INTERNAL_ERROR" },
      { status: 500 }
    );
  }
}
```

**This example intentionally illustrates only the response contract**, without actual throwing logic, logging, or request IDs. In production:

1. Verify what error pages and `error.tsx`/boundaries actually render.
2. Never pass raw API error HTML to `dangerouslySetInnerHTML`.
3. Never embed `error.message` into SSR HTML initial state.
4. Never leak stacks/source maps/server environment variables.
5. Handle errors across data fetching, server actions, streaming, and client components per mode/runtime.
6. Test error pages using the production build, not by inferring from dev overlays.

## 22. Django: `DEBUG` and error templates

In Django, `DEBUG` controls how exceptions are presented. **Production must set `DEBUG=False`** and never expose technical traceback pages. Settings like `ALLOWED_HOSTS`, logging, and error templates must be reviewed against real deployment.

Check:

- Custom `handler400`/`handler403`/`handler404`/`handler500` if present.
- If using fallback HTML error templates, do they autoescape and avoid injecting raw URLs/exception objects?
- Does the error view touch a failing DB/cache?
- Do form validation errors echo sensitive raw values?
- Does exception logging email/report request headers/bodies or sensitive settings?
- Do security middleware/custom filters run on error responses?
- Do `DEBUG_PROPAGATE_EXCEPTIONS`/test settings or ASGI/WSGI servers alter expected outputs?

Minimal error view:

```python
# views.py
from django.http import JsonResponse

def api_server_error(request):
    request_id = getattr(request, "request_id", None)
    return JsonResponse(
        {"code": "INTERNAL_ERROR", "requestId": request_id},
        status=500,
    )
```

This function serves as a handler/route in URL configuration without automatically covering every error. If wired as Django's `handler500`, verify its signature and middleware/context for your framework version. `request_id` must come from trusted middleware.

**Never assume a custom 500 handler runs under `DEBUG=True` in dev/test environments.**

## 23. Django REST Framework: exception handlers and serialized field errors

Django REST Framework (DRF) provides `APIException`, validation exceptions, and a handler hook. Custom error serializers should classify expected errors without sending raw validation values or internal exception details.

```python
# api_errors.py
from rest_framework.views import exception_handler as default_handler

PUBLIC_CODES = {
    400: "INVALID_REQUEST",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    415: "UNSUPPORTED_MEDIA_TYPE",
    429: "RATE_LIMITED",
}

def safe_exception_handler(exc, context):
    response = default_handler(exc, context)
    if response is None:
        # Let framework/server handle unexpected exceptions
        # per configured and tested 500 policy.
        return None

    response.data = {
        "code": PUBLIC_CODES.get(
            response.status_code, "REQUEST_ERROR"
        )
    }
    return response
```

### Additional review items

- DRF authentication errors may be 401 or 403 depending on authentication scheme/challenge.
- Field-level validation errors may need to name invalid fields; emit only field names/rule codes from the **server-defined schema**, never raw offending values.
- Custom exception handlers do not intercept errors thrown by middleware/gateways before the DRF view.
- Returning `None` leaves the exception unhandled by DRF; production settings/servers may log/display differently from development.
- Never pass `response.data` of an unclassified exception straight into the public body.

**The goal is not erasing all field-validation detail**, but keeping a safe, informative public contract without leaking user-specific sensitive content.

## 24. Flask/Werkzeug: HTTPException vs unexpected errors

Flask supports `@app.errorhandler` by status or exception class. A pitfall is catching `Exception` and always returning 500, accidentally turning 404, 405, and 413 into 500.

Distinguishing example:

```python
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

app = Flask(__name__)

@app.errorhandler(Exception)
def safe_errors(exc):
    if isinstance(exc, HTTPException):
        status = exc.code or 500
        codes = {
            400: "BAD_REQUEST",
            401: "UNAUTHENTICATED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            413: "BODY_TOO_LARGE",
            415: "UNSUPPORTED_MEDIA_TYPE",
            429: "RATE_LIMITED",
        }
        code = codes.get(status, "REQUEST_ERROR")
        # Preserve HTTP-specific headers such as Allow,
        # WWW-Authenticate, Retry-After when needed.
        response = exc.get_response()
        public = jsonify({"code": code})
        response.set_data(public.get_data())
        response.content_type = public.content_type
        return response

    # Never expose str(exc) or traceback.
    return jsonify({"code": "INTERNAL_ERROR"}), 500
```

**Note:** Production requires controlled internal logging, request IDs, authentication context, and testing `HTTPException` headers (`Allow`, `WWW-Authenticate`, `Retry-After`) per contract. Using `exc.get_response()` preserves framework-supplied metadata/headers before swapping the public body; it is not yet a complete error architecture.

Above all, never expose the Werkzeug interactive debugger or development server publicly. Verify `DEBUG`, `TESTING`, and `PROPAGATE_EXCEPTIONS` per environment.

## 25. FastAPI: validation errors, HTTPException, and exception handlers

FastAPI/Starlette includes default exception handlers and distinguishes request validation from `HTTPException`/500. Depending on framework and model settings, validation error details can echo input content. **Never emit `exc.errors()` verbatim** when policy forbids echoing raw field values.

Template for validation failures:

```python
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI()

@app.exception_handler(RequestValidationError)
async def invalid_request(
    request: Request, exc: RequestValidationError
):
    # Never send exc.errors() or exc.body as they may contain
    # user input, PII, identifiers, and parser details.
    return JSONResponse(
        status_code=422,
        content={"code": "INVALID_REQUEST"},
    )
```

Template for unexpected errors:

```python
from fastapi.responses import JSONResponse

@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR"},
    )
```

**Condition:** The runtime/server may still log exceptions separately, especially in debug mode or the ASGI server; inspect telemetry, not only the handler body. `RequestValidationError` stays 422 in the sample contract, though a system may choose 400 with corresponding tests. Preserve 401/403/404/429 statuses from `HTTPException`.

### Errors from request paths or dependencies

FastAPI dependencies can raise `HTTPException` before the endpoint runs. Review dependency chains, global exception handlers, mounted apps, and CORS/error middleware behavior. **Never test only the endpoint body**, because many errors occur during routing, body parsing, or dependency resolution.

## 26. Starlette/ASGI: middleware ordering and rethrow behavior

In ASGI stacks, distinguish:

- Errors classified as HTTP exceptions.
- Unexpected errors entering the server error pipeline.
- Middleware executing before handlers.
- Streaming responses that already sent headers/bodies.
- Exceptions from post-response background tasks.

Misordered custom error middleware can:

- Miss errors thrown outside its scope.
- Return a response bypassing CORS/security headers.
- Log the same error twice.
- Swallow cancellations/timeouts.
- Drop headers or return JSON with the wrong content type.

**Never swallow `CancelledError`/cancellation signals and treat them as ordinary 500s** in async systems. Let the framework/runtime handle cancellations per contract, release resources, and avoid uncontrolled retries.

Test with both `TestClient` and **an ASGI server environment close to production**; test clients often re-raise server exceptions by default, hiding 500 responses unless configured appropriately.

## 27. Python logging: tracebacks do not belong in every 4xx log

```python
import logging

logger = logging.getLogger("app")

def log_validation_failure(request_id: str, field_code: str):
    allowed = {"sort", "page", "limit"}
    field = field_code if field_code in allowed else "unknown"
    logger.warning(
        "Request validation rejected",
        extra={
            "event_type": "api.validation_failed",
            "error_code": "INVALID_INPUT",
            "field_code": field,
            "request_id": request_id,
        },
    )
```

**Actual formatter/handler configs decide which fields are emitted**; standard-library `logging` does not serialize `extra` to JSON automatically. If JSON logs are needed, use a structured formatter with an allowlist.

Avoid:

```python
logger.exception("Validation failed for %s", request.body)
```

`logger.exception` attaches tracebacks, and `request.body` may contain PII/secrets. For expected 4xx responses, reason codes and request IDs suffice, paired with flood rate/sampling controls.

**Never record every 4xx as an internal 500**: it inflates costs and causes alert fatigue.

## 28. Python error responses and Unicode/content negotiation

A JSON-returning handler can accidentally:

- Convert an error object via `str(exc)` containing sensitive data.
- Run an HTML template for browser `Accept: text/html`.
- Emit ASCII-escaped JSON that the frontend decodes and inserts into raw DOM.
- Fall back to HTML 500 when JSON serialization fails.
- Set wrong Content-Types or cache headers.
- Drop correlation IDs when another path handles the error.

Test with:

```text
Accept: application/json
Accept: text/html
Accept: */*
Content-Type: application/json
Malformed JSON, invalid UTF-8, unsupported content type
```

**Never assume every `Accept` variant receives JSON** if the app serves both HTML/UI and JSON APIs. Maintain a **consistent contract per route/media type**; HTML error pages must still autoescape data.

## 29. Java/Spring Boot: Error MVC, BasicErrorController, and environments

Spring Boot has an error ecosystem spanning servlet error dispatch, `/error`, `ErrorAttributes`, and handler/controller advice. **Returned fields, statuses, HTML/JSON views, and stack/message exposure vary by version, configuration, and content negotiation.**

Review:

- `server.error.include-message` / `include-stacktrace` / `include-exception` and version-equivalent properties.
- Development HTML/Whitelabel Error Page or custom `error.html`.
- Whether `@ControllerAdvice` and `@RestControllerAdvice` intercept the intended exceptions.
- Whether `ResponseStatusException`/`@ResponseStatus` emit out-of-contract bodies/descriptions.
- Whether security filter chain/AuthZ errors go through `@ExceptionHandler` or dedicated `AuthenticationEntryPoint`/`AccessDeniedHandler`.
- Differences between Spring MVC and WebFlux exception paths.
- Whether logs/Actuator/tracing capture sensitive content.
- Whether reverse proxies override 5xx responses.

**Never fix errors merely by disabling the Whitelabel page.** Verify public bodies, headers, statuses, stack traces, and logs in production.

## 30. Spring MVC: `@RestControllerAdvice` with stable public responses

Example for unexpected errors:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.Map;

@RestControllerAdvice
public final class ApiErrors {
    @ExceptionHandler(IllegalStateException.class)
    public ResponseEntity<Map<String, String>> onInternalError(
        IllegalStateException ex
    ) {
        // Never emit ex.getMessage() or stack in public APIs.
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(Map.of("code", "INTERNAL_ERROR"));
    }
}
```

**This example catches only one exception type**, not a complete handler. In production:

- Use typed domain exceptions rather than treating every `IllegalStateException` as internal.
- Add dedicated handlers for `MethodArgumentNotValidException`, invalid JSON, method errors, constraints/missing resources.
- Preserve statuses/headers of expected HTTP errors.
- Configure per actual Spring/Spring Boot version.
- Never return raw `BindingResult` when it contains rejected values/PII.
- Use server-side structured logging and request IDs from trusted context.

Consider Problem Details/`ProblemDetail` if used by the project, yet **never copy raw exception messages into `detail`**.

## 31. Spring Security: 401/403 can bypass controller advice

A dangerous assumption is that `@RestControllerAdvice` catches **all** authentication/authorization errors. In many Spring Security setups, filter-chain errors are handled by `AuthenticationEntryPoint`, `AccessDeniedHandler`, and dedicated filters.

Review:

- HTTP 401/403 statuses match scheme and domain contract.
- `WWW-Authenticate` is preserved when required by protocol.
- No raw credentials, tokens, session data, or debug stacks returned.
- No resource existence/owner leaks outside object-level AuthZ.
- CORS/security headers and cache policies align with the public API.
- Error logs never print the full `Authorization` header.
- Integration tests traverse the real MVC/WebFlux and security filter chain, not controller-only tests.

**Integration tests must pass through authentication/security middleware**, as controller-only tests miss real error paths.

## 32. Spring validation: never serialize full BindingResult

Validation objects can hold field paths, rejected values, conversion exceptions, class names, and developer-written messages. Thus:

```java
// DO NOT if the public body receives raw BindingResult:
return ResponseEntity.badRequest().body(bindingResult);
```

A safe response carries only schema/server-controlled fields:

```java
return ResponseEntity.badRequest().body(
    Map.of("code", "INVALID_REQUEST", "field", "email")
);
```

Here `email` is a schema constant. For dynamic JSON keys, never copy arbitrary field names or rejected values into responses without data classification.

Similarly, ORM/database errors should map **known constraint names** to business codes without leaking underlying queries/PII or unauthorized record existence.

## 33. ASP.NET Core: DeveloperExceptionPage and ExceptionHandler

ASP.NET Core separates development error pages from production exception handlers by hosting environment. Illustrative code:

```csharp
var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseDeveloperExceptionPage();
}
else
{
    app.UseExceptionHandler(errorApp =>
    {
        errorApp.Run(async context =>
        {
            context.Response.StatusCode = 500;
            context.Response.ContentType = "application/json";
            await context.Response.WriteAsJsonAsync(
                new { code = "INTERNAL_ERROR" }
            );
        });
    });
}

app.MapGet("/health", () => Results.Ok(new { ok = true }));
app.Run();
```

This is a **blueprint**, not a complete production middleware stack. When applying it:

1. Never expose Developer Exception Page on public environments.
2. Check `UseExceptionHandler`, `IExceptionHandler`, and `UseStatusCodePages` per **version**, as scopes and behaviors differ.
3. Never send `exception.ToString()`/stacks or raw requests in responses.
4. Never attempt writing JSON after the response has started.
5. Verify authentication, authorization, CORS, and security headers in actual middleware order.
6. Log structured internal error metadata with a trusted request ID.
7. Test `Accept` negotiation and Problem Details if supported.
8. Never let `X-Debug: true` or query flags from clients enable developer errors.

## 34. ASP.NET Core: Problem Details and validation

Illustrative Problem Details body:

```json
{
  "type": "https://example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "Một hoặc nhiều trường không hợp lệ."
}
```

The framework can enable `AddProblemDetails`/`IProblemDetailsService` depending on version. Verify the real setup.

Public `ProblemDetails`:

- `Type` and `Title` should come from a code-owned registry.
- `Detail` must not blindly receive `exception.Message`.
- `Instance` must not be a full request URL containing query secrets.
- `Extensions` must use a reviewed schema without raw bodies or stacks.
- Validation fields are schema names, never arbitrary user keys.
- Access rights must still be checked before disclosing resource info.

**Problem Details is just a response structure standard, not a security filter.**

## 35. Go net/http: typed errors and response writers

Go `net/http` has no default framework exception filter. Handlers should classify errors before writing responses.

```go
package api

import (
    "errors"
    "net/http"
)

var ErrNotFound = errors.New("resource not found")
var ErrNotAllowed = errors.New("access denied")

type AppHandler func(http.ResponseWriter, *http.Request) error

func WithErrors(next AppHandler) http.HandlerFunc {
    return func(w http.ResponseWriter, r *http.Request) {
        err := next(w, r)
        if err == nil {
            return
        }
        switch {
        case errors.Is(err, ErrNotFound):
            http.Error(w, "NOT_FOUND", http.StatusNotFound)
        case errors.Is(err, ErrNotAllowed):
            http.Error(w, "FORBIDDEN", http.StatusForbidden)
        default:
            http.Error(w, "INTERNAL_ERROR",
                http.StatusInternalServerError)
        }
    }
}
```

**Mandatory wrapper contract:** `next` must not write headers/body before returning an error. Once the response commits, `http.Error` cannot change the status; handle streaming separately or compute results before writing. `http.Error` emits plain text, so JSON APIs should use a JSON error writer.

## 36. Go: JSON error writer must serialize before committing

Example helper building JSON via `encoding/json`:

```go
package api

import (
    "encoding/json"
    "net/http"
)

type PublicError struct {
    Code string `json:"code"`
}

func WritePublicError(
    w http.ResponseWriter,
    status int,
    code string,
) {
    // status/code already come from trusted error classification.
    body, err := json.Marshal(PublicError{Code: code})
    if err != nil {
        status = http.StatusInternalServerError
        body = []byte("{\"code\":\"INTERNAL_ERROR\"}")
    }

    w.Header().Set("Content-Type", "application/json")
    w.Header().Set("Cache-Control", "no-store")
    w.WriteHeader(status)
    _, _ = w.Write(body)
}
```

Call `json.Marshal` before `WriteHeader` so serialization errors do not commit partial JSON responses. `code` must come from constants/enums; the helper **does not validate the origin of `code`/`status`**. Real projects should add typed errors, request IDs, middleware/rate controls, and logging.

## 37. Go panic/recover: do not hide logic bugs

`recover` middleware can contain panic blast radius in HTTP servers, yet should never:

- Print raw request bodies/tokens into public responses or logs.
- Return `fmt.Sprint(recoveredValue)` to clients.
- Assume the response has not yet started.
- Silently keep running with corrupted state.
- Suppress monitoring/incident tracking.

Test panics occurring **both before and after the first response write**. Pair with process restarts, redacted stack logging, and root-cause fixes.

**Recover contains failure boundaries; it does not fix injection or null-pointer root causes.**

## 38. Ruby on Rails and Laravel: version-dependent debug/renderers

### Rails

Check:

- Detailed exception pages in development.
- `consider_all_requests_local` and version-specific debug settings.
- Middleware exception handling vs controller `rescue_from`.
- ActiveRecord errors and bind parameter logging.
- JSON/HTML errors per request/content negotiation.
- Templates with `raw`/`html_safe` or unsafe rendering.
- 404/500 through proxy/Nginx.

```ruby
class ApplicationController < ActionController::Base
  rescue_from ActiveRecord::RecordNotFound do
    render json: { code: "NOT_FOUND" }, status: :not_found
  end
end
```

**Never rescue every `StandardError` and return 404 or 200**: wrong semantics and harmful operationally. Pre-controller exceptions also bypass `rescue_from`.

### Laravel/PHP

Review:

- `APP_DEBUG`/trusted production configuration.
- Exception `render`/`report` callbacks or handler APIs per version.
- `Accept` negotiation, API JSON vs HTML pages.
- Do validation messages echo raw field values?
- Do SQL connection strings, bind parameters, or internal paths appear in errors?
- Blade `{{ ... }}` escaped output vs raw `{!! ... !!}`.
- Queue jobs/DLQ/worker failures and retry policies.

**Disabling debug does not fix custom handlers that reflect data into HTML.**

## 39. Reverse proxies, ingress, and gateways have their own error defaults

A request may be blocked **before the framework ever sees it**:

- Malformed or oversized HTTP request line/headers.
- Body exceeding proxy cap.
- WAF rule block.
- API gateway AuthN/authorization failure.
- Rate limits and timeouts.
- Upstream service unreachable, unhealthy, bad gateway.
- CDN-generated error pages.

When that happens, custom Express, Django, Spring, or ASP.NET Core handlers **never run**.

| Layer | Typical error | Path to test |
| --- | --- | --- |
| CDN/WAF | 403 challenge/block | Public URL via edge |
| API Gateway | Invalid JWT, quota | Public API ingress |
| Reverse proxy | 413, 502, 504 | Upstream down/oversized body |
| App framework | Parser/route/exception | Framework integration |
| Service worker | Retries exhausted | Job status API |
| DB/host | Timeout, panic | Error adapter + proxy |

Verify Content-Type, body, status, correlation ID, and security/cache headers; never let custom proxy HTML error pages concatenate raw `Host`/URLs into markup. For JSON APIs, document fallback HTML/gateway responses or configure unified error responses where supported by infrastructure.

**A test calling a controller directly does not prove the public error path is safe.**

## 40. Streaming, SSE, and downloads: handling post-header errors

```text
HTTP 200 + headers sent
   → chunk 1
   → downstream throws
   → middleware tries to send JSON 500 (too late)
```

Once headers commit, status/Content-Type normally cannot change. Use protocol-specific policies:

- SSE can emit a contracted **error event type** and close the stream.
- NDJSON can emit a typed terminal error record if permitted by protocol.
- Chunked file downloads can abort cleanly; never append stack/error text into file bytes.
- If atomic output is required, compute results before committing or use bounded buffers/temp artifacts.
- gRPC/WebSockets have their own status/frame semantics.
- Internally log event type, bytes sent, error class, and correlation ID.

**Never invoke the error renderer a second time after headers are sent**, which corrupts the response or masks the initial error.

## 41. Async workers, jobs, and retries lack an HTTP error handler

Failed background tasks typically go to:

- Job retry queues or delayed retries.
- Dead-letter queues (DLQ).
- Audit/event status records.
- User emails/notifications.
- Admin dashboard log viewers.
- Client polling `GET /jobs/:id`.

Public job errors should be **typed statuses**:

```json
{
  "jobId": "job-381",
  "state": "failed",
  "code": "PROCESSING_FAILED",
  "requestId": "req-481"
}
```

Never put raw command stderr, template source, exception stacks, full webhook bodies, or retrieved prompts into `job.error` visible to users.

Retries need max attempts/age, backoff, idempotency, DLQ quotas, and cleanup; data from jobs remains **untrusted** when viewed by admins or consumed by automation. `jobId`/`requestId` are correlation only and never replace object-level AuthZ.

## 42. Custom HTML error pages can become template injection

Unsafe Flask/Jinja example:

```python
# DO NOT: request value enters template SOURCE.
return render_template_string(
    "<h1>Failure: " + request.args.get("reason", "") + "</h1>"
)
```

This can cause SSTI and reflected HTML injection because the template compiler treats data as syntax.

Safer with a trusted template:

```python
return render_template(
    "errors/invalid_request.html",
    code="INVALID_REQUEST"
), 400
```

Verify template autoescape, `|safe`/`Markup`, dynamic template names, helper capabilities, and output context. Error pages must not depend on the exact DB/service that just failed.

When only a generic public error is needed, a **literal JSON response** usually presents a smaller failure surface than a complex HTML template.

## 43. SQL/NoSQL exceptions: never use driver errors as public details

Database/driver errors can disclose:

- Table/collection/index names.
- Query shape/SQL text.
- Bind parameters containing PII.
- Hostnames/ports/connection strings.
- Privilege states or constraint info.
- Driver/library versions and stacks.

Proper mapping:

```text
Driver exception
  → service adapter maps known classes
  → public code: CONFLICT / DB_UNAVAILABLE / INTERNAL_ERROR
  → internal event: dependency.database_failed
  → response: code + requestId
```

Never treat every unique constraint as 409 if doing so reveals another account/tenant. Follow domain policy. For unexpected errors, return generic 500/503 per contract.

**Hiding SQL errors does not fix SQL injection**: prepared queries, typed query APIs, identifier allowlists, and DB least privilege remain mandatory.

## 44. OS command, LDAP/XPath, XML, and template errors

| Source | Error may contain | Public error to emit |
| --- | --- | --- |
| Process runner | argv, executable path, stderr, env | Classified tool code/status |
| LDAP | Filter/DN, bind account, base path | Directory operation error code |
| XPath/XQuery | Expression, document path | Invalid query/operation code |
| XML parser | Raw fragment, line, entity/path | Invalid document/parser code |
| Template engine | Template source, object/function names | Render failure code |
| Regex | Raw pattern, timeout, group name | Validation/processing code |
| File conversion | Temporary path, original filename | File processing failure code |

Never concatenate raw `stderr`, LDAP filters, or template expressions into HTML errors/log viewers/SQL analytics. When forensic evidence is needed, store it under access control/TTL/size caps and reference by ID.

**Public errors should tell users what to fix without exposing interpreter internals.**

## 45. Prompt injection via error messages, logs, and AI incident agents

An AI/tool system may ingest errors from tools/HTTP/documents. If a model is instructed to auto-remediate from raw tool stderr, attackers can inject instructions into echoed fields.

Flow to review:

```mermaid
flowchart LR
  A[Untrusted input / document] --> B[Tool / parser]
  B --> C[Error message]
  C --> D[Log / AI incident summary]
  D --> E{Tool action request}
  E --> F[Backend policy + AuthZ]
  F --> G[Approved action or deny]
```

Never let error contents grant authority to:

- Run shell commands mentioned in an error.
- Read secrets or internal files.
- Send reports to an endpoint named in raw logs.
- Cross tenant or role boundaries.
- Invoke remedial tools without backend validation/authorization.

**Error text is untrusted evidence** even when emitted inside internal apps. Tool side effects need typed APIs, policies, and permission checks independent of the model.

## 46. Structured logging: preserving investigation capability without leaking secrets

An error event should include:

```json
{
  "event_type": "api.request_failed",
  "level": "ERROR",
  "error_code": "DEPENDENCY_TIMEOUT",
  "service_id": "billing-api",
  "route_id": "POST /api/invoices",
  "request_id": "req-481",
  "operation_id": "invoice.create",
  "outcome": "failed"
}
```

Never log raw:

- Passwords, OTPs, Authorization/Cookie headers.
- Raw bodies, SQL bind values, query strings with PII.
- Signed URLs, API keys, session IDs.
- Full command lines and stderr.
- Template/document/prompt contents.
- Unclassified exception messages/cause chains.

Structured logging protects **JSON framing**, not SIEM HTML viewers, CSV exports, or tool automation. Enforce field allowlists, size caps, redaction, and RBAC/retention.

### Avoid log forging

```javascript
// DO NOT: raw input with CRLF/ANSI can corrupt text logs.
console.error("Bad query: " + req.query.q);
```

Replace with server-owned reason/field codes, request IDs, and typed metadata. Never accept client-supplied `error_code` to build authoritative audit events.

## 47. Repeated error logging and resources: availability is a security concern

An attacker can send thousands of schema-invalid requests to cause:

- Huge stack traces.
- Alert floods.
- SIEM/license/storage cost blowups.
- Queue backlogs.
- OOM from unbounded logger buffers.
- Disk full when local log rotation lacks quotas.
- High-cardinality metrics if raw input becomes a label.

Enforce:

1. Per-request and per-tenant rate limits.
2. Bounded parser/body and error-message sizes.
3. Sampling/rate limiting for expected errors without dropping audit-critical events.
4. Low-cardinality event types/rule codes.
5. Never use raw `User-Agent`, URL, or query as metric labels.
6. Logger queue limits/backpressure and dropped-event metrics.
7. Rotation/retention and separate forensic evidence stores when needed.
8. Zero error recursion: logger failures must not loop back into the same logging path indefinitely.

**Error handling can be exploited for DoS even with zero XSS or SQL injection.**

## 48. Safe headers and cache policies for errors

Error responses also require proper response headers:

- Accurate `Content-Type` (JSON/Problem Details/HTML).
- Appropriate `Cache-Control`, especially for user/session-specific errors.
- `X-Content-Type-Options: nosniff` where appropriate.
- CORS policies for permitted API clients; avoid arbitrary credentialed wildcards.
- Security headers for HTML error pages, including CSP where appropriate.
- `WWW-Authenticate` when required by the authentication scheme.
- `Retry-After` on 429/503 when policy and semantics fit.
- Never put raw untrusted fields directly into HTTP header values.
- Never reflect `Origin`/`Host`/`Referer` without validation.

**Headers cannot be fixed with generic HTML encoding.** Use framework APIs, validate grammar, and never concatenate CRLF.

## 49. Error responses can leak via timing and length

Text is not the only leak channel. Differing responses can reveal:

- Whether a username/email exists.
- Whether another tenant's document exists.
- Whether a token matches an approximate format.
- Which resources require elevated privileges.
- Which table/collection a query touched.
- Whether a privileged action partially executed.

Review:

- 403/404 status per object-existence policy.
- Error code/message/body-length consistency when guarding against enumeration.
- Timing behavior on auth paths per threat model, rather than assuming generic text solves everything.
- Cache keys and shared proxy behaviors.
- Rate limits against enumeration.
- Logs verifying source without leaking info to unauthorized tenant dashboards.

**Do not try to make every route constant-time**, yet maintain an explicit policy for high-enumeration-risk endpoints.

## 50. Errors after rollback, transactions, and side effects

An exception can occur **after an action partly succeeded**:

```text
Create resource in DB
→ Publish queue event
→ Response serializer throws
→ Client sees 500
→ Client retries
→ Duplicate side effect
```

If an API returns 500 after committing a transaction, clients may retry and create duplicate records/charges/jobs. Enforce:

- Proper transaction boundaries and outbox patterns.
- Application-controlled idempotency keys scoped by principal/tenant.
- Read-after-write/reconciliation per contract.
- Never assume `500` means “zero side effects”.
- Retry policies separating transient vs permanent errors.
- Audited outcomes and safe operation IDs.
- Never leak raw DB/queue state in responses.

**Error contracts must account for business state ambiguity**, not only clean stack traces.

## 51. Third-party SDKs, APM, and auto-captured exceptions

Even when app error handlers return safe JSON, SDKs may automatically capture:

- Raw request URLs, headers, or bodies.
- Exception stacks and cause chains.
- SQL query text/bind parameters.
- Failed upstream HTTP responses.
- Breadcrumbs/console logs.
- User identity/tenant metadata.
- Full AI prompts/tool outputs.

Review auto-capture/redaction, sampling, data residency, retention, vendor access, SDK versions/configs, and egress permissions. **Never assume sanitizing the API response protects telemetry.**

A synthetic secret canary test (never using real secrets) helps verify sensitive data does not leak into app/proxy/APM/error-reporting logs or alert integrations.

## 52. Error handling defaults must be reviewed on framework upgrades

An upgrade can alter:

- Default HTTP statuses for validation/parser errors.
- Body shapes, Content-Types, or Problem Details formats.
- Exception propagation in async handlers.
- Logging/traceback behavior.
- Error pages per development/production mode.
- Serialization of `error.response`/`details`.
- Middleware ordering and filter interactions.
- Proxy adapter/router behavior.
- Third-party plugin hooks.

Upgrade workflow:

1. Record runtime/framework/adapter/plugin versions.
2. Pin a test environment close to production.
3. Run a regression suite covering 400/401/403/404/413/422/429/500/503.
4. Diff bodies/headers/exception telemetry before and after.
5. Test oversized requests, malformed JSON, rejected fields, and exceptions.
6. Test proxy ingress and browsers, not framework unit tests alone.
7. Verify incident dashboards/alerts after schema changes.
8. Keep a rollback plan if leaks or client contract breaks occur.

**Never assume “upgrading to the latest framework” automatically fixes broken error/debug configs.**

## 53. Test matrix: verifying by error, originating layer, and environment

Testing only a 500 thrown by a route is insufficient. Build a matrix:

| Error source | Dev config | Prod config | Invariant |
| --- | --- | --- | --- |
| Invalid JSON | 400/contract | 400/contract | Does not echo body |
| Invalid schema | 400/422 | 400/422 | No raw rejected values |
| Oversized body | 413 | 413 | Parser rejects before storing |
| Missing auth | 401/contract | 401/contract | Leaks no tokens |
| Forbidden resource | 403/404 | 403/404 | No cross-tenant leaks |
| Not found route | 404 | 404 | No framework debug page |
| Unknown method | 405 | 405 | Proper headers/protocol |
| Conflict | 409 if domain | 409 if domain | Leaks no DB internals |
| Rate limit | 429 | 429 | Bounded logs/Retry-After |
| SQL driver timeout | 500/503 | 500/503 | No queries/params |
| Process/tool crash | 500/503 | 500/503 | No stderr/secrets |
| Template render failure | 500 | 500 | No template source |
| Async rejection | 500 | 500 | Caught/logged once |
| Panic/unhandled exception | 500 | 500 | Generic public response |
| Proxy upstream down | 502/503 | 502/503 | No gateway internals |
| Upstream timeout | 504 | 504 | No internal URLs/headers |
| Stream after headers | Protocol-specific | Protocol-specific | Never appends 500 JSON onto chunks |
| Worker job failure | Job status | Job status | No raw stack in dashboard |

**Exact statuses depend on framework/API contract.** Lock down the matrix per product instead of forcing every stack to emit identical codes for every case.

## 54. Express/Supertest: checking error bodies when dependencies throw

Minimal test app containing no product logic:

```javascript
import express from "express";
import request from "supertest";
import { describe, expect, it } from "vitest";

function appUnderTest() {
  const app = express();

  app.get("/boom", () => {
    throw new Error("DB_PASSWORD_TEST_CANARY");
  });

  app.use((err, _req, res, _next) => {
    // Never return err.message, err.stack, or the raw object.
    res.status(500).json({ code: "INTERNAL_ERROR" });
  });

  return app;
}

describe("public error contract", () => {
  it("does not return exception message/stack", async () => {
    const response = await request(appUnderTest())
      .get("/boom");

    expect(response.status).toBe(500);
    expect(response.body).toEqual({ code: "INTERNAL_ERROR" });
    expect(response.text).not.toContain(
      "DB_PASSWORD_TEST_CANARY"
    );
    expect(response.headers["content-type"])
      .toMatch(/application\/json/);
  });
});
```

This test covers only the app-level **synchronous** error handler; it does not prove proxies, JSON parsers, logging, or APM are safe. Use synthetic test canaries, never real credentials.

### Branches to add

- Parser errors thrown **before** routes.
- AuthN/AuthZ middleware errors.
- Async rejected Promises matching Express version.
- Error handler throwing a second time.
- `headersSent` true.
- Error responses from ingress outside Express.
- CORS/response headers on errors.

## 55. Express/Supertest: malformed JSON echoes no input

App with body parser and error-classifying handler:

```javascript
import express from "express";
import request from "supertest";
import { it, expect } from "vitest";

const app = express();
app.use(express.json({ limit: "1kb" }));

app.post("/api/notes", (req, res) => {
  res.status(201).json({ code: "CREATED" });
});

app.use((err, _req, res, _next) => {
  const invalidJson = err?.type === "entity.parse.failed";
  const oversized = err?.type === "entity.too.large";

  const status = oversized ? 413 : invalidJson ? 400 : 500;
  const code = oversized ? "BODY_TOO_LARGE"
    : invalidJson ? "INVALID_JSON" : "INTERNAL_ERROR";

  res.status(status).json({ code });
});

it("parser rejection does not reflect raw request", async () => {
  const canary = "TEST_SECRET_CANARY";
  const response = await request(app)
    .post("/api/notes")
    .set("Content-Type", "application/json")
    .send('{"x":"' + canary);

  expect(response.status).toBe(400);
  expect(response.body.code).toBe("INVALID_JSON");
  expect(response.text).not.toContain(canary);
});

it("body exceeding cap must be rejected", async () => {
  const response = await request(app)
    .post("/api/notes")
    .send({ body: "x".repeat(2048) });

  expect(response.status).toBe(413);
  expect(response.body).toEqual({ code: "BODY_TOO_LARGE" });
});
```

**Remember:** This test does not prove gateway/chunked/compressed bodies share the same cap. Production needs hard byte limits at edge and app, schema/depth validation, rate/concurrency limits, and resource-behavior tests.

## 56. FastAPI TestClient: server exceptions require the right test mode

With `unexpected_error` from section 25, `TestClient` re-raises server exceptions by default, causing tests to see the exception instead of the 500 body.

Illustrative test:

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

app = FastAPI()

@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR"},
    )

@app.get("/boom")
def boom():
    raise RuntimeError("TEST_SECRET_CANARY")

def test_production_style_500_body():
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/boom")

    assert response.status_code == 500
    assert response.json() == {"code": "INTERNAL_ERROR"}
    assert "TEST_SECRET_CANARY" not in response.text
```

Never set `raise_server_exceptions=False` to **mask general test failures**: use it only when specifically asserting the HTTP error response rather than exception propagation. Test logging/ASGI server instrumentation in a separate suite.

Add tests for:

- 422 validation errors (or your chosen API contract).
- `HTTPException(401/403/404)` preserving proper statuses.
- Production debug mode false.
- CORS/security headers on 500s.
- Exceptions in dependencies and background tasks.
- Streaming responses after the first chunk.

## 57. Django TestCase: custom API 500 and DEBUG settings

If an application uses a custom JSON 500 handler, test it via Django's test client under production-like settings.

```python
from django.test import TestCase, override_settings

@override_settings(DEBUG=False)
class ApiErrorTests(TestCase):
    def test_public_error_body(self):
        # Fixture endpoint and URL route exist in the test project.
        self.client.raise_request_exception = False
        response = self.client.get("/test/raise-internal-error/")

        self.assertEqual(response.status_code, 500)
        self.assertNotIn(
            b"TEST_SECRET_CANARY", response.content
        )
        self.assertNotIn(
            b"Traceback", response.content
        )
```

**Examples require real URL/view fixtures** rather than inventing endpoints inline. The test client has a flag to rethrow exceptions; setting it false lets you assert the production-like error response.

Do not inspect only the body: test HTML/DOM outputs for form validation and template autoescape; test DRF exception mapping and custom API renderers separately.

## 58. Flask test client: do not turn HTTPException into 500

With Flask `safe_errors` from section 24:

```python
def test_404_preserves_semantics(client):
    response = client.get("/unknown-route")
    assert response.status_code == 404
    assert response.get_json()["code"] == "NOT_FOUND"

def test_public_500_hides_exception(client):
    response = client.get("/test/boom")
    assert response.status_code == 500
    assert response.get_json()["code"] == "INTERNAL_ERROR"
```

`client` is the application pytest fixture, and `/test/boom` is a fixture route throwing an exception. Flask test environment and exception propagation settings must allow the handler to run.

Beyond the body, test 405 `Allow`, authentication challenge headers, and request IDs so custom handlers never break HTTP semantics. Never emit default `exc.description` or `str(exc)` in responses.

## 59. Spring MockMvc: testing error contracts across the MVC stack

Guided integration snippet:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.result.MockMvcResultHandlers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiErrorContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void internalErrorDoesNotExposeDetails() throws Exception {
        // Test-only endpoint /test/boom is configured to throw
        // an exception that the project error handler maps to 500.
        mvc.perform(get("/test/boom"))
            .andExpect(status().isInternalServerError())
            .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
            .andExpect(content().string(
                org.hamcrest.Matchers.not(
                    org.hamcrest.Matchers.containsString(
                        "TEST_SECRET_CANARY"
                    )
                )
            ));
    }
}
```

**This template does not invent `/test/boom`**; test projects must supply an actual fixture endpoint and matching handler. With `MockMvc`, unhandled exceptions not mapped by the framework may throw into the test instead of returning HTTP 500; confirm expected wiring explicitly.

In particular, test the Spring Security filter chain with `@AutoConfigureMockMvc`, covering 401/403/AuthZ, validation, and parser failures. If using WebFlux, use `WebTestClient`/matching stack instead of forcing `MockMvc`.

## 60. .NET integration tests: production pipeline and error bodies

In ASP.NET Core, tests should boot the app under a **production-like host environment** and send requests through a test server such as `WebApplicationFactory`.

Critical test assertions:

- Unexpected errors return 500 with a public code and zero stack.
- `DeveloperExceptionPage` is never active in production test environments.
- `ProblemDetails` carries the right Content-Type under negotiation.
- 401/403 from authentication middleware preserve semantics/headers.
- `UseStatusCodePages` does not overwrite already-written error bodies.
- Middleware ordering is right: exception handler, routing, AuthN/AuthZ, CORS.
- Errors include a trusted correlation ID.
- Raw `Authorization` or `Exception.ToString()` never appear in logs.
- Streaming errors follow contract rather than writing a second JSON payload.

**Never rely on calling controller actions directly**, because many errors occur earlier in middleware or model binding.

## 61. Go httptest: typed errors leak no internal messages

With `WithErrors` from section 35:

```go
package api

import (
    "errors"
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func TestInternalErrorHidesDetails(t *testing.T) {
    handler := WithErrors(func(
        w http.ResponseWriter, r *http.Request,
    ) error {
        return errors.New("TEST_SECRET_CANARY")
    })

    recorder := httptest.NewRecorder()
    request := httptest.NewRequest(
        http.MethodGet, "/test", nil,
    )

    handler.ServeHTTP(recorder, request)

    if recorder.Code != http.StatusInternalServerError {
        t.Fatalf("status=%d", recorder.Code)
    }
    if strings.Contains(recorder.Body.String(),
        "TEST_SECRET_CANARY") {
        t.Fatal("internal exception leaked")
    }
}

func TestNotFoundKeepsStatus(t *testing.T) {
    handler := WithErrors(func(
        w http.ResponseWriter, r *http.Request,
    ) error {
        return ErrNotFound
    })

    recorder := httptest.NewRecorder()
    handler.ServeHTTP(recorder,
        httptest.NewRequest(http.MethodGet, "/missing", nil))

    if recorder.Code != http.StatusNotFound {
        t.Fatalf("status=%d", recorder.Code)
    }
}
```

**Prerequisite:** The wrapped handler must not have written the body before returning an error. Write separate tests for committed headers and streaming policies.

## 62. Browser/Playwright: HTML error text creates no markup

A custom error page might display a failed search term. E2E test:

```javascript
import { test, expect } from "@playwright/test";

test("error page renders untrusted value as text", async ({ page }) => {
  const invalid = '<span id="user-markup">demo</span>';

  await page.goto(
    "/search?sort=" + encodeURIComponent(invalid)
  );

  const error = page.locator("[data-testid='error-message']");
  await expect(error).toContainText(invalid);
  await expect(
    page.locator("#user-markup")
  ).toHaveCount(0);
});
```

If the product **does not need to echo raw input** as recommended, assert `error` does **not** contain `invalid` while still creating zero DOM nodes; the snippet illustrates a product intentionally echoing text to assist users.

Beyond DOM, verify response status/media type, CSP/security headers, no raw JS source, content sniffing, and client hydration—not merely “no alert popup”.

## 63. Canary secret test: no leaks across any telemetry layer

One way to detect leaks is a **synthetic test-only marker**:

```text
TEST_SECRET_84A_EXAMPLE_ONLY
```

Plant the canary in a request field, header, failed DB query parameter, or error message in test environments. Check:

1. Public response body/headers.
2. HTML error pages/client UI.
3. Application JSON logs.
4. Reverse proxy/access logs.
5. SQL/ORM debug logs.
6. APM/error-reporting SDK traces.
7. Alert emails/tickets.
8. Admin log viewers/CSV exports.
9. Job failure APIs/DLQ metadata.
10. AI incident summarizer/tool logs.

**Never use real passwords/tokens as canaries.** Where policy forbids raw secrets, assert **complete absence** from all observable sinks rather than merely testing that a redactor returns `[REDACTED]`.

## 64. Property-based tests: inputs never alter public error schemas

An invariant for error handling:

> Across bounded malformed inputs, public bodies consistently emit server-owned codes/fields/IDs without echoing raw input, stacks, or template source.

Corpus ideas:

- Quotes, angle brackets, ampersands, newlines.
- Invalid sort/filter fields.
- Unicode combining marks and emoji.
- JSON nested arrays/objects right at caps.
- URL-encoded inputs and invalid encodings.
- Long values right at byte/field limits.
- Raw strings resembling SQL/LDAP/XPath/templates/commands.
- Fake `error_code`, `status`, `tenant_id` keys in bodies.
- Overlong or CRLF-laden `X-Request-ID` headers in a test harness.
- Varying client `Accept` headers.

Invariants:

```text
Public response:
  expected status and media type
  stable code (server-controlled)
  safe message and requestId
  no raw secret/stack/driver query
  no HTML/JS nodes created from untrusted error text
  no cross-tenant resource disclosure

Internal telemetry:
  event type/reason stable
  bounded field cardinality and size
  no secret or raw body
```

**“Did not crash” tests are necessary yet insufficient**; observe source→sink flows and access rights.

## 65. Case study 1: parser fails and the framework emits a debug traceback

### Context

A Python/Node application deploys a development build to a publicly reachable endpoint. A user sends malformed JSON; the framework/parser errors and the debug handler renders an HTML page with a stack trace.

```text
Client sends malformed body
    ↓
JSON parser detects invalid syntax
    ↓
Framework debug exception page
    ↓
Public response includes stack/path/code context
    ↓
Information disclosure and potentially raw input reflection
```

### Root causes and findings

- Debug mode was enabled in a public environment.
- No public error contract existed for parser failures.
- Body parser exceptions routed through HTML by default even though the API contract is JSON.
- Logs/APM might also be capturing raw offending bodies.
- No tests ran invalid JSON against production-like settings.

### Remediation

1. Disable developer/debug exception pages in all public environments.
2. Catch parser errors at the framework boundary and map to typed code `INVALID_JSON`/400.
3. Never echo body/value contents in responses.
4. Use request IDs generated by server/trusted gateways.
5. Keep internal logs to event type, route ID, parser class, and size/byte buckets.
6. Enforce body caps, nesting limits, and rate controls.
7. Test public ingress, not local dev handlers alone.
8. Verify APM, proxies, and logs do not store raw bodies.

### Regression acceptance

```text
Given malformed JSON with synthetic secret canary
When request arrives through public gateway
Then response is controlled 400 JSON/Problem Details
And no traceback/stack/raw canary appears
And content type/status/headers match API contract
And request was not persisted
```

**Note:** Do not conclude every parser error returns 400 in every framework; the API contract governs. Root cause is information disclosure/uncontrolled error paths, not the JSON parser failing on malformed JSON.

## 66. Case study 2: validation rejection still causes reflected XSS

### Context

An API/page enforces a proper sorting allowlist, blocking raw strings from SQL. However, when rejecting `sort`, the error handler builds HTML manually:

```javascript
// UNSAFE:
if (!ALLOWED_SORTS.has(req.query.sort)) {
  return res.status(422).type("html").send(
    "<h3>Unsupported sort: " + req.query.sort + "</h3>"
  );
}
```

Business queries are protected, yet the error page **places an untrusted string into HTML grammar**.

### Review outcome

- Input source: `req.query.sort`.
- Security control: allowlist before SQL.
- New sink: HTML error response.
- Missing control: contextual HTML encoding or safe template.
- Impact depends on output/browser/victim scope and environment; do not guess severity from a single line of code.

### Fix

```javascript
if (!ALLOWED_SORTS.has(req.query.sort)) {
  return res.status(422).json({
    code: "INVALID_SORT",
    field: "sort"
  });
}
```

If UI must display the raw submitted value, bind via `textContent`/template autoescape rather than concatenating HTML. Never rely on a `<script>` blacklist.

### Regression

- Inputs containing HTML-like text create zero DOM elements.
- Error code/status/content type match contract.
- No raw secrets/PII logged or echoed.
- Happy paths continue using bound queries/allowlisted identifiers.

**Lesson:** Every exception path is its own output sink; **rejected input remains untrusted data**.

## 67. Case study 3: database timeout, 500 response, and duplicate side-effect retries

### Context

An invoice-creation operation writes to the DB and publishes a message, then the response serializer throws. The client sees a generic `500` and retries.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as Database
  participant Q as Queue
  C->>A: POST create invoice
  A->>D: Commit new invoice
  A->>Q: Publish event
  A--xC: Error while rendering response (500)
  C->>A: Retry same operation
  A->>D: Potential duplicate insert
  A->>Q: Potential duplicate event
```

Here the public error **leaks no stack**, yet introduces correctness/availability issues.

### Root causes

- Retries lack idempotency.
- Error contract leaves commit status ambiguous.
- Transaction/outbox boundaries are unclear.
- Monitoring tracks HTTP status without tracking operation outcomes.
- Clients retry every 5xx without checking semantics.

### Remediation

1. Define idempotency keys scoped by authenticated principal/tenant/action.
2. Apply transactions/outbox patterns or suitable consistency models.
3. Deduplicate retries server-side without trusting raw request IDs as authority.
4. Expose queryable operation/job statuses safely.
5. Log safe operation IDs, commit outcomes, error classes, and request IDs.
6. Never expose raw SQL driver errors/constraints.
7. Test concurrent retries, worker crashes, and late responses.
8. Never equate `500` with “definitely rolled back”.

**Lesson:** Error handling defaults govern more than body text; they affect **side-effect ambiguity, retries, and business data integrity**.

## 68. Case study 4: gateway HTML 502 treated as trusted data by an SPA

### Context

An SPA calls a JSON API; when upstream is unhealthy, the gateway returns an HTML 502 error page. The client reads body text and assigns `innerHTML` to render a “nice message”.

```javascript
// DO NOT: any HTML body from gateway/upstream
// can become DOM markup inside the application.
const response = await fetch("/api/reports");
if (!response.ok) {
  const body = await response.text();
  errorPanel.innerHTML = body;
}
```

Beyond XSS risk, the content can leak infrastructure paths or debug data, and UI mishandles an out-of-contract media type.

### Client-side fix

```javascript
const response = await fetch("/api/reports");

if (!response.ok) {
  let code = "SERVICE_UNAVAILABLE";
  const type = response.headers.get("content-type") ?? "";

  if (type.includes("application/json")) {
    // Never assume error JSON always parses cleanly.
    const parsed = await response.json().catch(() => null);
    if (parsed && parsed.code === "RATE_LIMITED") {
      code = "RATE_LIMITED";
    }
  }

  errorPanel.textContent =
    code === "RATE_LIMITED"
      ? "Vui lòng thử lại sau."
      : "Dịch vụ tạm thời không khả dụng.";
}
```

Clients never treat raw upstream `message` or HTML as markup. Backend/gateway still need safe error pages, CORS/cache/security headers, and proper status semantics.

### Testing

- App 400/422 API errors.
- Gateway 502/504 (fault injection in tests).
- HTML/text/plain/Problem Details bodies.
- Invalid JSON error bodies.
- Network timeouts and browser aborts.
- Responses containing untrusted text: zero DOM elements created.
- UI never forwards raw upstream error bodies into out-of-policy logs/tickets.

**Lesson:** Error contracts can change at proxies; frontends must treat unexpected responses as **untrusted data**.

## 69. Pre-release Error handling defaults checklist

### Framework and environment

- [ ] Are real runtime/framework/plugin versions identified rather than inferred from other versions' docs?
- [ ] Are development error pages/debuggers/traceback overlays blocked from public exposure?
- [ ] Do `DEBUG`, `APP_DEBUG`, and equivalents come from trusted deployment config?
- [ ] Are logging, ORM/APM/HTTP client SDKs verified not to leak requests/credentials?
- [ ] Are custom error handlers/filters registered in the proper order?
- [ ] Are application handler, framework parser, security filter, gateway, and worker errors distinguished?
- [ ] Are async exceptions/rejected promises/cancellations handled appropriately for the runtime?
- [ ] Is there a policy for streaming errors after the response has committed?
- [ ] Do error handlers have fallbacks independent of the failing DB/service?
- [ ] Do catch-all handlers avoid masking expected exception statuses?
- [ ] Are errors inside the error handler/logger handled without infinite recursion?

### Public API responses and statuses

- [ ] Does the public contract specify status, error code, message, and request ID?
- [ ] Are 400/401/403/404/405/409/413/415/422/429/500/502/503/504 classified properly where applicable?
- [ ] Are public error codes server-owned rather than read from request bodies?
- [ ] Are raw `err.message`/`stack`/`exception.ToString()` kept out of responses?
- [ ] Are raw validation values, unknown fields, and request bodies omitted?
- [ ] Are DB queries/parameters, hostnames, paths, source snippets, dependency URLs, and credentials hidden?
- [ ] Is a consistent 403/404 existence-hiding policy applied per object-level AuthZ?
- [ ] Are 401 challenges, 405 Allow, 429 Retry-After, and related headers preserved per contract?
- [ ] Does Content-Type match JSON/Problem Details/HTML per route and negotiation?
- [ ] Do endpoints avoid returning HTTP 200 for errors with `success=false`?
- [ ] Does `requestId` have trusted provenance/format without acting as a bearer token?
- [ ] Do error responses include proper Cache-Control/CORS/security headers?
- [ ] Are proxy/gateway-generated errors verified for format and safety?
- [ ] Does the frontend avoid `innerHTML` for untrusted error bodies/messages?

### Injection-specific controls

- [ ] Do error templates avoid compiling raw input as template source?
- [ ] Do HTML error pages use autoescape with no out-of-policy raw bypasses?
- [ ] Does JSON embedded in HTML use context-appropriate serialization?
- [ ] Do SQL/NoSQL errors hide schema/queries/parameters while queries stay parameterized/typed?
- [ ] Do dynamic SQL structures/identifiers use constant allowlist mappings?
- [ ] Do OS process errors hide command lines/stderr with secrets while argv/executables stay controlled?
- [ ] Do LDAP filter/DN and XPath/XQuery errors avoid echoing PII expressions?
- [ ] Do XML/regex parser errors avoid echoing raw data or causing log amplification?
- [ ] Do error log viewers use safe text rendering to prevent stored XSS?
- [ ] Do CSV/XLSX exports enforce formula policies beyond JSON/log serialization?
- [ ] Do AI incident/tool workflows treat raw errors/logs as data, not authoritative instructions?
- [ ] Do header/redirect errors avoid passing raw newlines/URLs into out-of-policy sinks?
- [ ] Are invalid encodings/compressions/body sizes handled with limits rather than DoS?

### Internal telemetry and operations

- [ ] Do logs record stable event types/reason codes and trusted tenant/actor/service IDs?
- [ ] Do correlation/tracing IDs avoid treating raw headers as identity?
- [ ] Are passwords, OTPs, tokens, cookies, signed URLs, DB bind values, and prompts excluded from logs?
- [ ] Are APM/proxy/ORM/error-reporting SDKs audited for privacy, not solely the app logger?
- [ ] Are log size/rate/cardinality/queue limits and defense-in-depth redaction configured?
- [ ] Do debug logs have stricter retention than security audit events per policy?
- [ ] Do audit events enforce access control, integrity, retention, and legal hold where needed?
- [ ] Are alerts configured for 5xx/timeout spikes, parser failures, and error logger/collector failures?
- [ ] Do retries enforce backoff/idempotency without duplicating side effects on error responses?
- [ ] Do workers/DLQs cap stored raw exceptions/job payloads?
- [ ] Do incident tickets/emails avoid copying raw stacks/user inputs?
- [ ] Are runbooks and owners assigned for failure paths across proxy, app, database, and workers?

### Regressions and release

- [ ] Are tests run against production-like configuration instead of dev/TestClient defaults alone?
- [ ] Are malformed JSON, unsupported media types, oversized bodies, and wrong types tested?
- [ ] Are AuthN/AuthZ and 403/404 existence-hiding/cross-tenant cases tested?
- [ ] Are async rejections and exceptions inside dependencies/handlers tested?
- [ ] Are error-handler throws/serializer failures and `headersSent` tested?
- [ ] Are gateway 502/504 and client media-type mismatches tested?
- [ ] Are browser DOM tests run on custom HTML error pages and SPA error UIs?
- [ ] Are synthetic secret canaries verified absent from responses/logs/APM?
- [ ] Are 405/401/429 special response headers tested?
- [ ] Are post-commit response failures, retries, and idempotency tested?
- [ ] Is the same error schema tested across framework upgrades/plugin/config changes?
- [ ] Do test cases use synthetic accounts, documents, and secrets without touching unauthorized production data?
- [ ] Do findings document source/sink/provenance/reachability, regressions, and reviewers?
- [ ] Was STEP 4 scope verified: Markdown only, status updated after readback, no unauthorized QA/publish steps performed?

## 70. Summary

**Error handling defaults** form part of the **framework's security perimeter**. When input is rejected, a parser fails, or an interpreter throws an exception, untrusted data does not vanish: it can flow into HTTP error pages, JSON bodies, headers, logs, APM, SIEM, job statuses, or AI incident workflows.

Ten core principles:

1. **Know your version and environment:** Framework defaults vary by deployment, plugins, debug mode, and middleware ordering.
2. **Separate public and internal errors:** Clients receive stable statuses/codes; internal systems receive authorized structured diagnostics.
3. **Never expose raw exceptions:** Stacks, SQL, commands, templates, LDAP/XPath, XML, prompts, and secrets must never reflect back to clients.
4. **Preserve HTTP semantics:** Never collapse every error to 500/200; honor AuthN/AuthZ/parser/status header contracts.
5. **Review the whole pipeline:** Proxies, parsers, middleware, security filters, app handlers, streaming, and background jobs.
6. **Every output sink has its own grammar:** JSON/HTML/headers/logs/CSV/AI cannot share one escape helper.
7. **Watch failure paths and second-order injection:** Rejected or DB-stored inputs remain untrusted when rendered, logged, or reused.
8. **Never trade correctness for cosmetic safety:** Side effects, transactions/commits, retries, and idempotency must be verified.
9. **Bound resources:** Parser size/depth, rates, log volumes, queues, retries, retention, and telemetry all require budgets.
10. **Test on the real deployment:** 400–504, debug off, canary secrets, browser DOM, AuthZ, proxies, async paths, and framework upgrades.

**The paramount invariant:** **When a framework handles errors, all data from untrusted sources must remain strictly data. It must never become HTML/JavaScript/template/SQL/shell source, disclose unauthorized secrets or metadata, or dictate HTTP status, permissions, log content, or tool actions.**
