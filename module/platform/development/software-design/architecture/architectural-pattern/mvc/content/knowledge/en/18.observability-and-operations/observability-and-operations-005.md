# Limiting Logging of Personal Data and Form Content

Logs help the development team find root causes when an MVC request fails. However, a single log line can accidentally contain passwords, emails, phone numbers, addresses, user-entered content, or login session tokens. This data is often replicated to centralized systems, APM tools, archives, and backups. Once spread across multiple places, controlling access and deleting data becomes much harder.

In a Model–View–Controller (MVC) application, personal data passes through many points: forms in the View, request binding in the Controller, DTOs, Services, exceptions, access logs, traces, and monitoring tools. Therefore, limiting what gets logged must be designed across the entire request lifecycle. The core principle is to record only metadata needed for operations, use an allowlist of safe fields, and keep form content within the business processing flow rather than putting it into logs.

This lesson focuses on identifying sensitive data, selecting necessary observability information, logging safely across MVC layers, controlling traces/metrics/APM, managing retention, and testing to detect leaks.

## 1. Why Limit Data in Logs?

An account creation request may contain an email, password, display name, and verification code. If the application logs the entire request body for diagnostics, logs can store both the password and the verification code. If the request fails validation, the framework might log the rejected value alongside the error message. If an APM automatically captures headers and bodies, sensitive data can be sent to an external observability vendor.

Common risks:

- Users with log read access can view data they are not authorized to see in the business domain.
- Tokens, cookies, or passwords are copied into the logging system and become a secondary credential store.
- Form content is retained longer than the original processing purpose.
- Data is transferred to a vendor or storage region unexpected by the development team.
- A single logging issue can affect many users because the same pipeline collects data across all requests.
- When logs are used for training, analytics, or internal sharing inappropriately, data usage scope can exceed operational needs.

Logs are a copy of data. If there is no clear reason to store a field, do not log that field. Masking data after collection is only a secondary layer of defense; the best approach is preventing sensitive data from entering logs at the source.

## 2. Classify Data Before Deciding to Log

Not all metadata carries the same level of risk. Inventory the data an MVC request may carry and define its intended purpose.

| Data Category | Examples | Default Handling |
|---|---|---|
| Authentication secrets | Password, access token, refresh token, session ID, API key | Do not log; strip from logs, traces, and exceptions |
| Direct personal data | Email, phone number, full name, address, date of birth | Do not log raw values; use only with an approved operational purpose and proper safeguards |
| Contextually sensitive data | Health, financial, identity document, or private content | Do not log content; log only event codes or minimal outcomes |
| Form content | Notes, comments, descriptions, answers, uploaded content | Do not log full body or field values |
| Internal identifiers | User ID, task ID, order ID, tenant ID | Evaluate linkability to individuals; limit usage cases and access permissions |
| Protocol metadata | HTTP method, route template, status, duration | Usually safe to log if free of user-supplied data |
| Operational data | Error code, event name, retry count, dependency name | Prefer logging codes and values from finite domains |

Classification depends on the product. A `comment` field in a task app may contain private information; a `searchQuery` field can reveal intent, health, or finances. You cannot conclude data is safe just because a field name does not look like `password`.

### Define the Purpose of Each Log Event

Before adding a log, answer:

1. Which event needs to be observed?
2. Who will read the log and what decision will it inform?
3. Which fields are required to investigate an incident?
4. Can raw values be replaced with an error code, status, action type, or pseudonymous identifier?
5. How long must the log be retained?

If there is no clear answer, do not add a data field to a log simply because it happens to be available in the request or DTO.

## 3. Distinguishing Application Logs, Audit Logs, Metrics, and Traces

Different observability data types serve different purposes. Do not use application logs to replace everything.

| Data Type | Purpose | Safer Example |
|---|---|---|
| Application log | Diagnose events and errors in the application | `event=task.create`, `outcome=success`, `errorCode=VALIDATION_FAILED` |
| Audit log | Record critical actions requiring accountability tracking | Pseudonymous actor, action, resource reference, timestamp, outcome |
| Metric | Track trends and system health | Request count by route/status, latency histogram, error rate |
| Distributed trace | Track a request across multiple services | Trace ID, span ID, service name, route template, duration |
| Access log | Record HTTP metadata at proxy or server | Method, route, status, duration, request ID |

