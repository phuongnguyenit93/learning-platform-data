# Problem Details at the Conceptual Level of HTTP Error Representation

When integrating two systems over HTTP, a failed request should not force the caller to guess where the error lies or parse a localized sentence to decide the next action. An API can return `400 Bad Request` for malformed input, `409 Conflict` for state conflicts, `429 Too Many Requests` for rate limits, and `503 Service Unavailable` during temporary overload. **Status codes** classify errors at the HTTP level, yet are often insufficient to describe the specific business situation.

For example, both of the following requests could be rejected with `409 Conflict`:

- The customer-submitted order ID already exists.
- The order has already been delivered and can no longer be cancelled.

Clients need to know **the problem type** and sometimes **structured data** to highlight the right field or guide user corrections. If each endpoint returns a different error JSON such as `{"error":"invalid"}`, `{"success":false}`, or `{"message":"Conflict"}`, the contract becomes unpredictable, SDKs accumulate brittle special cases, and message wording changes break integrations.

**Problem Details** provides a unified representation format for HTTP error information. The current specification is defined in **RFC 9457**, succeeding RFC 7807. For JSON, the standard media type is `application/problem+json`. The key principle: **Problem Details does not replace HTTP status codes**, nor does it dictate retry policies, security, or business logic on its own. It supplies a common language for expressing *what kind of problem occurred* while processing a request.

In the **Designing Errors as Part of the Contract** section, this lesson focuses at the conceptual level: understanding the five core members, using them alongside status codes and headers, extending safely, and applying them consistently to integration APIs.

## 1. Why Do We Need a Structured Error Representation?

Consider an order creation request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 0}
  ]
}
~~~

A quantity of `0` violates ordering rules. An unstructured response might be:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: text/plain

Invalid request.
~~~

From that response, the client knows the request was invalid, but does not know **which field** or **which rule** was violated. Another system might return `200 OK` with `"success":false` in the body, causing HTTP status and business meaning to contradict each other.

With Problem Details, the API can return:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req_72c

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Invalid data",
  "status": 422,
  "detail": "A field in the request needs to be corrected.",
  "instance": "/problems/occurrences/occ_72c",
  "code": "VALIDATION_ERROR",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than 0."
    }
  ]
}
~~~

In this example:

- `422` is the **HTTP status code**; an API may choose `400` if that is its consistent validation convention.
- `application/problem+json` signals that the body is **Problem Details in JSON**.
- `type` describes the stable *problem category*.
- `title` is a short, understandable name.
- `status` echoes the HTTP status code for convenience in certain contexts.
- `detail` explains this specific error occurrence.
- `instance` identifies the **problem occurrence**.
- `code` and `violations` are **extension fields of the illustrative API**, not mandatory members of Problem Details.

This is a **representation pattern**, not a mandate that every API must use those exact extension field names.

### Three Questions an Error Contract Must Answer

1. **Which category did the failed request fall into?** Based on HTTP status.
2. **What kind of problem is this and how can the client handle it programmatically?** Based on `type` or a contract-stable extension code.
3. **What are the details of this specific failure?** Based on `detail` and appropriate extension members.

A good structure answers all three questions without forcing clients to parse display sentences.

## 2. Distinguishing Status Code, Media Type, and Problem Details Body

The three HTTP layers retain independent roles:

| Layer | Example | Contribution |
| --- | --- | --- |
| Status line | `HTTP/1.1 409 Conflict` | Classifies the communication outcome |
| Response header | `Content-Type: application/problem+json` | Announces the format used to represent the body |
| Response body | `{"type":"...","title":"..."}` | Explains the problem kind and supplementary facts |

A common design mistake:

~~~http
HTTP/1.1 200 OK
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404
}
~~~

Here **HTTP status is 200**, yet the body claims 404. This causes gateways, clients, and monitoring systems to interpret the result inconsistently. When an API produces Problem Details for a `404` error, it must send the corresponding **HTTP status 404**, never using the `status` member to patch an incorrect status line.

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404
}
~~~

**Technical note:** `status` inside Problem Details is an *optional*, advisory member, not a new error code. When a server constructs an HTTP response, if present, it must keep this member consistent with the HTTP status emitted per contract. If responses pass through intermediaries or Problem Details are persisted separately from the HTTP message, clients also need to understand the source and trustworthiness of the information. For a direct response, branch on the **actual received HTTP status**, then use `type`/extensions to determine specifics.

### Why Does `Content-Type` Matter?

`application/problem+json` is the media type identifying JSON Problem Details representations. Normal JSON responses may use `application/json`, while a Problem Details body should use this specialized media type when returned under RFC 9457.

Never assume **every JSON payload containing an `error` field is Problem Details**, or that every `4xx`/`5xx` response necessarily has a Problem Details body. Gateways, WAFs, or infrastructure may return HTML or no body during disruptions. Clients must handle these fallback cases too.

## 3. Five Core Members of Problem Details

RFC 9457 defines the following five core member names. Each has standard semantics, though **not all five are required to appear** in every problem object.

| Member | Type / Meaning | Correct Usage |
| --- | --- | --- |
| `type` | URI reference identifying **the problem type** | Stable, backed by explanatory docs if appropriate |
| `title` | Short, human-readable summary of the problem type | Should remain consistent for the same type, except when localized |
| `status` | Associated HTTP status code | Optional; must match the HTTP response generated by the server |
| `detail` | Human-readable explanation for **the specific error occurrence** | Never used as a logic control code |
| `instance` | URI reference identifying **the specific problem occurrence** | Useful for incident correlation; not identical to type |

