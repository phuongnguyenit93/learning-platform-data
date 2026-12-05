# Do Not Expose Stack Traces

Stack traces are invaluable when developers investigate the root cause of a failure, but they do not belong in REST API client responses. A stack trace can reveal package names, class names, method names, library versions, source code paths, database structure, internal service addresses, or fragments of sensitive data embedded in exception messages. Returning raw stack traces in production HTTP responses turns an operational error into an information source for attackers probing the system for weaknesses.

In Spring HATEOAS, an error response is still an API representation and needs a clear contract. Clients need to know the status, error category, stable error code, and how to proceed next. Clients do not need to know which line of code threw an exception or which directory the server runs from. Send safe information over HTTP while logging technical details on the server alongside a correlation identifier for operations teams to look up.

## Why Must Stack Traces Never Appear in Responses?

An exception can carry far more information than expected:

- Class and package names reveal frameworks, modules, or libraries in use.
- Stack frames expose source code layout, method names, and deployment paths.
- SQL exceptions can expose table names, column names, schemas, or query statements.
- File exceptions can expose internal paths, mount points, or directory trees.
- HTTP client exceptions can contain internal hostnames, URLs, ports, or headers.
- Library-generated messages can include user input, tokens, emails, or personal data.
- Dependency versions and runtime details can help attackers pick known exploits.

Example of an unsafe response:

~~~json
{
  "timestamp": "2026-11-26T10:15:30Z",
  "status": 500,
  "error": "Internal Server Error",
  "message": "could not execute statement; SQL [update orders set status=? where id=?]; relation orders does not exist",
  "exception": "org.springframework.jdbc.BadSqlGrammarException",
  "trace": [
    "org.springframework.jdbc.core.JdbcTemplate.update(JdbcTemplate.java:...)",
    "com.shop.order.OrderRepository.save(OrderRepository.java:87)",
    "com.shop.order.OrderController.approve(OrderController.java:42)"
  ],
  "path": "/api/orders/o-42/approval"
}
~~~

Clients do not need SQL, class names, or stack frames to handle a `500` error. Those details should be written to access-controlled server logs. The public response should only state that the server could not process the request and provide a reference identifier for support.

## Separating Public Information from Internal Information

Design two separate outputs:

| Destination | Appropriate Information |
| --- | --- |
| HTTP response | HTTP status, problem type, title, safe detail, stable error code, request/incident ID, and public documentation if available. |
| Server log / observability | Full exception, stack trace, root cause, trace ID, request ID, route, and technical context with sensitive fields scrubbed. |

Example of a safe response:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-Id: req-7f4b2a

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Server error",
  "status": 500,
  "detail": "The server could not process the request. Please try again later.",
  "instance": "urn:uuid:7b7a83a0-2bde-4f62-90aa-8e36dd6c74b4",
  "code": "INTERNAL_ERROR",
  "requestId": "req-7f4b2a"
}
~~~

The response still gives clients enough information to recognize the error, log the incident, and contact operations. It does not reveal the specific exception, SQL query, or failing method name.

Error codes like `INTERNAL_ERROR` are part of the API contract. Keep codes stable across internal refactorings. Do not use Java exception class names as public error codes, because class names can change and are not domain concepts.

## Using Spring Framework's Problem Details

Spring Framework 6 and later supports the **ProblemDetail** type per RFC 9457. This is a standardized HTTP error model with the following core components:

| Field | Meaning |
| --- | --- |
| `type` | URI identifying the problem category; should point to documentation describing the error. |
| `title` | Short, stable name of the error category. |
| `status` | Corresponding HTTP status. |
| `detail` | Safe explanation for the specific error occurrence. |
| `instance` | URI identifying the specific error occurrence. |
| extension members | Additional contract-defined properties, such as `code` or `requestId`. |

Do not place stack traces in `detail` or extension members. In particular, do not add fields such as `trace`, `exception`, `cause`, `sql`, or `debug` merely for client convenience.

Example creating a simple problem:

~~~java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.NOT_FOUND,
        "The requested order was not found.");

problem.setType(URI.create(
        "https://api.example.com/problems/order-not-found"));
problem.setTitle("Resource not found");
problem.setProperty("code", "ORDER_NOT_FOUND");
~~~

Spring MVC can serialize `ProblemDetail` into a Problem Details response. Additional properties set via `setProperty(...)` are handled by Spring's Jackson configuration as top-level JSON extension members. Standardize field names and meanings in the API contract.

## Centralizing Exception Handling with @RestControllerAdvice

Do not let each controller craft error JSON in its own way. A centralized advice class keeps status codes, content types, error codes, and redaction policies consistent.

The example below handles known business errors, validation errors, and unexpected failures. Unexpected failures are logged in detail on the server, while the response contains only generic information:

~~~java
import java.net.URI;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@RestControllerAdvice
class ApiExceptionHandler extends ResponseEntityExceptionHandler {

    private static final Logger log =
            LoggerFactory.getLogger(ApiExceptionHandler.class);

    private final RequestIdProvider requestIdProvider;

    ApiExceptionHandler(RequestIdProvider requestIdProvider) {
        this.requestIdProvider = requestIdProvider;
    }

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleOrderNotFound(
            OrderNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found.");
        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Resource not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                status,
                "One or more fields are invalid.");
        problem.setType(URI.create(
                "https://api.example.com/problems/validation-failed"));
        problem.setTitle("Invalid data");
        problem.setProperty("code", "VALIDATION_FAILED");

        return handleExceptionInternal(
                exception, problem, headers, status, request);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {

        String requestId = requestIdProvider.currentOrCreate();
        log.error("Unhandled API error requestId={}", requestId, exception);

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "The server could not process the request. Please try again later.");
        problem.setType(URI.create(
                "https://api.example.com/problems/internal-error"));
        problem.setTitle("Server error");
        problem.setInstance(URI.create("urn:uuid:" + UUID.randomUUID()));
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("requestId", requestId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .header("X-Request-Id", requestId)
                .body(problem);
    }
}
~~~

In this example, `OrderNotFoundException` and `RequestIdProvider` are application-defined types. `RequestIdProvider` returns a validated correlation ID or generates a new one. Do not pass `exception.getMessage()` into `detail`, as an exception message may contain internal data.

`ResponseEntityExceptionHandler` allows customizing standard errors raised by Spring MVC, such as binding and validation errors, while preserving proper HTTP statuses. When adding handlers for other exceptions, map each known error category to an appropriate status; the `Exception` handler should remain a fallback branch for unexpected errors.

Do not catch `Throwable` to turn every runtime condition into an ordinary response. Severe JVM errors like `OutOfMemoryError` should not be handled like regular HTTP business errors.

## Do Not Return Exception Messages Automatically

The following code is dangerous:

~~~java
@ExceptionHandler(Exception.class)
ResponseEntity<ProblemDetail> unsafe(Exception exception) {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            exception.getMessage());
    return ResponseEntity.internalServerError().body(problem);
}
~~~

Exception messages are usually written for developers or generated by underlying libraries. They may include SQL, table names, paths, internal URLs, input arguments, or credentials. Even if a message seems harmless today, a dependency update can change its content.

Use fixed public messages or messages selected from a catalog by error code. If detailed guidance is needed for a validation failure, return only the API field name and a controlled message; never serialize the entire `BindingResult`, rejected value, or request object.

## Configuring Spring Boot to Omit Stack Traces from Error Attributes

In Spring Boot, configure default error attributes not to disclose internal information:

~~~properties
server.error.include-stacktrace=never
server.error.include-message=never
server.error.include-binding-errors=never
server.error.include-exception=false
spring.mvc.problemdetails.enabled=true
~~~

Meaning:

- **include-stacktrace=never**: do not include stack traces in error responses produced by Boot's error attributes mechanism.
- **include-message=never**: do not include exception messages in error attributes.
- **include-binding-errors=never**: do not expose default detailed binding errors.
- **include-exception=false**: do not expose the exception class name.
- **problemdetails.enabled=true**: enable automatic Problem Details support for supported Spring MVC exceptions in the corresponding Spring Boot versions.

These properties protect Spring Boot's default error attributes path. They cannot stop a controller or custom exception handler from manually adding stack traces to JSON. Therefore, still review every place that serializes exceptions and test the actual responses.

Never enable `include-stacktrace=always` or `include-message=always` in production. Avoid `on_param` in public environments as well: if clients can request stack traces via a query parameter, external callers can deliberately trigger disclosure.

If you enable automatic Problem Details while also defining a custom `@RestControllerAdvice`, clearly determine which class handles each exception group. Avoid letting the built-in handler and a custom handler produce two different error structures for the same error category.

## Keeping Stack Traces in Server-Side Logs

Not returning stack traces to clients does not mean ignoring root causes. For unexpected errors, log the full exception on the server along with a request ID or trace ID:

~~~java
log.error("Unhandled API error requestId={}", requestId, exception);
~~~

Passing the exception as the final argument lets the logger record the stack trace in the backend logs. Only authorized operations personnel should have log access; enforce appropriate retention, access controls, and log-protection policies.

Do not blindly log every request header, cookie, `Authorization` header, or body. While omitting stack traces protects client responses, logs can still capture secrets or personal data if exception messages incorporate user input. Filter or mask sensitive fields and avoid logging tokens.

