# Unified Error Handling Between JSON and HTML

Within the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, error responses are part of the security boundary. The same business error may be returned to a browser as HTML or to an API client as JSON. If every route constructs error responses in its own way, the application easily leaks stack traces, internal paths, queries, tokens, or user data, and can introduce XSS when error messages reflect input into HTML.

Good design starts with a unified internal error model, then converts that model into a representation suited to the client and route. HTML and JSON may differ in presentation structure, yet must remain consistent on HTTP status, stable error codes, information disclosure scope, and security policies. User-facing content must be built from curated information; never pass exceptions, request bodies, or untrusted values straight into responses.

This lesson covers classifying errors, negotiating representations, building error contracts for JSON and HTML, handling validation/authentication/authorization, protecting responses from XSS and data leakage, and testing so routes never accidentally emit errors in the wrong format or detail level.

## 1. Why a unified error policy is needed

An application typically serves multiple client types:

- Browsers navigating pages, submitting forms, or loading HTML resources.
- Mobile apps and SPA frontends calling APIs and expecting JSON.
- Internal services making machine-to-machine API calls.
- Webhooks or integration clients receiving automated responses.
- Reverse proxies, gateways, or load balancers that may generate their own error responses.

When controllers and middleware handle exceptions ad hoc, a single failure can yield inconsistent responses: one route returns status 400 with JSON, another returns an HTML page with status 200, and another returns a stack trace. Unintentional inconsistencies complicate client handling, obscure operational issues, and expand the leakage surface.

A unified policy must guarantee:

1. **Single-point classification:** exceptions or business failures map to controlled internal error categories.
2. **Preserve HTTP semantics:** status codes reflect actual outcome types; never use 200 for errors.
3. **Select the right representation:** HTML for appropriate browser routes, JSON for appropriate API clients.
4. **Limit disclosed information:** send only error codes and public messages; keep internal details in access-controlled logs.
5. **Context-appropriate encoding:** HTML templates keep auto-escaping enabled; JSON uses serializers; clients render JSON error fields via safe DOM APIs.
6. **Consistent headers:** Content-Type, Cache-Control, nosniff, and related headers apply to both success and error responses per policy.
7. **Observability:** internal logs capture correlation IDs and error categories without recording secrets or full payloads.

"Unified" means sharing the same error policy and model. It does not mean HTML and JSON must share the exact same body structure.

## 2. Separating internal failures from public responses

Never use exception messages directly as response content. Exceptions routinely contain developer- or operations-focused data such as table names, SQL statements, filesystem paths, hostnames, class names, stack traces, internal IDs, tokens, or offending inputs.

Separate three layers:

| Layer | Purpose | Example |
|---|---|---|
| Internal failure | Preserves technical root cause for diagnostics | Database timeout, constraint violation, parser exception |
| Public error model | Describes the error category per product/API contract | VALIDATION_FAILED, RESOURCE_NOT_FOUND |
| Client representation | Presents safe information in HTML or JSON | "Invalid input" page or JSON problem response |

For instance, a database may throw an exception containing a constraint name and duplicate value. The public error model needs only the code DUPLICATE_RESOURCE and a generic message such as "This information is already in use." Internal logs can record the exception class, stack trace, and correlation ID under access control and retention policies. Never pass raw exceptions into detail fields, HTML templates, or headers.

An internal error model might include these fields:

- category: application-defined error group.
- httpStatus: mapped HTTP status code.
- publicCode: stable client-facing code.
- publicMessageKey: localization key or public message.
- safeFieldErrors: schema-filtered list of field errors.
- correlationId: log lookup identifier.
- cause: internal exception, used server-side only.
- retryable: retry guidance if required by the contract.

Never pass cause, stack traces, or full request objects into response serializers.

## 3. HTTP status is part of the error contract

Status codes must stay consistent between HTML and JSON. Clients rely on status codes to decide whether to display an error, prompt re-login, fix a form, or retry.

