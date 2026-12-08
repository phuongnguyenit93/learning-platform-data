# Designing Responses for Failed Operations

In a **Model–View–Controller (MVC)** application, failed operations are a normal part of the usage flow. Users may submit a form with missing fields, an ISBN that already exists, open a deleted book, lack edit permission, or save a stale version of data. The system must accurately identify the cause, preserve data the user needs, return an appropriate status, and guide the next step without exposing internal details.

This hands-on exercise belongs to the **Hands-on Exercise** chapter of the **MODEL_VIEW_CONTROLLER** module. Learners build error responses for a book management application using Spring MVC. The exercise walks through binding and validation errors, business errors, resource errors, authorization, update conflicts, and infrastructure errors. The focus is on separating responsibilities: the Controller receives requests and coordinates; the application/domain layer determines business outcomes; the View presents fixable errors; exception handlers map errors at the web boundary; and logging records technical traces safely.

## 1. Practice Scenario

A librarian is editing a book with code BK-204. The form includes title, ISBN, author, category, price, description, and version. Upon submission, one of the following scenarios may occur:

1. The title is left blank or the price is invalid.
2. The ISBN is already used by another book.
3. The author or category has been deactivated.
4. The book does not exist or belongs to another library.
5. The user lacks permission to edit the book.
6. Another librarian updated the book after the form was opened.
7. The database is temporarily unreachable.

You must not return the same generic "An error occurred" message for all scenarios. Each error type requires different handling:

- User-fixable errors must pinpoint the specific field or unmet condition.
- Resource errors must return 404 or a not-found page.
- Permission errors must return an access-denied response.
- Conflict errors must explain that the data changed and instruct the user to reload.
- Infrastructure errors must show a temporary service-unavailable notice while logging details for operations staff to investigate.

### 1.1. Expected Outcomes

After this exercise, learners will be able to:

- Classify errors by origin and whether the user can resolve them.
- Preserve form input when validation or business rules fail.
- Display field-level errors and global form errors.
- Map resource, permission, conflict, and infrastructure errors to appropriate responses.
- Separate user-facing messages from technical exception messages.
- Use Post/Redirect/Get after successful operations.
- Write logs with correlation IDs without storing sensitive data.
- Test Controller behavior as well as use cases and exception mapping.

## 2. Classifying Errors Before Designing Responses

Start by classifying errors. How an error is handled should not be decided solely from its exception name; consider which layer raised it, what the user can do, and the current system state.

| Error Group | Example | HTML Response | Typical HTTP/API Status |
|---|---|---|---|
| Binding | Unparseable UUID, malformed number | Keep form and report invalid field | 400 |
| Validation | Blank title, negative price | Show error next to field | 400 or 422 per contract |
| Business rule | Duplicate ISBN, book currently borrowed | Show actionable error in form | 409 or form error |
| Not found | Non-existent book ID | 404 page | 404 |
| Forbidden | No permission to edit book | Access denied page | 403 |
| Conflict/stale data | Form version is outdated | Conflict page, prompt reload | 409 |
| Rate limit | Too many requests sent | Retry-later message | 429 |
| Dependency/infrastructure | Database or external service down | Temporary error page | 503 if genuinely temporary |
| Unexpected | Unforeseen programming bug | Generic error page | 500 |

HTTP status codes are part of the contract. Do not return 200 for every error merely because an error page renders. For standard form validation, HTML applications may re-render the form page with 200; APIs typically return 400 or 422 per published conventions. Not found, forbidden, conflict, and unexpected errors require matching statuses.

### 2.1. Fixable vs. Unfixable Errors on the Current Form

Errors can be further grouped by user action:

- **Immediately fixable:** blank title, malformed ISBN, negative price.
- **Requires changing selection:** inactive author, duplicate ISBN.
- **Requires reloading or contacting an administrator:** stale data, insufficient permissions.
- **Cannot be self-resolved:** database outage, system error.

This classification helps the View provide useful guidance instead of merely displaying error codes.

## 3. Error Handling Flow in MVC

In MVC, errors can originate across multiple layers:

- Spring binding cannot convert HTTP data.
- Bean Validation detects invalid input.
- The application service detects a business rule violation.
- The repository does not find a resource or hits a constraint.
- The security layer denies permission.
- Infrastructure stops responding.

