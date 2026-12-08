# Distinguishing User-Facing Messages from Diagnostic Information

## Objectives

When an operation in an MVC application fails, the system usually needs to communicate information to two distinct audiences. Users need to know what happened and what they can do next. Developers or operators need enough technical data to find the root cause, assess impact, and resolve the incident.

These two needs serve different purposes. Displaying raw exceptions, SQL queries, or stack traces to users can expose internal details and make messages confusing. Conversely, if logs record only a vague line like "An error occurred", operations teams lack sufficient evidence to investigate.

This lesson explains how to separate user-facing messages from diagnostic information, design error codes, write structured logs, correlate requests with logs using correlation IDs, handle exceptions in MVC, and protect sensitive data. Examples use Java and Spring.

After completing this lesson, you will be able to:

- Explain the purpose and target audience of both types of error information.
- Write concise, safe, and actionable user-facing messages.
- Design stable error codes independent of translated text.
- Record diagnostic information sufficient for investigation without leaking secrets.
- Map errors in Controllers and exception handlers per client type.
- Use request IDs or trace IDs to link responses with logs.
- Test display content, logs, and data protection policies.

## 1. Two Types of Information Serving Two Purposes

A single error often requires two different expressions.

A **user-facing message** helps the person using the application understand the outcome of an action. It should answer practical questions: did the action succeed, what needs to be corrected or retried, and whether the user needs to contact support.

**Diagnostic information** helps developers and operators identify the technical cause. It may include exception type, stack trace, involved service or dependency, request ID, transaction state, internal error code, and other useful attributes.

For example, when an external payment service stops responding:

| Information Type | Appropriate Content |
|---|---|
| User-facing message | "Unable to process payment right now. Please try again in a few minutes. Reference code: RQ-7F31." |
| Diagnostic information | Timeout calling payment provider, internal endpoint, 5-second duration, request ID, exception cause, service version, and retry state |

Users do not need to know internal hostnames, package structures, SQL statements, or the Java class that threw the exception. Operations teams need those details when they help with investigation.

### Do Not Use One Message for Every Audience

A generic message like "System error" may be safe, yet it does not tell the user what to do next. Conversely, dumping raw exception details into the UI leaks internal structure and misleads users.

Generate two outputs from the same classified error:

    Request
       |
       v
    Controller / Application
       |
       v
    Error classification
       |
       +----------------------+
       |                      |
       v                      v
    User response         Diagnostic event
       |                      |
       v                      v
    HTML / JSON           Log / Trace / Alert
    message + code        exception + context

Both outputs can share an error code or request ID to link together, while their content and level of detail stay tailored to each audience.

## 2. Determining What User-Facing Messages Must Answer

Good messages do not merely announce that an error occurred. They help users decide their next step.

A message typically has three parts:

1. **Outcome:** the operation failed, is incomplete, or is still processing.
2. **Guidance:** whether the user should fix data, check permissions, retry, or wait for results.
3. **Reference code:** if support is needed, provide a code for operations to look up.

Examples:

| Scenario | Appropriate Message |
|---|---|
| Malformed email | "Please enter a valid email address." |
| Session expired | "Your session has expired. Please log in again." |
| Resource not found | "This order was not found or you cannot access it." |
| State conflict | "The order has changed. Please reload the page to see the latest status." |
| Service temporarily unavailable | "The service is busy. Please try again later. Reference code: RQ-7F31." |
| Unexpected error | "An error occurred while processing the request. Please try again or contact support with your reference code." |

### State the Next Action Clearly

"Invalid data" is too vague if the application can point to the exact field to fix. "Action failed" is likewise insufficient if the user can resolve it by reloading data or logging in again.

However, not every error can be explained in detail. When disclosing whether a resource exists creates a security risk, use the same message for both not-found and unauthorized cases.

### Avoid Blaming the User

Use sentences describing the state or specific instructions. Avoid phrasing like "You did something wrong" or "Your request is broken". Users need to know what to fix, not be blamed.

### Distinguish Errors from Normal States

Not every undesired outcome is a technical error. For example:

- A full course is an expected business outcome.
- A search returning no matches is a valid empty state.
- A user lacking permissions is an access-control outcome.
- An unexpected database disconnection is an infrastructure error.

Proper classification selects the right message, HTTP status, log level, and alerting behavior.

## 3. What Diagnostic Information Is Needed?

Diagnostic data must help answer: where did the error occur, in which request, when, which component was affected, and can it be reproduced?

Depending on error type, logs may include:

- Timestamp and severity level.
- Event name or internal error code.
- Request ID, trace ID, or correlation ID.
- HTTP method and route template.
- Use case or application service name.
- Exception type and stack trace.
- Involved dependency, such as database or payment provider.
- Processing duration and retry attempt count.
- Transaction status or operation outcome if known with certainty.
- Application version, deployment environment, and handling instance.

Not every log entry needs every field. A validation error usually does not need a stack trace. A dependency timeout may need duration, dependency name, and retry count. An unexpected bug needs a stack trace to locate where it originated.

### Log Facts, Not Just Conclusions

A log like "Payment error" is insufficient for investigation. A solid log entry captures the event and key attributes:

    {
      "level": "ERROR",
      "event": "payment_provider_timeout",
      "requestId": "rq-7f31",
      "useCase": "CreatePayment",
      "dependency": "payment-provider",
      "durationMs": 5000,
      "attempt": 2,
      "exceptionType": "SocketTimeoutException"
    }

This is a structural example, not a real log line. Use consistent field names and event codes so log tooling can filter, group, and aggregate.

### Do Not Log Every Exception at Every Layer

If Controller, Application Service, Repository, and the global exception handler all log the same exception, a single error creates multiple duplicate records. That raises costs and skews incident counts.

Normally, the layer with enough context to decide the error must be recorded takes responsibility for logging. Lower layers can enrich context by throwing exceptions with the root cause or returning explicit error outcomes, rather than logging and rethrowing the same error.

Never catch an exception and ignore it. If you can handle it, turn it into an intentional result or fallback; if not, let it propagate to the proper handling boundary.

## 4. Designing Stable Error Codes

An error code is a machine-readable identifier for an error category. It lets clients and operations identify errors independently of phrasing or display language.

Example:

| Error code | Meaning | Possible User Message |
|---|---|---|
| VALIDATION_FAILED | Input data does not meet the contract | "Please review the highlighted fields." |
| RESOURCE_NOT_FOUND | Resource not found or cannot be disclosed | "The requested content was not found." |
| ACCESS_DENIED | User is not allowed to perform action | "You do not have permission to perform this action." |
| STATE_CONFLICT | Current state disallows action | "Data has changed. Please reload and try again." |
| DEPENDENCY_UNAVAILABLE | Dependency temporarily unavailable | "The service is busy. Please try again later." |
| INTERNAL_ERROR | Unexpected error | "An error occurred. Please contact support if the issue persists." |

Error codes should be:

- Stable across wording revisions.
- Unambiguous and non-overlapping.
- Documented for clients if clients branch on codes.
- Free of sensitive information or implementation details.
- Consistently mapped to HTTP statuses and appropriate messages.

Do not use exception class names as public error codes. Renaming an internal class should not force clients to change. Internal error codes can be more granular than public ones; the two do not have to be identical.

### Separating Error Codes from Translations

Do not use display prose strings as conditional keys in frontend code. One error code can be rendered in multiple languages:

    errorCode = "VALIDATION_FAILED"
    message.vi = "Vui lòng kiểm tra lại dữ liệu."
    message.en = "Please review the submitted information."

With server-side rendering, messages can be resolved from a message bundle by locale. With APIs, either return the error code plus a default message, or let clients translate using a published catalog. Pick one convention and stay consistent.

## 5. Mapping Errors in MVC Architecture

Errors can originate across multiple layers:

- Binding or validation when reading the request.
- Application Service when orchestrating the use case.
- Domain Model when an action violates an invariant.
- Repository when querying or saving data fails.
- Adapter when calling an external service.
- View rendering or serialization when producing the response.

Each layer should express errors at a level matching its responsibility. The Controller or exception handler at the web boundary translates errors into HTTP responses and user messages.

### Error Handling Flow

    HTTP request
         |
         v
    Controller
         |
         v
    Application Service
         |
         +----> Domain / Repository / Adapter
         |                  |
         |                  v
         |              Exception
         |                  |
         +<-----------------+
         |
         v
    Web exception handler
         |
         +-------------------------+
         |                         |
         v                         v
    User-facing response      Diagnostic log
    status + code + message   exception + context
         |                         |
         v                         v
    HTML / JSON               Log / Trace system

The application layer should not return `HttpStatus` or `ResponseEntity` directly. It can throw dedicated exceptions or return a result type. The web adapter is responsible for mapping to HTTP.

### Business Exception Example

    public class CourseFullException extends RuntimeException {
        public CourseFullException() {
            super("Course capacity reached");
        }
    }

