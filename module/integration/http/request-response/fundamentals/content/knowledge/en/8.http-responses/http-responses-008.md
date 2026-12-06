# Structured Error Messages and Diagnostic Information for Callers

When an HTTP request fails, the client needs to know **what happened**, **whether it can fix or retry it**, and **what information to pass to operations teams**. A line like `HTTP/1.1 422 Unprocessable Content` only reports the HTTP-level outcome class; a string like `"Something went wrong"` is not enough for a program to tell which input field failed or how the error can be resolved.

A useful error response combines three layers of information:

1. **HTTP status code** reflecting request semantics: `400`, `401`, `404`, `409`, `422`, `429`, `500`, `503`, etc.
2. **Response headers** providing protocol signals such as `Content-Type`, `WWW-Authenticate`, `Retry-After`, and a request correlation ID when defined by the system.
3. **Structured response body** describing the error type, a stable application error code, user-safe details, and diagnostic data usable when contacting support.

Example:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/problem+json

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-8f31c2
Connection: close

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "No accessible order was found for the provided identifier.",
  "instance": "/problems/occurrences/req-8f31c2",
  "code": "ORDER_NOT_FOUND",
  "requestId": "req-8f31c2"
}
```

The client receives the proper `404` HTTP code, can use `code` to render a specific UI state, and can supply `requestId` when reporting an incident. The client **does not need** to know which database table was queried, the server's stack trace, or the caller's authentication token.

This lesson belongs to the **HTTP Responses** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The focus is reading HTTP messages semantically across URL, method, status, headers, and body, and applying that to caching, redirects, content negotiation, and transport errors in client–server communication.

## 1. Why Do Error Messages Need Structure?

Compare three ways of returning an error for the same scenario:

```text
A. HTTP/1.1 422 Unprocessable Content
   Body: An error occurred.

B. HTTP/1.1 200 OK
   Body: {"success":false,"message":"Invalid"}

C. HTTP/1.1 422 Unprocessable Content
   Content-Type: application/problem+json
   Body: {"type":".../validation-error",
          "title":"Validation failed",
          "status":422,
          "code":"INPUT_VALIDATION_FAILED",
          "errors":[{"pointer":"/quantity","code":"MUST_BE_POSITIVE"}]}
