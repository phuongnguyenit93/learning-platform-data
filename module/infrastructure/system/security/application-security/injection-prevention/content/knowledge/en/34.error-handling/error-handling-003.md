# Do Not Expose Template Details: Designing Safe Error Handling for Templates and Rendering

## 1. Why Must Template Details Not Be Exposed?

In web applications, a **template** is a blueprint the application uses to generate HTML, emails, notifications, PDF documents, or other outputs from data and context. Engines such as **Jinja2, Django Templates, EJS, Handlebars, Thymeleaf, FreeMarker**, or server-side rendering (SSR) systems commonly raise **exceptions** when a template is missing, syntax is invalid, a variable is omitted, a filter fails, data access is denied, or an internal helper errors.

If the application returns the raw exception to the client, the error message can inadvertently expose:

- Filesystem paths holding templates or source code.
- Filenames, directories, layouts/partials, line numbers, and template source snippets.
- Expressions, variable names, and render context structure.
- Stack traces, framework versions, function/class names, modules, and libraries.
- Portions of data already injected into the template, including PII, tokens, or secrets.
- Internal names of services, tenants, routes, or unreleased features.
- Signals indicating whether a specific expression or variable was executed by the evaluator.

**Not exposing template details** means: **diagnostic information about template structure and render context must be access-controlled and never placed into public error messages by default**. Users still need helpful feedback, but that feedback should express **business state or service failure** using stable language and error codes rather than leaking internal syntax and architecture.

This lesson belongs to the **Error handling** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses. Here, template rendering errors represent **both a data leak channel and a feedback signal for attackers**, especially in the context of server-side template injection (SSTI).

> **Principle:** Clients receive **safe business-level error codes and explanations**; monitoring systems receive **minimized, access-controlled diagnostics**; never forward raw exceptions, template source, or render context in responses merely for debugging convenience.

### 1.1. Learning Objectives

After this lesson, you can:

1. Identify template-detail leaks across **HTTP responses, API/GraphQL errors, HTML error pages, email previews, logs, traces, or debug endpoints**.
2. Distinguish **template parsing, compilation, rendering, helper/filter execution**, and errors from downstream interpreters.
3. Design a **public error contract** with error codes, correlation IDs, and appropriate HTTP statuses.
4. Separate **internal diagnostics** from responses and avoid writing secrets/PII into logging or APM.
5. Write safe exception handlers for Flask/Jinja2, Node.js/Express/EJS, and Java/Thymeleaf.
6. Avoid using a **failing template engine** recursively to render error fallbacks.
7. Combine **parameterization, template-source trust boundaries, output encoding, authorization, and limits**.
8. Test syntax errors, missing templates, missing variables, unauthorized previews, and errors before/after a response is sent.
9. Establish review checklists, incident response procedures, and regression checks after framework upgrades.

## 2. Threat Model: Who Can Trigger Rendering Errors?

A request might not control template source directly yet still trigger errors via **rendered data, template selectors, locales, component IDs, or services invoked by helpers**.

~~~mermaid
flowchart TD
    A["Low-trust input: HTTP/JSON/DB/partner/CMS"] --> B["Controller + auth + data validation"]
    B --> C["Template selection / rendering context"]
    C --> D["Template engine: parse, compile, render"]
    D --> E["HTML / email / PDF response"]
    D --> F{"Exception / error"}
    F --> G["Unsafe: echo error.message, stack, source, context"]
    G --> H["Client / logs / traces leak internals"]
    F --> I["Safe: classify + minimal client error"]
    I --> J["Generic error page / stable JSON problem"]
    F --> K["Restricted diagnostics: reason code, requestId"]
~~~

### 2.1. Sources That Can Cause Errors

| Source | Example Scenario | Risk If Response Contains Details |
| --- | --- | --- |
| Query/body field | Client sends a language name, theme, or wrong-typed value. | Exposes variable/filter names and template structure. |
| Template name/ID | Client chooses an invoice or preview template. | Exposes template paths and partial resolution. |
| Stored data | Previously saved comment or configuration is rendered. | Stored/second-order leak when a worker reports errors. |
| Partner feed | A field is null or mistyped. | Exposes helper implementation and internal object schema. |
| User-authored template | User is allowed to author email or report templates. | Exposes engine capabilities, include paths, and sensitive variables. |
| Localization | Missing template/translation for a locale. | Exposes directories/unpublished resource names. |
| Email/PDF renderer | Worker has file-read or network privileges. | Exposes filesystem, assets, services, and job data. |
| Dependency/feature update | Helper or engine changes behavior. | Exposes stack/module versions via unmasked exceptions. |

### 2.2. Attacker Goals

An attacker may seek:

- **Reconnaissance:** guess the engine, template names, file layout, or code paths.
- **Confidentiality:** read context values, session data, API tokens, or other users' data.
- **Integrity:** abuse debugging behavior/fallbacks to pick another template or bypass authorization.
- **Availability:** repeat error-triggering input to burn CPU, fill logs, or cause retry storms.
- **Exploit feedback:** use error messages to tune input strings capable of triggering SSTI or parser confusion.

An error with a stack trace does not by itself prove SSTI exists; conversely, **hiding stack traces does not fix SSTI**. Both issues must be verified independently.

### 2.3. Boundary-Focused Defense Thinking

Client-supplied data must never decide **template source, runtime functions, privileged context, or where diagnostics are sent**. Exception handling must be a path that **reduces privileges and reduces detail**, not a channel dumping internal state.

## 3. What Kinds of Information Constitute "Template Details"?

### 3.1. Paths and Source Structure

For example, an internal error might mention:

~~~text
TemplateNotFound: invoices/customer/detail.html
Template root: /srv/app/templates/
Referenced from: layouts/private-dashboard.html
~~~

This illustrates **internal information**, not output allowed in a public API. Path segments can reveal module naming conventions, which data exists, or relative locations an attacker uses for subsequent steps.

### 3.2. Source Lines and Expressions

~~~text
Template error at line 42:
{{ customer.billing_account.secret_token }}
~~~

Even without a real value, the expression still exposes **sensitive field names, the domain model, and internal access paths**. Renderer errors must not return such snippets to clients.

### 3.3. Stack Traces and Framework Internals

~~~text
at renderInvoice(...)
at templateLookup(...)
at middleware(...)
at framework/engine/internal-module...
~~~

Stack traces are helpful to developers in trusted environments, yet publicly they expose call paths, package names, paths, and implementation hints. Never include `error.stack` or Python tracebacks in HTTP bodies.

### 3.4. Render Context, Request Objects, and Secrets

Some frameworks/debuggers let you inspect local variables, request headers, sessions, authentication objects, or model instances when an exception occurs. This is very dangerous if:

- Context holds access tokens, session cookies, API keys, or password reset tokens.
- Context contains objects belonging to another tenant.
- APM automatically captures headers/bodies or function arguments.
- Loggers implicitly call `repr()`, `toString()`, or serialize large objects containing secrets.

**Masking stack traces in responses alone is insufficient** if internal logging/monitoring still sends secrets to places unauthorized people can access.

### 3.5. Queries, Files, and URLs From Helpers

A template helper might call a database, filesystem, asset service, or another API. If a helper fails and its exception is wrapped verbatim inside a template error, the message can contain **raw SQL, file paths, credential-bearing URLs, or internal endpoints**. Reviews must trace the **exception cause chain**, not only top-level template errors.

### 3.6. Mixed Response Data

A template that renders partially before failing may have already sent **the top of the page containing data**, after which the server appends a traceback to the remaining output. This differs from an exception before the response begins; it requires a buffer/streaming policy and never injecting an HTML error page into an already-started response.

## 4. Classifying Phases Where Errors Occur

A template system can fail at many stages:

| Phase | Example Failure | Data That Can Leak in Debug |
| --- | --- | --- |
| **Selection** | Template ID/name missing or outside allowlist. | Template name/path, file search strategy. |
| **Loading** | Loader cannot read file, include cycle. | Filesystem root, permissions, partial names. |
| **Parsing** | Invalid tag/delimiter/syntax. | Source line, token, and error position. |
| **Compilation** | Unsupported expression/helper. | AST, compiled code, engine internals. |
| **Render evaluation** | Undefined variable, filter/helper throws. | Variable names, type/model structure, context values. |
| **Data access** | DB/API/file fails inside helper. | SQL, credentials, endpoints, tenant metadata. |
| **Serialization/streaming** | Response encoding, socket write, client disconnect. | Partial output, stack in HTML or logs. |
| **Email/PDF post-processing** | Asset unavailable, renderer timeout. | File paths, local URLs, worker config. |

### 4.1. Do Not Emit Different Error Messages Based on Secret Resources

Consider a template preview endpoint accepting an ID. If an attacker is not permitted to view template A, the response must not reveal via messaging "template A exists but you lack permission" while template B returns "does not exist", whenever **existence itself** is protected information. Deciding to merge 403/404 depends on product policy, but must be **consistent across sensitive cases**.

### 4.2. Template Syntax Errors Differ From User Input Errors

If a user **is authorized to author template source** in an editor, a syntax error in their private workspace may need structural feedback **for the template that user owns** (line/column or supported syntax). However, a normal request viewing an invoice, profile, or web page **has no need to know** what syntax the server-side template uses.

The distinction lies in the **actor's capabilities and endpoint purpose**, not the exception type itself.

## 5. Separating Public Responses From Internal Diagnostics

