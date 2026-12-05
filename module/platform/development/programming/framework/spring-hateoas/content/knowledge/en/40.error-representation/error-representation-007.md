# Problem Details

When an API returns an error, the client needs to know why the request failed and how to proceed next. Returning only a status code like `400`, `404`, or `409` is often not enough to distinguish business errors. Having each endpoint invent its own error structure also forces clients to write separate parsers.

**Problem Details for HTTP APIs**, standardized in RFC 9457, provides a common structure for HTTP error payloads. Spring Framework supports this standard via `ProblemDetail`, `ErrorResponse`, `ErrorResponseException`, and `ResponseEntityExceptionHandler`. For Spring HATEOAS APIs, Problem Details helps unify how errors are described across resource endpoints, actions, and hypermedia workflows.

This lesson belongs to the **Error representation** chapter in the **SPRING_HATEOAS** module, focusing on the standard fields of Problem Details, producing `application/problem+json` responses, extending error payloads, centralizing exception handling, representing validation errors, protecting sensitive information, and testing with `MockMvc`.

After this lesson, you will be able to:

- Explain the purpose of RFC 9457 and the Problem Details structure.
- Distinguish `type`, `title`, `status`, `detail`, and `instance`.
- Create `ProblemDetail` using Spring Framework.
- Extend problem responses with extension properties.
- Use `ErrorResponse` and `ErrorResponseException`.
- Build a `@RestControllerAdvice` with `ResponseEntityExceptionHandler`.
- Standardize validation errors and business errors.
- Handle authentication/authorization errors in the security filter chain.
- Combine Problem Details with HATEOAS APIs without mixing up media types.
- Test status, content type, problem type, and extension fields.

## 1. Why Do We Need Problem Details?

Suppose an API has multiple kinds of errors:

- A request sends invalid JSON.
- An order does not exist.
- An order has already shipped and cannot be canceled.
- A user lacks permission to approve.
- A field fails validation.

If every error has its own ad-hoc structure, clients have to handle many response shapes:

```json
{ "error": "ORDER_NOT_FOUND", "message": "Order not found" }
```

```json
{ "success": false, "reason": "INVALID_INPUT", "errors": [] }
```

```json
{ "code": 409, "description": "Order cannot be cancelled" }
```

RFC 9457 unifies a structure usable across HTTP APIs. Clients can read the standard fields, then inspect `type` or extension fields to distinguish specific business errors.

Problem Details does not replace HTTP status codes. The status still expresses the outcome at the HTTP layer; the body adds machine-readable data and details helping users or developers understand the issue.

## 2. RFC 9457 and application/problem+json

RFC 9457 defines the Problem Details format for HTTP APIs and supersedes RFC 7807. Its corresponding JSON media type is:

```http
Content-Type: application/problem+json
```

