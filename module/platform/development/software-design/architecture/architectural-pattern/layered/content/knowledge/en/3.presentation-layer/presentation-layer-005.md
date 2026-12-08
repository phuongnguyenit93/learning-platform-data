# Translating Application Errors into a Response Contract Without Exposing Infrastructure Details

*Chapter: Presentation Layer*

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at **Learning how to organize software with layered architecture**. In layered architecture, the presentation layer is the communication boundary between the application and the caller, such as a browser, mobile app, or another system over HTTP. An important responsibility at this boundary is transforming errors raised during processing into structured, stable, and safe responses.

An internal error may contain Java class names, SQL statements, table names, server file paths, configuration details, or sensitive data. Those details are helpful when diagnosing issues on the server side, yet usually do not belong in the API contract. Callers need to know how a request failed, whether they can fix the input or retry, and what error code they can use to handle it programmatically. They do not need to know whether the application uses Hibernate, PostgreSQL, or a specific library.

## 1. Why Do We Need an Error Contract in the Presentation Layer?

Consider an order creation request. The controller receives data, invokes the use case, and the use case validates business rules and asks the repository to persist the order. Several kinds of errors can occur along that flow:

- Input data is missing or malformed.
- The requested order does not exist.
- The order is already confirmed and therefore cannot be cancelled.
- An order code conflicts with existing data.
- The database is temporarily unreachable.
- An unexpected programming error occurs.

If the raw exception is returned to the client, the response can expose implementation details and force clients to depend on internal structure. For example, switching from JPA to JDBC could change exception class names even though the meaning to the user remains "the storage service is currently unavailable."

The presentation layer needs to translate those outcomes or errors into a **public response contract**. The contract should answer:

1. Which category did the request fail under?
2. Which HTTP status accurately describes the outcome?
3. What stable error code can the client handle programmatically?
4. What message is safe and helpful for the caller?
5. Is there a reference ID for the operations team to look up logs when needed?

The public contract must remain stable even when package structure, frameworks, databases, or internal services change.

## 2. Distinguishing Business Errors, Input Errors, and Infrastructure Errors

Do not lump every exception into one generic response. Distinguish the meaning of the error before deciding how to respond.

| Error Category | Example | Usually Appropriate Response |
|---|---|---|
| Invalid input | Missing required field, invalid date format | `400 Bad Request` |
| Resource not found | Order ID does not exist | `404 Not Found` |
| Business state conflict | Cancelling a shipped order, creating a code already in use | `409 Conflict` |
| Unauthenticated or unauthorized | Invalid token, user not permitted to perform operation | `401 Unauthorized` or `403 Forbidden` |
| Rate limit or temporary dependency issue | Exceeded API rate limit, dependent service temporarily down | `429 Too Many Requests` or `503 Service Unavailable` |
| Unexpected error | Programming bug or unrecoverable internal state | `500 Internal Server Error` |

The table above is a guide based on HTTP semantics, not a rule replacing API contract design. For instance, an API may choose `422 Unprocessable Content` for syntactically valid data that fails semantic conditions. What matters is choosing consistently, documenting it clearly in the API specification, and not making clients guess.

Several distinctions must be kept clear:

- A **business error** indicates an operation is disallowed by domain rules—for example, a shipped order cannot be cancelled. This is typically a predictable outcome and can be mapped to a stable business error code.
- A **data validation error** indicates the request fails to meet the input contract—for example, missing shipping address or negative quantity.
- An **infrastructure error** indicates a technical component failed to perform its job—for example, a database timeout. This does not mean the user entered invalid data.
- An **unexpected error** must be logged for investigation while returning generic information to the client.

Do not map every persistence error to `404`, `409`, or `503`. For instance, a unique constraint violation may correspond to a duplicate order code conflict if that constraint specifically represents a known business rule. A database connection error carries a different meaning. Categorization must rely on the identified cause, not merely on a broad exception class.

## 3. Keeping the Boundary Between Internal Errors and Public Errors

The business and application layers should express errors in application concepts. For example:

- `OrderNotFoundException`: the order matching the requested ID was not found.
- `OrderAlreadyShippedException`: the order has already been shipped and cannot be cancelled.
- `DuplicateOrderCodeException`: the order code is already in use.
- `OrderStoreUnavailableException`: order storage capability is currently unavailable.

These error types describe meaning for the use case. They do not need to extend Spring MVC exceptions or carry `HttpStatus`. It is the presentation layer that decides how to represent them in HTTP.

Infrastructure details should be translated close to where they cross the infrastructure boundary. For example, a persistence adapter can recognize a specific unique constraint violation and translate it into `DuplicateOrderCodeException`. If the adapter encounters a connection error identified as transient, it can translate it into a meaningful application error such as `OrderStoreUnavailableException`. This translation keeps upper layers from having to know `DataIntegrityViolationException`, SQL codes, or database constraint names.

Do not turn every exception from a persistence library into a business error. If the meaning of an error cannot be determined, let it be handled as an unexpected error, record the root cause on the server side, and return a generic response. Catching a broad exception and labeling it "invalid data" can mislead the client into futilely editing inputs when the actual cause is a technical failure.