An Application Service or domain object can throw this exception when the capacity condition is unmet. The message string inside the exception serves internal purposes; Controllers should not return that raw string to clients by default.

### Centralized Handling with Spring

For APIs, `@RestControllerAdvice` can turn errors into consistent responses:

    public record ApiError(
            String code,
            String message,
            String requestId) {
    }

    @RestControllerAdvice
    public class ApiExceptionHandler {
        private static final Logger log =
                LoggerFactory.getLogger(ApiExceptionHandler.class);

        @ExceptionHandler(CourseFullException.class)
        ResponseEntity<ApiError> handleCourseFull(
                CourseFullException exception,
                HttpServletRequest request) {

            String requestId = request.getAttribute("requestId") == null
                    ? "unknown"
                    : request.getAttribute("requestId").toString();

            ApiError body = new ApiError(
                    "STATE_CONFLICT",
                    "The course is full. Please choose another course.",
                    requestId);

            return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
        }

        @ExceptionHandler(Exception.class)
        ResponseEntity<ApiError> handleUnexpected(
                Exception exception,
                HttpServletRequest request) {

            String requestId = request.getAttribute("requestId") == null
                    ? "unknown"
                    : request.getAttribute("requestId").toString();

            log.error(
                    "Unhandled request failure requestId={}",
                    requestId,
                    exception);

            ApiError body = new ApiError(
                    "INTERNAL_ERROR",
                    "An error occurred while processing the request. Reference code: "
                            + requestId,
                    requestId);

            return ResponseEntity
                    .status(HttpStatus.INTERNAL_SERVER_ERROR)
                    .body(body);
        }
    }

This is an illustrative example. In a real application, the request ID should be created and stored in a shared filter/interceptor rather than built inside each handler. Avoid re-handling exceptions already mapped by the framework or logging duplicates. Validation, not-found, and unauthorized errors should have dedicated handlers or mapping aligned with the contract.

### HTML and JSON Need Different Presentations

A validation error in an HTML form usually returns the same template with field-adjacent errors. A JSON API returns a status and error representation for the client to display. The same business error can be presented in two ways depending on the client.

Do not let one global exception handler always return JSON for every request if the application also serves HTML. Scope advices by package, controller type, or media type, or have handlers return representations matching the endpoint kind.

## 6. Using Request IDs and Correlation IDs to Connect Both Outputs

User-facing messages can provide a reference code. Operations teams use that code to locate related logs without asking users to send stack traces or sensitive data.

A request ID typically identifies a single request. A correlation ID can link multiple operations belonging to one business flow. A trace ID is typically used by distributed tracing systems to link spans across services.

These concepts can be deployed together, though they should not arbitrarily be treated as one single value:

| Identifier | Common Scope | Purpose |
|---|---|---|
| Request ID | One request to one service | Locate logs for that request |
| Correlation ID | One business flow across multiple requests/services | Link related activities |
| Trace ID | One distributed trace | Inspect relationships and timings of spans |

### Request ID Flow

1. A filter receives the request and inspects identifier headers per policy.
2. If no valid ID exists, the server generates a new ID.
3. The ID is placed in the request context and logging context.
4. All logs during execution can record the same ID.
5. The response returns the ID in a header or error body.
6. Users can provide that code when contacting support.

Never blindly trust a client-sent header. If clients are allowed to pass a correlation ID, restrict its length and character set and avoid treating it as authentication data. Server-generated request IDs are easier to control.

### Simple Filter Example

    public class RequestIdFilter extends OncePerRequestFilter {
        private static final String HEADER = "X-Request-Id";

        @Override
        protected void doFilterInternal(
                HttpServletRequest request,
                HttpServletResponse response,
                FilterChain chain)
                throws ServletException, IOException {

            String requestId = UUID.randomUUID().toString();

            try {
                MDC.put("requestId", requestId);
                request.setAttribute("requestId", requestId);
                response.setHeader(HEADER, requestId);
                chain.doFilter(request, response);
            } finally {
                MDC.remove("requestId");
            }
        }
    }

This example always generates a new ID for simplicity. If the system accepts IDs from a gateway, validate and normalize that header under a clear rule. MDC must be cleared in `finally` because threads can be reused for subsequent requests. For async work, logging context must be propagated through the executor appropriately; never assume MDC automatically crosses threads.

### Do Not Let Reference Codes Leak Information

A request ID should be random or unguessable in ways that grant resource access. It is only for looking up logs—not an access token, identity proof, or evidence of permission to view data.

