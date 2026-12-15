# Do Not Echo Dangerous Input: Handling Errors Without Creating New Injection Risks

## 1. Why Is the Error-Handling Path a Trust Boundary?

When an application rejects a request, it often tries to explain **what was invalid**. A convenient shortcut is returning the exact value the user sent, for example: "Order with code XYZ not found". If that string is passed straight into HTML, JavaScript, an HTTP header, a log, or any parsed context, the error message can become an **injection vector** even when the success path is properly protected.

**Echoing input** means reflecting input data into output. **Not echoing dangerous input** does not necessarily mean forbidding all user data from appearing in the product, but rather **never sending untrusted data back into a sink that can interpret it as syntax, commands, or leak secrets outside its intended purpose**.

In the **Error handling** chapter of the **Injection Prevention** module, this topic connects to SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. The same principle applies across every context: **untrusted data must remain data**, never promoted to source code, query grammar, commands, HTML markup, or privileged instructions.

### Anti-Pattern Example

```js
// UNSAFE: req.query.q can become HTML source.
app.get("/search", (req, res) => {
  res.type("html").send(
    "<p>Not found: " + String(req.query.q ?? "") + "</p>"
  );
});
```

If the input contains markup-like text, the browser can **parse** it instead of displaying it literally. Returning an error status code from the server does not automatically make the response safe.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **public error codes**, **public messages**, and **internal diagnostic details**.
2. Identify raw input echoed through HTML/DOM, JSON, HTTP headers, URLs, logs, terminals, emails, or admin dashboards.
3. Return structured, stable errors that do not disclose out-of-scope information.
4. Map validation errors using an approved list of fields/codes without copying `rejectedValue` or exception messages.
5. Apply output encoding or structured APIs **matching the exact context** when a value truly must be displayed.
6. Prevent reflected XSS, stored XSS, log forging, header injection, and open redirects along error paths.
7. Control errors from databases, GraphQL, background jobs, and third-party services.
8. Write integration tests checking responses, the DOM, logs, and zero unintended business side effects.

## 2. Threat Model: Where Does Data Flow From an Error?

```mermaid
flowchart TD
  A["Client/queue/third-party input"] --> B["Parser + schema + authorization"]
  B --> C{"Operation succeeded?"}
  C -->|"Yes"| D["Result via safe serializer"]
  C -->|"Expected error"| E["Error mapping: public code"]
  C -->|"Internal error"| F["Internal diagnosis + redaction"]
  F --> E
  E --> G["Fixed public error response"]
  E --> H["Structured telemetry"]
  G --> I{"Consumer"}
  I --> J["API JSON client"]
  I --> K["Web UI: DOM text"]
  I --> L["Email / support UI"]
  H --> M["SIEM / terminal / CSV export"]
  A -.->|"Never copy raw input"| G
```

Data sources include query strings, path parameters, request bodies, HTTP headers, JSON field names, filenames, SQL exceptions, upstream error bodies, or AI outputs. When an error handler copies it verbatim to another destination, the source **remains untrusted**.

| Error Output | Typical Risk | How to Choose a Control |
| --- | --- | --- |
| HTML page | Reflected XSS/HTML injection | Template text escaping; never concatenate HTML source |
| Web component | DOM XSS | `textContent` or framework text binding |
| JSON API | Data leak; unsafe frontend rendering | JSON serializer + public schema + safe consumer |
| HTTP header | Header injection, redirect, filename issues | Fixed/allowlisted values + header API |
| Returned URL | Open redirect, dangerous URL schemes | Route enum or URL parser + origin policy |
| Log/SIEM | Log forging, HTML dashboard XSS, leaks | Structured logs, bounded metadata, redaction |
| Email/PDF | Markup injection, URL tracking | Trusted templates and context-specific encoding |
| CSV/Excel | Formula injection | CSV serialization + formula policy |
| CLI/terminal | ANSI/control sequences | Do not print raw secrets; terminal-safe presentation |
| AI agent | Prompt injection from error text | Separate data from instruction/tool authority |

**There is no single `escape` function safe for all of these contexts.**

## 3. Public Errors and Internal Diagnostics Are Two Different Products

