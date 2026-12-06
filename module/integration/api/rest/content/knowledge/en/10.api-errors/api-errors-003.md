# type, title, status, detail, and instance

> **Module:** INTEGRATION_API_REST — learn to design REST APIs based on resources, URIs, HTTP methods and status codes; build clear data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.  
> **Chapter:** API Errors.  
> **Focus:** The five standard members **`type`, `title`, `status`, `detail`, and `instance`** in HTTP Problem Details (RFC 9457), and how to create a stable, safe, and testable error contract.

## 1. Problem: The API Returns an Error, but the Client Doesn't Know What to Do

An app calls an API to create a product:

```http
POST /api/products HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/problem+json

{"sku":"KB-001","name":"Keyboard","price":1500000}
```

If the SKU already exists, the server might return a sparse response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"Something went wrong"}
```

The client does not know whether it is a syntax error, a duplicate SKU, or a transient failure; the user does not know what to fix, and operations cannot locate the failing request. Another backend team might return a different format, such as `{"message":"duplicate"}` or `{"code":1234}`, forcing the frontend to maintain different parsing branches per endpoint.

**Problem Details** is a standard HTTP format for describing a problem returned in an error response, currently defined in **RFC 9457** (replacing RFC 7807). For JSON, the media type is **`application/problem+json`**. It unifies the error shape while allowing each API to define its own business error types.

Example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/sku-already-exists",
  "title": "SKU already exists",
  "status": 409,
  "detail": "Cannot create product because the SKU is already in use.",
  "instance": "/problems/occurrences/req-8b7d2",
  "code": "SKU_ALREADY_EXISTS"
}
```

In this response, HTTP status `409` indicates the request conflicts with current state; `type` tells the program the **problem type**; `title` summarizes it; `detail` explains the specific occurrence; `instance` identifies this occurrence; `code` is an API-defined extension member.

After this lesson, learners can:

1. Distinguish the roles, rules, and usage examples of the five standard members.
2. Design stable `type` values, consistent `title` values, and helpful `detail` messages without leaking sensitive information.
3. Understand why `status` in the body is purely supplemental to the **actual HTTP status**.
4. Use `instance` and correlation/trace IDs to aid incident investigation.
5. Extend Problem Details for validation errors while preserving the standard contract.
6. Implement error handlers in Spring and OpenAPI specifications, and write tests covering content, status codes, and headers.

## 2. Where Problem Details Fits in a REST API

An HTTP response consists of a **status line**, **headers**, and optionally a **body**. Problem Details defines the structure of the **problem-describing body**; it does not replace the other components.

```mermaid
flowchart TD
    C["HTTP client"] --> R["REST endpoint"]
    R --> A{"Request succeeded?"}
    A -->|Yes| OK["2xx + representation per contract"]
    A -->|No| H["Choose appropriate HTTP status"]
    H --> P["Create Problem Details<br/>type/title/status/detail/instance"]
    P --> S["Return Content-Type:<br/>application/problem+json"]
    S --> C
```

For example, when authentication fails, the response must carry `401 Unauthorized` and a `WWW-Authenticate` header when applicable. Problem Details can describe the error in the body, but **must not omit the protocol requirement of the authentication header**. Likewise, a `429 Too Many Requests` can carry `Retry-After` to indicate an appropriate wait time or interval alongside Problem Details.

Problem Details does not mandate that every API use it for every error. Some APIs return only status codes and headers; others use a custom error format per contract. However, once `application/problem+json` is chosen, clients can expect structure and semantics conforming to RFC 9457.

### 2.1. Must all standard members appear?

**No.** In RFC 9457, the five members `type`, `title`, `status`, `detail`, and `instance` each have defined semantics, but **there is no requirement that every response contain all five**. If `type` is absent, its semantic default is **`about:blank`**. Other members may be omitted.

Even so, an organization can establish an **internal contract rule** that application-generated responses always include `type`, `title`, and `status`, plus `instance` when tracking info is available. When designing, distinguish:

- **RFC rules:** members have standard semantics and may be omitted.
- **Product/API conventions:** which fields the application promises to send to clients per OpenAPI.
- **Runtime guarantees:** gateways, reverse proxies, or intermediaries may generate responses differently from the application; test the actual request path.

## 3. Overview of the Five Key Members

| Member | JSON type | Meaning | Stability and usage |
|---|---|---|---|
| **`type`** | String URI reference | Identifies the **problem type** | Must be stable so clients can branch by error type |
| **`title`** | String | Short, human-readable summary of the **problem type** | Generally invariant across occurrences of the same `type`, except localization |
| **`status`** | Integer Number | HTTP status code the response generator wishes to convey | Must match actual HTTP status; body does not replace the status line |
| **`detail`** | String | Explanation of the **specific error occurrence** | May vary across requests; for display/support, not a machine code |
| **`instance`** | String URI reference | Identifies the **specific occurrence of the problem** | Useful for lookup/investigation; not necessarily the requested resource URI |

Example of a validation response:

```json
{
  "type": "https://api.example.com/problems/invalid-product",
  "title": "Invalid product data",
  "status": 400,
  "detail": "The request has 2 fields that need correction.",
  "instance": "/problems/occurrences/req-239b1",
  "violations": [
    {"field": "name", "message": "must not be blank"},
    {"field": "price", "message": "must be greater than or equal to 0"}
  ]
}
```