### `type`: What Kind of Problem Is This?

Example:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict"
}
~~~

`type` is the **identifier for a category of problems**, not the name of a single request. Thousands of requests can share this type. When a client needs specialized logic for "order can no longer be cancelled," it can key on **a published, stable `type`**.

### `title`: Human-Readable Summary

~~~json
{
  "title": "Order state does not allow this operation"
}
~~~

`title` helps humans grasp the problem type quickly, though it may be translated into other languages. **Never use string comparison on `title` to decide retries, state changes, or authorization.**

### `status`: Reference to HTTP Status

~~~json
{
  "status": 409
}
~~~

`status` is not a separate domain error code. It indicates the HTTP status associated with the problem occurrence. Do not place `status: 409` in the body while actually emitting HTTP `400` expecting the client to "figure it out."

### `detail`: Specific Information About the Occurrence

~~~json
{
  "detail": "Order ord_517 has already been delivered and cannot be cancelled."
}
~~~

`detail` may vary across occurrences of the same `type`. It is meant for UI display and support, not machine identification contracts. Never let this string leak data the caller is unauthorized to see.

### `instance`: Which Specific Problem Occurrence?

~~~json
{
  "instance": "/problems/occurrences/occ_72c"
}
~~~

`instance` identifies **a specific incident**, unlike `type` which covers an error class. It is a URI reference; whether a client can `GET` it to fetch data is an API decision, **not required**. If an incident detail resource is exposed, it must be protected by proper access control.

## 4. How Do `type` and `instance` Differ?

~~~mermaid
flowchart TD
    T["type: order-state-conflict<br/>One problem category"] --> A["instance: occ_72c<br/>Order ord_517 cannot be cancelled"]
    T --> B["instance: occ_91d<br/>Order ord_884 cannot be cancelled"]
    T --> C["instance: occ_a20<br/>Order ord_605 cannot be cancelled"]
~~~

These answer two distinct questions:

- **Type:** "Which problem definition does this belong to? Is there a common handling path?"
- **Instance:** "Which request/occurrence did this error happen in for evidence and support?"

Never mint a new `type` per request such as `/problems/order-ord_517-error-at-10-30`. Doing so prevents clients from grouping errors and makes the contract unstable.

Conversely, do not reuse a fixed `instance` such as `/problems/validation-error` across every request just to have a short path; if there is no need to identify individual occurrences, simply **omit `instance`**.

### Does the `type` URI Have to Be Dereferenceable?

The RFC defines `type` as a URI reference, **without requiring every client to fetch or dereference this URI**. Nevertheless, for public APIs, a stable URI leading to documentation is helpful:

~~~text
https://api.example.com/problems/validation-error
https://api.example.com/problems/order-state-conflict
https://api.example.com/problems/rate-limit-exceeded
~~~

If documentation at that URI changes from Vietnamese to English, client algorithms should still classify by the **published `type` value**, without relying on fetching the doc page or parsing HTML.

When using relative `type` URIs, systems must handle URI reference resolution and base context consistently. Across multi-language APIs and gateways, stable absolute URIs generally avoid ambiguity.

### When Is `about:blank` Used?

Problem Details defaults `type` to `about:blank` when no specific type is supplied:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
~~~

`about:blank` indicates no problem definition exists beyond the semantics of the HTTP status itself. When simply signaling a generic `404`, this may suffice.

**Do not use `about:blank` in place of a structured business error code** if clients need to distinguish "order does not exist" from "order hidden by policy" or specific conflicts. Whenever a problem needs distinct machine semantics, publish a stable `type`.

## 5. Creating a Problem Type Taxonomy Stable Enough for Clients

Many APIs proliferate error codes uncontrollably. Others provide only `INVALID_REQUEST` for everything. Both extremes hinder integration.

Problems can be grouped into clear categories:

| Category | Illustrative `type` | Typically Appropriate Status |
| --- | --- | --- |
| Validation | `/problems/validation-error` | `400` or `422` per policy |
| Missing identity/resource | `/problems/order-not-found` | `404` |
| State conflict | `/problems/order-state-conflict` | `409` |
| Insufficient permission | `/problems/access-denied` | `403`, or `404` for hiding |
| Unmet update condition | `/problems/precondition-failed` | `412` |
| Quota/rate limit exceeded | `/problems/rate-limit-exceeded` | `429` |
| Service temporarily unavailable | `/problems/service-unavailable` | `503` |

These paths are illustrative suffixes only; in production releases, `type` can use a full URI like `https://api.example.com/problems/order-state-conflict`.

A **problem type** should be published with:

1. Business meaning and trigger conditions.
2. Expected HTTP status, or permitted statuses if truly needed.
3. Extension members of the type and each field's meaning.
4. How clients should respond: fix input, check permissions, refresh state, retry, or reconcile.
5. Security rules and non-disclosable details.
6. Versioning and compatibility policy if the type evolves.

**Never silently change the meaning of a published type.** If a type once meant "order already delivered" and later shifts to "any payment error," old clients may act incorrectly. Type names must be stable enough to serve as part of the contract.

### Should `code` Be Added Alongside `type`?

