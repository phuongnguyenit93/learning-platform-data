# Error Resource

A REST API needs a consistent way to return errors so clients understand what happened and can decide on the next step. If each controller returns an arbitrary JSON structure, clients have to write separate handling branches for every endpoint. When an API uses Spring HATEOAS, a success representation can contain links for clients to discover resources and actions; an error representation also needs a clear contract so clients can identify the error type, correlate occurrences, and find ways to recover.

Spring Framework supports the **Problem Details for HTTP APIs – RFC 9457** standard through the `ProblemDetail`, `ErrorResponse`, and `ResponseEntityExceptionHandler` types. This standard defines a shared error structure across APIs. An application can extend the structure with custom fields such as an error code, a list of validation errors, a correlation ID, or recovery links.

This lesson focuses on designing error resources in a Spring HATEOAS API: understanding Problem Details fields, mapping exceptions to HTTP statuses, configuring `@ControllerAdvice`, adding extension properties, publishing safe recovery links, handling errors on the client, and testing error contracts.

## 1. Why Do You Need a Structured Error Resource?

Suppose a client calls `GET /api/orders/42`, but the order does not exist. If the server only returns:

~~~json
{
  "message": "Not found"
}
~~~

the client does not know what category the error belongs to, how to handle it, or whether this message is stable across versions. Another endpoint might return `error`, and a third endpoint might return `description`. Clients end up depending on multiple ad-hoc structures.

With Problem Details, the server returns an object with uniform fields:

~~~json
{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order was not found.",
  "instance": "urn:uuid:4f32e2b1-5b8c-4b8f-9f43-55f9f2c0f7d8",
  "code": "ORDER_NOT_FOUND",
  "traceId": "01J8K3M5Q7"
}
~~~

The HTTP response comes with status `404 Not Found` and media type `application/problem+json`. Clients can use `type` or `code` to decide how to handle the error, while `detail` helps display an appropriate message.

Problem Details creates a shared vocabulary for errors. It does not replace the HTTP status; the status code remains the primary protocol signal for clients, proxies, and caches to process the response.

## 2. Standard Fields of RFC 9457

RFC 9457 defines five standard fields. These fields may appear depending on the situation; the server is not required to populate all of them.

| Field | Meaning | Usage |
| --- | --- | --- |
| `type` | URI identifying the problem type | Used to distinguish error types with stable semantics |
| `title` | Short summary of the problem type | Usually stable per `type`, may be localized |
| `status` | HTTP status code reflected in the body | Must be consistent with the HTTP response status |
| `detail` | Specific explanation for this occurrence | Guides users or developers without exposing internal information |
| `instance` | URI reference identifying the problem occurrence | Can be a unique occurrence ID, not necessarily an endpoint URL |

The default `type` can be `about:blank`, meaning the server does not provide a specific problem type beyond the HTTP status. For important business errors, use a stable URI such as `https://api.example.com/problems/order-state-conflict` and provide explanatory documentation at that URI.

`title` describes the error category, whereas `detail` describes the specific occurrence. For example, `title` is "Invalid order state", while `detail` is "Order 42 has already been approved and cannot be canceled".

`instance` should not be confused with `type`. `type` identifies an error category that can happen many times; `instance` identifies a specific occurrence. If tracing is needed, you can generate a `urn:uuid:...` for each error response.

## 3. Problem Details Is a Distinct Media Type

A Problem Details response typically uses:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

`application/problem+json` is the media type defined for JSON Problem Details. It lets clients recognize that the body is an RFC 9457 error description rather than a normal JSON resource.

Full example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Invalid order state",
  "status": 409,
  "detail": "The order has already been approved and cannot be canceled.",
  "instance": "urn:uuid:ca4c4db2-62d0-4db4-ae12-81e1d2b47e9c"
}
~~~

Spring MVC recognizes `ProblemDetail` and prefers the `application/problem+json` media type when selecting a JSON converter. If the client sends an incompatible `Accept` header, content negotiation can still affect the response; be sure to test error media types in your API as well.

Do not change the HTTP status to `200 OK` just because the body contains an error description. The HTTP status must reflect the request outcome, while Problem Details provides the structured explanation.

## 4. Distinguishing Protocol Errors and Business Errors

The HTTP status should express the outcome category at the protocol level. Common statuses include:

| Status | Common Situation | Example |
| --- | --- | --- |
| `400 Bad Request` | The request cannot be read or validated | Malformed JSON, missing required parameter |
| `401 Unauthorized` | Missing or invalid authentication credentials | Invalid or expired token |
| `403 Forbidden` | Authenticated but not permitted | User lacks permission to approve the order |
| `404 Not Found` | Resource not found | Order does not exist or must not be disclosed |
| `405 Method Not Allowed` | HTTP method is not supported | Calling `PUT` on a resource that only allows `GET` |
| `409 Conflict` | Conflict with the current state | Canceling an order that has already shipped |
| `412 Precondition Failed` | HTTP precondition not satisfied | `If-Match` does not match the current ETag |
| `415 Unsupported Media Type` | Request body uses an unsupported media type | Sending XML to a JSON-only endpoint |
| `422 Unprocessable Content` | Syntactically valid content that cannot be processed semantically | Fields have valid types but violate business rules |
| `429 Too Many Requests` | Client exceeded the request rate limit | Sending too many requests within a time window |
| `500 Internal Server Error` | Unexpected server error | Unhandled null pointer or infrastructure error |
| `503 Service Unavailable` | Server is temporarily unable to serve requests | Dependent service is under maintenance |

Do not use `400` for every kind of error. For example, an authenticated user lacking permission should receive `403`; an order state conflict should receive `409`; an unexpected server failure should receive `500`.

Some responses also require accompanying HTTP headers. `401` may need `WWW-Authenticate`, `405` needs `Allow`, and `429` or `503` may need `Retry-After`. Do not omit these headers when constructing a custom error body.

## 5. Creating ProblemDetail Directly

Spring Framework provides `org.springframework.http.ProblemDetail`. You can create an object with `forStatusAndDetail(...)` and then configure its fields:

~~~java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.NOT_FOUND,
        "The requested order was not found."
);

problem.setType(URI.create(
        "https://api.example.com/problems/order-not-found"
));
problem.setTitle("Order not found");
problem.setInstance(URI.create("urn:uuid:" + UUID.randomUUID()));
problem.setProperty("code", "ORDER_NOT_FOUND");
~~~

`forStatusAndDetail(...)` initializes `status` and `detail`. `setType(...)`, `setTitle(...)`, and `setInstance(...)` supply additional information for the client.

In a controller or exception handler, return this object with the corresponding status:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

return ResponseEntity
        .status(problem.getStatus())
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
~~~

Spring Jackson supports serializing `ProblemDetail` according to the RFC 9457 structure. In a Spring MVC application using Jackson, the body contains the standard fields and extension properties at the top level.

## 6. Centralizing Exception Handling with @ControllerAdvice

You should not build custom error bodies separately in each controller. `@ControllerAdvice` lets you centralize how exceptions are converted into responses:

~~~java
import java.net.URI;
import java.util.UUID;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@ControllerAdvice
public class ApiExceptionHandler extends ResponseEntityExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleOrderNotFound(
            OrderNotFoundException exception,
            HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found."
        );

        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"
        ));
        problem.setTitle("Order not found");
        problem.setInstance(URI.create(
                "urn:uuid:" + UUID.randomUUID()
        ));
        problem.setProperty("code", "ORDER_NOT_FOUND");
        problem.setProperty("requestPath", request.getRequestURI());

        return ResponseEntity
                .status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

This example assumes the application has `OrderNotFoundException`. The handler translates the business exception into `404` and a stable problem type. `requestPath` is an optional extension to aid diagnostics; do not use it in place of `instance`.

`detail` is written for clients and users, so you should not take the exception message directly if that message could contain SQL, table names, file paths, tokens, or internal data.

If there are multiple controllers or modules, you can scope advice using `basePackages`, `basePackageClasses`, or `assignableTypes`, while keeping a unified error vocabulary across the entire API.

## 7. Using ResponseEntityExceptionHandler for Spring MVC Errors

Spring MVC automatically produces many exceptions: parameter type mismatches, unreadable bodies, unsupported methods, validation failures, or unsupported media types. `ResponseEntityExceptionHandler` is a base class that handles these MVC exceptions with RFC 9457 responses. `ApiExceptionHandler` in the previous section already extends this class, so the same advice can handle domain exceptions via `@ExceptionHandler` and framework exceptions via its built-in handlers.

The base class handles Spring MVC exceptions and `ErrorResponseException`. Applications can override protected methods such as `handleMethodArgumentNotValid(...)` to customize the response. If you only need to handle a few domain exceptions and do not need to standardize built-in MVC exceptions, a plain `@ControllerAdvice` can also return `ProblemDetail` directly.