Here, `violations` is an **extension member**, not one of the five standard members. Clients should use `type` or a stable extension code to identify the error type, and `violations` to handle each field. Never parse natural-language prose in `detail` to infer machine error codes.

## 4. type: Identifying the Problem Type

### 4.1. What is `type`?

`type` is a **URI reference** identifying the problem type, for example:

```json
{
  "type": "https://api.example.com/problems/sku-already-exists",
  "title": "SKU already exists",
  "status": 409
}
```

Typically, clients can use `type` directly to decide behavior:

```text
type = /problems/sku-already-exists
    -> display duplicate SKU warning,
       keep form data, and suggest choosing another SKU

type = /problems/rate-limit-exceeded
    -> read HTTP Retry-After if present,
       show wait notice and throttle retries

type = /problems/version-conflict
    -> fetch new resource version,
       let user review before sending update
```

The paths above are shorthand for illustration; in real contracts, publish **full and stable `type` URIs**.

The RFC allows `type` to be a URI reference (potentially relative), but **using an absolute URI** avoids depending on how individual clients resolve relative URIs. If an HTTP(S) URL is used and documentation can be served there, seeing a description of the error type helps integrators. Documentation can cover causes, extension fields, remediation, typical statuses, and examples.

**`type` does not have to return documentation when dereferenced**, yet the API should treat the URI as a stable identifier: changing the URI can break clients performing exact string matching.

### 4.2. `type` is not the URI of the failing resource

Compare:

- Resource: `/api/products/42` — identifies the product.
- Problem type: `https://api.example.com/problems/product-not-found` — identifies the “product not found” error type.
- Problem instance: `/problems/occurrences/req-8b7d2` — identifies one occurrence (if the application chooses this pattern).

Do not set `type` to `/api/products/42` just to hold the request URI. The request URI can be provided separately as needed, while avoiding leaking query tokens or sensitive data.

### 4.3. `about:blank` when no custom error type exists

If the error type only needs to convey the **current HTTP status** meaning, `about:blank` can be used:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
```

When `type` is `about:blank`, `title` should briefly describe the corresponding HTTP code's meaning, such as the reason phrase `Not Found`, which may be localized. There is no need to invent a custom Problem Type for every ordinary HTTP error.

If clients **need to distinguish** “product does not exist”, “product not yet published”, and “SKU already exists” to decide behavior, those business errors usually deserve dedicated `type` URIs—while still considering what information the caller is authorized to know.

### 4.4. Rules for designing a set of problem types

- Define **one error type per distinct meaning** that clients may need to handle differently.
- Do not generate random `type` URIs per request or embed specific error instance IDs into `type`.
- Keep URI meanings fixed across versions; when changing semantics in a client-breaking way, consider creating a new type or a compatible versioning strategy.
- Document each `type` with typical HTTP statuses, causes, retryability, recommended client actions, and extension structures.
- If security errors need to hide resource existence, do not put overly granular classifications into `type` that could cause information disclosure.

## 5. title: Short Summary of the Problem Type

`title` is a **human-readable summary** of `type`. It is aimed at users or developers inspecting logs and testing tools.

```json
{
  "type": "https://api.example.com/problems/version-conflict",
  "title": "Resource version has changed",
  "status": 412
}
```

Two different requests hitting the same error type normally keep the same `title`:

```text
Request A:
title  = "Resource version has changed"
detail = "Order 42 now has a newer version."

Request B:
title  = "Resource version has changed"
detail = "Cannot save product 87 because data was updated."
```

**Important rule:** `title` should not change across occurrences of the same `type`, except when localized to the requested language. `detail` is where specific details are explained. Adding usernames, request IDs, or input values into `title` turns it into a per-event description and destroys consistency.

For an API supporting Vietnamese and English, `title` can be translated based on `Accept-Language` when supported; clients **must not branch logic by matching `title` strings**, as language and wording can change.

## 6. status: Advisory HTTP Status Code

`status` is an integer representing the HTTP status code the Problem Details producer wishes to communicate:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Order data cannot be processed",
  "status": 422,
  "detail": "Order quantity exceeds allowed limit."
}
```

`status` in the body is **advisory**. The code in the HTTP response status line is the protocol information used by HTTP clients, proxies, caches, and frameworks when handling the result. Therefore:

- **Keep them consistent within the application.** Returning HTTP 200 with `"status":500` is a flawed design for a failed request.
- If a gateway/proxy alters the response code, `status` in the body may not be updated automatically; this is one reason the field is only advisory.
- Do not use `status` to wrap the HTTP status of another request or a downstream service while the status line describes the current request. Use a clearly defined extension or internal logs to record the cause to avoid confusion.
- `status` may be absent per the RFC, even though many APIs choose to always include it to assist clients/logs. If the application commits to sending it, document that in the OpenAPI contract.

### 6.1. Pick the status code first, write the body second

Problem Details does not replace choosing standard HTTP statuses. For example:

| Scenario | Usually appropriate HTTP status | Problem Details description |
|---|---|---|
| Syntactically invalid JSON or unreadable request | `400 Bad Request` | `type` for malformed request, concise `detail` |
| Missing or invalid authentication credentials | `401 Unauthorized` | Include `WWW-Authenticate` per protocol requirement |
| Authenticated caller with insufficient permissions | `403 Forbidden` | Do not disclose information about unauthorized resources |
| Single resource does not exist / hidden per policy | `404 Not Found` | Avoid overly detailed distinction if existence must be hidden |
| Request conflicts with business state | `409 Conflict` | For instance, SKU already exists |
| `If-Match` does not match | `412 Precondition Failed` | Resource was modified by someone else |
| Unsupported input media type | `415 Unsupported Media Type` | Safely indicate supported formats |
| Syntactically valid content that cannot be processed | `422 Unprocessable Content` | Validation/semantic failure per chosen contract |
| Missing precondition required by API | `428 Precondition Required` | Guide client to use `If-Match` |
| Request limit exceeded | `429 Too Many Requests` | Consider `Retry-After`; do not assume immediate retry |
| Unexpected server error | `500 Internal Server Error` | Return generic description; keep technical details in controlled logs |
| Service temporarily unavailable | `503 Service Unavailable` | May include `Retry-After` when an appropriate wait time/interval is known |

**`400` and `422`:** many APIs use `400` for all input errors; some distinguish `400` for syntax/data types and `422` for constraints on understood but unprocessable content. Choose a consistent policy, publish it in OpenAPI, and test it; `422` is not mandatory for every Bean Validation failure.

**`409` and `412`:** business conflicts are not necessarily HTTP preconditions. If `If-Match` fails, `412` accurately reflects the precondition result; do not replace it with `409` just to group all “conflicts”.

## 7. detail: Information for a Specific Error Occurrence

`detail` is a **human-readable** description tied to the specific occurrence:

```json
{
  "type": "https://api.example.com/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "Product 42 can currently be ordered up to a maximum of 3 units."
}
```

Another occurrence of the same `type` might say “maximum of 1 unit”. **Do not write clients that parse quantities out of `detail` sentences**. If the frontend needs numbers to drive behavior, add structured extensions:

```json
{
  "type": "https://api.example.com/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "Requested quantity exceeds available stock.",
  "availableQuantity": 3,
  "requestedQuantity": 5
}
```

These extensions should only be returned when **the caller is authorized to know stock levels** and the data is reliable. In some systems, exact inventory is commercially sensitive information; in that case, provide only a generic message.

### 7.1. What should detail contain?

- A short sentence explaining the cause so the client or user can act.
- Next-step advice when safe: “Reload the resource and review changes before saving.”
- Appropriate level of context: which field is invalid, why the request was rejected, or whether the state is retryable.
- Content suited to the display language, localizable without affecting client logic.

### 7.2. What should detail NOT contain?

- Stack traces, internal class names, SQL statements, server file paths, private network hosts/IPs.
- Access tokens, API keys, session IDs, passwords, payment data, or sensitive identifiers.
- Full request bodies when they may contain PII.
- Details letting unauthorized callers infer other tenants' resources.
- Overly long paragraphs or strings concatenated directly from `exception.getMessage()` when the exception may contain internal details.

**Distinguish client responses from internal logs:** users receive a concise `detail` plus a reference code; logs/traces hold stack traces and diagnostic details protected by access control. Never use Problem Details as a channel to dump debug data.

## 8. instance: Identifying a Specific Problem Occurrence

`instance` is a **URI reference** identifying **a specific occurrence of the problem**, for example:

```json
{
  "type": "https://api.example.com/problems/payment-timeout",
  "title": "Payment unconfirmed",
  "status": 503,
  "detail": "Unable to confirm payment processing result.",
  "instance": "/problems/occurrences/req-8b7d2"
}
```

`instance` can be a relative or absolute URI. The RFC does not require this URI to have an accessible endpoint. If the system provides an endpoint to inspect incidents, access to that endpoint must be strictly controlled.

**`type` and `instance` differ:**

```text
type:
  https://api.example.com/problems/payment-timeout
  -> "What kind of error is this?" (stable across many requests)

instance:
  /problems/occurrences/req-8b7d2
  -> "Which specific error occurrence is this?"
```

### 8.1. Must instance be the request URL?

Not required. Some APIs set `instance` to the request URI like `/api/orders/42`; this tells which resource errored, though it may **not distinguish** two occurrences on the same endpoint. For support and incident cross-referencing, a dedicated occurrence URI or a `traceId`/`requestId` extension is more useful.

When using the request URI, consider stripping/sanitizing query parameters containing tokens, emails, or sensitive values. Never build `instance` by concatenating an unchecked raw input URL.

### 8.2. Combining instance with tracing