| Scenario | Typically appropriate status | Notes |
|---|---:|---|
| Unparseable request or invalid syntax | 400 | E.g., malformed JSON or invalid query |
| Unauthenticated | 401 | May require an auth-scheme challenge |
| Authenticated but unauthorized | 403 | Can use 404 if policy conceals resource existence |
| Resource does not exist | 404 | Do not disclose cross-tenant resources |
| Unsupported HTTP method | 405 | Return appropriate Allow header |
| State conflict or duplicate record | 409 | Use when request conflicts with current state |
| Business validation failure | 400 or 422 | Choose per API contract and stay consistent |
| Request too large | 413 | Do not reflect body |
| Unsupported request media type | 415 | Distinct from Accept response negotiation |
| No acceptable representation | 406 | When server cannot satisfy Accept per contract |
| Rate limit | 429 | May include Retry-After per policy |
| Unexpected server error | 500 | Public content must remain generic |
| Dependent service temporarily unavailable | 503 | Advise retry only when appropriate |

Never return 200 with success=false for a failed request when the HTTP contract defines it as an error. This breaks proxies, monitoring, caches, and clients. Conversely, do not return 500 for all validation or authentication failures; status codes must reflect agreed semantics.

Some systems choose 400 over 422 for validation; what matters is documenting the convention in the API contract, applying it consistently, and testing it.

## 4. Choosing HTML or JSON via route and Accept

Response representation must be determined by the endpoint contract and client request. A common strategy:

- Versioned API routes or `/api/` prefixes return JSON per contract.
- Browser page routes return HTML.
- Multi-representation endpoints use the Accept header and content negotiation.
- Browser form submissions usually re-render the HTML form with presented errors; SPAs calling API endpoints receive JSON.
- Do not choose formats based solely on User-Agent or whether the request carries a JSON body.

Content-Type describes the format of the request body; Accept describes the representation the client wants back. These two headers serve distinct purposes. Sending a JSON request does not force an error response to be JSON; decisions must follow the endpoint contract and Accept.

For multi-representation endpoints, the server should:

1. Parse Accept by media ranges and quality values, including wildcards.
2. Select a media type the server actually supports.
3. Apply identical logic to success and error responses.
4. Send Vary: Accept if cached representations depend on Accept.
5. Return 406 if no representation is acceptable, per contract.
6. Provide a minimal safe fallback if an error occurs inside negotiation or rendering itself.

Avoid using a naive string check like Accept.includes("json") as a complete parser. Account for q=0, wildcards, specific media types, and precedence. For fixed-JSON API routes, skip complex negotiation; explicitly declare the response media type.

Conceptual representation selection example:

```text
if route is an API route with a fixed JSON contract:
    representation = JSON
else if route is a browser page:
    representation = HTML
else:
    representation = negotiate(Accept, supportedRepresentations)

if no representation is acceptable:
    return 406 using the safest supported fallback contract
```

Never let user-supplied query parameters like format=html override policy on sensitive routes if doing so alters encoding, caching, or disclosure rules.

## 5. Building the public error model before rendering

A public error model should be small, strictly schema-typed, and decoupled from exception classes. Example:

```json
{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "One or more fields are invalid.",
  "instance": "/api/profile",
  "correlationId": "req-7f31",
  "errors": [
    {
      "field": "displayName",
      "code": "TOO_LONG",
      "message": "Display name exceeds allowed length."
    }
  ]
}
```

This illustrates a structure aligned with Problem Details for HTTP APIs. type, title, status, detail, and instance carry public meaning; code, correlationId, and errors are extensions defined by the API contract. Never place stack traces, exception names, SQL, sensitive header contents, or raw input values in these fields.

Principles for the public error model:

- Field names and error codes must come from a server-side schema/allowlist.
- message must be a public string, never copied verbatim from exceptions or validators that might embed input.
- Avoid echoing invalid values back so clients "see what they sent"; usually field and code suffice.
- Bound the number of errors, per-message length, and body size.
- Use secret-free correlation IDs; never embed user IDs, emails, or tokens in the ID.
- Avoid exposing class names, table names, constraint names, filesystem paths, hostnames, or library versions.
- Localization changes display messages only, never the stable error codes clients branch on.

When using application/problem+json, set the matching Content-Type. If the API uses a custom envelope, version it clearly and avoid mixing formats across routes.

## 6. Rendering the same public error model as JSON

JSON responses must be built with a standard serializer, never manual JSON string concatenation. Serializers guarantee valid JSON syntax and escape quotes, backslashes, and control characters per JSON grammar.