Metrics should not contain email, user ID, or search queries as labels. Traces do not need bodies to show a request's path. Audit logs may need actor or resource identifiers, but must still be bounded and access-controlled. Choose the right channel for each purpose.

## 4. The Allowlist Principle: Log Only Approved Fields

A safe implementation builds log events from an explicit list of permitted fields. Do not serialize an entire request, DTO, entity, or session and hope a filter strips out every sensitive field.

For example, a task creation event can log:

```json
{
  "event": "task.create",
  "outcome": "success",
  "http.method": "POST",
  "http.route": "/tasks",
  "http.status_code": 303,
  "duration_ms": 42,
  "request_id": "7f8a1d9c-..."
}
```

This information is enough to know which action occurred, what the outcome was, and how long the request took. There is no need to log the title, description, or the entire form the user submitted.

### Do Not Log Arbitrary Objects

Avoid patterns such as:

```java
log.info("Request: {}", request);
log.debug("Form: {}", form);
log.info("User: {}", user);
log.debug("Payload: {}", objectMapper.writeValueAsString(requestDto));
```

Objects may contain sensitive fields now or have them added in the future. `toString()` methods can also be auto-generated and dump every field into logs. Changing a DTO for API purposes could unintentionally alter log contents.

Log only explicitly approved fields:

```java
log.atInfo()
        .addKeyValue("event", "task.create")
        .addKeyValue("outcome", "success")
        .addKeyValue("http.route", "/tasks")
        .log("Task creation completed");
```

This example uses the SLF4J 2.x fluent API. If the application uses another version, use an equivalent structured logger. Keys and values are chosen explicitly; the form object is never passed to the log.

## 5. Common Leak Sources in an MVC Request

Data can enter logs at many stages, even when the Controller does not intentionally log form content.

### Access Logs and URLs

URLs can contain emails, invite codes, password reset tokens, or search keywords in query strings. Proxies and web servers often log full URIs by default. If an endpoint uses query parameters for private data, access logs may store them.

- Do not put tokens or secrets in paths or query strings.
- Prefer bodies or appropriate headers for protected data, while configuring access logs not to record sensitive values.
- Use route templates like `/users/{id}` instead of concrete URIs like `/users/alice@example.com` in application logs.
- Check access logs at the ingress, reverse proxy, load balancer, and Servlet container; fixing only the application is not enough.

### Request Headers and Cookies

Do not log the entire header map. Headers that typically must be excluded include `Authorization`, `Cookie`, `Set-Cookie`, headers carrying API keys, CSRF tokens, and application-specific authentication credentials. `Referer` can also carry sensitive query strings.

Log only allowlisted headers, such as `Content-Type`, `Accept`, or a format-validated request ID. Even seemingly harmless headers require reviewing context and proxy configuration.

### Form Objects and Request DTOs

Do not log `@ModelAttribute`, `@RequestBody`, `BindingResult`, or DTOs by serializing the entire object. Form data can contain free-form content where the system cannot predict what the user will enter.

### Exceptions and Validation Messages

Exceptions can embed input values into messages, such as `Invalid email: alice@example.com`. Validation errors can contain `rejectedValue`. Logging an entire exception or binding result unchecked can leak data.

### SQL and ORM

SQL bind parameter logs can contain emails, phone numbers, search queries, or form data. Do not enable SQL parameter logging in production by default. When investigation is needed, use sanitized data or a reproduction environment with synthetic data.

### APM and Auto-Collecting Agents

Agents can automatically capture HTTP bodies, headers, exceptions, SQL statements, database bind parameters, session attributes, or breadcrumbs. Safe application configuration is insufficient if an agent still ships raw data to another system.

## 6. Logging HTTP Metadata Without Logging Request Content

A useful request log usually needs only method, route template, status, duration, and request/trace ID. Route templates avoid storing actual path values supplied by users.

In Spring MVC, a `HandlerInterceptor` can read the route pattern after `HandlerMapping` selects the handler:

```java
public class SafeRequestLogInterceptor implements HandlerInterceptor {
    private static final Logger log =
            LoggerFactory.getLogger(SafeRequestLogInterceptor.class);
    private static final String START_NANOS = "requestStartNanos";

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        request.setAttribute(START_NANOS, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        Object startValue = request.getAttribute(START_NANOS);
        long durationMs = startValue instanceof Long start
                ? (System.nanoTime() - start) / 1_000_000
                : -1;

        Object routeValue = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        String route = routeValue == null
                ? "unmatched"
                : routeValue.toString();

        log.atInfo()
                .addKeyValue("http.method", request.getMethod())
                .addKeyValue("http.route", route)
                .addKeyValue("http.status_code", response.getStatus())
                .addKeyValue("duration_ms", durationMs)
                .log("HTTP request completed");
    }
}
```

Register the interceptor:

```java
@Configuration
public class WebConfiguration implements WebMvcConfigurer {
    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(new SafeRequestLogInterceptor())
                .addPathPatterns("/**");
    }
}
```

The example intentionally avoids logging `request.getRequestURI()`, `request.getQueryString()`, headers, parameters, body, or session. `BEST_MATCHING_PATTERN_ATTRIBUTE` typically contains a route pattern like `/tasks/{id}`. For unmapped requests, `unmatched` is used instead of the actual URI.

This interceptor only covers requests handled within Spring MVC. Requests rejected in the Security filter chain, static resources, or errors occurring before mapping must be observed at the corresponding filter/proxy. Apply the same allowlist policy in those layers.

## 7. Request ID and MDC Are Not Storage for User Data

A request ID links logs belonging to the same request. It does not need to contain emails, user IDs, session IDs, or encoded form data. Use a random identifier carrying no business meaning.

Example filter creating an internal request ID and placing it into MDC:

```java
@Component
public class RequestIdFilter extends OncePerRequestFilter {
    private static final String REQUEST_ID = "requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        MDC.put(REQUEST_ID, requestId);
        response.setHeader("X-Request-Id", requestId);

        try {
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove(REQUEST_ID);
        }
    }
}
```

The log pattern can add `%X{requestId}` to attach the code to every line. The filter removes MDC in `finally` to prevent data from a previous request leaking to the next request on the same thread.

This is an example of generating a request ID for the application. If the system already uses Micrometer Tracing or OpenTelemetry, use the system's standard trace context to link spans and logs instead of inventing another trace ID. You can still use a separate request ID for support purposes, but do not confuse it with user identity.

Do not put personal information into baggage or MDC just for query convenience. MDC is automatically attached by the logger, so a value placed there can appear in every log of the request.

### Handling Asynchronous Requests

MDC is bound to a thread. When Spring MVC offloads work to an executor or async dispatch, context does not necessarily transfer automatically to another thread. Use context propagation mechanisms supported by Micrometer/OpenTelemetry or a properly configured executor. Propagate only approved observability fields; do not copy all request attributes or security context into baggage/logs.

## 8. Logging Validation Errors Without Logging Rejected Values

When a user submits an invalid form, the application often needs to know which field failed and which validation code fired. There is no need to store the value the user typed.

Example Controller handling errors:

```java
@PostMapping("/profile")
public String updateProfile(
        @Valid @ModelAttribute("form") ProfileForm form,
        BindingResult bindingResult) {

    if (bindingResult.hasErrors()) {
        Set<String> allowedFields = Set.of("displayName", "phone");
        List<String> invalidFields = bindingResult.getFieldErrors().stream()
                .map(FieldError::getField)
                .filter(allowedFields::contains)
                .distinct()
                .toList();

        log.atWarn()
                .addKeyValue("event", "profile.update.rejected")
                .addKeyValue("error.code", "VALIDATION_FAILED")
                .addKeyValue("invalid_fields", invalidFields)
                .log("Profile form validation failed");

        return "profile/form";
    }

    profileService.update(form);
    return "redirect:/profile";
}
```

The field list must also be a reviewed allowlist. For forms with sensitive fields, even field names can reveal information; in that case log only the count of invalid fields or the error category.

Do not log:

```java
log.warn("Validation errors: {}", bindingResult.getFieldErrors());
log.warn("Rejected value: {}", fieldError.getRejectedValue());
```

`FieldError` can contain the rejected value and default message. Interpolated messages can also embed user input. Log fixed error codes and approved field names, not intact error objects.