A contract can include both `instance` and a `traceId` extension:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8b7d2

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "System error",
  "status": 500,
  "detail": "The request could not be completed. Please try again later.",
  "instance": "/problems/occurrences/req-8b7d2",
  "requestId": "req-8b7d2"
}
```

On the server side, `requestId` or trace context is attached to logs/spans alongside timestamp and endpoint. When users report an error, support locates the request without asking them to send secrets or sensitive data.

The `requestId` in the example is fictional. In a real system, obtain the ID from the gateway/tracing layer under an appropriate trust policy, or generate a secure random ID when missing; ensure the **same ID** is used across body, headers, and logs.

## 9. The Five Members Side by Side

Suppose three different requests encounter the same “SKU already exists” error.

| Request | type | title | status | detail | instance |
|---|---|---|---|---|---|
| A | `.../sku-already-exists` | “SKU already exists” | 409 | “SKU KB-001 cannot be used.” | `/problems/occurrences/req-a` |
| B | `.../sku-already-exists` | “SKU already exists” | 409 | “SKU KB-002 cannot be used.” | `/problems/occurrences/req-b` |
| C | `.../sku-already-exists` | “SKU already exists” | 409 | “SKU KB-003 cannot be used.” | `/problems/occurrences/req-c` |

In the table, `.../sku-already-exists` abbreviates the **same published absolute URI**; it is not an ellipsis URI returned on the wire.

Visually:

```mermaid
flowchart TB
    T["Problem type:<br/>sku-already-exists"]
    T --> I1["Occurrence A<br/>instance=req-a"]
    T --> I2["Occurrence B<br/>instance=req-b"]
    T --> I3["Occurrence C<br/>instance=req-c"]
    I1 --> D1["detail A"]
    I2 --> D2["detail B"]
    I3 --> D3["detail C"]
```

**Grouping by `type`** helps analyze business error rates on dashboards. **Distinguishing by `instance`** helps investigate a specific request. `title` and `detail` are display text; `status` reflects HTTP semantics.

## 10. Extension Members: From Prose to Structured Data

RFC 9457 allows adding members beyond the five standard members. They must be **defined in the Problem Type documentation** so clients know how to use them.

### 10.1. Multi-field validation errors

Example request missing name and having negative price:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Submitted data is invalid",
  "status": 400,
  "detail": "There are 2 fields that need correction.",
  "instance": "/problems/occurrences/req-42ac",
  "violations": [
    {"field": "name", "message": "must not be blank"},
    {"field": "price", "message": "must be greater than or equal to 0"}
  ]
}
```

`violations` is an API-defined extension, **not a required standard field** of RFC 9457. Other APIs may use `errors` or another structure; stick to one naming convention across the system.

If the frontend needs stable per-field error codes, add `code` to each extension item:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Submitted data is invalid",
  "status": 400,
  "violations": [
    {"field": "name", "code": "REQUIRED", "message": "must not be blank"},
    {"field": "price", "code": "MIN_VALUE", "message": "must be greater than or equal to 0"}
  ]
}
```

Do not cram all field errors into a `detail` string and force clients to split sentences. Adding a structured extension lets clients pinpoint inputs, show localized messages, and react reliably.

### 10.2. What should extensions avoid?

- Do not redefine a member named `type`, `title`, `status`, `detail`, or `instance` with a different meaning.
- Do not serialize raw exception objects into JSON.
- Do not create excessive extensions before any client needs them.
- Do not assume clients must understand every new extension to handle errors; clients should ignore unknown extensions.
- Do not use extensions as a channel to leak internal fields, such as table names, someone else's primary keys, or stack traces.
- Do not encode machine data inside `title`/`detail` when it can be expressed clearly via extensions.

### 10.3. One combined error or multiple Problem Details?

A normal HTTP response contains **one Problem Details object** describing the request-level problem. For validation, a single `type` like `validation-error` and a `violations[]` extension is usually clearer than returning an uncontracted array of Problem Details.

If a batch operation has per-item successes/failures, design a **dedicated batch contract** (for example a per-item result collection with individual statuses), defining atomicity and retry rules. Do not arbitrarily switch to `207 Multi-Status` simply because there are multiple validation errors; `207` has its own context and semantics and does not replace a full batch response design.

## 11. Error-Handling Chain in a REST Application

An error can originate at different layers:

```mermaid
flowchart LR
    Client["Client"] --> Gateway["Gateway / Security"]
    Gateway --> Controller["Controller<br/>parse & validation"]
    Controller --> Service["Service<br/>business rules"]
    Service --> DB["Repository / DB"]
    Gateway -.-> SecurityErr["401/403/429"]
    Controller -.-> ValidationErr["400/415/422"]
    Service -.-> BusinessErr["404/409/412"]
    DB -.-> InternalErr["500/503 depending on cause"]
    SecurityErr --> Handler["Error mapping / Problem Details"]
    ValidationErr --> Handler
    BusinessErr --> Handler
    InternalErr --> Handler
    Handler --> Client