```

Option A uses an appropriate HTTP status, yet the body is too vague to fix the request. Option B risks causing HTTP clients, proxies, monitors, and `response.ok` checks to treat the request as successful even though it was rejected. Option C preserves **HTTP semantics** and adds **machine-readable data**, helping the client guide the user to the exact field needing correction.

Each component handles a specific job:

| Component | What is it for? | What should it NOT be used for? |
|---|---|---|
| HTTP status code | Classifying the HTTP request outcome | Stuffing long business codes like `ORDER_STOCK_CONFLICT` into the status line |
| `Content-Type` | Specifying how to interpret the error body | Blindly assuming every error carries JSON |
| `type` or `code` | Stable error classification per contract | Depending on UI-localized prose that changes over time |
| `title`/`detail` | Human-readable explanation | Exposing stack traces, internal paths, SQL, or tokens |
| `instance`/`requestId` | Linking a specific incident to authorized logs/traces | Granting callers direct access to internal logs |
| `Retry-After` | Indicating wait duration/time when meaningful | Guaranteeing that a retry will succeed |

### 1.1. Three Failure Types to Distinguish

| Type | Example | Is there a reliable HTTP response? |
|---|---|---|
| **HTTP-represented error** | `404 Not Found`, `422 Unprocessable Content`, `503 Service Unavailable` | Yes, once the response is received and decoded |
| **Contract / body error** | Received `200` but JSON lacks a required field; received `500` with HTML when expecting Problem Details | Status may exist, yet the body does not match expectations |
| **Transport error** | DNS failure, TLS handshake failure, timeout before headers, stream dropped mid-body | May have **no** HTTP status or incomplete content |

Never fabricate a fake object like `{"status":500}` to represent every network exception and then claim the server actually returned `500`. Clients must separate **received HTTP errors** from **errors where no complete response arrived**.

### 1.2. HTTP Errors vs. Unfavorable Business Outcomes

`GET /v1/eligibility` returning `200 OK` with `{"eligible":false}` can be a **successful evaluation query**, whose answer is "not eligible." By contrast, `POST /v1/orders` rejected due to a state conflict may appropriately return `409 Conflict` with a structured error body.

Always read **the intent of the method, endpoint, and API contract** before deciding between `2xx` and `4xx`. Never choose codes merely by whether the result feels "happy or sad."

## 2. Problem Details: Standardizing HTTP Error Representation

**Problem Details for HTTP APIs** is defined in **RFC 9457**. Its most common media type is `application/problem+json`. It provides a shared format for describing **problems arising while processing an HTTP request**, avoiding having every API invent an unrelated error schema.

A Problem Details JSON object can include five standard members:

| Member | Type | Meaning |
|---|---|---|
| `type` | URI reference (string) | Identifies the **problem type**, serving as the key for error semantics |
| `title` | String | Short, human-readable summary of the **problem type**, normally invariant across occurrences (aside from localization) |
| `status` | Number | HTTP code inserted by the generator; **advisory** if the actual response status was altered by an intermediary |
| `detail` | String | Specific, relevant, and safe explanation of **this occurrence of the problem** |
| `instance` | URI reference (string) | Identifies the **specific occurrence** of the problem, if provided by the system |

Not **all of these members are required to appear**. When `type` is omitted, the default problem type is `about:blank`. Additional members defined by an API beyond the standard set are called **extension members**, such as `code`, `errors`, or `requestId`.

Example input validation error:

```json
{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "2 fields did not satisfy the operation constraints.",
  "instance": "/problems/occurrences/req-74a2",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-74a2",
  "errors": [
    {"pointer": "/email", "code": "INVALID_EMAIL"},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Here `code`, `requestId`, and `errors` are **API-defined conventions**, not standard members guaranteed across all Problem Details responses. Clients should not assume every RFC 9457 API automatically emits these exact extensions.

### 2.1. Type Is a Stable Identifier, Not a URL You Must Fetch

`type` should represent **a problem category with stable semantics**. An HTTPS URI pointing to human documentation is a good choice:

```text
https://api.example.test/problems/input-validation
https://api.example.test/problems/order-conflict
https://api.example.test/problems/rate-limit-exceeded
```

Clients can compare the documented URI string to classify errors. A `type` URI **does not instruct the client to send a request to it** whenever an error occurs. If the URI hosts documentation, that page should describe occurrence conditions, remediation, and stability guarantees.

Never mint a unique `type` URI for every failed request; doing so turns the problem type into an event ID and breaks client branching.

### 2.2. About:blank and Ordinary HTTP Errors

Sometimes an error needs no specialized problem type beyond the HTTP status code's own meaning:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Connection: close

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
```

`about:blank` indicates the problem **has no semantics beyond the HTTP status code**. It does not mean the URL does not exist or that a browser is opening a blank page.

With `about:blank`, `title` should match the recommended descriptive phrase for that HTTP status (optionally localized), such as `Not Found` for `404`. Regardless of the title's language, machine logic must rely on **the status code and problem type**, not parsing prose inside `title`.

### 2.3. HTTP Code in the Status Line vs. the Status Member in JSON

In HTTP/1.1, the code governing protocol semantics is `404` in:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
```

The `"status": 404` member inside JSON is only a **copy of that code recorded by the generator**. If they differ due to an implementation bug or a proxy altering the response:

```text
Actual HTTP status received: 502 Bad Gateway
Body previously generated by upstream: {"status": 500, ...}
```

The client must use the **actual received HTTP status** for protocol handling and treat the mismatch as a diagnostic signal. Never override the HTTP status with the JSON number, nor assume every proxy always preserves the upstream body.

Likewise, `OK`, `Not Found`, or `Internal Server Error` in the HTTP/1.1 *reason phrase* are not reliable error codes for branching. HTTP/2 and HTTP/3 carry the status via `:status`, with **no reason phrase on the wire**.

## 3. Designing Stable Error Codes and User Messages

A system typically serves **two audiences**:

- **API callers (programs):** need a stable code and structured data to decide whether to display messages, request input fixes, re-authenticate, or retry.
- **Humans:** need a clear, safe, localizable message that does not require understanding infrastructure internals.

Define clear roles for each field:

| Field | Good design | Error-prone design |
|---|---|---|
| `type` | `https://api.example.test/problems/order-conflict` | A different URI for every error occurrence |
| `code` (extension) | `ORDER_STATE_CONFLICT`, kept stable per contract | `ERR_172536` changing undocumentedly |
| `title` | `Order cannot be updated` | Long text containing stack traces and private data |
| `detail` | `The order has been finalized and quantity can no longer be changed.` | `SQLException on db-prod-3:...` |
| `instance` | `/problems/occurrences/req-74a2`, opaque | URI containing email, token, or password |
| `requestId` | Correlation ID sufficient for support lookup | User ID or API key used as correlation ID |

**Do not compare `detail` or `title` strings to make technical decisions.** Wording can change due to `Content-Language: vi` localization, UX improvements, or product updates. Classification must depend on status, `type`, and published extensions.

### 3.1. Business Messages vs. Technical Messages

An error may involve:

1. **User-facing message:** "Quantity must be greater than 0."
2. **Machine-readable code for the client:** `MUST_BE_POSITIVE`, tied to field `/quantity`.
3. **Diagnostic reference for support:** `requestId=req-74a2`.
4. **Internal logs:** technical root cause, upstream components, and stack traces, **never sent publicly**.

Clients can use `code` to translate messages into the UI language; if the server supplies a localized `detail`, the client may display it **after proper escaping/safe rendering**, never treating it as trusted HTML.

### 3.2. When to Return a List of Errors

For requests with multiple validated fields, an `errors` array extension lets the client highlight multiple issues in one response. The contract should specify:

- What `pointer` targets inside the JSON request.
- Allowed values for each item's `code`.
- Whether a readable `message` is included and whether it is localized.
- Whether multiple errors can appear for the same field.
- How the client should handle an unrecognized error code.

**JSON Pointer** (e.g., `/items/0/quantity`) uses RFC 6901 syntax. Within a reference token, `~` is escaped as `~0` and `/` as `~1`. Never concatenate raw field names carelessly if they are user-controlled.

## 4. Data Validation Example: Where Does 400 Differ from 422?

The client sends a request body that is **syntactically valid** JSON yet violates business domain constraints:

```http
POST /v1/reservations HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json
Content-Length: 32

{"email":"invalid","quantity":0}
```

The server can return:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-74a2
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "One or more fields failed reservation rules.",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-74a2",
  "errors": [
    {"pointer": "/email", "code": "INVALID_EMAIL"},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

In this illustrative API:

- The JSON is syntactically valid and the server understands the media type, yet the instructions cannot be validly processed per domain rules ⇒ `422` is a strong fit.
- If the body were `{"email":` (truncated, unparseable JSON), `400 Bad Request` typically fits.
- If the client sent `Content-Type: text/plain` to a JSON-only endpoint, `415 Unsupported Media Type` fits.
- If the client requested an `Accept` response type the server cannot produce, `406 Not Acceptable` applies instead.

Depending on its contract, an API may choose `400` for certain validation errors; **there is no rule that every required-field error must be `422`**. What matters is that the classification criteria are documented, consistent, HTTP-compliant, and never disguise application errors behind `200 OK`.

### 4.1. Reading Errors to Fix the Request

The client should:

1. Check status `422` to recognize the request was not fulfilled as submitted.
2. Verify `Content-Type: application/problem+json` and safely parse the JSON body.
3. Read `code=INPUT_VALIDATION_FAILED` and the `errors` array.
4. Map `/email` and `/quantity` to the corresponding form inputs.
5. Display helpful feedback; avoid resending **the exact same invalid request** in an infinite retry loop.

The `errors` array should not echo sensitive user-entered values back, especially passwords, card numbers, and tokens.

## 5. Error HTTP Statuses and Useful Accompanying Information

Not every error is a validation error. When designing an API, start from **what happened to the request**.

| HTTP status | Typical scenario | Useful diagnostic headers/body |
|---|---|---|
| `400 Bad Request` | Malformed JSON or syntactically unprocessable request | `code=MALFORMED_REQUEST`, safe message |
| `401 Unauthorized` | Missing valid authentication credentials | **`WWW-Authenticate`** header with appropriate challenge |
| `403 Forbidden` | Request understood, but authorization refused | Public-level refusal code without leaking sensitive policy details |
| `404 Not Found` | Target resource not found or intentionally concealed | `code=RESOURCE_NOT_FOUND` if safe to disclose |
| `405 Method Not Allowed` | Method not supported on this resource | **`Allow`** header listing supported methods |
| `409 Conflict` | Request conflicts with current resource state | `code=ORDER_STATE_CONFLICT` and hint to refresh state |
| `412 Precondition Failed` | HTTP precondition such as `If-Match` failed | Version/validator conflict error code |
| `415 Unsupported Media Type` | Request content uses an unsupported format | Notice of allowed media types per contract |
| `422 Unprocessable Content` | Content understood, yet instructions cannot be processed | Structured list of validation errors |
| `429 Too Many Requests` | Rate limit exceeded | `Retry-After` if the system can suggest a wait time |
| `500 Internal Server Error` | Server failed due to unexpected internal error | Generic incident code and request ID, no stack trace |
| `502 Bad Gateway` | Proxy/gateway received invalid response from upstream | Safe infrastructure error code; log root cause internally |
| `503 Service Unavailable` | Service overloaded or paused | `Retry-After` when appropriate, request ID |
| `504 Gateway Timeout` | Gateway/proxy waited too long for upstream | Request ID/trace; handle retries per method safety |

A `401` response **must** include an appropriate `WWW-Authenticate` header so the client knows the authentication challenge. With `403`, the caller may be authenticated without permission, or the system declines to share further details. `404` is sometimes used to conceal resource existence; in multi-tenant systems, **do not leak sensitive distinctions** between "does not exist" and "no permission."

### 5.1. Business Conflict vs. HTTP Precondition

Suppose an order has transitioned to `SHIPPED`, disallowing quantity edits. The response can be:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order has already been handed off for shipping; quantity cannot be modified.",
  "code": "ORDER_STATE_CONFLICT",
  "currentState": "SHIPPED"
}
```

Conversely, when a client explicitly sends `If-Match: "product-v3"` to update a specific version and the validator no longer matches, `412 Precondition Failed` directly reports **the HTTP precondition failed**. Do not lump every "stale data" case into `409` while ignoring `If-Match`.

If you want to **require clients to send preconditions before updating**, the server can use `428 Precondition Required` under appropriate rules. In both cases, ensure messages do not disclose data about resources the client is not authorized to read.

### 5.2. Rate Limits and Retry-After

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Request limit exceeded for the current window."
}
```

`Retry-After: 30` suggests waiting **30 seconds** before sending the next request. This header can express wait duration in seconds (*delay-seconds*) or as a valid HTTP-date. It is pacing guidance, **not a guarantee that retrying after 30 seconds will succeed**.

Never use `429` for "insufficient funds" or "invalid coupon": those are not HTTP request-rate issues.

### 5.3. Server Errors and Gateway Errors

Suppose the API is temporarily overloaded:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 120
Cache-Control: no-store
X-Request-ID: req-6a8d
Connection: close

{
  "type": "https://api.example.test/problems/service-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req-6a8d"
}
```

Here, the public information suffices for the client to recognize the situation and for operators to look it up. There is **no need** to expose database names, internal DNS, secret paths, specific hostnames, or stack traces for "better diagnostics."

A `502`/`504` may be generated by a reverse proxy, load balancer, or API gateway rather than **the application origin**. Hence do not assume every `5xx` response carries the application's error format. Clients must verify the actual received status and `Content-Type`, handling non-contract bodies safely.

## 6. Request ID, Correlation ID, and Distributed Tracing

To aid debugging in multi-service architectures, error responses should allow tying **the response seen by the client** to **the logs/traces held by operations**.

A common pattern:

```text
Client request
  └─ API Gateway (requestId=req-74a2)
       ├─ Order Service   (requestId=req-74a2)
       └─ Inventory API   (requestId=req-74a2)

Client response: 409 + requestId=req-74a2
Support lookup:  requestId=req-74a2 in access-controlled log system
```

`X-Request-ID` is widely used, yet **it is not a mandatory standard header for all HTTP APIs**. Header names, generation rules, formats, and echoing into bodies must be agreed upon in the contract/infrastructure.

### 6.1. An Incident ID Is a Support Reference, Not a Secret or Credential

An ID like `req-74a2` should:

- Not contain emails, phone numbers, tokens, passwords, or sensitive identifiers.
- Not grant log-reading access: only **authorized staff/services** may look it up.
- Remain consistent within a request so related logs can be correlated.
- Undergo character/length validation if accepted from clients; gateways may generate or replace untrusted values.
- Not be echoed unescaped into logs or HTML, preventing log injection.

In distributed systems, **trace ID** and **span ID** are complementary concepts. W3C Trace Context defines headers such as `traceparent` and `tracestate` to propagate trace context across services. They do not replace `status`, `code`, `detail`, or support reference IDs that users can share with operators.

### 6.2. An Incident Viewed from Three Sides

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Order Service
    C->>G: POST /v1/orders
    G->>S: Forward request + correlation context
    S-->>G: 409 + ORDER_STATE_CONFLICT
    G-->>C: 409 + Problem Details + requestId
    Note over C: Display message and record requestId
    Note over G,S: Internal logs/traces tagged with same context
```

Server logs can capture route templates, HTTP status, internal error code, latency, upstream error type, and request ID. **Do not log raw bodies or tokens** merely "for debugging," especially for payments, health data, login credentials, or customer records.

### 6.3. Instance vs. Request ID

`instance` in Problem Details is a **URI reference identifying a specific occurrence of a problem**. `requestId` is an API-defined extension typically convenient for log lookup. They may be related, yet **they do not have to be identical**. Example:

```json
{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "instance": "/problems/occurrences/evt-90217",
  "requestId": "req-74a2"
}
```

An `instance` URI does not necessarily map to a public GET endpoint returning diagnostic details. Even if accessible, exposing incident logs/details must still go through authentication and authorization checks.

## 7. Do Not Leak Sensitive Information Through Errors

An outward-facing error body is a **public interface**. It must be helpful without becoming a data-leakage channel.

Example of what **NOT to return**:

```json
{
  "error": "SQLException: password auth failed on db-prod-03",
  "sql": "SELECT * FROM accounts WHERE email='user@example.test'",
  "file": "/srv/app/src/main/java/Orders.java",
  "line": 184,
  "stackTrace": "...",
  "authorizationHeader": "Bearer secret-token-value"
}
```

A safer public response would be:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-6a8d
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Unable to complete request",
  "status": 500,
  "detail": "The service could not complete the request. Please try again later.",
  "code": "INTERNAL_ERROR",
  "requestId": "req-6a8d"
}
```

The server stores the technical root cause **in a protected log/tracing system** tagged with `req-6a8d`. The client receives enough diagnostic info to contact support without seeing hostnames, SQL, or stack traces.

Additional security practices:

- **Never echo raw input** into `detail` if it contains tokens, passwords, personal data, or untrusted content.
- **Avoid unintended account-existence enumeration** in error messages. Login or password-reset errors should avoid revealing which accounts are registered.
- **Never allow stack traces in production** from debug flags or default handlers.
- **Cap error payload sizes** and `errors` array length to avoid exhausting client or logging resources.
- **Never embed arbitrary HTML** into text fields expecting the client to render it as HTML. Escape data for its display context.
- **Never write sensitive request/response bodies to browser consoles** or broadly accessible logs.

## 8. Content Negotiation, Caching, and Bodyless Responses

### 8.1. Content-Type Is the Error Body's Contract

When a client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json, application/problem+json
Accept-Language: vi

```

The server may return localized Problem Details:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Language: vi
Cache-Control: no-store
Vary: Accept, Accept-Language
Connection: close

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404,
  "detail": "Không tìm thấy đơn hàng theo thông tin yêu cầu.",
  "code": "ORDER_NOT_FOUND"
}
```

`Accept` expresses client capabilities/preferences; `Content-Type` identifies what the server **actually sent**. `Content-Language` can report the message's language; `Vary` informs caches which request headers influence variants. **Never translate `code` to match the UI language** just because `title`/`detail` were translated.

Clients must not assume every error response is `application/problem+json`. A WAF might return HTML, a legacy backend might use custom `application/json`, or the server might return no body. Always verify the media type and handle parse failures.

### 8.2. Errors Can Be Cached

Not all `4xx`/`5xx` codes are automatically "uncacheable." Some responses, such as `404`, can be cached under HTTP rules unless prevented by directives. Errors containing user-specific data or sensitive info should consider `Cache-Control: no-store`; the exact choice depends on contract and resource type.

If a system serves localized/variant error responses that can be cached, check `Vary`, access controls, and cache keys. One user's error codes/details must never accidentally be served to another user.

### 8.3. HEAD, 204, and 304

Not every response has a body to carry Problem Details:

- Responses to **`HEAD` have no response content**, even when status is `404` or `500`. Clients must rely on status and headers.
- **`204 No Content`** is a bodyless success response; never "stuff an error object" after 204.
- **`304 Not Modified`** confirms a cached representation with no new body; it is not a "not found" error body.
- `1xx` responses likewise carry no final HTTP content.

Therefore, clients must inspect **request method and status code** before deciding to parse JSON. On `HEAD 404`, having no body is protocol-compliant, not a response-schema bug.

## 9. Retries: Use Status and Headers, Not Prose

An error body might say "try again later," yet **retry decisions must rely on request semantics, HTTP status, headers, and duplicate-execution risk**.

| Situation | Appropriate handling |
|---|---|
| `400` due to malformed JSON | **Fix the request**; resending identically rarely helps |
| `401` due to missing/expired auth | Follow `WWW-Authenticate` and credential-refresh flow |
| `403` | Do not continuously auto-retry; handle permission denial |
| `409` due to state change | Re-read state, decide next step per contract |
| `412` due to `If-Match` mismatch | Refresh validator/representation to avoid overwriting data |
| `422` due to invalid data | Ask caller to fix failing fields before resending |
| `429` | Honor `Retry-After` if present and bound retries |
| Temporary `503` | Can retry with backoff if operation is safe to retry |
| Timeout before response on `POST` | **Unknown** whether server executed it; use idempotency/deduplication or status lookup |

`Retry-After` can be **seconds** or an **HTTP-date**:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Length: 0

```