You can visualize the translation boundary as follows:

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Controller / presentation layer"]
    B --> C["Application use case"]
    C --> D["Business rules"]
    C --> E["Repository port"]
    E --> F["Persistence adapter"]
    F --> G[("Database")]
    G --> F
    F -->|Recognized technical error| H["Meaningful application error"]
    D -->|Business error| H
    H --> I["Error mapper in presentation layer"]
    I --> J["HTTP status + error code + safe message"]
    J --> A
```

In practice, errors can arise in any call along the flow. The point of the diagram is that each boundary translates its own details into a concept appropriate for the next layer. The mapper in the presentation layer is responsible for producing the external contract.

## 4. Using Problem Details to Standardize HTTP Responses

RFC 9457 defines the **Problem Details for HTTP APIs** format. This format provides common fields:

| Field | Meaning |
|---|---|
| `type` | URI identifying the problem type; should be stable and can point to explanatory documentation |
| `title` | Short summary describing the problem type |
| `status` | HTTP status of the response |
| `detail` | Safe, specific explanation for this occurrence of the error |
| `instance` | URI identifying the specific occurrence, usually the request path |
| Extension fields | Error code, per-field errors, or support reference ID |

Responses typically use the `application/problem+json` media type. For example, when a client sends a request to cancel an already shipped order:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Cannot cancel order",
  "status": 409,
  "detail": "The order has already been shipped and cannot be cancelled.",
  "instance": "/api/orders/ORD-1024/cancellation",
  "code": "ORDER_ALREADY_SHIPPED"
}
```

Clients can rely on `status` and `code` to decide how to handle the response. `detail` is meant for human reading; clients should not parse message strings to drive program control flow because wording may be edited or localized.

Extension fields need clear semantics and consistent maintenance. For example, validation errors can include an `errors` array containing public field names and violation codes. Do not return the entire exception object or internal framework binding objects.

## 5. Implementing Error Mapping with Spring

With Spring Framework 6 and above, `ProblemDetail` supports constructing RFC 9457 responses. HTTP error handlers can be grouped into `@RestControllerAdvice` so controllers stay focused on handling successful requests.

The following example illustrates mapping an order-not-found error:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleOrderNotFound(
            OrderNotFoundException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found."
        );

        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"
        ));
        problem.setTitle("Order not found");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity
                .status(HttpStatus.NOT_FOUND)
                .body(problem);
    }
}
```

The `exception` parameter may contain the order ID or internal info for processing, yet the example does not pass the exception message directly into `detail`. The returned message is written intentionally for the API caller. Likewise, `type` and `code` are public identifiers, not Java class names.

Additional handlers can be added for business conflicts and validation errors:

```java
@ExceptionHandler(OrderAlreadyShippedException.class)
public ResponseEntity<ProblemDetail> handleAlreadyShipped(
        OrderAlreadyShippedException exception,
        HttpServletRequest request) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "The order has already been shipped and cannot be cancelled."
    );
    problem.setType(URI.create(
            "https://api.example.com/problems/order-already-shipped"
    ));
    problem.setTitle("Cannot cancel order");
    problem.setInstance(URI.create(request.getRequestURI()));
    problem.setProperty("code", "ORDER_ALREADY_SHIPPED");

    return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
}