```

This is a **logical diagram**; it does not mean a Spring `@RestControllerAdvice` will catch every error originating in a reverse proxy or the Security filter chain. Those layers can emit responses before a request enters the controller. To achieve a unified end-to-end error contract, configure or integrate appropriate handlers at each layer.

### 11.1. Classify errors before mapping

| Error source | Example | Reasonable representation |
|---|---|---|
| Parse/contract | Malformed JSON, wrong field type, wrong media type | `400`/`415`, stable input error type |
| Validation | Blank name, invalid price | `400` or `422` per contract, with `violations` |
| AuthN/AuthZ | Invalid token, missing permission | `401`/`403`, avoid leaking info |
| Resource state | Duplicate SKU, insufficient stock | `409` and business `type` |
| HTTP precondition | Client's ETag is stale | `412`, with guidance to fetch new version |
| Rate limiting | Quota exceeded | `429`, `Retry-After` if available |
| Downstream unavailable | External provider temporarily failing | `503` when appropriate; bounded retry |
| Unexpected error | Null pointer, bug, unknown failure | `500` with generic description; internal technical log |

Do not return the same overly generic `type` for all errors if clients need different handling. Nor should you invent a problem type for every internal exception class: implementation classes change frequently, whereas the HTTP contract must remain stable.

### 11.2. Consistency rules

- Choose status based on the **HTTP semantics of the current request**.
- Choose `type` based on the kind of problem the client can recognize and handle.
- Keep `title` short and stable per type.
- Include only safe, specific information in `detail`.
- Use `instance` or a correlation ID for tracing.
- Keep required standard headers accurate (`WWW-Authenticate`, `Retry-After`, `Allow`, etc. when applicable).
- For errors carrying personal data, apply an appropriate cache policy—typically `Cache-Control: no-store`—and limit returned data.
- Logging and tracing must record enough internal context while enforcing access control and retention.

## 12. Implementing with Spring Boot / Spring MVC

Spring Framework 6 provides the **`ProblemDetail`** class and HTTP error-handling support; Spring Boot 3 builds on this foundation. The examples below use `@RestControllerAdvice` to convert a business error into an `application/problem+json` response.

### 12.1. Handler for business conflict errors

Suppose the service throws `DuplicateSkuException` when creating a product with a duplicate SKU (an application-defined exception).

```java
import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiProblemHandler {

    private static final MediaType PROBLEM_JSON =
            MediaType.parseMediaType("application/problem+json");

    @ExceptionHandler(DuplicateSkuException.class)
    public ResponseEntity<ProblemDetail> handleDuplicateSku(
            DuplicateSkuException ex,
            HttpServletRequest request) {

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);

        problem.setType(URI.create(
                "https://api.example.com/problems/sku-already-exists"));
        problem.setTitle("SKU already exists");
        problem.setDetail(
                "Cannot create product because the SKU is already in use.");

        // Minimal example; a real application should obtain the ID
        // from an established request tracing/correlation ID.
        String occurrenceId = UUID.randomUUID().toString();
        problem.setInstance(URI.create(
                "/problems/occurrences/" + occurrenceId));
        problem.setProperty("code", "SKU_ALREADY_EXISTS");
        problem.setProperty("requestId", occurrenceId);

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(PROBLEM_JSON)
                .cacheControl(
                        org.springframework.http.CacheControl.noStore())
                .body(problem);
    }
}
```

**Explanation:**

- `ProblemDetail.forStatus(HttpStatus.CONFLICT)` sets the corresponding HTTP status inside the object; `ResponseEntity.status(...)` ensures the status line is `409`.
- `setType` uses a stable dedicated URI; `setTitle` and `setDetail` use safe text.
- `setInstance` records an occurrence URI. In production, generate/extract a correlation ID upfront in a filter/gateway so the same ID appears in logs, responses, and distributed traces. Generating a random ID here only illustrates syntax.
- `setProperty` adds extensions; with Jackson serialization under proper Spring MVC configuration, extension properties on `ProblemDetail` are serialized at the top level of the JSON.
- `Cache-Control: no-store` prevents caching error responses that may contain sensitive business info; cache usage must follow actual policy.
- `DuplicateSkuException` is a custom type not defined in the snippet; the project needs the corresponding service and exception.
- Never output `ex.getMessage()` directly to `detail` unless you are certain it was designed to be safe for public exposure.

### 12.2. Validation: keeping a structured list of field errors

For `@Valid @RequestBody` in Spring MVC, data failing Bean Validation typically throws `MethodArgumentNotValidException`. It can be mapped to a Problem Type and a `violations` extension.

```java
import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ValidationProblemHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> onInvalidBody(
            MethodArgumentNotValidException ex,
            HttpServletRequest request) {

        List<Map<String, String>> violations =
                ex.getBindingResult()
                  .getFieldErrors()
                  .stream()
                  .map(error -> Map.of(
                          "field", error.getField(),
                          "message", String.valueOf(
                                  error.getDefaultMessage())))
                  .toList();

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setType(URI.create(
                "https://api.example.com/problems/validation-error"));
        problem.setTitle("Submitted data is invalid");
        problem.setDetail("There are " + violations.size()
                + " fields that need correction.");

        String occurrenceId = UUID.randomUUID().toString();
        problem.setInstance(URI.create(
                "/problems/occurrences/" + occurrenceId));
        problem.setProperty("violations", violations);

        return ResponseEntity.badRequest()
                .contentType(MediaType.parseMediaType(
                        "application/problem+json"))
                .body(problem);
    }
}
```

**Limitations to understand:** the example above illustrates structure; a real application typically consolidates handlers into a single class or extends `ResponseEntityExceptionHandler` to avoid conflicting with built-in framework error handling. Path/query validation, malformed JSON, and errors blocked in security filters need separate handlers. `error.getDefaultMessage()` messages may come from an application-managed message bundle; they must not contain sensitive values or raw exception descriptions. Whitelist/normalize messages if a validation framework or custom validator returns details unsuitable for public disclosure.

### 12.3. Security considerations when using @ControllerAdvice

- **`@RestControllerAdvice` handles errors within the matching MVC flow**; it does not automatically standardize responses produced by gateways, WAFs, or the Spring Security filter chain.
- Authentication/authorization failures require configuring Spring Security hooks (such as `AuthenticationEntryPoint` and `AccessDeniedHandler`) to return the right status/headers if the application wants shared Problem Details.
- Keep `requestId`/`traceId` consistent across handlers, logs, and tracing; never trust a client-supplied ID header without validating/accepting it per system rules.
- For `500`, avoid leaking library names, SQL statements, and stack traces; support investigation via IDs and internal logs.
- Never build an instance URI containing bearer tokens or sensitive request query parameters.
- Handlers should enforce a uniform error policy while preserving the correct HTTP status per exception category.

### 12.4. Using ProblemDetail at the controller level

In simple cases, a controller can return `ResponseEntity<ProblemDetail>` directly; however, business errors should usually be translated centrally in an error handler to avoid duplicating `type/title/status` logic across dozens of endpoints.

For endpoints spanning multiple versions or services, maintain shared `type` documentation and a contract test suite. If service A calls service B, A must determine the **error status of the request to A** based on A's endpoint semantics, rather than blindly copying B's status/problem for every case.

## 13. OpenAPI: Publishing the Problem Details Contract

An API using Problem Details should declare the **`application/problem+json` media type**, the schema of standard members, and extensions for each error type.

OpenAPI 3.0.3 example:

```yaml
openapi: 3.0.3
info:
  title: Product API
  version: 1.0.0