Illustrative TypeScript example:

```typescript
type PublicFieldError = {
  field: "displayName" | "email";
  code: "REQUIRED" | "TOO_LONG" | "INVALID_FORMAT";
  message: string;
};

type PublicError = {
  code: string;
  title: string;
  detail: string;
  correlationId: string;
  errors?: PublicFieldError[];
};

function sendJsonError(
  response: Response,
  status: number,
  error: PublicError
): void {
  response.status(status);
  response.setHeader("Content-Type", "application/problem+json; charset=utf-8");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.end(JSON.stringify({
    type: "about:blank",
    title: error.title,
    status,
    code: error.code,
    detail: error.detail,
    correlationId: error.correlationId,
    errors: error.errors ?? []
  }));
}
```

This is an illustrative example; production APIs should use the framework's response object and vetted serializer. TypeScript unions restricting fields/codes reduce coding mistakes, though inputs still require validation before constructing PublicError.

JSON encoding protects only the JSON document. If a frontend reads detail or message and assigns it to innerHTML, XSS still occurs client-side. Clients must use textContent, framework text interpolation, or text-rendering components. Never treat JSON serialization as a substitute for HTML output encoding.

## 7. Rendering the same public error model as HTML

HTML responses should use application-controlled templates with auto-escaping enabled. Messages, correlation IDs, and field errors are passed in the model; templates render them in proper text nodes or attribute contexts.

Template example:

```html
<main>
  <h1>{{ error.title }}</h1>
  <p>{{ error.detail }}</p>

  {% if error.errors %}
    <ul>
      {% for item in error.errors %}
        <li>
          <strong>{{ item.fieldLabel }}</strong>
          <span>{{ item.message }}</span>
        </li>
      {% endfor %}
    </ul>
  {% endif %}

  <p>Reference ID: {{ error.correlationId }}</p>
</main>
```

Syntax illustrates a typical template engine; variables must originate from the controlled public error model. Never use safe, raw, unescaped output or helpers that build HTML from error messages. If an error page needs rich content, it must come from static application-managed templates, not exception messages.

For form validation, preserve only values verified safe to re-display per policy; never reflect passwords, tokens, payment data, or secret fields. When re-displaying invalid values for user correction, pass raw values into an auto-escaping template in the proper context and bound their length. Never reuse HTML-encoded values stored at the service layer.

HTML error pages must carry Content-Type text/html; charset=utf-8. Never return an HTML page with JSON Content-Type or vice versa; browsers may sniff and handle it unexpectedly.

## 8. Validation errors for HTML forms and JSON APIs

A single domain error can be presented in two ways.

| Attribute | HTML form | JSON API |
|---|---|---|
| Representation | Form page with summary and per-field errors | Error object per schema |
| Status | Typically 400 or 422 per contract | 400 or 422 per API contract |
| Field identity | Display label linked to input | Stable field key |
| Message | User-facing language | Public message or code for client translation |
| Submitted values | Keep permitted fields only, auto-escaped | Return only if contract needs it and field is non-sensitive |
| Navigation | May re-render form or redirect per defined pattern | Client handles response directly |

Do not let individual controllers invent differing messages for the same error. The validation layer should emit structured field errors with codes; the presentation layer picks appropriate labels and locales.

For example, a malformed email error should carry code INVALID_FORMAT. The HTML page can display "Invalid email address format"; the API can return a stable code for mobile clients to translate. Never let validators embed raw email values into messages if they might contain control characters or sensitive data.

When many errors occur, cap the count and avoid exposing internal validator structures. Field names are server-defined; never use arbitrary request keys as property names in templates or JSON without schema validation.

## 9. Authentication and authorization errors

401 and 403 must be handled consistently without disclosing unnecessary details.

- For browser routes, unauthenticated users can be sent to the login page via a controlled redirect. Redirects must restrict return URLs using an internal allowlist, never accepting arbitrary return URLs.
- For APIs, return 401 per contract with an auth-scheme-appropriate challenge; never return an HTML login page to clients expecting JSON.
- For authenticated users lacking permission, return 403 or 404 according to resource-existence protection policy.
- Never disclose cross-tenant resources with messages like "exists, but you cannot view it."
- Never differentiate existing vs. nonexistent accounts in login or recovery flows if doing so enables account enumeration.
- Never include tokens, cookies, Authorization headers, or session IDs in error bodies, redirect URLs, or unprotected logs.