An API can extend with:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_CANNOT_BE_CANCELLED"
}
~~~

`code` **is not a core member of RFC 9457**. It can be useful when legacy systems already have stable error codes or SDKs prefer short identifiers. However, never create two conflicting sources of truth:

~~~text
type = ".../order-state-conflict"
code = "AUTHENTICATION_REQUIRED"
~~~

If both `type` and `code` are present, publish a **fixed mapping relationship** between them, or clearly explain which conveys the group semantics and which conveys granular classification.

## 6. `title`, `detail`, and User Language Display

Human descriptions are helpful, yet not as stable as error codes.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi
Vary: Accept-Language

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Không thể thay đổi trạng thái đơn",
  "status": 409,
  "detail": "Đơn ord_517 đã được giao, không thể hủy."
}
~~~

The same `type` can be returned in English:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Vary: Accept-Language

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Order ord_517 has already been delivered."
}
~~~

Using `Content-Language` and `Vary` in this example makes sense when the response is selected via `Accept-Language` and may be cached by variant. An API may choose not to localize bodies; that is an **option**, not a general Problem Details requirement.

**Rules for clients:**

- Use `type` or a stable extension code for machine processing.
- Use `title` and `detail` to help humans understand, when the content is trusted and properly escaped in the UI.
- Never parse `detail` by searching for keywords like "not", "out of stock", or "timeout", as wording can change.
- Avoid putting personal data, tokens, internal paths, or SQL queries in messages.
- If product-specific friendly copy is needed, clients can map `type`/`code` to the application's own translations.

### `detail` Is Not a Machine Format

Wrong:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "detail": "quantity=0; minimum=1; field=items[0].quantity"
}
~~~

Clients are forced to parse human text into data fields. Put structured data into extensions while keeping `detail` explanatory:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Invalid data",
  "status": 422,
  "detail": "Some values need to be corrected.",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE",
      "minimum": 1
    }
  ]
}
~~~

`violations`, `field`, `code`, and `minimum` here are **API-defined extension schemas**.

## 7. Extension Members: Adding Facts Without Breaking the Common Envelope

Problem Details permits **extension members** alongside core members. A client receiving a problem object may encounter unknown extensions; for compatibility, it should typically **ignore unrecognized extensions** unless a specific contract dictates otherwise.

Commonly useful extensions in integration APIs:

| Illustrative Extension Field | Meaning | Risk to Control |
| --- | --- | --- |
| `code` | Short, stable application error code | Avoid contradicting `type` |
| `requestId` | ID for log lookup and support | Do not leak internal data |
| `violations` | List of errors per input field | Do not echo dangerous raw input verbatim |
| `resourceId` | Related resource ID | Return only when caller is permitted to know |
| `currentState` | Current state aiding conflict resolution | Do not return unauthorized data |
| `documentationUrl` | Supplementary documentation link if needed | Do not conflict with `type` documentation |
| `retryable` | Hint on retryability per contract | Does not replace status, `Retry-After`, or idempotency safety |

Not all of these fields should be used everywhere. Every added field creates a compatibility obligation. Add them only when **clients have a concrete decision requiring that data**.

### Extension for Multi-Field Validation Errors

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Invalid data",
  "status": 422,
  "code": "VALIDATION_ERROR",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MIN_VALUE",
      "minimum": 1
    },
    {
      "field": "shippingAddress.postalCode",
      "code": "INVALID_FORMAT"
    }
  ]
}
~~~

Clients can display errors under each field **without hunting for the string `postalCode` in `detail`**. Documentation must specify the syntax of `field`: dot-and-array-index as shown, JSON Pointer, or another structure. Endpoints must not mix incompatible syntaxes.

**Note:** RFC 9457 does not mandate a specific extension name for validation error lists. If a partner's contract already publishes `invalid-params` or `errors`, follow that contract instead of arbitrarily renaming it to `violations`.

### Do Not Stuff Every Debug Detail into Extensions

Do not return:

~~~json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal error",
  "status": 500,
  "sqlQuery": "SELECT ...",
  "stackTrace": "..."
}
~~~

Information such as queries, stack traces, internal endpoints, access tokens, session cookies, or another tenant's identifiers belongs in **secured logging systems** if needed, never in client responses.

## 8. Problem Details Alongside Different HTTP Statuses and Headers

**Problem Details is an error body; it does not replace headers that HTTP requires or recommends in specific cases.**

| HTTP Status | Scenario | Header to Watch | Appropriate Problem Details Body |
| --- | --- | --- | --- |
| `400 Bad Request` | Syntax or structure error | `Content-Type` | Appropriate syntax/validation type |
| `401 Unauthorized` | Lacking valid authentication | **`WWW-Authenticate` required** | Do not leak credential info |
| `403 Forbidden` | Authenticated but insufficient permission | Cache/security configuration | Access denied type if published |
| `404 Not Found` | Non-existent or hidden resource | Cache/permission policy | Not found type or `about:blank` |
| `405 Method Not Allowed` | Unsupported HTTP method | **`Allow` required** | Method not allowed type |
| `409 Conflict` | Business state conflict | Metadata needed for reconciliation | Conflict type |
| `412 Precondition Failed` | `If-Match`/HTTP condition not met | Validator/ETag per contract | Precondition failed type |
| `415 Unsupported Media Type` | Unsupported request body media type | Request content type | Unsupported media type |
| `422 Unprocessable Content` | Syntactically valid content violating rules | `Content-Type` | Validation type with field details |
| `429 Too Many Requests` | Rate limit exceeded | `Retry-After` if available | Rate-limit type |
| `500 Internal Server Error` | Unexpected server error | Correlation ID if available | Internal error type with minimal info |
| `503 Service Unavailable` | Temporarily unavailable | `Retry-After` when known | Service unavailable type |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Tracing metadata if available | Gateway error, without claiming uncommitted |