Clients should enforce a total attempt cap, timeouts, exponential backoff with jitter, and circuit breaking where appropriate. Never retry indefinitely merely because an extension says `"retryable": true` or `detail` contains the word "temporary"; fields like `retryable`, if present, must be documented and never override safety policies.

**Caution on side-effecting operations:** if `POST /v1/payments` executed on the server but the response was lost on the network, retrying can charge twice. Where supported by the API, use an **idempotency key** and status-lookup flow to mitigate risk, treating a key as valid only within the scope and lifetime published in the contract.

## 10. Handling HTTP Errors in Java 11+

This example uses `java.net.http.HttpClient` to separate **status**, **Content-Type**, **Problem Details**, and **network exceptions**. JSON parsing uses Jackson Databind (add `com.fasterxml.jackson.core:jackson-databind` to your build).

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public class InspectHttpProblem {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            int status = response.statusCode();
            String type = response.headers()
                    .firstValue("Content-Type").orElse("")
                    .split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
            String requestId = response.headers()
                    .firstValue("X-Request-ID").orElse("(none)");

            System.out.println("HTTP status: " + status);
            System.out.println("Request ID: " + requestId);

            if (status >= 200 && status < 300) {
                System.out.println("HTTP succeeded; handle body per contract.");
                return;
            }
            if (status >= 300 && status < 400) {
                System.out.println("3xx response; handle caching/redirect per code.");
                return;
            }

            if ("application/problem+json".equals(type)) {
                ObjectMapper mapper = new ObjectMapper();
                JsonNode problem = mapper.readTree(response.body());
                if (problem == null || !problem.isObject()) {
                    throw new IllegalStateException("Problem Details is not an object");
                }

                String problemType = problem.path("type").asText("about:blank");
                String code = problem.path("code").asText("UNKNOWN_ERROR");
                String title = problem.path("title").asText("(no title)");
                System.out.println("Problem type: " + problemType);
                System.out.println("Code: " + code);
                System.out.println("Title: " + title);

                JsonNode advisory = problem.get("status");
                if (advisory != null && advisory.isInt()
                        && advisory.intValue() != status) {
                    System.out.println("Warning: HTTP status differs from body.status");
                }
                if (problem.has("errors") && problem.get("errors").isArray()) {
                    for (JsonNode error : problem.get("errors")) {
                        System.out.println("Field: "
                                + error.path("pointer").asText("(unknown)")
                                + "; code: "
                                + error.path("code").asText("UNKNOWN"));
                    }
                }
            } else {
                System.out.println("HTTP error without Problem Details JSON; "
                        + "do not parse body against known schema.");
            }
        } catch (IOException e) {
            // May not have received a response, or error occurred reading body.
            System.err.println("Connection/transport error: " + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("HTTP operation interrupted.");
        }
    }
}
```

Key takeaways:

1. `HttpClient.send()` does not throw an exception just for `404` or `500`; applications **must check `statusCode()`**.
2. The library reads status/headers/body of the **actually received** response; JSON's `status` field is advisory only.
3. For `3xx`, auto-redirect is disabled so the initial response remains visible; `304` must not be parsed as an error body.
4. If `Content-Type` does not match, do not treat the error body as Problem Details; record an unschematized error body.
5. I/O or timeout exceptions can occur **before any HTTP status arrives** or mid-body; never convert them blindly into `500`.

This is an educational snippet, not a production HTTP client: enforce response size limits, JSON depth/field limits, extension schema handling, retry/timeout policies, authentication, and avoid printing sensitive messages to consoles. If `Content-Type` uses other `+json` media types, parse strictly per contract; never assume every JSON payload is Problem Details.

## 11. Inspecting with curl and Diagnosing Hop by Hop

Examples use the hypothetical hostname `api.example.test`. Substitute an endpoint you control:

```bash
# Receive status line, headers, and error body when querying a missing resource.
curl --http1.1 -i \
  -H 'Accept: application/problem+json' \
  https://api.example.test/v1/orders/not-found