Do not log the same exception repeatedly at every layer. Pick one unexpected-error boundary to log the full stack trace; other layers can propagate the exception or log concise events with the same request ID.

## Using Request IDs and Trace IDs for Lookup

Clients need a reference identifier they can give to support teams. The request ID should be generated at the gateway or ingress filter, placed in the logging context, and returned in a response header. If a request lacks a valid ID, the server generates a new one. Never echo a client-supplied header value verbatim without validating its length and allowed characters.

A simple filter illustrating how to attach a request ID to MDC:

~~~java
import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
class RequestIdFilter extends OncePerRequestFilter {

    static final String HEADER = "X-Request-Id";
    static final String MDC_KEY = "requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        MDC.put(MDC_KEY, requestId);
        response.setHeader(HEADER, requestId);

        try {
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove(MDC_KEY);
        }
    }
}
~~~

This example generates a fresh request ID for every request to avoid trusting client-supplied data. In systems with a gateway or tracing infrastructure, you can use a validated, standardized trace context instead of generating an independent ID. Always clear the MDC inside `finally` so pooled servlet threads do not carry a previous request's ID into subsequent requests.

`RequestIdProvider` in the advice example should read the same `MDC_KEY` set by the filter; if no request context exists, the provider can generate a new ID. Register the filter before the Spring Security filter chain (for instance, using the precedence shown in the snippet) if authentication/authorization errors should also carry the request ID in headers and logs.

Request IDs and trace IDs play distinct roles: a request ID identifies a single request in the support contract; a trace ID links spans across multiple services. You can include either or both in logs, but never expose full trace/span metadata or internal details in the error body.

## Errors Occurring Before Controllers

`@RestControllerAdvice` only handles exceptions within Spring MVC's processing scope. Several errors happen before a request reaches a controller:

- Authentication filters rejecting credentials.
- Authorization filters blocking requests.
- CSRF filters rejecting requests.
- Gateways or reverse proxies returning errors.
- Servlet containers or network layers raising errors.

These cases do not necessarily pass through controller advice. Configure Spring Security's `AuthenticationEntryPoint` and `AccessDeniedHandler` to use the same Problem Details factory or response policy:

~~~java
http.exceptionHandling(errors -> errors
        .authenticationEntryPoint(problemAuthenticationEntryPoint)
        .accessDeniedHandler(problemAccessDeniedHandler));
~~~

`AuthenticationEntryPoint` typically returns `401` for unauthenticated requests; `AccessDeniedHandler` returns `403` for authenticated callers lacking permission. Both handlers must avoid returning exception messages or stack traces. If a gateway handles upstream errors, the gateway must enforce the same policy.

## Error Representations and Spring HATEOAS

Error responses can still provide helpful navigation, but should publish only safe, client-meaningful links. For example, a problem type can have a public documentation URI, or a custom error contract can include a `help` relation pointing to troubleshooting instructions.

With RFC 9457 `ProblemDetail`:

- Use the `type` URI to identify the error category and point to public documentation.
- Use the `code` extension for stable client-side error recognition.
- Use `requestId` so users can share a lookup code with support.
- Only add extensions such as `retryAfter` or `fieldErrors` when there is a clear contract and safe data.
- Never add `stackTrace`, `exceptionClass`, `internalUrl`, or `debugContext`.

`ProblemDetail` does not automatically turn extension properties into HAL `_links`. If an API wants to return a HAL error representation with `_links`, define a separate representation extending `RepresentationModel` and document that media type/contract. Never arbitrarily mix `application/problem+json` and `application/hal+json` in the same response.

A `help` link can lead to a documentation page explaining the error. Never place tokens, session IDs, or internal admin URLs in links. Guidance links must also never disclose resources the caller is not permitted to view.

## Content Negotiation for Errors

If the API uses Problem Details, standardize on `application/problem+json` for error responses. Clients may send `Accept: application/hal+json` for success responses; when an error occurs, the server still needs a documented, consistent error contract.

Never return an HTML error page or whitelabel page when clients expect JSON. Test both requests with `Accept: application/problem+json` and regular API requests to ensure errors do not expose container debug pages.

The HTTP status must reflect the nature of the error:

| Situation | Common Status | Public Information |
| --- | --- | --- |
| Invalid request | `400` | Error code and safe validation description. |
| Unauthenticated | `401` | Appropriate challenge info, no stack trace. |
| Insufficient permissions | `403` | Access denied message. |
| Resource not found | `404` | Resource-not-found error code. |
| State conflict | `409` | Current state does not allow the operation. |
| Unexpected error | `500` | Generic message and request ID. |
| Dependent service temporarily unavailable | `503` | Retry-later message; `Retry-After` if appropriate. |

Never return status `200` simply because an error object was serialized. Clients, proxies, and monitoring rely on the status code for retries, circuit breakers, and error classification.