@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> handleInvalidRequest(
        MethodArgumentNotValidException exception,
        HttpServletRequest request) {

    List<Map<String, String>> errors =
            exception.getBindingResult().getFieldErrors().stream()
                    .map(error -> Map.of(
                            "field", error.getField(),
                            "code", "INVALID_VALUE"
                    ))
                    .toList();

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "One or more data fields are invalid."
    );
    problem.setType(URI.create(
            "https://api.example.com/problems/invalid-request"
    ));
    problem.setTitle("Invalid request data");
    problem.setInstance(URI.create(request.getRequestURI()));
    problem.setProperty("code", "VALIDATION_FAILED");
    problem.setProperty("errors", errors);

    return ResponseEntity.badRequest().body(problem);
}
```

This code illustrates the core idea; specific imports, configurations, and exception types depend on the project. If a property name in the DTO differs from the public JSON field name, map it to the API field name before returning. Do not mechanically send `rejectedValue` or raw validation messages, as they may contain user data or internal details. If you want to return per-field messages, use content intentionally designed and controlled for the API.

### Handling Unexpected Errors

A catch-all handler acts as the final safety net. It logs the full exception on the server side and returns safe content:

```java
@ExceptionHandler(Exception.class)
public ResponseEntity<ProblemDetail> handleUnexpected(
        Exception exception,
        HttpServletRequest request) {

    String errorId = UUID.randomUUID().toString();

    log.error("Unhandled API error, errorId={}", errorId, exception);

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "An error occurred. Please try again later."
    );
    problem.setType(URI.create(
            "https://api.example.com/problems/internal-error"
    ));
    problem.setTitle("Server error");
    problem.setInstance(URI.create(request.getRequestURI()));
    problem.setProperty("code", "INTERNAL_ERROR");
    problem.setProperty("errorId", errorId);

    return ResponseEntity.internalServerError().body(problem);
}
```

The client receives `errorId` to provide when contacting support; the operations team can find the corresponding log entry. If the system already uses a correlation ID or trace ID, that centrally managed reference ID can be used instead of generating a separate one. Public reference IDs must never contain tokens, personal information, or sensitive data.

Do not let the catch-all handler mask known errors. Business errors, validation errors, and transient dependency errors must be handled first by specific handlers so they produce accurate status codes and error codes. Only unrecognized errors should reach the `500` response.

### Note on Authentication and Authorization

Not every HTTP error passes through `@RestControllerAdvice`. Spring Security typically handles errors in the filter chain before a request reaches the controller. Therefore:

- `AuthenticationEntryPoint` typically produces a `401 Unauthorized` response when unauthenticated or when credentials are invalid.
- `AccessDeniedHandler` typically produces a `403 Forbidden` response when the caller is authenticated but lacks permission.

These two extension points also need to follow the same public API error contract, such as the same Problem Details structure and stable error codes. If you only standardize errors inside controller advice, clients may receive two different error formats from the same API.

## 6. Information That Should Not Appear in Responses

Response messages must help callers take action without disclosing details that could assist probing or attacking the system.

| Should Not Be Returned | Can Be Returned Instead |
|---|---|
| Stack traces or exception class names | Public error code and generic message |
| SQL, table names, constraint names, queries | Business description such as "order code already exists" when the cause is confirmed |
| Server addresses, internal hostnames, file paths | Description that a dependency is temporarily unavailable |
| Tokens, passwords, auth headers, or sensitive data | Error reference ID for server-side log lookup |
| Raw exception messages from libraries | Message tailored specifically for the API contract |

Practical guidelines:

- Do not use `exception.getMessage()` as the default `detail`. Messages can contain SQL, table names, input data, or library details.
- Do not return stack traces in production environments. Stack traces and root causes must be logged server-side with appropriate access controls.
- Do not log the entire request body when data may contain passwords, tokens, or personal information. Filter and limit logged data.
- Do not use error messages to confirm the existence of sensitive resources if security policy requires concealing that information.
- Do not let public error codes depend on exception names, package names, or database-specific error codes.

"Not exposing infrastructure details" does not mean giving vague answers for every error. If a user can fix a data field, the response should clearly identify that field and the violation type. If an operation is invalid due to order state, the response should explain the relevant state. Only internal details unnecessary to the caller should stay on the server side.

## 7. Testing the Error Contract

Tests need to verify both what is returned and what is forbidden from appearing. Key scenarios to test include:

| Scenario | What to Verify |
|---|---|
| Order does not exist | HTTP 404, `code=ORDER_NOT_FOUND`, safe message |
| Cannot cancel due to shipped state | HTTP 409 and stable business error code |
| Request missing required field | HTTP 400 and field error list matching contract |
| Database or dependent service temporarily unavailable | Agreed status, no SQL or internal host in body |
| Unexpected exception | HTTP 500, generic message, and reference ID |
| Unauthenticated or unauthorized | HTTP 401/403 with accurate semantics, same public error format |

With Spring MVC, `@WebMvcTest` and `MockMvc` can call an endpoint and assert status, content type, and JSON fields. Example test for a not-found error:

```java
mockMvc.perform(get("/api/orders/{id}", "missing-id"))
        .andExpect(status().isNotFound())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON
        ))
        .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"))
        .andExpect(jsonPath("$.status").value(404))
        .andExpect(jsonPath("$.detail").value(
                "The requested order was not found."
        ));
```

Beyond confirming the right response, test that the body contains no internal exception names, SQL, stack traces, or secrets. For infrastructure errors, a fake adapter can simulate a recognized error and verify the mapper returns the proper contract. Integration tests remain necessary to verify that the adapter actually translates errors from the persistence library into the expected application error types.

When the API contract changes, check whether error codes, status codes, extension fields, and messages remain compatible with existing clients. Clients should rely on stable error codes and status codes, not on exact wording that may change across languages.

## 8. How to Apply This in a Project

When adding a new error type, follow this sequence:

1. Determine the error's meaning for the use case: input error, business rule, not found, conflict, or technical failure.
2. Choose an appropriate internal representation in the business or application layer. Do not introduce HTTP types or framework exceptions into the business model.
3. If the error originates from infrastructure, translate recognized technical details into a meaningful error at the adapter or integration boundary.
4. Define the public error code, HTTP status, title, and safe message.
5. Add a handler in the presentation layer or corresponding security handling point.
6. Write tests to verify the contract and ensure no internal information leaks.

There is no need to build an elaborate exception hierarchy for every situation. Some applications may use explicit result types instead of exceptions for predictable business errors. Whichever approach you choose, the presentation layer still needs a centralized place to convert those outcomes into the communication contract.

A solid design preserves three things: inner layers express errors in the application's language; the presentation layer decides how to represent errors for the external protocol; infrastructure details and full causes are stored on the server side for operations. As a result, the API can keep responses stable and safe as internal implementations evolve.