paths:
  /api/products:
    post:
      summary: Create product
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, name, price]
              properties:
                sku:
                  type: string
                name:
                  type: string
                price:
                  type: number
                  minimum: 0
      responses:
        '201':
          description: Product created
        '400':
          description: Invalid request
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ValidationProblem'
        '409':
          description: SKU already exists
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
              example:
                type: https://api.example.com/problems/sku-already-exists
                title: SKU already exists
                status: 409
                detail: Cannot create product because the SKU is already in use.
                instance: /problems/occurrences/req-8b7d2
                code: SKU_ALREADY_EXISTS
components:
  schemas:
    Problem:
      type: object
      description: >
        HTTP Problem Details (RFC 9457).
        The five standard fields may be omitted per the RFC;
        a specific API may commit to its own field set.
      properties:
        type:
          type: string
          description: URI reference identifying the problem type
        title:
          type: string
        status:
          type: integer
          format: int32
        detail:
          type: string
        instance:
          type: string
          description: URI reference identifying the occurrence
      additionalProperties: true
    ValidationProblem:
      allOf:
        - $ref: '#/components/schemas/Problem'
        - type: object
          properties:
            violations:
              type: array
              items:
                type: object
                required: [field, message]
                properties:
                  field:
                    type: string
                  message:
                    type: string
```

**Important points on the schema:**

- RFC 9457 **does not require** all five fields to always be present. If a system proactively commits to all of them, it can declare `required` in its own API schema, but that is an **API policy**, not a mandatory RFC rule.
- `type` and `instance` are URI references: they can be relative or absolute URIs; pick an appropriate schema validator rather than imposing unenforced constraints.
- `additionalProperties: true` allows contract extensions. If restricting to specific extensions, ensure this does not conflict with the Problem Details types the API publishes.
- `ValidationProblem` describes `violations` for the validation type; other types may add `code`, `retryable`, or other metadata per contract.
- Add `401`, `403`, `404`, `412`, `429`, and `5xx` to each operation when appropriate. Protocol headers like `WWW-Authenticate` and `Retry-After` must be declared separately on the response.

### 13.1. Should an API use the exact same schema for every error?

You can reuse the `Problem` schema as a common base, but **do not collapse every error type** into a meaningless “generic error”. When an endpoint has `409` due to a duplicate SKU and `409` due to a transaction state conflict, clients may need two different `type` values and extensions. OpenAPI can describe this via examples, `oneOf`, or dedicated Problem Type docs.

## 14. Testing Problem Details with MockMvc

Testing errors requires checking the **status line, Content-Type, body, and important headers simultaneously**. Checking only `jsonPath("$.status")` is not enough: the app could return HTTP 200 while the body says 409.

The following test snippet **assumes** a Spring app with a product creation endpoint, SKU `KB-001` already existing, and the handler from section 12. It is not output from an executed test run in this lesson.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ProductProblemDetailsTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void duplicateSkuUsesProblemDetails() throws Exception {
        mockMvc.perform(post("/api/products")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"KB-001","name":"Keyboard","price":1500000}
                    """))
            .andExpect(status().isConflict())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.parseMediaType("application/problem+json")))
            .andExpect(jsonPath("$.type").value(
                    "https://api.example.com/problems/sku-already-exists"))
            .andExpect(jsonPath("$.title").value("SKU already exists"))
            .andExpect(jsonPath("$.status").value(409))
            .andExpect(jsonPath("$.detail").isString())
            .andExpect(jsonPath("$.instance").isString())
            .andExpect(jsonPath("$.code").value("SKU_ALREADY_EXISTS"));
    }

    @Test
    void invalidProductHasFieldViolations() throws Exception {
        mockMvc.perform(post("/api/products")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"KB-002","name":"","price":-1}
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.parseMediaType("application/problem+json")))
            .andExpect(jsonPath("$.type").value(
                    "https://api.example.com/problems/validation-error"))
            .andExpect(jsonPath("$.violations").isArray());
    }
}
```

