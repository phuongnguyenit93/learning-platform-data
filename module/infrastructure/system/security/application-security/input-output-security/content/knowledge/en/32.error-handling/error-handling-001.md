# Secure Error Messages for Clients

In the SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY module, error messages are output data crossing a trust boundary. When a request fails, the client needs to know what happened and what it can do next; however, the response must not disclose stack traces, SQL queries, server paths, configurations, tokens, personal data, or details that help an attacker infer internal structure.

Secure design separates **internal errors** from **public messages**. The server preserves the technical root cause for diagnosis in a controlled logging system, maps the error to a stable code and user-appropriate content, and serializes it according to the exact response context. A useful message typically states the corrective action, such as "The file exceeds the allowed size," instead of revealing which parser or filesystem threw an exception.

Secure error messages do not mean every error must be vague. Validation errors can specify which field needs correction; permission errors can guide the user to sign in or contact an administrator; unexpected system errors need a generic message along with a reference code. The level of detail must be based on the error type, recipient, allowed disclosure data, and API contract.

## 1. Goals of Error Messages

An error response must simultaneously satisfy four goals:

1. **Actionable:** users understand the next step, or clients have a code for programmatic handling.
2. **Non-leaking:** the response contains only publicly approved information.
3. **Consistent:** the same error category has a stable status, error code, and structure.
4. **Safe at the sink:** messages are serialized/encoded appropriately for where they appear, such as JSON, HTML, headers, or logs.

For example, when an uploaded file is too large, an appropriate message might be "The file exceeds the 20 MB limit." There is no need to state that the UploadLimitFilter middleware threw a PayloadTooLargeException in a specific class. If the database is unavailable, the user can receive "The service is temporarily unable to process the request. Please try again later" along with a reference code; the operations team traces the cause from internal logs.

An error response should not become a channel for probing configuration or data state. Do not let messages disclose table names, record counts, whether an account exists, where physical files reside, which library versions are in use, or which internal code branch a request reached.

## 2. Separating Internal Errors and Public Errors

Internal exceptions and error objects are usually much richer in information than what the client needs. For example, an exception may contain:

- Stack traces, class names, and method names.
- SQL statements, table names, columns, or constraints.
- Absolute paths, bucket names, hostnames, or private IPs.
- Connection strings, API keys, access tokens, or cookies.
- Request bodies, query parameters, and user-entered field values.
- Library names, runtime versions, or environment configurations.
- Internal IDs, tenant identifiers, or another user's data.

Do not put the raw exception message into the response. Instead, construct an independent **public error model**:

| Component | Purpose | Sent to client? |
|---|---|---|
| Internal exception/cause | Preserves technical root cause | No |
| Internal error category | Categorizes for operations and alerting | Only after mapping to a public code |
| HTTP status | Describes outcome per HTTP semantics | Yes |
| Public error code | Enables stable client handling | Yes |
| Public message | Guides the user | Yes, after approval |
| Safe field errors | Indicates fields needing correction | Yes, if no data is leaked |
| Correlation ID | Links response to logs | Yes, if the ID contains no secrets |
| Stack trace/diagnostic context | Supports investigation | No |

For example, internally you might record DatabaseConstraintViolation and the constraint name; the public error model only contains DUPLICATE_RESOURCE with the message "This information is already in use." The client does not need to know the database schema structure to correct the operation.

Do not create a public error by copying the entire exception and deleting a few sensitive fields. A safer approach is to build a new object from an allowlist of public fields.

## 3. Categorizing Errors Before Generating Messages

Messages should be selected based on an identified error category, not arbitrary exception contents.

A basic taxonomy:

| Error Category | Example | Appropriate Public Content |
|---|---|---|
| Request malformed | Malformed JSON, unsupported media type | "The request is not in a supported format." |
| Validation | Name too long, missing field | "Display name must not exceed 80 characters." |
| Authentication | Expired session, missing credentials | "Please sign in to continue." |
| Authorization | No permission to perform action | "You do not have permission to perform this action." |
| Resource unavailable | Resource not found or not permitted to view | "Resource not found." |
| Conflict | State is no longer valid | "Data has changed. Please reload and try again." |
| Rate limit | Request limit exceeded | "You are acting too quickly. Please try again later." |
| Dependency unavailable | Dependent service temporarily failing | "Service temporarily unavailable." |
| Unexpected server error | Unexpected exception | "An error occurred. Please try again or contact support." |

Each category may have more detailed codes, but messages must be authored according to product intent and information disclosure policy. Do not use error.message as a taxonomy because library messages can change across versions, languages, or input data.

## 4. Distinct Roles of HTTP Status and Public Error Code

The HTTP status describes the outcome at the protocol level; the public error code describes the error type per the application contract. Clients should rely on both.

| Status | Common Meaning | Example Public Code |
|---:|---|---|
| 400 | Request malformed or fails syntax rules | INVALID_REQUEST |
| 401 | Unauthenticated | AUTHENTICATION_REQUIRED |
| 403 | Authenticated but unauthorized | FORBIDDEN |
| 404 | Resource does not exist or is hidden by policy | RESOURCE_NOT_FOUND |
| 405 | HTTP method not supported | METHOD_NOT_ALLOWED |
| 409 | Conflict with current state | RESOURCE_CONFLICT |
| 413 | Request too large | REQUEST_TOO_LARGE |
| 415 | Request media type not supported | UNSUPPORTED_MEDIA_TYPE |
| 422 | Content parseable but invalid per schema/business rules | VALIDATION_FAILED |
| 429 | Rate limit exceeded | RATE_LIMITED |
| 500 | Unexpected server error | INTERNAL_ERROR |
| 503 | Service temporarily unavailable | SERVICE_UNAVAILABLE |

The convention of 400 versus 422 for validation must be documented in the API contract and applied consistently. Do not return status 200 for a failed operation and require the client to read a success=false field; that breaks monitoring, caching, and client handling of HTTP semantics.

Do not let public error codes change based on exception class or method names. Public codes must remain stable across refactors and library updates. For example, INTERNAL_ERROR should stay the same code even if the internal cause changes from a database timeout to a failure in another dependency.

## 5. Public Error Contract for APIs

A JSON API can use Problem Details per RFC 9457 (application/problem+json) or a clearly documented custom envelope. Regardless of the format chosen, outgoing fields must be built from the public model.

Example:

```json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "code": "VALIDATION_FAILED",
  "correlationId": "req-7f31",
  "errors": [
    {
      "field": "displayName",
      "code": "TOO_LONG",
      "message": "Display name exceeds the allowed length."
    }
  ]
}
```

In this example:

- type, title, status, detail, and instance (if used) follow the Problem Details contract.
- code, correlationId, and errors are API-defined extensions.
- field must come from server-side schema/path mapping.
- message must be an approved message, not an exception message.
- Do not return raw input, stack traces, or internal causes.

The response must set the exact Content-Type, such as application/problem+json; charset=utf-8. Serialize using a standard JSON serializer, never manual JSON string concatenation. If the client displays the message in a browser, the client must render it as text; JSON serialization does not make a string HTML-safe.

Do not expose the entire validator error object externally. Some validators may include params, schema fragments, input values, or long attacker-controlled property paths. Map internal keywords to public codes and limit the number of field errors.

## 6. User-Facing Messages: Clear Action, No Mechanism Disclosure

A good message states what the user can understand or fix. It avoids unnecessary implementation details.

| Inappropriate Message | Better Public Message |
|---|---|
| SQLSTATE 23505 on users_email_key | "This email is already in use." |
| ENOENT: no such file or directory /srv/app/data/tenant-42/a.pdf | "The requested file was not found." |
| JWT signature verification failed at AuthMiddleware | "Your session is no longer valid. Please sign in again." |
| NullReferenceException in BillingService.cs:184 | "Unable to complete the payment request at this time." |
| Parser rejected object at byte offset 4812 | "The file is not in a supported format." |
| Permission denied for bucket private-prod-03 | "You do not have permission to access this resource." |

