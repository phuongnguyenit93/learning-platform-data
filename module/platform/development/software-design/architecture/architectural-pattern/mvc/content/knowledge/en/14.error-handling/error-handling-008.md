# Preventing Technical Detail Leakage Through Error Responses

When a request fails, a web application needs to tell users what happened and what they can do next. However, error responses can also accidentally disclose internal system structure: stack traces, SQL queries, table names, server paths, class names, library versions, configuration details, or sensitive data.

In the **Model–View–Controller (MVC)** pattern, errors can arise in many places: data binding in the Controller, business rules in the Model, queries in repositories, external service integrations, or View rendering. Good design turns internal errors into responses suited to users and protocols while keeping full diagnostic data in a controlled internal channel.

The key principle is that **public responses and internal diagnostics serve two different purposes**. Users need stable error codes, understandable messages, and ways to proceed. Developers need exceptions, stack traces, trace IDs, and technical context to investigate. Never send full internal diagnostic data to browsers or API clients.

## 1. Why Error Responses Can Expose the System

Some applications during development return raw exception details directly to the client:

~~~text
HTTP 500 Internal Server Error

org.hibernate.exception.SQLGrammarException:
could not execute statement

Caused by: java.sql.SQLSyntaxErrorException:
Table 'shop.customer_account' doesn't exist

at com.example.shop.persistence.CustomerRepository.findByEmail(...)
at com.example.shop.web.RegistrationController.submit(...)
...
~~~

This information can reveal:

- That the application uses Java, Hibernate, and a specific database engine.
- Internal schema or table names.
- Source code package, class, and method names.
- Execution paths and application layering.
- Queries or data involved in the failed operation.

Attackers can use those details to narrow reconnaissance, identify technologies, and look for known vulnerabilities. Even without a direct flaw, internal information can assist follow-up attacks.

And it is not only `500` errors that pose risks. Validation notices, login failures, missing-resource errors, or integration errors can also leak data if the application returns verbatim information from exceptions or external systems.

## 2. Classify Information Before Returning Errors

Before designing an error response, distinguish what belongs to the client from what belongs strictly to internal systems.

| Information Type | Safe to Return to Client? | Example |
|---|---|---|
| HTTP status | Yes | 400, 401, 403, 404, 409, 500 |
| Stable public error code | Yes | ORDER_NOT_FOUND, VALIDATION_FAILED |
| User-guiding message | Yes | "Submitted information is invalid." |
| Invalid field name | Yes, if safe | email, quantity |
| Stack trace | No | Class names, methods, line numbers |
| SQL queries and table names | No | select from customer_account |
| Server file or directory paths | No | Internal configuration paths |
| Hostnames, internal IPs, topology | No | Node names, database addresses |
| Environment variables and config | No | Database URL, secret key |
| Tokens, cookies, passwords, OTPs | No | Authorization header, session ID |
| Unrelated personal data | No | Another user's email, payment details |
| Random trace ID | May be | Reference code for support lookup |

User-facing messages should describe the problem at the appropriate level. For example, "Unable to complete the operation right now. Please try again later." is safer than displaying a verbatim database connection error.

Public error codes must be stable and contain no implementation details. Do not use Java exception names as API error codes because changing frameworks or refactoring internal classes will break external contracts.

## 3. Separating Public Responses from Internal Diagnostics

Error handling typically produces two outputs:

1. **Public response:** HTTP status, error code, safe message, invalid fields if appropriate, and trace ID.
2. **Internal diagnostics:** original exception, stack trace, deep cause, sanitized query details, and necessary request context.

~~~mermaid
flowchart TD
    R[Request] --> C[Controller / Use case]
    C -->|Exception| H[Exception Handler]
    H --> S[Classify and map error]
    S --> P[Safe client response]
    S --> L[Internal log / tracing]
    P --> U[Browser or API client]
    L --> O[Controlled observability system]
~~~