Example response:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "Order with ID 42 was not found.",
  "instance": "/orders/42"
}
```

The client does not need to know which Java exception occurred. It can check the HTTP status, read `type` to identify the problem category, and use `detail` to show an appropriate message.

`application/problem+json` is the media type for error representations. It differs from `application/hal+json`, which describes resource representations containing `_links` and `_embedded`.

## 3. Five Standard Fields of Problem Details

RFC 9457 defines five standard members:

| Field | Type | Meaning |
|---|---|---|
| `type` | URI reference | Identifies the problem type. If omitted, defaults to `about:blank`. |
| `title` | String | Short summary of the problem type; normally stable across occurrences unless localized. |
| `status` | Number | HTTP status code associated with the problem. This is advisory in the body; the actual HTTP response status is authoritative. |
| `detail` | String | Specific explanation for this error occurrence, helping clients understand or fix the issue. |
| `instance` | URI reference | Identifies the specific occurrence of the problem. |

It is not mandatory to include all five fields in every response. Provide the fields that are meaningful and ensure body `status` matches the actual HTTP status.

`detail` is not a place for stack traces or internal exception messages. `instance` does not necessarily have to be the URL of the failing resource; it identifies the problem occurrence and may be the request URI path or a dedicated incident identifier URI.

## 4. Understanding type and about:blank

`type` identifies the problem category. When omitted, RFC 9457 treats `type` as `about:blank`, meaning the problem carries no additional semantics beyond the HTTP status.

For business errors, use a stable URI for each problem category:

```text
https://api.example.com/problems/order-not-found
https://api.example.com/problems/order-cannot-be-cancelled
https://api.example.com/problems/validation-error
```

The `type` URI can point to a documentation page explaining the problem. If the URI is dereferenceable, that page should describe its meaning, triggering conditions, resolution steps, and related extension fields.

Do not use exception class names like `com.example.OrderNotFoundException` as a public `type`. Classes may be renamed or moved across packages without changing API semantics. The `type` URI should be stable and independent of implementation.

When `type` is `about:blank`, `title` should match the standard description of the HTTP status. For custom types, `title` describes that problem type and should not vary per occurrence.

## 5. Distinguishing title, detail, and instance

These three fields serve different purposes:

| Field | Example | Usage |
|---|---|---|
| `title` | `Order cannot be cancelled` | Summarizes the error category; may be localized. |
| `detail` | `Order 42 has already been shipped and cannot be canceled.` | Explains the specific situation and suggests remediation if appropriate. |
| `instance` | `/orders/42/cancellation` | Identifies the occurrence tied to the failed request. |

If a request ID or trace ID is available, you can publish an extension field such as `requestId` for users to share with support. Do not confuse `requestId` with `instance`: one request might produce multiple problem occurrences, whereas `instance` identifies the problem occurrence per the API contract.

## 6. Creating ProblemDetail with Spring Framework

Spring Framework 6 and later provides `org.springframework.http.ProblemDetail`. You can create an instance via the `forStatus(...)` or `forStatusAndDetail(...)` factory methods:

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.NOT_FOUND,
        "Order with ID 42 was not found.");

problem.setType(URI.create(
        "https://api.example.com/problems/order-not-found"));
problem.setTitle("Order not found");
problem.setInstance(URI.create("/orders/42"));
```

`forStatusAndDetail(...)` initializes the problem with a status and detail. Setters let you define `type`, `title`, and `instance`. When returning `ProblemDetail` from a controller or exception handler, Spring MVC uses the problem's status as the HTTP status and selects the corresponding problem media type when content negotiation matches.

Example endpoint returning directly:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/orders/{id}")
OrderResponse one(@PathVariable Long id) {
    return orderService.findResponseById(id);
}
```

When an error occurs, the controller does not need to manually assemble an ad-hoc JSON error response; the exception handler can convert the exception into a uniform `ProblemDetail`.

## 7. Adding Extension Properties

RFC 9457 allows adding extension members to supply API-specific information. For example, a validation problem can add a list of field errors:

```java
import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST,
        "One or more fields are invalid.");

problem.setType(URI.create(
        "https://api.example.com/problems/validation-error"));
problem.setTitle("Request validation failed");
problem.setProperty("code", "VALIDATION_ERROR");
problem.setProperty("errors", List.of(
        Map.of(
                "pointer", "/email",
                "detail", "Must be a valid email address."),
        Map.of(
                "pointer", "/quantity",
                "detail", "Value must be greater than 0.")));
```

With Jackson, Spring registers `ProblemDetailJacksonMixin` so the `properties` map is serialized as top-level JSON properties. The response looks like:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "code": "VALIDATION_ERROR",
  "errors": [
    {
      "pointer": "/email",
      "detail": "Must be a valid email address."
    },
    {
      "pointer": "/quantity",
      "detail": "Value must be greater than 0."
    }
  ]
}
```

The `properties` map does not appear as a nested object named `properties`; extensions are flattened to the top level. Name extensions clearly, document the schema, and avoid colliding with the five standard fields.

## 8. Designing Stable Extension Fields

Extension fields are part of the API contract. Standardize schemas across endpoints:

| Extension | Meaning | Rule |
|---|---|---|
| `code` | Stable error code for clients | Do not use localized messages as codes. |
| `requestId` | Identifier for log lookup or support | Must not contain tokens or secret identifiers. |
| `errors` | List of validation errors | Use a consistent structure such as `pointer`, `code`, `detail`. |
| `retryAfterSeconds` | Suggested wait time before retrying | Only provide when the server can determine a reasonable duration. |

