# Error Responses in MVC

A REST API needs a stable error contract just like its success response contract. When a request is malformed, a resource does not exist, business state conflicts, or the server encounters an issue, the client must receive an appropriate HTTP status along with structured explanatory content. In Spring MVC, errors can be handled centrally using `@RestControllerAdvice`, `@ExceptionHandler`, and `ResponseEntityExceptionHandler`.

Spring Framework supports `ProblemDetail` and `ErrorResponse` to implement Problem Details per RFC 9457. `ProblemDetail` describes the error type, title, detail, status, and the URI of the error occurrence. Extension fields such as business error codes, validation violation lists, or correlation IDs help clients handle errors more specifically. For APIs using Spring HATEOAS, clearly define whether error representations are HAL or Problem Details; do not assume every error body automatically includes `_links`.

## Why is a consistent error contract needed?

If every controller returns errors in a different structure, clients have to write multiple branches to parse responses. For example, one endpoint returns `{ "message": "not found" }`, another returns `{ "error": "ORDER_MISSING" }`, and a third returns an HTML error page. That makes it difficult for clients to reuse error-handling logic.

A good error contract should:

- Use HTTP status codes that accurately reflect the outcome category.
- Have a consistent body structure across endpoints.
- Provide stable error codes so clients can branch reliably.
- Retain sufficient detail for users to fix requests or contact support.
- Never expose stack traces, SQL, tokens, credentials, or sensitive data.
- Maintain compatibility when adding extension fields.

For example, when a client submits an order in a state that is not permitted to transition, the server can return `409 Conflict` with the code `ORDER_STATE_CONFLICT`. The client can display an appropriate message without having to parse the human-readable text in the `detail` field.

## Problem Details per RFC 9457

RFC 9457 defines a standard format for representing HTTP errors using media type `application/problem+json` or `application/problem+xml`. For JSON, a problem document has standard members:

| Member | Meaning |
| --- | --- |
| `type` | URI identifying the problem type; if omitted, `about:blank` is typically used. |
| `title` | Short summary of the problem type. |
| `status` | HTTP status of this error occurrence. |
| `detail` | Specific explanation for this error occurrence. |
| `instance` | URI identifying the specific error occurrence. |

Example response when an order is not found:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order was not found.",
  "instance": "/api/orders/8c5c2c5d-12c1-4f1c-9db4-43c8a15a9f10",
  "code": "ORDER_NOT_FOUND"
}
```

`code` is an API-defined extension member, not a standard RFC member. Extensions can be added to describe validation errors, correlation IDs, or support information. Clients should use `type` or `code` to identify errors; they should not parse the `detail` string because that content is meant for humans and may vary by locale.

The URI in `type` identifies the error category, whereas `instance` identifies the specific error occurrence. These two URIs do not serve the same purpose. An `order-not-found` error type can occur across many requests, each with a different `instance`.

## ProblemDetail in Spring Framework

Spring Framework provides `org.springframework.http.ProblemDetail` starting in Spring Framework 6.0. You can create a problem document using factory methods:

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.NOT_FOUND,
        "The requested order was not found.");

problem.setType(URI.create(
        "https://api.example.com/problems/order-not-found"));
problem.setTitle("Order not found");
problem.setInstance(URI.create("/api/orders/8c5c2c5d-12c1-4f1c-9db4-43c8a15a9f10"));
problem.setProperty("code", "ORDER_NOT_FOUND");
```

Key methods:

- `forStatus(...)` creates a problem with a given status.
- `forStatusAndDetail(...)` creates a problem with a status and detail.
- `setType(...)`, `setTitle(...)`, `setInstance(...)` set the standard members.
- `setProperty(...)` adds extension members.

Spring MVC recognizes `ProblemDetail` as an error response and can serialize it as `application/problem+json`. The HTTP status is taken from the problem's status. If the application needs finer control over headers or status, it can return `ResponseEntity<ProblemDetail>`.

## Handling business exceptions with @RestControllerAdvice

`@RestControllerAdvice` allows handling exceptions thrown from multiple controllers in a single place. `@ExceptionHandler` maps an exception type to an appropriate response.

First, define a business exception:

```java
import java.util.UUID;

public class OrderNotFoundException extends RuntimeException {

    private final UUID orderId;

    public OrderNotFoundException(UUID orderId) {
        super("Order not found: " + orderId);
        this.orderId = orderId;
    }

    public UUID getOrderId() {
        return orderId;
    }
}
```

Advice converting the exception into Problem Details:

```java
import java.net.URI;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ProblemDetail handleOrderNotFound(
            OrderNotFoundException ex,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found.");

        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_NOT_FOUND");
        problem.setProperty("orderId", ex.getOrderId());

        return problem;
    }
}
```

When the service throws `OrderNotFoundException`, the advice produces a `404` response with a problem type and stable error code. The `orderId` field should only be included if exposing that ID complies with the API's data policy.

There is no need to catch every exception in each controller. Let business exceptions propagate to the advice layer while keeping transaction handling and logging rules in the appropriate layer. Avoid returning `ex.getMessage()` directly to clients if the message could contain internal details.

## ResponseEntityExceptionHandler for Spring MVC errors

Spring MVC has many standard exceptions such as JSON parsing errors, missing parameters, unsupported HTTP methods, validation failures, or incompatible media types. `ResponseEntityExceptionHandler` provides centralized handling for this group of MVC errors and can return Problem Details.

You can extend this class to customize validation responses:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.net.URI;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class MvcProblemHandler extends ResponseEntityExceptionHandler {

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                status,
                "Request data is invalid.");

        problem.setType(URI.create(
                "https://api.example.com/problems/validation-failed"));
        problem.setTitle("Validation failed");
        problem.setProperty("code", "VALIDATION_FAILED");

        List<Map<String, String>> violations = ex.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> Map.of(
                        "field", error.getField(),
                        "message", Objects.toString(
                                error.getDefaultMessage(), "Invalid value.")))
                .toList();

        problem.setProperty("violations", violations);

        return handleExceptionInternal(
                ex, problem, headers, status, request);
    }
}
```

`handleMethodArgumentNotValid(...)` is invoked when data annotated with `@Valid` or `@Validated` fails Bean Validation while binding the request body. Calling `handleExceptionInternal(...)` preserves the standard `ResponseEntityExceptionHandler` flow, including headers and status.

When extending `ResponseEntityExceptionHandler`, do not declare another catch-all handler for the same exceptions handled by the superclass unless intentional. You can add `@ExceptionHandler` methods for custom business exceptions in the same advice, provided there are no ambiguous mappings.

### Exception handling order

An `@ExceptionHandler` placed directly inside a controller takes precedence for exceptions thrown by that controller. Only if no matching local handler exists does Spring consult global `@ControllerAdvice`/`@RestControllerAdvice` beans. When an application has multiple advice classes, `@Order` can specify precedence. Avoid declaring multiple handlers catching the same exception type with unclear ordering.

### Boundary with Spring Security

Not all HTTP errors pass through Spring MVC. Spring Security typically handles authentication and authorization in the filter chain before requests reach a controller. Consequently, `@RestControllerAdvice` does not necessarily receive `401` or `403` errors produced by security filters. If you want the same Problem Details contract for those errors, configure `AuthenticationEntryPoint` and `AccessDeniedHandler` to write Problem Details responses at the Security layer. Likewise, errors from the servlet container or gateway occurring outside DispatcherServlet must be handled at their respective layers.

## Validation errors from request bodies

Input DTOs can use Jakarta Bean Validation to declare constraints:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
        @NotBlank String customerId,
        @Positive int quantity,
        @Size(max = 250) String note
) {
}
```

Controller triggering validation:

```java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping("/api/orders")
ResponseEntity<?> create(@Valid @RequestBody CreateOrderRequest request) {
    return ResponseEntity.ok(orderService.create(request));
}
```