## 8. Enabling Problem Details in Spring Boot

Spring Boot can automatically configure Problem Details handling for built-in Spring MVC exceptions:

~~~properties
spring.mvc.problemdetails.enabled=true
~~~

When this property is enabled, Boot registers a `ResponseEntityExceptionHandler` to return framework errors in RFC 9457 format. This is useful when you want to standardize errors such as unsupported methods, unreadable bodies, or validation failures.

If you need to customize a specific framework exception, you can create your own `@ControllerAdvice`. Make sure your custom advice takes precedence over Boot's auto-configured handler (the default handler has order `0`). If you provide your own `ResponseEntityExceptionHandler` bean, Boot will not create the corresponding default handler.

Avoid enabling auto-configuration while simultaneously declaring multiple handlers that catch the same exception without checking their ordering. Clearly decide on a single place responsible for handling each type of exception.

## 9. Standardizing Validation Errors

When a request body violates Bean Validation constraints, Spring MVC can throw `MethodArgumentNotValidException`. You should return a common problem type along with a structured list of field errors:

~~~java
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
        MethodArgumentNotValidException exception,
        HttpHeaders headers,
        HttpStatusCode status,
        WebRequest request
) {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            status,
            "One or more fields are invalid."
    );

    problem.setType(URI.create(
            "https://api.example.com/problems/validation-error"
    ));
    problem.setTitle("Invalid data");
    problem.setProperty("code", "VALIDATION_FAILED");

    List<Map<String, String>> errors =
            exception.getBindingResult().getFieldErrors().stream()
                    .map(error -> Map.of(
                            "field", error.getField(),
                            "code", error.getCode() == null
                                    ? "invalid"
                                    : error.getCode()
                    ))
                    .toList();

    problem.setProperty("errors", errors);

    return handleExceptionInternal(
            exception,
            problem,
            headers,
            status,
            request
    );
}
~~~

This is an overridden method of `ResponseEntityExceptionHandler`. `handleExceptionInternal(...)` preserves Spring's common handling mechanism and reuses the provided HTTP headers.

A validation response might look like this:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Invalid data",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "code": "Email"
    },
    {
      "field": "quantity",
      "code": "Positive"
    }
  ]
}
~~~

Do not include rejected values (`rejectedValue`) in the response by default. Those values could be passwords, tokens, personal data, or sensitive content. If you need to display input values, filter them against a field allowlist and security policy.

## 10. Extending ProblemDetail with Properties

RFC 9457 allows adding extension members beyond the five standard fields. Spring's `ProblemDetail` provides `setProperty(...)` and `getProperties()` to store these fields:

~~~java
problem.setProperty("code", "ORDER_STATE_CONFLICT");
problem.setProperty("traceId", traceId);
problem.setProperty("retryable", false);
~~~

With Spring's Jackson integration, the `properties` map is serialized as top-level fields:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Invalid order state",
  "status": 409,
  "detail": "The order has already been approved and cannot be canceled.",
  "code": "ORDER_STATE_CONFLICT",
  "traceId": "01J8K3M5Q7",
  "retryable": false
}
~~~

Design extensions with stable names, clear data types, and proper documentation. Clients should not depend on temporary debug fields or free-form messages.

Commonly useful extensions include:

| Extension | Purpose |
| --- | --- |
| `code` | Machine-readable error code, stable across languages |
| `traceId` | Correlates the response with logs/tracing |
| `errors` | List of validation errors |
| `retryable` | Hint indicating whether the client can retry according to policy |
| `links` | Recovery links following an API-defined vocabulary |

`retryable` is only a business-level hint; clients must still check the HTTP method, idempotency, `Retry-After`, and retry policy. Do not retry a non-idempotent POST just because this extension is `true`.

## 11. Attaching Recovery Links to an Error Resource

APIs using hypermedia can help clients recover from certain errors by publishing links to related resources. For example, when canceling an order fails because its state has changed, the problem can provide a link to read the current state.

Problem Details does not predefine a HAL `_links` structure. You can add a `links` extension following your API's own vocabulary:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

import java.net.URI;
import java.util.List;
import java.util.Map;

URI currentOrderUri = linkTo(OrderController.class)
        .slash(orderId)
        .toUri();