## 7. Structured Logging and Choosing Log Levels

Structured logging stores events as distinct fields rather than plain free-form strings. Log tools can filter by event, request ID, service, exception type, or dependency.

Example with SLF4J:

    private static final Logger log =
            LoggerFactory.getLogger(PaymentService.class);

    log.warn(
            "Payment provider returned a retryable response requestId={} providerCode={}",
            requestId,
            providerCode);

    log.error(
            "Payment provider call failed requestId={} durationMs={}",
            requestId,
            durationMs,
            exception);

When using a backend supporting JSON logging, placeholders and attributes can be emitted as separate fields. There is no need to concatenate JSON strings manually.

### Choosing Log Levels

| Level | When to Use | Example |
|---|---|---|
| TRACE | Very deep detail needed during temporary investigation | Selective internal execution traces |
| DEBUG | Detailed development or diagnostic info | Selected branch, non-sensitive parameters |
| INFO | Significant normal operational events | Use case completed, background job started |
| WARN | Handleable anomaly or non-critical disruption | Retry succeeded, dependency temporarily slow |
| ERROR | Failed operation requiring investigation or intervention | Transaction failed, request aborted due to unexpected error |

Do not log every validation error at `ERROR`. Users entering invalid data is routine and typically answered with `4xx`. Track trends with metrics or selective `DEBUG`/`INFO` logs if needed.

Repeated infrastructure errors may require alerts based on rate, duration, or failure count rather than a single `ERROR` log entry.

### Log Once Where Enough Context Exists

An exception may traverse multiple layers. If every layer logs the stack trace and rethrows, the same error appears repeatedly. Pick one boundary responsible for final error logging—typically the exception handler or background-task runner. Lower layers log only when handling a distinct situation without rethrowing the same error redundantly.

For errors converted into expected outcomes, do not log stack traces as if they were unexpected bugs. A business event can be recorded at an appropriate level.

## 8. Protecting Personal Data and Secrets in Logs

Diagnostic information does not mean recording everything the system knows. Logs are often retained long-term, centralized on shared platforms, and accessible to many people. Therefore, log data must be minimized and protected.

Do not log:

- Passwords or PINs.
- Access tokens, refresh tokens, session IDs, or authentication cookies.
- API keys, private keys, or secrets.
- Full payment card details.
- Request bodies containing personal data unless strictly necessary.
- Uploaded file contents.
- Stack traces or internal configuration in public responses.

Exercise caution with emails, phone numbers, addresses, national IDs, health information, and financial data. When correlation is needed, consider internal IDs, masked values, or pseudonymized values per policy.

Examples:

| Input Data | Better Log Representation |
|---|---|
| Full email | User ID or masked email if strictly needed |
| Authorization header | Do not log header value |
| Card details | System-generated payment reference |
| Search query text | Log only if operationally needed and privacy-reviewed |
| Large request body | Log size, request type, and request ID |

### Masking Is Not a Universal Solution

Masking, such as replacing part of an email with asterisks, reduces risk yet may still identify users. Prefer not collecting unnecessary data. When logs must contain personal data, define purpose, retention period, access rights, and deletion procedures per organizational policy.

### Restricting Log Access

Logs can hold high-value internal information. Ensure you:

- Grant access only to people who need to investigate or operate.
- Protect logs in transit and at rest.
- Maintain an audit trail for accessing sensitive log data.
- Set retention periods and deletion mechanisms.
- Prevent log injection by handling newlines and untrusted inputs appropriately for your logger/format.
- Never expose logs publicly via endpoints or static files.

## 9. Never Expose Technical Details in Responses

Outbound response data must be controlled. An error response should not contain:

- Internal Java class or package names.
- Stack traces.
- SQL queries and table names.
- Filesystem paths.
- Unnecessary internal hostnames, IPs, or service names.
- Raw exception messages from third-party libraries.
- Configuration details or secrets.
- Sensitive data values belonging to other users.

Unsafe response example:

    {
      "error": "org.hibernate.exception.SQLGrammarException",
      "message": "select * from customer where email='...'",
      "stackTrace": "com.example.internal.CustomerRepository..."
    }

Safer response:

    {
      "code": "INTERNAL_ERROR",
      "message": "An error occurred while processing the request.",
      "requestId": "rq-7f31"
    }

Detailed technical data stays in the diagnostic system with appropriate access controls. Users can give the request ID to support to locate the exact record.

### Do Not Confirm Existence of Sensitive Resources