Clients should rely on `type`, `code`, and documented extensions for logic. Do not parse the `detail` string to infer the error type, because `detail` may be localized or reworded.

Do not place entire exception objects, entities, or request bodies into extensions. Extensions should only contain data useful to clients and safe to expose publicly.

## 9. ProblemDetail and ErrorResponse

Spring provides abstractions with distinct responsibilities:

| Type | Role |
|---|---|
| `ProblemDetail` | RFC 9457 body: `type`, `title`, `status`, `detail`, `instance`, and extension properties. |
| `ErrorResponse` | Complete error response contract: HTTP status, headers, and `ProblemDetail` body. |
| `ErrorResponseException` | Base implementation allowing exceptions to carry status, headers, and a problem body. |
| `ResponseEntityExceptionHandler` | Base class for `@ControllerAdvice`, handling Spring MVC exceptions and producing problem responses. |

Built-in Spring MVC exceptions implement `ErrorResponse`. Consequently, errors such as unsupported methods, unsupported media types, unreadable request bodies, or validation failures can all be represented in the same format.

`ProblemDetail` focuses on the body. `ErrorResponse` also carries the headers and status needed for the HTTP response, enabling exceptions to self-describe how they map to responses.

## 10. Throwing ErrorResponseException for Business Errors

`ErrorResponseException` is a runtime exception that can be used directly or subclassed into business exceptions:

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.ErrorResponseException;

public class OrderNotFoundException extends ErrorResponseException {

    public OrderNotFoundException(Long orderId) {
        super(HttpStatus.NOT_FOUND, createProblem(orderId), null);
    }

    private static ProblemDetail createProblem(Long orderId) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "Order with ID " + orderId + " was not found.");

        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");
        problem.setProperty("orderId", orderId);

        return problem;
    }
}
```

When a service throws `OrderNotFoundException`, Spring MVC can use its `ErrorResponse` details to build a problem response without requiring a dedicated handler just for that exception.

The status passed to the constructor must match the status of `ProblemDetail`. Never let an exception declare `404` for the HTTP response while its body states `status: 400`.

## 11. Centralizing Exception Handling with ResponseEntityExceptionHandler

`ResponseEntityExceptionHandler` is a convenient base class for REST APIs using Spring MVC. You can extend it inside a `@RestControllerAdvice` to handle business exceptions while preserving built-in MVC exception handling:

```java
import java.net.URI;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@RestControllerAdvice
class ApiExceptionHandler extends ResponseEntityExceptionHandler {

    @ExceptionHandler(OrderCannotBeCancelledException.class)
    ProblemDetail handleOrderCannotBeCancelled(
            OrderCannotBeCancelledException ex,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The order cannot be canceled in its current state.");

        problem.setType(URI.create(
                "https://api.example.com/problems/order-cannot-be-cancelled"));
        problem.setTitle("Order cannot be cancelled");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_CANNOT_BE_CANCELLED");

        return problem;
    }
}
```

This example uses `409 Conflict` because the request is syntactically valid but conflicts with the resource's current state. `instance` is explicitly set from the request path so the response does not depend on default behavior that may vary across Spring versions.

The base class continues to handle the MVC exceptions it supports. For custom business exceptions, add `@ExceptionHandler` methods returning `ProblemDetail` or `ResponseEntity<ProblemDetail>`.

## 12. Enabling Problem Details for MVC Exceptions in Spring Boot

In Spring Boot versions supporting this property, you can enable Problem Details for built-in MVC exceptions with:

```properties
spring.mvc.problemdetails.enabled=true
```

Spring Boot will configure a `ResponseEntityExceptionHandler` to handle common MVC exceptions per RFC 9457. This gives errors such as `400`, `404`, `405`, or `415` a uniform problem structure.

If the application needs to customize a specific MVC exception while Boot has already registered its default handler, check the `@ControllerAdvice` ordering. Boot's auto-configured handler has order `0`; custom advice needs higher precedence if it should receive exceptions first. Avoid accidentally creating two handlers for the same exception without controlling their order.

If you already extend `ResponseEntityExceptionHandler` yourself, you do not need another handler just to enable the same built-in MVC exception handling.

## 13. Handling Validation Errors

With Bean Validation, Spring MVC can throw `MethodArgumentNotValidException` when a request body violates constraints. `ResponseEntityExceptionHandler` already handles this exception and builds a `ProblemDetail`.

Example request DTO:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record CreateOrderRequest(
        @NotBlank String customerName,
        @Email String email,
        @Min(1) int quantity) {
}
```

