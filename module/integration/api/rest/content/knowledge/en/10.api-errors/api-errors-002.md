# Problem Details per RFC 9457

## 1. Context: Why Does a REST API Need a Shared Error Contract?

Suppose a mobile app calls a REST API to create an order. On success, the API returns **201 Created** and the newly created resource. On failure, many development teams invent different error structures:

~~~json
{"error": "Bad request"}
~~~

~~~json
{"success": false, "message": "Order invalid", "errorCode": 1001}
~~~

~~~json
{"timestamp": "...", "path": "/orders", "exception": "..."}
~~~

Clients have to write multiple handling branches, do not know which fields are stable, and sometimes cannot tell whether an error came from the application or a gateway. If everything returns **200 OK** with a success flag in JSON, HTTP libraries, proxies, and monitoring systems have an even harder time handling it properly.

**Problem Details for HTTP APIs**, standardized by **RFC 9457**, provides a common format to express *a problem that occurred while processing an HTTP request*. The core idea is preserving semantically accurate **HTTP status codes** while adding a structured object so clients, developers, and operations systems understand the problem type.

This lesson belongs to the **API Errors** chapter of the **INTEGRATION_API_REST** module. Along the journey of learning API design—from resources, URIs, HTTP methods and status codes to OpenAPI contracts, authentication, authorization, idempotency, pagination, caching, and testing with Java/Spring—Problem Details is the error contract piece that keeps communication consistent across layers.

After this lesson, you can:

- Explain what problem RFC 9457 solves and distinguish it from HTTP status codes.
- Correctly understand the five standard members: **type**, **title**, **status**, **detail**, **instance**.
- Define stable error types and deliberate extension fields.
- Choose appropriate responses for validation, authentication, authorization, conflict, rate-limit, and internal errors.
- Implement Problem Details in Spring and describe them in OpenAPI.
- Test everything from status, headers, and media type to payload, security, and client behavior.

## 2. Shape of a Problem Details Response

Example of an API rejecting the cancellation of an already-shipped order:

~~~http
POST /orders/ord-123/cancel HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>

HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7fa9

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order has already been handed over and cannot be cancelled.",
  "instance": "/problems/occurrences/req-7fa9",
  "code": "ORDER_ALREADY_SHIPPED",
  "requestId": "req-7fa9"
}
~~~

Each component has a distinct responsibility:

| Component | Role |
| --- | --- |
| **409 Conflict** in the HTTP response | Protocol-level outcome: the operation conflicts with the current state. |
| **Content-Type: application/problem+json** | Indicates the body is a JSON-encoded Problem Details object. |
| **type** | Stable identity of the problem type, helping the client decide how to handle it. |
| **title** | Short summary of the problem type, intended for human readers. |
| **status** | Informative copy of the HTTP status code, convenient when the body is stored separately. |
| **detail** | Explanation for the specific occurrence, not a programmatic key. |
| **instance** | Identifier for a specific occurrence of the problem, if provided by the system. |
| **code**, **requestId** | Custom extension fields defined by the API, not part of the five standard members. |

The example uses illustrative URIs and IDs. **Not all of the fields above are required by RFC 9457**. An organization can establish an internal contract requiring additional fields, but it must clearly distinguish its own rules from the standard's requirements.

Problem Details **does not replace** HTTP status codes, authentication headers, conditional update headers, retry guidance, or business data. It describes the error in a structured way so the client can explain *why* the request did not complete as expected.

## 3. What Does RFC 9457 Define?

RFC 9457, *Problem Details for HTTP APIs*, supersedes and replaces RFC 7807. The standard specifies:

1. A **problem detail object** model with standard members and extensibility.
2. Media types **application/problem+json** and **application/problem+xml** for two representations.
3. How to identify a **problem type**, record a **problem instance**, and relate to the HTTP status.
4. Considerations for security, extensibility, and avoiding unnecessary disclosure of implementation details.

The RFC does not prescribe a complete catalog of business errors for an enterprise. **ORDER_ALREADY_SHIPPED**, **OUT_OF_STOCK**, or **ACCOUNT_SUSPENDED** are problem types designed by the API itself. The RFC provides a shared frame to express them.

Principles to uphold:

- The final response must carry a **semantically accurate HTTP status**. The status in the body only adds context.
- A **problem type** should describe an error stably enough for clients to handle long-term.
- Express errors using safe, helpful data—do not return stack traces or internal secrets.
- Clients must tolerate absent standard or extension fields; never assume every server error returns a body with the same structure.

### 3.1. JSON and XML

JSON representation is the common choice in REST APIs:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/order-not-found",
 "title":"Order not found","status":404}
~~~

The RFC also defines **application/problem+xml** when an API uses XML. The two media types are representations of the same concept, which does not mean both must be supported. A JSON API may declare support solely for **application/problem+json** for errors.

When a client sends **Accept**, the server must handle content negotiation appropriately for supported representations. For most JSON APIs, using one consistent error media type makes SDK implementation easier.

## 4. The Five Standard Members and Their Exact Semantics

