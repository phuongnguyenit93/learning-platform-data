# Classifying Protocol, Input Data, and Business Errors

> **Chapter:** API Errors  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs based on resources, URIs, HTTP methods and status codes, with clear data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.

A REST API can easily return `400`, `404`, or `500`. What is harder is **returning the right error so the client knows what went wrong, whether it should retry, what the user needs to fix, and where operations should investigate**. If a payment is declined by a partner but the server returns `500`, the client might retry and cause duplicate transactions. If invalid JSON is returned as `409`, the client thinks there is a state conflict instead of fixing the data.

This lesson presents a method for classifying errors by **origin and handling responsibility**, then mapping them to HTTP statuses, payloads, and client behaviors. We use an ordering system example with `/orders`, `/products`, and `/payments` resources for consistent practice. This classification is useful for synchronous APIs, asynchronous processing, and multi-service integrations.

## Learning Objectives

After this lesson, you can:

1. Identify **protocol and HTTP contract** errors, **syntax and input data** errors, **business rule** errors, and **infrastructure or dependency** errors.
2. Understand why **error origin does not map one-to-one** to a single HTTP status.
3. Choose the appropriate HTTP status code in scenarios involving methods, media types, JSON, authentication, authorization, validation, resource lifecycle, optimistic concurrency, rate limits, and downstream failures.
4. Design `application/problem+json` responses with a stable structure that is observable and does not leak sensitive information.
5. Organize error-handling layers with Java/Spring, distinguishing validation from domain exceptions and unexpected failures.
6. Build guidelines for retries, idempotency, observability, and contract tests for each error category.

## 1. Two Classification Axes: Cause and HTTP Response

One initial question is **“which layer did the error occur in?”**; another question is **“according to the HTTP contract, which status should the client receive?”**. The two questions are related but not identical.

| Error group by origin | Common manifestations | Who can usually handle it? | Example statuses |
| --- | --- | --- | --- |
| **Protocol / HTTP contract** | Wrong method, URL, `Content-Type`, `Accept`, conditional headers, or HTTP authentication. | Client fixes the request, authenticates/authorizes, or gateway/API owner adjusts the contract. | `400`, `401`, `403`, `404`, `405`, `406`, `412`, `415`, `428`. |
| **Input data** | Malformed JSON, missing fields, wrong types, format, length, value range, invalid references. | Client or user fixes the input; API owner clarifies schema and error messages. | `400`, `422`, sometimes `404` depending on resource semantics. |
| **Business / domain state** | Cancelling a shipped order, ordering beyond stock, unique name already taken, logically duplicate payment request. | Client performs the appropriate business step again, refreshes state, or requires human decision. | `409`, `422`, in some cases `403` or another code per contract. |
| **Infrastructure / dependency / unexpected errors** | Database unreachable, upstream timeout, system overload, unhandled exception. | Server, operations, or dependency provider; client only retries under a safe policy. | `500`, `502`, `503`, `504`, sometimes `429` for client-facing limits. |

**There is no rule that “business error = always 409” or “input data = always 400”.** For example: a negative value that makes no sense in any state may be `422` per contract; a request to deduct inventory exceeding **available stock** is a state conflict `409`; and a stale `If-Match` is `412` because the HTTP precondition no longer holds.

### What do HTTP 4xx and 5xx mean?

- **4xx:** the server cannot or will not fulfill the request due to a condition tied to the request/client, such as missing permissions, malformed message, resource not found, conflict, or rate limit exceeded. It does not mean the end user always made a mistake; the client SDK, gateway, or API contract might have an issue.
- **5xx:** the server cannot fulfill a valid request due to an error on the server or a dependent system, or cannot complete it yet due to an infrastructure issue. The client should not have to edit JSON to fix a `503`.
- **2xx** does not mean the final business process has completed: `202 Accepted` only indicates the request was accepted for processing and the result may not be ready yet. For asynchronous operations, business errors occurring later must be reflected in the status resource or a published callback/event mechanism—you cannot change the HTTP status of an already-sent `202` response.

Classify errors right at the layer that detects them, then **translate to an HTTP response at the API boundary**. There is no need for every service layer to know details about `ResponseEntity` or `HttpStatus`.

## 2. A Request Processing Model to Locate Errors

```mermaid
flowchart TD
    A["HTTP request"] --> B["Gateway / route / HTTP parsing"]
    B --> C{"Valid method, headers,<br/>media type?"}
    C -- "No" --> P["Protocol error<br/>400 / 405 / 406 / 415 ..."]
    C -- "Yes" --> D["Authentication & authorization"]
    D --> E{"Allowed?"}
    E -- "No" --> S["401 / 403<br/>or 404 to hide resource"]
    E -- "Yes" --> F["Bind JSON / query / DTO validation"]
    F --> G{"Valid data?"}
    G -- "No" --> V["400 / 422"]
    G -- "Yes" --> H["Domain service and<br/>state checks"]
    H --> I{"Current rules and version<br/>allow it?"}
    I -- "No" --> Q["409 / 412 / 422 ..."]
    I -- "Yes" --> J["Transaction / database<br/>and dependencies"]
    J --> K{"Execution succeeded?"}
    K -- "No" --> R["Infrastructure error 5xx,<br/>or classified domain error"]
    K -- "Yes" --> O["200 / 201 / 204 / 202 ..."]
```

The diagram illustrates responsibility layers rather than **dictating an absolute order** across all frameworks, and it does not replace HTTP preconditions: `If-Match`, `If-None-Match`, and other preconditions have their own protocol evaluation rules. In practice, a Spring Security filter may handle `401/403` before MVC, a gateway may reject `413` before the request reaches the application, and authorization may need to fetch the resource after path binding.

Clearly identify **the system boundary returning the response**. If a reverse proxy returns `504`, the Java application may never see the request. When investigating, trace IDs, gateway logs, and application logs help locate the layer that actually emitted the error.

## 3. Protocol and HTTP Contract Errors