# Send JSON failing validation to a test endpoint.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  --data '{"email":"invalid","quantity":0}' \
  https://api.example.test/v1/reservations

# Inspect headers/response across connection without following redirects.
curl --http1.1 -v \
  https://api.example.test/v1/orders/not-found

# Print final HTTP status reported by curl (may be the last hop's code
# if you enable -L to follow redirects).
curl --http1.1 -sS -o /dev/null -w '%{http_code}\n' \
  https://api.example.test/v1/orders/not-found
```

Debugging notes:

- `-i` prints headers and body; `-v` shows more detail, which may include `Authorization`, `Cookie`, or sensitive data.
- With `-L`, the final code may belong to the **post-redirect URI**, not the initial response.
- A proxy/WAF/CDN can generate error responses before a request reaches your app; compare status, headers, request IDs, and logs **at the right hop**.
- With `-I`, curl sends **HEAD**, so the response has no body even on `404`; never use HEAD to inspect Problem Details schemas.
- An error response with complete headers whose body cuts off mid-stream must still be treated as a **transport error / incomplete response**, not reliable Problem Details.

## 12. Designing an API Error Contract

When publishing an API, clearly document:

1. **Status codes per endpoint and method.** List cases actually returning `400`, `401`, `403`, `404`, `409`, `412`, `422`, `429`, and `5xx`.
2. **Error media type.** E.g., `application/problem+json`, fallback behavior when unacceptable, and bodyless status/method rules.
3. **Problem type URIs.** Error category, meaning, trigger conditions, and client remediation actions.
4. **Extension members.** Data types, optional vs. required presence, stable `code` enum, `errors` structure, and `requestId` rules.
5. **Localization.** Whether `Accept-Language` is supported, which fields are translated, and that machine codes stay invariant.
6. **Semantic headers.** `WWW-Authenticate`, `Allow`, `Retry-After`, `Cache-Control`, `Vary`, and correlation headers per status.
7. **Security and privacy.** No stack traces/secrets/PII; limit detail exposure by caller tier.
8. **Retries and idempotency.** What clients should do when unsure whether the server executed a write.
9. **Compatibility.** Clients must tolerate new extensions, unknown error codes, and gateway responses outside the application schema.

Illustrative OpenAPI snippet for `422`:

```yaml
responses:
  '422':
    description: Request content failed business validation constraints
    content:
      application/problem+json:
        schema:
          type: object
          properties:
            type:
              type: string
              format: uri-reference
            title:
              type: string
            status:
              type: integer
            detail:
              type: string
            code:
              type: string
            requestId:
              type: string
            errors:
              type: array
              items:
                type: object
                properties:
                  pointer:
                    type: string
                  code:
                    type: string