### 4.1. type: the problem type

**type** is a **URI reference** identifying the problem type. Whenever possible, use a stable, documented URI:

~~~json
{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404
}
~~~

Clients use **type** as one of the keys for branching logic:

~~~text
type = .../order-not-found       -> notify that the order does not exist
type = .../order-state-conflict  -> prompt to refresh order status
type = .../quota-exceeded       -> slow down or guide quota upgrade
~~~

A type URI is **not required** to resolve successfully over HTTP. However, if a reachable HTTPS URI is used, that page can explain the meaning, related HTTP codes, remediation steps, and extension fields. An undocumented URI still acts as a problem type identifier if used stably.

If **type** is omitted, the standard default value is **about:blank**. This is a generic problem type relying solely on the semantics of the HTTP status code; if the application needs to distinguish business errors, it must use dedicated problem types.

~~~json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
~~~

In the **about:blank** case, **title** should reflect the reason phrase matching the HTTP status (which may be localized). Do not mint a new type for every request: events of the same kind must share the **same type**, whereas **instance** varies per occurrence.

### 4.2. title: short summary of the problem type

**title** is a short, human-readable string that normally **does not change across occurrences of the same type**, except for localization.

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409
}
~~~

Do not use title as a programmatic code or cram per-request details into title such as “Order ord-123 was shipped at 16:20”. Per-occurrence details belong in **detail**. If title is translated into Vietnamese per **Accept-Language**, **type** can still stay the same.

### 4.3. status: informative copy of the HTTP status

**status** is an integer indicating the HTTP status code generated by the origin server for this occurrence. It is an **advisory** member: useful information when detaching the body from the original HTTP response, yet **HTTP clients must rely on the actual status on the response** for protocol-level decisions.

Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/order-state-conflict",
 "title":"Order state conflict","status":409}
~~~

If due to a middleware bug or proxy translation the HTTP status is **500** while the body still says **409**, the response is **inconsistent**. Clients should not switch to treating the request as 409 purely from the body; log the discrepancy for diagnosis and fix the mapping. Normal contracts must keep both values aligned.

### 4.4. detail: explanation of the occurrence

**detail** describes the specific problem occurring, for example:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order has already been shipped and cannot be cancelled; please check the latest status."
}
~~~

The content of detail may be localized, reworded, or omitted when there is a risk of data exposure. Clients **must not parse detail prose** to determine an error code; they should use **type** or a published **code** extension field.

### 4.5. instance: identifier of a specific occurrence

**instance** is a URI reference identifying a specific occurrence of the problem. It is **not necessarily** the URI of the resource the user just called and does **not have to** resolve to a document endpoint.

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "instance": "/problems/occurrences/req-7fa9"
}
~~~

If instance is dereferenceable, that endpoint must also enforce authorization because error records can contain sensitive information. Many APIs simply use a **requestId/traceId** extension and keep lookup links internal, without building a public endpoint per instance. Avoid putting tokens, emails, account numbers, or personal data in URIs because URIs commonly appear in logs and monitoring systems.

### 4.6. Summary table

| Field | JSON type | Required by RFC? | How should clients use it? |
| --- | --- | --- | --- |
| **type** | String containing URI reference | No; defaults to **about:blank** if absent. | Identifies the error type that can be handled per contract. |
| **title** | String | No. | Display or assist developers; do not parse. |
| **status** | Number, HTTP code | No. | Supplemental information; HTTP response status is authoritative. |
| **detail** | String | No. | Display safe description for the occurrence. |
| **instance** | String containing URI reference | No. | Correlate an event for tracing or authorized inspection. |

**Optionality of fields** is part of standard semantics. If an internal API wants to always include type, title, and status, specify that explicitly in OpenAPI and tests; that is a constraint of **a specific API contract**, not a condition every RFC 9457 response must satisfy.

## 5. Designing Stable, Documented Problem Types

Problem type is the primary unit for clients to distinguish error categories requiring different handling. Do not generate types from Java class names or mutable prose sentences.

Example set of types for an ordering system:

| Type | Typical HTTP status | When it occurs | Client handling |
| --- | ---: | --- | --- |
| **/problems/order-not-found** | 404 | ID not found or no representation allowed to be returned. | Show not found; check URI. |
| **/problems/invalid-order** | 422 | Valid JSON, but business values cannot be processed. | Show field errors and ask user to fix data. |
| **/problems/order-state-conflict** | 409 | Order is in a state that disallows cancellation. | Refresh data, explain new status. |
| **/problems/version-conflict** | 412 | If-Match fails on conditional update. | Fetch current version, reconcile changes. |
| **/problems/quota-exceeded** | 429 | Client or tenant exceeded request limit. | Slow call rate, honor Retry-After if present. |
| **/problems/dependency-unavailable** | 503 | Temporarily unable to serve per API contract. | Can safely retry with backoff. |

In practice, use **full URIs** like **https://api.example.com/problems/invalid-order** in payloads; the table above omits the host for readability.