These are errors related to HTTP request structure, routing, content negotiation, preconditions, authentication/authorization, or endpoint usage rules.

### 3.1 Wrong method, path, and media type

| Scenario | Commonly used code | Reason and things to note |
| --- | --- | --- |
| Sending `POST` to a path that only supports `GET`, `PUT`. | **405 Method Not Allowed** | The path is recognized, but the method is not supported; a `405` response **must include an `Allow` header** listing the methods currently supported by the target resource. |
| `GET /api/orders/9999`, order does not exist. | **404 Not Found** | No suitable representation exists, or the server chooses not to disclose existence. |
| Sending `Content-Type: text/plain` to an endpoint that only accepts JSON. | **415 Unsupported Media Type** | The server does not support the format of the request payload. |
| Client only accepts formats with no suitable representation via `Accept`. | **406 Not Acceptable** | The server cannot produce an acceptable representation per negotiation; returning `406` depends on how the server handles negotiation. |
| Invalid request line, header, or HTTP syntax. | **400 Bad Request** | Syntax/protocol errors may be detected by the HTTP server/gateway before the application. |
| Body larger than configured limit. | **413 Content Too Large** | Do not turn this into `500`; the limit may exist at the gateway or application. |
| Headers too large. | **431 Request Header Fields Too Large** | May be caused by bloated cookies/headers or the client sending data in the wrong place. |

Example:

```http
POST /api/products/15 HTTP/1.1
Accept: application/json
```

The endpoint only allows reading and updating via `GET`, `PUT`:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "This resource does not support POST."
}
```

`HEAD` should only appear in `Allow` when the server actually supports it. Do not infer `Allow` from an imaginary list: derive it from actual routing/contract definitions.

### 3.2 `401` and `403` have different meanings

- **`401 Unauthorized`**: the request lacks valid authentication, the token is expired/invalid, or credentials were not provided. For HTTP authentication schemes, a `401` response **must send `WWW-Authenticate`** containing at least one appropriate challenge. The name “Unauthorized” is misleading; it actually means **not validly authenticated**.
- **`403 Forbidden`**: the server understood the request but refuses to authorize it; for example, an authenticated user lacks project admin permissions. It can also occur when the system determines that providing credentials would not allow the request.
- **`404 Not Found`** is sometimes chosen to **avoid disclosing the existence** of a resource the user is not authorized to know about. This is a consistent API security decision; the error body must not accidentally reveal that the order or account actually exists.

Example of a bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Valid credentials are required."
}
```

Never put access tokens, refresh tokens, secret values, or sensitive reasons into `detail` or public logs. Spring Security filters/gateways typically handle this part; you should not catch all security exceptions and turn them into `500` in controller advice.

### 3.3 HTTP preconditions and rate limits

| Code | When to use | How does the client recover? |
| --- | --- | --- |
| **412 Precondition Failed** | `If-Match`/`If-None-Match` or a valid HTTP precondition evaluated to false. | Fetch the latest state/ETag, review changes, and send the appropriate operation. |
| **428 Precondition Required** | The server requires write requests to include an appropriate HTTP precondition, but the client omitted it. | Read the validator, add `If-Match` or the required condition per contract. A `428` response **must not be stored in caches**. |
| **429 Too Many Requests** | Client/user/token exceeded the request rate-limit policy. | Respect `Retry-After` if present, use backoff, and reduce request rate; do not retry indefinitely. |

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Retry after the indicated delay.",
  "code": "RATE_LIMIT_EXCEEDED"
}
```

`Retry-After` can be a number of seconds or an HTTP-date, depending on the response. `429` is a rate-limiting rule applied to clients; `503` usually describes a service temporarily unavailable due to overload or maintenance. Some APIs apply both limits at different layers; document the policy clearly.

## 4. Input Data Errors: Syntax, Format, Values

Input goes through several steps: reading the HTTP body, parsing JSON, binding to a DTO, checking schema/Bean Validation, and then checking constraints that require business knowledge. **Different failure points call for different messages and fixes.**

### 4.1 Syntax or data type errors — usually `400`

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"quantity": 3, "productId":
```

This is incomplete JSON. The server cannot parse it into a valid message:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Malformed JSON request",
  "status": 400,
  "detail": "Request body could not be parsed.",
  "code": "INVALID_JSON"
}
```

Similarly: a numeric value passed as an object when the schema expects an integer, a path ID that cannot be parsed into the required type, a malformed query parameter, a missing required query parameter, or a header the controller cannot bind per contract. Some framework errors may use a different status depending on path/header semantics; do not assume every binding error must always be `400`.

### 4.2 Readable data that fails constraints

```json
{
  "productId": 15,
  "quantity": 0,
  "email": "not-an-email"
}
```

The JSON is valid, but `quantity` must be greater than 0 and `email` must match the defined format. An API may use:

- **`400 Bad Request`** for all contract validation errors, including Bean Validation: simple, and the default in many frameworks.
- **`422 Unprocessable Content`** when the media type and syntax are correct, but the request content cannot be processed according to its instructions—especially useful to **distinguish syntax (`400`) from input semantics (`422`)**.

Both policies can be valid depending on the contract. What matters is **choosing consistently, documenting it in OpenAPI, and testing it**, rather than returning `422` today and `400` tomorrow for the same constraint without a contract change.

Example if the contract chooses `422` for content-level validation:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "Request contains invalid values.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {"field": "quantity", "code": "MIN_VALUE", "message": "Must be greater than zero."},
    {"field": "email", "code": "INVALID_FORMAT", "message": "Invalid email format."}
  ]
}
```

**Do not echo sensitive input values** (passwords, card numbers, tokens, identity documents) in `errors`. `field` and `code` are part of the client contract; `message` is for human readers and can be localized.

### 4.3 Boundary with reference data

For example, `productId = 15` is a valid number, but product 15 does not exist:

- If the target URL is `GET /api/products/15`, `404` is natural.
- If `POST /api/orders` references a nonexistent `productId=15`, the API can return `422` for an invalid reference or `404` if the contract treats the product as the target resource to locate; document the contract and avoid exposing resources the client is not allowed to see.
- If product 15 **exists but has been discontinued**, that is usually a business state situation, which can use `409` or a content error `422` depending on command design and rules.

The key is separating “cannot parse”, “parsed but data violates schema”, and “valid data but current rules do not allow the operation”.

## 5. Business Errors: Rules and Resource State

A **domain error** is when a business rule rejects a validly expressed action. This is not necessarily a system failure: rejecting an order that exceeds stock or rejecting cancellation of a shipped order is intentional behavior.

| Scenario | Usually appropriate status | Basis for choice |
| --- | --- | --- |
| Order is already `SHIPPED`, client requests cancellation. | **409 Conflict** | Action conflicts with the current state. |
| Ordering quantity 9 when only 5 remain, under an immediate inventory-check contract. | **409 Conflict** | Cannot be fulfilled in the current inventory state. |
| `POST /projects` with a slug already in use. | **409 Conflict** | Uniqueness constraint / state conflict. |
| Promo code has an invalid format per public schema. | **400/422** | Invalid input; no need to inspect system state. |
| Promo code is well-formed but expired or not eligible for this customer group. | **422** or **409** per contract | Business condition; `409` fits if conflict with current state is the essence, `422` fits if the content cannot be accepted. |
| Update has `If-Match` with a stale ETag. | **412 Precondition Failed** | Standard HTTP precondition failed; do not turn into `409`. |
| Missing `If-Match` on an endpoint requiring conditional writes. | **428 Precondition Required** | Required precondition is missing. |
| Insufficient permissions for an admin operation. | **403 Forbidden** | Authorization issue, not a state conflict. |
| Target resource does not exist. | **404 Not Found** | Resource identification issue, unless policy requires hiding existence. |

### 5.1 Business errors need stable codes

Example `409` for a shipped order:

```http
POST /api/orders/900/cancel HTTP/1.1
Content-Type: application/json

{"reason": "CUSTOMER_REQUEST"}
```

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "This order cannot be cancelled in its current state.",
  "code": "ORDER_ALREADY_SHIPPED",
  "allowedActions": ["REQUEST_RETURN"]
}
```

Clients should use `code`/`type` as the machine-readable signal while displaying appropriate next steps. If the data is sensitive or the user is not allowed to see the state, the response must remain neutral.

### 5.2 Concurrency is a data responsibility, not a status code

Do not do this:

```java
if (inventory.getAvailable() >= requested) {
    inventory.setAvailable(inventory.getAvailable() - requested);
    repository.save(inventory);
}
```

If two requests simultaneously read available stock as 5 and both subtract 4, both can pass the check and oversell. The server must enforce the check and update **atomically**, for example with a conditional SQL statement:

```sql
UPDATE inventory
SET available = available - :requested
WHERE sku = :sku
  AND available >= :requested;
```

If the number of updated rows is 0, the service determines whether the SKU does not exist or stock is insufficient per contract (typically `404` or `409`), while also accounting for concurrent transactions or deleted resources. Changing the response from `500` to `409` **does not fix a race condition by itself**.

For sensitive operations like payments, you also need idempotency keys, unique constraints, an outbox, reconciliation, and a safe retry policy. Domain errors are part of the commercial contract, but the application must protect correctness underneath.

## 6. Infrastructure and Dependency Errors: Avoid Blaming the Client

A request may be completely valid, yet the server cannot process it because of database, DNS, network, queue, upstream, or application failures.

| Status | When appropriate | Avoid confusing with |
| --- | --- | --- |
| **500 Internal Server Error** | Server encounters an unexpected condition with no more specific 5xx code. | Do not use for predictable validation or business rejections. |
| **502 Bad Gateway** | Server acting as a gateway/proxy received an invalid response from upstream. | Not a blanket code for every partner error; depends on component role and contract. |
| **503 Service Unavailable** | Service is temporarily unable to handle requests due to overload/maintenance or capacity shortage; may send `Retry-After`. | Do not use `429` for system-wide overload if the issue is not a client quota. |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely response from an upstream needed to complete the request. | Not every Java `SocketTimeoutException` means the application is a gateway and must return `504`. |

### A dependency error can transition into a business state

Suppose the API receives an order placement request, calls a payment provider, and times out. There are two different designs:

1. **Synchronous API:** there is no way to know yet whether the payment was captured. The server must handle the uncertain state and must not assume “failed” and carelessly charge again. If it cannot fulfill the request, return an error appropriate for the API boundary, while always ensuring reconciliation/idempotency.
2. **Asynchronous processing API:** the valid request is durably persisted and returns `202 Accepted` with a tracking resource. Later, the business state can become `PENDING`, `PAID`, or `FAILED`. A partner failure is reflected via the job's status or domain error fields when results arrive. You cannot send a new `500` after a `202` response has already been sent.

**The status describes the outcome of the current HTTP request**, not necessarily the final outcome of a long-running background process.

### Business-safe dependency retry policy

For `502`/`503`/`504` or network timeouts, retries can help, but you need:

- a cap on attempt count and total duration, **exponential backoff with jitter**, and honoring `Retry-After` if returned;
- automatic retries only when the operation is safe/idempotent or backed by an **idempotency key + result store** sufficient to prevent duplicate side effects;
- distinguishing a response timeout from **non-execution**: losing the response does not prove the server did not commit;
- circuit breakers, deadlines, and concurrency limits to avoid amplifying an outage;
- for payment operations, checking the result by transaction/idempotency key before retrying.

`GET` and `HEAD` are safe methods under HTTP semantics; `PUT` and `DELETE` are idempotent under method semantics, though you still must account for application logic, preconditions, and external side effects. `POST` generally requires its own idempotency mechanism if it is to be retried automatically and safely.

## 7. Decision Matrix: Which Error Fires First?

In practice, a single request may have both malformed JSON and an expired token; or a stale ETag and an unauthorized resource. Do not build a rigid priority tree that ignores framework behavior, security, or standard semantics.

```mermaid
flowchart TD
    A["Request needs an error response"] --> B{"Error from HTTP parser,<br/>routing, or media type?"}
    B -- "Yes" --> P["Appropriate protocol status<br/>400 / 405 / 406 / 413 / 415 ..."]
    B -- "No" --> C{"Authenticated / authorized<br/>for the action?"}
    C -- "Invalid" --> SEC["401 / 403<br/>or 404 per hiding policy"]
    C -- "Valid" --> D{"Input syntax / binding /<br/>schema valid?"}
    D -- "No" --> VAL["400 or 422<br/>per contract"]
    D -- "Yes" --> E{"Conditional header<br/>required / evaluated?"}
    E -- "Missing required" --> PREQ["428"]
    E -- "Condition false" --> PF["412"]
    E -- "Satisfied" --> F{"Business state rules<br/>allow it?"}
    F -- "No" --> CON["409 or 422<br/>per semantics"]
    F -- "Yes" --> G{"Save / execution<br/>succeeded?"}
    G -- "No" --> ERR["5xx if server failure,<br/>or properly classified error"]
    G -- "Yes" --> OK["Appropriate 2xx / 3xx"]