```

This YAML snippet shows only **part** of a schema for illustration; a real API should reuse a consistent Problem Details schema across error responses and specify required fields and examples per endpoint.

### 12.1. Why Not Use HTTP 200 for Every Error?

If a server returns `200 OK` with `{"error":"DATABASE_UNAVAILABLE"}`, multiple components can treat the request as HTTP-successful:

- Clients or SDKs checking `response.ok` see success.
- HTTP-status-based monitoring misses the outage.
- Proxies/caches may apply success-response behavior.
- Tracing/observability tools misreport HTTP failure rates.

A dedicated **evaluation** API may return `200` with a domain outcome like `{"approved":false}` because the evaluation itself succeeded. However, an operation that **could not execute due to a server error** needs an appropriate error HTTP status rather than hiding behind `200`.

## 13. Self-Check Exercises

Read each scenario and identify the status, diagnostic data, and client action.

**A — Data violating constraints**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "code": "INPUT_VALIDATION_FAILED",
  "errors": [{"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}]
}
```

**B — Response from a gateway**

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Gateway error</body></html>
```

**C — Expired authentication**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

**D — Rate-limited request**

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 45
Content-Type: application/problem+json
Connection: close

{"type":"about:blank","title":"Too Many Requests","status":429}
```

**E — Payment operation timed out**

