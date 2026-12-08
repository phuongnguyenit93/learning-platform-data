# Handling Invalid Requests or Unsupported Actions

## 1. Role of the Controller in Error Handling

In the Model–View–Controller architecture, the **Controller** receives HTTP requests, coordinates with the business layer, and chooses appropriate responses. A request is not always valid or executable. Data may be malformed, a resource may not exist, the user may lack permissions, the HTTP method may be unsupported by the endpoint, or the business action may be invalid in the current state.

The Controller must turn those situations into consistent responses so users or clients understand what happened. Good error handling has three goals:

- **Semantic accuracy:** the HTTP status code and response payload accurately describe the kind of problem.
- **Actionability:** users know which data to fix, which permission is missing, or which operation cannot be performed.
- **Safety:** responses never expose stack traces, SQL queries, credentials, or internal details.

The Controller should not house all error-detection rules itself. The router, security layer, binding/validation, Model, Service, and database each detect different kinds of errors. The Controller or a shared exception-handling mechanism is responsible for mapping them into appropriate responses.

## 2. Identifying Errors at Each Stage of a Request

A web request passes through multiple steps. Where an error is detected helps identify the responsible component:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Routing]
    B -->|No matching route| E1[404 Not Found]
    B -->|Route exists but method unsupported| E2[405 Method Not Allowed]
    B --> C[Security filter]
    C -->|Unauthenticated / insufficient permissions| E3[401 or 403]
    C --> D[Binding and validation]
    D -->|Malformed body / wrong data type| E4[400 Bad Request]
    D -->|Data fails constraints| E5[400 or 422]
    D --> F[Controller]
    F --> G[Service / Model]
    G -->|Resource not found| E6[404 Not Found]
    G -->|Business state conflict| E7[409 Conflict]
    G --> H[Repository / Database]
    H -->|Unexpected error| E8[500 Internal Server Error]
    H --> I[Success response]
~~~

The diagram illustrates the conceptual flow. Actual ordering and components depend on the framework. For example, in Spring Security, certain authentication or CSRF errors are handled in the security filter chain before the request reaches the Controller; Spring MVC's `@ControllerAdvice` does not automatically catch every error raised in that layer.

### Common error categories

1. **Routing errors:** URL matches no endpoint or HTTP method is unsupported.
2. **Authentication and authorization errors:** identity is invalid or user lacks permission to act.
3. **Binding and validation errors:** data cannot be converted or fails input constraints.
4. **Business errors:** operation conflicts with domain rules or current state.
5. **Storage and infrastructure errors:** database, dependent services, or system failures.

Proper classification prevents returning `400` for every failure or turning system errors into "data not found" messages.

## 3. Choosing Appropriate HTTP Status Codes

HTTP status codes are part of the contract between server and client. Clients rely on them to decide whether to show an error, prompt for login, retry, or modify the request.

| Code | Name | When to use |
|---|---|---|
| `400` | Bad Request | Malformed request syntax, binding failure, or invalid input data per API contract |
| `401` | Unauthorized | Request requires authentication, but credentials are missing or invalid; typically paired with `WWW-Authenticate` when appropriate |
| `403` | Forbidden | Caller is identified, yet lacks permission to perform the action |
| `404` | Not Found | Requested route or resource does not exist; sometimes used to hide resource existence per security policy |
| `405` | Method Not Allowed | Endpoint exists for the resource, but the submitted HTTP method is unsupported; response should include an `Allow` header |
| `406` | Not Acceptable | Server cannot produce a representation matching the client's `Accept` header |
| `409` | Conflict | Request is syntactically valid but conflicts with current state, e.g., ISBN already taken or book cannot be loaned in its current state |
| `412` | Precondition Failed | Conditions in request headers such as `If-Match` are not met |
| `415` | Unsupported Media Type | Server does not support the format sent via `Content-Type` |
| `422` | Unprocessable Content | Content syntax and media type are understood, yet contained instructions cannot be processed semantically |
| `429` | Too Many Requests | Client sent too many requests within a rate-limited window |
| `500` | Internal Server Error | Unexpected error occurred on the server with no safer specific error mapping |
| `501` | Not Implemented | Server lacks support for functionality needed to fulfill the request; do not use instead of a route not supporting a method |