An API may use `400` instead of `422` for validation if the rule is clear and consistent. Do not argue over a single code while ignoring client handling capability and contract clarity.

### `401` Is More Than an `AUTH_REQUIRED` Body

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401
}
~~~

`WWW-Authenticate` is part of the HTTP semantics of `401`; a JSON body does not replace this header.

### `405` Must Include `Allow`

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/method-not-allowed",
  "title": "Method not allowed",
  "status": 405
}
~~~

The `Allow` list must reflect methods actually supported on the target resource per protocol rules. Do not list nonexistent methods just to look "CRUD complete."

### `429` and `Retry-After`

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Please reduce request frequency."
}
~~~

`Retry-After: 30` instructs waiting 30 seconds in this representation; it can also be an HTTP-date. **This header is not a mandatory Problem Details member**, and not every 429 includes it. Clients must combine it with deadlines, backoff/jitter, attempt limits, and business safety.

## 9. When Should You Not Force Problem Details?

Not every response needs an error body.

### Success: Return Resource Representations, Not Fake "Problems"

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "draft"
}
~~~

This is a success response, so there is no reason to wrap it in `application/problem+json`. Although the Problem Details specification allows using the format across various statuses, for typical resource APIs, **do not abuse it to describe normal success results**.

### Responses Without a Body

- `204 No Content` has no response body.
- `304 Not Modified` has no response body.
- `HEAD` returns no response body, even when the corresponding `GET` would.
- `205 Reset Content` likewise has no content per status semantics.

Do not force Problem Details JSON onto `204` or `304` just for "schema uniformity."

### Network Errors Before Any HTTP Response Arrives

Errors such as DNS failure, TLS handshake failure, TCP connection reset, or client deadline exceeded can occur **before the client receives an HTTP status**.

~~~text
Client → proxy/gateway → backend
  |
  +-- timeout before receiving response
      → no HTTP status, no Content-Type, no Problem Details
~~~

Never synthesize network errors into `HTTP 500` inside the HTTP client layer. You can define **an internal SDK error structure** for transport errors, while keeping it distinct from **server HTTP responses**.

### Streaming and Already-Started Responses

If the server has already flushed `200 OK`, headers, and part of the body before a dependency fails, it cannot always rewrite the status to `500` or prepend a complete Problem Details object. For SSE, WebSockets, gRPC streaming, or large bodies, use the stream protocol's own error signaling or explicit stream termination.

**Problem Details works best when the server can still emit a complete HTTP error response.**

## 10. Distinguishing HTTP Request Errors from Job Failure States

A common mistake is returning `500` whenever a client polls a previously failed background job.

The flow might be:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    C->>A: POST /v1/export-jobs
    A-->>C: 202 Accepted + jobId=job_901
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 OK + status=running
    Note over A: Export job fails
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 OK + status=failed + cause info
~~~

On the final GET:

- **HTTP 200:** reading the job resource succeeded.
- **`job.status = failed`:** the business job resulted in failure.

This is **not a contradiction**, because the two statuses refer to two different subjects. The API can embed a problem object inside the job representation under its own schema, for example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "failed",
  "failure": {
    "type": "https://api.example.com/problems/export-source-unavailable",
    "title": "Unable to fetch source data",
    "status": 503
  }
}
~~~

Here `failure` is a **property of the job resource**, not an HTTP Problem Details response for the current GET itself. If using a `status` field inside the nested object, document clearly that it refers to **the error during job execution**. You can simplify with `failureCode` and `failureMessage` if desired; most importantly, never conflate reading the job with executing the job.

Conversely, if `GET /v1/export-jobs/job_901` itself fails because the backend cannot read job storage, a `503` with Problem Details is appropriate.

## 11. Errors After Timeout: Bodies Cannot Guarantee Business Outcomes

An order creation request may succeed on the backend while the gateway returns `504 Gateway Timeout` because the reply arrived too late:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Orders API
    participant D as Database
    C->>G: POST /v1/orders + Idempotency-Key
    G->>O: Forward
    O->>D: Write order ord_517
    D-->>O: COMMIT succeeded
    Note over G: Upstream timeout expired
    G-->>C: 504 Gateway Timeout + Problem Details (if configured)
    O--xG: 201 Created arrived too late
    C->>G: Lookup or retry with same key
    G-->>C: Result per reconciliation contract
~~~

The gateway response might look like:

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
X-Request-Id: req_8a1

{
  "type": "https://api.example.com/problems/upstream-timeout",
  "title": "Upstream service timed out",
  "status": 504,
  "detail": "Did not receive a timely outcome. Business processing state is unconfirmed.",
  "requestId": "req_8a1"
}
~~~

**Never place `"orderCreated": false` into the body if the gateway does not actually know that.** Problem Details describes the communication error; it does not magically inform the gateway whether the transaction committed.

For write operations that could create duplicates, the contract must offer reconciliation mechanisms:

- Idempotency key bound to the same business intent and payload.
- Status lookup URI by request ID or business reference, if supported.
- Asynchronous operation resource with an ID when workflows are typically long-running.
- Bounded retry rules that do not cause load storms.

The `Idempotency-Key` header in the example is an **application convention**, not automatically effective just by sending it. The backend must define and enforce scope, TTL, mismatched-payload key handling, and result persistence.

## 12. Client-Side Problem Details Processing Flow

A resilient client should not assume every error is schema-compliant JSON. It can branch as follows:

~~~mermaid
flowchart TD
    A["Send HTTP request"] --> B{"HTTP response received?"}
    B -->|"No"| T["Transport/timeout error<br/>Do not invent HTTP status"]
    B -->|"Yes"| C{"Status 2xx/3xx/4xx/5xx?"}
    C -->|"2xx"| S["Handle success by status<br/>201/202/204..."]
    C -->|"3xx"| R["Handle redirect/cache<br/>per HTTP"]
    C -->|"4xx/5xx"| D{"Content-Type is<br/>application/problem+json?"}
    D -->|"Yes"| E["Parse JSON, read type<br/>and valid extensions"]
    D -->|"No"| F["Fall back on HTTP status<br/>and correlation ID if present"]
    E --> G["Classify action per contract"]
    F --> G
    T --> G
~~~

A practical procedure:

1. Catch network exceptions separately: timeouts, DNS, TLS, connection resets.
2. When a response arrives, classify by HTTP status; inspect `Content-Type` and whether a body can exist.
3. For `application/problem+json`, parse JSON with size limits and tolerate missing fields.
4. Use contract `type`/`code` to decide known business branches.
5. For unknown types, fall back by status/class; **never parse `title`/`detail` with string expressions**.
6. Honor critical headers such as `WWW-Authenticate`, `Allow`, and `Retry-After`.
7. Retry only when **safe for the method and business intent**, within retry budget, and consistent with server guidance.
8. Record `requestId`/trace ID for correlation while avoiding logging tokens or personal data.

### Python Pseudocode for Response Classification

~~~python
def classify_response(response):
    status = response.status_code
    content_type = response.headers.get("Content-Type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()

    if 200 <= status < 300:
        return {"kind": "success", "status": status}

    # Simple example focusing only on errors with bodies.
    if media_type == "application/problem+json":
        try:
            problem = response.json()
            if isinstance(problem, dict):
                return {
                    "kind": "http_problem",
                    "status": status,
                    "type": problem.get("type", "about:blank"),
                    "code": problem.get("code"),
                    "detail": problem.get("detail"),
                    "retry_after": response.headers.get("Retry-After"),
                }
        except ValueError:
            pass

    return {
        "kind": "http_error",
        "status": status,
        "retry_after": response.headers.get("Retry-After"),
    }
~~~

This is **illustrative pseudocode**: a production SDK must also handle `3xx`, `304`, `HEAD`, body size caps, mid-stream read errors, log sanitization, and HTTP client specifics. This function is called **after receiving a response**; response-less errors are handled externally.

### Do Not Infer Retry Safety from a Single Extension

If an API returns `"retryable": true` as an extension, that can only be a **hint**. The client must still check:

- Does the `POST` have an idempotency key or reconciliation path?
- Could retrying create duplicate orders or double charges?
- Are there `Retry-After` headers or quotas to honor?
- Are deadline and retry budget still available?
- Are multiple layers retrying concurrently and multiplying call counts?

Never turn a body boolean into an instruction to "immediately retry forever."

## 13. Documenting Problem Details in OpenAPI

Error documentation must publish **HTTP statuses, Content-Type, schemas, and problem types/extensions**. An OpenAPI 3.0.3 excerpt:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

components:
  schemas:
    Problem:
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
        instance:
          type: string
          format: uri-reference
        code:
          type: string

    ValidationProblem:
      allOf:
        - $ref: '#/components/schemas/Problem'
        - type: object
          properties:
            violations:
              type: array
              items:
                type: object
                required: [field, code]
                properties:
                  field:
                    type: string
                  code:
                    type: string

paths:
  /v1/orders:
    post:
      summary: Create an order
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the created order
              schema:
                type: string
        '422':
          description: Invalid input data
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ValidationProblem'
        '409':
          description: Business conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

This is a **teaching excerpt**, not a complete API contract; it omits request bodies, security schemes, full status sets, examples, and business rules. Standard Problem Details members are optional per the RFC, yet **a specific API can require certain fields** for a given problem type. Publish those requirements so SDKs validate consistently.

### Publishing a Problem Types Registry

A simple documentation table:

| Type | Primary HTTP Status | Extensions | Expected Action |
| --- | --- | --- | --- |
| `/problems/validation-error` | `422` | `violations` | Fix individual fields |
| `/problems/order-state-conflict` | `409` | Possibly `currentState` if permitted | Re-read state, change action |
| `/problems/rate-limit-exceeded` | `429` | Possibly `requestId` | Respect `Retry-After` and throttle load |
| `/problems/upstream-timeout` | `504` | Possibly `requestId` | Reconcile state if write occurred |
| `/problems/authentication-required` | `401` | Optional | Handle authentication challenge |

Actual type URIs should include the full domain and path, e.g., `https://api.example.com/problems/validation-error`. The table uses shorthand for readability.

## 14. Compatibility with Legacy APIs and Intermediaries

Many APIs already have legacy error formats:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "errorCode": "INVALID_QUANTITY",
  "message": "Invalid quantity"
}
~~~