```

The tree helps you learn how to locate errors, but **actual execution order may differ**: a proxy rejects oversized bodies before authentication, Spring Security usually runs before MVC validation, and HTTP preconditions have their own evaluation rules. A request that already fails due to method or authorization might never evaluate `If-Match`. Do not use this table to conclude that `428` must always be returned before `403`.

### Commonly misclassified scenarios

| Scenario | Suggested response | Reason |
| --- | --- | --- |
| `POST /orders` with JSON missing a closing brace. | `400` | Syntax error. |
| Valid JSON, `quantity = 0`. | `400` or `422` | Input constraint violation per contract. |
| `GET /orders/123` with no resource. | `404` | Resource does not exist / hidden. |
| `POST /orders/123/cancel` when already shipped. | `409` | State conflict. |
| `PATCH` missing `If-Match` when endpoint requires it. | `428` | Missing HTTP precondition. |
| `PATCH` with stale `If-Match`. | `412` | HTTP precondition failed. |
| `POST` with an existing unique business key. | `409` | Uniqueness constraint conflict. |
| Expired bearer token. | `401`, with appropriate challenge. | Not validly authenticated. |
| Valid user without permission to view project. | `403` or `404` per policy. | Access control and avoiding existence leaks. |
| `POST` hits API rate limit. | `429` | Client/quota throttling. |
| DB is down, transaction fails to commit. | Usually `500` or `503` depending on context. | Not an input error. |
| Gateway times out waiting on upstream. | `504` | Timeout at the gateway. |
| Unsupported request body `Content-Type`. | `415` | Wrong request media type. |

If the client is authorized to see the resource, but the endpoint uses `PATCH` and the `Content-Type` is unsupported, `415` is generally more accurate than `422`. If the API does not support `POST` on the resource, `405` is more appropriate than a domain `409` response.

## 8. Standardizing Errors with Problem Details

**RFC 9457** defines the Problem Details format for representing errors using the **`application/problem+json`** media type (and `application/problem+xml` where supported). Instead of each API returning `{"error":"..." }` with varying shapes, a consistent standard enables stable client handling and logging.

Common standard fields:

| Field | Meaning | Notes |
| --- | --- | --- |
| `type` | URI identifying the problem type; may link to explanatory docs. | May use `about:blank` for generic errors; in that case `title` usually matches the status reason phrase. |
| `title` | Short, stable summary of the **problem type**. | Should not vary from request to request. |
| `status` | HTTP status code describing the error; useful if the payload passes through intermediaries. | The HTTP status line remains authoritative in an HTTP response; never let the two values contradict. |
| `detail` | Specific explanation for this occurrence of the problem. | Human-readable language; should not be used to drive client logic. |
| `instance` | URI identifying the specific occurrence or instance context. | May be a relative URI; does not have to be a public web page. |
| **Extensions** | API-added fields such as `code`, `traceId`, `errors`, `allowedActions`. | Design stable namespaces, types, and contracts; must not contain sensitive information. |

Validation example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7a13

{
  "type": "https://api.example.test/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "Two fields contain invalid values.",
  "instance": "/errors/req-7a13",
  "code": "VALIDATION_FAILED",
  "traceId": "req-7a13",
  "errors": [
    {"field": "quantity", "code": "MIN_VALUE", "message": "Must be greater than zero."},
    {"field": "email", "code": "INVALID_FORMAT", "message": "Invalid email address."}
  ]
}
```

System error example:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 20
Cache-Control: no-store
X-Request-Id: req-7a14

