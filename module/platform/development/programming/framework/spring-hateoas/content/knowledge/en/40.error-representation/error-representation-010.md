# Testing Hypermedia Errors

## Objectives

After this lesson, you will be able to test error representations of a REST API using Spring HATEOAS, verify that errors are returned as Problem Details with the appropriate media type, check consistency between the HTTP status and the `status` field, verify metadata such as `type`, `instance`, error codes, and support links, and ensure errors do not leak stack traces, personal data, or internal information.

## 1. Why Do Hypermedia Errors Need Testing?

A hypermedia API does not only need accurate representations when requests succeed. Clients also need to understand errors to decide whether to fix the request, re-authenticate, retry later, or direct the user to support documentation.

For example, a client requests an order that does not exist. The API can return Problem Details:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
Link: <https://api.example.com/problem-types/order-not-found>; rel="describedby"
```

```json
{
  "type": "https://api.example.com/problem-types/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order was not found.",
  "instance": "/orders/8c6c",
  "code": "ORDER_NOT_FOUND"
}
```

This response tells the client the error category, status, safe details, and a path to documentation describing the error. It remains an error representation; clients should not assume every response is a successful HAL resource.

Testing hypermedia errors helps protect the following parts of the contract:

- The HTTP status reflects the true processing outcome.
- The body has a stable structure for clients to classify errors.
- `Content-Type` identifies the right error representation format.
- Metadata and extension fields do not change arbitrarily.
- Help or recovery guidance links carry clear relations.
- Errors do not leak stack traces, SQL, tokens, or internal details.
- Errors originating from Spring MVC and Spring Security also follow a consistent format.

## 2. Problem Details and the application/problem+json Media Type

RFC 9457 defines Problem Details for HTTP APIs, succeeding the format introduced in RFC 7807. Its JSON representation uses the media type:

```http
Content-Type: application/problem+json
```

Common standard members:

| Member | Meaning | Example |
|---|---|---|
| `type` | URI identifying the problem category | `https://api.example.com/problem-types/order-not-found` |
| `title` | Short, stable name of the problem category | `Order not found` |
| `status` | HTTP status associated with the problem | `404` |
| `detail` | Specific explanation for this occurrence | `The requested order was not found.` |
| `instance` | URI reference identifying the error occurrence | `/orders/8c6c` |

`type` is the primary identifier for clients to classify errors. Clients can branch on known `type` URIs without parsing the `detail` string, which may be localized or reworded.

Keep the `type` URI stable throughout the contract lifecycle and serve documentation describing the error category at that URI. Clients can still use the URI as an identifier even when they do not dereference the documentation.

`status` in the body describes the problem's status. The HTTP status line remains authoritative for the actual response status; the two values must match.

`detail` should explain what the client can do next. Never use this field for stack traces, SQL statements, internal class names, server paths, or unfiltered exception messages.

`instance` identifies the error occurrence. You can use the request path or a URI containing an incident identifier. Do not include query strings in `instance` if they could contain tokens or personal data.

## 3. ProblemDetail in Spring Framework

Since Spring Framework 6, `org.springframework.http.ProblemDetail` provides a Java model for RFC 9457/7807 Problem Details.

Example creating a problem:

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.NOT_FOUND,
        "The requested order was not found."
);

problem.setType(URI.create(
        "https://api.example.com/problem-types/order-not-found"
));
problem.setTitle("Order not found");
String occurrenceId = UUID.randomUUID().toString();
problem.setInstance(URI.create("urn:uuid:" + occurrenceId));
problem.setProperty("code", "ORDER_NOT_FOUND");
problem.setProperty("requestId", occurrenceId);
```

In production systems, use a request/correlation ID created in a filter or tracing layer and log that same ID. The example uses a UUID to illustrate a unique URI identifying the occurrence. If you only use the request path, multiple distinct errors on the same resource can end up sharing the same `instance`.

Spring supports serializing the standard members of `ProblemDetail`. Additional properties set via `setProperty(...)` are serialized as extension members when Spring's Jackson integration is configured.

Do not assume every Java property automatically becomes a top-level member. Verify the actual JSON in `MockMvc` or integration tests to confirm `code`, `errors`, or `traceId` appear in the exact locations specified by the contract.

Spring also provides `ErrorResponse` and `ResponseEntityExceptionHandler` to integrate Problem Details into Spring MVC error handling. An application should choose one consistent mechanism rather than letting each controller construct ad-hoc error bodies.

## 4. Building a Centralized Error Handler

Using `@RestControllerAdvice` to map business exceptions to Problem Details ensures endpoints return the same error structure.

Example:

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleOrderNotFound(
            OrderNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found."
        );

        problem.setType(URI.create(
                "https://api.example.com/problem-types/order-not-found"
        ));
        problem.setTitle("Order not found");
        String occurrenceId = UUID.randomUUID().toString();
        problem.setInstance(URI.create("urn:uuid:" + occurrenceId));
        problem.setProperty("code", "ORDER_NOT_FOUND");
        problem.setProperty("requestId", occurrenceId);

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .header(
                        HttpHeaders.LINK,
                        "<https://api.example.com/problem-types/order-not-found>; rel=\"describedby\""
                )
                .body(problem);
    }
}
```