An exception handler is the right boundary to convert exceptions into responses. The handler should not include exception messages, causes, or stack traces in responses merely because they are available.

Internal log channels must also be protected. Just because information is withheld from clients does not mean it can be logged raw. Stack traces or SQL queries can contain parameters, emails, tokens, or personal data. Restrict access permissions, retention periods, and sensitive logged content.

## 4. Use HTTP Statuses Matching the Error Category

Status codes help clients understand the error category and choose the next action. Never return `200` for every case just because the server generated an error page.

| Status | Common Meaning | Example in MVC |
|---|---|---|
| 400 Bad Request | Invalid or malformed request | Invalid JSON, unconvertible parameter type |
| 401 Unauthorized | Unauthenticated or invalid credentials | Expired session, missing credentials |
| 403 Forbidden | Authenticated but not permitted | User lacks permission to perform action |
| 404 Not Found | Resource or route not found | No order with requested ID |
| 405 Method Not Allowed | Route exists but HTTP method unsupported | Sending POST to a GET-only endpoint |
| 409 Conflict | Conflict with current state | Order already shipped so cannot cancel |
| 422 Unprocessable Content | Understandable content failing processing rules | Some APIs use this for validation/business errors |
| 429 Too Many Requests | Too many requests sent | Login attempt limit exceeded |
| 500 Internal Server Error | Unexpected server error | Programming bug or unhandled infrastructure failure |
| 503 Service Unavailable | Service temporarily unavailable | Critical dependency under maintenance or overloaded |

Choosing `400` or `422` for validation depends on the API contract. For HTML forms, the server may return the form page with `400` or another status per application convention. What matters is consistency between status and response content.

Sometimes applications return `404` for a resource a user is not allowed to know exists, instead of `403`. That is an anti-enumeration choice; apply it consistently and do not let differing messages reveal existence.

## 5. Do Not Return Exception Messages Directly

The following snippet easily leaks data:

~~~java
@ExceptionHandler(Exception.class)
public ResponseEntity<String> handle(Exception ex) {
    return ResponseEntity
            .status(500)
            .body(ex.getMessage());
}
~~~

Exception messages can contain SQL, filenames, internal URLs, request data, or details from external services. Some libraries include query parameters or input values directly inside error messages.

Do not try to fix this merely by substring trimming or replacing a few sensitive words. A safer way is mapping error types to predefined messages:

~~~java
public record ApiError(String code, String message) {}

@ExceptionHandler(Exception.class)
public ResponseEntity<ApiError> handleUnexpected(
        Exception exception
) {
    return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(new ApiError(
                    "INTERNAL_ERROR",
                    "An error occurred. Please try again later."
            ));
}
~~~

This example illustrates public output. In a real application, the handler must record the internal failure with a trace ID and safe logging; that is covered in subsequent sections.

## 6. Use Stable Error Codes Instead of Exception Names

An application can have many internal exceptions:

- `OrderNotFoundException`
- `OrderAlreadyShippedException`
- `InventoryUnavailableException`
- `PaymentGatewayTimeoutException`
- `DataIntegrityViolationException`

Do not return raw class or package names to clients. Instead, define public error codes matching contract semantics:

| Internal Exception | Public Error Code | Safe Message |
|---|---|---|
| `OrderNotFoundException` | `ORDER_NOT_FOUND` | Order not found. |
| `OrderAlreadyShippedException` | `ORDER_CANNOT_BE_CANCELLED` | Order cannot be cancelled right now. |
| `InventoryUnavailableException` | `ITEM_UNAVAILABLE` | Product currently lacks sufficient quantity. |
| `PaymentGatewayTimeoutException` | `PAYMENT_TEMPORARILY_UNAVAILABLE` | Payment could not be confirmed yet. Please check order status before retrying. |
| Unexpected error | `INTERNAL_ERROR` | An error occurred. Please try again later. |

Stable error codes let clients show messages, log analytics, or decide whether to allow retries without coupling to exception classes. Avoid encoding sensitive information or user IDs into error codes.