{
  "type": "https://api.example.test/problems/service-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The service cannot complete this request at the moment.",
  "instance": "/errors/req-7a14",
  "code": "SERVICE_UNAVAILABLE",
  "traceId": "req-7a14"
}
```

**Never** expose SQL queries, stack traces, internal hosts, database connection URLs, access tokens, passwords, or other users' transaction details in public responses. Internal logs may carry deeper causes, but still require redaction and access controls.

### Long-term error conventions

A contract should decide:

1. **HTTP status code:** for overall protocol behavior.
2. **Stable `type` or `code`:** for the application error category handled by clients.
3. **`errors[]`:** only for field-level validation when needed; never force clients to parse English text.
4. **`traceId` / request ID:** links to logs and traces without leaking secret IDs.
5. **Localizable messages:** do not change `code` when translating `detail`.
6. **`Retry-After`:** return when there is a sound basis for a retry delay/condition; never invent a number of seconds.
7. **Security/caching:** consider `Cache-Control: no-store` for errors carrying personal or sensitive information; some responses like `404` are cacheable under HTTP unless adjusted, so caching policies must be deliberate.

There is no requirement that every Problem Details object contain all fields. `type` may default to `about:blank`; the API should document extensions and restrict data leakage.

## 9. Designing HTTP-Independent Domain Exceptions

To keep business logic testable, services can throw exceptions or return domain results **independent of Spring MVC**. The API layer translates them into statuses and Problem Details.

A minimal classification:

| Internal error type | Example | Mapping at the HTTP boundary |
| --- | --- | --- |
| `MalformedRequest` | Cannot parse body/param. | `400` or appropriate protocol code. |
| `InputValidationFailure` | Quantity below minimum, invalid email format. | `400` or `422` per convention. |
| `ResourceNotFound` | Order not found for valid ID and permissions. | `404`. |
| `DomainConflict` | Order already shipped, slug exists, inventory changed. | `409`. |
| `DomainRuleViolation` | Syntactically valid content, but action is invalid under defined rules. | `422` or `409` depending on state/contract. |
| `StaleVersion` | `If-Match` condition does not match. | `412`. |
| `PreconditionMissing` | Required header is missing. | `428`. |
| `DependencyUnavailable` | Dependency temporarily unresponsive; server operation unavailable. | `503`, or `502/504` if gateway semantics apply. |
| `UnexpectedFailure` | Bug, unforeseen failure. | `500`, without leaking internal details. |

Never map `IllegalArgumentException` → `400` globally across an entire application because an `IllegalArgumentException` can be a **server-side programming bug**, not client input. Nor should you map every `DataIntegrityViolationException` to `409`: it could be a user-induced unique conflict, or it could be a schema bug, broken relation, or erroneous internal operation.

### Suggested handling layering

```mermaid
flowchart LR
    C["HTTP client"] --> M["Controller<br/>reads headers/body"]
    M --> S["Application service<br/>business rules"]
    S --> R["Repository / gateway<br/>DB and upstream"]
    R -. "Data/transaction error" .-> S
    S -. "Typed domain error" .-> H["@RestControllerAdvice<br/>or error mapper"]
    M -. "HTTP / binding error" .-> H
    H --> P["HTTP status +<br/>Problem Details"]
    P --> C
    H -. "PII-redacted trace/log" .-> O["Observability"]
```

Security filters and gateways have their own error mappers for `401`, `403`, and errors occurring before MVC. Standardize payloads in those layers if the organization requires a uniform error format.

## 10. Java/Spring Boot: Classification and Error Mapping Examples

The following examples target **Spring Boot 3 / Spring Framework 6 and above** (using `jakarta.validation`, `ProblemDetail`, `@RestControllerAdvice`). These snippets illustrate layer boundaries; a real project must add repositories, security configuration, database migrations, idempotency, and logging.

### 10.1 DTO and controller

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;

record CreateOrderRequest(
    @NotNull Long productId,
    @NotNull @Min(1) Integer quantity
) {}

record OrderResponse(long id, String status) {}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse order = service.create(request.productId(), request.quantity());

        return ResponseEntity
            .created(URI.create("/api/orders/" + order.id()))
            .body(order);
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable long id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

- `@Valid`/`@NotNull`/`@Min` validate parsed input. By default Spring MVC usually returns `400` for `MethodArgumentNotValidException`; below we choose **`422` for Bean Validation** as the policy of the illustrative API.
- If JSON cannot be parsed, Spring MVC typically throws `HttpMessageNotReadableException`; this differs from the validation above.
- `OrderNotFoundException` and `OrderStateConflictException` from the service are domain events/errors. The controller should not return `500` for them.
- You can add `@PreAuthorize` or security filters for authorization; never assume a client-supplied `productId` or path ID is enough to establish access rights.

### 10.2 Meaningful exceptions at the application layer

```java
final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException() {
        super("Order not found");
    }
}

final class OrderStateConflictException extends RuntimeException {
    OrderStateConflictException(String safeMessage) {
        super(safeMessage);
    }
}

final class RuleViolationException extends RuntimeException {
    RuleViolationException(String safeMessage) {
        super(safeMessage);
    }
}
```

In a real project, you can use sealed result types, error codes, or an exception hierarchy; the focus is **clear semantics**, never letting SQL message strings decide the status code.

### 10.3 Controller Advice returning Problem Details

```java
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import java.net.URI;
import java.util.List;

@RestControllerAdvice
class ApiErrorHandler {
    private static final Logger log = LoggerFactory.getLogger(ApiErrorHandler.class);