In some systems, returning "This account exists but you lack permission" can help attackers enumerate accounts. Use generic messages and appropriate status codes per security policy. This decision depends on the threat model and product contract.

### Do Not Display Provider Exception Messages

Messages from databases, payment providers, or libraries can include internal URLs, table names, account IDs, or request data. Map them to application-controlled error codes and wording.

## 10. Classifying Errors to Choose Responses and Diagnostics

A clear classification prevents using the same handling for every error.

| Error Category | Example | User Response | Diagnostics |
|---|---|---|---|
| Validation | Malformed email | State field to fix | Field, constraint, request ID; usually no stack trace |
| Authentication | Expired token | Prompt to log in again | Failure type, never log token |
| Authorization | No permission to edit resource | Unauthorized or not-found message per policy | Internal actor ID, safe resource ID, denied policy |
| Business conflict | Order already processed | State current status and next step | Use case, aggregate/version, error code |
| Dependency failure | Database or external API unavailable | Temporary notice, retryable | Dependency, timeout, retry count, exception cause |
| Unexpected defect | Null pointer or programming bug | Generic message and request ID | Stack trace, release version, trace ID |
| Client cancellation | User closed connection | Usually no new error message needed | Log selectively if operationally impactful |

Not every error requires `ERROR` logging. A client-cancelled request can be normal behavior. A successful retry might be `WARN` or a metric depending on severity. Choose according to actual impact and operational policy.

## 11. Linking Errors with Tracing and Monitoring

Logs show individual events. Metrics reveal trends and rates. Distributed tracing shows which components a request traversed and where time was spent. These three signals complement one another.

### Logs

Used to inspect details of a single error occurrence: exception, request ID, safe parameters, and actions taken.

### Metrics

Used to track counts or rates, such as:

- Requests returning 5xx per minute.
- Payment provider timeout rate.
- Retry counts.
- p95/p99 response latency.
- Validation errors per endpoint.

Do not attach user IDs, request IDs, or high-cardinality data as metric labels. That can explode time-series cardinality in monitoring systems. Use bounded label values such as service, route template, status class, or error category.

### Tracing

Traces link spans of a request across gateway, web service, database, and external services. Trace IDs can be logged alongside events to jump between dashboards and logs.

Not every simple MVC application needs a distributed tracing system. You can start with request IDs and structured logging; add tracing when the app spans multiple services or needs cross-system latency investigation.

### Impact-Based Alerting

Alerts should reflect user impact or operational goals, such as 5xx rate exceeding a threshold over a window, sustained latency spikes, or critical dependencies becoming unavailable. A single isolated exception does not always justify waking an on-call engineer.

## 12. Designing Messages for HTML and APIs

The same error can be presented differently depending on the client.

### HTML Forms

For validation errors, return the template with errors attached to fields. For business errors such as a closed course, display a banner at the top of the form or detail page. For unexpected errors, render a friendly error page containing the request ID.

Messages should sit in prominent positions with semantic HTML and not rely on color alone. When errors appear next to fields, link them to inputs using labels and accessibility attributes.

### REST APIs

APIs should return status, error code, and a structured body. Use RFC 9457 Problem Details or a published custom error DTO. When using request IDs, keep headers and bodies consistent.

Problem Details example with extension:

    {
      "type": "https://api.example.test/problems/internal-error",
      "title": "Request failed",
      "status": 500,
      "detail": "An error occurred while processing the request.",
      "requestId": "rq-7f31"
    }

Do not put stack traces into extension fields. APIs may provide links to public error documentation if that helps clients handle failures.

### Consistency Across Channels

If the same use case is invoked from both an HTML Controller and a REST Controller, use the same internal error code or application error type. Each adapter translates it into the right message and representation. This avoids one error having different meanings solely because clients called different endpoints.

## 13. Testing Messages and Diagnostic Information

Tests must verify both outputs: users receive accurate guidance, while logs hold sufficient context without leaking sensitive data.

| Scenario | Message Verification | Diagnostic Verification |
|---|---|---|
| Validation failed | Shows right field and fix guidance | Does not log stack trace as system error |
| Unauthorized | Does not disclose resource if policy requires | Safely records denial type and request ID |
| Dependency timeout | Temporary notice and reference code | Includes dependency, duration, retry, and exception |
| Unexpected error | Generic message, no internal details | Stack trace and trace/request ID recorded |
| Repeated errors | Does not emit alarming messages continuously | Metrics/alerts show rates and trends |
| Request with token | Token not returned | Logs contain no token or cookie |