## 7. Standardizing API Errors with Problem Details

For HTTP APIs, RFC 9457 Problem Details (succeeding RFC 7807) can be used. This format provides standard fields:

- `type`: URI identifying the problem type.
- `title`: short summary.
- `status`: HTTP status.
- `detail`: safe explanation for the specific occurrence.
- `instance`: URI referencing the specific problem occurrence.

Applications can add extension fields such as `code` or `traceId`, provided they do not expose internal details.

Response example:

~~~json
{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The order does not exist or you do not have permission to access it.",
  "instance": "/api/orders/ORD-1001",
  "code": "ORDER_NOT_FOUND",
  "traceId": "8f1c4c2d9a6e"
}
~~~

`instance` should be a controlled path, omitting query strings that could carry sensitive data. Do not place stack traces, SQL queries, exception messages, or request bodies in extension fields.

### 7.1. Spring Framework Example

Spring Framework 6 supports `ProblemDetail`. `@RestControllerAdvice` can map exceptions:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException exception,
            HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The order does not exist or you do not have permission to access it."
        );
        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"
        ));
        problem.setTitle("Order not found");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_NOT_FOUND");
        problem.setProperty("traceId", TraceIds.current());

        return ResponseEntity
                .status(HttpStatus.NOT_FOUND)
                .body(problem);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(
            Exception exception
    ) {
        String traceId = TraceIds.current();
        logUnexpected(exception, traceId);

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "An error occurred. Please try again later."
        );
        problem.setTitle("Server error");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("traceId", traceId);

        return ResponseEntity
                .status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(problem);
    }
}
~~~

`TraceIds` and `logUnexpected` are illustrative components to be implemented using your application's tracing/logging setup. In real code, MDC or a tracing framework retrieves the trace ID. The handler does not use `exception.getMessage()` as `detail`.

On older Spring Boot or Spring Framework versions, creating Problem Details and supporting configuration may differ. Check your project's version documentation instead of copying incompatible annotations or APIs.

## 8. Handling Errors for HTML Views and JSON APIs

An MVC app can serve both HTML and JSON. Both channels need different error responses:

- HTML usually returns an error page with layout, message, and back-navigation guidance.
- APIs return JSON matching a stable error contract with HTTP status.

Do not return an HTML 500 error page to a client waiting for JSON, or dump raw internal JSON into a browser as a contextless page.

### 8.1. HTML Error Pages

With Spring MVC, `@ControllerAdvice` or an error controller can return a View:

~~~java
@ControllerAdvice(basePackages = "com.example.web.html")
public class HtmlExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ModelAndView orderNotFound() {
        ModelAndView view = new ModelAndView("errors/404");
        view.setStatus(HttpStatus.NOT_FOUND);
        view.addObject(
                "message",
                "The requested content was not found."
        );
        view.addObject("traceId", TraceIds.current());
        return view;
    }

    @ExceptionHandler(Exception.class)
    public ModelAndView unexpected(Exception exception) {
        String traceId = TraceIds.current();
        logUnexpected(exception, traceId);

        ModelAndView view = new ModelAndView("errors/500");
        view.setStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        view.addObject(
                "message",
                "An error occurred. Please try again later."
        );
        view.addObject("traceId", traceId);
        return view;
    }
}
~~~

This example illustrates HTML error pages. If the same app includes REST controllers, organize advices by package or controller type so API errors are not accidentally turned into Views. Separate advices can be used for HTML and API, or a strategy honoring `Accept` headers.

Error templates render only controlled messages:

~~~html
<main>
    <h1>Unable to complete request</h1>
    <p th:text="${message}">
        An error occurred. Please try again later.
    </p>
    <p>
        Support code:
        <code th:text="${traceId}">trace-id</code>
    </p>
</main>
~~~

Use the template engine's default escaping. Never place exceptions or stack traces in the View's model.

### 8.2. JSON Responses