One type may be used with more than one HTTP code if documentation and semantics permit, but do not lump errors with different remediation behaviors into a generic “business-error” type. If changing the **meaning** of a problem type in a way that breaks existing clients, define a new type or compatibility plan rather than silently changing semantics under the old URI.

### 5.1. What should documentation for each type include?

A useful problem type documentation page answers:

- What condition does the problem type represent?
- Which HTTP statuses can accompany it?
- Can the client fix the request or must it take another action?
- Is it retryable; if so, what are the conditions, delay, idempotency, and limits?
- Which extension fields are meaningful and what are their data types?
- Are there cases requiring authorization checks or hiding details?
- Will the code/type stay stable across API versions?

Do not require SDKs to fetch the documentation page at the type URI **while handling an error**. The URI is an identifier, whereas the client contract must be known beforehand via documentation or OpenAPI.

## 6. Extension Fields: When Needed and How to Design Them

RFC 9457 allows adding members beyond the five standard fields. An orders API may need a stable error code, a list of validation fields, and a trace identifier for support.

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "Some fields of the order are invalid.",
  "instance": "/problems/occurrences/req-8b41",
  "code": "ORDER_VALIDATION_FAILED",
  "requestId": "req-8b41",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "reason": "Must be greater than 0"
    },
    {
      "name": "currency",
      "reason": "Not in the supported list"
    }
  ]
}
~~~

Here:

- **code**, **requestId**, and **invalidParams** are **custom-designed extension** fields; the RFC does not predefine these names or structures.
- **invalidParams** describes a list of field errors, each item having **name** and **reason** per the API's own contract.
- Clients can use **code** to map to business actions or translations, but should distinguish **code** from **type** and avoid creating conflicting meanings.

The RFC recommends that extension member names start with a letter, use letters/digits/underscores, and be at least three characters long for interoperability across formats. Use clear, consistent names and avoid accidentally colliding with standard fields.

### 6.1. Designing contract-grade extensions

| Decision | Suggestion |
| --- | --- |
| Field type | Explicitly publish string, number, boolean, object, or array. |
| Requirement level | If only one problem type has **invalidParams**, do not force every other error to provide an empty array. |
| Stability | Do not arbitrarily rename or change meaning once SDKs rely on it. |
| Sensitive data | Use safe field names; never echo passwords, tokens, card numbers, or SQL queries. |
| Localization | **reason/detail/title** can be translated; **type/code/name** should stay stable. |
| Evolution | Clients must ignore unknown extensions; servers must preserve compatibility for published extensions. |

If an API returns validation errors for 50 fields, it does not need to echo all input values in the response. Only indicate which fields are invalid and which public rule was violated. Internal validator errors should not leak through responses.

## 7. Choosing the Right HTTP Status for Problem Details

Problem Details **describes** the error; it does not replace choosing the HTTP status code. First determine how far the server understood and processed the request, then pick the status and problem type.

| Scenario | Usually appropriate status | Notes |
| --- | ---: | --- |
| Malformed JSON, badly formatted parameters | **400 Bad Request** | Request cannot be parsed or is invalid against published structure. |
| Missing/expired authentication credentials | **401 Unauthorized** | 401 response must include an appropriate **WWW-Authenticate**. |
| Known identity with insufficient permissions | **403 Forbidden** | May use 404 if policy hides the existence of the resource. |
| Single-resource URI does not exist | **404 Not Found** | Successfully queried empty collection is normally **200 []**. |
| Method not allowed on resource | **405 Method Not Allowed** | Response must include **Allow** header. |
| Resource is in a state disallowing the action | **409 Conflict** | For example, cancelling a shipped order. |
| **If-Match/If-None-Match** failed | **412 Precondition Failed** | Do not substitute 409 if the failure is truly an HTTP precondition. |
| Unsupported request media type | **415 Unsupported Media Type** | For example, sending XML to a JSON-only endpoint. |
| Syntactically valid JSON but unprocessable business data | **422 Unprocessable Content** | Some APIs choose 400 for validation; unify in the contract. |
| Server requires precondition but client omitted it | **428 Precondition Required** | Useful when requiring If-Match for updates. |
| Rate limit exceeded | **429 Too Many Requests** | May include **Retry-After** and quota headers per contract. |
| Unexpected internal failure | **500 Internal Server Error** | Never return detailed stack traces to clients. |
| Gateway received invalid response from upstream | **502 Bad Gateway** | May be generated by a reverse proxy / API gateway. |
| Service temporarily unavailable | **503 Service Unavailable** | May include **Retry-After**. |
| Gateway timed out waiting on upstream | **504 Gateway Timeout** | Downstream request **may already have committed**. |

Codes like **401** and **405** also require protocol headers: a Problem Details body cannot replace them. Not all 4xx errors mean the user “did something wrong”, nor do all 5xx errors originate from a controller. A gateway can generate 502/503/504 before the request reaches the application.

### 7.1. 400 or 422?

Example of unparseable JSON:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"quantity":

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/malformed-json",
 "title":"Malformed JSON","status":400}
~~~

Example of structurally valid JSON with negative quantity:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"items":[{"sku":"SKU-1","quantity":-2}]}

HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/invalid-order",
 "title":"Invalid order","status":422,
 "invalidParams":[{"name":"items[0].quantity","reason":"Must be greater than 0"}]}
~~~

These are two **sequential request/response illustrations**, not a single literal HTTP transmission block. Both 400 and 422 require documentation on when they occur; do not lump all validation errors into 500.

### 7.2. 401 and 403 are different

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/authentication-required",
 "title":"Authentication required","status":401}
~~~

**401** relates to missing/invalid authentication and includes an authentication challenge. **403** refuses access even though the server understood the request. For resources with special security policies, the server may return **404** to avoid confirming resource existence. Authorization must be checked for both successful requests and error messages, preventing problem bodies from accidentally leaking resources of another tenant.

### 7.3. 409 and 412 are different

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/order-state-conflict",
 "title":"Order state conflict","status":409,
 "detail":"Cannot cancel a shipped order."}
~~~

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/version-conflict",
 "title":"Precondition failed","status":412,
 "detail":"The record ETag has changed."}
~~~

If a client sends **PATCH /orders/ord-123** with **If-Match: "v4"** while the current version is **"v5"**, the HTTP precondition fails: **412** fits. If the request is valid but cannot be cancelled because the status is already SHIPPED, **409** fits. Clients should not automatically retry both in the same way: 412 usually requires re-reading the version, whereas 409 requires a business decision.

## 8. Designing Dedicated Responses for 429 and Transient 5xx Errors

An API sets a limit of 100 requests/minute per client. When exceeded:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "detail": "Request limit exceeded for the current time window."
}
~~~

**Retry-After: 30** instructs waiting roughly 30 seconds before retrying. This header may also use an HTTP-date; there is **no guarantee** that the operation will succeed after waiting. Clients need backoff, jitter, max retry counts, timeout budgets, and rate-limit policies.

When a service is under maintenance or temporarily overloaded:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503
}
~~~

For **500**, never send internal details:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-Id: req-3f8d

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "Unable to process the request at this time.",
  "requestId": "req-3f8d"
}
~~~

Stack traces, SQL statements, file paths, internal hostnames, and secret keys belong in access-controlled logs/traces, not public responses.

**One thing never to overlook:** if a client sends a POST to create a payment and sees **504 Gateway Timeout**, the backend request may have already processed and written data before the gateway timed out. Problem Details does not create idempotency on its own; you need an **Idempotency-Key**, a status lookup mechanism, or a contractually safe retry protocol.

## 9. Problem Details and Handling Multiple Validation Errors

RFC 9457 focuses on describing a single problem type. When one request has multiple invalid input fields belonging to **the same validation problem type**, the API can place the detailed list in an extension.

~~~json
{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "There are 3 fields that need correction.",
  "invalidParams": [
    {"name": "items[0].quantity", "reason": "Must be greater than 0"},
    {"name": "items[1].sku", "reason": "Invalid product SKU"},
    {"name": "shippingAddress.postalCode", "reason": "Invalid format"}
  ]
}
~~~

**invalidParams** is not a standard RFC field. You must specify:

1. Do field paths use JSON names, Java Bean properties, JSON Pointer, or a custom syntax? Pick one and keep it stable.
2. Can one field have multiple errors? Is error ordering guaranteed?
3. Do collection element errors use the request-time index or a stable ID?
4. How are business errors not tied to a single field represented?
5. Is there a cap on the maximum number of errors to avoid oversized responses or data exposure?

If a single request has multiple independent problem types (for example permission conflict, validation, and dependency timeout), do not arbitrarily mash three different statuses into one body. The server must choose a final status reflecting the prioritized handling condition and provide relevant safe information. Batch workflows with per-item outcomes may need a dedicated result model rather than forcing everything into one Problem Details holding all sub-statuses.

## 10. Integrating with the HTTP Pipeline and Intermediaries

~~~mermaid
flowchart LR
    C[Client / SDK] --> G[API Gateway]
    G --> S[Security Filter]
    S --> V[Parsing / Validation]
    V --> H[Controller / Service]
    H --> D[(Database)]
    G -.->|429 / 502 / 504| R[HTTP response]
    S -.->|401 / 403| R
    V -.->|400 / 415 / 422| R
    H -.->|404 / 409 / 412 / 500| R
    R --> C
~~~

**Not every error passes through the controller.** Classifying the origin helps identify where to standardize responses:

| Layer | Typical errors | Where configured |
| --- | --- | --- |
| API gateway / reverse proxy | 429, 502, 503, 504, request size errors. | Gateway policy, reverse proxy error handler, routing. |
| Authentication / authorization | 401, 403. | Security filter, authentication entry point, access denied handler. |
| Parser / content negotiation | 400, 406, 415. | HTTP framework, message converters, and exception mapping. |
| Bean validation / domain validation | 400 or 422 per contract. | Validation handler and service. |
| Resource / domain service | 404, 409, 412, 428. | Service exception mapping / controller advice. |
| Unexpected failures | 500. | Global exception handler with logging and safe response. |

