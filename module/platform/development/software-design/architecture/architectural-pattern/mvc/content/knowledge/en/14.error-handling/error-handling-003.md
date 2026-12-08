# Turning Business Errors into Meaningful Responses

In a task management application, a user might ask to complete an already cancelled task, edit a task that does not exist, or assign someone who does not belong to the project. These are situations where the application understands the request but cannot perform the action under business rules. Users need to receive understandable messages; API clients need stable status and error codes to decide the next step.

In the Model–View–Controller (MVC) pattern, errors can arise across multiple layers. The Model detects invalid state; the Service detects unmet resource or business conditions; the Controller receives errors and converts them into appropriate responses; the View presents messages to the user. With Spring MVC, `@ControllerAdvice`, `@RestControllerAdvice`, and `@ExceptionHandler` help centralize error mapping without forcing the Model to know about HTTP.

This lesson focuses on turning business errors into meaningful HTML or JSON responses, choosing appropriate HTTP statuses, keeping error information consistent, logging safely, and testing error flows.

## 1. Business Errors vs. Technical Errors

Not every error has the same cause or should be presented the same way.

**Business errors** occur when a request fails to satisfy application rules. For example:

- A task is already cancelled so it cannot be completed.
- The user does not have permission to assign tasks.
- Order quantity exceeds the allowed limit.
- The account is not eligible to perform the transaction.
- A resource does not exist or is no longer in an editable state.

**Input or protocol errors** occur when a request does not meet the HTTP contract. Examples include malformed JSON, an ID that cannot be parsed as a number, missing required fields, or sending an unsupported `Content-Type`.

**Technical errors** stem from infrastructure or unexpected failures. Examples include an unavailable database, timeouts when calling external services, programming bugs, or missing configuration.

Proper classification helps pick the right response. Users can correct a bad field; they may need to change state before taking an action; whereas a database failure usually cannot be resolved by editing a form.

| Error Category | Example | Handling Approach |
|---|---|---|
| Input validation | Blank title | Preserve form data and highlight fields to fix |
| Business rule | Cannot complete a cancelled task | Explain current condition and possible next actions |
| Resource | Task not found | Show not-found page or `404` response |
| Authentication / authorization | Not logged in or not allowed | Prompt to log in or report insufficient permission per policy |
| Concurrency conflict | Version changed | Notify that data was updated and ask to reload |
| Infrastructure / unexpected error | Database timeout | Generic response, log for investigation, do not leak internal details |

## 2. Errors Must Be Expressed in Each Layer's Language

A business rule should not depend on the HTTP protocol. A Model should not throw `ResponseStatusException` just because one web endpoint wants to return `409 Conflict`; the same rule could be invoked from another API, a background job, or a command-line application.

Responsibilities should be separated:

- **Model:** protects invariants and state rules.
- **Application Service:** orchestrates use cases, loads resources, checks permissions, and coordinates the Model.
- **Controller:** receives HTTP data, invokes the Service, and selects the response type.
- **Exception handler / presenter:** maps errors to HTTP status, error DTO, or View.
- **View:** presents messages in the appropriate language and format.

For example, the Model can detect an invalid state transition:

```java
public class InvalidTaskTransitionException extends RuntimeException {
    public InvalidTaskTransitionException(
            TaskStatus current,
            TaskStatus requested) {
        super("Cannot change task from " + current + " to " + requested);
    }
}
```

The exception message serves internal diagnostics. This message should not automatically be sent verbatim to the client, because it may contain class names, internal data, or wording unsuitable for users.

The Model uses a domain-meaningful exception to express the rule. The web layer decides whether that error corresponds to `409 Conflict`, the message "The task has been cancelled and cannot be completed", or another response per contract.

### When to Use Exceptions vs. Business Outcomes?

Not every unsuccessful outcome requires an exception. If a situation is an expected and frequent outcome of an operation, an explicit result type can be returned:

```java
public sealed interface CompleteTaskResult {
    record Completed(Task task) implements CompleteTaskResult {}
    record AlreadyCompleted(Task task) implements CompleteTaskResult {}
    record Rejected(String reasonCode) implements CompleteTaskResult {}
}
```

The Service can return `AlreadyCompleted` if a repeated operation is considered a business success, or `Rejected` if the client must handle a known rejection outcome. Exceptions are better suited for abnormal flows or violations that cannot proceed in the current context. Pick a consistent convention so callers do not have to guess when outcomes are in the return value versus thrown.