## 9. Handling Exceptions Without Exposing Form Content

Domain exceptions should use stable error codes or clear exception types. When logging, do not assume `exception.getMessage()` is safe.

For instance, instead of embedding input values in the message:

```java
throw new InvalidEmailException("Invalid email: " + email);
```

use an exception with a code or generic message:

```java
throw new InvalidProfileDataException("PROFILE_EMAIL_INVALID");
```

An advice can return a public notice and log the error code:

```java
@RestControllerAdvice
public class ApiErrorHandler {
    private static final Logger log =
            LoggerFactory.getLogger(ApiErrorHandler.class);

    @ExceptionHandler(InvalidProfileDataException.class)
    ResponseEntity<ProblemDetail> handleInvalidProfile(
            InvalidProfileDataException exception) {

        log.atWarn()
                .addKeyValue("event", "profile.update.rejected")
                .addKeyValue("error.code", "PROFILE_EMAIL_INVALID")
                .log("Profile update rejected");

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "Profile information is not valid.");
        problem.setTitle("Unable to update profile");
        problem.setProperty("code", "PROFILE_EMAIL_INVALID");
        return ResponseEntity.badRequest().body(problem);
    }
}
```

For unexpected errors, stack traces may be needed for investigation, but ensure exceptions and libraries do not embed sensitive content. Avoid logging the full request alongside the exception. Logging/APM configurations must be verified so they do not automatically append request bodies or SQL bind parameters.

## 10. User Identifiers: Minimize and Pseudonymize When Appropriate

In some incidents, operations needs to know whether a single user is experiencing repeated errors. That does not mean logging emails or phone numbers.

Options:

- Log no identifier if route, timestamp, and error code are sufficient for investigation.
- Use an access-restricted internal reference code if action traceability is required.
- Use a pseudonymous identifier when multiple events must be correlated without directly displaying identity.
- Log only role or permission group if that suffices for analysis and does not reveal sensitive membership.

### Hashing Does Not Automatically Anonymize Data

Hashing an email or phone number with SHA-256 does not necessarily protect identity. The value space may be guessable and attackers can run dictionary attacks. A stable hash still allows linking the same person's behavior over time.

If pseudonymization is needed, use HMAC with a separately managed secret key that has restricted access and a rotation policy. HMAC remains linkable pseudonymous data and should not be treated as anonymous data. Do not put HMAC keys in logs or source code.

Internal identifiers like `userId` can also be personal data when they can be linked back to an individual. Evaluate purpose, reader scope, and retention period before logging.

## 11. Do Not Use Form Content as Metric Labels or Trace Attributes

Metrics and traces are typically shipped to centralized systems, so limiting data here is just as important as in logs.

### Low-Cardinality Metrics

Suitable labels are usually route template, HTTP method, status class, service name, or error code with a bounded value set.

Example:

```text
http_server_requests_seconds_count{
  method="POST",
  route="/tasks",
  status="2xx"
}
```

Do not use labels such as:

- `email="alice@example.com"`
- `user_id="918273"`
- `search_query="..."`
- `form_title="..."`
- `request_id="..."`

These values have high cardinality, inflate metrics costs, and can reveal personal data. Request IDs belong in log/trace context, not metric labels.

### Minimal Trace Attributes

Traces may contain `http.method`, route template, status, service name, and dependency name. Do not add request bodies, form fields, raw URLs, cookies, authorization headers, SQL parameters, or user-controlled exception messages.

Do not put PII into OpenTelemetry baggage. Baggage travels across services and can be logged or exported at multiple points. Only propagate metadata with a clear, approved purpose.

## 12. Configuring APM, Tracing, and SQL Capture

Many observability agents automatically capture data without application code calling a logger. When enabling a new agent or upgrading versions, check these configuration groups:

- HTTP request/response body capture: disable or enable only for reviewed endpoints and cases.
- Header capture: explicit allowlist; exclude `Authorization`, `Cookie`, `Set-Cookie`, and tokens.
- URL/query capture: do not send query strings containing user data; use route templates.
- SQL capture: do not collect bind parameters or sensitive literal values in production.
- Exception capture: limit captured message information and context.
- Session/user attributes: do not automatically attach full objects or profiles.
- Browser telemetry: do not record form inputs, text fields, or DOM snapshots containing private data.
- Replay/session recording: mask inputs and sensitive UI regions; disable recording on screens whose data cannot be masked reliably.