Do not intentionally make messages meaningless. For fixable errors, state the specific condition: maximum size, required field, accepted format, or recovery step. For unexpected errors, use a generic message and a correlation ID.

Do not reveal internal protection rules if doing so helps an attacker infer or bypass controls. For example, on login failure, the message should not confirm whether an email exists. When a resource belongs to another tenant, the message should not say "the document exists, but you do not have permission."

## 7. Validation Errors: Specific Enough Without Reflecting Input

Validation errors can usually specify the field and the failed condition:

- displayName exceeds the maximum length.
- email is not in a supported format.
- quantity must be an integer greater than 0.
- file exceeds the size limit.

However, do not include the raw user-submitted value in the message. For example, avoid "Value <script>... is invalid" because the message may be displayed in HTML, logs, or dashboards and create XSS. Also avoid returning full values of passwords, tokens, card numbers, personal information, or file contents.

Designing validation responses:

1. Field keys come from the server-side schema or an approved mapping.
2. Error codes belong to a stable enum.
3. Messages are generated from controlled templates, without concatenating raw input.
4. Limit the number of errors, field path length, and total response size.
5. Do not return sensitive fields or internal schemas.
6. Do not allow the request to determine HTML attribute names or template fragments.
7. If limits must be stated, read limits from publicly approved business configuration.

Example message template:

```text
PUBLIC_CODE: STRING_TOO_LONG
PUBLIC_MESSAGE: "Display name must not exceed 80 characters."
FIELD: "displayName"
```

Do not return a message like "Field [raw-key-from-request] contains invalid value [raw-value]" if both key and value can be controlled by an attacker. For nested paths, map schema paths to public field names or truncate per an allowlist.

## 8. Authentication and Account Enumeration

Messages related to login, registration, password recovery, and account verification can create an account enumeration channel.

For example, if the server returns:

- "Email does not exist" when the address is unregistered.
- "Incorrect password" when the address is registered.

An attacker can probe a list of emails using the responses. For sensitive flows, use a consistent message such as "If the information matches an account, we will send further instructions." Consider keeping status/body shape and timing characteristics consistent enough to reduce enumeration; do not rely on identical messages if status codes or side effects still reveal clear differences.

For authenticated APIs:

- 401 for missing/invalid credentials per contract.
- 403 for an authenticated actor lacking permission.
- 404 may be used to hide resource existence if policy requires it.
- Do not return tokens, session IDs, or signature details.
- Do not put recovery URLs containing tokens into logs or error responses.
- Do not disclose tenant, owner, or status of resources not belonging to the caller.

Browser messages can instruct the user to sign in again. API clients should receive stable codes and appropriate statuses to handle refresh tokens/sessions per the published flow.

## 9. Authorization and Resource Hiding

Error messages must respect resource protection policies. When a caller requests an object that does not exist or is not permitted to view, sometimes the same 404 public response is returned to avoid confirming existence.

For example, instead of returning "File exists in another tenant, but you do not have permission," the response can be:

```json
{
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "detail": "The requested resource was not found.",
  "correlationId": "req-7f31"
}
```

Choosing 403 versus 404 depends on the threat model and product; not every endpoint needs to hide resources. What matters is applying the policy consistently across read, update, delete, download, and pre-signed URL creation.

Do not allow error responses to contain owner names, tenant IDs, storage keys, buckets, moderation statuses, or internal metadata if the caller is not authorized to view them. Do not let messages confirm resource existence merely because lookup occurred before authorization.

## 10. Unexpected System Errors: Generic Messages

When encountering an unexpected exception, the client does not need to receive the technical root cause. A public response can be:

```json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "detail": "An error occurred while processing the request. Please try again later.",
  "correlationId": "req-7f31"
}
```

Do not include the following in responses:

- Stack traces, call stacks, or source code lines.
- SQL queries, parameters, or database/schema/constraint names.
- Absolute filesystem paths, bucket names, or internal hostnames.
- Connection strings, environment variables, keys, tokens, cookies, or secrets.
- Framework/library exception messages.
- Sensitive request bodies or headers.
- Internal service names, topology, or private addresses.
- Debug flags, library versions, or unnecessary configuration.

Do not display a debug page simply because a production environment encounters an exception. Debug pages must be disabled in production, and the error handler needs a safe fallback if the primary template/renderer also fails.

## 11. Retries, Rate Limits, and Dependency Errors

Some errors need to guide the client on when to retry:

- 429 may include Retry-After per the rate-limit policy.
- 503 may include Retry-After if the system has a reasonable estimate.
- 500 should not encourage unlimited retries by default.
- Validation, authentication, or authorization failures generally must not be retried with the exact same request without changing conditions.
- Conflicts may require the client to reload the latest state before resubmitting.

Messages should state a concrete action, such as "You have sent too many requests. Please try again in a few minutes." Machine-readable clients must rely on status/code/headers, not parse natural-language prose to decide whether to retry.

Do not expose dependency names or outage details to clients unnecessarily. Internally, you can log dependency category, timeout duration, and circuit-breaker state. The public response should only state that the service is temporarily unavailable.

## 12. Output Encoding for Error Messages

Error messages often contain field names, display names, or messages generated from input data. Even when a public error model is approved, each output sink still requires its own encoding.

| Output Sink | Handling |
|---|---|
| HTML body text | Template auto-escaping or DOM textContent |
| HTML attribute | Attribute encoding; place value in quoted attribute or use DOM API |
| JSON response | Standard JSON serializer |
| JavaScript | Avoid direct interpolation; pass data via safe JSON serialization or DOM API |
| URL/query | Use URL API to encode each component and validate scheme/host |
| HTTP header | Dedicated API/framework header methods; reject CR/LF/control characters |
| Log | Structured logging, length limits, and control character handling |
| Dashboard | Re-encode for HTML context when rendering logs |

JSON encoding only protects JSON structure. It does not make a string HTML-safe. If the frontend takes detail and assigns it to innerHTML, XSS can still occur.

Do not store HTML-encoded messages in an error catalog and reuse them in JSON, logs, or headers. The error catalog should store plain message/domain text; encoders are applied at the final sink.

## 13. Safely Rendering HTML Errors

HTML error pages must use fixed templates with auto-escaping. Never build HTML pages by concatenating messages into strings.

Example:

```html
<main>
  <h1>{{ error.title }}</h1>
  <p>{{ error.detail }}</p>
  <p>Reference code: {{ error.correlationId }}</p>
</main>
```

Illustrative syntax depends on the template engine. Auto-escaping must be enabled, and safe, raw, or unescaped interpolation filters must not be used for error messages. If the page has a support link, the target route must be server-configured; do not construct href values from exceptions or request-supplied URLs.

If a browser form needs to display per-field errors, use server-side field mapping and render messages as text. Do not reflect passwords, tokens, or file contents. If echoing back a non-sensitive user-entered value, limit its size and let the template encode it for the right context.

Error pages also need Content-Type text/html; charset=utf-8, security headers, and an appropriate cache policy. Do not return HTML under a JSON Content-Type or rely on browser sniffing to determine interpretation.

## 14. JSON Errors Are Unsafe When Rendered Improperly by Frontend

A JSON serializer guarantees a body conforms to JSON grammar; it does not control how the JavaScript client uses the fields.

Safe:

```javascript
const message = document.createElement("p");
message.textContent = problem.detail;
errorPanel.replaceChildren(message);
```

Unsafe:

```javascript
errorPanel.innerHTML = problem.detail;
```