Running real tests requires DTO validation (e.g., `@NotBlank`, `@DecimalMin("0.0")`), service, persistence fixtures, security setup, and matching error handlers. Tests must isolate input data or roll back between cases to avoid order dependencies.

### 14.1. Essential test matrix

| Test ID | Scenario | Expectation |
|---|---|---|
| PD-01 | SKU already exists | HTTP 409, `application/problem+json`, stable `type`, `status` 409 |
| PD-02 | Validation failure | HTTP 400/422 per contract, `violations[]` with field and safe message |
| PD-03 | Malformed JSON | HTTP 400 with appropriate type; no stack trace |
| PD-04 | Missing token | HTTP 401, `WWW-Authenticate` header when applicable |
| PD-05 | Authenticated but unauthorized | HTTP 403, no resource data leaked |
| PD-06 | Resource does not exist | HTTP 404, not mistakenly returning conflict |
| PD-07 | Stale `If-Match` | HTTP 412, Problem Type for precondition |
| PD-08 | Rate limit | HTTP 429, `Retry-After` header when provided |
| PD-09 | Unexpected server error | HTTP 500, generic `detail` and correlation ID; no stack trace |
| PD-10 | Same Problem Type across requests | `type`, `title` stable; `instance` differs if occurrence IDs are used |
| PD-11 | Gateway blocks request before MVC | Format and status match end-to-end contract, or documented exception |
| PD-12 | Client `Accept` rejects problem+json | Content negotiation per policy; do not return wrong media type body |
| PD-13 | Error response with private data | Appropriate `Cache-Control`, no shared caching outside policy |
| PD-14 | Same `type`, different language | Client identifies type by `type`, independent of title/detail strings |

### 14.2. Manual verification with curl

```bash
curl -i \
  -X POST "https://api.example.com/api/products" \
  -H "Content-Type: application/json" \
  -H "Accept: application/problem+json" \
  --data '{"sku":"KB-001","name":"Keyboard","price":1500000}'
```

When reading the response, check:

1. Is the HTTP status line `409`?
2. Is `Content-Type` `application/problem+json`?
3. Does `type` match the published error type, remaining stable across calls?
4. Is `title` a short, consistent summary; does `detail` give safe remediation guidance?
5. Can `instance`/`requestId` be traced in logs without exposing sensitive information?
6. For `429`, `401`, or `405`, are the corresponding protocol headers preserved?

Do not inspect only the code inside the body to infer the request outcome.

## 15. Designing Compatibility and Versioning of Error Contracts

Clients often require stable behavior for years while backends swap databases, frameworks, and exception names. Therefore:

- **Prefer branching on `type`**, or a machine extension like `code` if clearly defined system-wide; never branch on `title` or `detail`.
- Preserve the semantics of a `type` once published. If meaning changes enough that clients must behave differently, migrate or introduce a new Problem Type.
- Add extensions in a **backward-compatible** way; clients should ignore unknown fields.
- Never arbitrarily change the HTTP status when the error's meaning has not changed; clients, middleware, and observability rely on statuses.
- If removing or renaming an extension clients rely on, announce a versioning strategy or compatibility window.
- Problem Type docs should state extensions and types, retry policies, typical statuses, and support info; record ADRs when decisions impact multiple services.
- Edge services must not necessarily pass downstream Problem Details verbatim to the Internet. Apply security and contract translation at the public API boundary.

For example, a payment error from a provider might have an overly long `detail` or expose internal IDs. The external REST API should return only a Problem Type **owned by the API**, such as `payment-temporarily-unavailable`, with a safe message, proper status, correlation ID, and an accurate payment status.

## 16. Common Anti-Patterns

### 16.1. Returning HTTP 200 for all errors