A helpful response can be very short:

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Submitted data is invalid.",
    "requestId": "req_7b8c6a"
  }
}
```

On the server, engineers may need to know which parser failed, the exception type, SQLSTATE, or call stack to fix the issue; however, **there is no reason to send those details to clients automatically**.

| Information Type | Trust Source | Public Response? |
| --- | --- | --- |
| Code like `INVALID_REQUEST` | Server-defined enum | Yes |
| Approved public message | Application-managed translation/string | Yes |
| Request ID | Server-generated or validated per trust model | Yes |
| Contract field name | Allowlist from schema | Possibly |
| Raw rejected value | User/client | No by default |
| Original exception message | Database/runtime/upstream | No |
| SQL source, parameters, DSN | Internal backend plus user input | No |
| Access tokens, cookies, passwords | Sensitive data | No |
| Stack trace, code path, configuration | Internal diagnostics | No |

### A Simple Principle

**Give clients enough information to act; keep deep investigation details in access-controlled channels.**

Do not confuse "do not echo" with "swallow all errors": the service must still meter, log under controls, establish accountability, and preserve transaction state.

## 4. Designing a Public Error Catalog

Each error code needs clear semantics: what condition produces it, which HTTP status fits, whether it is retryable, and what message the UI displays.

| Public Code | Suggested Status | Public Message | Client Action |
| --- | --- | --- | --- |
| `INVALID_REQUEST` | 400 | Submitted data is invalid. | Fix request |
| `VALIDATION_FAILED` | 400/422 | Please check the highlighted fields. | Fix form |
| `UNAUTHENTICATED` | 401 | Please sign in again. | Authenticate |
| `FORBIDDEN` | 403 | You do not have permission to perform this action. | Stop action |
| `NOT_FOUND` | 404 | Resource not found. | Check navigation |
| `CONFLICT` | 409 | Data state has changed. | Reload |
| `RATE_LIMITED` | 429 | You have sent too many requests. | Retry per policy |
| `INTERNAL_ERROR` | 500 | A system error occurred. | Controlled retry |
| `SERVICE_UNAVAILABLE` | 503 | Service is temporarily unavailable. | Try later |

Statuses are illustrative; some APIs use 422 for semantic errors, or return 404 to **avoid confirming the existence of unauthorized resources**. Choose a consistent contract and test it.

Never accept `error.code` or `status` directly from a request and echo it back. Error fields must be chosen by service policy.

### When Field-Level Information Is Needed

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Please check the marked fields.",
    "fields": [
      {"field": "quantity", "code": "OUT_OF_RANGE"},
      {"field": "shippingMethod", "code": "UNSUPPORTED_VALUE"}
    ],
    "requestId": "req_7b8c6a"
  }
}
```

Field names here belong to **server-approved schemas**. Do not send `rejectedValue`/`rawInput` in responses, and never allow an unexpected JSON property sent by a user to appear in the public field list.

## 5. HTML Error Pages: Never Concatenate Raw Input Into Markup

### Common Mistake

```js
// UNSAFE:
const raw = String(req.query.productId ?? "");
res.send('<h1>Not found "' + raw + '"</h1>');
```

Quote characters in the code do not make the browser treat `raw` as plain text. It remains part of the **HTML source**.

### Good Design

```ejs
<h1>Resource not found</h1>
<p>Please check the link or contact support.</p>
<p>Request ID: <%= requestId %></p>
```

In EJS, `<%= ... %>` escapes HTML in text context; `<%- ... %>` renders raw HTML, unsuitable for untrusted data. `requestId` must be server-managed, format-restricted, and contain no user content.

If there is no real need to display a user-entered ID, **omit it from HTML**. That is simpler than trying to guess every escape sequence.

### Proxy Error Pages Also Need Review

A reverse proxy, WAF, API gateway, or framework can generate its own 404/500 pages and reflect the URL path. Test not only application-built pages but also **errors occurring before the controller**.

## 6. Right JSON MIME Type Is Insufficient If the UI Uses the Wrong Sink

Returning JSON via a serializer preserves response structure, yet JSON strings can still be parsed as HTML in the browser.

```js
// AVOID:
const payload = await response.json();
errorBox.innerHTML = payload.error.message;
```

If `message` contains caller or upstream data, the DOM can gain unintended elements.

### Use Public Error Codes and a Text Sink

```js
const ERROR_LABELS = Object.freeze({
  INVALID_REQUEST: "Submitted data is invalid.",
  NOT_FOUND: "Resource not found.",
  INTERNAL_ERROR: "A system error occurred.",
});

function renderError(target, body) {
  const code = body?.error?.code;

  const label =
    typeof code === "string" &&
    Object.hasOwn(ERROR_LABELS, code)
      ? ERROR_LABELS[code]
      : ERROR_LABELS.INTERNAL_ERROR;

  target.textContent = label;
}
```

`textContent` does not invoke the HTML parser. Do not HTML-encode labels or inputs before assigning to `textContent`, because pre-encoding can show users `&lt;` instead of `<`.

### Response Headers

Use `Content-Type: application/json` when returning JSON and consider `X-Content-Type-Options: nosniff` on browser-facing APIs. **Correct content types do not replace safe DOM sinks** when the UI builds HTML from JSON.

## 7. Validation Libraries Can Also Reflect Input

Framework validators can produce error objects containing:

- `rejectedValue` or `input`.
- `field` or `property`.
- `instancePath`, `dataPath`.
- Raw enum values, regex patterns, or typed values.
- Library-generated `message` strings, sometimes embedding client-supplied values.

Never serialize the raw validator error object to clients:

```js
// AVOID:
res.status(400).json({
  errors: validator.errors,
  input: req.body,
});
```

This reflects data causing XSS in consumers, leaks PII/secrets, and can inflate error response sizes proportionally to the request body.

### Allowlisted Mapper

