# Mapping Errors to HTTP Statuses in Web Applications

## 1. Why Accurate Error Mapping Matters

In an MVC application, a request can fail in many places: a malformed request, an unauthenticated user, an unauthorized user, a missing resource, an action violating business rules, or a technical failure in the system. Each situation carries a different meaning for the client.

An **HTTP status code** is part of the contract between the server and the client. It indicates how the request was handled and helps browsers, mobile apps, API clients, proxies, or monitoring systems decide what to do next.

If every error returns `500 Internal Server Error`, clients cannot tell bad input from server outages. If every error returns `200 OK` with a `success: false` field, HTTP tools, caches, monitoring, and clients may mistakenly treat the request as successful. Accurate status mapping keeps responses consistent, easy to handle, and easy to operate.

In MVC, responsibilities are typically divided as follows:

- **Model / Domain Model** defines business rules and can reject an action.
- **Application Service** orchestrates use cases, access control, transactions, and outcomes.
- **Controller or exception handler** maps outcomes to HTTP status codes and response formats.
- **View** presents errors in a way users can understand.

The Domain Model should not depend on HTTP status codes or error page names. A rule like "a shipped order cannot be cancelled" must still hold when the use case is invoked from HTML, a REST API, or a background job.

## 2. Classify Errors Before Choosing a Status

Do not choose an HTTP code solely from an exception name. First, identify which category the error belongs to and what the client needs to know.

| Error Category | Example | Where Typically Detected |
|---|---|---|
| Request syntax or structural error | Malformed JSON, missing required parameter, ID unconvertible to number | HTTP parser, message converter, binding, Controller |
| Input validation error | Malformed email, negative quantity, field exceeding limits | Request DTO, form validation |
| Authentication error | Not logged in, expired or invalid token | Security filter, authentication layer |
| Authorization error | Logged in but not permitted to edit resource | Security layer, Application Service, policy |
| Resource not found | Order or product not found | Application Service, repository |
| Business rejection | Shipped order cannot be cancelled; insufficient quota | Domain Model, Domain Service |
| State or concurrency conflict | Version changed, another request just updated the resource | Domain/application layer, persistence |
| Infrastructure or system failure | Database error, external service unresponsive | Infrastructure adapter, runtime |

An error may be detected across multiple layers. For example, insufficient permission may be blocked by a security filter before the Controller runs, or detected inside the Application Service when checking permission on a specific order. Wherever detected, the HTTP contract should remain consistent.

## 3. Common HTTP Statuses

### 3.1. Client and Routing Errors

| Status | Name | When to Use |
|---|---|---|
| `400 Bad Request` | Invalid request | Malformed JSON, unconvertible parameters, or request violating input structure |
| `404 Not Found` | Not found | Route or resource does not exist; sometimes used to hide resources the caller is not allowed to know about |
| `405 Method Not Allowed` | Unsupported method | Route/resource exists but the sent HTTP method is not allowed; response should include `Allow` header |
| `406 Not Acceptable` | No suitable representation | Server cannot produce a response matching the media types declared in `Accept` |
| `408 Request Timeout` | Request timed out | Server did not receive the full request within the allowed time |
| `413 Content Too Large` | Payload too large | Request body or uploaded file exceeds limits |
| `415 Unsupported Media Type` | Unsupported media type | Client sent a `Content-Type` the endpoint cannot read, e.g., sending XML when only JSON is accepted |
| `422 Unprocessable Content` | Semantically unprocessable content | Request syntax is valid but data does not meet rules or semantics defined by the API |
| `429 Too Many Requests` | Too many requests | User or client exceeded rate limit |

`400` and `422` can be used under different conventions. Many APIs use `400` for both syntax and validation errors; some APIs reserve `422` for syntactically valid content that cannot be processed semantically. What matters is that API documentation defines it consistently.

### 3.2. Authentication and Authorization

| Status | Name | When to Use |
|---|---|---|
| `401 Unauthorized` | Unauthenticated or invalid credentials | User is not logged in, token expired, or credentials invalid |
| `403 Forbidden` | Not permitted | User is authenticated but lacks permission to perform the action |

The name `401 Unauthorized` can be misleading: in HTTP semantics, it means the client must supply or refresh authentication credentials. With HTTP authentication schemes, a `401` response requires an appropriate `WWW-Authenticate` header.

`403` indicates the server understood the request but refuses to fulfill it because the caller lacks sufficient privileges. In some systems, `404` may be returned instead of `403` to avoid disclosing whether a resource exists. That is a security policy decision that must be applied consistently.

### 3.3. Business Conflicts and Resource State

| Status | Name | When to Use |
|---|---|---|
| `409 Conflict` | Conflicts with current state | Shipped order cannot be cancelled; action conflicts with a concurrent update; resource is in a state disallowing the action |
| `412 Precondition Failed` | Request precondition not met | Client sent `If-Match` or similar condition, and the current version/ETag does not match |
| `422 Unprocessable Content` | Meaningful data not accepted | Values are syntactically valid but violate content rules under the API contract |