### Distinguishing commonly confused codes

**400 vs. 422:** `400` is commonly used when requests have bad syntax, binding failures, or failing input validation. `422` describes payloads that parsed cleanly but cannot be processed semantically. For field validation errors, many APIs choose `400`; some choose `422`. What matters is consistent API documentation so clients do not have to guess.

**405 vs. 409:** `405` states that the endpoint does not accept the submitted HTTP method. `409` states that the action or update conflicts with the resource's current state. For example, an unsupported `DELETE /books/123` route can return `405`; whereas `POST /loans/123/return` on an already-returned loan can return `409` if business rules disallow returning twice.

**403 vs. 409:** `403` is a caller permission issue. `409` is a business state issue. Do not return `409` merely because a user lacks permission, or return `403` for a disallowed business state.

**404 vs. empty list:** a list page with no search results is still a successful response with an empty collection. A detail page for a nonexistent ID is typically `404`. Never return `404` for every empty list.

## 4. Validating Input Data

Request data comes from outside the system and must be treated as untrusted. Input checking usually has multiple layers:

- **Binding and type conversion:** verify data can convert into expected types such as UUID, date, or integer.
- **Structural validation:** verify required fields, length, format, numeric limits, and relationships between fields.
- **Business validation:** verify conditions depending on the Model or existing data, such as end date after start date.

Form validation provides early, friendly feedback. Important business rules must still be guarded in the Model/Service so other channels like APIs or background jobs cannot bypass them.

### Form DTO example with Bean Validation

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateBookForm(
        @NotBlank(message = "Title must not be blank")
        @Size(max = 200, message = "Title must be at most 200 characters")
        String title,

        @NotBlank(message = "ISBN must not be blank")
        String isbn
) {}
~~~

A Spring MVC Controller can receive the form as follows:

~~~java
@PostMapping("/books")
public String createBook(
        @Valid @ModelAttribute("form") CreateBookForm form,
        BindingResult bindingResult,
        Model model) {
    if (bindingResult.hasErrors()) {
        model.addAttribute("pageTitle", "Add Book");
        return "books/new";
    }

    bookService.createBook(form.title(), form.isbn());
    return "redirect:/books";
}
~~~

`BindingResult` must immediately follow the validated parameter so Spring places binding/validation errors into it. When errors exist, the Controller returns the form View with field errors; it does not call the Service to create the book. When using `@RequestBody @Valid` in an API without declaring `BindingResult` to handle errors inline, Spring typically throws `MethodArgumentNotValidException`, which can be handled centrally.

Do not rely solely on `@NotBlank` to protect business rules. `Book` or an `Isbn` Value Object must still enforce critical domain conditions, since objects can be constructed from multiple sources.

## 5. Handling Unsupported Actions

The phrase "unsupported action" can refer to several distinct scenarios. Identify which layer rejects the action:

### HTTP method unsupported by endpoint

Suppose the application only defines `GET /books/{id}` and `PUT /books/{id}`. If a client sends `DELETE /books/{id}`, the server should return `405 Method Not Allowed` and advertise supported methods via the `Allow` header, e.g., `Allow: GET, PUT`.

In Spring MVC, unsupported methods are normally detected via `HttpRequestMethodNotSupportedException` and mapped to `405`. When customizing responses, preserve the status code and `Allow` header so clients know which methods are valid.

### Business action incompatible with current state

An endpoint may exist while the action is invalid for the target object. Examples:

- Cannot borrow a book currently loaned to someone else.
- Cannot return a loan that is already closed.
- Cannot cancel an order that has already been delivered.
- Cannot publish an article locked for moderation.

These are business errors. The Service or Model detects them and throws a meaningful domain exception, which the exception-handling layer maps to `409 Conflict` or `422 Unprocessable Content` per semantics and API contract.

### Action denied due to access permissions

If a user is not permitted to delete books, the server must reject the operation even if the UI hides the delete button. This is an authorization issue, typically returning `403 Forbidden` or `404` if security policy intentionally avoids disclosing resource existence.