Controller:

```java
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping("/orders")
OrderResponse create(
        @Valid @RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
```

If validation fails, the API should return `400 Bad Request` with `application/problem+json` and an `errors` extension describing each field. For example:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "errors": [
    {
      "pointer": "/email",
      "code": "Email",
      "detail": "Must be a valid email address."
    },
    {
      "pointer": "/quantity",
      "code": "Min",
      "detail": "Value must be greater than or equal to 1."
    }
  ]
}
```

RFC 9457 does not impose a fixed schema for the `errors` extension. The application must document this structure, including whether `pointer` uses JSON Pointer or simple field names. Never return sensitive input values in validation errors.

## 14. Customizing Validation Errors in Advice

If a consistent extension schema is needed, override `handleMethodArgumentNotValid(...)` on `ResponseEntityExceptionHandler`. Example using the Spring Framework 6.2 signature:

```java
import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.context.request.WebRequest;

@Override
protected ResponseEntity<Object> handleMethodArgumentNotValid(
        MethodArgumentNotValidException ex,
        HttpHeaders headers,
        HttpStatusCode status,
        WebRequest request) {

    List<Map<String, String>> errors = ex.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                    "pointer", "/" + error.getField().replace(".", "/"),
                    "code", error.getCode() == null ? "InvalidValue" : error.getCode(),
                    "detail", error.getDefaultMessage() == null
                            ? "Invalid value."
                            : error.getDefaultMessage()))
            .toList();

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            status,
            "One or more fields are invalid.");
    problem.setType(URI.create(
            "https://api.example.com/problems/validation-error"));
    problem.setTitle("Request validation failed");
    problem.setProperty("code", "VALIDATION_ERROR");
    problem.setProperty("errors", errors);

    return handleExceptionInternal(ex, problem, headers, status, request);
}
```

The snippet above uses the Spring Framework 6.2 API signature. When using another version, verify the override signature in the corresponding Javadoc. The field path mapping shown is illustrative; for strict JSON Pointer compliance, escape `~` as `~0` and `/` as `~1` within each token.

Calling `handleExceptionInternal(...)` routes the response through the base class's common handling mechanism, preserving the status and headers determined by Spring MVC.

## 15. Distinguishing HTTP Errors and Business Errors

Problem Details does not mean every error returns `400`. Choose the HTTP status that accurately reflects the error category:

| Situation | Common Status | Suggested Problem Type |
|---|---:|---|
| Malformed JSON or invalid fields | `400 Bad Request` | `/problems/validation-error` |
| Unauthenticated | `401 Unauthorized` | `/problems/authentication-required` |
| Authenticated but lacking permission | `403 Forbidden` | `/problems/access-denied` |
| Resource does not exist | `404 Not Found` | `/problems/order-not-found` |
| Unsupported HTTP method | `405 Method Not Allowed` | `about:blank` or custom type |
| Unsupported request media type | `415 Unsupported Media Type` | `about:blank` or custom type |
| Conflict with current state | `409 Conflict` | `/problems/order-cannot-be-cancelled` |
| Too many requests | `429 Too Many Requests` | `/problems/rate-limit-exceeded` |
| Unexpected server-side error | `500 Internal Server Error` | `/problems/internal-error` |

The exact status depends on the API contract and context. Never use `200 OK` just because the server wants to return an error object; clients and intermediaries rely on accurate HTTP statuses for retries, authentication, and caching.

## 16. Problem Details in HATEOAS APIs

Successful resource responses may use `application/hal+json`, containing `_links` and `_embedded`. Problem Details normally uses `application/problem+json`, with its own error schema under RFC 9457.

Do not assume every Problem Details response is a HAL document. When a request fails, a problem response does not automatically include `_links.self`, `_embedded`, or affordances like a regular `RepresentationModel`.

If clients need information to help handle the error, you can:

- Use `type` to point to documentation describing the error type.
- Use stable extension fields such as `retryAfterSeconds`, `requestId`, or `errors`.
- Use the HTTP `Link` header with an appropriate relation, such as `help`, if the API wants to advertise a guidance URI.
- Create a dedicated hypermedia error media type if the contract genuinely requires complex navigation, while defining and documenting it explicitly.

Example guidance header:

```http
Link: <https://api.example.com/problems/order-cannot-be-cancelled>; rel="help"
```

Do not embed `_links` into Problem Details and call it HAL if the media type remains `application/problem+json`. If using an extension containing links, describe its schema and semantics so clients recognize it as an API extension.

## 17. Authentication and Authorization Errors

Errors from the Spring Security filter chain occur before a request reaches a controller. Therefore, `@RestControllerAdvice` does not necessarily receive `401` and `403` errors raised by security filters.

To return consistent Problem Details for security errors, configure an `AuthenticationEntryPoint` for unauthenticated requests and an `AccessDeniedHandler` for authenticated requests with insufficient permissions. These handlers must write the status, `Content-Type: application/problem+json`, and an RFC 9457 body.

Do not place authentication details such as tokens, internal provider names, stack traces, or other users' details into `detail`. For resources whose existence must be hidden by security policy, the application may return `404` instead of revealing `403`; apply this consistently per your threat model and API contract.

## 18. Information Security in Problem Details

An error response is public data transmitted over the network. Include only the details necessary for clients to understand and correct the request:

- Never send stack traces or internal class names.
- Never send SQL, database statements, internal hostnames, or server file paths.
- Never put access tokens, cookies, secrets, or sensitive request bodies into extensions.
- Never echo unfiltered raw input if it may contain HTML, scripts, or personal data.
- Never reveal whether a resource exists if policy requires concealing it.
- Use `requestId` or `instance` for operations teams to look up internal logs.

`detail` should be clear enough for API consumers without exposing implementation details. Internal logs can retain the full exception and stack trace; public responses should contain only safe lookup identifiers and non-sensitive information.

## 19. Internationalizing title and detail

Spring's `ErrorResponse` supports message codes so `ResponseEntityExceptionHandler` can look up `type`, `title`, and `detail` through `MessageSource`. This allows returning messages in the request's locale while keeping the problem type stable.

Example message bundle:

```properties
problemDetail.title.com.example.OrderNotFoundException=Order not found
problemDetail.com.example.OrderNotFoundException=The requested order was not found.
```

Default message codes for `title` and `detail` are derived from the fully qualified exception class name. Custom message codes can be supplied when implementing `ErrorResponse` or `ErrorResponseException`.

Do not localize `type` into a different URI per language. `type` and the `code` extension should stay stable; `title` and `detail` can be localized. If clients require programmatic branching logic, rely on `type`/`code` rather than comparing prose sentences.

## 20. Reading Problem Details on the Client

Clients should inspect the HTTP status and media type before interpreting the body. If the response has `application/problem+json`, parse the standard fields and known extensions.

Recommended processing steps:

1. Read the HTTP status to pick the general handling category.
2. Read `type` to identify the specific problem kind.
3. Use extension `code` or `errors` if the API publishes their schema.
4. Display `detail` to the user when appropriate, but do not use it for conditional logic.
5. Use `instance` or `requestId` when contacting support.
6. If an unknown `type` is encountered, fall back based on HTTP status and ignore unknown extensions.

Clients must tolerate new extension fields. RFC 9457 permits APIs to extend problem objects; clients must not fail simply because a response includes an unrecognized property.

## 21. Testing Problem Details with MockMvc

Tests should verify HTTP status, media type, and body fields:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderProblemDetailTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsProblemDetailWhenOrderDoesNotExist() throws Exception {
        mockMvc.perform(get("/orders/999999")
                        .accept("application/problem+json"))
                .andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith(
                        "application/problem+json"))
                .andExpect(jsonPath("$.type")
                        .value("https://api.example.com/problems/order-not-found"))
                .andExpect(jsonPath("$.title").value("Order not found"))
                .andExpect(jsonPath("$.status").value(404))
                .andExpect(jsonPath("$.detail").isNotEmpty())
                .andExpect(jsonPath("$.instance").value(endsWith("/orders/999999")))
                .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
    }
}
```