A design can maintain two tiers of information:

~~~text
Internal exception:
  engine=jinja2
  template=invoices/detail.html
  line=42
  cause=UndefinedError
  internal trace=...

Public error:
  code=TEMPLATE_RENDER_FAILED
  message="Unable to complete the request."
  requestId="req-example-003"
~~~

The public message **need not contain** the template name, line number, or variable name. Internal diagnostics must also be **minimized to actual need**; never log raw context by default.

### 5.1. API Error Contract Example

~~~json
{
  "error": {
    "code": "DOCUMENT_RENDER_UNAVAILABLE",
    "message": "Unable to generate the document right now.",
    "requestId": "req-example-003"
  }
}
~~~

The client learns **which category of task failed** and **a reference code for support**, without learning the engine, path, expression, or secrets.

### 5.2. Minimal HTML Error Page Example

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Unable to complete request</title>
</head>
<body>
  <main>
    <h1>Unable to display content</h1>
    <p>Please try again or contact support.</p>
  </main>
</body>
</html>
~~~

This is a **static error page**. It must never automatically interpolate `exception.message` or a full traceback. A request ID can be added if generated by trusted server middleware and rendered via safe escaping or a safe placeholder.

### 5.3. Do Not Let API Messages Reflect Untrusted Text

~~~javascript
// AVOID:
res.status(500).json({ error: err.message });
~~~

An exception message can contain **field names, input values, template expressions, or helper data**. When indicating which field failed in a 400 validation error, use **the public field names from the schema** and controlled messages, never raw runtime errors.

### 5.4. HTTP Statuses and Messages

- **400 / 422**: input violates contract, within appropriate API and routing scope.
- **401 / 403**: authentication required or permission denied, per authentication/authorization policy.
- **404**: resource not found or existence hidden per policy.
- **429**: rate/quota limit exceeded.
- **500**: unexpected server error, including internal template rendering failures.
- **503**: dependency/rendering service temporarily unavailable, when genuinely accurate.

Do not turn a **server template syntax error** into "400 you sent bad input" just to lower 500 counts. HTTP statuses must retain accurate semantics; messages must still stay safe.

## 6. Public Error Codes Should Be Stable and Minimally Revealing

An error code lets clients and support align without sending implementation details.

| Illustrative Code | Public Case | Must Not Include |
| --- | --- | --- |
| `INVALID_DOCUMENT_OPTIONS` | User sent invalid document options. | Raw template expression, stack trace. |
| `DOCUMENT_NOT_AVAILABLE` | Unauthorized/not found per policy. | Internal "exists but hidden" when existence is sensitive. |
| `DOCUMENT_RENDER_UNAVAILABLE` | Server could not render document. | Path, line, engine version, SQL error. |
| `PREVIEW_SYNTAX_INVALID` | User-authorized editor has syntax error in own template. | Server template paths, privileged context values. |
| `SERVICE_BUSY` | Worker/renderer over quota. | Internal capacity topology, process ID. |

### 6.1. Error Codes Should Not Be Exception Class Names

If a response returns `jinja2.exceptions.UndefinedError` or `TemplateNotFound` verbatim, it already reveals the engine/implementation. Mapping exception classes to **business-level codes** belongs in a trusted server layer.

### 6.2. Correlation IDs Are Not Secrets

`requestId` aids tracing but should not embed tenant/user IDs or request payloads. Generate IDs with sufficient randomness/uniqueness at the server or trusted infrastructure. When accepting an upstream request ID, trust it only when the header origin is verified by the gateway; **never let a client choose an ID that affects authorization or log paths**.

### 6.3. Never Return Full Debug Data via a Query Flag

An unsafe pattern:

~~~text
GET /invoice/42?debug=1
  -> returns template source and stack trace
~~~

Users must never be able to turn on debugging via a query parameter, cookie, or self-supplied header. If internal diagnostic tools exist, use **strong authentication/authorization, isolated environments, synthetic data, and auditing**—never add flags to public endpoints.

## 7. API Problem Details and Preventing Arbitrary `details`

An API may use **Problem Details for HTTP APIs** (RFC 9457) or a custom JSON contract; the key is that emitted fields follow policy.

### 7.1. Problem Details Response Example

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/document-render",
  "title": "Unable to generate document",
  "status": 500,
  "detail": "Please try again later.",
  "instance": "/requests/req-example-003"
}
~~~

**Example only:** `type` must point to a public, stable problem category without exposing sensitive resource paths; `instance` must not automatically serve as a URL allowing access to full traces. `detail` is for a safe description **of the problem**, not a dumping ground for `exception.message`.

### 7.2. Do Not Use Arbitrary Exception Properties as Extensions

Some frameworks support `extensions` or extra key-value fields in Problem Details. Never serialize the full exception object or `error.__dict__`, as that leaks stacks, paths, or internal metadata through an ostensibly standardized API.

### 7.3. Avoid Sensitive Messages in 4xx Responses

An authorization error may need to keep a generic "Resource not found" message rather than saying "Template belongs to tenant B" if business policy requires hiding existence. **Normal error channels are also state-inference channels.**

## 8. Do Not Reflect Raw Exceptions or Template Source in HTML

### 8.1. Server-Side Anti-Pattern

~~~python
# AVOID for internal errors:
# return f"<pre>{str(exc)}</pre>", 500
~~~

Beyond **exposing template details**, interpolating `str(exc)` into HTML source can create **reflected XSS via error pages** if the exception contains attacker-controlled input.

### 8.2. Client-Side Anti-Pattern

~~~javascript
// AVOID: API error becomes HTML source.
const box = document.querySelector("#error-box");
box.innerHTML = apiError.message;
~~~

Even if the backend tries to return generic messages, another API or middleware/proxy might inject unexpected text. The frontend should treat errors as **data**, using `textContent` or framework escaped interpolation.

### 8.3. Safe Frontend Rendering

~~~javascript
const PUBLIC_MESSAGES = {
  DOCUMENT_RENDER_UNAVAILABLE: "Unable to generate document right now.",
  INVALID_DOCUMENT_OPTIONS: "Invalid document options."
};

function showError(errorResponse) {
  const code = errorResponse?.error?.code;
  const text = Object.prototype.hasOwnProperty.call(
    PUBLIC_MESSAGES, code
  )
    ? PUBLIC_MESSAGES[code]
    : "Unable to complete the request.";

  document.querySelector("#error-box").textContent = text;
}
~~~

The frontend uses a code-owned **message mapping**; it does not need to render arbitrary `detail`. If business rules allow showing validation messages from the server, they must still be **text-encoded** and checked for sensitive data.

## 9. Rendering Errors Are Feedback Signals for SSTI

**Server-Side Template Injection (SSTI)** occurs when low-trust data enters **template source or expression grammar** instead of being supplied purely as values. Rendering errors reveal:

- Which engine or template syntax is in use.
- Available filters, functions, and objects.
- Data structures, attributes, or include paths.
- Whether input was parsed as text vs. evaluated as an expression.

### 9.1. Fix the Injection Boundary Properly

Flawed design:

~~~python
# AVOID: user_text becomes template source.
# template = env.from_string(user_text)
# result = template.render(privileged_context)
~~~

Right direction:

~~~python
# Trusted template source owned by the application.
template = env.get_template("messages/public_message.html")

# user_text is purely data interpolated within a trusted template.
html = template.render(message=user_text)
~~~

Beyond controlling template sources, enforce autoescaping/appropriate output encoding, limit context values, and enforce authorization.

### 9.2. Hiding Error Details Does Not Prove Rendering Is Safe

If the application still compiles `user_text` as a template with a privileged context, returning a generic "Render failed" only gives attackers less feedback; **server-side execution risk remains**. Never use error masking instead of code-reviewing template source provenance.

### 9.3. Errors Must Never Trigger Unsafe Fallbacks

An anti-pattern:

~~~text
try render with strict template
catch:
    render raw user HTML / switch to unsafe template mode
~~~

Fail closed: if a template cannot render under policy, return a safe error; never invoke `safe`, disable sandboxes/autoescaping, or enable debug just to "make it work" at any cost.

## 10. Authorization for Template Previews/Editors

An API letting users author email, invoice, or report templates has different **syntax error feedback** needs than a regular customer viewing an invoice.

### 10.1. Capability Tiering

| Actor/Use Case | Allowed to Receive | Prohibited From Receiving |
| --- | --- | --- |
| Page visitor | Generic error code and message. | Server template source, paths, stack/context. |
| User creating own template | Syntax errors in **the source they own**, line/column after authorization. | Server-only templates, secrets, engine internals, arbitrary include paths. |
| Support staff | Request ID and reason code once authorized. | Raw secrets/context without an approved need. |
| Developer in test env | Deep diagnostics in internal infra with synthetic data. | Publicly reachable debugger/traces. |
| Worker/service account | Structured failure reason, retry/quarantine decision. | Sensitive data beyond required processing scope. |

### 10.2. Verify Authorization Before Returning Detailed Errors

If the client sends `templateId` or `templateVersion`:

1. Authenticate the actor.
2. Look up the template under **owner/tenant/resource authorization**.
3. Verify the actor has **edit/preview** permission, not merely read.
4. Permit only **diagnostics for authorized user-authored source**.
5. Omit **helper context, server includes, or engine stacks** from responses.
6. Rate-limit error/preview requests, sizes, and execution time.
7. Audit preview operations if they can touch real data.