### Route or resource does not exist

If the URL has no matching route or the ID does not represent an existing resource, the response is typically `404 Not Found`. Do not create dummy actions or return `200 OK` with an error payload to hide routing failures.

## 6. Organizing Exception Handling in MVC

The Controller should preserve its orchestration role. If each action catches multiple exception types itself, code duplicates and responses drift into inconsistency. MVC frameworks usually offer two mechanisms:

- **Local handling:** an action or Controller declares handling for a specific error relevant only to that feature.
- **Centralized handling:** a component such as `@ControllerAdvice` or `@RestControllerAdvice` maps common errors into shared responses.

### API error handling example with Spring

Spring Framework 6 supports `ProblemDetail` to produce responses formatted per Problem Details for HTTP APIs (RFC 9457). A `@RestControllerAdvice` can convert business and validation exceptions into structured responses:

~~~java
import java.util.Map;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            BookNotFoundException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Book not found.");
        problem.setTitle("Resource not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(InvalidBookStateException.class)
    public ResponseEntity<ProblemDetail> handleInvalidState(
            InvalidBookStateException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Cannot perform operation in current state.");
        problem.setTitle("Business state conflict");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException exception) {
        var errors = exception.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                        "field", error.getField(),
                        "message", Objects.requireNonNullElse(
                                error.getDefaultMessage(), "Invalid value")))
                .toList();

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "One or more fields need attention.");
        problem.setTitle("Invalid data");
        problem.setProperty("errors", errors);
        return ResponseEntity.badRequest().body(problem);
    }
}
~~~

This example assumes the business exceptions are already defined. In a real app, add imports for the domain types and consider adding handlers for binding errors, `404`, `405`, `415`, or other specific errors. Spring MVC already provides defaults for many HTTP errors; customize only when a unified response format is needed, while preserving critical protocol statuses and headers.

A validation response might look like:

~~~json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Invalid data",
  "status": 400,
  "detail": "One or more fields need attention.",
  "instance": "/api/books",
  "errors": [
    { "field": "title", "message": "Title must not be blank" },
    { "field": "isbn", "message": "Invalid ISBN" }
  ]
}
~~~

Clients can rely on `status` to classify the error and `errors` to attach messages to the right fields. Never echo sensitive user-submitted values in error responses or reflect raw malicious payloads verbatim.

### Returning error Views for HTML applications

In server-rendered HTML apps, validation errors typically return the form itself so the user can edit. Not-found or system errors can use dedicated error pages. A `@ControllerAdvice` can return `ModelAndView` and set the appropriate status:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.servlet.ModelAndView;

@ControllerAdvice
public class PageExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public ModelAndView handleBookNotFound(BookNotFoundException exception) {
        ModelAndView view = new ModelAndView("errors/404");
        view.setStatus(HttpStatus.NOT_FOUND);
        view.addObject("message", "The requested book does not exist.");
        return view;
    }

    @ExceptionHandler(InvalidBookStateException.class)
    public ModelAndView handleInvalidBookState(InvalidBookStateException exception) {
        ModelAndView view = new ModelAndView("errors/409");
        view.setStatus(HttpStatus.CONFLICT);
        view.addObject("message",
                "Cannot perform operation in current state.");
        return view;
    }
}
~~~

In apps serving both HTML and JSON, avoid a global handler that always returns HTML to APIs or always returns JSON to browsers. Scope advices by package/controller, use content negotiation, or configure handlers per endpoint type.

## 7. Keeping Error Contracts Consistent

A good error contract tells the client:

- HTTP status code and a stable business error code when distinguishing scenarios.
- A short title or message suitable for display to users.
- Which fields are invalid and why, at a safe level of detail.
- A request or correlation ID to assist log lookup when needed.
- Recovery guidance or next action when determinable.

User-facing messages should not be exception class names or SQL queries. For example, `DuplicateIsbnException` is a helpful name in source code; the displayed message could be "This ISBN is already used by another book."

For APIs, keep the JSON schema stable and use `application/problem+json` for Problem Details. Never return `200 OK` for a failed request just so the client can inspect a `success: false` field; that breaks HTTP semantics and disrupts proxies, caches, monitoring, and standard clients.