    private static ProblemDetail problem(
            HttpStatusCode status, String type, String title, String detail, String code) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(status, detail);
        p.setType(URI.create("https://api.example.test/problems/" + type));
        p.setTitle(title);
        p.setProperty("code", code);
        return p;
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> malformedJson() {
        var p = problem(
            HttpStatus.BAD_REQUEST, "malformed-json", "Malformed JSON",
            "Request body could not be parsed.", "INVALID_JSON");
        return ResponseEntity.badRequest().body(p);
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<ProblemDetail> pathOrQueryType() {
        var p = problem(
            HttpStatus.BAD_REQUEST, "invalid-parameter", "Invalid parameter",
            "A path or query parameter has an invalid type.", "INVALID_PARAMETER");
        return ResponseEntity.badRequest().body(p);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidDto(MethodArgumentNotValidException ex) {
        var p = problem(
            HttpStatus.UNPROCESSABLE_ENTITY, "validation", "Validation failed",
            "Request contains invalid fields.", "VALIDATION_FAILED");
        List<FieldIssue> issues = ex.getBindingResult().getFieldErrors()
            .stream()
            .map(e -> new FieldIssue(
                e.getField(),
                e.getCode() == null ? "INVALID" : e.getCode(),
                "Invalid value for this field"))
            .toList();
        p.setProperty("errors", issues);
        return ResponseEntity.unprocessableEntity().body(p);
    }

    record FieldIssue(String field, String code, String message) {}

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> missing() {
        var p = problem(
            HttpStatus.NOT_FOUND, "order-not-found", "Order not found",
            "The requested order is unavailable.", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(p);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> conflict() {
        var p = problem(
            HttpStatus.CONFLICT, "order-state-conflict", "Order state conflict",
            "The requested operation conflicts with the current order state.",
            "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(p);
    }

    @ExceptionHandler(RuleViolationException.class)
    ResponseEntity<ProblemDetail> businessRule() {
        var p = problem(
            HttpStatus.UNPROCESSABLE_ENTITY, "business-rule", "Business rule violation",
            "The requested action violates a business rule.", "BUSINESS_RULE_VIOLATION");
        return ResponseEntity.unprocessableEntity().body(p);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> unexpected(Exception ex, HttpServletRequest request) {
        // Log internal cause under redaction and access-control policies.
        log.error("Unhandled API failure at {}", request.getRequestURI(), ex);
        var p = problem(
            HttpStatus.INTERNAL_SERVER_ERROR, "internal-error", "Internal server error",
            "The request could not be completed.", "INTERNAL_ERROR");
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(p);
    }
}
```

**Implementation notes:**

- This is an example of **a specific policy**: malformed body parse → `400`, Bean Validation → `422`, incompatible order state → `409`, missing resource → `404`, unexpected → `500`. If a team chooses `400` for validation, update the mapping, contract, and tests consistently.
- When catching broad `Exception`, check how Spring/the framework represents built-in HTTP errors (such as `405`, `415`, `406`). In production applications, **do not put a 500 handler over all default MVC exceptions**, as it can accidentally turn protocol errors into `500`. You can extend `ResponseEntityExceptionHandler` and override specific methods, or provide handlers for framework exceptions preserving their statuses; ensure the general handler does not overwrite an already-decided status.
- `401/403` are usually handled in Spring Security (`AuthenticationEntryPoint`, `AccessDeniedHandler`) before controller advice. Use the same `ProblemDetail` format, applied at the right layer.
- Unique constraint cases need a handler **scoped to the recognized operation/column/constraint**, after which the service translates to a `409` domain error; do not catch every database error as a conflict.
- The `FieldIssue` message in the example intentionally omits the **rejected value** from the response. Real systems can use safe localized messages that do not leak sensitive data.
- Request IDs / trace IDs are usually supplied by filters or gateways; they can be added to `ProblemDetail` in a shared layer and put in MDC for investigation. Never return the full stack trace to clients.

If the application chooses `ResponseEntityExceptionHandler` to handle built-in MVC errors, overrides should be designed alongside domain handlers so two branches do not produce differently structured payloads. Large APIs may split error mappers by module while sharing status, code, and security rules.

## 11. OpenAPI Structure and Client Contract

Errors are **part of the public API**, not an internal implementation detail. Define statuses, media types, error types, and examples where clients will read them.

The following YAML snippet illustrates the `POST /api/orders` resource:

```yaml
paths:
  /api/orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
        '400':
          description: Malformed JSON or invalid request framing
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '401':
          description: Authentication required
        '403':
          description: Forbidden
        '409':
          description: Inventory or order state conflict
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '415':
          description: Unsupported request media type
        '422':
          description: Valid JSON but invalid field values
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '429':
          description: Rate limit reached
        '503':
          description: Service temporarily unavailable
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [productId, quantity]
      properties:
        productId: { type: integer, format: int64 }
        quantity: { type: integer, minimum: 1 }
    ApiProblem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string, format: uri-reference }
        code: { type: string }
      additionalProperties: true
```

This is a condensed contract snippet: a real application must add `securitySchemes`/`security`, error body examples, shared metadata, and statuses matching the chosen policy. Do not declare `409` or `422` while the implementation returns `500` everywhere; contract tests must verify actual behavior.

If multiple endpoints share Problem Details, `responses` can be extracted into reusable components, but **application `code` values must still be documented per business rule**. Clients should check the status and stable code before deciding UI or retry behavior.

## 12. Guiding Clients to Handle Errors Safely

A useful error response must lead to a concrete action.

| Category / status | Default client action | Do not do |
| --- | --- | --- |
| `400` syntax | Fix payload, types, parameters/headers per contract; report technical error clearly to developers. | Retry the exact same request. |
| `422` validation | Display field-level errors, prompt user to fix content. | Retry with the same data. |
| `401` | Sign in / refresh credentials safely per auth mechanism; ensure no infinite loop. | Repeatedly resend expired tokens. |
| `403` | Report insufficient permissions or follow an access-request flow. | Automatically switch accounts/tokens to bypass policy. |
| `404` | Display resource missing / unavailable; verify route or permissions. | Guess other IDs to probe data. |
| `409` | Read conflict code, reload state when needed, resolve the conflict. | Blindly retry when state has not changed. |
| `412` | Reload ETag and representation, review changes, merge before writing again. | Swap in the new ETag and immediately overwrite prior content. |
| `428` | Obtain required precondition and send a conditional request. | Use `If-Match: *` to bypass version protection. |
| `429` | Honor `Retry-After` and apply bounded throttling/backoff. | Send parallel retries that worsen limit breaches. |
| `500/502/503/504` | Retry conditionally with idempotency, deadlines, and backoff; if prolonged, show an appropriate status. | Assume side effects did not happen just because the response is an error or timeout. |

For mobile/offline clients, pending requests may be queued for synchronization, but validation, auth expiry, and conflict resolution must be re-evaluated when connectivity returns. Do not automatically replay batches of stale operations when resource state has changed.

### A UI handling example

When a checkout screen receives `409` with `code=INSUFFICIENT_STOCK`, the app reloads available stock, preserves the cart, suggests reducing quantity, and submits the order command only after the user confirms. If it receives `503` because the service is temporarily down, the app informs the user that the order is unconfirmed and provides a button to check status by request ID / idempotency key before retrying payment.

These are **two different recovery paths**: business errors require a new decision, whereas infrastructure errors require checking the outcome and bounding retries.

## 13. Testing Error Classification and End-to-End Contracts

Do not stop at `@RestControllerAdvice` unit tests. Testing must verify **status, body, headers, and final data state**.

| Test | Context | Expectation |
| --- | --- | --- |
| T01 | `POST /orders` with truncated JSON. | `400`, `Content-Type: application/problem+json`, `code=INVALID_JSON`; no order created. |
| T02 | `POST /orders` with `quantity=0`. | `422` per illustrative contract, with `errors[].field=quantity`. |
| T03 | `POST /orders` with `Content-Type: text/plain`. | `415`; framework/gateway does not turn it into `500`. |
| T04 | `POST` to a resource that only supports `GET`. | `405` with accurate `Allow` header. |
| T05 | `GET` for nonexistent resource. | `404` and response leaks no sensitive data. |
| T06 | Missing token for protected endpoint. | `401` and `WWW-Authenticate` matching the auth scheme. |
| T07 | Valid token without permission. | `403` or `404` per defined policy; no data leakage. |
| T08 | Cancel an order already `SHIPPED`. | `409` with stable domain code; order state unchanged. |
| T09 | Create two projects with the same slug concurrently. | One succeeds, the other gets `409`; unique constraint intact. |
| T10 | Missing `If-Match` on an endpoint that requires it. | `428`; no changes written; response not cached. |
| T11 | `If-Match` containing a stale ETag. | `412`, no lost updates. |
| T12 | Exceeding client quota. | `429` and backoff instruction (with `Retry-After` if server provides it). |
| T13 | Database unavailable on a valid request. | Contract-compliant 5xx (typically `503` if temporarily unavailable), logs contain correlation ID, no SQL leaked. |
| T14 | Gateway times out waiting on upstream. | `504` at the gateway, without faking a controller exception. |
| T15 | Retry `POST payment` after timeout. | Does not create two charges for the same key; supports checking outcome. |
| T16 | Test unclassified exception. | Generic `500`, internal details written only to protected logs. |
| T17 | Send `Accept` only for a format the API does not provide. | `406` if negotiation rejects it per contract. |
| T18 | Body exceeds gateway limit. | `413` or corresponding error per policy; does not reach domain flow. |

### Concurrency testing with a real database

If a service checks `stock >= quantity` in application code and then writes separately, two concurrent requests can both pass. Tests must use a real database and real transactions, with two clients trying to order quantity 4 when only 5 are available:

```text
Given: SKU A100 has available = 5.
When:  Two independent POST /orders arrive nearly concurrently, each with quantity = 4.
Then:  At most one order is confirmed reserving 4 items.
       The other request is rejected per domain contract, e.g. 409.
       available is non-negative; two committed transactions must not deduct the same stock.
```

Similarly, test optimistic concurrency on `PATCH` using two requests with the same ETag: one commits, and the other receives `412`. Testing only an exception mapper with mocks does not prove that data avoids lost updates.

### What contract tests must verify

- `Content-Type` header and actual status line match the `status` field inside the problem body.
- `type`, `code`, and `errors` maintain stable formats across API versions.
- Validation errors do not contain sensitive rejected values.
- Auth error codes match the layer/gateway and are not turned into `500` by an `Exception` handler.
- `405` returns `Allow` and `401` includes a challenge when required.
- `428` obeys the no-cache policy.
- Data remains unchanged when requests are rejected by validation, conflict, or precondition.
- Repeated errors, retries, and timeouts preserve business correctness.

## 14. Observing Errors in Production and Preventing Information Leakage

Status codes are an operational signal, but not enough to find root causes. You should record:

- `requestId`/`traceId` tied to the request, containing no personal data.
- HTTP method, route **template** (e.g., `/orders/{id}` rather than a concrete ID), status, error `code`, and API version.
- Processing latency, affected dependency, retry timing, and downstream correlation.
- Error rates by category and business journey, not just total `4xx` or `5xx`.
- Codes with multiple causes (like `409`) need granular `code` values such as `ORDER_STATE_CONFLICT` and `SLUG_CONFLICT`.

Useful metrics:

| Metric / indicator | Purpose | Suggested alert |
| --- | --- | --- |
| `http_requests_total{route,status}` | Track per-endpoint error counts. | `5xx` spikes relative to SLO/error budget. |
| `api_errors_total{route,code}` | Detect specific client SDK or business issues. | Sudden spike in `INVALID_JSON` after a client release. |
| `dependency_timeout_total{dependency}` | Track upstream timeouts. | Sustained increase alongside `502/504/503`. |
| `idempotency_conflict_total` | Identify clients misusing keys or contending. | Spike with specific `409` code. |
| `validation_failure_total{field_code}` | Prioritize UX/input contract fixes. | One field failing heavily after a schema change. |
| `checkout_success_rate` | Track business outcomes. | Business errors rising even with zero `5xx`. |

Never put `userId`, `orderId`, raw path, email, or token in metric labels: high cardinality and potential data exposure. Use access-controlled traces/logs to look up individual requests. `4xx` is not always “fine”: an unusual `401` spike may signal a broken auth rollout, a `429` spike may disrupt users, and a `409` spike may reflect a race condition or degraded UX.

Full stack trace and payload logs can be highly sensitive; enforce redaction, retention, access control, and appropriate log levels per error category. Predictable validation failures do not need a stack trace per request like an unexpected error.

## 15. Common Mistakes and Fixes

| Mistake | Harm | Fix |
| --- | --- | --- |
| Returning `200 OK` with `{"success":false}` for all errors. | Proxies, SDKs, monitoring, and caches miss HTTP errors; clients have to guess. | Return the proper HTTP status and use a standard body to explain. |
| Returning `500` for malformed JSON or predictable business errors. | Clients retry wrongly, SLOs get polluted, and bugs are masked. | Classify at parser/validation/domain before reaching the error mapper. |
| Turning every validation error into `409`. | Users do not know which field to fix. | Separate syntax, input semantics, and state conflicts. |
| Returning `401` for an authenticated user lacking permission. | Clients keep refreshing tokens in a loop. | Use `403` or `404` per policy. |
| Returning `403` for an expired token when re-authentication is needed. | Clients do not understand they must sign in again. | Use `401` with the appropriate challenge. |
| `@ExceptionHandler(Exception.class)` turning all framework errors into `500`. | Converts `405`, `415`, `406` into system errors. | Preserve existing statuses or use specific MVC handlers. |
| Catching every `DataIntegrityViolationException` as `409`. | Hides internal data errors and schema bugs. | Only map constraints with known business meaning. |
| Confusing `412` with `409`. | Clients do not know whether to fetch a new ETag or change business state. | Follow conditional header semantics. |
| Sending SQL exceptions / stack traces to clients. | Leaks system structure, accounts, personal data. | Concise public Problem Details; protected internal traces. |
| Automatically retrying all `4xx/5xx`. | Amplifies load, causes duplicate side effects or infinite loops. | Base retry policy on error category, method, idempotency, and deadlines. |
| Clients comparing `detail` strings. | Localization/copy edits break SDKs. | Provide stable `type`/`code` and documented extensions. |
| Testing only status codes, not final data state. | Race conditions persist despite accurate error codes. | Integration tests for concurrency, transactions, idempotency, and state. |

## 16. Practice Exercise: Designing an Error Table for an Ordering API

Given a system with:

- `POST /api/orders`: creates an order with `productId` and `quantity`; atomically deducts inventory.
- `POST /api/orders/{id}/cancel`: cancels only when the state allows it.
- `PATCH /api/orders/{id}`: updates with required `If-Match`.
- `POST /api/payments`: uses an idempotency key when calling a payment partner.
- `GET /api/orders/{id}`: readable only by the order owner or an admin.

### Part A — Choosing status and action

| No. | Scenario | Learner fills in |
| --- | --- | --- |
| 1 | Client sends a JSON body missing a closing `}`. | Status, `code`, should it retry? |
| 2 | `quantity = -3`, completely valid JSON. | Status per validation policy and field error. |
| 3 | `Content-Type: text/plain` to a JSON-only endpoint. | Protocol status. |
| 4 | Expired token. | Status, which header is needed? |
| 5 | Valid token reading someone else's order. | Choose `403` or `404` policy, explain. |
| 6 | Order is already shipped, client requests cancellation. | Status, `code`, and guidance for action. |
| 7 | Stock only has 2 left, client orders 5. | Status and transaction constraint to protect. |
| 8 | `PATCH` missing `If-Match`. | Status and how to obtain the validator. |
| 9 | `PATCH` with stale `If-Match`. | Status and conflict resolution flow. |
| 10 | Client exceeds 100 requests/minute quota. | Status and retry strategy. |
| 11 | DB temporarily loses connection on a valid request. | Appropriate 5xx status and safe message. |
| 12 | API returned `202`, then worker fails to collect payment. | Where is the error reflected after the response was sent? |
| 13 | Client resends payment request after losing the response. | What mechanism besides status prevents double charging? |

### Part B — Contract design

Write an `application/problem+json` example for at least three groups: **`INVALID_JSON`**, **`INSUFFICIENT_STOCK`**, and **`SERVICE_UNAVAILABLE`**. Each example must include the appropriate HTTP status, `type`, `title`, `status`, `detail`, and `code`. Decide when to include `errors[]`, `traceId`, and `Retry-After` in responses, and explain why secret data must not be echoed.

### Part C — Java/Spring testing

Design MVC tests for malformed JSON, validation, 405, 415, 401/403, and domain `409`. Then write an integration test against a real database with two concurrent requests deducting inventory; verify one request is rejected and stock stays non-negative. Add a payment retry test across a timeout: the partner succeeds, the response is lost, and the client resends the old key.

### Short answer guide

| No. | Approach |
| --- | --- |
| 1 | **400** `INVALID_JSON`; fix the request before resending. |
| 2 | **422** if adopting a policy distinguishing syntactically valid but semantically invalid content; **400** is also valid if the validation contract standardizes on it. |
| 3 | **415 Unsupported Media Type**. |
| 4 | **401 Unauthorized** with `WWW-Authenticate` matching the auth scheme. |
| 5 | **403**, or **404** if policy hides existence; body must not leak order details. |
| 6 | **409** `ORDER_STATE_CONFLICT`; suggest a return flow when valid. |
| 7 | **409** `INSUFFICIENT_STOCK` per contract; must use atomic inventory updates and prevent races. |
| 8 | **428**; fetch ETag and send `If-Match`. |
| 9 | **412**; re-read resource and decide how to merge changes before retrying. |
| 10 | **429**, honor `Retry-After` if present; bounded backoff. |
| 11 | Could be **503** if server is temporarily unavailable; for other unexpected failures, **500**. Never leak DB configuration. |
| 12 | The job/order/payment status resource must represent the business failure; you cannot alter the earlier `202` status. |
| 13 | Stable idempotency key, deduplication/result store, reconciliation with payment provider; never assume a timeout means unprocessed. |

### Self-assessment criteria

A solution meets requirements when it:

- Distinguishes **error origin** from **HTTP response semantics**.
- Does not conflate `400`, `422`, and `409`; knows when to use `412`/`428`.
- Handles auth/authorization, methods, media types, and rate limits at the right layer.
- Has a stable public error payload sufficient for clients without leaking internals.
- Has a safe retry policy and evidence of state preservation under concurrency.
- Has tests verifying framework/gateway errors, not just domain exceptions.

**Key takeaway:** good API error classification means **identifying the originating layer accurately, choosing statuses based on HTTP semantics, providing just enough information for the client to act, and protecting data across every error branch**. When all four are done right, APIs are easier to integrate, suffer fewer bad retries, and are much easier to operate.