REST controllers can use a separate `@RestControllerAdvice` to return Problem Details. If the framework supports content negotiation, test requests with `Accept: application/json`, `Accept: text/html`, and requests with no `Accept` header.

## 9. Map Known Errors Specifically

Do not use one generic handler for every exception if the application can distinguish common cases. Specific mapping yields more accurate statuses and messages.

| Scenario | Appropriate Handling |
|---|---|
| Order not found | 404 and code `ORDER_NOT_FOUND` |
| Order cannot be cancelled because shipped | 409 and code `ORDER_CANNOT_BE_CANCELLED` |
| Form missing email | Return form with field error, or 400/422 for API |
| Unauthenticated | 401 or redirect to login page per channel |
| Insufficient permissions | 403 or 404 per anti-enumeration policy |
| Payment service temporarily failing | 503 or clearly defined business error; do not leak internal endpoint |
| Unexpected error | 500 with generic message and trace ID |

For payment timeouts, do not let clients retry immediately by default without knowing whether the transaction succeeded. Responses should guide checking transaction status or use proper idempotency mechanisms to avoid duplicate payments.

## 10. Validation Errors Must Not Reflect Sensitive Data

Validation errors usually need to indicate which field requires fixing. However, do not unconditionally echo back every rejected value.

Safe response example:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Invalid data",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "fieldErrors": [
    {
      "field": "email",
      "code": "EMAIL_INVALID",
      "message": "Please enter a valid email address."
    },
    {
      "field": "password",
      "code": "PASSWORD_POLICY",
      "message": "Password does not meet requirements."
    }
  ]
}
~~~

Never echo back passwords, OTPs, tokens, or payment values. For ordinary text fields, when preserving entered input is needed, consider re-rendering through a form object with escaped output. For secret fields, require the user to re-enter them.

Validation messages should be predefined or derived from stable error codes. Never pass raw binding exception text or client-supplied values straight into messages unchecked.

## 11. Safe Internal Logging

Withholding stack traces from clients does not mean ignoring errors. Developers need enough information to investigate without recording excessive sensitive data.

A structured error log entry can include:

- Timestamp.
- Trace ID or correlation ID.
- Internal or public error code.
- Exception class.
- Normalized use-case or route name.
- HTTP method and status.
- Processing duration.
- Minimized or pseudonymized identifiers if needed.

Do not log:

- Passwords, OTPs, session IDs, access tokens, refresh tokens.
- Cookies or `Authorization` headers.
- Full request bodies if they contain personal or payment data.
- Secrets, connection strings, or environment variables.
- Unsanitized SQL parameters containing user data.

### 11.1. Logging with Trace ID Example

~~~java
private static final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

private void logUnexpected(Exception exception, String traceId) {
    log.error(
            "Unhandled request failure traceId={} exceptionType={}",
            traceId,
            exception.getClass().getName(),
            exception
    );
}
~~~

This example logs the stack trace into internal logs. Use only when the logging system has proper access controls and retention limits; verify whether exceptions or libraries embed sensitive data in messages or SQL. For certain errors holding sensitive info, log sanitized details or metadata plus trace ID only.

### 11.2. Using MDC or Tracing Context

MDC (Mapped Diagnostic Context) attaches the trace ID to logs within the same execution context:

~~~java
try {
    MDC.put("traceId", traceId);
    filterChain.doFilter(request, response);
} finally {
    MDC.remove("traceId");
}
~~~

This is a simplified example for synchronous Servlet filters. For async requests or reactive stacks, context may not automatically cross threads; use the framework's or tracing library's context propagation mechanism. Always clear MDC in `finally` to prevent data from one request leaking into another when threads are reused.

If accepting a correlation ID from a client header, validate format and enforce length limits; never trust arbitrary values in logs because doing so risks log injection or skewed tracing. Generate new IDs at the gateway or application and only trust upstream IDs from verified sources.

## 12. Keep Development Configurations Out of Production