Migrating to Problem Details improves consistency, yet **changing Content-Type and schema is a contract change that can break old clients**.

A practical migration plan:

1. Inventory existing error response formats consumed by partners, including gateway-generated errors.
2. Map legacy error codes to stable `type`s and extensions that must be preserved.
3. Author OpenAPI specs and contract tests before changing public responses.
4. If needed, support parallel formats via API versioning or documented content negotiation.
5. Keep client fallback logic for HTML, plain text, or empty-body errors.
6. Measure old client traffic, announce deprecation, and monitor parse errors post-rollout.
7. Align gateway, WAF, load balancer, and backend statuses/headers/schemas wherever possible.

### Gateways May Not Follow the Backend Body Format

A gateway might reject a missing token and return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="gateway"
Content-Type: text/html

<html><body>Unauthorized</body></html>
~~~

If the contract promises "every `401` is `application/problem+json`" while the gateway actually emits HTML, that promise is **false**. Either configure the gateway properly or document the exception honestly alongside SDK fallbacks.

Similarly, a gateway can return `429` or `504` before the backend ever sees the request. Do not conclude from an absent backend log that the client never sent the request; check intermediary logs as well.

### Content Negotiation

Clients may send `Accept: application/problem+json` when preferring this format, though servers still follow content negotiation and supported representations. In many APIs, clients send `Accept: application/json` for success responses and the server returns `application/problem+json` on errors per contract; verify media-type acceptance with concrete clients.

Do not assume simply adding an `Accept` header makes backends/gateways automatically understand Problem Details. **Format and status are determined by the server per the published contract.**

## 15. Security, Access Control, and Sensitive Data in Errors

Because Problem Details is structured, it is handy for describing errors—and also easy to misuse by exposing too much information.

### Do Not Disclose Unnecessary Internal Details

Avoid letting `detail` or extensions contain:

- SQL statements, stack traces, hostnames, internal ports, and infrastructure config.
- Access tokens, API keys, cookies, `Authorization` headers, or other secrets.
- Customer/order information belonging to organizations the caller lacks permission to access.
- Existing account clues if registration/login flows require user enumeration protection.
- Physical file paths or details useful for system probing.

A server error can return minimally:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-Id: req_91d

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Unable to complete request",
  "status": 500,
  "requestId": "req_91d"
}
~~~

More detailed records belong in internal logs tied to the same request ID. **Never return stack traces on public APIs just for debugging convenience.**

### `404` Can Be Used to Conceal Existence

An API may return `404 Not Found` instead of `403 Forbidden` to avoid revealing whether a resource exists to unauthorized callers. In that case, the body must not leak it either: "Order ord_517 belongs to org_b, you lack permission."

Security must be consistent across **status, type, detail, and extensions**. You cannot hide existence with `404` while leaking the customer's name inside `detail`.

### Never Turn Response Content into Unescaped HTML

`title`, `detail`, and echoed input fields can contain user-supplied characters. When rendering in web UIs, clients must escape for the output context; never insert raw response HTML unsafely into the DOM.

### `instance` and Request IDs Are Not Access Tokens

An `instance` URI or `requestId` aids incident investigation; it **does not grant permission to view log data**. If an endpoint exposes occurrence details, it must enforce authentication/authorization and limit disclosed data. If you prefer not exposing such URIs, omit `instance` and include only a safe correlation ID in an extension.

## 16. Error Observability and Operational Retry Classification

A diagnostic dataset can combine these layers:

| Data Type | Example | Role |
| --- | --- | --- |
| HTTP status | `504` | Classifies communication outcome |
| Problem type | `upstream-timeout` | Stable problem classification |
| Request ID | `req_8a1` | Finds gateway/backend logs |
| Trace ID | A distributed trace identifier | Links multiple spans and dependencies |
| Idempotency key | Order creation intent key per contract | Reconciliation and duplicate prevention |
| Business ID | `ord_517` | References business resource |
| Attempt number | `1`, `2` | Distinguishes retries |
| Backend commit marker | Internal transaction write trace | Verifies write outcome |

These IDs do not share identical semantics. A retry can have a **new request ID** while keeping the **same idempotency key**. A trace can span many subcalls; a business ID outlives a single request.

### Retries by Status and Semantics

| Outcome | Auto-Retry? | Reason |
| --- | --- | --- |
| `400`, `422` with field errors | Usually no with same payload | Must fix data |
| `401` | Do not retry blindly | Run appropriate authentication flow |
| `403` | Do not retry indefinitely | Insufficient permission |
| `404` | Per resource semantics | Do not assume transient error |
| `409`, `412` | Re-read and resolve conflict | Identical retry likely fails again |
| `429` | Possible after throttling, if safe | Check `Retry-After` and quotas |
| `502`, `503`, `504` | Possible within limits | Evaluate idempotency, deadline, backoff |
| No response due to timeout/reset | Unknown outcome | Reconcile if write side effects possible |