### Unit Testing Error Mapping

Verify the mapper converts application errors into error codes and messages:

    @Test
    void mapsCourseFullToPublicConflictMessage() {
        ApiError error = errorMapper.toApiError(
                new CourseFullException(),
                "rq-7f31");

        assertEquals("STATE_CONFLICT", error.code());
        assertEquals("rq-7f31", error.requestId());
        assertFalse(error.message().contains("CourseFullException"));
    }

### Controller Tests

With MockMvc, check status, body, and headers:

    mockMvc.perform(post("/api/courses/{id}/registrations", courseId))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("STATE_CONFLICT"))
        .andExpect(jsonPath("$.requestId").exists())
        .andExpect(jsonPath("$.message").exists())
        .andExpect(content().string(
                not(containsString("stackTrace"))));

Field names and status codes in tests must match the application's actual contract.

### Testing Logs

Use a test appender or log capture to verify:

- Events contain the request ID.
- Exceptions are not lost when needed for investigation.
- No authorization headers, passwords, or tokens appear in logs.
- One exception does not have its stack trace logged redundantly across layers.
- Log levels match the error category.

Do not merely assert that "a log exists". Verify key diagnostic fields and confirm sensitive data has been stripped.

## 14. Common Mistakes

### Returning Raw Exceptions to Clients

This can leak internal structure and sensitive data. Use application-controlled error codes and public messages.

### Returning Only One Generic Message

"An error occurred" does not help users fix data or know whether to retry. Provide appropriate guidance and a reference code when needed.

### Logs Lacking Context

A line saying "Database error" does not reveal which request, operation, or dependency failed. Include request ID, use case, and safe dependency name.

### Logging Full Request Bodies

Request bodies may contain passwords, tokens, personal data, or file contents. Log only fields evaluated as necessary and safe.

### Logging Exceptions at Every Layer

Duplicate logs clutter investigations and inflate costs. Pick a single boundary responsible for final error recording; add context via exceptions or structured fields.

### Using Message Strings for Logic

Frontends should not compare strings like "The course is full" to drive behavior. Use stable error codes and keep messages for display.

### Revealing Data Through Differing Messages

Different messages like "account does not exist" vs. "wrong password" can assist account enumeration. Review messaging policies against endpoint risks.

### Forgetting to Clear Logging Context

MDC or thread-bound context can linger when threads are reused. Always clear context in `finally` and propagate context explicitly across async tasks.

## 15. Process for Designing an Error-Handling Flow

When adding error handling for an endpoint or use case, follow this order:

1. List possible errors in binding, validation, domain, persistence, and dependencies.
2. Distinguish expected business outcomes from unexpected technical failures.
3. Define stable error codes for errors requiring public exposure or monitoring.
4. Write user-facing messages with appropriate next steps.
5. Identify diagnostic fields to record and where logging responsibility lives.
6. Generate request IDs or use trace IDs to link responses with logs.
7. Map errors in Controllers or exception advice per client type.
8. Strip unnecessary secrets and personal data from responses and logs.
9. Pick log levels, metrics, and alerts according to real impact.
10. Test messages, status codes, error codes, log context, and redacted/stripped fields.

## 16. Pre-Release Checklist for Error Handling

- User-facing messages are clear and provide next steps.
- Error codes are stable, independent of wording and language.
- No stack traces, SQL queries, or raw exception messages returned.
- Diagnostic logs include request IDs or trace IDs when appropriate.
- Logs have enough context to identify the use case and dependency.
- Exceptions are not logged redundantly across multiple layers.
- Passwords, tokens, cookies, and sensitive data do not appear in logs.
- Log levels accurately reflect error nature.
- HTML and APIs receive appropriate representations.
- Request IDs are never used as authentication tokens or access proofs.
- Logging context is cleared after requests and propagated across async tasks.
- Tests verify both public messages and diagnostic information.

## Conclusion

User-facing messages and diagnostic information are two distinct outputs of the same failure event. User-facing messages must be clear, safe, and help users know the next step. Diagnostic information must hold enough context for developers and operators to find root causes while minimizing personal data and secrets.

In MVC, the application/domain layer expresses errors in use-case semantics; Controllers or exception handlers map errors to HTML or API responses; logging and tracing capture technical details in internal channels. Stable error codes alongside request IDs link both outputs without exposing stack traces to users. When these responsibilities are cleanly separated, the application becomes both easier to use and easier to operate and troubleshoot.