Do not pass public messages into innerHTML, document.write, event handler attributes, or script sources. If rich error presentation is needed, use static components/templates with separate text fields; do not allow the server to send arbitrary HTML fragments in the message field.

UI frameworks may auto-escape text interpolation, but that mechanism must be understood per framework and context. Raw HTML directives or dangerouslySetInnerHTML still require a dedicated sanitizer and markup allowlist if user-generated HTML is truly needed.

## 15. Correlation IDs and Support Guidance

A correlation ID allows users to report an error without receiving internal information. The ID should be generated using an appropriate random source or a securely configured tracing system, with a bounded length and simple charset.

A response might display:

```text
Reference code: req-7f31
```

Support can use that code to look up internal logs, while the client cannot infer user IDs, tenants, sensitive timestamps, or secrets from the ID. Do not use session IDs, emails, access tokens, or predictable sequential numbers as correlation IDs.

If the client sends a request ID via a header, the server must validate its format/length and decide whether to trust it or replace it with a server-generated ID. Do not write arbitrary strings containing CR/LF into logs. For distributed tracing, do not expose full trace baggage or internal span metadata.

Messages should instruct how to contact support and ask for the correlation ID. Never ask users to send passwords, tokens, cookies, or full request bodies over email/chat for troubleshooting.

## 16. Internal Logging: Preserving Diagnostics, Protecting Data

Hiding details from the client does not mean skipping logging the root cause. Internal logs need enough data for operations but must have access control, retention, redaction, and integrity controls.

Structured log example:

```json
{
  "event": "request_failed",
  "correlationId": "req-7f31",
  "route": "profile.update",
  "status": 500,
  "publicCode": "INTERNAL_ERROR",
  "internalCategory": "DEPENDENCY_FAILURE",
  "exceptionType": "DatabaseTimeoutException",
  "durationMs": 1200
}
```

Stack traces can be stored in appropriately protected logs when needed for diagnosis. Avoid logging:

- Passwords, access tokens, refresh tokens, session cookies, or API keys.
- Authorization headers, secret query parameters, or signed URLs.
- Full request/response bodies if they contain PII or file contents.
- Payment data or sensitive identifiers.
- Raw error messages that might contain attacker input.
- Unhandled CR/LF and control characters.

Use a structured logger instead of string concatenation. Limit field lengths and redact before logging. If a value must be recorded for investigation, consider masking, keyed/purpose-built hashing, or storing it in a tightly access-controlled forensic system. Do not put raw payloads into metric labels or tracing baggage.

## 17. Centralized Error Handler and Safe Fallback

A centralized error handler applies the same mapping and policy across all routes. A reference pipeline:

```mermaid
flowchart TD
    A[Request failed] --> B[Classify internal error]
    B --> C[Preserve cause in controlled log]
    C --> D[Map status and public error code]
    D --> E[Build public error model from allowlist]
    E --> F[Select HTML or JSON per route contract]
    F --> G[Encode/serialize per sink]
    G --> H[Security headers and cache policy]
    H --> I[Response to client]
    C --> J[Correlation ID and structured log]
```

Components that should be separated:

- Exception mapper classifying technical/business errors.
- Public error catalog containing approved codes, statuses, and messages.
- Validation mapper translating schema errors to public field codes.
- Representation renderer producing HTML or JSON per endpoint.
- Output serializer/encoder handling the sink.
- Logging layer storing cause, correlation ID, and redacted diagnostic context.
- Fallback renderer returning minimal content if the primary error handler fails.

The fallback must not depend on databases, caches, or localization services that may be failing. Static messages in a default locale can be used if the translation service is unavailable. Do not serialize exception objects in the fallback.

If response headers/body have already been sent, the handler cannot change the status and send a new valid response. The framework must terminate the stream/connection per protocol semantics and log the error. For streaming responses, define an error frame/trailer per protocol if supported; do not arbitrarily write another JSON document mid-stream.