Problem Details supplies details to guide decisions, yet **never makes a write POST automatically safe to retry**.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `200 OK` + `{"success":false}` | Clients/gateways treat failures as successes | Return accurate error status and matching body |
| Using body `status` to "override" HTTP status | Contradictory response layers | Keep HTTP status and `status` consistent |
| Mixing `type` with request-specific IDs | Every error gets a distinct type | Keep `type` stable; use `instance` for occurrences |
| Parsing `detail` to determine error codes | Breaks on copy/language changes | Use stable `type` or `code` |
| Each endpoint names extensions differently | SDK needs custom adapters everywhere | Standardize schema and registry |
| Returning stack traces in `detail` | Leaks internal data | Log safely and return correlation ID |
| `401` missing `WWW-Authenticate` | Missing HTTP authentication semantics | Include proper challenge |
| `405` missing `Allow` | Missing required metadata | List supported methods |
| `429` has `Retry-After` while body says retry immediately | Contradictory guidance | One unified policy |
| Sending Problem Details on `204`/`304` | Violates no-body rules | Omit body for those statuses |
| Treating `504` as proof order was not created | Duplicates on retry | Idempotency/reconciliation |
| Promising all errors are JSON while gateway returns HTML | SDK fails parsing | Standardize gateway or add fallback |
| Forcing all errors into `about:blank` | Clients struggle to distinguish business errors | Define specific `type`s where needed |
| Changing `type` URIs arbitrarily | Old clients fail to recognize errors | Version and maintain a registry |
| Reusing `Problem Details` body to report job failed via GET without separating semantics | Conflates GET error with job error | Use job status and dedicated failure property |

## 18. End-to-End Error Contract Test Matrix

A thorough test suite verifies **status line, headers, body, and client error-handling behavior**.

| Test Case | Request | Expected Check |
| --- | --- | --- |
| Malformed data | Send invalid JSON | `400`, syntax/validation type per contract |
| Valid syntax but bad quantity | `POST` with quantity `0` | `422` or `400` per policy, extension points to right field |
| Missing token | Call protected resource | `401` and `WWW-Authenticate` |
| Unauthorized for order | Use another tenant's token | `403` or `404` per policy, no data leaked |
| Order not found | `GET` nonexistent ID | `404`, stable error body if present |
| Forbidden method | `PUT` on endpoint supporting only `GET`/`PATCH` | `405` and `Allow` |
| State conflict | Cancel delivered order | `409` + proper problem type |
| Precondition failed | `PATCH` with stale ETag | `412` and precondition error |
| Rate limit exceeded | Send past quota | `429`, `Retry-After` if published |
| Gateway upstream timeout | Artificially slow upstream | `504` or client timeout, never claim uncommitted |
| Gateway-generated error body | Gateway returns HTML instead of JSON | SDK falls back safely without crashing |
| `204`/`304`/`HEAD` | Relevant requests | Do not attempt parsing Problem Details body |
| Localization | Vary `Accept-Language` | `type` stable, `title`/`detail` may vary |
| Unknown type | Server returns new `type` | Client falls back safely by status |
| Unknown extension | Server adds new field | Client does not break on unknown field |
| Missing `status` member | Body omits optional member | Client still branches on HTTP status |
| Missing `instance` member | Body omits occurrence URI | Client still handles validly |
| Post-timeout reconciliation | Write succeeded, response lost | No duplicate created per idempotency rules |

### Consistency Verification Pseudocode