The Controller and exception handlers sit at the web boundary, where errors are converted into suitable HTML or JSON responses. Do not put business logic into the View to guess errors.

~~~mermaid
flowchart TD
    A["User submits form"] --> B["Controller binding"]
    B --> C{"Binding / validation valid?"}
    C -->|No| V["Attach errors to form"]
    V --> R["Re-render form and preserve input"]
    C -->|Yes| U["Call application use case"]
    U --> D{"Use case succeeded?"}
    D -->|Yes| P["Redirect after POST"]
    P --> S["GET result page"]
    D -->|Business error| E["Map business error"]
    D -->|Not found / permission| H["Exception handler / security handler"]
    D -->|Infrastructure error| I["Technical log + safe response"]
    E --> R
    H --> X["Error page / HTTP status"]
    I --> X
~~~

A useful principle: handle errors close to where sufficient context exists to decide. Binding errors belong to the web adapter; business rules belong to application/domain; technical errors are translated at infrastructure adapters; turning them into HTML or HTTP responses belongs to the web boundary.

## 4. Designing the Form and Error Data

Suppose the edit-book form has the following fields:

~~~java
public record UpdateBookForm(
    @NotBlank(message = "{book.title.required}")
    @Size(max = 160, message = "{book.title.tooLong}")
    String title,

    @NotBlank(message = "{book.isbn.required}")
    @Size(max = 20, message = "{book.isbn.tooLong}")
    String isbn,

    @NotNull(message = "{book.author.required}")
    UUID authorId,

    @NotNull(message = "{book.category.required}")
    UUID categoryId,

    @NotNull(message = "{book.price.required}")
    @DecimalMin(value = "0.00", message = "{book.price.negative}")
    BigDecimal price,

    @NotBlank(message = "{book.currency.required}")
    @Pattern(regexp = "[A-Z]{3}", message = "{book.currency.invalid}")
    String currencyCode,

    @Size(max = 4000, message = "{book.description.tooLong}")
    String description,

    @NotNull
    Long version
) {}
~~~

The request object includes only fields the user is permitted to modify. Never bind directly to a JPA entity, because clients could send extra fields like tenantId, ownerId, published, or other internal properties.

### 4.1. Field Errors and Global Errors

- **Field error** attaches to a specific field, such as a duplicate ISBN.
- **Global/object error** applies to the whole form, such as a book that cannot switch categories because an open transaction exists.
- **System error** must not be attached to a fake field; it needs an error page or a general notice.

Spring's BindingResult can store both field errors and object errors:

~~~java
errors.rejectValue(
    "isbn",
    "book.isbn.duplicate",
    "This ISBN is already in use."
);

errors.reject(
    "book.update.conflict",
    "Book details cannot be updated in the current state."
);
~~~

In a real application, use message codes and MessageSource to support localization. Default messages in these examples are for illustration.

### 4.2. Preserving User-Entered Data

When the form has errors, re-render the same View with the current form object and BindingResult. Reload reference data such as the author and category lists. Do not instantiate a fresh empty form after validation fails.

If you redirect after a validation error, you need a separate mechanism to persist form state and errors. In standard server-side MVC, returning the View directly is the simplest way to retain BindingResult.

## 5. Handling Binding and Bean Validation Errors in the Controller

An update Controller action can be written as follows:

~~~java
@PostMapping("/{id}")
public String update(
    @PathVariable UUID id,
    @Valid @ModelAttribute("form") UpdateBookForm form,
    BindingResult errors,
    Model model,
    RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        populateEditOptions(model);
        return "books/edit";
    }

    try {
        bookCommands.update(toCommand(id, form));
    } catch (DuplicateIsbnException ex) {
        errors.rejectValue(
            "isbn",
            "book.isbn.duplicate",
            "This ISBN is already in use."
        );
        populateEditOptions(model);
        return "books/edit";
    } catch (InactiveAuthorException ex) {
        errors.rejectValue(
            "authorId",
            "book.author.inactive",
            "This author is inactive. Please choose another author."
        );
        populateEditOptions(model);
        return "books/edit";
    }

    redirect.addFlashAttribute("message", "Book updated.");
    return "redirect:/books/" + id;
}
~~~