The application can standardize most of its own error responses into Problem Details, but **gateways or other infrastructure may still return HTML, text, or empty bodies**. Clients must have a fallback; avoid assuming every non-2xx is JSON.

### 10.1. Caching of error responses

Some statuses, such as **404**, can be cached under HTTP rules unless prevented by appropriate directives. Error information may contain queried IDs, permission states, or sensitive data; design **Cache-Control** according to scope and sensitivity. For account-specific or session-specific information, **Cache-Control: no-store** is usually the safer choice.

Having **status**, **type**, and **instance** in Problem Details does not automatically make a response “uncacheable”. Caching behavior still depends on status/headers and HTTP rules.

### 10.2. Language and stability

An API can read **Accept-Language** to return Vietnamese or English title/detail, accompanied by **Content-Language** when appropriate. **type** and extension codes remain stable; do not translate type URIs, codes, or validation field names. Clients must not use the Vietnamese/English text of title as a control key.

## 11. Implementing in Java/Spring: From Exception to ProblemDetail

Spring Framework 6 and Spring Boot 3 provide the **ProblemDetail** type to build error responses following the RFC model. The illustrative examples below assume an order-management REST API; the domain classes are examples to be implemented in a real project.

### 11.1. Clearly typed business errors

~~~java
public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException() {
        super("Order not found");
    }
}

public class OrderStateConflictException extends RuntimeException {
    public OrderStateConflictException() {
        super("Order cannot be changed in current state");
    }
}
~~~

Throw exceptions or return result types that express errors **in business terms** (not found, state conflict) rather than making the domain service aware of too many HTTP details. The API boundary layer is responsible for mapping that problem type to an HTTP code.

### 11.2. Building ProblemDetail with @RestControllerAdvice

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiProblemHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> notFound(
            OrderNotFoundException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "The requested order was not found.");
        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    public ResponseEntity<ProblemDetail> conflict(
            OrderStateConflictException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The current state does not allow this operation.");
        problem.setType(URI.create(
                "https://api.example.com/problems/order-state-conflict"));
        problem.setTitle("Order state conflict");
        problem.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

Key points to note:

- **ResponseEntity.status(...)** sets the actual HTTP status.
- **ProblemDetail.forStatusAndDetail(...)** creates the body with matching status/detail.
- **setType(...)** and **setTitle(...)** set the stable problem type.
- **setProperty(...)** adds extensions; under Spring's ProblemDetail serialization, extension properties appear as top-level JSON members.
- Avoid putting **ex.getMessage()** directly into **detail** for every exception type: exceptions may carry internal data or third-party text.

In production, exceptions such as database connection errors must be logged safely and return a generic problem type with **500**, never server paths or queries.

### 11.3. Returning a list of validation errors

Example handler choosing **422** for Bean Validation errors occurring after JSON parsing:

~~~java
import java.net.URI;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

record InvalidParam(String name, String reason) {}

@RestControllerAdvice
class ValidationProblemHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalid(
            MethodArgumentNotValidException exception) {
        List<InvalidParam> issues = exception.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> new InvalidParam(
                        error.getField(),
                        "Invalid value"))
                .toList();

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "One or more fields fail data rules.");
        problem.setType(URI.create(
                "https://api.example.com/problems/invalid-order"));
        problem.setTitle("Invalid order");
        problem.setProperty("invalidParams", issues);

        return ResponseEntity.status(HttpStatus.UNPROCESSABLE_ENTITY)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

This is an **illustrative custom mapping**. Spring MVC typically returns **400** for binding/validation errors by default; if the API chooses **422**, align the controller advice, OpenAPI, and tests. Not every **MethodArgumentNotValidException** across every endpoint should carry the **invalid-order** type: real applications should choose types by scope or build a shared handler with clear rules.

The snippet intentionally uses a generic validation reason to avoid accidentally echoing sensitive values. For non-sensitive forms, validator messages can be used after content control, output encoding, and restricting returned information.

### 11.4. 401/403 errors in Spring Security

In Spring Security, many requests are blocked **before reaching the controller**, so **@RestControllerAdvice** may not be invoked for 401/403. Configure **AuthenticationEntryPoint** and **AccessDeniedHandler** to return the proper status, headers, and Problem Details. With bearer tokens, a **401** response must include **WWW-Authenticate** per the corresponding authentication scheme.

Do not treat a generic Exception handler as the solution for every security filter error. Also check when the gateway itself rejects tokens or applies rate limits: that is a separate layer from the Spring application.

### 11.5. Controlling 500 errors

A global handler can log internal details with a request/trace ID while returning a safe body such as:

~~~json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "The system cannot process the request at this time.",
  "requestId": "req-3f8d"
}
~~~

During development stack traces may be helpful, but log them only in access-controlled observability systems; never let debug mode or default error pages leak to production.

## 12. Describing the Problem Details Contract in OpenAPI 3.1