This example assumes `OrderNotFoundException` is already defined. Notable points:

- `ProblemDetail` describes the error using standard members.
- `code` is a stable extension so clients can branch by error code.
- `instance` uses an occurrence-identifying URI without sensitive query strings.
- Both HTTP status and `ProblemDetail.status` are `404`.
- `Cache-Control: no-store` prevents error responses carrying request-specific data from being cached unintentionally.
- The `describedby` link leads to documentation describing the error type.

If the application has many error types, extract Problem Details creation into a factory or helper to standardize `type`, `title`, `instance`, error codes, and cache policies. Avoid duplicating this logic across controllers.

## 5. Links in Error Representations

Problem Details is not HAL, and RFC 9457 does not define a `_links` member like HAL does. Therefore, an `application/problem+json` response does not automatically have a `_links` structure merely because the application uses Spring HATEOAS.

To advertise documentation or support relations from an error response, you can use the HTTP `Link` header per Web Linking:

```http
Link: <https://api.example.com/problem-types/order-not-found>; rel="describedby"
```

The `describedby` relation indicates the target URI describes the current resource or problem. An API can also define its own extension member such as `help` or `errors`, provided it documents the schema, data types, and semantics.

Example extension with support guidance:

```json
{
  "type": "https://api.example.com/problem-types/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "One or more fields do not meet business rules.",
  "instance": "/orders",
  "code": "INVALID_ORDER",
  "help": {
    "href": "https://docs.example.com/orders/validation",
    "rel": "help"
  }
}
```

Here, `help` is an API-defined extension, not a standard Problem Details member. Clients can rely on it only if the contract explicitly publishes it.

Do not mix HAL's `_links` structure into `application/problem+json` without explicitly defining the media type and extension contract. If the API chooses a custom HAL error representation, advertise that media type and test it independently.

## 6. Testing 404 Errors with MockMvc

`MockMvc` allows asserting HTTP status, content type, and body members.

Example:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