```js
const ALLOWED_FIELDS = new Set([
  "email",
  "quantity",
  "shippingMethod",
]);

const ALLOWED_REASONS = new Set([
  "REQUIRED",
  "INVALID_TYPE",
  "OUT_OF_RANGE",
  "UNSUPPORTED_VALUE",
]);

function publicIssues(internalIssues) {
  const output = [];

  for (const issue of internalIssues.slice(0, 8)) {
    const field =
      typeof issue.field === "string" &&
      ALLOWED_FIELDS.has(issue.field)
        ? issue.field
        : null;

    const code =
      typeof issue.code === "string" &&
      ALLOWED_REASONS.has(issue.code)
        ? issue.code
        : "INVALID_FIELD";

    output.push({ field, code });
  }

  return output;
}
```

**Field names are not always trusted data.** For example, a validator reporting an unknown additional property may quote a **client-created property name**. A JSON Pointer path can contain user-controlled keys; if exposed as public text, pick from a schema registry or return a generic code.

Cap the number of errors and response size to prevent floods/error amplification.

## 8. Node.js/Express: An Error Boundary With a Public Contract

This example uses Express. In real applications, check middleware versions, body parsers, proxies, and exceptions occurring before routes.

```js
import crypto from "node:crypto";
import express from "express";

const app = express();

const ERROR_POLICY = Object.freeze({
  INVALID_REQUEST: {
    status: 400,
    message: "Submitted data is invalid.",
  },
  NOT_FOUND: {
    status: 404,
    message: "Resource not found.",
  },
  INTERNAL_ERROR: {
    status: 500,
    message: "A system error occurred.",
  },
});

class AppError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

app.disable("x-powered-by");

app.use((req, res, next) => {
  const requestId = crypto.randomUUID();
  res.locals.requestId = requestId;
  res.set("X-Request-ID", requestId);
  res.set("X-Content-Type-Options", "nosniff");
  next();
});

app.use(express.json({
  type: "application/json",
  strict: true,
  limit: "16kb",
}));

app.post("/api/search", (req, res, next) => {
  try {
    const query = req.body?.query;
    if (typeof query !== "string" ||
        query.length < 1 ||
        query.length > 120) {
      throw new AppError("INVALID_REQUEST");
    }

    // Real API must also verify permissions,
    // use query binding, and limit results.
    res.json({ data: [], requestId: res.locals.requestId });
  } catch (error) {
    next(error);
  }
});

app.use((error, req, res, next) => {
  let code = "INTERNAL_ERROR";

  if (error instanceof AppError &&
      Object.hasOwn(ERROR_POLICY, error.code)) {
    code = error.code;
  } else if (
    error?.type === "entity.parse.failed" ||
    error?.type === "entity.too.large"
  ) {
    code = "INVALID_REQUEST";
  }

  const policy = ERROR_POLICY[code];

  // Bounded metadata only; never emit/log raw body
  // or error.stack in this response.
  console.warn(JSON.stringify({
    event: "api_error",
    code,
    requestId: res.locals.requestId,
  }));

  if (res.headersSent) {
    return next(error);
  }

  return res.status(policy.status).json({
    error: {
      code,
      message: policy.message,
      requestId: res.locals.requestId,
    },
  });
});

export default app;
```

### Explanation

1. `X-Request-ID` is server-generated; self-declared client headers are not echoed.
2. Error codes come only from code-created objects and an allowlist.
3. Body parser errors map to fixed public messages.
4. Responses use a JSON serializer and omit raw `error.message`, SQL, or stacks.
5. `entity.too.large` is simplified to 400 here; production should usually map 413 per contract.
6. `express.json` does not solve every HTTP framing/encoding/duplicate-key policy; address those at the boundary.
7. This code covers synchronous handlers; Express 4 may require an async wrapper for rejected promises, while Express 5 provides better built-in support.
8. `headersSent` indicates a partial response was already sent; never try to write a second JSON response.
9. Rate limiting, authentication, CSRF when using cookies, rollbacks, timeouts, and observability must still be configured separately.

**Never use `err.message` to construct response bodies**, even when assuming the exception came solely from the framework. Messages can include caller-controlled input.

## 9. Python/FastAPI: Never Return Raw Validation Exceptions

FastAPI/Pydantic can generate detailed errors containing inputs, field paths, and internal values. Use a public exception handler to keep the response contract stable.

```python
import secrets
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI()

class SearchBody(BaseModel):
    query: str = Field(min_length=1, max_length=120)

@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = secrets.token_hex(16)
    response = await call_next(request)
    response.headers["X-Request-ID"] = (
        request.state.request_id
    )
    return response

@app.exception_handler(RequestValidationError)
async def invalid_request(
    request: Request,
    exc: RequestValidationError,
):
    request_id = getattr(
        request.state, "request_id", "unavailable"
    )
    # Do not return exc.errors(), exc.body, or repr(exc).
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "Submitted data is invalid.",
                "requestId": request_id,
            }
        },
    )

@app.post("/search")
async def search(payload: SearchBody):
    return {"data": []}
```

