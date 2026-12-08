# Centralized Error Handling and Boundaries of Per-Controller Handling

In an MVC application, errors can arise during request binding, data validation, business rule execution, database access, or external service calls. If every Controller catches every exception and builds its own response, handling quickly becomes duplicated and inconsistent. Conversely, if every error is pushed to a global handler without considering context, cases needing custom form feedback or UI flows also become awkward to handle.

The right design divides responsibilities: **centralized handling** handles cross-cutting policies such as mapping exceptions to HTTP responses, API error formatting, error codes, logging, and correlation IDs; **per-Controller handling** handles situations with meaning specific to the current screen or action, such as displaying errors next to form fields, preserving user-entered values, or choosing a recoverable navigation branch.

In MVC, the Controller receives requests and decides responses; the Model or application service detects and expresses business errors; the View presents appropriate messages. Error handlers must preserve this boundary and prevent technical failures from leaking into the UI or losing information users need to fix input.

## 1. Why Do We Need an Error-Handling Strategy?

A web application encounters many kinds of errors with different causes and responses:

- Malformed requests or missing required fields.
- User lacks permission to perform an action.
- Resource does not exist or has been deleted.
- Action is invalid given current business state.
- Database or external service temporarily unavailable.
- Unexpected programming bugs.

If all errors are handled with `try/catch` blocks inside every Controller, the codebase duplicates status code selection, error body construction, logging, and hiding internal details. One endpoint might return `404` for a missing resource while another returns `500` for the exact same case. Clients struggle to handle errors consistently, and users receive confusing messages.

Conversely, a global handler cannot decide every UI detail on its own. When a task-creation form fails on the title field, the page needs to retain what the user typed and render the error right next to that field. That is local context belonging to the current screen, which the Controller can handle directly.

A solid strategy answers three questions:

1. What category does the error belong to, and which component has enough context to identify it?
2. What outcome must the error be translated into for the protocol or UI?
3. What information may be sent to users, and what should only be logged internally?

## 2. Distinguishing Error Detection, Propagation, and Handling

These three activities are related but distinct:

| Activity | Responsibility | Example |
|---|---|---|
| **Error detection** | Recognize an invalid condition | Model detects a cancelled task cannot be completed |
| **Error propagation** | Pass the error to where a response decision can be made | Service throws `TaskStateConflictException` |
| **Error handling** | Choose a recovery action or build an appropriate response | Controller returns edit page with message; advice returns HTTP 409 |

The Model or application service should detect violations of rules it owns. Repositories or adapters can detect storage errors and translate technical errors into exceptions suited to the application boundary. The Controller or centralized handler decides how to represent the error for HTTP and Views.

Do not catch exceptions in low layers and return fake values such as `null`, an empty list, or `true` if that loses the failure's meaning. When higher layers receive something that looks like success, they can generate wrong responses or proceed with invalid data.

### 2.1. Exceptions Are Not User Messages

Exception names and internal messages serve diagnostics, not the UI contract. Example:

~~~java
throw new TaskStateConflictException(
    "Cannot complete task because state=CANCELLED, taskId=..."
);
~~~

Internal details are helpful in logs, but public responses should simply state that the task cannot be completed in its current state. Never return stack traces, table names, SQL statements, file paths, hostnames, tokens, or raw library messages to users.

## 3. Classify Errors Before Choosing Where to Handle Them

Errors can be categorized by the boundary where they arise:

| Error Category | Example | Typical Response |
|---|---|---|
| Binding / request syntax | Invalid JSON, invalid date format | 400 Bad Request |
| Input validation | Blank title or exceeding limit | 400 or 422 per API contract |
| Authentication | Not logged in or invalid credentials | 401 Unauthorized |
| Authorization | Logged in but not permitted | 403 Forbidden |
| Not found | ID maps to no resource | 404 Not Found |
| Business conflict | Current state disallows operation | 409 Conflict |
| Rate limiting | Client sent too many requests | 429 Too Many Requests |
| Temporary infrastructure failure | Dependency or database unavailable | 503 Service Unavailable where appropriate |
| Unexpected error | Null dereference, bug, or unclassified error | 500 Internal Server Error |