## 3. Mapping Errors to HTTP Statuses

An HTTP status tells the client the outcome category at the protocol level. Statuses should be chosen based on the meaning of the error and the API contract, not mechanically from exception names.

| Status | Meaning | Example in MVC |
|---|---|---|
| `400 Bad Request` | Malformed request or unbindable data | Invalid JSON, unconvertible ID type |
| `401 Unauthorized` | Request requires valid authentication | Not logged in or invalid credentials |
| `403 Forbidden` | Authenticated but lacks permission | User is not allowed to edit the task |
| `404 Not Found` | Resource not found or existence hidden | Task ID does not exist |
| `405 Method Not Allowed` | Path exists but HTTP method is unsupported | Sending `PUT` to an endpoint declared only for `GET` |
| `409 Conflict` | Request conflicts with current state | Completing a cancelled task or stale version |
| `412 Precondition Failed` | Condition in request header no longer holds | `If-Match` does not match current ETag |
| `415 Unsupported Media Type` | Request media type is unsupported | Sending XML to a JSON-only endpoint |
| `422 Unprocessable Content` | Content is parseable but semantically invalid | API chooses this status for validation or data rules |
| `429 Too Many Requests` | Client sent too many requests in a time window | Exceeded rate limit |
| `500 Internal Server Error` | Unexpected server-side failure | Null pointer or unhandled programming bug |
| `503 Service Unavailable` | Service temporarily unable to respond | Essential dependency under maintenance or overloaded |

Several conventions need alignment:

- Validation usually returns `400`; an API may choose `422` for syntactically valid data that is semantically invalid. Be consistent.
- `409` fits when the action conflicts with current state. `412` fits when the client sends an HTTP precondition like `If-Match` and it fails.
- `401` and `403` have different meanings. For HTML apps, unauthenticated users may be redirected to a login page instead of returning JSON `401`.
- `404` is sometimes intentionally used instead of `403` to avoid revealing whether a resource exists. That is a security policy decision, not a rule for every system.
- Do not return `200 OK` for a failed operation just to show a message in the body. Clients and monitoring systems rely on status codes accurately reflecting the outcome.

## 4. Error Responses Should Have a Stable Contract

A useful error response typically has two groups of information:

1. **Machine-readable information:** stable error code, HTTP status, error type, and violated fields so clients can handle it.
2. **Human-readable information:** understandable title and description, localizable to the current language.

JSON example:

```json
{
  "type": "https://example.invalid/problems/task-transition",
  "title": "Action cannot be performed",
  "status": 409,
  "detail": "The task has been cancelled and cannot be completed.",
  "instance": "/api/tasks/42/complete",
  "code": "TASK_TRANSITION_NOT_ALLOWED",
  "traceId": "01J8EXAMPLE7Q2M4N9",
  "errors": []
}
```

This is an illustrative example following RFC 9457 Problem Details, with added extension properties `code`, `traceId`, and `errors`. `type`, `title`, `status`, `detail`, and `instance` describe the issue; `code` is the stable identifier clients use to decide actions. Clients should not rely on parsing prose in `detail`.

For validation errors, `errors` can contain a list of fields and error codes:

```json
{
  "type": "https://example.invalid/problems/validation",
  "title": "Invalid data",
  "status": 400,
  "detail": "Please check the highlighted fields.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "title",
      "code": "NotBlank",
      "message": "Title must not be blank."
    }
  ]
}
```

`message` is for display, while `field` and `code` help the frontend attach the error to the right control. Do not echo secret values submitted by the user in error responses.

### Error Codes Should Be Stable; Messages Can Change

For example, a client can handle `TASK_ALREADY_COMPLETED` by reloading data and displaying the current state. Message prose can be edited or translated into another language without breaking client logic.

Do not use Java exception class names as public error codes. Class names change during refactoring and are not part of the HTTP contract.

## 5. Using `ControllerAdvice` for Centralized API Error Handling

In Spring MVC, `@RestControllerAdvice` combined with `@ExceptionHandler` maps exceptions from multiple Controllers into a unified response body. From Spring Framework 6 / Spring Boot 3 onward, `ProblemDetail` supports representing Problem Details.

Suppose the Service throws domain exceptions:

```java
public class TaskNotFoundException extends RuntimeException {
    public TaskNotFoundException(long taskId) {
        super("Task not found: " + taskId);
    }
}
```