~~~python
def assert_problem_response(response, expected_status):
    assert response.status_code == expected_status

    content_type = response.headers.get("Content-Type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()
    assert media_type == "application/problem+json"

    problem = response.json()
    assert isinstance(problem, dict)

    # Core members are optional; if present, they must have valid type/semantics.
    if "type" in problem:
        assert isinstance(problem["type"], str)
    if "title" in problem:
        assert isinstance(problem["title"], str)
    if "detail" in problem:
        assert isinstance(problem["detail"], str)
    if "status" in problem:
        assert problem["status"] == expected_status

    if expected_status == 401:
        assert "WWW-Authenticate" in response.headers
    if expected_status == 405:
        assert "Allow" in response.headers
~~~

This is **pseudocode using a Python HTTP client interface**, not a full RFC validator; real APIs may mandate `type` or `code` per their contract. Do not run this on `204`/`304` or bodyless cases.

### Testing Through Gateways and Proxies

Testing handlers directly misses major issues: gateways may emit their own `401`/`429`/`504`, alter `Content-Type`, strip headers, or return default HTML. Therefore, test via the **public API endpoint**, especially for auth errors, rate limits, timeouts, and service unavailability.

## 19. Workflow for Designing a Problem Details Contract

~~~mermaid
flowchart TD
    A["A real error scenario"] --> B["Determine appropriate HTTP status"]
    B --> C["Is there a specific type clients must recognize?"]
    C -->|"Yes"| D["Define a stable type URI"]
    C -->|"No"| E["about:blank may suffice"]
    D --> F["Define title and detail"]
    E --> F
    F --> G["Need structured extensions?"]
    G --> H["Specify fields, types, security, versioning"]
    H --> I["Check required HTTP headers"]
    I --> J["OpenAPI docs + examples + contract tests"]
~~~

A practical design process:

1. **Start from real business or communication failures**, not from a pretty JSON sample.
2. Pick the **HTTP status** reflecting root cause and request state; separate client errors, server errors, and transport errors.
3. Decide **whether a dedicated problem type is needed**; if not, `about:blank` may suffice.
4. Define `type` as a stable identifier; provide a documentation page when helpful.
5. Specify short `title` and per-occurrence `detail`, never used for machine branching.
6. Add extensions only when clients genuinely need structured data; clearly specify names, types, and scope.
7. Ensure `WWW-Authenticate`, `Allow`, `Retry-After`, and HTTP-mandated headers are never omitted.
8. Design for **information security**: constrain `detail`/extension data and enforce access control on `instance`.
9. Add **correlation** and observability strategy without turning log IDs into access credentials.
10. Write **OpenAPI specs, registry entries, and tests** covering HTTP status, headers, media type, and body.
11. Test clients encountering new types, new extensions, bodyless responses, or gateway HTML.
12. Evaluate compatibility before altering any published `type`, status, or schema.

## 20. Self-Practice

**Scenario 1.** Server returns `HTTP 200 OK` with body `{"type":".../validation-error","status":422}`. What should the client do and what needs fixing?

**Hint:** This is a contradiction. The server must return the proper HTTP status, such as `422` per policy. Clients must not use the body to retroactively treat `200` as an HTTP error that was never sent.

**Scenario 2.** `type` is generated as `/problems/order-ord_517-at-10-30` per request. Why does this hurt integration?

**Hint:** `type` must identify a **stable problem category**. Occurrence IDs belong in `instance` or correlation extensions; never mint a new `type` per request.

**Scenario 3.** An API returns `401` with a full Problem Details body but omits `WWW-Authenticate`. Is this complete?

**Hint:** Not yet. Problem Details does not replace the authentication challenge HTTP requires for `401`.

**Scenario 4.** An API sends validation errors inside `detail` as `"field=name; code=TOO_LONG"`, with no extensions. What is the problem?

**Hint:** Clients are forced to parse text; language changes will break logic. Add structured extensions following a published schema.

**Scenario 5.** A GET reading a job returns `200` with `job.status=failed`. Should it instead return `500` with Problem Details?

**Hint:** No, if reading the job resource itself succeeded. The job's failed execution state is job data, distinct from an error of the GET request itself.

**Scenario 6.** Gateway returns `504` for a payment creation POST; the body claims `"paymentNotCreated":true` even though the gateway has no commit info. Can this be trusted?

**Hint:** No. `504` does not prove the transaction did not happen. Reconciliation or idempotency-key retries per contract are required.

**Scenario 7.** Server adds a `remediationUrl` extension to an existing problem type; an older client fails parsing because it rejects unknown fields. Which side needs improvement?

**Hint:** Clients should tolerate unknown extensions. Meanwhile, servers must preserve compatibility and never alter the meaning of existing fields.

**Scenario 8.** A `404` error uses `about:blank`, omitting `detail` and `instance`. Is it still valid conceptually as Problem Details?

**Hint:** Potentially yes. Core members are optional, and `about:blank` expresses a generic issue matching the HTTP status. A specific API may impose stricter requirements in its own contract.

## 21. Pre-Release Checklist

- [ ] Every error has a semantically accurate **HTTP status**, never hidden inside `200`.
- [ ] When using JSON Problem Details, `Content-Type` is `application/problem+json`.
- [ ] `type` identifies a **stable error category**; `instance`, if present, identifies the error occurrence.
- [ ] `type` is never confused with request ID, business ID, or display message.
- [ ] `title` is short and `detail` is for human readers; clients never parse text to branch.
- [ ] `status`, if present, matches the server-emitted HTTP status; never used to patch a wrong status line.
- [ ] `about:blank` is used only when no custom type is needed per contract.
- [ ] Extensions (`code`, `violations`, `requestId`, etc.) have clear semantics and schemas without contradicting `type`.
- [ ] Clients tolerate absent optional members and unrecognized extensions.
- [ ] `401` includes `WWW-Authenticate`; `405` includes `Allow`.
- [ ] `429`/`503` and `Retry-After` are handled properly when headers are used.
- [ ] `204`, `304`, `HEAD`, and response-less errors are never forced through JSON parsing.
- [ ] Errors reading a job resource are kept distinct from a job's failed execution status.
- [ ] Stack traces, SQL, tokens, or other tenants' data never appear in problem objects.
- [ ] Logs can be traced via correlation IDs without turning IDs into access credentials.
- [ ] Write operations after `504`/timeouts have reconciliation and duplicate-prevention flows.
- [ ] Type registry, OpenAPI, response examples, and contract tests stay in sync.
- [ ] Gateways, WAFs, proxies, rate limiters, and backends are all tested along the public path.
- [ ] A compatibility plan exists when migrating from legacy error JSON to Problem Details.
- [ ] Automated retries never rely solely on a `retryable` flag while ignoring method, deadline, and idempotency.

## Takeaways

**Problem Details is an HTTP error representation pattern, not a replacement for HTTP statuses.** With JSON, it is typically delivered as `application/problem+json`. `type` identifies the problem category; `title` summarizes it for humans; `status` echoes the HTTP status; `detail` describes the specific occurrence; `instance` identifies the occurrence. Extension fields like `code`, `violations`, and `requestId` are meaningful only when the API explicitly publishes their contract.

A reliable integration API keeps **status–headers–body consistent**, protects sensitive data, never confuses HTTP errors with business job states, and never assumes every error carries a JSON body. With stable types, safe client fallbacks, tested gateways, and post-timeout reconciliation, error responses become a genuinely useful part of the inter-system communication contract.