There is no single mandatory status for every business rejection. For instance, `409` fits when the resource's current state causes a conflict; `422` can fit when request content is semantically rejected. Choose based on the nature of the error and maintain a stable convention.

### 3.4. Server and Dependency Failures

| Status | Name | When to Use |
|---|---|---|
| `500 Internal Server Error` | Unexpected error | Unhandled exception, programming bug, or abnormal internal state |
| `502 Bad Gateway` | Invalid upstream response | Proxy/gateway received an error or invalid response from upstream |
| `503 Service Unavailable` | Service temporarily unavailable | Application overloaded, under maintenance, or temporarily unable to serve |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Gateway/proxy did not receive a timely response from an upstream service |

If the application calls an external service that times out, the returned status depends on the application's role and API contract. A gateway may return `504`; a direct API may use `503` or another policy-defined code. Do not mechanically map every timeout to `500`.

## 4. Error Mapping Flow in Web MVC

An error may occur before the Controller, inside the Controller, within a use case, or while rendering the response.

```mermaid
flowchart TD
    A[HTTP request] --> B[Filter / Security]
    B -->|Unauthenticated or invalid CSRF| E[Error mapping]
    B --> C[Router / Data binding]
    C -->|Wrong route, method, body, or type| E
    C --> D[Controller]
    D --> F[Application Service]
    F --> G[Domain Model / Repository / Adapter]
    G -->|Business rejection or technical error| E
    G -->|Success| H[Controller selects response]
    E --> I[HTTP status + HTML/Problem Details]
    H --> J[HTTP success response]
```

In Spring MVC, typical participating mechanisms include:

- Security filter chain handling authentication, authorization, and CSRF before the handler is called.
- `DispatcherServlet` and handler mapping locating the matching Controller.
- Argument resolvers, message converters, and data binders converting the request into parameters.
- `@ExceptionHandler`, `@ControllerAdvice`, or `@RestControllerAdvice` mapping exceptions into responses.
- Servlet container or Spring Boot error handling capturing errors unhandled at the MVC layer.

Not every error passes through the same `@ControllerAdvice`. Some errors occur before Spring MVC selects a handler, or are rejected by a reverse proxy or web server. Therefore, test across all critical boundary layers.

## 5. Choosing HTML or API Error Responses

An MVC application can serve both HTML pages and REST APIs. The same business error may require different presentations depending on the client.

| Client | Common Response Approach |
|---|---|
| Browser loading HTML page | Render error page with appropriate status or redirect to a safe page with flash message |
| HTML form with validation errors | Return form with field-attached errors; usually preserve entered data |
| REST API | Return status code and structured error body such as Problem Details |
| AJAX/fetch client | Return JSON error; component updates error state in the corresponding region |
| Webhook or service-to-service | Return status and body per integration contract; may include retry guidance |

Do not return an HTML login page to an API client expecting JSON. APIs generally need `401` or `403` with an appropriate error body; traditional browser apps may redirect to a login page by design. Separate routes and client types clearly.

## 6. Standardizing Error Bodies with Problem Details

For REST APIs, **Problem Details** per RFC 9457 can be used, typically sent with media type `application/problem+json`. This format provides a uniform structure for HTTP errors.

Commonly used standard fields:

| Field | Meaning |
|---|---|
| `type` | URI identifying the problem type; if none specific, `about:blank` may be used |
| `title` | Short summary describing the error type |
| `status` | HTTP status code |
| `detail` | Specific explanation for this occurrence, safe to send to clients |
| `instance` | URI identifying this specific occurrence or request |

Applications can add extension members such as `code`, `traceId`, or `errors`. These codes should be stable and documented.

Order conflict error example:

```json
{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Unable to cancel order",
  "status": 409,
  "detail": "The order has already been handed over to the shipping carrier.",
  "instance": "/api/orders/42/cancel",
  "code": "ORDER_ALREADY_SHIPPED",
  "traceId": "01J8EXAMPLE7Q9"
}
```

The `type` in this example is illustrative; production systems should use an organization-controlled identifier URI or a contract-appropriate value. Do not place stack traces, SQL, internal paths, credentials, or another user's personal data in `detail`.

## 7. Spring Example: Mapping Exceptions with `@RestControllerAdvice`

Suppose the application has domain-specific exceptions:

```java
public class ProductNotFoundException extends RuntimeException {
    public ProductNotFoundException(UUID id) {
        super("Product not found: " + id);
    }
}

public class OrderStateConflictException extends RuntimeException {
    public OrderStateConflictException() {
        super("Order cannot be cancelled in its current state");
    }
}
```