Exact option names depend on the APM vendor and agent version. Do not rely on a generic setting name; check the documentation, running configuration, and actual emitted payloads.

### Verify at Both Pipeline Input and Output

Apply defense in depth:

1. The application emits log events strictly by allowlist.
2. The collector strips or redacts prohibited fields before export.
3. The backend restricts access permissions and retention duration.
4. Periodic tests verify sensitive data does not appear in logs, traces, metrics, or dashboards.

Redaction at the collector is an extra defense layer. If data has already crossed the network or sat in buffers before redaction, it may still exist in another location. Therefore, block data as close to the source as possible.

## 13. Audit Logs Are Not Form Copy Storage

Some actions require an accountability trail, such as permission changes, transaction approvals, or resource deletions. Audit logs have a different goal from application logs: answering who did what, to which resource, when, and with what outcome.

A minimal audit event might contain:

```json
{
  "event": "access_policy.changed",
  "actor_ref": "hmac:8d2f...",
  "resource_type": "project",
  "resource_ref": "prj-204",
  "action": "member_role_updated",
  "outcome": "success",
  "occurred_at": "2026-11-19T15:00:00Z",
  "request_id": "7f8a1d9c-..."
}
```

The values in the example are hypothetical. `actor_ref` should be generated under a pseudonymization policy; `resource_ref` should only be logged if needed and without revealing identity out of scope. There is no need to store full request JSON, note content, or before/after data unless a purpose and protection mechanism are defined.

If the business requires storing before-and-after change values, specify separately which fields are permitted, who can read them, retention period, encryption, and access workflow. Do not automatically turn audit logs into a copy of the entire entity.

## 14. Restricting Access Permissions, Retention, and Exporting

Even data-minimized logs must be managed as a controlled operational data store.

### Access Permissions

- Grant log read access only to roles needing investigation or operations.
- Separate permissions to view general logs from permissions to view sensitive audit events.
- Use SSO, MFA, and per-environment/tenant access control if supported by the system.
- Audit access to or exports of high-sensitivity logs.
- Do not share admin accounts or broadly share dashboards containing personal data.

### Retention Periods

- Set retention according to purpose, data type, and applicable internal/legal requirements.
- Do not keep logs indefinitely merely because storage capacity is available.
- Define separate retention periods for application logs, security events, audit logs, traces, and backups.
- Verify expired data is actually deleted from indexes, archives, and backups per policy.
- Do not copy production logs to development environments to reproduce bugs without sanitizing the data.

### Transit and Storage

Use protected transport channels, encryption at rest, and key management per organizational policy. Control exports to external vendors, storage regions, and support accounts. Masking a field in a dashboard UI does not mean the original value is gone from raw events or archives.

## 15. Designing a Safe Logging Policy for MVC

A practical policy should be written as rules easy to apply in code review:

**Allowed by allowlist:**

- Event names and stable error codes.
- HTTP method, route template, and status.
- Duration, retry count, dependency name, and outcome.
- Request ID or trace ID carrying no business meaning.
- Approved pseudonymous references when needed for investigation.

**Do not log by default:**

- Request/response bodies or full form objects.
- Passwords, tokens, cookies, session IDs, API keys, and CSRF tokens.
- Emails, phone numbers, addresses, dates of birth, and identity information.
- Comment content, notes, messages, descriptions, or free-form answers.
- Rejected values in validation errors.
- Query strings, raw URLs, or unfiltered header maps.
- SQL bind parameters, uploaded file content, or DOM snapshots.

**Log exceptions only with approval:**

- A specific data field is genuinely needed for investigation.
- Purpose, reader scope, and retention period are defined.
- Appropriate pseudonymization, masking, or access restrictions are in place.
- Tests verify the data does not leak into other channels.

The policy must be enforced across application code, framework, proxy, APM agents, collectors, and log backends. Writing it only in documentation without supporting configuration or tests makes it easy for a new middleware to break it.

## 16. Testing to Detect Logged Sensitive Data