If `quantity` is non-positive or `customerId` is blank, Spring MVC throws a validation exception and the advice returns Problem Details. Example body:

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "detail": "Request data is invalid.",
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "field": "quantity",
      "message": "must be greater than 0"
    }
  ]
}
```

`violations` is an API-defined extension. Standardize field naming, error structure, and how nested errors are represented so clients can attach errors to forms. Do not expose the raw `BindingResult` or internal exception objects in the response.

Depending on parameter types and Spring version, validation errors may come from `MethodArgumentNotValidException`, `HandlerMethodValidationException`, or `ConstraintViolationException`. If the API uses method validation for query/path parameters, check and handle the corresponding exception types rather than handling only request body errors.

## Distinguishing syntax, validation, and business errors

Errors can occur at several stages:

| Stage | Example | Common HTTP status |
| --- | --- | --- |
| Reading request | Malformed JSON syntax, body cannot deserialize | `400 Bad Request` |
| Binding parameters | Malformed UUID or date-time format | `400 Bad Request` |
| Bean Validation | Negative `quantity`, blank required field | `400 Bad Request` per common Spring MVC convention |
| Business rule checks | Transitioning an order from a disallowed state | `409 Conflict` or contract-appropriate status |
| Non-existent resource | No order with the submitted ID | `404 Not Found` |
| Authentication/authorization | Unauthenticated or insufficient permissions | `401 Unauthorized` / `403 Forbidden` |

Not every error is a validation error. For example, `quantity = 2` may pass Bean Validation yet violate stock limits. That is a business error and needs its own error code such as `INSUFFICIENT_STOCK`.

`422 Unprocessable Content` may be chosen for syntactically valid content that cannot be processed under application rules; however, use it consistently and document it rather than changing status codes arbitrarily across endpoints.

## ErrorResponse and ErrorResponseException

Spring Framework provides `ErrorResponse` as an abstraction for HTTP errors. This interface describes status, headers, and a `ProblemDetail` body. `ErrorResponseException` is an exception that can directly carry this information.

Example of a domain exception extending `ErrorResponseException`:

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.ErrorResponseException;

public class OrderConflictException extends ErrorResponseException {

    public OrderConflictException(String currentStatus) {
        super(
                HttpStatus.CONFLICT,
                ProblemDetail.forStatusAndDetail(
                        HttpStatus.CONFLICT,
                        "The order cannot transition to the requested status."),
                null);

        getBody().setType(URI.create(
                "https://api.example.com/problems/order-state-conflict"));
        getBody().setTitle("Order state conflict");
        getBody().setProperty("code", "ORDER_STATE_CONFLICT");
        getBody().setProperty("currentStatus", currentStatus);
    }
}
```

When an exception implements `ErrorResponse`, Spring MVC can use its status, headers, and body in the error handling mechanism. This works well when an exception type always carries the same HTTP semantics. For exceptions requiring context-dependent mapping, `@RestControllerAdvice` remains the flexible place to translate them.

## Choosing meaningful HTTP statuses

Problem Details does not replace HTTP status codes. The status remains the primary signal for intermediaries and clients to understand a request's outcome.

| Status | When commonly used |
| --- | --- |
| `400` | Invalid request, malformed body or parameter. |
| `401` | Missing or invalid authentication credentials. |
| `403` | Authenticated, but lacking permission to perform the action. |
| `404` | Resource does not exist or is not exposed to the caller. |
| `405` | HTTP method is not supported by the endpoint. |
| `409` | Conflict with the current state of the resource. |
| `412` | Precondition in request headers such as `If-Match` is not met. |
| `415` | Request body uses an unsupported media type. |
| `429` | Client sent too many requests within the allowed window. |
| `500` | Unexpected server-side error. |
| `503` | Service is temporarily unavailable. |

Do not return `200 OK` with a body `{ "success": false }` for a request that failed at the HTTP level when an error status is more appropriate. Doing so prevents caches, monitoring, retry policies, and clients from recognizing the true outcome.

## Content negotiation for error responses

An error response is also an HTTP representation. With Problem Details, the media type is `application/problem+json`. Clients should accept the error media type alongside the success media types provided by the API:

```http
Accept: application/hal+json, application/problem+json
```

Success responses can be HAL; error responses can be Problem Details. The two bodies serve different purposes and can use different media types. If a client only accepts `application/hal+json`, decide and document how the server behaves when returning an `application/problem+json` error body.

In Spring MVC, `ProblemDetail` is supported by Spring's HTTP message conversion mechanism. Test the actual `Content-Type` in your application configuration, especially when custom converters, content negotiation strategies, or other advice beans are present.

## Combining error responses with Spring HATEOAS

Spring HATEOAS helps clients discover resources and actions via links. However, Problem Details per RFC 9457 is not HAL and does not automatically contain `_links` or `_embedded`. Two goals should be kept distinct:

- Problem Details standardizes how HTTP errors are described.
- HAL standardizes how links and embedded resources are represented.

A Problem Detail can contain extension members per the API contract, such as `code`, `violations`, `traceId`, or a `support` object. If you want to provide recovery links in Problem Details, define a clear extension schema and ensure clients understand it. Do not drop a `_links` object into `application/problem+json` assuming every client will parse it as HAL.

If the API requires a full hypermedia error representation, you can define a dedicated error model extending `RepresentationModel` and return it under the HAL media type. In that case, clearly document the error structure and links like `support`, `retry`, or `order`, while maintaining appropriate HTTP status codes. Only use this approach when clients genuinely need to navigate from error representations; for most validation or malformed-request errors, simple Problem Details is sufficient.