Defining a shared schema and reusing it across error responses helps frontend, SDKs, and tests align on the contract. Condensed example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order found
        '401':
          description: Not validly authenticated
          headers:
            WWW-Authenticate:
              description: Appropriate authentication challenge
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Access denied
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '404':
          description: Order not found
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '500':
          description: Unexpected internal error
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  schemas:
    Problem:
      type: object
      description: >
        Problem Details structure per RFC 9457.
        Standard members are optional per the RFC;
        an API may require more depending on the endpoint.
      properties:
        type:
          type: string
          format: uri-reference
          default: about:blank
        title:
          type: string
        status:
          type: integer
          minimum: 100
          maximum: 599
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
          description: Extension error code defined by Orders API
        requestId:
          type: string
          description: Event lookup ID when provided
      additionalProperties: true
~~~

**Schema notes:**

- Do not set **required: [type, title, status]** if the goal is representing full RFC 9457 flexibility; the standard does not require all three fields to be present. If the organization requires them, state explicitly that this is an API-specific rule.
- **additionalProperties: true** permits extensions. You can create a sub-schema for the **invalid-order** problem type to define **invalidParams** precisely.
- A **401** response still requires the **WWW-Authenticate** header; a JSON body alone is not sufficient.
- The snippet above does not define resource schemas, auth schemes, or all error codes for every endpoint; in a real project, explicitly declare 409/412/422/429/503 cases per operation.

## 13. How Should Clients Interpret Problem Details?

Clients must inspect the **HTTP status first**, then interpret the body if the media type and content match. Never assume the **detail** or **title** field serves as a business code.

### 13.1. Reference handling flow

~~~mermaid
flowchart TD
    A[Receive HTTP response] --> B{Status indicates success?}
    B -->|Yes| C[Process representation per endpoint]
    B -->|No| D{Content-Type is application/problem+json?}
    D -->|No| E[Fallback error handling using status/headers]
    D -->|Yes| F[Safely parse JSON]
    F --> G{Is body a valid object?}
    G -->|No| E
    G -->|Yes| H[Read type and known extensions]
    H --> I[Handle by status + type + headers]
    I --> J[Display safe info and log requestId]
~~~

Pseudocode:

~~~text
response = send(request)
httpStatus = response.status

if response is successful:
    return parseSuccessfulResource(response)

problem = null
if Content-Type indicates application/problem+json:
    problem = tryParseJsonObject(response.body)

type = problem.type if valid URI reference else "about:blank"
safeMessage = problem.detail or problem.title or genericMessage(httpStatus)

switch httpStatus:
    401: run authentication flow if applicable
    403: report insufficient permission
    409: use documented type/code to guide conflict resolution
    412: refresh resource version and review changes
    429: obey Retry-After when present, apply bounded backoff
    502/503/504: consider retry safety and idempotency first
    default: show safe error and requestId
~~~

This is **contract-illustrating pseudocode**, not runnable source code. If type is unknown, the client must still handle the error by status. If type is missing, apply **about:blank** semantics; clients should ignore unknown extensions so they do not break when the server adds properties.

### 13.2. Do not retry POST just because it returned 5xx

For example, sending **POST /payments** and seeing **504**. The payment service may have already committed, and the gateway simply did not receive the response in time. The client must look up by transaction ID or use an **Idempotency-Key** with server-enforced deduplication; resending carelessly can double-charge. The problem body tells the client it was a gateway timeout, but **does not prove the business transaction outcome**.

### 13.3. User-facing display and information for support

A UI can display:

> Cannot cancel the order because it has already been shipped. Please reload the order status. Support code: req-7fa9.

The UI should not display raw **instance URIs**, stack traces, or technical JSON objects to end users. Support can use requestId to find internal logs, while application logic uses type/code to decide the next step.

## 14. Security, Privacy, and Operability

### 14.1. What information must not appear?

| Data | Risk if returned via Problem Details | Replacement |
| --- | --- | --- |
| Stack traces, internal class names | Exposes system structure, libraries, and execution flow. | Write to protected logs; return a generic error type. |
| SQL and DB connection details | Exposes schema, queries, hostnames, credentials. | Safe 500 error and requestId. |
| Tokens, cookies, API keys | Can be stolen and replayed. | Never echo; redact from ingress to logs. |
| Customer info of another tenant | Breaks authorization boundaries. | Enforce authorization before describing resources. |
| Personal data in instance URI | URIs are commonly logged in access logs, tracing, and proxies. | Use an opaque requestId/instance containing no PII. |
| Verbatim messages from upstream | May leak details or contain untrusted content. | Map to safe API-controlled messages. |

**404 instead of 403** is sometimes used to avoid confirming the existence of sensitive resources. When chosen, the Problem Details body must not say “the order exists but belongs to someone else”. Error codes and response timing must also be evaluated to prevent unintended disclosure.

### 14.2. End-to-end observability

To investigate errors effectively, logs and traces should contain:

- HTTP method and **route template** (avoid logging full paths containing PII).
- HTTP status observed at the gateway and status from origin if measured.
- **type** or **code** from Problem Details.
- Request/correlation ID, trace ID, service, environment, and timestamp.
- Error rates and latencies by endpoint, tenant, or client group within allowed bounds.
- Retry indicators, safely handled idempotency keys, and failure point.