Status codes are part of the HTTP contract. Do not pick codes solely by exception name; consider the meaning the client needs to understand. For instance, data validation may use `400` or `422` depending on API conventions, but it must be consistent.

### 3.1. Business Errors and Technical Errors Differ

Business errors are predictable outcomes from application rules: a locked task, insufficient balance, an already taken name, or a disallowed state transition. These errors typically need stable error codes so clients can display messages or guide users.

Technical errors are infrastructure or program failures: lost database connection, external service timeout, serialization error, or bugs. Do not pretend these failures are normal business outcomes. Log them with diagnostic context, return safe responses, and allow system monitoring to detect them.

## 4. Error-Handling Flow in MVC

A common flow has errors originate in a use case, propagate through the Controller, and get mapped into a response by a centralized handler:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Controller"]
    B --> C["Application Service / Model"]
    C --> D{"Succeeded?"}
    D -->|Yes| E["Create ViewModel / Response"]
    E --> F["Successful HTTP response"]
    D -->|No| G["Exception or error result"]
    G --> H["Exception resolver / ControllerAdvice"]
    H --> I["Classify and map error"]
    I --> J["HTTP error response / Error View"]
    J --> K["Client displays message"]
~~~

In Spring MVC, exception resolution mechanisms can use:

- Exception handlers placed directly inside a Controller.
- Controller advice applied to one or more Controllers.
- Spring MVC's exception resolvers.
- Error handling in filters, Spring Security, or the container for errors outside the Controller execution flow.

A centralized handler is one part of MVC's exception resolution mechanism, not the only place in the whole application capable of detecting or handling errors.

## 5. Centralized Handling with Spring MVC

Spring MVC provides `@ControllerAdvice` and `@RestControllerAdvice` to define shared exception-handling methods.

- **`@ControllerAdvice`** applies to selected Controllers and can return a View, `ModelAndView`, or response.
- **`@RestControllerAdvice`** combines `ControllerAdvice` with `ResponseBody`, suitable for APIs returning JSON or response data.
- **`@ExceptionHandler`** maps an exception type to a handler method.
- **`ResponseEntityExceptionHandler`** provides extension points for several standard exceptions raised by Spring MVC.

### 5.1. Shared API Error Handler

Suppose an API uses a stable error structure:

~~~java
public record ApiFieldError(
    String field,
    String message
) {}

public record ApiError(
    String code,
    String message,
    List<ApiFieldError> fieldErrors,
    String traceId
) {}
~~~

Centralized handler:

~~~java
@RestControllerAdvice(basePackages = "com.example.tasks.api")
class ApiExceptionHandler {

    private final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(TaskNotFoundException.class)
    ResponseEntity<ApiError> handleNotFound(
        TaskNotFoundException exception
    ) {
        ApiError body = new ApiError(
            "TASK_NOT_FOUND",
            "Task not found.",
            List.of(),
            MDC.get("traceId")
        );

        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(body);
    }