### 10.3. Syntax Feedback Can Be Useful but Must Be Bounded

Example permitted editor error:

~~~json
{
  "error": {
    "code": "PREVIEW_SYNTAX_INVALID",
    "message": "Template syntax is invalid.",
    "line": 6,
    "column": 12,
    "requestId": "req-example-preview"
  }
}
~~~

**Only return line/column for the user's own template**, never source lines from server partials. For errors from internal helpers, convert to a generic code or "Template cannot be rendered" per policy rather than pretending every error is a user syntax mistake.

### 10.4. Previews Must Always Use Low-Privilege Sample Data

Never render custom templates against contexts containing live session objects, credentials, or unauthorized customer data. **Sample data, low-capability helpers, and rendering isolation** matter more than hiding exception messages.

## 11. Before vs. After Sending the Response: Error-Handling Decision Points

Not every render failure occurs before bytes reach the client. A system might:

- Render completely into a buffer before sending the response.
- Stream HTML chunks while the template executes.
- Render a layout and include components/lazy data afterward.
- Return a job ID first, then have a worker generate the document and notify failures via polling/webhook.

### 11.1. Render-Before-Send Makes Leak Control Easier

~~~text
Controller
  -> fetch authorized data
  -> render full HTML into bounded buffer
  -> if success: send HTTP 200 + HTML
  -> if failure: send HTTP 500 + static generic page
~~~

This allows **deciding status/body before commit**. However, buffering huge HTML consumes RAM; enforce **output size and render deadlines**.

### 11.2. When Headers/Body Are Already Sent

~~~text
HTTP 200 + partial page already reached client
  -> rendering continues
  -> helper throws exception
  -> cannot change status 200 to 500 on an already-committed response
~~~

The application cannot "recall" bytes already delivered to the client. Attempting to append a stack trace or another HTML error page both **leaks details** and breaks DOM structure.

**How to handle:** Stop writing internal content, abort/close the stream, or use **protocol-level stream error framing** if designed for it; log a safe event and clean up resources. The client must see the response failed rather than treating truncated output as success.

### 11.3. Other Streaming Pitfalls

- Partial HTML already containing private data may be cached if headers are misconfigured.
- A component error boundary may emit an approved fallback, but **must never place raw exceptions into that fallback**.
- Pipelines may retry a job and emit duplicate output without idempotency.
- Reverse proxies or CDNs may buffer incomplete responses; ensure appropriate cache/error policies.

### 11.4. "Returning a Generic Error" Does Not Mean Returning 200

If rendering fails completely before sending the response, use an appropriate status, typically 5xx. Returning an "error" page with HTTP 200 misleads caches/monitoring or causes clients to continue as if it succeeded.

## 12. Flask/Jinja2: Handling `TemplateError` Without Exposing Source

Python example with Flask/Jinja2 demonstrating **rendering server-owned templates**, keeping errors out of responses, and using a static HTML fallback.

### 12.1. Application-Level Safe Handler

~~~python
import logging
import uuid

from flask import Flask, Response, g, render_template
from jinja2 import TemplateError

app = Flask(__name__)
app.config["DEBUG"] = False