Do not dump full error bodies into default logs if bodies may contain personal information. Control access permissions, retention periods, and sampling levels. Dashboards should distinguish **409/412** (expected conflicts) from **500/502/503/504** (system incidents) and **429** (rate limiting); lumping all non-2xx into a single chart hides root causes.

### 14.3. Cross-version compatibility

- Keep the **type** URI stable while semantics remain unchanged.
- New extension fields can be added if clients are designed to ignore unknown fields.
- Never repurpose an old **code** from “insufficient permission” to “rate limit exceeded” under the same identifier.
- Changing the structure of **invalidParams** requires a versioning plan or compatibility contract.
- Never force clients to parse **detail** because prose can change across translations.
- OpenAPI docs and tests should reflect responses that security filters and gateways may emit.

## 15. Testing the Problem Details Contract

A test must not only assert a JSON string; it must verify **status, headers, media type, content, and absence of wrong side effects**.

| ID | Scenario | Expectation |
| --- | --- | --- |
| PD-01 | GET nonexistent order ID | **404**, Content-Type **application/problem+json**, **order-not-found** type. |
| PD-02 | POST malformed JSON | **400**, no stack trace, no resource created. |
| PD-03 | POST negative quantity field | **422** or **400** per contract, valid invalidParams extension. |
| PD-04 | Missing bearer token | **401**, appropriate **WWW-Authenticate**, body reveals no account details. |
| PD-05 | User A accesses tenant B's order | **403** or **404** per policy; body confirms no sensitive details. |
| PD-06 | POST cancel a shipped order | **409**, stable type; resource unmodified. |
| PD-07 | PATCH with stale ETag | **412**, resource not overwritten. |
| PD-08 | Exceeding rate limit | **429**, handle Retry-After if present; body per contract. |
| PD-09 | Upstream fails to respond in time | **504** from gateway; client has fallback if Problem Details is absent. |
| PD-10 | Unexpected internal error | **500**, generic message, includes requestId if specified. |
| PD-11 | Changing Accept-Language | Title/detail may change; type/code stay stable. |
| PD-12 | Server adds new extension | Old SDK ignores unknown field and still handles by status/type. |
| PD-13 | Body omits type/title/detail | SDK falls back cleanly to default type semantics and HTTP status. |
| PD-14 | Body status differs from HTTP status | System detects contract violation; client prioritizes actual status. |
| PD-15 | HTTP 204 or 304 | No body; do not attempt to parse Problem Details. |

### 15.1. Spring MockMvc testing example

Suppose an endpoint GET /orders/{id} exists, handlers are configured, and the test suite uses Spring MockMvc:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.springframework.http.MediaType;

mockMvc.perform(get("/orders/{id}", "missing-order"))
    .andExpect(status().isNotFound())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.type").value(
            "https://api.example.com/problems/order-not-found"))
    .andExpect(jsonPath("$.status").value(404))
    .andExpect(jsonPath("$.title").value("Order not found"));
~~~

The example assumes the endpoint accepts string IDs like **missing-order** and reaches the not-found handler. If the controller expects a UUID, a malformed string fails before lookup, resulting in 400 per contract; tests must use a valid UUID that does not exist. For APIs with Spring Security, supply a valid test identity so requests pass authentication before testing 404.

### 15.2. Testing validation errors

~~~java
mockMvc.perform(
        post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"items\":[{\"sku\":\"SKU-1\",\"quantity\":-2}]}"))
    .andExpect(status().isUnprocessableEntity())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.type").value(
            "https://api.example.com/problems/invalid-order"))
    .andExpect(jsonPath("$.invalidParams").isArray());
~~~

The test above only applies if other payload fields are valid or the validator still produces the shared problem type; in a real system, use full contract-compliant sample payloads. If choosing 400 for validation, update expectations consistently.

For 401/403, integration tests must pass through security filters and gateway-blocked paths. **MockMvc only observes responses within Spring**, and cannot verify on its own that the API gateway always returns Problem Details or handles upstream failures properly.

### 15.3. Testing SDKs and compatibility

Beyond server tests, test clients with these cases:

1. **application/problem+json** responses with all standard fields and with each field missing.
2. HTML/plain text bodies emitted by a gateway, syntactically invalid JSON, empty body.
3. Parameters on Content-Type such as **application/problem+json; charset=utf-8**.
4. Unknown **type** and newly introduced extensions.
5. Localized title/detail with unchanged code/type.
6. 429/503 with Retry-After; retries must stop at the limit.
7. 504 after a committed POST: retries must use idempotency or a lookup endpoint, never creating side effects twice.

## 16. Practice Exercise: Standardizing Errors in an Ordering System

### 16.1. Prompt

A development team operates three endpoints:

- **POST /orders** creates an order with a bearer token.
- **PATCH /orders/{id}** updates order notes with an If-Match header.
- **POST /orders/{id}/cancel** cancels an order if not yet shipped.