@Test
void returnsProblemDetailsWhenOrderDoesNotExist() throws Exception {
    mockMvc.perform(get("/orders/{id}", missingOrderId)
                    .accept(MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.type").value(
                    "https://api.example.com/problem-types/order-not-found"))
            .andExpect(jsonPath("$.title")
                    .value("Order not found"))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.detail")
                    .value("The requested order was not found."))
            .andExpect(jsonPath("$.instance").value(
                    org.hamcrest.Matchers.startsWith("urn:uuid:")))
            .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"))
            .andExpect(jsonPath("$.requestId").exists())
            .andExpect(header().string(
                    HttpHeaders.CACHE_CONTROL,
                    org.hamcrest.Matchers.containsString("no-store")
            ));
}
```

The test assumes the controller/service throws `OrderNotFoundException` and `ApiExceptionHandler` is registered in the test context. With `@WebMvcTest`, use `@Import(ApiExceptionHandler.class)` if the advice is not automatically component-scanned.

Do not assert status `404` alone. If the body returns HTML or arbitrary JSON lacking `type` and `status`, clients will have to use separate logic to understand the error.

## 7. Testing Error Documentation Links

If the error response advertises a support link via the HTTP `Link` header, verify both the URI and the relation:

```java
@Test
void exposesProblemDocumentationLink() throws Exception {
    mockMvc.perform(get("/orders/{id}", missingOrderId)
                    .accept(MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(status().isNotFound())
            .andExpect(header().string(
                    HttpHeaders.LINK,
                    org.hamcrest.Matchers.containsString(
                            "rel=\"describedby\""
                    )
            ))
            .andExpect(header().string(
                    HttpHeaders.LINK,
                    org.hamcrest.Matchers.containsString(
                            "/problem-types/order-not-found"
                    )
            ));
}
```

If the API uses an extension member instead of a `Link` header, the test must verify the exact extension schema. Do not assert a `help` field if the API has not committed to that field.

Support links should point to stable documentation without tokens or request-specific private data. For validation errors, documentation can explain the rules and how to fix input data. For authorization errors, never advertise links leading to actions the principal is not allowed to perform.

## 8. Testing Validation Errors and Extension Members

Validation errors typically need to return the list of violating fields. Do not include user-submitted values in the error body by default because that data may contain personal information or secrets.

Example handler building an `errors` extension containing only `field` and `code`:

```java
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;

@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> handleValidation(
        MethodArgumentNotValidException exception) {

    List<Map<String, String>> errors =
            exception.getBindingResult().getFieldErrors().stream()
                    .map(error -> Map.of(
                            "field", error.getField(),
                            "code", error.getCode() == null
                                    ? "invalid"
                                    : error.getCode()
                    ))
                    .collect(Collectors.toList());

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "One or more fields are invalid."
    );

    problem.setType(URI.create(
            "https://api.example.com/problem-types/validation"
    ));
    problem.setTitle("Invalid data");
    String occurrenceId = UUID.randomUUID().toString();
    problem.setInstance(URI.create("urn:uuid:" + occurrenceId));
    problem.setProperty("code", "VALIDATION_FAILED");
    problem.setProperty("requestId", occurrenceId);
    problem.setProperty("errors", errors);

    return ResponseEntity.badRequest()
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
}
```

The `errors` extension is an API-specific contract. This example deliberately omits `rejectedValue` and raw exception messages from the body.

A test can verify:

```java
mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_PROBLEM_JSON)
        .content("""
                {
                  "quantity": -1
                }
                """))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.errors[0].field").value("quantity"))
    .andExpect(jsonPath("$.errors[0].code").exists());