Logging tests should use searchable fake markers, not real data. For example, create a form containing `SECRET-MARKER-DO-NOT-LOG` and assert that the marker does not appear in captured logs.

### Testing Log Events at the Application Level

You can use a test appender or log capture library to collect emitted events:

```java
@Test
void validationLogDoesNotContainSubmittedValue() {
    String secretMarker = "SECRET-MARKER-DO-NOT-LOG";

    ProfileForm form = new ProfileForm();
    form.setDisplayName(secretMarker);

    // Invoke the validation/controller flow with an appropriate fixture.
    // logCapture collects events emitted during the test scope.

    assertThat(logCapture.allEventsAsString())
            .doesNotContain(secretMarker)
            .contains("VALIDATION_FAILED");
}
```

This is an illustrative skeleton; `logCapture` is a project-configured fixture, and the test should invoke the actual MVC flow or log-emitting component. Do not assert only that the logger was called; inspect the entire message and structured arguments.

### Testing Request Filters and Interceptors

Send a request containing markers in the body, query, and mock headers; verify the log event contains only route template, method, status, duration, and request ID. Also verify `Authorization`, `Cookie`, `Set-Cookie`, and `Referer` do not appear.

### Testing Exceptions and Validation

- Create an exception whose message contains a marker to verify the logger does not emit raw messages if that exception type can hold input data.
- Submit an invalid form and verify the rejected value is not logged.
- Verify error responses do not contain stack traces, SQL, or out-of-contract form values.

### Testing the Observability Pipeline

In a test environment, send markers through requests and inspect events exported to a mock collector/backend. This detects when an APM agent or access log automatically captures bodies even when the application logger is safe.

Tests should run when upgrading frameworks, logging encoders, tracing agents, or proxy configurations, as such changes can introduce new captured fields.

## 17. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Logging full request bodies to debug | Stores passwords, PII, and form contents | Log allowlisted metadata; reproduce with fake data |
| Logging DTOs or entities via `toString()` | New fields can leak into logs automatically | Log approved events and specific fields |
| Logging intact `BindingResult` | Exposes rejected values and interpolated messages | Log error codes and permitted field names |
| Logging raw URL/query string | Leaks tokens, emails, or private search terms | Log route template, omit query values |
| Logging all headers | Leaks cookies, authorization, and CSRF tokens | Allowlist necessary headers |
| Putting PII in MDC or trace baggage | Data spreads across all logs/spans or other services | Propagate only request/trace IDs and minimal metadata |
| Using email/user ID as metric labels | High cardinality and identity exposure | Use finite-domain route, status, and error codes |
| Enabling SQL bind logging in production | Exposes query values and form data | Disable by default; investigate with fake or sanitized data |
| Redacting only at the dashboard | Raw events, archives, or exporters retain the data | Prevent at source, filter at collector, and verify backend |
| Using unkeyed hashes to pseudonymize emails | Vulnerable to dictionary reversal | Keyed HMAC; still treat as pseudonymous data |
| Retaining logs indefinitely | Expands breach scope and impact | Purpose-based retention; purge archives per policy |

## 18. Checklist for Reviewing a Log Statement

Before adding or changing logging in an MVC feature, verify:

1. Which operational or security purpose does this log event serve?
2. Can metrics, traces, or error codes be used instead of user content?
3. Which fields are permitted to be logged and who approved that allowlist?
4. Do any fields come from forms, DTOs, entities, query strings, headers, or exception messages?
5. Is the logged route a route template rather than an actual URL?
6. Are request IDs/trace IDs random and free of personal data?
7. Do metric labels have low cardinality and no identifiers?
8. Are APM, SQL loggers, proxies, and browser telemetry collecting the same data?
9. Where are logs exported, who can read them, and how long are they kept?
10. Are there marker tests proving sensitive data does not appear in logs, traces, metrics, and error responses?

Limiting logging of personal data and form content is part of observability design, not a cleanup step after an incident occurs. In MVC, keep Views and Controllers handling input data per contract; keep Services and Models handling business logic; and have logging record only the minimal metadata needed for operations. Allowlists, route templates, stable error codes, random request/trace IDs, low-cardinality metrics, and marker tests allow teams to investigate requests without turning the logging system into a duplicate of user data.