## 18. Caching, Security Headers, and Response Metadata

Error responses may contain account status, validation information, or personal metadata. Set cache policies according to data and endpoint:

- Use Cache-Control: no-store for error responses containing sensitive information or related to authentication.
- Do not let shared caches store per-user responses if the cache key does not distinguish identity.
- If representation depends on Accept, use Vary: Accept when needed.
- Set exact Content-Type and UTF-8.
- Use X-Content-Type-Options: nosniff.
- Apply an appropriate CSP for HTML error pages.
- CORS error responses must follow origin/credentials policies; do not widen origins just so the frontend can read errors.
- Do not put secrets in Location, Referer, or custom response headers.

Not every error response needs the exact same set of headers; middleware must apply policy per route/data class. Crucially, the exception path must not bypass security header middleware or cache control.

## 19. Localization and Message Catalog

Public messages should be managed in a catalog keyed by public error code, not scattered across exception handlers or controllers.

Example:

```text
VALIDATION_FAILED:
  vi: "Một hoặc nhiều trường chưa hợp lệ."
  en: "One or more fields are invalid."

FILE_TOO_LARGE:
  vi: "Tệp vượt quá dung lượng cho phép."
  en: "The file exceeds the allowed size."

INTERNAL_ERROR:
  vi: "Đã xảy ra lỗi khi xử lý yêu cầu."
  en: "An error occurred while processing the request."
```

Principles:

- Public codes are stable; messages can be translated by locale.
- Locales must only be selected from a supported list.
- Do not use raw locale strings to construct file paths or load arbitrary catalogs.
- Placeholders must only accept validated variables and be encoded at the sink.
- Do not pass exception messages or raw input into translation placeholders.
- If a translation is missing, use a fallback catalog bundled with the application.
- Test messages in both the default locale and secondary locales.

Do not store pre-HTML-encoded messages in the catalog. The catalog stores plain text; the renderer encodes for HTML, JSON, or other sinks. This avoids double encoding and context-mismatched reuse.

## 20. Error Information in Headers and Redirects

Not only the response body can leak data. Headers and redirect URLs are also output channels.

- Do not put exception messages in Location.
- Do not concatenate raw input into redirect query parameters.
- Validate return URLs using an origin/path allowlist or allow only internal relative routes.
- Do not put tokens, password reset secrets, or session data in error query strings.
- Do not put raw filenames into Content-Disposition; use APIs supporting filename parameters and reject CR/LF/control characters.
- Do not put stack traces into custom headers.
- Keep header values short, with clear charset/grammar, and server-generated.

For browser login redirects, you can store the validated return target in a server-side session instead of passing an arbitrary full URL through a query string. If a message needs to be displayed after redirect, use a public code or server-stored flash message rather than echoing an exception.

## 21. Error Responses from Upstreams and Gateways

An API gateway, reverse proxy, or dependent service may return its own errors. Do not forward the raw upstream body directly to the client without controlling the contract and information.

When receiving an upstream error:

1. Limit response size and timeout.
2. Parse according to supported Content-Type.
3. Map upstream status/code to the current service's public error taxonomy.
4. Forward only allowlisted fields.
5. Do not forward stack traces, hostnames, internal URLs, or raw bodies.
6. Record appropriate correlation/trace IDs in internal logs.
7. Avoid letting upstreams arbitrarily set public messages rendered in HTML.

If the gateway cannot connect to a service, the response should follow the gateway's contract and include a correlation ID. Do not let default proxy error pages leak server banners, upstream hostnames, or topology. Both application error handlers and ingress/gateway error pages must be configured.

## 22. Testing Secure Error Messages

Tests must verify both that allowed information is present and that forbidden information does not appear.

### Contract and Semantics

- Each public error code has a stable status and message.
- Validation, authentication, authorization, conflict, rate limit, and server failures are mapped correctly.
- Responses have the correct Content-Type and schema.
- APIs do not return HTML login/error pages when the contract requires JSON.
- Browser routes do not render raw JSON as HTML.
- Correlation IDs have valid format/length.