BindingResult must immediately follow the validated parameter. Placing another parameter between the form and BindingResult can prevent Spring MVC from binding errors as expected.

In this example, duplicate ISBN and inactive author are converted into field errors because the user can correct them on the form. Errors outside form scope, such as missing resources or insufficient permissions, should be handled by appropriate handlers.

### 5.1. Do Not Catch Every Exception in the Controller

Avoid writing:

~~~java
try {
    bookCommands.update(command);
} catch (Exception ex) {
    errors.reject("error.general", "An error occurred.");
    return "books/edit";
}
~~~

This turns every error into a form error, including database unavailability, programming bugs, or security errors. It also hides the root cause and can make the system return the wrong status code.

Catch only known business exceptions that have appropriate corrective actions on the form. All remaining errors must be handled at the proper boundary.

### 5.2. Reloading Reference Data When Re-rendering an Error Form

~~~java
private void populateEditOptions(Model model) {
    model.addAttribute("authors", bookQueries.listActiveAuthors());
    model.addAttribute("categories", bookQueries.listActiveCategories());
}
~~~

This method is illustrative. Form data population logic can be moved into a separate helper/facade if shared by multiple Controllers. Ensure you do not overwrite the form attribute or BindingResult that Spring already placed in the Model.

## 6. Handling Business Errors in the Application/Domain Layer

Business rules must be enforced whether the use case is invoked from MVC, REST, or a message consumer. For instance, ISBNs must be unique within the same library scope.

An application service can perform checks like:

~~~java
@Transactional
public void update(UpdateBookCommand command) {
    Book book = books.findByIdAndTenant(
        command.bookId(),
        currentUser.tenantId()
    ).orElseThrow(BookNotFoundException::new);

    authorization.requireCanEdit(book);

    if (books.existsOtherBookWithIsbn(
        command.isbn(),
        book.id(),
        book.tenantId()
    )) {
        throw new DuplicateIsbnException();
    }

    Author author = authors.findActive(command.authorId())
        .orElseThrow(InactiveAuthorException::new);

    book.updateDetails(command, author);
}
~~~

This is a condensed example. Duplicate checking in the application service must be backed by an appropriate unique constraint in the database so two concurrent requests cannot both slip past the check. If the constraint is violated, the persistence adapter must translate the technical error into a known business exception at the proper boundary.

### 6.1. Exceptions Should Express Meaning, Not HTTP

Exceptions such as BookNotFoundException, DuplicateIsbnException, InactiveAuthorException, or StaleBookUpdateException describe application outcomes. Do not let the domain/application layer throw ResponseStatusException, HttpStatus, or ModelAndView if the goal is to keep use cases web-independent.

The web adapter decides whether an application error becomes an HTML page, a redirect, 404, 409, or a JSON Problem Detail.

### 6.2. Database Constraints Remain Necessary

An existsByIsbn query does not guarantee uniqueness under concurrent requests:

1. Request A checks and finds the ISBN does not exist.
2. Request B also checks and finds the ISBN does not exist.
3. Both insert.
4. The database may accept both if no unique constraint exists.

Define a unique constraint matching the business scope (for example, tenant + ISBN), then map the specifically named constraint violation to DuplicateIsbnException. Do not parse arbitrary database exception text to guess errors; the adapter should identify specific constraints.

## 7. Handling Not Found, Forbidden, and Conflict via Exception Handlers

Errors that cannot be fixed by changing a single field are usually handled at the request level.

### 7.1. HTML Exception Handler

~~~java
@ControllerAdvice(assignableTypes = BookController.class)
public class BookPageExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public ModelAndView notFound() {
        ModelAndView result = new ModelAndView("error/404");
        result.setStatus(HttpStatus.NOT_FOUND);
        return result;
    }

    @ExceptionHandler(StaleBookUpdateException.class)
    public ModelAndView staleUpdate() {
        ModelAndView result = new ModelAndView("books/conflict");
        result.setStatus(HttpStatus.CONFLICT);
        result.addObject(
            "message",
            "This book was updated by someone else. Please reload before continuing."
        );
        return result;
    }
}
~~~