    @ExceptionHandler(TaskStateConflictException.class)
    ResponseEntity<ApiError> handleConflict(
        TaskStateConflictException exception
    ) {
        ApiError body = new ApiError(
            "TASK_STATE_CONFLICT",
            "The current state does not allow this operation.",
            List.of(),
            MDC.get("traceId")
        );

        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> handleValidation(
        MethodArgumentNotValidException exception
    ) {
        List<ApiFieldError> fields =
            exception.getBindingResult().getFieldErrors().stream()
                .map(error -> new ApiFieldError(
                    error.getField(),
                    error.getDefaultMessage()
                ))
                .toList();

        ApiError body = new ApiError(
            "VALIDATION_FAILED",
            "Submitted data is invalid.",
            fields,
            MDC.get("traceId")
        );

        return ResponseEntity.badRequest().body(body);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> handleUnreadableBody(
        HttpMessageNotReadableException exception
    ) {
        ApiError body = new ApiError(
            "INVALID_REQUEST_BODY",
            "Request body is malformed.",
            List.of(),
            MDC.get("traceId")
        );

        return ResponseEntity.badRequest().body(body);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> handleUnexpected(Exception exception) {
        String traceId = MDC.get("traceId");

        log.error("Unhandled API error, traceId={}", traceId, exception);

        ApiError body = new ApiError(
            "INTERNAL_ERROR",
            "An error occurred. Please try again later.",
            List.of(),
            traceId
        );

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(body);
    }
}
~~~

This example illustrates the structure; real applications must ensure matching imports, Spring version, trace ID mechanism, and exception conventions. The catch-all handler for `Exception` should be the final fallback within the advice's scope. Known errors should have specific handlers to keep status codes and messages stable.

Do not include `exception.getMessage()` in the response. Messages from databases or libraries may contain internal information. Validation field errors should also use controlled messages; do not return rejected values when a field might contain passwords, tokens, or sensitive data.

### 5.2. Using Problem Details When the API Needs a Standard Format

Spring Framework 6 supports `ProblemDetail` to represent errors in HTTP's Problem Details format. This helps APIs offer a uniform error structure without defining every field from scratch.

~~~java
@ExceptionHandler(TaskNotFoundException.class)
ResponseEntity<ProblemDetail> handleNotFound(
    TaskNotFoundException exception
) {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.NOT_FOUND,
        "Task not found."
    );

    problem.setTitle("Resource not found");
    problem.setProperty("code", "TASK_NOT_FOUND");
    problem.setProperty("traceId", MDC.get("traceId"));

    return ResponseEntity
        .status(HttpStatus.NOT_FOUND)
        .body(problem);
}
~~~

Problem Details fits APIs requiring an extensible error format. If a project already has a custom `ApiError`, there is no need to change solely to adopt a new type; what matters is a consistent contract, stable error codes, and avoiding internal information leaks.

## 6. Classifying Exceptions at the Application Layer

Centralized handlers work well when application services and the Model emit clear, meaningful exceptions. Do not force `ControllerAdvice` to parse free-form messages or recognize specific JDBC or ORM exceptions all over the codebase.

Example of a group of application exceptions:

~~~java
public class TaskNotFoundException extends RuntimeException {
    public TaskNotFoundException(UUID taskId) {
        super("Task not found: " + taskId);
    }
}

public class TaskStateConflictException extends RuntimeException {
    public TaskStateConflictException(String message) {
        super(message);
    }
}

public class DuplicateTaskNameException extends RuntimeException {
    public DuplicateTaskNameException(String message) {
        super(message);
    }
}
~~~

The application service can convert repository errors or business outcomes into exceptions in the application's language. `ControllerAdvice` does not need to know which database constraint or vendor code was used in order to return `409` for a naming conflict.

Do not create a separate exception class for every line of code. Create an exception type when it carries a distinction the calling layer needs to handle differently. If multiple errors share the same response policy and need no distinction, a single error type with a code or classification property can be used.

### 6.1. Do Not Use Messages to Decide Status Codes

Fragile handling approach:

~~~java
@ExceptionHandler(RuntimeException.class)
ResponseEntity<?> handle(RuntimeException exception) {
    if (exception.getMessage().contains("not found")) {
        return ResponseEntity.notFound().build();
    }

    return ResponseEntity.internalServerError().build();
}
~~~

Messages can change, be localized, overlap in wording, or contain untrusted data. Rely on exception types or structured error codes, not substring parsing of messages to infer semantics.

### 6.2. Translating Infrastructure Errors at the Right Adapter

If a repository uses JDBC, JPA, or an external client, the adapter can translate technology exceptions into meaningful application exceptions. For instance, an email unique constraint violation can become `DuplicateEmailException`. A dependency timeout can become `ExternalServiceUnavailableException`.

Translation should preserve the original exception as `cause` for logging and diagnostics, while public responses display only curated information. Do not catch every `DataAccessException` and turn it into "not found", because connection errors and query errors mean different things.

## 7. When Should Errors Be Handled Directly in the Controller?

Not every error should be pushed to a global handler. Controller-level handling fits when the Controller has screen- or request-specific context needed for recovery.

Common cases:

- Binding and validation of an HTML form that must preserve user-entered values.
- A business error that can be attached to a specific field via `BindingResult`.
- An optional secondary operation fails while the main page continues with a warning message.
- An endpoint has a specialized response contract not shared by other endpoints.
- A recoverable navigation branch that exists only within a single screen flow.

Example of form validation handling:

~~~java
@PostMapping("/tasks")
String create(
    @Valid @ModelAttribute("form") CreateTaskForm form,
    BindingResult errors,
    RedirectAttributes redirectAttributes
) {
    if (errors.hasErrors()) {
        return "tasks/new";
    }

    try {
        taskService.create(form.title());
    } catch (DuplicateTaskNameException exception) {
        errors.rejectValue(
            "title",
            "task.title.duplicate",
            "Task name is already in use."
        );

        return "tasks/new";
    }

    redirectAttributes.addFlashAttribute(
        "notice",
        "Task created."
    );

    return "redirect:/tasks";
}
~~~

The Controller can handle `DuplicateTaskNameException` locally because it knows the error should appear next to the `title` field and the form needs to re-render. `BindingResult` must immediately follow the parameter annotated with `@Valid` or `@Validated` so Spring attaches binding/validation errors to the right argument.

Reload auxiliary View data if the form page includes selection lists such as categories or assignees. Returning the template without reference data can cause rendering errors even though the business error was handled.

### 7.1. Handling Predictable Business Outcomes

Not every unsuccessful situation needs an exception. If an operation frequently produces expected rejections, the application service can return a result type or outcome with explicit states.

Examples:

- Insufficient inventory.
- Cannot submit request because the order is closed.
- Task name already exists during a pre-check operation.
- User has not completed a prerequisite step.

Using a result type can keep normal flows readable and avoid using exceptions for routine control flow. However, unexpected failures or uncontinuable violations should still be represented by appropriate exceptions. Regardless of the approach, the Controller must convert outcomes into consistent responses.

## 8. Limits of Per-Controller Handling

Local handling becomes problematic when the same policy is duplicated across multiple endpoints.

Warning signs to watch for:

- Multiple Controllers share identical catch blocks mapping `NotFound` to `404`.
- Each endpoint constructs a different JSON error structure.
- Some places log stack traces while others ignore them completely.
- The same business exception is handled differently despite having the same API contract.
- Controllers must know database or third-party library details.
- The same error originating from different use cases produces inconsistent responses.
- Error codes and messages are scattered, making synchronized updates difficult.

Example of duplication:

~~~java
try {
    taskService.complete(id);
} catch (TaskNotFoundException exception) {
    return ResponseEntity.notFound().build();
}
~~~

If multiple Controllers must write this same logic, move the `TaskNotFoundException` mapping into a shared advice. Controllers simply call the use case; the shared handler decides the status and body.

There is no need to eliminate every `catch` from Controllers. The goal is for local handling to retain only endpoint-specific context while repeated policies are centralized.

## 9. Limits of Centralized Handling

Centralized handling can also be overused. An oversized advice can become a dumping ground for business logic, knowing about every screen type, calling repositories, or trying to recover from every error.

`ControllerAdvice` should not:

- Load entities or mutate business state to "fix" an error.
- Decide resource access permissions based on exception messages.
- Convert every exception into `400` or `500` without classification.
- Return HTML to API endpoints or JSON to HTML pages under rigid rules ignoring contracts.
- Swallow errors and return successful responses.
- Contain logic specific to a single form or screen.
- Log the same exception repeatedly at every layer.
- Depend unnecessarily on request bodies or sensitive data.

Advice should focus on mapping and shared policy. If error handling requires querying data, modifying state, or executing rules, move that logic into a use case or explicit application service, then let the Controller or advice build the response.

## 10. Controller-Local Handlers and `ControllerAdvice`: Order and Scope

Spring MVC supports `@ExceptionHandler` directly inside a Controller as well as in `@ControllerAdvice` classes. A Controller's local handler is evaluated before global advice for that Controller. Thus, a local handler can override the shared policy for the exceptions it handles.

This is useful when one screen needs custom behavior, though it can also become confusing if the same exception is handled in multiple places. Restrict local handlers to errors that genuinely need local context.

### 10.1. Scoping Advice

Advice can apply to the whole application or only a group of Controllers. Example:

~~~java
@RestControllerAdvice(basePackages = "com.example.api")
class ApiExceptionHandler {
    // Map API errors
}

@ControllerAdvice(basePackages = "com.example.web")
class WebExceptionHandler {
    // Select error views for HTML pages
}
~~~

Separating advice by interface type lets APIs and HTML pages share application exceptions while producing different responses. APIs can return JSON with stable codes; HTML interfaces can render error templates or redirect appropriately.

Spring also supports scoping advice by controller type or annotation. When multiple advices apply simultaneously, handler order and specificity must be clearly designed. Avoid creating multiple broad advices with overlapping `Exception.class` handlers without controlling precedence.

### 10.2. Prefer Specific Handlers Before Generic Handlers

A handler for `TaskNotFoundException` should be more specific than an `Exception.class` handler. Generic handlers serve only as a fallback for unclassified errors. If a broad advice has high precedence and catches too widely, it can shadow specific handlers in other advices.

Organize handlers by policy and Controller scope, and write tests for cases where an exception could match multiple handlers.

## 11. Validation and Binding Errors

Validation is an area where centralized and local handling must be clearly separated.

### 11.1. HTML Forms with `BindingResult`

With `@ModelAttribute` and `@Valid`, if `BindingResult` or `Errors` immediately follows the validated parameter, the Controller can receive the errors and decide to re-render the form:

~~~java
@PostMapping("/profile")
String update(
    @Valid @ModelAttribute("form") ProfileForm form,
    BindingResult errors
) {
    if (errors.hasErrors()) {
        return "profile/edit";
    }

    profileService.update(form);
    return "redirect:/profile";
}
~~~

This works well because the View needs to retain entered data and show per-field errors. Do not let global advice turn every form validation error into JSON `400` when the user is interacting with an HTML page.

### 11.2. JSON APIs with Centralized Validation Errors

With `@RequestBody` and `@Valid`, if no `BindingResult` handles errors in the method, Spring MVC typically throws `MethodArgumentNotValidException`. Advice can convert the errors into a unified JSON structure.

Response example:

~~~json
{
  "code": "VALIDATION_FAILED",
  "message": "Submitted data is invalid.",
  "fieldErrors": [
    {
      "field": "title",
      "message": "Title must not be blank."
    }
  ],
  "traceId": "..."
}
~~~

Do not return user-entered values in `fieldErrors` if the field may contain secret data. For type-binding errors, such as a string that cannot parse into a number, provide a generic, safe message.

### 11.3. Method-Level Validation Errors

In addition to object validation, Spring can raise errors when constraints are placed directly on Controller method parameters. In newer Spring MVC versions, `HandlerMethodValidationException` can occur for method validation. Handle the error type matching the framework version and how method validation is enabled in the project.

Do not handle only `MethodArgumentNotValidException` and assume all validation errors go through the same exception type.

## 12. Security Errors May Occur Outside `ControllerAdvice`

An important point: not all HTTP errors go through a Controller.

Spring Security can reject requests inside the filter chain before `DispatcherServlet` invokes the Controller. When that happens, `ControllerAdvice` is not the right place to handle all authentication and authorization errors.

Typically:
- **`AuthenticationEntryPoint`** builds the response when a request is unauthenticated or authentication fails.
- **`AccessDeniedHandler`** handles cases where the caller is authenticated but lacks permission.
- Method security can raise errors during service/controller calls and needs integration with the application's security handling.

Therefore, align the error structure and correlation ID between security handlers and MVC advice while preserving each mechanism's boundary. Do not try to catch every `AccessDeniedException` in `ControllerAdvice` and assume you have covered the filter chain.

Do not disclose whether a specific account exists if security policy requires hiding that information. User messages must be helpful enough without leaking authentication details or internal permissions.

## 13. Errors in Filters, Async Flows, and Committed Responses

`ControllerAdvice` handles exceptions within Spring MVC's request-resolution flow. Certain errors outside that scope need corresponding mechanisms:

- Exceptions in a Servlet Filter occurring before or after `DispatcherServlet` must be handled in the filter or container error handling.
- Exceptions in the Spring Security filter chain are handled by security handlers.
- Background jobs running after the request finishes need separate logging, retries, and error channels; a new HTTP response cannot be sent to a closed request.
- For async requests such as `DeferredResult` or `Callable`, errors are routed back through Spring MVC's async dispatch lifecycle if raised during that request lifecycle; test the exact implementation carefully.
- Once a response is committed or streaming has started, the server may no longer be able to change the status code or replace the body with an error page.

Do not assume a `@RestControllerAdvice` class catches every exception in the JVM. Its scope is one part of the web request pipeline.

## 14. Logging, Correlation IDs, and Safe Information

A helpful user-facing response does not need to contain technical details. To let developers investigate, log server-side with appropriate context.

### 14.1. Logging by Severity

- Expected input errors or business conflicts usually do not need stack traces at `ERROR` level for every occurrence.
- Infrastructure failures or unexpected errors need full diagnostic details logged, typically with exception and trace ID.
- Do not log the same exception across multiple layers if that creates duplicate stack traces.
- Do not log tokens, passwords, session cookies, payment data, or full request bodies containing personal data.

Logs should include a request ID or correlation ID to link logs across Controller, service, and adapters. The ID should be generated or validated in trusted middleware; never log arbitrary client-supplied header values directly without bounding and sanitizing them.

### 14.2. Responses Must Not Contain Stack Traces

A safe error response typically contains:
- A stable error code, e.g., `TASK_NOT_FOUND`.
- A short message suited to the user or client.
- A list of field errors if it is validation.
- A trace ID for support to look up logs.
- A status code reflecting the error's meaning.

Do not return stack traces, internal class names, file paths, SQL, database hostnames, or raw exception messages. Those details help attackers understand system internals and can leak data.

### 14.3. Avoiding Duplicate Logging

If the repository logs an error and throws an exception, the service logs it again, and `ControllerAdvice` logs the stack trace too, one error appears multiple times. Designate one place responsible for logging the full stack trace, typically the final error-handling boundary; lower layers only add context when truly needed.

## 15. Designing Error Views for HTML Applications

For server-rendered applications, the error handler can return a shared View for unexpected errors or specific status codes.

~~~java
@ControllerAdvice(basePackages = "com.example.web")
class WebExceptionHandler {

    @ExceptionHandler(TaskNotFoundException.class)
    ModelAndView handleNotFound(TaskNotFoundException exception) {
        ModelAndView view = new ModelAndView("errors/not-found");
        view.setStatus(HttpStatus.NOT_FOUND);
        view.addObject(
            "message",
            "The requested task was not found."
        );
        return view;
    }

    @ExceptionHandler(Exception.class)
    ModelAndView handleUnexpected(Exception exception) {
        ModelAndView view = new ModelAndView("errors/server-error");
        view.setStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        view.addObject(
            "message",
            "An error occurred. Please try again later."
        );
        return view;
    }
}
~~~

An error page should:
- Display a clear message and appropriate status.
- Provide a safe way back or navigation links.
- Not display stack traces or sensitive data.
- Not depend on form data or expired sessions.
- Still work even when the primary service is failing.

Not every error needs a separate HTML page. For validation errors, returning the form itself is usually better. For not-found errors, a 404 page fits. For server errors, a generic page avoids exposing internal details.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Each Controller maps the same exception | Inconsistent responses and statuses | Use advice for shared policies |
| Routing all errors into one `Exception` handler | Loses distinction between 400, 404, 409, 500 | Classify exceptions and add specific handlers |
| Advice contains business logic | Inverts MVC boundaries, hard to reuse | Keep business decisions in Model/use cases |
| Controller does not preserve form validation errors | Users lose entered data | Use `BindingResult` and re-render the form |
| Returning exception message or stack trace | Leaks internal details | Use safe messages and trace IDs |
| Using message strings to classify errors | Fragile when wording changes | Use exception types or error codes |
| Catching `Throwable` or `Error` to continue | Can hide critical runtime failures | Only catch handleable exception types |
| Assuming `ControllerAdvice` handles Security filter errors | Some auth/authz errors bypass MVC | Configure `AuthenticationEntryPoint` and `AccessDeniedHandler` |
| Logging stack traces at every layer | Duplicate logs, harder investigation | Pick a single full-logging boundary |
| Returning `200` for error responses | Clients misread requests as successful | Pick status codes per the HTTP contract |

## 17. Testing the Error-Handling Strategy

Tests do not just confirm a handler was called. Verify status, body, View, safe data, and that distinct errors are not accidentally lumped together.

| Scope | What to Test |
|---|---|
| Controller-local | Form validation, `BindingResult`, entered data preserved, messages attached to right fields |
| Global API advice | Business exceptions map to right status, error code, and body |
| Web advice | Correct error View and status selected |
| Security handler | Unauthenticated returns 401; unauthorized returns 403 per contract |
| Fallback | Unexpected errors return safe 500 with trace ID |
| Logging | Needed context included, no tokens or sensitive data logged |
| Async/filter | Errors outside Controller handled in the right pipeline |
| Response contract | No stack traces, SQL, or internal messages returned |

API test example with MockMvc:

~~~java
@Test
void returnsNotFoundForMissingTask() throws Exception {
    mockMvc.perform(get("/api/tasks/{id}", UUID.randomUUID()))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code").value("TASK_NOT_FOUND"))
        .andExpect(jsonPath("$.message").exists());
}
~~~

For an HTML form, test when `title` is empty:
- Response re-renders the expected template.
- Error is attached to the `title` field.
- Values of other fields are preserved.
- Auxiliary page data is still loaded.
- The creation use case is not called.

For unexpected errors, check that the response contains only a generic message and trace ID; stack traces must be in internal logs, not in the response body.

## 18. Process for Deciding Where to Handle an Error

When a new error arises, follow these steps:

1. Identify whether the error originates in binding, validation, Model, persistence, security, or an external adapter.
2. Classify the error as input, business, authentication/authorization, infrastructure, or unexpected.
3. Determine whether the error needs screen/request-specific context for recovery.
4. If the response policy is shared, create or reuse a handler in `ControllerAdvice`.
5. If form state must be preserved, attach errors to `BindingResult` or return a dedicated display outcome in the Controller.
6. If the error occurs in a Security filter or another filter, configure the handler in the appropriate pipeline.
7. Choose status code, error code, and message according to the contract.
8. Log in the right place, add a trace ID, and strip sensitive data.
9. Test both the error response and post-error data behavior.

A practical rule of thumb: if multiple Controllers need the same response behavior, centralize mapping; if a Controller needs local context to recover user interaction, handle locally. If business state needs changing, move that decision back into the Model or application service.

## 19. Key Takeaways

Centralized error handling standardizes how exceptions map to HTTP statuses, error codes, response structures, and logging. In Spring MVC, `@ControllerAdvice` and `@RestControllerAdvice` suit shared policies for selected Controllers.

Per-Controller handling suits request-specific context, especially HTML forms that must preserve input and show field-level errors. Avoid repeating the same HTTP policy across Controllers, yet avoid stuffing single-screen recovery logic into global advice.

Classify errors before choosing responses; keep business exceptions decoupled from framework details; do not return internal messages or stack traces; and remember that Security filters, Servlet Filters, background jobs, and committed responses have distinct lifecycles. A good strategy places each error at its proper boundary, giving users helpful guidance while letting developers investigate incidents without exposing internal system details.