Example Problem Details with an extension providing support info:

```json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order cannot be canceled in its current status.",
  "code": "ORDER_STATE_CONFLICT",
  "support": {
    "href": "https://support.example.com/orders",
    "rel": "help"
  }
}
```

`support` is an API-defined extension, not a standard link structure of RFC 9457 or HAL. If used, document how clients should read it in the API documentation.

## Correlation ID and logging

When an error occurs, clients need an identifier to share with operations teams without sending stack traces. You can add a correlation ID or trace ID to the response:

```json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "An error occurred. Please try again later.",
  "code": "INTERNAL_ERROR",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Trace IDs should be generated or verified by trusted tracing infrastructure and logged alongside server logs. Do not include stack traces or raw exception messages in production responses. If the system uses `traceparent`, preserve correlation across services and only expose identifiers aligned with operational policy.

## Security when building error bodies

An error response is data sent across the server boundary. Never return:

- Stack traces, internal class names, or server file paths.
- SQL statements, connection strings, or sensitive table names.
- Tokens, session IDs, secrets, or authentication headers.
- Personal data unnecessary to explain the error.
- Unfiltered exception messages from third-party libraries.

For `404` errors, some systems intentionally return the same response for "does not exist" and "not authorized to know the resource exists" to prevent data leakage. Keep behavior consistent with the API's authorization policy.

## Testing Problem Details with MockMvc

Tests should verify the status, media type, and key members:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderErrorResponseTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsProblemDetailWhenOrderDoesNotExist() throws Exception {
        mockMvc.perform(get("/api/orders/{id}",
                        "8c5c2c5d-12c1-4f1c-9db4-43c8a15a9f10")
                        .accept(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.type")
                        .value("https://api.example.com/problems/order-not-found"))
                .andExpect(jsonPath("$.status").value(404))
                .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
    }
}
```

Test fixtures must ensure the ID in the test does not exist. For validation, send an invalid body and assert `400`, `code=VALIDATION_FAILED`, and `violations`. For conflict errors, assert `409` and the corresponding domain code. If the application supports multiple media types, test both HAL success responses and Problem Details error responses to protect content negotiation.

## Common mistakes

| Issue | Consequence | Fix |
| --- | --- | --- |
| Each controller returns a different error JSON | Clients must write multiple parsers and handling branches. | Standardize using ProblemDetail and centralized advice. |
| Returning `200` for business errors | HTTP clients and monitoring interpret the request as successful. | Use appropriate status codes such as 404 or 409. |
| Putting raw exception messages in `detail` | Can leak internal information. | Use safe messages and stable error codes. |
| Clients parsing `detail` content | Logic becomes coupled to language and phrasing. | Use `type` or a `code` extension. |
| Only handling `MethodArgumentNotValidException` | Misses method validation or other binding errors. | Handle exceptions appropriate for the Spring version and input type. |
| Treating ProblemDetail as HAL | Clients look for `_links` when the response lacks HAL structure. | Distinguish `application/problem+json` from `application/hal+json`. |
| Exposing recovery links without documenting schema | Clients do not know how to read the extension. | Define an extension contract or use a dedicated HAL error model. |
| Returning stack traces in production | Leaks implementation details and security info. | Log internally and return safe details with a trace ID. |

## Design principles

- Use HTTP status codes to express request outcomes.
- Standardize error bodies using Problem Details per RFC 9457.
- Use Spring Framework's `ProblemDetail`, `ErrorResponse`, and `ErrorResponseException`.
- Use `@RestControllerAdvice` for domain errors and `ResponseEntityExceptionHandler` for standard MVC errors.
- Define stable `type` and `code` extensions; do not force clients to parse `detail`.
- Represent validation violations with a consistent structure.
- Distinguish Problem Details from HAL; only add hypermedia when the contract clearly requires it.
- Keep error bodies safe without exposing stack traces or internal data.
- Test status, media type, problem type, and extension members.

Error responses in Spring MVC should help clients understand failures through HTTP status codes and a consistent representation. `ProblemDetail` along with `@RestControllerAdvice` and `ResponseEntityExceptionHandler` provide the foundation for standardizing errors; Spring HATEOAS can add navigation capabilities when the contract requires it, provided the media type and extension structure are clearly published. With stable error codes, safe details, and tests covering key scenarios, clients can handle errors without depending on server implementation details.