Frameworks often offer detailed error-display modes for development. Those settings are helpful on developer machines yet dangerous in production.

In Spring Boot, review these properties:

~~~properties
server.error.include-message=never
server.error.include-binding-errors=never
server.error.include-stacktrace=never
server.error.include-exception=false
~~~

These properties restrict default error content Spring Boot includes in error responses. Exact names and behavior can vary by version; consult your project's version docs. They also do not replace custom exception handlers: custom handlers can still accidentally return stack traces or exception messages.

Configuration guidelines:

- Do not enable developer error pages or public debug endpoints in production.
- Never expose stack traces via error pages, actuator, or unprotected internal endpoints.
- Keep secrets out of config objects that could serialize into error responses.
- Configure reverse proxies and API gateways with safe error pages as well.
- Omit headers revealing server/framework versions unless necessary.
- Use explicit environment configs and verify effective settings on deployment.

## 13. Jakarta Servlet Error Pages

For traditional Servlet apps, error pages can be declared in `web.xml`:

~~~xml
<error-page>
    <error-code>404</error-code>
    <location>/WEB-INF/views/errors/404.jsp</location>
</error-page>

<error-page>
    <error-code>500</error-code>
    <location>/WEB-INF/views/errors/500.jsp</location>
</error-page>
~~~

The Servlet container may provide error attributes such as:

- `jakarta.servlet.error.status_code`
- `jakarta.servlet.error.request_uri`
- `jakarta.servlet.error.exception`
- `jakarta.servlet.error.exception_type`
- `jakarta.servlet.error.message`

These attributes help internal handling, but should not be rendered verbatim into JSPs. Error pages should use only the status and controlled messages. Request URIs must also avoid exposing sensitive query strings.

If the app calls `sendError`, the container may dispatch to the configured error page. Check the actual response status and ensure the error page does not overwrite the status back to `200`.

## 14. Avoiding Secondary Errors During Error Handling

Error handlers are application code too and can fail themselves. Watch out for:

- Error templates accessing the database or lazy entities and failing again.
- Handlers calling an external service to fetch messages when that service is also down.
- Failing log appenders slowing requests down significantly.
- Partially committed responses where status or body can no longer be changed.
- Handlers catching `Exception` and returning `200`, hiding failures from monitoring.
- Handlers placing the raw exception message inside a `detail` field.

Error pages should have minimal dependence on databases and external services. Keep error templates simple, require minimal input data, and provide minimal fallbacks if the error handler itself fails.

If a response is already partially committed, the app may be unable to swap in JSON or a new error page. In that case, log with trace ID and end processing cleanly; do not append an error document onto an already started body.

## 15. Protecting Information in URLs, Headers, and Metadata

Even when the error body is safe, other parts of an HTTP response can leak data:

- Redirect URLs may contain tokens or user data.
- `Location` headers may point to internal hostnames.
- Debug headers may reveal node names, versions, or file paths.
- Cookies may be echoed in logs or error reports.
- `instance` in Problem Details may contain sensitive query strings.

Use relative URLs or configured public hostnames; never read arbitrary host headers from requests to build error links. Include only required headers in responses and avoid reflecting uncontrolled client inputs.

## 16. Testing to Confirm No Technical Details Leak

An error page might look fine visually while the response still contains a stack trace inside HTML comments, scripts, JSON metadata, or headers. Therefore, inspect actual response contents.

### 16.1. Testing Status and Error Contract

- Not-found errors return `404`.
- Business conflict errors return `409`.
- Unexpected errors return `500`.
- APIs return the right content type and Problem Details structure.
- Public error codes are stable and independent of exception names.

### 16.2. Testing Against Information Leakage

Create an exception with a simulated message containing internal markers, e.g.:

~~~text
SECRET_MARKER database.internal.local /srv/app/config/password
~~~

Send an error-triggering request and verify the response does not contain:

- `SECRET_MARKER`.
- `database.internal.local`.
- Path `/srv/app/config/password`.
- Stack traces or internal package names.
- SQL, table names, or configuration details.

Also verify that the public message and trace ID still appear properly.

### 16.3. Example with MockMvc

~~~java
@WebMvcTest(OrderApiController.class)
@Import(ApiExceptionHandler.class)
class ApiErrorResponseTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderQueryService orderQueryService;

    @Test
    void unexpectedErrorDoesNotExposeInternalDetails() throws Exception {
        given(orderQueryService.getDetail("ORD-1"))
                .willThrow(new IllegalStateException(
                        "SECRET_MARKER database.internal.local"
                ));

        mockMvc.perform(get("/api/orders/ORD-1")
                        .accept(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(status().isInternalServerError())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_PROBLEM_JSON
                ))
                .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
                .andExpect(jsonPath("$.detail")
                        .value("An error occurred. Please try again later."))
                .andExpect(content().string(
                        not(containsString("SECRET_MARKER"))
                ))
                .andExpect(content().string(
                        not(containsString("database.internal.local"))
                ));
    }
}
~~~

This is an illustrative test; endpoint names, services, and content-type configurations should match your project. Besides the body, verify headers, redirect locations, and HTML responses if the app serves multiple channels.

### 16.4. Testing by Environment

Run tests with production configuration or equivalent settings to verify:

- Stack traces do not appear.
- Messages and binding details are not exposed unintentionally.
- Whitelabel/developer error pages are disabled if inappropriate.
- Internal logging still captures errors and trace IDs.
- Error handlers work even when the database or external services are down.

## 17. Process for Safe Error Design and Handling

When adding a new error flow, follow this sequence:

1. **Identify the cause:** binding, validation, business, authorization, not-found, or technical error.
2. **Choose the status code:** based on HTTP semantics and the endpoint contract.
3. **Define a public error code:** stable, without class names or internal details.
4. **Write a safe message:** tell users just enough to understand the next step.
5. **Select response channel:** HTML View, redirect, JSON, or Problem Details.
6. **Log internal diagnostics:** trace ID, exception, and sanitized context.
7. **Check sensitive data:** body, headers, URL, cookies, logs, and error metadata.
8. **Test responses:** status, content type, schema, and forbidden strings absent.
9. **Check production settings:** disable debug details and verify gateway/error pages.

For side-effecting operations like payments or order creation, add idempotency and status checks before instructing clients to retry.

## 18. Error Response Review Checklist

- [ ] Clients receive only controlled status, error codes, and messages.
- [ ] No stack traces, exception messages, or cause chains returned.
- [ ] No SQL, table names, server paths, hostnames, or configurations returned.
- [ ] No passwords, OTPs, cookies, tokens, or unnecessary personal data returned.
- [ ] HTML and JSON have channel-appropriate error handling strategies.
- [ ] Public error codes do not depend on internal exception names.
- [ ] Status codes accurately reflect error categories.
- [ ] Validation responses do not reflect secret fields or sensitive rejected values.
- [ ] Trace IDs are safely generated/validated and usable to look up logs.
- [ ] Internal logs have appropriate access control, retention, and redaction.
- [ ] Error pages do not depend on databases or failure-prone services.
- [ ] Production configuration hides debug details.
- [ ] Reverse proxies and gateways do not return detailed error pages.
- [ ] Tests verify both required info and forbidden strings.

## Conclusion

Preventing technical detail leakage through error responses means maintaining a boundary between public information and internal diagnostics. In MVC, Controllers or exception handlers classify errors and select appropriate HTTP statuses, error codes, and View/JSON formats; internal logs retain investigative context with proper access controls and redaction. Never return stack traces, SQL, server paths, configurations, tokens, or raw exception messages to clients. Use stable error codes, trace IDs, Problem Details for APIs when appropriate, safe production configuration, and tests checking actual response contents. This organization gives users clear guidance while giving developers the data needed to diagnose root causes.