problem.setProperty("links", List.of(
        Map.of(
                "rel", "https://api.example.com/rels/current-order",
                "href", currentOrderUri.toString()
        )
));
~~~

The response may contain:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Invalid order state",
  "status": 409,
  "detail": "The order has already been approved and cannot be canceled.",
  "links": [
    {
      "rel": "https://api.example.com/rels/current-order",
      "href": "https://api.example.com/api/orders/42"
    }
  ]
}
~~~

`links` in this example is a custom API extension, not HAL `_links`, and is not automatically serialized by Spring HATEOAS as a `RepresentationModel`. The server uses `WebMvcLinkBuilder` to build the target URI; clients must be documented on how to read this extension.

Only publish links that the caller is authorized to access. A `403` error should not inadvertently expose links to sensitive resources; a `404` error should also not include links that confirm the existence of a resource the user is not allowed to know about.

Not every error needs a recovery link. A `400` due to malformed JSON usually has no target resource to navigate to. A `409` may have a link to the current state; a `401` may require an authentication mechanism; a `429` needs `Retry-After` rather than an action link.

## 12. Problem Details and HAL Are Two Different Contracts

Spring HATEOAS normally serializes resources as HAL with a `_links` structure and optionally `_embedded`. Problem Details uses the `application/problem+json` media type with standard fields such as `type`, `title`, `status`, `detail`, and `instance`.

| Characteristic | HAL resource | Problem Details |
| --- | --- | --- |
| Media type | `application/hal+json` | `application/problem+json` |
| Purpose | Represents a resource and hypermedia relations | Describes an HTTP error occurrence |
| Links | `_links` per HAL | Not predefined; can add extensions |
| Embedded resources | `_embedded` | No standard equivalent field |
| Type identification | Media type and relation/profile | `type` URI |

Do not convert a Problem Details body into HAL just to have `_links` if clients already rely on RFC 9457. If you want a custom HAL-based error representation, clearly define a separate media type and contract while supporting content negotiation. In most APIs, keeping Problem Details as the standard error format and adding extension links when needed is simpler.

## 13. Do Not Leak Internal Information in Errors

An error response is data sent outside the server boundary. Do not include the following in `detail`, extensions, or links:

- Stack traces, internal class names, or SQL statements.
- File paths, internal hostnames, container names, or infrastructure topology.
- Access tokens, session IDs, API keys, or secrets.
- Password values and sensitive data rejected by validation.
- Authentication details or permissions of other users.
- Unsanitized exception messages from libraries or databases.

For `500` errors, clients should receive a generic message along with a `traceId`. Server-side logs can record the exception and stack trace for investigation, linked by the same correlation ID. Never send stack traces to clients in production.

For `404` or `403` errors, consider policies for hiding resource existence. The same endpoint should not return different content in a way that accidentally reveals valid IDs, owners, or tenants.

## 14. Localizing title and detail

`title` and `detail` are intended for humans and should be localizable. Spring `ErrorResponse` supports message codes, and `ResponseEntityExceptionHandler` can use `MessageSource` to resolve content.

Machine-readable error codes such as `ORDER_NOT_FOUND` should remain stable across languages. Clients should rely on `type` or `code` for branching logic; do not compare translated `detail` strings.

Example of a message properties set:

~~~properties
problemDetail.title.com.example.OrderNotFoundException=Order not found
problemDetail.com.example.OrderNotFoundException=The requested order was not found.
~~~

The exact message code names depend on the exception class and application configuration. For custom exceptions, you can implement `ErrorResponse` or provide the corresponding `MessageSource` entries.

Do not translate `type` URIs or machine codes by language. Those values are identifiers in the API contract.

## 15. Client Handling of Problem Details

Clients should read `Content-Type` and the HTTP status first, then parse the body if the media type is `application/problem+json`. Business logic should rely on `type` or `code`, not `detail`.

With Spring `RestClient`, you can read the error body into a `ProblemDetail` from `RestClientResponseException`:

~~~java
import org.springframework.http.ProblemDetail;
import org.springframework.web.client.RestClientResponseException;

try {
    return restClient.get()
            .uri(orderUri)
            .retrieve()
            .body(OrderDto.class);
} catch (RestClientResponseException exception) {
    ProblemDetail problem =
            exception.getResponseBodyAs(ProblemDetail.class);

    if (problem != null
            && "https://api.example.com/problems/order-state-conflict"
                    .equals(problem.getType().toString())) {
        // Refresh the resource state before letting the user retry.
    }

    throw exception;
}
~~~