The test assumes `/orders/999999` does not exist and the exception handler publishes the `code` extension. If the API uses an `instance` URI different from the request path, adjust the assertion to match your chosen `instance` convention.

## 22. Testing Validation Extensions

For validation problems, test the structure of the `errors` extension and field paths:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void returnsFieldErrorsForInvalidCreateOrderRequest() throws Exception {
    mockMvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept("application/problem+json")
                    .content("""
                            {
                              "customerName": "",
                              "email": "not-an-email",
                              "quantity": 0
                            }
                            """))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                    "application/problem+json"))
            .andExpect(jsonPath("$.type")
                    .value("https://api.example.com/problems/validation-error"))
            .andExpect(jsonPath("$.errors").isArray())
            .andExpect(jsonPath("$.errors.length()").value(3));
}
```

This example assumes the request DTO uses `@NotBlank`, `@Email`, and `@Min(1)` and the handler normalizes errors into the `errors` extension. If the locale changes, do not assert exact `detail` prose; assert `type`, `code`, and the field error structure.

## 23. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Returning only a status code with no problem body | Clients struggle to distinguish error categories. | Use `ProblemDetail` for error responses requiring machine-readable content. |
| HTTP status differs from body `status` | Clients receive conflicting signals. | Use the same status when building both the body and the response. |
| Using `detail` as an error code | Clients become coupled to wording and locale. | Use stable `type` or extension `code` values. |
| Using an exception class as `type` | Internal refactoring breaks the public contract. | Use stable `type` URIs based on semantics. |
| Putting stack traces in `detail` | Exposes implementation details and sensitive data. | Log internally and return safe messages. |
| Confusing Problem Details with HAL | Clients use the wrong parser or expect `_links`. | Use the proper `application/problem+json` media type. |
| Nesting extensions inside a `properties` object | JSON deviates from Spring's Jackson mixin serialization. | Use `setProperty`; Spring flattens the map to the top level. |
| Assuming `@ControllerAdvice` catches all security errors | `401`/`403` from the filter chain may bypass MVC advice. | Configure entry points and access denied handlers. |
| Catching every `Exception` and returning 400 | Server failures are misclassified. | Map exceptions to accurate causes and statuses. |
| Testing only the body without `Content-Type` | Clients do not know which parser to pick. | Assert `application/problem+json`. |

## 24. Problem Details Implementation Workflow

1. Identify API error categories needing machine-readable bodies and determine their HTTP statuses.
2. Define a stable `type` URI for each business error category.
3. Design `title`, `detail`, `instance`, and extension fields using a shared convention.
4. Use `ProblemDetail` to construct bodies and ensure `status` matches the HTTP response.
5. Use `ErrorResponseException` or `@RestControllerAdvice` for business errors.
6. Use `ResponseEntityExceptionHandler` to standardize MVC and validation exceptions.
7. Configure `AuthenticationEntryPoint`/`AccessDeniedHandler` for errors raised in the Spring Security filter chain.
8. Return `application/problem+json` and keep error media types separate from HAL resource representations.
9. Strip stack traces, secrets, and internal data from responses.
10. Test status, content type, `type`, `instance`, and extension fields with `MockMvc`.
11. Document problem types, extension schemas, localization, and how clients handle unknown errors.

Problem Details enables APIs to return errors under a consistent contract that clients can process without depending on exception types or internal structures. In Spring HATEOAS, keep a clear boundary between resource representations and error representations, and use stable problem types and extension fields so clients can recover or guide users properly.

## References

- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Framework – Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring Framework – ProblemDetail API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ProblemDetail.html)
- [Spring Framework – ErrorResponse API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/ErrorResponse.html)
- [Spring Framework – ErrorResponseException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/ErrorResponseException.html)
- [Spring Framework – ResponseEntityExceptionHandler API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/mvc/method/annotation/ResponseEntityExceptionHandler.html)