**Limitations:**

- Configure Pydantic strict types/extra fields when required by contract; some versions coerce by default.
- Errors outside `RequestValidationError` need separate mappings—such as DB, timeout, auth, and unexpected exceptions.
- Never enable public debug tracebacks in production.
- Request IDs in distributed tracing may use validated trace context; never print raw user headers.
- Exception handlers govern only errors reaching the app; gateways/proxies have separate error pages.
- When invalid requests contain secrets, **logs too** must avoid dumping `exc.body`.

## 10. Java/Spring: Separate `rejectedValue` From Public Responses

Exceptions such as `MethodArgumentNotValidException` and `HttpMessageNotReadableException` can contain extensive request or parser details. Never return the entire exception object.

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

record ApiError(
    String code,
    String message,
    String requestId
) {}

record ErrorEnvelope(ApiError error) {}

@RestControllerAdvice
public class ErrorAdvice {
    private String requestId(HttpServletRequest request) {
        Object value = request.getAttribute("requestId");
        return value instanceof String
            ? (String) value : "unavailable";
    }

    @ExceptionHandler({
        MethodArgumentNotValidException.class,
        HttpMessageNotReadableException.class
    })
    public ResponseEntity<ErrorEnvelope> invalid(
            HttpServletRequest request) {
        return ResponseEntity.badRequest().body(
            new ErrorEnvelope(new ApiError(
                "INVALID_REQUEST",
                "Submitted data is invalid.",
                requestId(request)
            ))
        );
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ErrorEnvelope> unexpected(
            HttpServletRequest request) {
        // Internal log with redaction at another layer.
        return ResponseEntity.status(
            HttpStatus.INTERNAL_SERVER_ERROR
        ).body(
            new ErrorEnvelope(new ApiError(
                "INTERNAL_ERROR",
                "A system error occurred.",
                requestId(request)
            ))
        );
    }
}
```

Records are package-private here for illustration alongside a public class. In real projects, split source files and add handlers for authentication/authorization/conflict/rate limits. Request IDs must be assigned by a trusted filter.

**Never return `getRejectedValue()`, `getBindingResult()`, `getMessage()`, or `stackTrace` to clients**. When using `ProblemDetail`/Spring error attributes, verify `detail`, `instance`, and `include-message`/`include-stacktrace` options.

## 11. Database Errors: Avoid Echoing SQL Source, Parameters, and Schema

A SQL exception can contain SQLSTATE, the query, tables/columns, and driver-specific details. Responses like the following are unsafe:

```js
// UNSAFE:
catch (error) {
  res.status(500).json({
    message: error.message,
    sql,
    params,
  });
}
```

This can leak database structure, tenant IDs, emails, tokens, or user-submitted values. **Hiding errors does not fix SQL injection**: queries must still be parameterized, identifiers/operators allowlisted, and resources authorized.

### Internal Mapping

```js
try {
  return await db.query(
    "SELECT id FROM orders WHERE tenant_id = $1 AND id = $2",
    [trustedTenantId, validatedOrderId]
  );
} catch (error) {
  logger.error({
    event: "db_query_failed",
    operation: "find_order",
    requestId,
    dbCode: normalizedDbCode(error),
  });

  throw new AppError("INTERNAL_ERROR");
}
```

`normalizedDbCode` is an application-defined helper extracting an **allowlisted error code**; never pass raw error messages into logs or public responses. `AppError` is a policy-owned class, not a type clients can supply.

### NoSQL and Other Backends

Similarly, never return raw MongoDB filters/aggregation pipelines, LDAP filters, XPath expressions, template sources, or command arguments in error responses. If invalid input itself contains command-like syntax, echoing it into UIs or logs unsafely can create **secondary injection**.

## 12. OS Process stderr, Terminals, and Tool Errors

A process can write errors to `stderr`, including filenames, paths, control characters, or configuration info.

```js
// AVOID:
res.type("html").send("<pre>" + processStderr + "</pre>");
```

Even inside `<pre>`, browsers **still parse HTML**. In CLIs, terminals also interpret ANSI escape/control sequences. When displaying text in UIs, use `textContent`/autoescaping; when storing diagnostics, use structured logging with redaction and length limits.

**For OS command injection**, primary defenses are fixed executables, argument arrays, and avoiding shells whenever unnecessary. There is never any reason to use HTML encoding as a "shell sanitizer".

## 13. HTTP Header Injection and Redirects via Error Responses

Error handlers sometimes send:

```js
// AVOID:
res.set("X-Error-Reason", req.query.reason);
res.redirect(req.query.returnTo);
```

Many modern HTTP frameworks block newlines in header values, yet that **does not ensure** redirect targets, filenames, schemes, and origins are safe.

### Policy

- Use short server-selected error codes rather than raw error reasons in headers.
- `X-Request-ID` needs charset/length restrictions or server-side generation.
- `Location` must use approved target routes only; never arbitrary raw URLs.
- `Content-Disposition` must use library APIs with escaping/quoting per HTTP header standards.
- Never let raw user input dictate `Set-Cookie`, `WWW-Authenticate`, or cache/security headers.
- Verify proxies/gateways parse consistently and do not reflect raw URLs into error pages.

### Route Enum for Back Links

```js
const RETURN_ROUTES = Object.freeze({
  home: "/",
  products: "/products",
  help: "/help",
});

function approvedReturnPath(choice) {
  return typeof choice === "string" &&
    Object.hasOwn(RETURN_ROUTES, choice)
      ? RETURN_ROUTES[choice]
      : RETURN_ROUTES.home;
}

res.redirect(303, approvedReturnPath(req.query.returnTo));
```

This is better than checking `rawUrl.startsWith("/")`, because `//external-host` can be interpreted by browsers as a URL pointing to another host.

## 14. Do Not Turn Authentication Errors Into Account Enumeration

Error messages can reveal **whether a record or account exists** even without containing HTML:

```text
"This email is registered but the password is wrong."
"Invoice inv_123 belongs to tenant B."
"API token is valid but lacks scope to read project secrets."
```

An attacker can probe many identifiers to infer out-of-scope data.

### Better Design

- Login failures use generic messages that do not distinguish nonexistent usernames from wrong passwords when the threat model requires it.
- For unauthorized records, 404 can be returned to hide existence depending on API policy.
- Never return resource owner/tenant IDs in unauthorized errors.
- Control timing/caching when strict anti-account enumeration is required.
- Rate-limit login/reset/search enumeration endpoints.
- **Service/data-layer authorization** remains mandatory; hiding messages does not fix IDOR/BOLA.

## 15. Structured Logging and Log Injection

A system may avoid HTTP echoing yet write:

```js
// AVOID:
logger.warn("Invalid query: " + rawQuery);
```

Raw queries can contain newlines/control chars, making log files look like separate events; rendered into an HTML log dashboard, they can cause stored XSS.

### What to Log

```js
logger.warn({
  event: "request_rejected",
  code: "INVALID_QUERY",
  requestId,
  route: "/search",
  inputLength: typeof rawQuery === "string"
    ? rawQuery.length
    : null,
});
```

Rules:

1. Events, routes, and codes should come from a trusted registry.
2. Never dump `req.body`, headers, cookies, tokens, or raw query strings.
3. Internal fields must enforce length limits and redaction.
4. Rate-limit/sample to prevent log flooding from bursts of bad requests.
5. If a log viewer renders HTML, every text field must still be **encoded for HTML text context**.
6. When exporting logs to CSV, enforce a formula-injection policy too.
7. Never use raw user data as metric labels causing cardinality explosions.

**Structured logging reduces risk; it does not automatically make every downstream viewer safe.**

## 16. Stored Error Data and Second-Order Injection

An error message may be saved in a database for investigation and later rendered on an admin page:

```text
Untrusted input
  -> validation failure
  -> error record in DB
  -> admin support dashboard
  -> HTML/JS rendering
```

If the dashboard uses `innerHTML` to show the raw payload, the issue becomes **stored XSS** even though the original API response returned a safe code.

### Verification Steps

- Do error records store raw payloads, filenames, URLs, SQL, tokens, or PII?
- Who is authorized to read them? Are retention and encryption appropriate?
- Does the admin UI render text instead of raw HTML?
- Do log search/filters use SQL parameters or typed query APIs?
- Are CSV/PDF/email exports protected for their own sinks?
- Could stored errors be reused as template source or prompt instructions?

**Data read from a DB does not become trusted if its origin was user input.**

## 17. Email, CSV, PDF, and Secondary Contexts

| Consumer | Example Failure | Defense |
| --- | --- | --- |
| HTML email | Filename/user string becomes HTML | Template autoescaping + URL policy |
| Plain-text email | Secrets/PII in message | Redaction/no echoing |
| HTML-to-PDF renderer | Raw input becomes markup/script/URL | Trusted templates, isolation, sanitizer as needed |
| CSV | Error lines exported as cells | CSV quoting + formula policy |
| Excel | Formula-like strings | Typed text cells/consumer-specific escaping |
| Chat/notification | Input with mentions/links/markup | Platform formatting APIs and escaping |
| CLI terminal | ANSI escape/control characters | Neutralize terminal controls + bounded output |
| Admin dashboard | Stored raw exceptions | DOM text binding and authorization |

**HTML escaping is not CSV escaping**, URL encoding does not replace origin verification, and JSON serialization does not stop DOM XSS if consumers use `innerHTML`.

## 18. GraphQL Error Formatters: Never Expose `originalError`

GraphQL responses typically contain `data` and `errors`:

```json
{
  "data": null,
  "errors": [
    {
      "message": "Unable to process the request.",
      "extensions": {
        "code": "INTERNAL_ERROR"
      }
    }
  ]
}
```

Some frameworks/plugins attach `originalError`, stack traces, exception details, variable values, or resolver paths. Ensure:

- Map error categories to fixed `extensions.code` values.
- Omit stacktraces, SQL source, connection strings, and raw variables.
- Never spread `extensions` originating from users/upstreams.
- Expose fields/paths only when permissions allow.
- Limit error counts and query complexity.
- Test both GraphQL document validation errors and runtime errors inside nested resolvers.

**HTTP status 200 does not imply zero errors**; both clients and monitoring must inspect the GraphQL error contract.

## 19. AI Agents and Prompt Injection via Error Messages

If an AI agent treats raw `exception.message` or tool stderr as **authoritative instructions**, a user- or third-party-controlled string can inject forged commands.

### Proper Boundaries

- Return **structured codes, operations, and bounded diagnostics**.
- Data from websites, logs, or users **must never become system/developer instructions**.
- Never execute commands, alter permissions, or retrieve secrets merely because an error message says to.
- If an agent must quote error contents, treat them as low-trust **evidence**.
- Impactful actions require authorization, allowlists, and policy-based approval.

**HTML escaping does not solve prompt injection.** The issue is instruction trust level, not angle brackets or quotes.

## 20. When You Truly Must Display the Rejected Value

UX sometimes needs to point out the invalid value. Three approaches:

### Approach A — Keep Form State

The server returns only `VALIDATION_FAILED`; the client keeps the value in the form input control and displays an error label via text binding:

```js
errorNode.textContent = "Invalid order code.";
orderInput.setAttribute("aria-invalid", "true");
```

The backend does not need to send the rejected value a second time.

### Approach B — Use Schema-Defined Option Labels

If a field is an enum like `shippingMethod`, display the app-managed names of valid choices rather than the raw unknown value.

### Approach C — Bounded Text-Only Preview

```js
function showPreview(target, rawValue) {
  if (typeof rawValue !== "string") {
    target.textContent = "Invalid value.";
    return;
  }

  const preview = Array.from(rawValue)
    .slice(0, 40)
    .join("");

  target.textContent = `Invalid value: ${preview}`;
}
```

This keeps text from becoming HTML, **but does not solve privacy by itself**. Never use this for passwords/OTPs/tokens/PII or broadly accessible log areas. Unicode bidi/control characters and visual spoofing may require additional presentation rules.

## 21. CSP, Trusted Types, and Production Configuration

Browser-level defenses help reduce impact when mistakes occur:

- **CSP** restricts script sources and inline execution per policy; it does not fix unauthorized data reflection.
- **Trusted Types** restrict raw strings at certain DOM XSS sinks in supporting browsers.
- **X-Content-Type-Options: nosniff** reduces certain MIME confusion scenarios.
- **Debug disabled** stops frameworks from serving public stacktraces/interactive debuggers.
- **Appropriate Cache-Control** helps avoid caching error responses containing sensitive information.
- **Rate limits** curb error floods and log/resource exhaustion.

**Never "fix" an error page by adding `unsafe-inline`/`unsafe-eval` to CSP** or creating a Trusted Types identity policy that passes every raw string through. Prefer safe sinks and fixed templates.

## 22. Timeouts, Rollbacks, and Retries on Error Paths

An error is not just response text; it affects data consistency too.

- If validation fails, trigger zero side effects.
- If a query/mutation inside a transaction fails, roll back per engine semantics.
- If a connection breaks or transaction state is unclear, never reuse it casually.
- If a timeout occurs **after the server committed**, the client may not know the outcome.
- For non-idempotent mutations, enforce idempotency keys/status lookups and controlled retry policies.
- Never let error responses claim "nothing was saved" unless verified.
- Deterministic errors like malformed input should not retry infinitely in workers/queues.
- Internal diagnostics must remain controlled, never copied into public messages.

"Do not echo input" is part of **comprehensive error handling**, not an excuse to hide transaction states or operational failures.

## 23. Test Matrix by Injection Type and Output Channel

| Scenario | Assertion Needed |
| --- | --- |
| Query string with HTML-tag-like text | Does not become HTML source on error page |
| Syntactically invalid JSON request | Does not reflect raw body or parser stack |
| Extra JSON field with weird name | Does not echo unapproved property name |
| Rejected value with quotes/newlines | Does not break HTML/header/log structure |
| Form input with valid `<` or `&` | Not falsely rejected when contract permits |
| API returns JSON then UI renders | DOM gains no new tags/handlers |
| Raw `returnTo` is external URL | Redirect uses trusted route |
| Client sends oversized request ID | Server generates/validates ID, does not echo raw |
| DB query fails | No SQL/params/DSN in response |
| NoSQL filter error | Does not return raw operator object |
| OS command stderr | Does not reflect file paths/control chars |
| 401 login across accounts | Does not confirm whether account exists |
| 403/404 cross-tenant | Does not expose owner/record identifiers |
| GraphQL nested error | No `originalError`/stack/secrets |
| Error notification email | HTML template escapes for right context |
| CSV log export | Formula policy enforced |
| Log newline injection | Viewer displays no forged records |
| Support dashboard | Stored error is text, not HTML |
| Timeout/mutation | Response makes no false claims about commit |
| Prompt injection in raw error | AI agent does not accept as privileged instruction |
| Malformed input flood | Bounded error size/logs/rates |
| Version upgrade | Serializer/error formatter keeps same policy |

Asserting HTTP status `400` alone is **insufficient**. Verify response body, headers, DOM consumer, logging, and side effects per use case.

## 24. Vitest + Supertest: Response Does Not Echo Input

For the Express app in Section 8:

```js
import { describe, expect, it } from "vitest";
import request from "supertest";
import app from "./app.js";

describe("error response contract", () => {
  it("does not reflect invalid input", async () => {
    const raw = "<img src=x onerror=example()>";
    const response = await request(app)
      .post("/api/search")
      .send({ query: raw.repeat(10) })
      .expect(400);

    expect(response.headers["content-type"])
      .toMatch(/application\/json/);
    expect(response.body.error.code)
      .toBe("INVALID_REQUEST");
    expect(JSON.stringify(response.body))
      .not.toContain(raw);
    expect(JSON.stringify(response.body))
      .not.toContain("onerror");
    expect(response.body.error.requestId)
      .toMatch(/^[0-9a-f-]{36}$/);
  });

  it("does not echo JSON parser diagnostic", async () => {
    const response = await request(app)
      .post("/api/search")
      .set("Content-Type", "application/json")
      .send('{"query":')
      .expect(400);

    expect(response.body.error.code)
      .toBe("INVALID_REQUEST");
    expect(JSON.stringify(response.body))
      .not.toContain("SyntaxError");
    expect(JSON.stringify(response.body))
      .not.toContain('{"query":');
  });

  it("generates requestId server-side", async () => {
    const clientId = "caller-chosen-id";
    const response = await request(app)
      .post("/api/search")
      .set("X-Request-ID", clientId)
      .send({ query: "" })
      .expect(400);

    expect(response.headers["x-request-id"])
      .not.toBe(clientId);
    expect(response.body.error.requestId)
      .not.toBe(clientId);
  });
});
```

These tests cover only a few Express error paths. Add 404, auth, timeout, GraphQL, gateway, storage, and every real error mapping. **Tests were not executed during Step 4**.

## 25. Vitest + DOM: Verify the Final Sink

When the UI receives error messages from an API, inspect the DOM structure rather than merely calling an escape helper and comparing strings.

```js
import { describe, expect, it } from "vitest";

describe("safe error renderer", () => {
  it("does not create elements from raw text", () => {
    const target = document.createElement("div");
    const raw = "<img src=x onerror=example()>";

    target.textContent = raw;

    expect(target.querySelector("img")).toBeNull();
    expect(target.textContent).toBe(raw);
  });

  it("does not trust error code from response", () => {
    const target = document.createElement("div");

    renderError(target, {
      error: {
        code: "<strong>unknown</strong>",
        message: "<img src=x>",
      },
    });

    expect(target.querySelector("img")).toBeNull();
    expect(target.querySelector("strong")).toBeNull();
    expect(target.textContent)
      .toBe("A system error occurred.");
  });
});
```

The example assumes `renderError` is exported from a UI module and Vitest uses a DOM environment like `jsdom`. Browser E2E tests must still verify server-side rendering, hydration, reverse proxy error pages, navigation, and CSP behavior.

## 26. Cross-Layer and Operational Regression Tests

A complete test flow should send the same fixture across:

1. **API gateway/proxy**: body/header/path errors are not reflected raw.
2. **Backend**: validation errors, DB errors, and unexpected exceptions map accurately.
3. **Frontend**: text binding creates no HTML/JS nodes.
4. **Admin UI**: stored error details remain untrusted data.
5. **Logs/SIEM/CSV**: redaction, control-character handling, and formula policies hold.
6. **Queues/workers**: malformed events do not retry infinitely or cause wrong side effects.
7. **GraphQL**: error formatters do not expose `originalError`.
8. **Auth**: login/IDOR tests do not leak record existence.
9. **Version upgrades**: exception serialization does not open new fields silently.
10. **Monitoring**: metrics track error codes, request IDs, and bounded cardinality.

### Telemetry to Track

- Rejection rates by operation/code.
- Unexpected exception counts and 500 response ratios.
- Abnormal error response sizes.
- Log volume and redaction failures.
- Query/tenant scope of permission failures.
- CSP violations potentially tied to DOM sinks.
- Retry amplification and DLQ growth.
- Error responses matching suspicious patterns **in test fixtures**, without storing raw production secrets.

Do not automatically log all malformed request bodies hunting for attacks; doing so creates a store of secret-bearing payloads and second-order injection risks.

## 27. Incident Response When Dangerous Echoing Is Detected

1. Identify the sink: HTML response, JSON→`innerHTML`, header, URL, log, email, or AI prompt.
2. Deploy **fixed public error codes/messages** to stop reflection immediately.
3. Check analogous error paths: 400, 401, 403, 404, 422, 500, proxies, framework debug pages.
4. Check whether payloads were already saved in support tools, logs, or admin dashboards.
5. Assess token/credential/PII/SQL leaks and rotate/revoke per procedure if exposed.
6. Audit authorization/resource enumeration, not output encoding alone.
7. Add integration tests with synthetic inputs holding markup-like text, newlines, and headers.
8. Verify content types, CSP, Trusted Types, and browser parser behavior.
9. Cap error logs and response sizes to prevent DoS.
10. Verify framework version and proxy behavior post-patch.

Never paste raw payloads containing secrets into issue trackers. Use request IDs and synthetic test fixtures in authorized environments.

## 28. Common Misconceptions

- **"HTTP 400 error pages cannot have XSS."** Browsers still parse HTML responses.
- **"JSON serializers stop all XSS."** UIs can feed JSON strings into `innerHTML`.
- **"One HTML escape function is enough."** URLs, JS, CSS, headers, logs, and CSV have distinct grammars.
- **"Every server-generated `error.message` is trusted."** Messages can embed user input, SQL, or upstream data.
- **"Validation libraries already escape errors."** `rejectedValue`/property names may be client-created.
- **"Hiding stack traces is enough."** Raw values, headers, and PII can still leak.
- **"CSP or Trusted Types replace output encoding."** They only supplement safe sinks.
- **"`textContent` needs HTML-escaping beforehand."** Pre-escaping usually corrupts displayed text.
- **"HTTP header frameworks block newlines so raw URLs are safe."** Open redirects and header semantics still need policies.
- **"Client request IDs can always be echoed."** Validate provenance/format or generate server-side.
- **"Proxy error pages aren't the application's responsibility."** They are still user-facing responses.
- **"Stored errors from the DB are trusted."** They can trigger stored XSS in admin dashboards.
- **"GraphQL HTTP 200 means zero errors."** `errors` can still be present.
- **"Read-only error logging cannot cause injection."** Log viewers and exports can interpret markup/formulas.
- **"No echoing means no diagnostics."** Internal telemetry is still needed, with redaction.
- **"Testing HTTP status alone is enough."** Inspect bodies, headers, DOM, logs, and side effects.
- **"Hiding SQL errors stops SQL injection."** Query binding and authorization are still required separately.
- **"Timeout means the mutation didn't commit."** The outcome may be uncertain.
- **"Prompt injection is an HTML escaping bug."** It is a data/instruction boundary issue.

## 29. Code Review Checklist: Do Not Echo Dangerous Input

1. Does every error endpoint have **fixed public codes/messages**?
2. Are raw queries/paths/bodies/headers, parser messages, and exception stacks excluded?
3. Are validation errors mapped through a schema field/reason allowlist?
4. Are error counts and response sizes bounded?
5. Do HTML error templates enable autoescaping and avoid raw helpers for user input?
6. Do JSON APIs use a proper serializer and `Content-Type`?
7. Does the frontend use `textContent`/text bindings instead of `innerHTML` for error messages?
8. Does the error UI avoid `eval`, inline event handlers, and dynamic template source?
9. Do request IDs have trusted provenance and format/length policies?
10. Do redirects/`returnTo` enforce a route/URL allowlist?
11. Do HTTP headers/download filenames serialize per grammar without raw string concatenation?
12. Do DB errors avoid leaking SQL source, params, credentials, or schema?
13. Are process stderr, upstream responses, and NoSQL diagnostics classified before publishing?
14. Do auth errors avoid account/resource enumeration?
15. Is user/tenant/object authorization independent of error messaging?
16. Do GraphQL `errors/extensions` mask `originalError`, stacks, and variables?
17. Do structured logs redact secrets/PII and bound fields?
18. Are log viewers, emails, PDFs, CSVs, and CLIs protected for their **specific contexts**?
19. Is stored error data treated as untrusted upon every re-display?
20. Does error text fed into AI agents remain data rather than instructions/tool commands?
21. Do mutations enforce rollbacks, cleanup, idempotency, and retry policies?
22. Are framework debug/error overlays disabled or controlled in production?
23. Are CSP, Trusted Types, MIME/`nosniff`, and cache policies applied as defense in depth?
24. Do negative tests include HTML-like input, quotes, Unicode, newlines, oversized values, and secret markers?
25. Do tests assert zero echoed raw data/SQL/stacks/tokens, not only HTTP status codes?
26. Do browser integration tests check the DOM tree, navigation, and error rendering?
27. Do multi-tenant tests check against leaking out-of-scope owners/existence?
28. After framework/validator/proxy upgrades, are public error contracts regression-tested?
29. Is there an incident procedure if error responses or logs expose sensitive payloads?

**Core Principle:** **error handling is also a trust boundary**. Never reflect untrusted input just to provide verbose error messages. Use **controlled error codes and public messages, field names from schema allowlists, trusted request IDs, and redacted internal diagnostics**. Whenever a value truly must be displayed, handle it using **context-appropriate APIs/encoding**, and test from HTTP through UIs, logs, headers, and downstream reuse to guarantee no new injection or leak is introduced.