Internal exceptions may contain diagnostic details, but that raw message should not be returned verbatim to clients.

A centralized exception handler can map them:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            ProductNotFoundException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested product was not found.");
        problem.setTitle("Resource not found");
        problem.setProperty("code", "PRODUCT_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    public ResponseEntity<ProblemDetail> handleConflict(
            OrderStateConflictException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The order cannot be cancelled in its current state.");
        problem.setTitle("Order state conflict");
        problem.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
```

`ProblemDetail` is supported by Spring Framework in Spring 6 and later. For older versions, a custom error DTO or compatible library can be used. The methods above illustrate only two cases; the application also needs handling for validation, authentication, authorization, and unexpected errors.

### 7.1. Mapping Validation Errors

For example, when `@Valid @RequestBody` fails, Spring MVC can throw `MethodArgumentNotValidException`. The handler can return a list of field-level errors:

```java
@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> handleValidation(
        MethodArgumentNotValidException exception) {

    List<Map<String, String>> errors = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                    "field", error.getField(),
                    "code", error.getCode() == null ? "INVALID" : error.getCode()))
            .toList();

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "One or more input fields are invalid.");
    problem.setTitle("Invalid input data");
    problem.setProperty("code", "VALIDATION_FAILED");
    problem.setProperty("errors", errors);

    return ResponseEntity.badRequest().body(problem);
}
```

This example uses `400`; an API may choose `422` according to its published contract. Prefer returning stable field error codes rather than relying entirely on validator-generated message prose. Messages can be localized on the client or in the presentation layer.

## 8. Handling Errors for HTML Forms

In server-rendered MVC, validation errors are usually returned to the form View itself so the user can fix the data. Example:

```java
@PostMapping("/products")
public String create(
        @Valid @ModelAttribute("form") CreateProductForm form,
        BindingResult errors,
        Model model) {

    if (errors.hasErrors()) {
        model.addAttribute("pageTitle", "Create product");
        return "products/new";
    }

    productService.create(form.toCommand());
    return "redirect:/products";
}
```

When returning the View, Spring retains `BindingResult` so the template can display per-field errors. For action-wide business errors, a general message can be added to `Model`, or Post/Redirect/Get with a flash attribute can be used.

For an error page such as 404 or 500, ensure the HTTP response actually carries the corresponding status code. Merely returning template name `error/404` does not automatically guarantee a `404` status; setting the status depends on the controller, exception handler, and framework configuration.

User messages should state clearly what can be done next, such as reloading data on conflict or contacting support if an action is disallowed. Never display exception names or stack traces.

## 9. Handling Unexpected Errors

Not every exception should be converted into a validation error or business rejection. Programming bugs, lost database connections, or abnormal internal states should be logged and given a generic response.

Final fallback handler example:

```java
@ExceptionHandler(Exception.class)
public ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {
    String traceId = MDC.get("traceId");
    log.error("Unhandled request failure, traceId={}", traceId, exception);

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "The system could not complete the request. Please try again later.");
    problem.setTitle("Server error");
    problem.setProperty("code", "INTERNAL_ERROR");
    if (traceId != null) {
        problem.setProperty("traceId", traceId);
    }

    return ResponseEntity.internalServerError().body(problem);
}
```

This snippet assumes the application has configured a logger and correlation ID in MDC. Do not log the same exception at every layer if that produces duplicate entries. Logs must have proper access controls and avoid storing secrets or unnecessary sensitive data.

Do not use `catch (Exception)` to convert every error into `400 Bad Request`. A server error is not a client-request error; wrong mapping distorts monitoring metrics and causes clients to mishandle retries.

## 10. Rules for Specific Scenarios

### 10.1. Resource Not Found vs. Unauthorized

Suppose a user accesses `/orders/42`:

- If the order does not exist, return `404`.
- If the order exists but the user lacks permission to view it, return `403`.
- If security policy prohibits disclosing whether the order exists, return `404` in both cases.

Crucially, do not let the response, processing time, or message leak information beyond policy.

### 10.2. Resource Modified Concurrently

If a client reads a resource with an ETag/version and sends an update with `If-Match`, the server can return `412 Precondition Failed` when the version no longer matches. If the API does not use precondition headers and detects a state conflict inside the use case, `409 Conflict` is usually appropriate.

### 10.3. Rate Limiting

When a client exceeds limits, return `429 Too Many Requests`. If the retry time is known, include a `Retry-After` header. Do not return `500` for intentionally enforced limits.

### 10.4. External Service Unavailable

If the application cannot complete a request because a dependency is temporarily unavailable, return `503 Service Unavailable`. A gateway timing out on an upstream may return `504 Gateway Timeout`; a gateway receiving an invalid upstream response may return `502 Bad Gateway`. Avoid encouraging clients to retry immediately in ways that further overload the system.

## 11. Security of Error Responses

Error responses are still outbound data and must follow the same security requirements as successful responses.

- Do not return stack traces, SQL queries, internal class names, server paths, or connection configurations.
- Do not return tokens, cookies, passwords, payment data, or another user's data.
- Escape dynamic content when rendering HTML to prevent XSS.
- Use stable error codes; do not encode secret data into error codes.
- Only expose `detail` that the caller is authorized to know.
- For unexpected errors, return a generic message and a `traceId` to assist investigation.
- Do not place sensitive data into URLs or arbitrary headers during redirects.

Detailed diagnostic information belongs in server-side logs with proper retention and access policies. Clients only need enough information to understand the outcome and decide the next step.

## 12. Content Negotiation and Error Consistency

If the same application supports both HTML and JSON, clearly define how error formats are selected:

- `/api/**` routes can always return JSON or Problem Details.
- Web page routes can return HTML templates.
- If using `Accept`, handlers must honor the media type requested by the client.
- Never let an API endpoint return a default HTML page when an exception occurs.
- Error responses must have a `Content-Type` matching the actual body.

An API client receiving an HTML login page instead of JSON may fail to parse the response and report confusing errors. Test error cases with each client type's exact `Accept` header.

## 13. Testing Error Mapping

Tests should verify cause, status, body, headers, and whether data remained unchanged.

| Scenario | Common Expected Status | What to Verify |
|---|---:|---|
| Malformed JSON | 400 | Unified error format; Controller/use case did not execute |
| Validation failure | 400 or 422 per contract | Clear field error codes; no data persisted |
| Unauthenticated | 401 or login redirect for HTML | API does not receive unintended HTML; appropriate auth headers if applicable |
| Insufficient permissions | 403 or 404 per policy | No data modified; unauthorized resource not leaked |
| Resource not found | 404 | Stable error body, no internal details leaked |
| Business rejection | 409 or 422 semantically | Right error code; business state unchanged |
| Version/ETag mismatch | 412 | Client can reload and resolve conflict |
| Unsupported method | 405 | Appropriate `Allow` header present |
| Unsupported media type | 415 | Error body and status match contract |
| Rate limit | 429 | `Retry-After` present if provided |
| Unexpected error | 500 | No stack trace leaked; trace ID present; server log recorded |
| Upstream timeout | 503 or 504 depending on role | Dependency error distinguished from validation/business errors |

With Spring, `MockMvc` can verify Controller/advice status, headers, and bodies. Add integration tests for security filters, exceptions thrown before the Controller, and infrastructure adapter errors. Do not test only the response: also verify transaction rollback or that no data changes occurred when a request fails.

## 14. Common Design Mistakes

1. **Returning `200 OK` for every error:** clients and monitoring cannot distinguish success from failure.
2. **Returning `500` for validation or business rejections:** turns expected errors into server errors and breaks retry policies.
3. **Using `401` for every lack of permission:** confuses authentication with authorization.
4. **Using `404` and `403` inconsistently:** can leak resources or confuse clients about the contract.
5. **Returning raw exception messages:** can leak SQL, system structure, or sensitive data.
6. **Mapping all exceptions to a single status:** erases the semantic distinction between client, business, and infrastructure errors.
7. **Letting the Domain Model depend on HTTP:** makes business rules hard to reuse outside the web layer.
8. **Testing errors only in the Controller:** misses failures from security filters, routing, binding, or reverse proxies.
9. **Inconsistent error bodies:** each endpoint uses a different structure, forcing clients to handle many special cases.
10. **Not checking the HTTP status of HTML error pages:** template renders properly while the response still carries `200 OK`.

## 15. Process for Choosing an HTTP Status

When a use case raises an error, follow this sequence:

1. Determine whether the request was parsed and bound successfully.
2. Determine whether the caller is authenticated.
3. Determine whether the caller has permission for the resource and action.
4. Determine whether the resource exists and its current state allows the action.
5. Distinguish business rejections from concurrency conflicts and technical failures.
6. Select the status code according to HTTP semantics and the published contract.
7. Select HTML or JSON formatting matching the client.
8. Return a stable error code, safe message, and appropriate trace identifier.
9. Verify data remains consistent after failure.
10. Write tests for status, body, headers, and use-case side effects.

## 16. Conclusion

Mapping errors to HTTP status codes is part of designing a Web MVC contract. Distinguish request errors, validation, authentication, authorization, missing resources, business rejections, concurrency conflicts, and infrastructure failures before choosing a response code. `400`, `401`, `403`, `404`, `409`, `422`, `500`, `503`, and related codes have specific semantics and should not be swapped arbitrarily.

Keep business rules independent of HTTP; map errors in the Controller or exception handler; return appropriate Problem Details or HTML; avoid leaking internal information; and test both the response and data state. As a result, clients can handle errors properly, users understand the next step, and the system becomes easier to observe in operation.