`InvalidTaskTransitionException` was illustrated in the previous section; the advice uses that same type to map transition errors.

The API Controller simply invokes the use case:

```java
@RestController
@RequestMapping("/api/tasks")
public class TaskApiController {
    private final TaskCommandService taskCommandService;

    public TaskApiController(TaskCommandService taskCommandService) {
        this.taskCommandService = taskCommandService;
    }

    @PostMapping("/{id}/complete")
    public TaskResponse complete(
            @PathVariable long id,
            @AuthenticationPrincipal AppUserPrincipal actor) {
        return taskCommandService.complete(id, actor.userId());
    }
}
```

The advice translates exceptions into status and body:

```java
@RestControllerAdvice(basePackages = "com.example.web.api")
public class ApiExceptionHandler {

    @ExceptionHandler(TaskNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            TaskNotFoundException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested task was not found.");
        problem.setType(URI.create(
                "https://example.invalid/problems/task-not-found"));
        problem.setTitle("Resource not found");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "TASK_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(InvalidTaskTransitionException.class)
    public ResponseEntity<ProblemDetail> handleInvalidTransition(
            InvalidTaskTransitionException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The task is in a state that does not allow this action.");
        problem.setType(URI.create(
                "https://example.invalid/problems/task-transition"));
        problem.setTitle("Action cannot be performed");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "TASK_TRANSITION_NOT_ALLOWED");

        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
```

The `example.invalid` URLs are illustrative placeholders; an application should substitute its own error documentation URIs. Client-facing messages are written explicitly rather than taking `exception.getMessage()` verbatim. `ProblemDetail` is serialized into the response body by Spring MVC via message conversion.

`basePackages` scopes the advice. If the application has both HTML and API Controllers, clearly scope advices so handlers do not compete or accidentally return JSON to web page requests.

## 6. Mapping Validation Errors for APIs

Binding and validation errors are usually detected by Spring MVC before the Controller method completes. For example, `@Valid @RequestBody` can throw `MethodArgumentNotValidException` when one or more fields fail constraints.

Field errors can be converted into an extension property:

```java
@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> handleValidation(
        MethodArgumentNotValidException exception) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "Please check the highlighted fields.");
    problem.setTitle("Invalid data");
    problem.setProperty("code", "VALIDATION_FAILED");

    List<Map<String, String>> errors = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                    "field", error.getField(),
                    "code", Objects.requireNonNullElse(
                            error.getCode(), "INVALID_VALUE"),
                    "message", Objects.requireNonNullElse(
                            error.getDefaultMessage(), "Invalid value.")))
            .toList();

    problem.setProperty("errors", errors);
    return ResponseEntity.badRequest().body(problem);
}
```

This snippet uses modern Java APIs; with older Java or Spring versions, `toList()` or the Problem Details type may need adjustment. Do not include rejected values in the response by default because the field may hold a password, token, or sensitive data.

Several other error types may need dedicated handlers:

- `HttpMessageNotReadableException`: malformed JSON or deserialization failure.
- `MethodArgumentTypeMismatchException`: query/path parameter cannot be converted to target type.
- `ConstraintViolationException`: method- or Service-level validation, depending on configuration.
- `MissingServletRequestParameterException`: missing required query parameter.

If the advice also includes a generic `@ExceptionHandler(Exception.class)`, explicitly map framework errors that need to keep `4xx` status codes. `ExceptionHandlerExceptionResolver` processes advice handlers before default resolvers, so a catch-all handler could intercept binding or method errors before default resolvers turn them into `400`, `405`, `406`, or `415`.

Example of two common request errors:

```java
@ExceptionHandler(HttpMessageNotReadableException.class)
public ResponseEntity<ProblemDetail> handleUnreadableBody() {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "Request body is malformed or unreadable.");
    problem.setTitle("Invalid request");
    problem.setProperty("code", "REQUEST_BODY_INVALID");
    return ResponseEntity.badRequest().body(problem);
}

@ExceptionHandler(MethodArgumentTypeMismatchException.class)
public ResponseEntity<ProblemDetail> handleTypeMismatch() {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "A request parameter has an invalid data type.");
    problem.setTitle("Invalid parameter");
    problem.setProperty("code", "REQUEST_PARAMETER_INVALID");
    return ResponseEntity.badRequest().body(problem);
}
```