**Wrong:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":409,"message":"SKU duplicate"}
```

HTTP clients and proxies see 200 as success, breaking retries, monitoring, and error handling. If a request is rejected due to conflict, return **HTTP 409** and appropriate Problem Details.

### 16.2. Turning title into a per-event message

**Wrong:** `title: "SKU KB-001 was already created by user A at 10:35"`.

`title` should be stable per `type`; per-event info belongs in `detail` or extensions, and only when the caller is authorized to know it. Do not expose people's names or sensitive timestamps unnecessarily.

### 16.3. Using status in JSON instead of the status line

The HTTP status line must remain accurate; body `status` is supplemental. Proxies, SDKs, API gateways, and caches do not inspect a JSON field to determine protocol semantics.

### 16.4. Using exception message as detail

`exception.getMessage()` can contain SQL statements, table names, internal hosts, or user data. Map deliberately to public messages; keep debug data in protected logs.

### 16.5. Generating dynamic type URIs per error

`type: "https://api.example.com/problems/duplicate/req-123"` makes it hard for clients to recognize a stable error type. Put occurrence info in `instance`; keep `type` shared for identical semantics.

### 16.6. Confusing instance with request path

Setting `instance: "/api/products"` for every error may be valid when intending the request URI, but does not distinguish individual error occurrences. For investigation, use a unique occurrence URI or a trace ID extension.

### 16.7. Overusing one generic-error type for everything

A client may need to fix a form, sign in, wait out a rate limit, refresh an ETag, or retry a transient failure. If everything is `generic-error`, the client has no contract to tell them apart.

### 16.8. Enforcing all five fields as an RFC requirement

RFC 9457 **does not require** all five fields to appear in every response. An organization can specify a minimum set in its API, but docs must distinguish the **standard** from **product conventions**.

### 16.9. Leaking private info via 404/403 errors

If an API returns a different `type` when a resource exists versus when the caller lacks permission, attackers can infer data. Design responses around the threat model, especially in multi-tenant systems.

### 16.10. Forgetting HTTP headers accompanying the status

Problem Details does not replace `WWW-Authenticate` on 401, `Retry-After` when appropriate, or `Allow` on 405. Clients should receive the **complete protocol**, not just pretty JSON.

## 17. Practice Exercises

### Exercise A — Choosing meaning for each member

A `PUT /api/orders/42` request uses `If-Match: "order-42-v3"` while the server currently stores revision 4.

Design a Problem Details response with:

- An appropriate HTTP status.
- A `type` distinguishing a version conflict from a general business error.
- A stable `title` for the type.
- A `detail` guiding the client to reload the current version without leaking unauthorized data.
- An `instance` or correlation ID usable when contacting support.

Explain why not to return 200 or 409 just because developers like grouping all conflicts together.

### Exercise B — Designing validation errors

A product creation request is missing `name` and sends `price=-10`. Write an `application/problem+json` response with a Problem Type for validation and a `violations` extension describing each field.

Compare two approaches:

1. Putting all errors into a single `detail` string.
2. Sending a structured `violations[]` array.

Which approach lets the frontend attach messages to the right inputs across multiple languages? Why should secret input values not be echoed in responses?

### Exercise C — Standardizing errors across API Gateway → Service

The gateway returns 401 for an invalid token, the Service returns 409 for a duplicate SKU, and a payment provider returns 503 with an internal message. Identify:

1. Which layer is responsible for producing Problem Details for each error.
2. Which required/important HTTP headers must be preserved.
3. Which parts of the payment provider's error must not be forwarded verbatim to the Internet.
4. How to use `instance` and trace IDs to correlate gateway, service, and downstream.

### Exercise D — Writing Spring handlers and tests

Design a `@RestControllerAdvice` supporting:

- `DuplicateSkuException` → HTTP 409 + dedicated Problem Type.
- Bean Validation errors → HTTP 400 + `violations[]`.
- Unexpected errors → HTTP 500 + generic message and correlation ID.
- Responses with Content-Type `application/problem+json`.
- Consistent HTTP status code and `status` field.
- No exposure of stack traces, passwords, tokens, or SQL queries.

Write MockMvc tests for 409/400/500 verifying body, headers, and absence of sensitive data. Explain how to handle errors created by Spring Security filters or the gateway.

### Exercise E — Spotting design flaws

What is wrong with the following response?

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "type": "/api/orders/42",
  "title": "Order 42 failed for user@example.com",
  "status": 500,
  "detail": "SQLException on db-private.internal:5432",
  "instance": "Bearer eyJ..."
}
```

Identify at least **six issues** covering HTTP status, error type identification, title stability, internal info in detail, sensitive data in instance, and media type; then rewrite a safe response.

## 18. Checklist When Reviewing API Errors

- [ ] Code in the HTTP status line accurately reflects the request error.
- [ ] `Content-Type: application/problem+json` when using JSON Problem Details.
- [ ] `type` is stable and meaningful; `about:blank` is used appropriately for generic HTTP errors.
- [ ] `title` summarizes the problem type and does not vary per request except for localization.
- [ ] `status` (if present) aligns with the actual HTTP status.
- [ ] `detail` is concise, safe, and helpful to readers; clients do not parse it to decide logic.
- [ ] `instance` (if present) identifies an occurrence or has a documented meaning, without leaking tokens/PII.
- [ ] Every extension like `code`, `violations`, or `requestId` has a clear schema and semantics.
- [ ] 401/403/404 do not leak unauthorized info; important HTTP headers are preserved.
- [ ] 429/503 specify sensible retry policies, using `Retry-After` when appropriate.
- [ ] 500 errors do not expose stack traces, SQL queries, hostnames, or secrets.
- [ ] Error response cache policy matches sensitivity; correlation IDs exist for tracing.
- [ ] OpenAPI documents status codes, media types, and Problem Types needed for the endpoint.
- [ ] Contract tests check status lines, headers, bodies, and semantics for each error category.
- [ ] Gateway, Spring Security, and MVC share a unified policy or documented exceptions.
- [ ] Translating `title`/`detail` does not break client logic, because machines rely on `type` and stable extensions.

## 19. Key Takeaways

The five members of HTTP Problem Details answer five distinct questions:

- **`type`:** what **kind of problem** is this?
- **`title`:** what is the short name/summary of the problem type?
- **`status`:** which HTTP status code describes the error (supplemental info in the body)?
- **`detail`:** what does this specific error occurrence need to explain to human readers?
- **`instance`:** what is the identifier/URI of **this occurrence** of the problem?

A REST API with a sound error contract must preserve accurate **HTTP statuses and headers**, define **stable Problem Types**, send helpful info **without leaking sensitive data**, support **operational tracing**, and back it up with **OpenAPI and contract tests**. That is the foundation for clients, backends, and operations teams to handle errors consistently as the system scales.