Handlers can be scoped to specific Controllers or packages to avoid affecting unrelated parts of the application. For forbidden errors intercepted by Spring Security before reaching a Controller, configure an AccessDeniedHandler or AccessDeniedException flow accordingly; ControllerAdvice does not always receive errors from the security filter chain.

### 7.2. Never Expose Technical Exception Messages on Error Pages

Never pass exception.getMessage() directly to the View if the exception might contain SQL, table names, file paths, tokens, or internal data. Use message codes or safe application-defined messages.

Examples of good messages:

- "This book could not be found."
- "You do not have permission to edit this book."
- "The data was updated by someone else. Please reload the page."
- "The service is temporarily unavailable. Please try again later."

Full technical details belong in controlled logs.

## 8. Returning Appropriate Errors for REST APIs

HTML forms and REST APIs present errors differently. Never return an HTML template to an API or arbitrarily serialize exceptions into JSON.

Spring supports ProblemDetail per RFC 9457 in compatible versions. Example:

~~~java
@RestControllerAdvice
public class BookApiExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public ResponseEntity<ProblemDetail> notFound(
        HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested book could not be found."
        );
        problem.setTitle("Book not found");
        problem.setType(URI.create("https://api.example.test/problems/book-not-found"));
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "BOOK_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
~~~

This example illustrates the structure; the domain exception does not need to be passed into the response if the handler does not use it. In production, the type URL should be an API-managed error documentation identifier, not necessarily pointing to a .test domain.

An error response might look like this:

~~~json
{
  "type": "https://api.example.test/problems/book-not-found",
  "title": "Book not found",
  "status": 404,
  "detail": "The requested book could not be found.",
  "instance": "/api/books/204",
  "code": "BOOK_NOT_FOUND"
}
~~~

Never return stack traces or SQL in detail. For validation errors, you can include an errors property listing field names, message codes, and safe messages. Keep the structure consistent so clients can handle errors by code instead of parsing prose.

## 9. Error and Status Code Mapping

A response contract can follow this convention:

| Scenario | HTML | API | Notes |
|---|---|---|---|
| Form validation | Re-render form, usually 200 | 400 or 422 | Preserve field errors |
| Resource not found | 404 page | 404 | Avoid leaking unauthorized resources if policy uses 404 |
| Insufficient permission | 403 page | 403 | Security handler may handle before MVC |
| Duplicate ISBN | Form error | 409 | Conflict with current state |
| Stale version | 409 conflict page | 409 | User must reload and compare |
| Malformed syntax request | Request or form error page | 400 | E.g., unparseable UUID/enum |
| Too many requests | Rate-limit page/notice | 429 | May send Retry-After |
| Dependency outage | Temporarily unavailable page | 503 | Use only for genuine temporary service outages |
| Unexpected error | 500 page | 500 | Reference code for support |

Status codes must be consistent across the API. Do not use 500 for invalid user input, and do not return 200 for an API solely because an error JSON payload was constructed.

## 10. Preserving Input, Showing Errors, and Accessibility Support

An error form page should tell the user:

- Which field is invalid.
- Why the value is invalid.
- How to fix it.
- Whether the form preserved their entered input.
- Whether the error applies to a single field or the entire operation.

HTML example:

~~~html
<div role="alert" aria-labelledby="error-summary-title">
  <h2 id="error-summary-title">There are 2 errors to fix</h2>
  <ul>
    <li><a href="#title">Title must not be blank</a></li>
    <li><a href="#isbn">This ISBN is already in use</a></li>
  </ul>
</div>

<label for="title">Title</label>
<input id="title" name="title" aria-invalid="true"
       aria-describedby="title-error" />
<p id="title-error">Please enter a book title.</p>
~~~

In a real template, input values must be bound back from the form object. Each error should be linked to its input via aria-describedby; use aria-invalid="true" on erroneous fields. The error summary should link to each field so keyboard users can navigate quickly.

On failed submission, you can move focus to the error summary heading or the first invalid field per design conventions. Never rely solely on turning borders red; provide text messages. On long forms, preserve scroll/context so users can easily locate fields needing correction.

## 11. Post/Redirect/Get and Post-Operation Notices

When a write operation succeeds, use Post/Redirect/Get (PRG):