When redirecting browsers to login, the login page still needs HTML auto-escaping and must not display exceptions. For APIs, error bodies remain JSON even when tokens expire. Content negotiation must never inadvertently turn authentication errors into HTML pages that clients fail to parse.

## 10. 404, 405, and resource information

HTML 404 pages and JSON 404 responses must follow the exact same resource-existence policy. Never reflect arbitrary paths unescaped into headings or messages; paths may contain control characters or sensitive data.

- Return generic messages such as "Resource not found."
- Never include filesystem paths or internal route mappings in responses.
- In multi-tenant systems, verify tenant scope before determining whether a resource exists publicly.
- Return Allow on 405 reflecting actually supported methods.
- Never list internal endpoints or controller names on error pages.
- Provide a correlation ID for support log lookup instead of giving clients stack traces.

If displaying a slug or resource name in HTML, use template auto-escaping and bound length. For JSON, serializers enforce structure, while clients must still render fields into safe sinks.

## 11. Server errors and dependency failures

500/503 responses are the highest-risk spots for information leaks because root exceptions are detail-rich. Public responses should retain generic messages and a correlation ID.

Example:

```json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "detail": "An error occurred. Please try again later.",
  "correlationId": "req-7f31"
}
```

Never return:

- Stack traces or call stacks.
- SQL queries, parameters, or database object names.
- Absolute paths, internal filenames, source code, or template paths.
- Hostnames, private IPs, connection strings, secrets, or tokens.
- Third-party library exception messages.
- Request bodies, cookies, or authorization headers.
- Unnecessary configuration details, environment variables, or runtime versions.

For dependency timeouts, 503 may be returned if the service is genuinely temporarily unavailable. Return Retry-After only when a clear retry policy exists and the duration is meaningful. Do not encourage infinite client retries on permanent validation or business errors.

Do not map every exception to the exact same status if doing so erases important semantics; map known exceptions to appropriate public error types. Only unrecognized exceptions fall back to 500.

## 12. Error handlers must not introduce new security flaws

A centralized error handler is part of the application and requires the same controls as normal endpoints.

- The error handler must operate even when the database, cache, or localization service is failing.
- Never call fragile dependencies just to render a fallback message.
- Never dynamically render templates built from exception data.
- Never serialize exception objects directly.
- Never let a secondary exception inside the error handler expose default debug pages.
- If response headers/body have already been sent, never try writing a second error document; log and close the connection per framework rules.
- For streaming responses, handle post-commit header errors per stream protocol; never pretend already-sent status codes can change.
- Cap error list lengths and message sizes.
- Provide a minimal, built-in fallback renderer independent of request contents.

If the error page template fails, the fallback can be minimal static HTML for browser routes or minimal JSON for API routes. Fallbacks must preserve accurate Content-Type and status if headers have not yet committed.

## 13. Security headers for error responses

Error responses must receive security headers just like normal responses. Never let error paths bypass header middleware.

| Header/policy | Role |
|---|---|
| Content-Type | Declares accurate HTML or JSON media type |
| X-Content-Type-Options: nosniff | Reduces risk of browser misinterpreting media type |
| Cache-Control: no-store | Prevents caching responses that may hold auth/sensitive data |
| Vary: Accept | Informs caches that representation depends on Accept |
| CSP | Restricts content sources and script behavior per application policy |
| Referrer-Policy | Limits referrer information sent outbound |
| CORS headers | Applies proper origin/credentials policy to API error responses |

CSP must remain compatible with error pages; avoid injecting arbitrary inline scripts or styles merely to show error banners. If an API uses CORS, preflight and error responses need consistent headers so browser clients can read error responses per policy. Never use Access-Control-Allow-Origin: * alongside credentials.

Not every header must be identical on every endpoint; policies are configured per route and data sensitivity. However, exception paths must never become a bypass around security headers.

## 14. Content-Type, charset, and content sniffing

Always emit accurate media types:

- HTML: text/html; charset=utf-8.
- JSON: application/json; charset=utf-8 or application/problem+json; charset=utf-8 for Problem Details.
- Never use text/plain for JSON just because the body looks text-like.
- Never return an HTML error page with Content-Type application/json.
- Never return a JSON string inside text/html and rely on browser guessing.

Use UTF-8 consistently. If a request uses an unsupported encoding, return a request error per contract rather than guessing another charset to "rescue" bytes. nosniff helps browsers honor Content-Type; it does not replace setting the right header.

When responses include Vary: Accept, ensure cache layers genuinely honor that header. For errors containing personal details or account status, prefer Cache-Control: no-store.

## 15. Logging, correlation IDs, and sensitive data

Public responses should carry a random or unguessable correlation ID so support teams can locate internal logs. IDs must not embed emails, sequential user IDs, session IDs, or tokens. Clients may send a request ID, but servers must validate its format/length or generate a fresh ID; never trust an arbitrary header string and write it verbatim to logs.

Internal logs should be structured:

```json
{
  "event": "http_request_failed",
  "correlationId": "req-7f31",
  "route": "profile.update",
  "status": 422,
  "errorCode": "VALIDATION_FAILED",
  "exceptionType": "ValidationException"
}
```

For server errors, stack traces may be logged to access-controlled log stores. Never include stack traces in responses. Avoid logging request bodies, cookies, authorization headers, passwords, API keys, payment data, or full user-submitted values.

Log injection must be accounted for: newlines, tabs, and control characters in fields can forge entries or break text log formats. Use structured loggers and properly escaping formatters; cap field lengths and redact secrets prior to logging. If logs are viewed in an HTML dashboard, the dashboard must HTML-encode fields for the HTML context. Being JSON-serialized in logs does not make data safe for raw HTML rendering.

## 16. Centralized error handling flow

A controllable pipeline can be structured as follows:

```mermaid
flowchart TD
    A[Incoming Request] --> B[Routing and authentication]
    B --> C[Handler / domain operation]
    C --> D{Outcome}
    D -->|Success| E[Success response]
    D -->|Exception or business error| F[Classify internal failure]
    F --> G[Map status and public error model]
    G --> H[Select representation by route and Accept]
    H --> I{HTML or JSON?}
    I -->|HTML| J[Auto-escaping template]
    I -->|JSON| K[JSON serializer]
    J --> L[Security headers and no-store]
    K --> L
    L --> M[HTTP response]
    F --> N[Structured log + correlation ID]
```

Responsibilities should be cleanly separated:

- Exception mapper converts exceptions/failures into the public error model.
- Representation selector chooses HTML/JSON per route contract and Accept.
- HTML renderer uses fixed templates with auto-escaping.
- JSON renderer uses a serializer and defined schema.
- Security header middleware applies to both successes and errors.
- Logger records internal details with correlation IDs and redaction.
- Fallback renderer handles failures of the primary error renderer.

Never let controllers inspect raw exceptions and decide ad hoc whether to return stack traces. A centralized handler simplifies code review and test coverage.

## 17. Example profile endpoint design

Suppose a user updates a profile via a browser form or API.

**Browser flow:** the user submits an HTML form. The server parses the request, verifies CSRF and session, checks permissions, and validates fields. If validation fails, the server constructs a PublicError with code VALIDATION_FAILED, returns the contract status, and re-renders the HTML form using an auto-escaping template. Passwords/tokens are omitted from the render model.

**API flow:** the client sends JSON to /api/profile. The server parses JSON, authenticates the token, checks permissions, and runs domain validation. On failure, the same internal failure maps to application/problem+json with the corresponding status. The client branches on the code field to display messages; it never passes message into innerHTML.

**Unexpected failure:** if the persistence layer fails, the server logs the exception with a correlation ID; browsers receive a generic HTML error page, and APIs receive JSON INTERNAL_ERROR. Both responses carry status 500, accurate Content-Type, no-store, and security headers.

**No input reflection:** if display name is too long, the response states only that the displayName field exceeds the limit. Neither the response nor logs echo the long string verbatim. When forms retain values for user correction, retain only non-sensitive fields, bound sizes, and render via auto-escaping.

## 18. Testing error responses

Tests must cover semantics, representation, escaping, headers, and information leakage.

### Status and contract