```text
Client sends POST /v1/payments.
Connection drops before client receives status line.
```

**Answers:**

1. **A:** The HTTP request could not be processed as submitted (`422`); the client can map `/quantity` to the form and show the corresponding error. `errors` is a contract extension, not an RFC 9457 required field.
2. **B:** Real HTTP `502` received, yet the body is **HTML**, not Problem Details. Do not parse it as JSON; report a gateway error and record any correlation ID if present.
3. **C:** HTTP `401` with a `WWW-Authenticate` challenge. Having no body does not invalidate the status; the client must follow the authentication flow rather than assuming a validation error.
4. **D:** Header suggests waiting 45 seconds. Retrying still depends on request safety/idempotency, retry budget, and client policy.
5. **E:** No HTTP status arrived yet. The server might have completed the payment or not processed it; use idempotency and status lookup if supported by the API rather than assuming `500` or retrying blindly.

## 14. Final Checklist for Reading and Producing HTTP Errors

1. **Classify the outcome:** did an HTTP response arrive, or did a network exception/broken stream occur?
2. **Preserve HTTP status semantics:** never let reason-phrase text or body `status` replace the actual received status.
3. **Inspect method and URI:** the same business result can be `200` for an evaluation, yet `409`/`422` for an unexecutable command.
4. **Check Content-Type:** parse `application/problem+json` only when the response actually carries that content type and a valid body.
5. **Use Problem Details properly:** `type`, `title`, `status`, `detail`, `instance`, and contract-defined extensions.
6. **Provide machine-readable error codes:** `type`/`code` must be stable; never match `detail` strings for control flow.
7. **Include safe support details:** request IDs/trace correlations help without granting log access or exposing secrets.
8. **Hide internal details:** redact stack traces, SQL, tokens, paths, user data, and system configs.
9. **Read protocol headers:** `WWW-Authenticate`, `Allow`, `Retry-After`, `Cache-Control`, and `Vary` where relevant.
10. **Handle retries carefully:** a timeout before a response is not `500`; write operations may already have run.
11. **Tolerate proxies and HTTP version changes:** HTTP/1.1 has status lines, HTTP/2/3 use `:status`; gateways may emit different bodies.
12. **Document the contract:** status codes, error codes, validation fields, security rules, and recovery flows after errors.

**Remember:** a good error response is more than just `"something went wrong"`. It combines **semantically accurate HTTP codes**, **appropriate headers**, **structured error data**, and **safe diagnostic IDs**. Clients use status and problem type to choose actions, prose to explain to users, and request IDs to contact support—without confusing HTTP errors with transport failures or trading security for verbosity.