In real applications, you must handle cases where the response body is empty, not Problem Details, or cannot be decoded. Never assume every proxy or intermediary service returns the expected media type.

Clients should not blindly retry every `5xx` or `409`. Check the status, `type`, `Retry-After`, method idempotency, and business state.

## 16. Testing Error Representations with MockMvc

Tests should verify the HTTP status, media type, and important body fields:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(ApiExceptionHandler.class)
class OrderErrorRepresentationTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void returnsProblemDetailsWhenOrderDoesNotExist() throws Exception {
        when(orderService.getOrder(42L))
                .thenThrow(new OrderNotFoundException(42L));

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_PROBLEM_JSON
                ))
                .andExpect(jsonPath("$.type").value(
                        "https://api.example.com/problems/order-not-found"
                ))
                .andExpect(jsonPath("$.title").value("Order not found"))
                .andExpect(jsonPath("$.status").value(404))
                .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"))
                .andExpect(jsonPath("$.instance").exists());
    }
}
~~~

The test assumes `OrderController`, `OrderService`, `OrderNotFoundException`, and `ApiExceptionHandler` are configured in the test context. You can explicitly import the advice using `@Import(ApiExceptionHandler.class)` if the slice test does not automatically scan that bean.

In addition to the not-found case, you should write tests for:

- Validation returning the expected problem type and error list.
- Malformed JSON returning `400` with a Problem Details body.
- Unsupported methods preserving status `405` and the `Allow` header.
- Unauthenticated requests preserving `401` and the `WWW-Authenticate` header when needed.
- Access-control errors returning `403` without exposing sensitive resources.
- Unexpected errors returning `500` with a generic message and trace ID, without a stack trace.
- `409` including recovery links when appropriate and ensuring those links do not exceed permissions.
- Incompatible `Accept` headers being handled properly per content negotiation.

## 17. Common Pitfalls

**Returning errors with status `200 OK`.** A body with an `error` field does not turn a response into an HTTP error. Use the appropriate status code.

**Using a different JSON schema in every controller.** Standardize on Problem Details and shared advice.

**Using `detail` as an error code.** `detail` can change or be localized. Use stable `type` and extension `code` values.

**Setting `instance` to the type URI.** `type` identifies the problem category; `instance` identifies the specific occurrence.

**Exposing raw exception messages to clients.** Map them to safe messages and record details in server logs.

**Letting the HTTP status differ from the `status` field.** Keep both values consistent.

**Dropping important HTTP headers.** Preserve `WWW-Authenticate`, `Allow`, `Retry-After`, and headers provided by exceptions.

**Using `_links` and calling it HAL even though the response is Problem Details.** If adding links, clearly document a custom extension or define a different media type.

**Publishing recovery links that the client is not authorized to access.** Apply authorization before adding links and recheck permissions when the client follows them.

**Including sensitive values in validation errors.** Return only safe fields and error codes; do not echo passwords or rejected values.

**Retrying unsafe requests based on a custom flag.** Check the HTTP method, idempotency, status, and `Retry-After`.

## 18. Key Takeaways

Error resources in a REST API should have a stable contract. RFC 9457 provides the `type`, `title`, `status`, `detail`, and `instance` fields, along with extensibility through extension members. Spring Framework implements this standard via `ProblemDetail`, `ErrorResponse`, and `ResponseEntityExceptionHandler`; Spring Boot can enable automatic MVC error handling with `spring.mvc.problemdetails.enabled`.

In a Spring HATEOAS API, error representations can provide recovery links as a separately documented extension. Links do not replace HTTP statuses or authorization. Keep `application/problem+json` for Problem Details, do not confuse extension links with HAL `_links`, and only publish targets that the client is permitted to access.

Test the status, media type, body, headers, and security of error responses. Clients should use `type` or machine codes for programmatic handling, and `detail` for human display. This approach helps both old and new clients handle errors consistently as the API evolves.

## References

- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Spring Framework Reference – Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring Framework API – ProblemDetail](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ProblemDetail.html)
- [Spring Framework API – ErrorResponse](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/ErrorResponse.html)
- [Spring Framework API – ResponseEntityExceptionHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/mvc/method/annotation/ResponseEntityExceptionHandler.html)
- [Spring Boot Reference – Servlet Web Applications](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring HATEOAS Reference – Link building](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder)