1. Browser sends POST.
2. Controller calls the use case.
3. Use case succeeds.
4. Controller redirects to GET.
5. GET renders the result with a flash message.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as Controller
    participant UseCase as UpdateBook
    participant DB as Database

    User->>Browser: Submit edit book form
    Browser->>Controller: POST /books/BK-204
    Controller->>UseCase: update(command)
    UseCase->>DB: UPDATE
    DB-->>UseCase: Success
    UseCase-->>Controller: Result
    Controller-->>Browser: Redirect /books/BK-204
    Browser->>Controller: GET /books/BK-204
    Controller-->>Browser: Detail page + notice
~~~

PRG prevents refreshing the result page from resubmitting POST in normal usage. It does not replace idempotency: users may double-click submit or clients may retry on lost connections. For creation operations, use unique constraints or idempotency keys if repeated execution causes unwanted side effects.

Do not redirect after validation errors if you need to keep BindingResult and form data. If redirecting for business errors, design an explicit mechanism to carry errors/form state, such as bounded flash attributes containing no sensitive data.

## 12. Concurrent Update Errors

Suppose two librarians open the same edit form. The first saves successfully. The second submits stale data afterward. The system must detect the stale update instead of silently overwriting it.

JPA supports optimistic locking:

~~~java
@Entity
public class BookEntity {
    @Id
    private UUID id;

    @Version
    private Long version;
}
~~~

The form submits the version that was read:

~~~html
<input type="hidden" name="version" value="7" />
~~~

The application service compares the form version against the current version; @Version continues guarding against races occurring between loading the entity and committing the transaction. When the version is stale, throw StaleBookUpdateException and translate it to 409 or a conflict page.

Do not automatically retry a stale update by reapplying the same data onto the latest version. The user must review the changed content and decide whether to reapply their edits.

## 13. Logging and Correlation IDs

User-facing responses must be concise and safe. Internal logs need sufficient detail for investigation.

What to log:

- Correlation ID or trace ID.
- Use case/route name and HTTP method.
- Stable error code.
- Exception type.
- User ID or tenant ID according to logging and privacy policies.
- Timestamp and relevant dependency details.
- Stack trace for unexpected errors at the appropriate log level.

What NOT to log:

- Passwords, session cookies, access tokens, or CSRF tokens.
- Entire forms that may contain personal data.
- Tenant secrets or sensitive data.
- SQL containing sensitive bind values.
- Unfiltered database exception contents.

Example:

~~~java
log.warn(
    "Book update rejected: code={}, bookId={}, correlationId={}",
    "BOOK_ISBN_DUPLICATE",
    bookId,
    correlationId
);
~~~

For unexpected errors:

~~~java
log.error(
    "Unexpected failure in updateBook: correlationId={}",
    correlationId,
    exception
);
~~~

Never simultaneously log and return technical exception messages to users. A correlation ID can be included on the error page or in a response header to aid support lookup, provided it contains no secrets.

## 14. When Should Retries Be Allowed?

Not every error warrants a "Try again" button.

| Error | Should Retry? | Appropriate Action |
|---|---|---|
| Validation | No | Fix input |
| Duplicate ISBN | No | Choose another ISBN or open existing record |
| Not found | No | Return to list or search again |
| Forbidden | No | Contact administrator if access is needed |
| Stale update | No automatic retry | Reload, compare, and edit again |
| Read timeout | Yes | Bounded retry with backoff |
| Write timeout | Only with idempotency/result check | Check state before resending |
| 429 | Yes, after indicated delay | Respect Retry-After |
| 503 | Conditionally | Retry only safe/idempotent requests or with an idempotency key; use backoff and jitter |

Write timeouts have uncertain outcomes: the server may have committed while the response was lost. Immediately resending can create duplicate records or repeated side effects. Require idempotency keys, unique business keys, or a result lookup mechanism before retrying.

## 15. Hands-on Exercise

Implement error responses for the edit-book feature at /books/{id}.

### Part A — Construct the Error Scenarios

Prepare test data and trigger these situations:

1. Blank title.
2. Malformed ISBN.
3. ISBN colliding with another book.
4. Selected author is inactive.
5. Non-existent book ID.
6. User lacks edit permission.
7. Outdated version in form.
8. Database unavailable.