## Testing to Ensure Stack Traces Never Leak

Tests should verify more than just status `500`. Assert that the body contains no internal fields or strings, the content type is right, and the request ID is present.

MockMvc example:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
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
class ErrorDisclosureTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void unexpectedFailureDoesNotExposeInternalDetails() throws Exception {
        mockMvc.perform(get("/api/test/fail")
                        .accept(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(status().isInternalServerError())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(header().exists("X-Request-Id"))
                .andExpect(jsonPath("$.type").exists())
                .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
                .andExpect(jsonPath("$.requestId").exists())
                .andExpect(content().string(not(containsString("stackTrace"))))
                .andExpect(content().string(not(containsString("java.lang."))))
                .andExpect(content().string(not(containsString("SQLException"))))
                .andExpect(content().string(not(containsString("password"))));
    }
}
~~~

The `/api/test/fail` endpoint is a test-only endpoint that intentionally throws an exception containing a sensitive string in its message. Never add a similar diagnostic endpoint in production. Use a test-only controller or mock service to trigger the failure without adding routes to the deployed application.

Also include tests verifying that:

- Known business errors return the right status and error code without leaking internal messages.
- Validation errors do not serialize rejected values or the full request object.
- `401`/`403` errors from Spring Security also use the safe error format.
- Responses contain no `trace`, `exception`, `cause`, `stackTrace`, SQL, or file paths.
- The request ID matches across headers and body and appears in logs.
- Production configuration does not enable `include-stacktrace`, `include-message`, or `include-exception`.
- Unmatched `Accept` headers do not fall back to an HTML debug page.

In tests, use an exception whose message deliberately contains a marker such as `SECRET_MARKER` or `INTERNAL_SQL` to prove the marker does not appear in the response. You can use `LogCaptor` or a test appender to verify the stack trace is logged server-side with the request ID without putting internal log data in body assertions.

## Common Pitfalls

| Bad Practice | Risk | Fix |
| --- | --- | --- |
| Returning `exception.getMessage()` in `detail` | Message may contain SQL, paths, or user input. | Use controlled public messages. |
| Adding stack traces to extension fields | Exposes classes, methods, dependencies, and source paths. | Log stack traces only on the server. |
| Enabling `include-stacktrace=always` | Error endpoint discloses internals. | Set `never` in production and test the config. |
| Relying only on `@RestControllerAdvice` for all errors | Filter/gateway errors can take another path. | Configure Security handlers and gateway error policies. |
| Returning Java exception names as error codes | Contract couples to implementation and breaks easily. | Use stable public error codes. |
| Logging all request headers/bodies | May store tokens, cookies, or personal data. | Log selectively and mask sensitive data. |
| Omitting request IDs | Hard to troubleshoot incidents when responses show only generic messages. | Generate correlation IDs and include them in logs/responses. |
| Mixing Problem Details and HAL without a contract | Clients do not know how to parse error links. | Pick a clear media type and error schema. |

## Safe Error Handling Workflow

When an exception occurs, the handling flow should be:

1. Identify the error category and appropriate HTTP status.
2. For known errors, build a `ProblemDetail` using a public error code.
3. For unexpected errors, generate or retrieve a normalized request ID.
4. Log the exception and stack trace to controlled server-side logs.
5. Build a body containing only `type`, `title`, `status`, safe `detail`, `instance`, and permitted extensions.
6. Return `application/problem+json` along with the request ID if specified by the contract.
7. Test that the body contains no stack traces, exception messages, or internal data.

## Design Principles

- Never serialize exceptions, causes, or stack traces directly into production responses.
- Never use exception messages as `detail` unless validated and translated into safe public text.
- Use `ProblemDetail`/RFC 9457 to standardize errors and keep error codes stable.
- Log stack traces server-side with a request ID/trace ID and enforce log access controls.
- Set Spring Boot error inclusion settings to non-disclosing modes.
- Customize framework errors via `ResponseEntityExceptionHandler` and business errors via `@RestControllerAdvice`.
- Configure `AuthenticationEntryPoint` and `AccessDeniedHandler` for errors originating in the security filter chain.
- Only publish safe documentation or recovery links; never put credentials or internal URLs in error representations.
- Keep the error media type and HTTP status consistent.
- Test response bodies, headers, security errors, and log correlation.

Avoiding stack trace exposure is part of error contract design, not just disabling a debug setting. Spring `ProblemDetail` helps the API return structured information; `@RestControllerAdvice` centralizes exception mapping; Spring Boot error settings prevent default error attributes from leaking internals; and logging with request IDs still lets operations trace root causes. Keeping a strict boundary between public responses and internal logs makes the API helpful to clients while minimizing system information leakage.