For HTML forms, preserve safe user-entered values so users do not have to retype everything. Never echo back passwords, tokens, payment info, or sensitive fields. After a successful POST, the Post/Redirect/Get (PRG) pattern prevents re-sending the operation when refreshing the page.

## 8. Security in Error Handling

Error details can help attackers map system internals if exposed too verbosely. Apply these principles:

**Never return stack traces to clients.** Stack traces, package names, file paths, SQL statements, and configuration info belong strictly in controlled internal logs.

**Do not trust input data when logging.** Limit length, sanitize control characters, and avoid logging passwords, access tokens, session IDs, or unnecessary personal data.

**Never use exceptions as a substitute for access control.** An endpoint must verify resource permissions on the server on every call. Hiding a button in the View is not authorization.

**Keep messages clear without leaking data.** For sensitive resources, policy may return `404` instead of confirming that the resource exists while the user lacks view permission. Apply this decision consistently so it does not create a resource enumeration channel.

**Handle CSRF and authentication errors in the right layer.** In Spring Security, errors blocked at the filter chain must be handled via an appropriate `AuthenticationEntryPoint` or `AccessDeniedHandler`; never assume every request reaches `ControllerAdvice`.

**Do not swallow unexpected errors.** Catching broad `Exception` and returning an empty list or success page hides incidents. Log with a correlation ID, return a safe `500`, and allow monitoring systems to detect failures.

## 9. Testing Error Handling

Tests should cover HTTP status codes, response payloads, headers, and verifying no business side effects run when a request is invalid.

| Situation | Outcome to verify |
|---|---|
| Missing required field | Returns validation error; Service is not invoked |
| Malformed UUID or date | Binding fails and returns proper response, typically `400` |
| Malformed JSON | Returns `400`, no parser stack trace exposed |
| Unsupported `Content-Type` | Returns `415` |
| Unsupported HTTP method | Returns `405` with `Allow` header |
| Unauthenticated | Returns `401` per authentication scheme |
| Insufficient permissions | Returns `403` or `404` per security policy |
| Nonexistent ID | Returns `404` |
| Action conflicts with state | Returns `409` or `422` per contract |
| Unexpected error | Returns safe `500`; internal log contains correlation info |

**Unit tests for Model/Service** verify business rules and thrown exceptions. **Controller tests** verify status codes, Views or bodies, headers, and Service calls. **Integration tests** verify routing, security filters, binding, exception handlers, and the database in a realistic end-to-end flow.

For errors from database constraints, write integration tests covering concurrent conflicts or unique constraints. Simply testing a single `existsBy...` call does not prove the system prevents two concurrent requests from writing duplicate values.

## 10. Common Pitfalls

- **Returning `200 OK` for every situation:** clients cannot distinguish success from failure at the protocol level.
- **Using `400` for every error:** permission, resource, method, and business-conflict errors carry distinct semantics.
- **Confusing `405` with a rejected business action:** one concerns the HTTP method, the other concerns domain state.
- **Having Controllers catch and format every exception:** duplicates logic and produces inconsistent responses.
- **Validating only in the UI:** APIs or background tasks can submit data bypassing the UI.
- **Returning raw exceptions or stack traces:** exposes internal structure and sometimes sensitive data.
- **Swallowing errors and returning an empty collection:** misleads users about data state and hides failures.
- **Only hiding action buttons:** direct requests still reach the server if the endpoint skips permission checks.
- **Not testing headers and status codes:** e.g., a `405` response missing `Allow`, or validation errors returning a success status.

## 11. Conclusion

The Controller is the coordination point for requests and responses, while errors may be detected across many application layers. Distinguish syntax and validation errors, authentication/authorization errors, routing or HTTP method errors, resource-not-found errors, business conflicts, and system failures. Each category requires an appropriate HTTP code, message, and handling mechanism.

When designing an MVC error flow, identify which component has enough context to detect the problem, where errors are converted into responses, what information may be disclosed, and how clients can recover. A consistent error contract makes UIs easier to use, APIs easier to integrate, and systems easier to operate.