# Server-owned static artifact; takes no values from exceptions.
GENERIC_ERROR_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Unable to display content</title></head>
<body><h1>Unable to display content</h1>
<p>Please try again later.</p></body></html>"""

@app.before_request
def assign_request_id():
    # Minimal example. Real infra may issue IDs at the gateway.
    g.request_id = uuid.uuid4().hex

@app.get("/example")
def show_example():
    # In real systems: authenticate actor, load authorized data.
    display_name = "Sample Name"
    # Template path must be chosen by the server.
    return render_template(
        "public/example.html",
        display_name=display_name,
    )

@app.errorhandler(TemplateError)
def handle_template_error(exc):
    request_id = getattr(g, "request_id", "unavailable")

    # Log only minimal metadata here.
    # Avoid exc, str(exc), stack, and render context without a policy.
    app.logger.error(
        "template_render_failed request_id=%s exception_type=%s",
        request_id,
        type(exc).__name__,
    )

    response = Response(
        GENERIC_ERROR_HTML,
        status=500,
        mimetype="text/html",
    )
    response.headers["Cache-Control"] = "no-store"
    return response
~~~

### 12.2. Why Does This Example Reduce Leaks?

- **Template source** `public/example.html` is a code-owned literal.
- `display_name` is purely data; HTML templates must enable **autoescaping**.
- `TemplateError` becomes a **static page** containing no exception message/trace.
- Logging records only `request_id` and **class name**; never full context.
- `no-store` reduces the chance of shared browser/proxy caches storing error pages containing incidental data, though it does not replace caching rules on other responses.

### 12.3. What the Demo Does Not Cover

- Flask/Jinja2 raises many exception types; errors in database helpers or outside `TemplateError` can travel through other handlers. **Configure an application-wide generic 500 handler/error policy** and reverse proxy configuration, not just this handler.
- With `DEBUG=True`, frameworks can expose debuggers, tracebacks, or interactive consoles absent in production. **Never expose debuggers to the Internet**.
- The example cannot stop data leaks occurring **before** the exception is caught or once a response is streamed.
- In Flask, error response formats vary by route: APIs should return JSON, while HTML pages can return static HTML; enforce the appropriate contract.
- `app.logger.error` still writes metadata to a logging system that needs real **RBAC, retention, and secret redaction**.
- Actor authentication, authorization, timeouts/rate limits, and output encoding are still required; the example does not implement a full production stack.

### 12.4. Do Not Use Debug Responses to Probe Template Existence

Never let a route take `templateName`, call `render_template(templateName)`, and return raw `TemplateNotFound`. If users select templates, map **server-issued IDs → permitted templates** and return only a generic error on render failure.

## 13. Flask/Jinja2: Avoid Recording Raw Render Context in Exceptions

Some handlers do:

~~~python
# AVOID with sensitive data:
# app.logger.exception("Failed context=%r", context)
~~~

Even if the response is masked, `context` can hold:

- The current request's token.
- Customer email/address/phone number.
- Service objects whose `repr` includes connection config.
- Large object graphs causing log amplification.
- PII from another tenant if upstream code had a bug.

### 13.1. Create an Allowlisted Log Metadata Helper

~~~python
def log_render_failure(logger, request_id, operation, exc):
    # Accept only operation labels from controlled code.
    # Never pass template source/path/user input into logs.
    logger.error(
        "render_failed",
        extra={
            "request_id": request_id,
            "operation": operation,
            "exception_family": type(exc).__name__,
            "reason_code": "TEMPLATE_RENDER_FAILED",
        },
    )
~~~

This is an **illustrative pattern**: how structured fields are emitted depends on the logging formatter. Exception class names may be acceptable in **authorized internal logs**, but should never become public labels or responses.

### 13.2. What If Stack Traces Are Needed for Investigation?

Stack traces can be valuable in **dedicated diagnostic channels** with narrow permissions, short retention, and redaction. Some stack-trace collectors capture argument values/local variables by configuration; **disable or strictly audit this** because sensitive info can surface there.

Never rely solely on a simple regex replacing occurrences of "password": secrets can sit inside nested objects or non-standard field names. **Minimizing collection at the source** is safer than relying on downstream masking.

### 13.3. Never Serialize Exceptions Directly Into JSON

~~~python
# AVOID:
# return jsonify(vars(exc)), 500
~~~

Exception classes carry engine-specific attributes, including template names, lines, source, raw AST/context, or nested causes; this structure is **not a public API schema**.

## 14. Node.js/Express/EJS: Use Render Callbacks and Static Fallbacks

Express can render EJS/Handlebars or other view engines. Key is **distinguishing failed render callbacks from client error responses** without putting `err.message` into HTML.

### 14.1. Render Before Sending, Without Depending on a Fallback Template

~~~javascript
import express from "express";
import crypto from "node:crypto";

const app = express();
app.set("view engine", "ejs");
app.set("views", "./views");

// Server-owned static fallback string.
const SAFE_ERROR_HTML =
  '<!doctype html><html lang="en"><meta charset="utf-8">' +
  "<title>Unable to display content</title>" +
  "<body><h1>Unable to display content</h1></body></html>";

app.use((req, res, next) => {
  res.locals.requestId = crypto.randomUUID();
  next();
});

app.get("/example", (req, res) => {
  // Equivalent to an authenticated service returning only permitted data.
  const model = { displayName: "Sample Name" };

  // Express callback receives (err, html) without auto-sending response.
  res.render("public/example", model, (err, html) => {
    if (err) {
      // Do not log err.message/err.stack or full model.
      console.error("template_render_failed", {
        requestId: res.locals.requestId,
        errorFamily: err.name,
      });

      return res.status(500)
        .set("Cache-Control", "no-store")
        .type("html")
        .send(SAFE_ERROR_HTML);
    }

    return res.status(200).type("html").send(html);
  });
});
~~~

### 14.2. EJS Escaping in Templates

~~~ejs
<!-- Escaped output form, suitable for HTML text. -->
<p><%= displayName %></p>

<!-- AVOID with unsanitized user content. -->
<div><%- rawHtml %></div>
~~~

Safety depends on EJS configuration and exact context. HTML escaping via `<%= ... %>` does not automatically make arbitrary URL/JavaScript/CSS contexts safe.

### 14.3. Generic Error Middleware

~~~javascript
// Register after route handlers.
app.use((err, req, res, next) => {
  const requestId = res.locals.requestId || "unavailable";

  console.error("request_failed", {
    requestId,
    errorFamily: err?.name || "Error",
  });

  if (res.headersSent) {
    // Response already started: do not append traceback.
    return next(err);
  }

  return res.status(500)
    .set("Cache-Control", "no-store")
    .type("html")
    .send(SAFE_ERROR_HTML);
});
~~~

**Attention:** Calling `next(err)` once headers are sent passes the error to subsequent error handlers or Express's default connection-closing/logging behavior depending on version and config. It **cannot retract already-sent bytes**. Production services need dedicated logging policies and must **prevent default dev error pages from running before commit**.

### 14.4. Additional Requirements

- `NODE_ENV=production` and proper engine config affect default error behavior, yet **do not replace custom safe handlers**.
- Errors can arise in asynchronous work, promise rejections, or other middleware; unify the error pipeline.
- Never use `res.send(err.stack)` or `res.render("error", { error: err })` with an error page template dependent on the same engine.
- If the `res.render` callback itself throws an exception, ensure a catch/handler covers it; the example shows only the basic flow.
- Rendering HTML in memory can grow too large; enforce output quotas and streaming policies.
- An API endpoint must return a **JSON error contract** with the appropriate media type rather than arbitrarily serving an HTML page.

## 15. Java/Spring/Thymeleaf: Controlling Template Engine Exceptions

Java frameworks can wrap render failures across multiple exception layers (view resolution, template processing, IO, filters). Never assume catching a single class covers **every failing render path**.

### 15.1. Pre-Response Service Rendering Example

~~~java
import org.thymeleaf.TemplateEngine;
import org.thymeleaf.context.Context;
import org.thymeleaf.exceptions.TemplateEngineException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

public final class InvoiceHtmlRenderer {
    private final TemplateEngine engine;

    public InvoiceHtmlRenderer(TemplateEngine engine) {
        this.engine = engine;
    }

    public ResponseEntity<String> renderForAuthorizedUser(
            String safeDisplayName) {

        // Caller must authenticate + authorize invoice beforehand.
        Context context = new Context();
        context.setVariable("displayName", safeDisplayName);

        try {
            // Template name chosen by server, not taken from request.
            String html = engine.process("invoice/public", context);
            return ResponseEntity.ok()
                    .contentType(MediaType.TEXT_HTML)
                    .body(html);
        } catch (TemplateEngineException ex) {
            // Internal log: reason code / request ID at calling layer only.
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.TEXT_HTML);
            headers.setCacheControl("no-store");
            return new ResponseEntity<>(
                    "<!doctype html><html><meta charset=\"utf-8\">" +
                    "<title>Render unavailable</title>" +
                    "<body>Unable to display content.</body></html>",
                    headers,
                    HttpStatus.INTERNAL_SERVER_ERROR
            );
        }
    }
}
~~~

### 15.2. What This Example Covers and Omits

- It renders HTML **before commit**, enabling a static error body when template processing fails.
- Template names are **server-owned literals**.
- It omits `ex.getMessage()`, line numbers, and exception causes from the response.
- `safeDisplayName` must be a **data value** escaped properly by the template engine for HTML context; the variable name alone does not prove input is safe.
- The example **does not yet implement** logging/tracing, request IDs, endpoint controllers, authz, render budgets, or HTML output size limits.
- Non-`TemplateEngineException` errors still require a generic server error pipeline.
- When using Spring MVC view rendering **after a controller returns** or server-side streaming, method-level catches here will not catch every failure; test the actual pipeline.

### 15.3. Spring Error Pages Must Not Contain Exception Metadata

Model attributes such as `error`, `exception`, `trace`, `message`, `path`, or debugger data can be populated into templates by view resolution or error controllers. **Never automatically output** these internal values in public error pages. Exact names/behaviors vary by Spring Boot version and config; inspect actual responses.

### 15.4. Do Not Take Error Templates From Query Parameters

An endpoint taking an `errorView` parameter must never pass that string into `ModelAndView` or a template resolver and then return raw `TemplateInputException`. If branding/locale selection is needed for error pages, map **allowlisted values** to approved static templates/resources.

## 16. SSR and Hydration: Component Errors Can Also Expose Internals

SSR may render React/Vue/Angular or other frameworks on the server before sending HTML. Multiple channels exist:

- Server exceptions during component rendering.
- Server logs/tracing containing component props.
- Initial state or hydration payloads embedded in HTML.
- Error boundaries displaying `error.message`.
- Framework development overlays/source maps.
- Streaming chunks containing diagnostic frames.

### 16.1. Error Boundaries Are Not Channels for Displaying Stacks

~~~jsx
// AVOID on public pages:
function ErrorFallback({ error }) {
  return <pre>{error?.stack}</pre>;
}
~~~

Even though JSX interpolation escapes HTML syntax, **the stack contents are still exposed as text**. Encoding stops XSS, but **does not replace confidentiality policy**.

### 16.2. Predefined Fallbacks

~~~jsx
function SafeErrorFallback() {
  return (
    <section role="alert">
      <h2>Unable to display content</h2>
      <p>Please try again later.</p>
    </section>
  );
}
~~~

Fallbacks need not know the failing component name or prop values. Diagnostics should be emitted through bounded internal channels.

### 16.3. Dev Overlays and Source Maps

An SSR framework in development mode may render **component stacks, code frames, or source maps** in the browser. Run this only in access-restricted test environments. **Never publish development bundles/sourcemaps containing internal source** if production policy forbids it, and recognize that public client source maps have different purposes/sensitivity than server code.

### 16.4. Error Digests/Opaque IDs

Some frameworks mask server errors automatically and return only an **opaque digest/error ID** to the client. When using this, verify **digests do not embed stacks/PII**, logs correlate the ID properly, and no secondary handler emits raw exceptions across framework upgrades.

## 17. Template Selection, Partials, and Includes: Avoid Exposing Resource Trees

A template typically references several resources:

~~~text
invoice.html
  -> layouts/base.html
  -> partials/header.html
  -> partials/payment-summary.html
  -> locale/en/messages.html
~~~

If a partial is missing, internal errors can expose **the list of searched paths** or code paths. Never return `"tried paths: ..."` to clients.

### 17.1. Select Templates via Allowlist

~~~python
TEMPLATE_VARIANTS = {
    "standard": "invoices/standard.html",
    "compact": "invoices/compact.html",
}

def server_template_for_variant(value: str) -> str:
    if value not in TEMPLATE_VARIANTS:
        raise ValueError("Unsupported invoice layout")
    return TEMPLATE_VARIANTS[value]
~~~

If template names come from user selection, map them strictly to **code-approved artifacts**, never concatenating directory paths. Where users have custom templates, map **server-side template IDs → authorized stored artifacts**, never arbitrary filesystem paths.

### 17.2. Never Put Internal Paths Into Validation Errors

If a client sends `variant="unknown"`, return `INVALID_DOCUMENT_OPTIONS`. Never return a list of **private templates** or file search paths the engine tried.

### 17.3. Safe Partial Paths Do Not Replace Isolation

Even an allowlisted template can contain helpers accessing out-of-scope data. Review **render context, include capabilities, and execution policies**; hiding paths in errors only addresses error confidentiality, not full SSTI protection.

## 18. Helpers, Filters, and Lazy Data Access: Deep Causes of Error Leakage

Template engines can invoke helpers such as `formatCurrency`, `renderAvatar`, `loadInvoiceLine`, or custom formatters. Helper errors can propagate and get wrapped by the engine into a `TemplateError` with context.

### 18.1. Never Put Internal Exceptions Into Template Fields

~~~javascript
// AVOID: turning error.message into rendered data.
try {
  model.payment = await loadPaymentDetails();
} catch (err) {
  model.payment = err.message;
}
~~~

If the template subsequently renders `model.payment`, exception contents can expose URLs, DB queries, or tokens. **HTML output encoding does not stop leaking data as text.**

### 18.2. Use Fixed Business States

~~~javascript
const model = {
  paymentStatus: "UNAVAILABLE",
  paymentDisplay: "Unable to load payment details right now."
};

// If a helper fails, record only a reason code in internal telemetry;
// never copy raw exceptions into the public model.
~~~

### 18.3. Never Pass the Entire Request Object Into Render Context

A dangerous pattern is:

~~~text
render(template, { request, session, user, app, config, db, ... })
~~~

If template source can be user-controlled or a debug helper inspects `repr` of the context, **powerful capabilities/secrets sit right next to low-trust data**. Pass only the **necessary DTO fields** into templates, never full service objects, session internals, or configuration.

### 18.4. Template Engine Errors Are Not Authorization Sources

A helper or policy may throw an exception when an actor lacks permission. Error mappers must preserve **authorization failures** as proper permission decisions; never "just keep rendering" with a privileged context, nor disclose which resources exist via raw exceptions.

## 19. Logging Error Details: Diagnostics Also Have a Trust Boundary

Internal systems may need **error types, components, request IDs, build versions, or selective investigation info**. However, logging systems are not default vaults for every secret, especially in multi-tenant setups.

### 19.1. Design Allowlisted Events

~~~json
{
  "event": "template_render_failure",
  "requestId": "req-example-003",
  "operation": "invoice.preview",
  "templateClass": "INVOICE_PUBLIC",
  "reasonCode": "RENDER_INTERNAL_ERROR",
  "severity": "error",
  "schemaVersion": "invoice-v2"
}
~~~

`templateClass` here is an **approved abstract label**, not a file path. `schemaVersion` is operational metadata, not free-form user input.

### 19.2. Do Not Log Raw Data by Default

~~~python
# AVOID:
# logger.error("render error=%s input=%s context=%s", exc, body, ctx)
~~~

In logs, encoded HTML/JSON strings can still contain PII. You do not need the entire request body to know which step of a template renderer failed. When special investigation is needed, use **sampling/secure evidence workflows** with RBAC, retention, auditing, and secret handling.

### 19.3. Log Forging

An exception message containing newlines, tabs, or terminal control characters can confuse **text log lines**. Use structured logging, reject/truncate anomalies, and avoid feeding raw untrusted strings into log formatters.

### 19.4. Log Amplification and Exception Storms

Attackers can send many error-inducing inputs to drive up costly disk/network logging or drown out operational signals. Enforce rate limiting, aggregation by reason code, sampling, and alert thresholds. **Never let template errors emit megabytes of stack dumps per request.**

### 19.5. Internal Logs Must Not Leak Through Dashboards

Logging systems with HTML UIs sometimes render raw `message` strings into HTML sinks. If a log viewer renders exceptions as HTML, the risk can become **stored XSS in the operations dashboard**. Log values must be output-encoded for the UI sink just like any other untrusted data.

## 20. Tracing, APM, and Third-Party Error Reporting

Tracing agents can automatically capture:

- Request URLs, headers, cookies, bodies.
- SQL statements or downstream HTTP URLs.
- Exception messages, stacks, and custom attributes.
- Template/component names, rendering span tags.
- User/tenant identifiers, session-related data.

### 20.1. Collect Less by Design

Configure **deny-by-default for headers/bodies/locals**, enabling only approved fields. If an APM vendor captures exception messages by default, verify whether those messages can contain template source, raw inputs, or secrets.

### 20.2. Keep Telemetry Labels Bounded in Cardinality

Use `operation="invoice.render"` instead of `templatePath=<user-supplied-string>` or `exceptionMessage=<dynamic-string>`. Unbounded cardinality increases costs and inadvertently stores sensitive data in metrics.

### 20.3. Permissions, Retention, and Data Transfers

Sending error reports to third parties is a **data transfer**. Review data classification, access controls, retention, storage locations, and deletion processes. Masking errors in public HTML is inadequate if raw contexts are uploaded to a service accessible by many teams.

### 20.4. Correlation IDs Reduce the Need for Public Debugging

Clients can provide `requestId` when contacting support. Internally, support uses that ID to look up a **minimized record** and diagnose further via authorized tools—without asking clients to attach screenshots of raw stack traces.

## 21. Error Fallbacks Must Not Depend on the Failing Template Engine

If the template engine fails due to broken loaders, configs, or dependencies, the app can enter a loop:

~~~text
render invoice.html -> error
  -> render error.html with same engine -> error
  -> render secondary-error.html with same engine -> error
  -> unhandled exception / debug trace
~~~

### 21.1. Independent Fallback Principles

A **last-resort fallback** should:

- Require no template loading, expression compilation, or helper calls.
- Require no database, cache, or network calls to build content.
- Contain no `exception.message`, paths, stacks, code frames, or context.
- Have a **static, small, verified** body with the right `Content-Type`/encoding.
- Never allow clients to choose arbitrary locales/themes/template paths.
- Never loop retries/renders when the fallback fails.
- Include a stable error code and correlation ID if the encoder handles it safely.

### 21.2. HTML and JSON Fallback Examples

~~~javascript
const SAFE_HTML_ERROR =
  '<!doctype html><html lang="en"><meta charset="utf-8">' +
  '<title>Unable to complete request</title>' +
  '<body><h1>Unable to display content</h1></body></html>';

const SAFE_JSON_ERROR = {
  error: {
    code: "DOCUMENT_RENDER_UNAVAILABLE",
    message: "Unable to generate the document right now."
  }
};
~~~

Both objects are code-owned and contain no exception variables. When sending JSON, use a standard serializer rather than string concatenation. If `requestId` is needed, take an ID issued by trusted infrastructure and pass it through the proper encoder.

### 21.3. What If Even Error Middleware Fails?

The architecture needs an **outermost boundary** such as an HTTP server/proxy capable of returning a minimal error or closing the connection. Never assume an exception handler automatically catches its own errors. Test **error handler throws, static fallback unavailable, stream already committed**, and logger failures.

### 21.4. No Personalization in Last-Resort Fallbacks

An error page fetching usernames, document titles, or themes from a DB can **trigger cascading failures or leak data** while the system is unstable. Last-resort fallbacks must not depend on user data.

## 22. Caching, HTTP Headers, and Reverse Proxies on Render Errors

### 22.1. Prevent Unwanted Caching of Error Pages

~~~http
HTTP/1.1 500 Internal Server Error
Cache-Control: no-store
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
~~~

`Cache-Control: no-store` reduces the chance of browsers/proxies storing error responses; it does not replace **CDN cache keys, authentication, and cache policies** for personalized data. `nosniff` does not fix leaking stacks in the body.

### 22.2. Changing `Content-Type` Does Not Hide Content

`text/plain` stops browsers from parsing HTML, yet if the body still holds a `template path` or traceback, **the information remains publicly readable as text**. You must **remove sensitive information**, not merely switch MIME types.

### 22.3. Proxies Also Have Error Pages

Reverse proxies/CDNs may replace backend 500s with their own error pages. Audit **upstream hostnames, server signatures, internal headers, debug configs**, and caching. An app masking properly while a proxy leaks internal paths remains a gap.

### 22.4. Never Put Exceptions Into Redirect URLs

~~~text
AVOID:
  /error?reason=<raw exception message>
~~~

Query strings end up in browser history, logs, referrers, and analytics. When redirecting, send only **stable public codes and opaque references** with proper URL encoding.

## 23. HTML, JSON, GraphQL, and Other Error Channels

### 23.1. HTML

Use **static/approved error markup**. Never embed tracebacks in `<pre>` tags or HTML comments: HTML comments are still readable in page source.

### 23.2. JSON

~~~json
{
  "error": {
    "code": "DOCUMENT_RENDER_UNAVAILABLE",
    "message": "Unable to generate the document right now.",
    "requestId": "req-example-003"
  }
}
~~~

JSON serializers separate strings from JSON syntax, yet frontends must still render errors via **`textContent`/escaped interpolation**, never `innerHTML`.

### 23.3. GraphQL Errors

GraphQL errors normally carry `message` and may include `extensions`. Never push `TemplateError.message` or nested stacks into those fields:

~~~json
{
  "data": {
    "preview": null
  },
  "errors": [
    {
      "message": "Unable to generate preview.",
      "extensions": {
        "code": "DOCUMENT_RENDER_UNAVAILABLE"
      }
    }
  ]
}
~~~

Illustrative shape; actual API schema nullability and execution semantics govern data/error layout. Never expose `stacktrace`, `exception`, template paths, or nested causes in `extensions`.

### 23.4. SSE/WebSocket

For already-streamed responses, HTTP status cannot change post-commit. Define an **error event/message** containing only code/request ID, then clean up/close per protocol. Never broadcast raw stacks to channels or other tenants.

### 23.5. Emails and Support Notifications

Document failure emails should not attach raw template sources/contexts. Use a request ID and an authorized investigation tool rather than embedding stacks in easily forwarded emails.

## 24. Authorization and Resource Existence

Rendering often happens after selecting an invoice, account, template, or theme. If the error mapper reflects resource state, it can become an **enumeration channel**.

### 24.1. Two Cases Requiring Identical Policy

~~~text
Case A: invoice 42 exists but belongs to tenant B
Case B: invoice 42 does not exist
~~~

If existence is sensitive, public outcomes must be unified per policy (e.g., 404 in both cases). Never return "Invoice 42 belongs to B" or "B's partial not available". Review **status, body, headers, and timing**, without promising strictly constant timing unless specifically engineered.

### 24.2. Authorize Before Loading/Compiling Custom Templates

If the client submits a template ID:

1. Authenticate actor.
2. Look up template within allowed tenant/resource scope.
3. Authorize **read/edit/preview** for the operation.
4. Load/compile only authorized templates.
5. Unauthorized errors must never return loader paths/source code.
6. Logs/diagnostics remain tenant-access-controlled.

### 24.3. Template Loading Does Not Replace Authorization

A missing-partial error does not prove no data leaked: the application may have fetched, logged, or sent partial data before erroring. Error handling must align with **data authorization** and the response lifecycle.

## 25. Localization, Branding, and Template Variants

Multilingual or multi-brand apps may pick templates based on `locale` and `theme` inputs.

### 25.1. Never Concatenate Raw Input Into Template Paths

~~~javascript
// AVOID:
const view = "templates/" + req.query.locale + "/" +
             req.query.theme + "/invoice";
~~~

Even if the server ultimately returns a generic error, **arbitrary template path resolution** enables path traversal, resource probing, or unauthorized template selection.

### 25.2. Map Permitted Values

~~~javascript
const ALLOWED = {
  vi: { standard: "invoice/vi/standard" },
  en: { standard: "invoice/en/standard" }
};

function selectInvoiceTemplate(locale, theme) {
  const chosen = ALLOWED[locale]?.[theme];
  if (!chosen) throw new TypeError("Invalid view preference");
  return chosen;
}
~~~

Only **server-owned constants** reach the loader. Never reflect `"tried paths"` or internal partial names when a value is unsupported.

### 25.3. Static Fallback Locale

If an error page cannot be found for the approved locale, use a **static default language** bundled in the app. Never let an error page probe hundreds of template paths or call a CMS/network when the renderer is failing.

## 26. Email, PDF, and Background Jobs: Template Errors Can Persist

An email/PDF worker can store error text in a database that a job-status API returns later. This is a **second-order disclosure path**.

### 26.1. Separate Public and Restricted Fields

~~~text
render_jobs:
  id, tenant_id, actor_id, status = FAILED
  public_reason_code = DOCUMENT_RENDER_UNAVAILABLE
  correlation_id = ...
  restricted_diagnostic_ref = ...  # Internal only
~~~

**Never save verbatim `exception.message` as `public_error_message`**. A broad-privilege worker must not pass full stacks/contexts back to the job creator.

### 26.2. Partner Webhooks

Webhook failure payloads should contain only **approved reason codes and reference IDs**, never internal template paths. Partners may log webhooks or forward them to downstream systems.

### 26.3. HTML-to-PDF Renderers

Errors can contain local asset paths, internal URLs, or browser console messages. Never reflect them in PDF download APIs; enforce **network/file isolation, asset URL policies, quotas**, and generic error mapping.

### 26.4. Selective Retries

Deterministic syntax errors are usually **not resolved by retrying the same template**. Retry only appropriate transient, idempotent failures with backoff, max attempts, and dead-letter/quarantine queues.

## 27. Resource Limits for Errors and Debug Feedback

Error handling also consumes CPU/RAM/network: building tracebacks, serializing context, sending telemetry, rendering fallbacks, and retrying.

### 27.1. Pre-Render Budgets

- Max template source bytes if users can author templates.
- Max include/partial depth and recursion.
- Max rendered output bytes.
- Worker CPU/wall-clock/memory quotas.
- Max preview requests per actor/tenant.
- Limits on DB/network/filesystem helpers.
- Error telemetry rate, concurrency, and quotas.

### 27.2. Editor Feedback Must Also Be Bounded

When returning line/column for user-owned templates, cap diagnostic counts, snippet lengths, and preview frequency. Never return entire source files or environment variables in error bodies.

### 27.3. Log Amplification Example

~~~text
1,000 errors/sec × 100 KB trace/context
  = 100 MB/sec of logs excluding overhead
~~~

Illustrative arithmetic only. Attackers do not need to see stacks to trigger **log amplification, alert fatigue**, or inflated APM bills.

### 27.4. HTTP Timeouts Do Not Cancel Server Renders by Default

If a client disconnects while a worker keeps running, CPU and privileges continue executing. Enforce true cancellation in workers/engines or process isolation when engines lack reliable bounds.

## 28. Environment-Specific Debug Modes

| Environment | Purpose | Policy |
| --- | --- | --- |
| Developer local | Debug on trusted machine with synthetic data. | Detailed diagnostics restricted locally. |
| CI/tests | Run tests and regression checks. | Controlled logs; public responses remain generic. |
| Staging | Mirror production. | No public debuggers; synthetic/minimized data. |
| Production | Serve customers and handle incidents. | Minimal public errors, restricted logs, no interactive debugger. |
| Support tools | Lookup via request ID. | RBAC, auditing, expiry, and data minimization. |

### 28.1. `DEBUG` Is More Than One Flag

Review: Flask debuggers; Express default error handlers; Spring error attributes; SSR dev overlays/source maps; APM capture of locals/headers/bodies; reverse proxy debug pages; feature flags. An app with `DEBUG=false` can still leak data if an upstream layer emits tracebacks.

### 28.2. Never Enable Debug via Client-Supplied Headers

Headers like `X-Debug: true` do not prove the caller is a developer. Privileged diagnostic flows require **authentication, authorization, private networking, and auditing**.

### 28.3. Staging Can Still Hold Sensitive Data

Never use real production secrets/customer records for debugging if the environment lacks equivalent protections. A trace from staging is still a disclosure if it contains sensitive data.

## 29. Template Error-Handling Code Review Flow

~~~text
Untrusted request / stored input
  |
  v
Authenticate + authorize + DTO validation
  |
  v
Trusted template selection + bounded context
  |
  v
Render / helper / partial
  | success                       | failure
  v                               v
Contextual output encoding      Classify exception
  |                               |
  v                         +-----+-----+
Successful response         |           |
                            v           v
                     Restricted log    Safe static HTML / JSON
                     with RBAC          no path/source/stack
~~~

### 29.1. Questions Reviewers Must Answer

1. Who can modify template source, template IDs, helpers, and context values?
2. Are templates chosen via an allowlist or authorized IDs?
3. Are request/session/config/db objects passed into render contexts?
4. Where can exceptions arise across loaders, parsers, helpers, DBs, serializers, and streams?
5. Does anything emit `err.message`, `error.stack`, raw ASTs, code frames, or contexts?
6. Do fallbacks depend on the same failing engine, DB, or network?
7. Once a response commits, do handlers avoid appending raw diagnostics?
8. Do logs/APM capture local variables, bodies, headers, SQL, or URLs?
9. Are exceptions stored in job statuses, emails, or public webhooks?
10. Do clients/editors receive diagnostics solely for templates **they own**?
11. Does the frontend render public error messages via `innerHTML`?
12. Can statuses, caching, or error proxies leak extra information?
13. Do negative tests verify **final responses and zero unexpected side effects**?

### 29.2. Check Exception Causes and Nested Wrappers

A `TemplateError` can wrap SQL/URL/file errors. If a handler inspects `cause.message` or `innerError` to be "more helpful", it can expose underlying systems. Keep nested causes/stacks out of public responses.

### 29.3. Do Not Depend on Current Exception Formatting

Framework upgrades can alter messages from "Render failed" to "Failed in template path X line Y". **Never rely on raw messages as a public error contract**; map through reason codes for durability.

## 30. Case Study: Invoice Rendering Error Exposes Backend Structure

A SaaS product lets customers view invoices via `GET /invoices/{id}/html`. The server uses an internal template, passing an `invoice` object, viewer details, and formatters.

### 30.1. Problematic Flow

~~~text
Client requests invoice ID
  -> controller loads invoice from repository
  -> invoice.html template
  -> helper paymentLabel(invoice.payment)
  -> helper throws exception containing internal field name
  -> handler returns "<pre>" + exception.stack + "</pre>"
~~~

A helper error unrelated to SSTI still exposes **paths, template filenames, line numbers, helper names, and even sensitive field names**. If the stack/message incorporates part of `invoice.payment` or client input, raw string concatenation into HTML can also create **XSS via the error page**.

### 30.2. Minimum Required Controls

1. Authenticate actor and **authorize the invoice by tenant/resource** before rendering.
2. Select template source server-side, never concatenating paths from `id`/`theme`.
3. Context DTO includes only fields the page is permitted to show; never raw payment tokens.
4. Helpers never access arbitrary service objects selected by the template.
5. Render-before-send where reasonable, with output/time budgets.
6. Catch errors and map to `DOCUMENT_RENDER_UNAVAILABLE`, **never copying exception messages**.
7. Return a static fallback HTML page with an appropriate HTTP status.
8. Log with request ID, operation label, and reason code; never raw invoices/context.
9. Ensure API/GraphQL/job status or notification emails do not emit stacks via side channels.
10. Add regression tests for helper failures, cache headers, and zero raw error details.

### 30.3. When Users Can Edit Their Own Invoice Templates

The problem shifts: users may need line/column errors within template source they authored. That **grants no permission** to view server partials or secret context. Use an editor/preview endpoint separate from the live invoice endpoint, with sample data, restricted template capabilities, and template ID/version authorization.

### 30.4. Test Evidence

Have a fake helper throw an exception containing an internal marker:

~~~text
marker = "INTERNAL_TEMPLATE_PATH_DO_NOT_DISCLOSE"
~~~

Call the endpoint with a test client and verify:

- The response contains no marker, exception class, path, or stack.
- HTTP status and `Content-Type` match contract; `no-store` where applicable.
- Unauthorized users cannot force lookup/rendering of another tenant's invoice.
- Restricted logs contain the request ID and reason code, without the marker or raw context.
- When helpers fail, the system does not fall back to raw template mode or infinite retries.
- Frontend displays the error code as text, not HTML.

This is a **test with synthetic data**, requiring no SSTI payloads to prove error-path confidentiality.

## 31. Test Matrix for Not Exposing Template Details

| Source/Error | Test Scenario | Outcome to Prove |
| --- | --- | --- |
| Missing template | Server-owned template name missing | Generic public error, no loader search paths. |
| Missing partial | Include does not exist | No partial/layout paths leaked. |
| Template syntax | Broken expression in internal artifact | No source/line/AST returned to public users. |
| Undefined variable | Template references missing field | No context keys or object classes leaked. |
| Helper exception | Helper throws error with raw SQL | Query/DB credentials not reflected. |
| Upstream network | Helper fetch fails on internal URL | No hostnames/headers/tokens leaked. |
| File permission | Loader cannot read template asset | No filesystem paths or OS permissions leaked. |
| Custom filter | Filter throws exception marker | Marker absent from body/cache headers. |
| Generic 500 | Non-`TemplateError` exception | Outer error pipeline still returns generic message. |
| Error handler failure | Fallback path throws exception | No recursion, no public traceback. |
| Response committed | Partial HTML streamed, then errors | No stack appended to body. |
| SSR component | Error boundary receives stack | Fallback displays no stack/source map. |
| Debug flag | Client sends `debug=1` | Does not enable interactive debugger. |
| Debug header | Client sends `X-Debug: true` | Does not increase detail without real privileges. |
| Production overlay | Framework runs in production | No public dev overlay/code frames. |
| HTML error sink | API error holds markup-like text | Frontend uses escaped text, never raw HTML. |
| JSON error | API returns JSON failure | No `stack`, `path`, `templateSource`. |
| Problem Details | `detail`/extensions | Raw exceptions not copied. |
| GraphQL errors | Resolver/template processing fails | No stacks/context in `extensions`. |
| Job status | PDF worker fails | Public job error has only code and ID. |
| Email failure | Email worker fails | Email/webhook contains no raw template errors. |
| Authorization | Tenant A queries B's template | No diagnostics/source from B. |
| Missing vs. hidden | Two sensitive existence states | Public responses follow consistent policy. |
| User editor | User-owned template syntax error | Only sanitized/bounded line/column within scope. |
| Server partial in editor | Error occurs inside internal include | Server partial source not exposed. |
| Preview context | Template editor gets mock data | Cannot inspect live secrets/service objects. |
| Context logging | Context has fake token marker | Log does not record marker. |
| APM collection | Agent captures args/locals | Secret fields not collected. |
| Trace access | User without support rights | Cannot open internal diagnostics via request ID. |
| Log forging | Message holds newlines/control chars | Structured logger creates no forged records. |
| Error storm | Burst of malformed previews | Error rate/telemetry bounded. |
| Cache | 500 on personalized endpoint | Error not accidentally public-cached. |
| Redirect | Error redirects to error page | No raw exception in URL query. |
| CSP | Error page renders in browser | Appropriate CSP; never substitutes for encoding. |
| Code upgrade | Framework alters exception formatting | Public responses stay stable. |
| Third-party library | Renderer/logger changes defaults | Tests catch raw stacks/args being exposed. |
| Multi-consumer | Web, admin, PDF, email share data | Every error channel honors its contract. |

### 31.1. Positive Tests Matter Too

- Users see clear, readable messages rather than blank pages.
- Request IDs propagate properly and can be found in support tooling.
- API clients receive stable error codes to display/retry appropriately.
- Users **authorized to edit templates** still receive syntax feedback for source **they own**.
- Real errors are captured by internal metrics/logs without turning on debug in production.
- No retry storms or infinite error-handler recursion occur.

### 31.2. Asserting on Body Alone Is Insufficient

An error may stay out of HTML bodies yet surface in **response headers, redirect `Location`, cookies, GraphQL extensions, SSE events, log records, APM, or job statuses**. Integration tests must cover **every channel relevant to the reviewed feature**.

### 31.3. Test Failures Before and After Commit

Use test fixtures for render failures **before sending bytes** and failures **after streaming starts**. Before commit, expect generic status/body; after commit, status cannot change, so verify **no raw diagnostics are appended and cleanup runs**.

## 32. Unit Tests: Verify Public Error Mapping Does Not Reflect Exceptions

Isolate **public error contract construction** into small functions testable against fake exceptions containing sensitive data. Data-only Python example:

~~~python
from dataclasses import dataclass

PUBLIC_MESSAGES = {
    "DOCUMENT_RENDER_UNAVAILABLE": (
        "Unable to generate the document right now."
    ),
    "INVALID_DOCUMENT_OPTIONS": (
        "Invalid document options."
    ),
}

@dataclass(frozen=True)
class PublicError:
    code: str
    message: str
    request_id: str

def safe_public_error(
    code: str,
    request_id: str
) -> PublicError:
    # Caller must classify error with a server-owned code.
    if code not in PUBLIC_MESSAGES:
        code = "DOCUMENT_RENDER_UNAVAILABLE"

    # Correlation ID issued by trusted server middleware.
    if (type(request_id) is not str or
        len(request_id) > 64 or
        not request_id.isascii() or
        not request_id.isalnum()):
        raise ValueError("Invalid server correlation ID")

    return PublicError(
        code=code,
        message=PUBLIC_MESSAGES[code],
        request_id=request_id,
    )
~~~

### 32.1. Basic Unit Tests

~~~python
def test_public_error_has_no_technical_details():
    fake_internal_exception = RuntimeError(
        "INTERNAL_TEMPLATE_PATH_DO_NOT_DISCLOSE " +
        "/srv/app/templates/invoice.html " +
        "secret_token=FAKE_SECRET"
    )

    response = safe_public_error(
        "DOCUMENT_RENDER_UNAVAILABLE", "reqabc123"
    )
    payload = {
        "error": {
            "code": response.code,
            "message": response.message,
            "requestId": response.request_id,
        }
    }

    rendered = str(payload)
    assert "INTERNAL_TEMPLATE_PATH" not in rendered
    assert "/srv/app/templates" not in rendered
    assert "FAKE_SECRET" not in rendered
    assert str(fake_internal_exception) not in rendered

def test_unknown_code_maps_to_safe_default():
    response = safe_public_error(
        "org.example.jinja2.TemplateError", "reqabc123"
    )
    assert response.code == "DOCUMENT_RENDER_UNAVAILABLE"

def test_untrusted_request_id_is_rejected():
    for candidate in (
        "line1\nline2",
        "../../trace",
        "contains space",
        "",
        "A" * 65,
    ):
        try:
            safe_public_error(
                "DOCUMENT_RENDER_UNAVAILABLE", candidate
            )
        except ValueError:
            pass
        else:
            raise AssertionError("Unsafe ID should be rejected")
~~~

### 32.2. Example Limitations

- `fake_internal_exception` is a **test fixture**, not an input passed into the mapper; that isolation is the property being demonstrated.
- The logic produces no HTTP responses, statuses, headers, or logs; integration tests still must cover controllers/error handlers.
- `request_id` is server-issued rather than taken from unvalidated request headers; validation here adds defense in depth without replacing provenance.
- A plain dataclass is not an HTML encoder; when displaying `message` or IDs in HTML, still use **text sinks/escaped interpolation**.

### 32.3. Testing With Spies/Mocks

When template syntax fails or a user lacks permission, test **the number of service/DB calls** as well as output. Do not assert 500 alone. For unauthorized users, **never render source first and only later decide to forbid it**.

### 32.4. Do Not Put Live Exploit Payloads Into Production Tests

Non-disclosure can be proven with a **fake internal marker** in an exception. You do not need SSTI gadgets, live secrets, or user PII in tests. For resource/DoS limits, use hard-budgeted fixtures in labs/staging.

## 33. Incident Response When Template Details Have Leaked

### 33.1. Detection and Identifying the Leak Channel

Reports may look like:

- Browser screenshots showing stacks/code frames.
- JSON/GraphQL errors containing template paths.
- Job statuses or emails/webhooks holding context.
- APM/logging automatically capturing secrets.
- CDN/proxy error pages revealing upstream details.

Identify the **URL/operation, timeframe, environment, user scope, and engine/framework version**. Never paste raw secrets into tickets, chats, or new logs.

### 33.2. Initial Containment

1. Disable public debug overlays/interactive consoles if enabled.
2. Enable generic error mapping or static fallbacks in the proper places.
3. Block emitting raw `message`/`stack`/`context` in responses.
4. If traces hold PII/tokens, **restrict viewing permissions and retention** on the storage channel.
5. If SSTI is suspected, **assess template source provenance and privileges**, not only error masking.
6. Throttle repeated error-triggering requests and ensure logs do not grow unboundedly.

### 33.3. Assessing Impact Scope

- Did paths/framework metadata leak, or real PII/secrets?
- Did content include another tenant's/user's data?
- Did the leak reveal details aiding SSRF, path traversal, SSTI, or privilege escalation?
- Did the failure happen before or after commit/streaming?
- Did CDNs, browsers, proxies, APM, logs, or webhooks store/copy the response?
- Are there signs an attacker leveraged iterative feedback or follow-on actions?

### 33.4. Secret Rotation and Affected Party Support

If credentials/tokens genuinely leaked, **revoke/rotate** them per organizational procedure, evaluate session invalidation, and investigate unauthorized access. Never claim old secrets became safe merely because responses switched to generic messages.

### 33.5. Durable Remediation

Fix the **input-to-template boundary**, helper/context policies, safe fallbacks, logging/APM configs, and output sinks at the root. Add regression tests across **actual responses, stored job statuses, and monitoring** rather than testing only a single error helper.

### 33.6. Post-Incident Review

Incident reports should document root cause, what leaked, who could access it, exposure window, detection method, functioning controls, and prevention plans. Never include raw secrets in broadly distributed reports.

## 34. Common Misconceptions

**"Template exceptions only hold a short message."** False. Engines/frameworks can attach paths, lines, source frames, nested causes, or context.

**"Returning `error.message` is safe because it went through a JSON serializer."** False. JSON serializers protect JSON syntax, not the confidentiality of content.

**"Escaping a stack trace into HTML entities prevents information disclosure."** False. The stack remains readable as text; it is a confidentiality leak independent of XSS.

**"An HTTP 500 with a stack is normal."** Not on public endpoints. Clients need error contracts, not implementation internals.

**"Hiding stack traces fixes SSTI."** False. If user input is still compiled into template source or contexts retain dangerous capabilities, the vulnerability persists.

**"`TemplateNotFound` is non-sensitive because it's just a filename."** Not always. It can disclose internal paths, tenant artifacts, or unreleased feature names.

**"Every user allowed to preview can see helper context."** False. Permission to edit **templates you own** differs from permission to inspect server source, customer PII, or secrets.

**"`debug=1` in a query parameter is sufficient authorization for debugging."** False. Client-supplied flags do not prove authorization.

**"Setting `DEBUG=false` guarantees no traces appear."** False. Frameworks, middleware, SSR overlays, proxies, and APM can have independent channels.

**"Error pages using the same template engine are always safe."** False. When the engine is failing, the error template can itself throw and fall back to a trace.

**"Not leaking in responses means not leaking anywhere."** False. Stacks can still land in logs, APM, emails, job statuses, or GraphQL extensions.

**"Internal logs can hold anything."** False. Internal logs still involve RBAC, retention, multiple readers, and third-party agents; enforce data minimization.

**"Regex-redacting `password`/`token` names is enough."** False. Secrets can sit under unfamiliar keys or nested values. Reducing collection is stronger.

**"Exception class names make good public error codes."** False. That couples the API to the framework and exposes implementation details.

**"If an HTML fallback has no script, it needs no cache policy."** False. Error pages and upstream responses still require proper status/headers, especially in personalized flows.

**"A correlation ID grants permission to view traces."** False. The ID aids lookup; traces require independent authorization.

**"Syntax errors in user-owned templates must all be hidden."** Not necessarily. User editors can receive bounded, authorized line/column feedback on **their own source**, without exposing server partials/context.

**"Syntax errors should be retried until they succeed."** False. With the same source, syntax failures are deterministic; retrying wastes resources.

**"Changing to a generic exception message fixes past leaks."** False. Previously cached responses, traces, logs, or webhooks need assessment, revocation, and cleanup.

**"No SSTI means public template errors are harmless."** False. Confidentiality/stack leaks and log XSS can exist independently of SSTI.

**"GraphQL extensions can contain full debug objects because clients are developers."** False. Public extensions are still client-facing responses requiring an allowlist.

**"Email/PDF renderers don't need web error policies."** False. Worker errors surface via job statuses, emails, logs, webhooks, and admin UIs.

## 35. Pre-Merge Checklist

1. **Source:** Who can control template source, template IDs, and data context?
2. **Scope:** Is the actor authorized to view/edit/preview the selected template?
3. **Selection:** Are only allowlists or authorized stored template IDs used—never raw paths?
4. **Context:** Are session/config/db/service objects omitted when unneeded?
5. **Secret minimization:** Does the render context exclude unnecessary tokens/PII?
6. **Engine boundaries:** Is untrusted data prevented from compiling as source/expressions?
7. **Autoescaping:** Do HTML templates use proper contextual escaping?
8. **Error classes:** Are input, authorization, internal, and dependency failures separated?
9. **Public codes:** Do clients receive stable business error codes rather than engine class names?
10. **Public messages:** Do they omit raw exception messages, causes, and stacks?
11. **Template paths:** Are file/partial/loader search paths hidden?
12. **Source frames:** Are template sources, lines, and ASTs omitted from public endpoints?
13. **Editor scope:** Are diagnostics limited to user-owned templates and bounded by permission?
14. **Fallbacks:** Are last-resort pages independent of the engine, DB, and network?
15. **Error handler recursion:** Are fallback and logger failures tested?
16. **Response commit:** Do streaming failures avoid appending stacks and run cleanup?
17. **Statuses:** Do 4xx/5xx match semantics without fake 200s?
18. **Headers:** Are `Content-Type`, `Cache-Control`, `nosniff`, and proxy policies configured?
19. **URL redirects:** Are raw error messages kept out of query strings?
20. **JSON:** Do serializers emit only approved fields without `vars(exc)` or error spreading?
21. **GraphQL:** Are `errors.message`/`extensions` masked without exception objects?
22. **Frontend:** Do error messages go to text sinks rather than `innerHTML`?
23. **SSR:** Are dev overlays and component stacks non-public?
24. **Production debug:** Are interactive debuggers and source code frames disabled?
25. **APM:** Are headers/bodies/locals/contexts with secrets excluded from auto-capture?
26. **Logging:** Do logs use structured allowlisted fields without raw requests/stacks by default?
27. **Log security:** Are RBAC, tenant segmentation, retention, redaction, and auditing enforced?
28. **Log amplification:** Are error/telemetry rates and cost budgets enforced?
29. **Background jobs:** Do public statuses/webhooks/emails exclude internal diagnostics?
30. **PDF renderer:** Do errors omit filesystem/network URLs and credentials?
31. **Retries:** Are deterministic template errors prevented from causing retry storms?
32. **Resource budgets:** Are rendering, output size, preview rates, and worker cancellation bounded?
33. **Authorization:** Do error details avoid leaking resource existence outside policy?
34. **Parser/formatter upgrades:** Do regression tests catch framework exception format changes?
35. **Negative tests:** Are internal markers absent from bodies, headers, logs, and job statuses?
36. **Positive tests:** Do users see helpful messages and can support look up request IDs?
37. **Incident readiness:** Are secret rotation, cache cleanup, and triage procedures defined?
38. **Ownership:** Are clear owners assigned for public error contracts and restricted diagnostics?

## 36. Self-Assessment Questions

**Q1.** What does "not exposing template details" actually protect?

**Answer:** It protects paths/source/line/ASTs, framework internals, stacks, helper exceptions, render contexts, and secrets/PII that may surface when a template fails. Clients receive safe error codes rather than internal details.

**Q2.** Why is HTML-escaping a stack trace before displaying it still insufficient?

**Answer:** Encoding prevents the stack from being parsed as HTML, yet its text remains readable by users. That is information disclosure, independent of XSS.

**Q3.** If a Jinja2 error is caught and returns "Render failed", does that prove SSTI is absent?

**Answer:** No. You must verify whether data is compiled as template source, how powerful helpers/contexts are, and how templates are selected from input. Error masking only hides feedback.

**Q4.** Why should the last-resort error page be a static artifact?

**Answer:** If the template engine, DB, or helpers are failing, rendering an error template with those dependencies can cause recursion or stack leaks. Static fallbacks cut dependencies and keep responses stable.

**Q5.** Can a customer lacking permission to view another tenant's template ID receive "line 42 of B's template"?

**Answer:** No. Source/line diagnostics belong strictly to the authorized editor/resource, while unauthorized requests must obey existence-hiding and authorization policies.

**Q6.** Once HTTP 500 or 200 has started sending, can it be switched to 200 or 503 after a streaming failure?

**Answer:** Committed HTTP statuses cannot be changed. Use protocol-level errors, closing, and cleanup without appending raw stacks.

**Q7.** Why shouldn't raw `exception.message` go into GraphQL `extensions`?

**Answer:** `extensions` are part of the client-facing response. They can expose template paths/sources, internal SQL/URLs, or PII; include only allowlisted safe codes/metadata.

**Q8.** If users are allowed to author their own email templates, must all syntax feedback be hidden?

**Answer:** Not necessarily. Line/column errors within source the actor is authorized to view can be returned in a bounded way, without exposing server includes, privileged contexts, or raw engine stacks.

**Q9.** Why shouldn't internal logs automatically save the entire render context?

**Answer:** Contexts can hold tokens/PII/objects, and logs have different readers and retention periods than the app; over-collection expands disclosure surfaces and increases costs.

**Q10.** What test verifies a handler does not leak template paths?

**Answer:** Use a fake exception containing a synthetic marker/path, hit the real endpoint, and verify response bodies/headers, JSON/GraphQL/job statuses, and public logs omit the marker while status/error codes remain accurate.

**Q11.** Should sending `debug=true` grant a client permission to view tracebacks?

**Answer:** Never on the basis of a flag alone. Debug diagnostics require trusted identity, authorization, restricted environments, and auditing; public production endpoints must never enable debug from request input.

**Q12.** When a token leak via template errors is discovered, is switching to a generic response enough?

**Answer:** No. Revoke/rotate the token, audit storage channels like caches/APM/logs/webhooks, investigate access, and fix the root cause in the render context and error pipeline.

## 37. Key Takeaways

**Not exposing template details** applies to every error path when template loading, parsing, compilation, rendering, or helper execution fails. Users receive only **business messages and stable error codes**, keeping sources/paths/line numbers, stack traces, render contexts, and secrets out of public channels. Internal diagnostics also require **data minimization, RBAC, retention, auditing, and quotas**, rather than acting as an indiscriminate dump for every exception object.

**Proper design sequence:** authenticate and authorize resources/templates → select only approved template sources → pass minimal DTO/context → bound rendering work → on failure, classify and map to a public code → return a static fallback/JSON with proper status/headers → log minimized telemetry to restricted channels → clean up, apply bounded retries, and regression-test. Whenever data could be interpreted by an engine as template source or code, **fix the injection boundary** instead of merely masking errors.

This upholds the core principle of **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **untrusted data must never dictate interpreter syntax, execution capability, or privilege; and error information must never inadvertently become a channel exposing the very boundaries we protect.**