There is no need to create a handler for every framework exception. Identify client errors likely to occur frequently and normalize them to a consistent schema; unexpected errors should go through a safe fallback handler.

If using a generic `Exception.class` handler, also explicitly map other framework exceptions whose default status the application wants to preserve, such as `HttpRequestMethodNotSupportedException` (`405`), `HttpMediaTypeNotSupportedException` (`415`), and `HttpMediaTypeNotAcceptableException` (`406`). If the application intentionally uses `ResponseStatusException`, preserve its status with a dedicated handler or avoid letting the generic handler override its semantics.

## 7. Handling Errors for HTML Pages

Server-rendered MVC applications typically need to display an error page instead of JSON. `@ControllerAdvice` with `ModelAndView` can select a template and HTTP status.

Example advice for page Controllers:

```java
@ControllerAdvice(basePackages = "com.example.web.page")
public class PageExceptionHandler {

    @ExceptionHandler(TaskNotFoundException.class)
    public ModelAndView handleTaskNotFound(
            TaskNotFoundException exception,
            HttpServletResponse response) {

        response.setStatus(HttpStatus.NOT_FOUND.value());

        ModelAndView view = new ModelAndView("errors/not-found");
        view.addObject("title", "Task not found");
        view.addObject("message", "The task may have been deleted or is no longer available.");
        return view;
    }

    @ExceptionHandler(InvalidTaskTransitionException.class)
    public ModelAndView handleTransition(
            InvalidTaskTransitionException exception,
            HttpServletResponse response) {

        response.setStatus(HttpStatus.CONFLICT.value());

        ModelAndView view = new ModelAndView("errors/conflict");
        view.addObject("title", "Action cannot be performed");
        view.addObject("message",
                "The task state has changed. Please reload the page and try again.");
        return view;
    }
}
```

Error templates can provide links back to the list, reload instructions, or a support reference ID. Keep the HTTP status accurate even when rendering HTML error pages; returning `200 OK` for a not-found page misleads search engines, browsers, and monitoring tools.

### Errors Arising Directly Within a Form

Not every form error should go through global advice. When field validation fails, the right approach is usually returning the same form template with `BindingResult` and the user's entered data:

```java
@PostMapping("/tasks")
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors) {

    if (errors.hasErrors()) {
        return "tasks/form";
    }

    taskService.create(form);
    return "redirect:/tasks";
}
```

For business errors tied directly to a specific field or action, the Controller can add a global error to `BindingResult` using `errors.reject(...)` and re-render the form. For missing-resource errors or general failures, centralized advice is usually more suitable.

After a successful action, Post/Redirect/Get navigates to the result page. For a business error handleable by returning to the detail page, the Controller can place a message in a flash attribute and redirect. Keep form data whenever the user must correct input; do not redirect and discard all entered data.

## 8. Distinguishing Business Errors from Authentication and Authorization Errors

Authentication and authorization errors are usually handled in the Spring Security filter chain before the request reaches a Controller. Therefore, not every `AuthenticationException` or `AccessDeniedException` is caught directly by a regular `@RestControllerAdvice`.

For APIs, configure `AuthenticationEntryPoint` for unauthenticated cases and `AccessDeniedHandler` for authenticated users lacking permissions. Both components can share an error response factory to maintain a consistent schema with `ControllerAdvice`.

For HTML apps, `AuthenticationEntryPoint` typically redirects to a login page; `AccessDeniedHandler` can render an insufficient-permission page. Avoid redirect loops when the login page or error page also falls inside protected URLs.

Key principles:

- Authentication answers "who is the sender?"; authorization answers "is that person allowed to do this?".
- Do not trust roles or user IDs sent by the client in the body.
- Check permissions per resource on the server.
- `404` may be used instead of `403` when policy forbids disclosing resource existence.
- Do not return details about accounts, groups, or sensitive resources to unauthorized callers.

## 9. Handling Unexpected Errors and Safe Responses

Unexpected errors must not leak internal details. For example, this response is unsafe:

```json
{
  "error": "org.postgresql.util.PSQLException",
  "message": "Connection to db-prod.internal:5432 failed",
  "stackTrace": "..."
}
```

A more appropriate response:

```json
{
  "type": "https://example.invalid/problems/internal-error",
  "title": "A server error occurred",
  "status": 500,
  "detail": "The system could not complete the request. Please try again later.",
  "code": "INTERNAL_ERROR",
  "traceId": "01J8EXAMPLE7Q2M4N9"
}
```