The system currently returns inconsistent responses:

~~~json
{"error":"BAD_DATA","message":"quantity must be positive"}
~~~

~~~json
{"success":false,"statusCode":200,"message":"order already shipped"}
~~~

~~~json
{"exception":"java.sql.SQLException","detail":"connection to db01 failed"}
~~~

The gateway also returns 504 when orders-service is too slow, yet the SDK currently always calls **response.json()** and tries to read **message** for every error.

Requirements:

1. Choose appropriate HTTP statuses and problem types for negative quantity, cancelling a shipped order, and an internal DB error.
2. Write Problem Details for each scenario, including needed extensions without leaking sensitive info.
3. Define the **invalidParams** field so the UI displays field-level errors.
4. Design a fallback when an error comes from the gateway and the body is not Problem Details.
5. Write a test plan ensuring **PATCH with a stale If-Match** does not overwrite data.
6. Explain why changing only the JSON while keeping HTTP **200** for errors fails to solve the problem.

### 16.2. A reference solution

**Validation:** if JSON is syntactically valid but quantity is negative, choose **422 Unprocessable Content** for this contract:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "invalidParams": [
    {"name":"items[0].quantity","reason":"Must be greater than 0"}
  ]
}
~~~

**State conflict:** a SHIPPED order cannot be cancelled, choose **409 Conflict**:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED"
}
~~~

**Internal error:** database connection lost, return **500 Internal Server Error** with generic info:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "requestId": "req-9d11"
}
~~~

**Gateway timeout:** if the gateway emits **504** with a non-matching media type body, the SDK still handles by HTTP status and generic message, logging requestId if available. If this was a POST creating an order, the client checks status or retries with **Idempotency-Key** per contract to avoid duplicates.

**PATCH with stale If-Match:** before PATCH, the client GETs the resource and receives ETag **"order-v3"**. Another request updates it to **"order-v4"**. When the client sends If-Match **"order-v3"**, the API returns **412 Precondition Failed** with problem type **version-conflict**; v4 data is not overwritten. Tests must verify both the response and that resource state remains intact.

Keeping **HTTP 200** with a **success: false** body causes HTTP clients/gateways to treat the request as successful, skip error paths, mis-cache, or misreport metrics; clients still have to learn arbitrary schemas. Using proper status codes paired with Problem Details creates a cross-layer contract.

### 16.3. Extension questions

- If the API supports Vietnamese and English, which fields can be translated? Which fields must remain stable for clients?
- If a resource does not exist or belongs to another tenant, can the same problem type be used to hide existence? What must be controlled in the body?
- If a client receives HTTP **503** while the body status says **500**, which code should drive HTTP-level retry decisions?
- If a delete endpoint succeeds with **204**, should it attach Problem Details to say “deleted successfully”?

**Hints:** title/detail can be translated, type/code stay stable; resource-hiding policies must be consistent and leak-free; actual HTTP status takes precedence; 204 responses carry no body and do not need an error payload.

## 17. Checklist Before Publishing an Error Contract

- [ ] HTTP statuses accurately reflect outcomes; never return 200 for business or system errors.
- [ ] Content-Type is **application/problem+json** for JSON error responses per contract.
- [ ] The five standard members and defaults are properly understood; extensions are not mistaken for mandatory RFC members.
- [ ] Problem types use stable URIs with documented meaning, statuses, and handling.
- [ ] Title is a summary of the error type; detail is occurrence info, never used as a programmatic code.
- [ ] Status in the body matches the HTTP status, while clients prioritize the actual HTTP status.
- [ ] Instance/requestId safely supports tracing without PII or tokens.
- [ ] Extensions like **code** and **invalidParams** have schemas, scopes, versioning rules, and unknown-field handling.
- [ ] Parse, validation, auth, permission, conflict, precondition, rate limit, and internal errors are clearly separated.
- [ ] **401** includes WWW-Authenticate; **405** includes Allow; 429/503 provide Retry-After when appropriate.
- [ ] Errors from security filters and gateways are accounted for; clients have fallbacks for empty/HTML/invalid bodies.
- [ ] Never return stack traces, SQL, secrets, internal infrastructure details, or cross-tenant data.
- [ ] Cache-Control and Content-Language match sensitivity and localization contracts.
- [ ] OpenAPI describes reusable Problem schemas and realistic endpoint error responses.
- [ ] Spring exception handlers/validation/security mappings and contract tests share identical semantics.
- [ ] Clients do not parse title/detail to branch; retries factor in idempotency and transaction status.
- [ ] Monitoring distinguishes statuses by route/hop and logs requestId/type for investigation without leaking sensitive bodies.

**Core takeaway:** RFC 9457 lets an API express **the problem type** via **type**, describe it via **title/detail**, supplement with **status/instance** when useful, and extend per its own contract. **HTTP statuses and protocol headers still determine the response's meaning**; Problem Details helps clients and operators understand, handle, and monitor errors consistently. The greatest value comes from applying the same rules across the application, framework, security, gateway, OpenAPI, and test suite.