### Part B — Design the Responses

For each scenario, determine:

- Which layer raises the error?
- Can the user fix it themselves?
- Should the form be preserved?
- Field error or global error?
- Which HTTP status or page is returned?
- Should it be logged?
- Is retrying allowed?

Record your answers in a table:

| Scenario | Originating Layer | Keep Form? | Response | Status | Retry? |
|---|---|---|---|---:|---|
| Blank title | Binding/validation | Yes | Field error | 200 HTML / 422 API | No |
| Duplicate ISBN | Application/domain | Yes | Error on ISBN | 200 HTML / 409 API | No |
| Book not found | Application/query | No | 404 page/response | 404 | No |
| Insufficient permission | Security/application | No | 403 page/response | 403 | No |
| Stale version | Application/persistence | No or conflict form | Prompt reload | 409 | No automatic retry |
| Database outage | Infrastructure | Do not auto-resubmit form | Temporary error page | 503 | Conditionally |

### Part C — Implementation

- Create a request DTO with Bean Validation.
- Write a Controller action preserving the form and author/category lists on error.
- Convert fixable business errors into field/global errors.
- Write ControllerAdvice for not found and stale updates.
- Write RestControllerAdvice if a JSON API exists.
- Configure Security handlers for forbidden.
- Use PRG after successful updates.
- Add correlation IDs to logs and error responses where appropriate.
- Never return exception messages or stack traces to Views/APIs.

### Part D — Testing

- Test that the form preserves input on validation errors.
- Test that duplicate ISBN errors attach to the right field.
- Test that missing resources return 404.
- Test that denied permissions return 403.
- Test that stale updates return 409.
- Test that unexpected errors do not leak internal details.
- Test that success redirects via PRG.
- Test that the API returns Problem Detail with stable codes.
- Test against automatically retrying non-idempotent writes.

## 16. Acceptance Criteria

The exercise is considered complete when:

- [ ] Binding and validation errors appear on the right fields.
- [ ] Valid user-entered data is preserved when the form has errors.
- [ ] Author/category lists are still loaded when re-rendering the form.
- [ ] Duplicate ISBN errors are translated into understandable business errors.
- [ ] Not found, forbidden, conflict, and unexpected errors are clearly distinguished.
- [ ] HTTP statuses match each error category.
- [ ] HTML and APIs have distinct error representations.
- [ ] Technical exception messages are never leaked.
- [ ] Concurrent update errors instruct the user to reload.
- [ ] Logs include correlation IDs without secrets or full form dumps.
- [ ] Successful POST uses PRG.
- [ ] Tests cover key error cases and the success flow.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Returning one generic message for all errors | Users do not know how to fix the issue | Classify errors and give specific guidance |
| Catching Exception and returning to the form | Hides infrastructure errors and bugs | Handle only known business errors |
| Redirecting after validation error | Loses BindingResult and form data | Re-render the same View |
| Forgetting to reload select options | Error form cannot be used further | Reload reference data |
| Exposing exception messages in UI | Leaks SQL, schema, or internal details | Safe message codes |
| Returning 200 for all API errors | Clients cannot classify responses | Use proper HTTP statuses |
| Returning 500 for input errors | Misrepresents error nature | 400/422 or form error |
| Using GET to modify data | Unintended requests cause side effects | Use state-changing methods and CSRF |
| Auto-retrying stale updates | Overwrites another user's changes | Prompt reload and comparison |
| Logging entire form payloads | Stores sensitive data unnecessarily | Log error codes and correlation IDs |
| Testing only error pages | Misses binding, permission, and use case errors | Test by layer and end-to-end |

## 18. Conclusion

Designing responses for failed operations is part of the MVC contract. The Controller receives and coordinates; application/domain determines business outcomes; exception handlers and security handlers map errors at the web boundary; and the View or API presents appropriate information. Fixable errors must preserve data and clarify how to resolve them, while permission, resource, conflict, and infrastructure errors require distinct statuses and handling paths.

When errors are clearly classified, broad exception catching in Controllers is avoided, internal details are never leaked, and both success and failure paths are tested, the application becomes much easier to use and operate.