- The same domain error across browser/API yields equivalent statuses per contract.
- Validation never returns 200.
- Authentication/authorization errors are never misclassified as 500.
- Unknown exceptions return a generic 500.
- 405 includes an appropriate Allow header.
- 429/503 include retry metadata only when policy permits.

### Content negotiation

- API routes return JSON when Accept is application/json or application/problem+json per contract.
- Browser routes return HTML per contract.
- Multi-representation endpoints handle media ranges, wildcards, and q-values.
- Unsupported Accept results in 406 per convention.
- Request Content-Type is never mistaken for response Accept.
- Vary: Accept is present when caching depends on representation.

### XSS and output encoding

- Error messages containing `<`, `>`, ampersands, quotes, Unicode, and newlines render as text in HTML.
- No raw/safe template path accepts exception messages or input.
- JSON responses parse into valid objects.
- Frontends display messages via text APIs/framework interpolation; never innerHTML.
- Field names and error codes belong strictly to allowlists.
- URLs in error pages or redirects are validated separately.

### Information disclosure

- Responses contain no stack traces, SQL, paths, hostnames, tokens, cookies, or secrets.
- 404/403 do not reveal cross-tenant resources.
- Login/recovery flows do not disclose account existence.
- Correlation IDs contain no identifying info or secrets.
- Error bodies are size-bounded and do not echo request bodies.

### Headers and fallbacks

- Accurate Content-Type/charset for both HTML and JSON.
- X-Content-Type-Options is nosniff.
- Cache-Control no-store for sensitive responses.
- CSP and CORS apply properly on error paths.
- When templates fail, the fallback renderer still emits a minimal body with accurate media type.
- Once headers commit, handlers never write a second error response.

## 19. Common design mistakes

- Using the same body for all clients and letting browsers guess the format.
- Selecting HTML/JSON via User-Agent or request Content-Type.
- Returning an HTML login page to API clients requesting JSON.
- Returning status 200 for validation or server errors.
- Putting exception messages, stack traces, or SQL into responses.
- Reflecting untrusted input into HTML error pages.
- Using raw template output to display errors.
- JSON-serializing errors only for the frontend to assign message to innerHTML.
- Failing to bound field error counts or lengths.
- Allowing error handlers to bypass security headers or cache policies.
- Testing only success responses while ignoring exception paths.
- Logging tokens, cookies, or sensitive request bodies.
- Allowing error pages to redirect to arbitrary user-supplied return URLs.
- Using a renderer dependent on a database or localization service that might itself be failing.
- Letting proxies/gateways emit error pages outside application policy.

## 20. Design and operations checklist

- [ ] A public error model exists independently of exception classes.
- [ ] Exceptions and stack traces are internal-only; never serialized directly.
- [ ] Status codes reflect semantics and stay consistent between HTML and JSON.
- [ ] Representation is chosen via route contract and Accept as needed; never by User-Agent.
- [ ] Request Content-Type and response Accept are handled separately.
- [ ] JSON uses a proper serializer and media type; HTML uses fixed templates with auto-escaping.
- [ ] Validation errors use allowlisted fields/codes and public messages.
- [ ] Sensitive inputs, tokens, request bodies, and exception details are never reflected.
- [ ] Authentication/authorization/404 responses do not disclose account status or cross-tenant resources.
- [ ] Security headers, CSP, CORS, nosniff, and cache policies apply on error paths too.
- [ ] Sensitive responses carry Cache-Control no-store; Accept-dependent representations include Vary.
- [ ] Correlation IDs hold no secrets and enable log lookup.
- [ ] Logs are structured, redacted, length-bounded, and protected against CR/LF injection.
- [ ] Error handlers have fallbacks independent of fragile services.
- [ ] Tests cover status, negotiation, DOM escaping, JSON schemas, headers, leakage, and renderer failures.
- [ ] API clients render error messages as text; never pass JSON fields into raw HTML sinks.

Unified error handling across JSON and HTML ensures clients receive the right representation while the application maintains a consistent security posture. Classify errors into a public error model, map statuses semantically, pick HTML or JSON via route contracts/Accept, and render with auto-escaping templates or JSON serializers accordingly. Keep exception details in internal logs, bound public disclosure, enforce security headers across all error paths, and test both responses and how browsers/clients consume them.