Public responses provide only enough information for users to know what to do and for support to look up the event. Stack traces, SQL queries, internal hostnames, file paths, tokens, and configuration details belong in access-controlled logs.

A catch-all handler can produce a `500` response:

```java
@ExceptionHandler(Exception.class)
public ResponseEntity<ProblemDetail> handleUnexpected(
        Exception exception,
        HttpServletRequest request) {

    Object traceValue = request.getAttribute("traceId");
    String traceId = traceValue instanceof String value ? value : null;
    log.error("Unhandled request failure; traceId={}", traceId, exception);

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "The system could not complete the request. Please try again later.");
    problem.setTitle("Server error");
    problem.setProperty("code", "INTERNAL_ERROR");
    if (traceId != null && !traceId.isBlank()) {
        problem.setProperty("traceId", traceId);
    }

    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(problem);
}
```

This example assumes `log` is configured with SLF4J and a Filter or trusted tracing component has set the `traceId` attribute on the request. Do not take an arbitrary client header directly as a trace ID without validating format and generation rules. It is better for the gateway or application to generate a structured trace ID, put it into the logging context, and return it in the response.

The catch-all handler should come after specific handlers. Do not catch `Throwable` to hide critical JVM errors. Nor should you return the same status for every known exception; business and protocol errors must be mapped before reaching the `500` branch.

## 10. Logging and Error Observability

A good response helps the client act; logs and metrics help developers find root causes. These two goals require different information.

Useful log information may include:

- Trace ID or correlation ID.
- HTTP method, route template, and status.
- Stable business error code.
- Exception name and stack trace for technical errors.
- Duration, dependency name, and timeout type.
- Appropriately protected resource ID, if needed for investigation.

Do not log passwords, tokens, session cookies, entire request bodies, or unnecessary personal data. If part of the input must be logged, filter sensitive fields and bound lengths.

Operational guidelines:

- `4xx` errors caused by invalid client inputs usually do not need full stack traces at `error` level; log structurally at an appropriate level.
- `5xx` errors need server-side logging of technical causes and stack traces.
- Avoid logging the same exception multiple times across Controller, Service, and advice. Pick one logging point with full context.
- Monitor error rates by route and error code to detect abnormal changes.
- Separate expected business errors from infrastructure failures so alerts do not become noisy.
- Never display error messages containing internal data directly in the UI.

## 11. Localizing Error Messages

User-facing messages may need to be displayed in the user's chosen language. Do not hardcode Vietnamese or fixed prose strings inside the Domain Model or exceptions as the sole source for all clients.

One approach is attaching an error code or message key to errors, then using `MessageSource` to retrieve locale-specific messages in the presentation layer:

```java
@ExceptionHandler(InvalidTaskTransitionException.class)
public ResponseEntity<ProblemDetail> handleTransition(
        InvalidTaskTransitionException exception,
        Locale locale) {

    String detail = messageSource.getMessage(
            "task.transition.not-allowed",
            null,
            "Unable to perform this action in the current state.",
            locale);

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, detail);
    problem.setTitle(messageSource.getMessage(
            "error.conflict.title", null, "Conflict", locale));
    problem.setProperty("code", "TASK_TRANSITION_NOT_ALLOWED");

    return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
}
```

`messageSource` is injected via constructor or field according to Spring configuration. The API can return messages based on `Accept-Language`, or the client can rely purely on `code` and localize on its own. The contract should specify which side is responsible for translating messages.

Error codes do not change across languages. Thus, client logic remains stable when wording is revised.

## 12. Transaction Boundaries and When Errors Occur

A business error can occur before writing data, inside a transaction, or after data has committed.

- **Before transaction:** validation or permission checks can reject the request without changing data.
- **Inside transaction:** if the operation fails, the transaction must roll back to avoid saving partial state.
- **After commit:** the response or an external side effect may fail even though primary data was saved.

In Spring, `@Transactional` defaults to rolling back on `RuntimeException` and `Error`; checked exceptions do not roll back by default unless `rollbackFor` or a corresponding policy is configured. Thus, exception types and transaction configuration must be designed deliberately.

Do not catch an exception inside a Service and continue as if the transaction were still safe when state has been marked rollback-only. If you need to return an expected failure outcome without rolling back, consider an explicit result type or appropriate transaction boundaries.