```

If the application enables Spring Security CSRF, `POST` requests in tests need a CSRF token or corresponding test configuration. Validation tests must go through the actual controller and validator, not just invoke the exception handler directly.

## 9. Testing Consistency Between HTTP Status and Body

Clients can rely on the HTTP status to decide handling logic before reading the body. Therefore, the status line and the `status` member in Problem Details must match.

Examples:

| Scenario | HTTP status | Problem status |
|---|---:|---:|
| Invalid request | 400 | 400 |
| Unauthenticated | 401 | 401 |
| Insufficient permissions | 403 | 403 |
| Resource not found | 404 | 404 |
| State conflict | 409 | 409 |
| Unsupported request media type | 415 | 415 |
| No representation matching Accept | 406 | 406 |
| Unexpected system error | 500 | 500 |

Have tests for major error categories; you do not need a separate test for every exception class if they share an already verified mapping. However, each public error category should have a stable `type` and code if clients need to differentiate them.

A general assertion can check status consistency:

```java
.andExpect(status().isConflict())
.andExpect(jsonPath("$.status").value(409));
```

Never return HTTP `200` with an error-describing body just to simplify client code. That causes proxies, monitoring, retry policies, and client libraries to misinterpret the outcome.

## 10. Testing Authentication and Authorization Errors

Security errors are typically generated before a request reaches a controller. Thus, `@RestControllerAdvice` does not necessarily receive every `401` or `403` error.

In Spring Security, configure `AuthenticationEntryPoint` for unauthenticated errors and `AccessDeniedHandler` for authenticated requests lacking permissions. If the API requires consistent Problem Details, these two components must also serialize error representations using the same schema.

Conceptual configuration:

```java
http.exceptionHandling(exceptions -> exceptions
        .authenticationEntryPoint(problemAuthenticationEntryPoint)
        .accessDeniedHandler(problemAccessDeniedHandler)
);
```

`problemAuthenticationEntryPoint` and `problemAccessDeniedHandler` are application-provided beans. They write the status, `Content-Type: application/problem+json`, and the Problem Details body directly to `HttpServletResponse`.

Tests should cover:

- Anonymous requests to endpoints requiring login return `401` and Problem Details.
- Authenticated principals lacking required authorities return `403` and Problem Details.
- `401` responses preserve the `WWW-Authenticate` header appropriate to the authentication scheme in use.
- Responses do not disclose forbidden resources or internal policies.
- Hiding an action link in a representation does not replace endpoint-level authorization.
- When an API uses `404` to conceal resource existence, tests reflect the concealment policy rather than assuming `403`.

Example `403` test with Spring Security Test:

```java
@Test
@WithMockUser(authorities = "ORDER_READ")
void returnsProblemForForbiddenAction() throws Exception {
    mockMvc.perform(post("/orders/{id}/approve", orderId)
                    .with(csrf())
                    .accept(MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(status().isForbidden())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(403))
            .andExpect(jsonPath("$.type").exists());
}
```

This test assumes the security filter chain is configured with an access denied handler returning Problem Details. `@WithMockUser` and `csrf()` require the `spring-security-test` dependency.

## 11. Testing Spring MVC Errors and Content Negotiation

Not all errors come from business exceptions. Spring MVC can raise errors when:

- No handler or resource is found.
- The HTTP method is unsupported.
- `Accept` does not match any offered representation.
- The request body's `Content-Type` is unsupported.
- The body cannot be deserialized.
- Validation fails.

If the API wants these errors to also produce Problem Details, check how the application handles framework exceptions, typically by extending `ResponseEntityExceptionHandler` or configuring an appropriate handler.

Statuses to distinguish:

- `404`: route or resource not found, depending on where it originates.
- `405`: unsupported method; the response should include `Allow` when HTTP semantics require it.
- `406`: the server cannot produce a representation matching `Accept`.
- `415`: the server does not accept the request body's media type.
- `400`: malformed syntax or invalid request body data, depending on exception and contract.

When testing `406`, determine whether the error media type is acceptable to the client. If a request only sends `Accept: application/hal+json` yet the server returns `application/problem+json`, the API needs a clear error-negotiation policy. Tests should send an `Accept` header compatible with the error contract or assert the documented fallback behavior.

Example `415` test:

```java
mockMvc.perform(post("/orders")
        .contentType(MediaType.TEXT_PLAIN)
        .accept(MediaType.APPLICATION_PROBLEM_JSON)
        .content("not-json"))
    .andExpect(status().isUnsupportedMediaType())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.status").value(415));
```

This test only passes if the application maps unsupported-media-type exceptions to Problem Details. If using default error handling, configure the handler before enforcing this contract.

## 12. Testing That Sensitive Data Never Appears in Errors

Error responses are normally generated when the system hits unexpected conditions. This is where internal information can easily leak if `exception.getMessage()` is returned directly.

Never include in responses:

- Stack traces or internal exception class names.
- SQL statements, table names, connection strings, or database details.
- Tokens, cookies, session IDs, or `Authorization` headers.
- Sensitive values submitted by the user in the request.
- Filesystem paths, internal hostnames, or private IP addresses.
- Detailed authorization rules that could help enumerate resources.

Tests can verify that dangerous fields are absent and `detail` is a controlled message:

```java
mockMvc.perform(get("/orders/{id}", missingOrderId)
        .accept(MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(status().isNotFound())
    .andExpect(jsonPath("$.stackTrace").doesNotExist())
    .andExpect(jsonPath("$.exception").doesNotExist())
    .andExpect(jsonPath("$.sql").doesNotExist())
    .andExpect(jsonPath("$.detail")
            .value("The requested order was not found."));
```

If the response includes `traceId` or `requestId`, publish only non-secret correlation identifiers. Clients can hand that ID to support; internal logs use the same ID to look up details without exposing stack traces externally.

## 13. Testing That Errors Are Not Unintentionally Cached

Error representations can also contain user-, state-, or request-dependent information. Therefore, define a cache policy for errors.

For errors containing private data or request-bound support details, you can return:

```http
Cache-Control: no-store
```

Test the header:

```java
.andExpect(header().string(
        HttpHeaders.CACHE_CONTROL,
        org.hamcrest.Matchers.containsString("no-store")
));
```

Not every HTTP error strictly requires `no-store`; some public, static error responses may be cached under an intentional policy. However, authorization errors, validation errors containing input details, or personalized error responses must be evaluated carefully before allowing shared caches to store them.

If a response varies by language or media type, verify the appropriate `Vary` header. `Vary` does not substitute for `private` or `no-store` on principal-dependent content.

## 14. Testing Stable Error Type Contracts

Clients should classify errors by `type` or a stable error code, not by relying on the `detail` string.

For example, the same error type may have English or Vietnamese details:

```json
{
  "type": "https://api.example.com/problem-types/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order does not exist.",
  "code": "ORDER_NOT_FOUND"
}
```

```json
{
  "type": "https://api.example.com/problem-types/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404,
  "detail": "Không tìm thấy đơn hàng được yêu cầu.",
  "code": "ORDER_NOT_FOUND"
}
```

Both responses still describe the same problem type. Contract tests should prioritize verifying that:

- `type` and `code` are stable.
- HTTP status and body `status` are consistent.
- Extension members have the expected data types.
- `title` and `detail` can vary by language if the API supports localization.
- `instance` properly identifies the occurrence without leaking query data.

Avoid snapshotting the entire body when content is localized or `instance` differs per request. Use field-level and semantic assertions instead.

## 15. What an Error Representation Test Suite Should Cover

The table below suggests test coverage for a Spring HATEOAS API:

| Scenario | Key Assertions |
|---|---|
| Resource does not exist | `404`, Problem Details, accurate `type` and `code` |
| Validation failure | `400`, `errors` extension with `field`/`code` |
| Business state conflict | `409`, safe `detail` |
| Unauthenticated | `401`, Problem Details from `AuthenticationEntryPoint` |
| Insufficient permissions | `403` or `404` per concealment policy |
| Unsupported request media type | `415` and proper error representation |
| Unsupported `Accept` | `406` per error negotiation contract |
| Unsupported HTTP method | `405` and appropriate `Allow` header |
| Unexpected system error | `500`, no internal exceptions leaked |
| Error documentation link | `Link` header with `describedby` relation |
| Cache policy | `no-store` when response carries sensitive data |
| Extension contract | `code`, `errors`, `traceId` have stable types and semantics |

It is not necessary to put every scenario in a single test class. You can split tests across exception advice, security filter chain, and content negotiation to pinpoint failures faster.

## 16. Common Pitfalls

**Checking only the status code.** Clients could still receive HTML or non-compliant JSON. Verify media type and Problem Details members.

**Using the `detail` string as an error code.** `detail` can change or be localized. Use stable `type` and extension `code` values.

**Letting HTTP status differ from body `status`.** Clients and monitoring can reach conflicting conclusions. Assert that both values always match.

**Putting stack traces in `detail`.** This leaks internal structure. Return only controlled messages and correlation IDs.

**Treating Problem Details as HAL.** `application/problem+json` does not automatically include `_links`. Use `Link` headers or a documented extension contract when navigation is needed.

**Assuming `@RestControllerAdvice` handles every error.** Errors from the Spring Security filter chain may bypass controller advice. Configure `AuthenticationEntryPoint` and `AccessDeniedHandler`.

**Neglecting framework errors.** `406`, `415`, or `405` may produce different bodies than business errors. Standardize via exception handling and test actual behavior.

**Returning `200` for error representations.** Clients, proxies, and monitoring misinterpret the outcome. Use the proper HTTP status.

**Returning sensitive data in validation errors.** Never echo rejected values or the request body by default.

**Putting query strings in `instance`.** URIs may contain tokens or private data. Use safe paths or occurrence IDs only.

**Adding undocumented extensions.** Clients do not know the schema or semantics. Explicitly publish extension names, types, and compatibility guarantees.

## 17. Design Principles

- Use Problem Details with `application/problem+json` for error representations when that is the API contract.
- Use stable `type` and error codes so clients can classify errors.
- Keep the HTTP status and body `status` member consistent.
- Use safe, client-actionable `detail` messages.
- Use `instance` to identify error occurrences without leaking sensitive query strings into responses.
- Use `describedby` `Link` headers or documented extensions for support documentation.
- Do not assume Problem Details is automatically HAL or has `_links`.
- Standardize business, validation, security, and framework errors.
- Test `401`/`403` at the Security filter chain separately.
- Never return stack traces, SQL, tokens, cookies, or internal data.
- Define a cache policy for error responses.
- Use `MockMvc` and integration tests to verify status, body, media type, headers, and absence of sensitive data.

## Conclusion

Testing hypermedia errors ensures clients can understand and handle failures under a stable contract. Problem Details provides a standard structure for problem type, status, detail, and instance; Spring Framework supports the `ProblemDetail` model alongside exception handling. When navigation to error documentation is needed, the API can advertise a `describedby` `Link` header or a documented extension. With Spring HATEOAS, keep `application/problem+json` error representations distinct from successful HAL resources. `MockMvc` and integration tests must verify status, media type, body, support links, Spring Security errors, and zero leakage of internal data.

## References

- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [Spring Framework Reference – Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring Framework API – ProblemDetail](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ProblemDetail.html)
- [Spring Framework API – ResponseEntityExceptionHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/mvc/method/annotation/ResponseEntityExceptionHandler.html)
- [Spring Security Reference – Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