### Information Disclosure

- Responses do not contain stack traces, SQL, filesystem paths, hostnames, connection strings, tokens, or cookies.
- Do not confirm accounts/resources belonging to another tenant.
- Do not reflect raw request bodies or secrets.
- Dependency errors are not forwarded verbatim to clients.
- Production does not display debug pages.

### XSS and Output Encoding

- Messages containing <, >, &, quotes, Unicode, and newlines still render as text.
- HTML renderers use auto-escaping, with no raw/safe output for messages.
- JSON clients display via text APIs, without using innerHTML.
- Field paths and messages cannot create arbitrary HTML attributes/scripts/URLs.
- Headers/redirects do not accept CR/LF or out-of-policy URLs.

### Logging and Fallback

- Logs contain correlation ID and error category, without unnecessary credentials/PII.
- CR/LF in input cannot forge log entries.
- The error handler still returns a minimal response when templates/localization/databases fail.
- No second response is written after headers are committed.
- Rate-limit/retry metadata is set properly per policy.
- Cache policy and security headers are present on the error path.

## 23. Common Design Mistakes

- Returning raw exception.message or stack traces to clients.
- Using the same message for all errors while statuses/codes are inconsistent.
- Letting clients know whether an email or username exists in login/recovery flows.
- Returning 403 confirming a resource belongs to another tenant when policy requires hiding existence.
- Reflecting raw input into validation messages.
- Exposing raw validator error objects or internal schemas in responses.
- Using JSON serialization and then having the frontend assign the message to innerHTML.
- Storing HTML-encoded messages in a catalog and reusing them in JSON/logs.
- Logging tokens, cookies, signed URLs, or full request bodies.
- Putting untrusted exceptions, filenames, or URLs into headers/redirects.
- Using correlation IDs containing user IDs, emails, or secrets.
- Letting debug pages, proxy banners, or upstream error bodies leak information.
- Letting fallback error handlers depend on failing databases/localization services.
- Testing only response bodies while ignoring statuses, headers, caching, and logs.

## 24. Implementation Checklist

- [ ] Internal errors are separated from the public error model.
- [ ] Public error codes are stable and independent of exception classes or library messages.
- [ ] HTTP statuses reflect proper semantics and are documented in the API contract.
- [ ] Public messages state appropriate actions without disclosing stack traces, SQL, paths, or topology.
- [ ] Validation fields/codes/messages are mapped from an allowlist; raw input is not echoed.
- [ ] Authentication and recovery flows mitigate account enumeration.
- [ ] Authorization/resource hiding follows a consistent policy across read/write/download.
- [ ] JSON uses a standard serializer and proper Content-Type; HTML uses auto-escaping templates.
- [ ] Clients render JSON messages using text APIs, not raw HTML sinks.
- [ ] Headers, redirects, and Content-Disposition contain no raw input/CRLF/secrets.
- [ ] Correlation IDs contain no personal information or credentials.
- [ ] Logs are structured with proper redaction, access control, and retention.
- [ ] The error handler has a fallback independent of failure-prone services.
- [ ] Cache-Control, nosniff, CSP, CORS, and Vary are applied per policy on the error path.
- [ ] Upstream/gateway errors are mapped, bounded, and filtered before returning.
- [ ] Localization uses a catalog keyed by public code, storing plain text and encoding at the sink.
- [ ] Tests cover contracts, information disclosure, XSS, logging, fallbacks, and response headers.

Secure error messages for clients must be constructed from a controlled public error model. Categorize errors, map them to HTTP statuses and stable codes, write actionable messages, and render them according to the exact JSON/HTML/header context. Keep exception details in internal logs with access control and redaction; use correlation IDs to support investigation. Test both allowed content and forbidden data so errors never become channels for XSS, account enumeration, or information disclosure.