For side effects like sending emails or calling payment gateways, a database transaction cannot roll back actions that already occurred in external systems. Transactional outbox, controlled retries, and reconciliation workflows can manage those cases.

## 13. Testing Error-to-Response Mapping

Error testing must verify both the business cause and the HTTP/HTML contract seen by the client.

| Test Level | What to Verify | Example |
|---|---|---|
| Model unit test | Rules throw errors or return expected outcomes | Cannot complete a cancelled task |
| Service unit test | Exceptions propagate or translate properly | Task not found; actor lacks permission |
| MVC test | Exceptions map to right status and body | `409`, `404`, error code, and `detail` field |
| HTML controller test | Right template, status, and message | `errors/not-found` page with `404` |
| Security test | Entry point and access denied return right response | `401`/`403` or login redirect |
| Integration test | Transaction rolls back and data is not partially saved | Failure mid-update |
| Observability test | Trace ID appears in logs/responses per contract | Error searchable without exposing sensitive data |

Example API test with MockMvc:

```java
@WebMvcTest(TaskApiController.class)
class TaskApiControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    TaskCommandService taskCommandService;

    @Test
    void mapsInvalidTransitionToConflictProblem() throws Exception {
        given(taskCommandService.complete(42L, 7L))
                .willThrow(new InvalidTaskTransitionException(
                        TaskStatus.CANCELLED, TaskStatus.COMPLETED));

        mockMvc.perform(post("/api/tasks/42/complete")
                        .with(authentication(testAuthenticationForUser(7L)))
                        .with(csrf()))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.status").value(409))
                .andExpect(jsonPath("$.code")
                        .value("TASK_TRANSITION_NOT_ALLOWED"));
    }
}
```

This test assumes Spring MVC advice configuration is loaded in the test slice, CSRF is enabled, and `testAuthenticationForUser` is a helper returning an `Authentication` with a principal of type `AppUserPrincipal` expected by the Controller. In newer Spring Boot versions, `@MockBean` can be replaced with the corresponding mock bean API. Add tests for not-found errors, validation errors, unexpected exceptions, and security errors.

## 14. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Returning raw `exception.getMessage()` to clients | Leaks internal details or confusing wording | Map to public messages and stable error codes |
| Model depends on `HttpStatus` | Business logic coupled to HTTP | Use domain exceptions or result types |
| Every error returns `500` | Clients cannot distinguish input, permission, and conflict errors | Map known errors to appropriate statuses |
| Every error returns `200` | Monitoring and clients misinterpret results | Use semantically accurate HTTP statuses |
| Every Controller catches and formats errors | Duplicated logic, inconsistent responses | Use `@ControllerAdvice` or `@RestControllerAdvice` |
| Using one advice for both HTML and API without scoping | Web pages may receive JSON or APIs may receive HTML | Scope advice by package or Controller type |
| Returning stack traces to clients | Reveals system internals and sensitive data | Log internally, return generic error with trace ID |
| Logging exceptions at every layer | Duplicate logs, harder root-cause lookup | Pick one logging point with full context |
| Assuming authentication errors always go through `ControllerAdvice` | Cannot handle errors in Security filter chain | Configure `AuthenticationEntryPoint` and `AccessDeniedHandler` |
| Ignoring rollback on failure | May save partial state | Design clear transaction and rollback policies |

## 15. Process for Designing an Error Response

When adding a rule or endpoint, determine:

1. Is the error input validation, business rule, authentication, authorization, conflict, or technical?
2. Is it detected in the Model, Service, Controller, filter, or integration layer?
3. Is it an expected outcome better returned as a result type, or is an exception more appropriate?
4. For current clients, which HTTP status accurately reflects the situation?
5. What stable error code, invalid-field list, or action guidance does the client need?
6. Is the response HTML or JSON, and which advice is responsible?
7. Does the message need localization? Does it expose any internal data?
8. Does the error occur before or after commit; does data need rollback or reconciliation?
9. Do logs and traces have sufficient context to investigate without recording sensitive data?
10. Are status, error schema, templates, security, and transactions covered by tests?

Turning business errors into meaningful responses means keeping rules in the Model and Service, then expressing outcomes according to each client's contract. `ControllerAdvice` centralizes exception mapping; HTML needs clear pages and guidance; APIs need stable status codes, error codes, and schemas. When public messages are separated from internal details, logs are controlled, and transactions are handled properly, an MVC application becomes both easier to use and easier to operate.
