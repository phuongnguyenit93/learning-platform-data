# Classifying Input Errors, Business Errors, and Infrastructure Errors

## 1. Why Classify Errors in MVC?

In a Model–View–Controller application, a request can fail for many reasons. A user may submit malformed data; an action may violate a domain rule; or the database, network, or an external service may encounter a failure. Although all of these lead to an unsuccessful response, they do not have the same meaning and should not be handled in the same way.

Classifying errors helps the application decide:

- Who can fix the issue: the user, a business process, or the operations team.
- Which component is responsible for detecting and translating the error.
- Whether to ask the user to correct the data, retry, or contact support.
- Which response is appropriate for an HTML interface or an API.
- What information may be displayed and what should only be recorded in internal logs.

In MVC, the Controller coordinates the request and response, but it is not the only place that detects errors. Binding and validation detect input errors; the Model or Service detects business errors; Repositories and infrastructure adapters detect technical errors. A good design keeps an error close to where there is enough context to identify it, then propagates it across the appropriate boundary so the Controller or exception handler can produce a consistent response.

## 2. Three Main Error Categories

### Input Errors

Input errors occur when request data does not satisfy the contract required by the endpoint. For example:

- A required field is left blank.
- A date string cannot be converted into a `LocalDate`.
- A UUID is malformed.
- A quantity is negative or exceeds a published limit.
- JSON is malformed or missing a required property.
- A choice does not belong to the set of values allowed by the API.

These errors can usually be fixed by the user re-entering the data. They are detected during binding, validation, or the request conversion layer. For HTML forms, the response typically preserves safe values and displays errors next to the corresponding fields. For APIs, the response should state which field is invalid and why at a level the client can act on.

### Business Errors

Business errors occur when data may be syntactically and type-wise valid, but the action is invalid according to domain rules or the current domain state. For example:

- An ISBN is already used by another book.
- A book that is currently checked out cannot be borrowed.
- A shipped order cannot be cancelled.
- A closed case cannot be transitioned back to the in-progress state.
- A user exceeds the registration quota under policy.

A business error is not necessarily caused by incorrect user input. The user may have submitted valid data, but the system state changed before the operation was executed. The response should explain which business condition was not met and suggest the next action if available.

### Infrastructure Errors

Infrastructure errors occur when a technical component cannot perform the requested work. For example:

- The database cannot be reached or the connection pool is exhausted.
- A transaction encounters a deadlock or timeout.
- An external payment service does not respond.
- DNS, network, or TLS encounters an error.
- A file cannot be written due to insufficient disk space or missing system permissions.
- A message broker or temporary storage system is unavailable.

Users usually cannot fix these errors by changing form fields. The application needs to record the incident with correlation information, return a safe response, and allow retrying when the failure is genuinely transient.

## 3. Comparing the Three Error Categories

| Criterion | Input Error | Business Error | Infrastructure Error |
|---|---|---|---|
| Nature | Request does not meet the data contract | Action is invalid under domain rules or state | Technical component cannot complete the work |
| Where typically detected | Binding, parser, validation | Entity, Value Object, Domain Service, Application Service | Repository, database driver, HTTP client, filesystem, message adapter |
| Who can resolve it? | The request sender | The user or business process after conditions change | Operations team or recovery mechanism; sometimes client retry |
| Example | Malformed date | Book is already borrowed | Database timeout |
| Typical response | Field-level or request error | Message explaining the unmet business condition | Temporary system notice or generic error |
| Logging | Usually no need to log a stack trace at error level for every invalid input | Log error code and appropriate business context | Log exception, dependency, trace/correlation ID, and technical cause |

Do not classify solely based on which layer throws the exception. For example, `IllegalArgumentException` might be a programming bug if an internal Service calls an API incorrectly, or it might appear when a library parses user input. Classify by the meaning of the error in the application contract, not just by the Java class name.

## 4. Tracing Errors Across MVC Layers

A create-book request may cross the following boundaries:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Controller / Binding]
    B -->|Wrong type or missing field| I1[Input error]
    B -->|Structurally valid data| C[Application Service]
    C --> D[Domain Model]
    D -->|Invariant or state violation| I2[Business error]
    C --> E[Repository port]
    E --> F[Infrastructure adapter]
    F -->|Database, network, filesystem failure| I3[Infrastructure error]
    F --> G[Success]
    G --> H[Controller selects View or response]
    I1 --> H
    I2 --> H
    I3 --> H
~~~

This diagram shows a conceptual flow. In a specific application, a Repository may be called from a Service, the Domain Model may raise errors before or after data access, and the framework may catch certain errors before the Controller is invoked.

The key point is not to collapse every error into a single `catch (Exception)` in the Controller. Each layer should represent errors in the semantics that layer understands:

- Controller/binding knows whether the request can be converted.
- Domain knows whether the action preserves invariants.
- Application Service knows whether the use case can proceed in the current state.
- Infrastructure adapter knows why the technical operation failed.

## 5. Designing Input Errors

Input errors are typically detected in two steps: binding and validation.

**Binding** converts raw data into application data types. If `publishedDate=tomorrow` cannot be converted to `LocalDate`, that is a conversion error. The Controller should not invoke business logic with an input object that has not been bound successfully.

**Validation** checks constraints on a Form DTO or Request DTO. For example, `@NotBlank`, `@Size`, `@Email`, `@Min`, and `@Max` verify whether data meets the input contract.

### Form DTO Example

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateBookRequest(
        @NotBlank(message = "Title must not be blank")
        @Size(max = 200, message = "Title must be at most 200 characters")
        String title,

        @NotBlank(message = "ISBN must not be blank")
        String isbn,

        @Min(value = 1, message = "Minimum number of copies is 1")
        @Max(value = 1000, message = "Maximum number of copies is 1000")
        int copies
) {}
~~~

With Spring MVC, a handler can use `@Valid` and `BindingResult` to return the form:

~~~java
@PostMapping("/books")
public String create(
        @Valid @ModelAttribute("form") CreateBookRequest form,
        BindingResult errors) {
    if (errors.hasErrors()) {
        return "books/form";
    }

    bookService.create(form);
    return "redirect:/books";
}
~~~

`BindingResult` must immediately follow the bound and validated object. When errors exist, the Controller returns the current template to preserve values and messages. When using `@RequestBody @Valid` for a JSON API, Spring can throw `MethodArgumentNotValidException` if validation fails; request parsing or conversion errors can throw other exceptions.

### Validation Does Not Replace Invariants

Do not place all critical rules in the Form DTO. A form can check that `copies` is greater than 0, but that rule still needs to be protected in the Model if every source of book creation must obey it. APIs, batch imports, and background jobs may not go through the same Form DTO.

Input validation answers the question "does the request have the published shape and constraints?". Domain invariants answer the question "does the object state remain valid after this action?". The two questions are related, but they belong at two different boundaries.

## 6. Designing Business Errors

Business errors should have names that express the unmet domain condition. Avoid using a generic exception such as `RuntimeException("Invalid")` for every situation.

Example:

~~~java
public class DuplicateIsbnException extends RuntimeException {
    public DuplicateIsbnException(String isbn) {
        super("ISBN already exists: " + isbn);
    }
}

public class BookNotAvailableException extends RuntimeException {
    public BookNotAvailableException(BookId id) {
        super("Book is not available: " + id);
    }
}

public class LoanLimitExceededException extends RuntimeException {
    public LoanLimitExceededException(MemberId memberId) {
        super("Member has reached the borrowing limit: " + memberId);
    }
}
~~~

The exception message can be useful for internal logs, but it should not automatically be returned verbatim to the client. The presentation layer should map the error type to a safe, localizable message that does not expose sensitive identifiers.

### Where Do Rules Live?

- Invariants of a Value Object, such as a well-formed ISBN, should be protected when creating the Value Object.
- State rules of an Entity, such as not being able to borrow an already borrowed book, should be protected inside the behavior of the appropriate Entity or Aggregate.
- Rules that coordinate multiple Entities or depend on data, such as unique ISBNs, may require an Application Service, Repository, and database constraint.
- Use-case orchestration rules, such as a user being allowed to create only one active registration, may belong in the Application Service or Domain Service depending on the model.

Not every condition should be checked in the Controller. If checked only in the Controller, flows that call the Service directly can bypass the rule.

### Example of a Service Throwing a Business Error

~~~java
@Service
public class BookService {
    private final BookRepository books;

    public BookService(BookRepository books) {
        this.books = books;
    }

    @Transactional
    public Book create(CreateBookCommand command) {
        Isbn isbn = new Isbn(command.isbn());

        if (books.existsByIsbn(isbn)) {
            throw new DuplicateIsbnException(isbn.value());
        }

        Book book = Book.create(
                BookId.newId(),
                isbn,
                command.title(),
                command.copies());
        return books.save(book);
    }
}
~~~

This example assumes the domain types and Repository are already defined. Checking `existsByIsbn` gives an early error message, but two concurrent requests could still both observe that the ISBN does not exist yet. The database needs a unique constraint to guarantee uniqueness; constraint errors must be translated into the corresponding business error at the adapter or appropriate application layer.

## 7. Designing Infrastructure Errors

Infrastructure errors typically appear at boundaries communicating with external systems. An adapter should translate library- or driver-specific exceptions into errors the application understands while preserving the root cause for diagnostics.

For example, the persistence layer might encounter `SQLException`, driver timeout errors, or ORM exceptions. A Service should not depend on every exception class of a database vendor if the business layer only needs to know that the storage operation could not complete.

### Exception Translation

Spring provides an exception translation system for several persistence technologies. With Spring JDBC and Spring Data, data access errors are typically translated into the `DataAccessException` hierarchy, making application code less coupled to driver-specific exceptions.

A custom adapter can translate specific errors:

~~~java
public class BookStoreUnavailableException extends RuntimeException {
    public BookStoreUnavailableException(Throwable cause) {
        super("Unable to access the book store", cause);
    }
}

public class JdbcBookRepository implements BookRepository {
    private final JdbcClient jdbc;

    public JdbcBookRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public Book save(Book book) {
        try {
            // Execute the save statement and map the result.
            return persist(book);
        } catch (DataAccessResourceFailureException exception) {
            throw new BookStoreUnavailableException(exception);
        }
    }
}
~~~

This is an illustrative example; `persist` represents the actual query implementation. Only translate errors that the adapter can interpret accurately. Do not catch all `RuntimeException` instances and turn them into "database unavailable", because doing so also masks programming bugs such as `NullPointerException` as infrastructure errors.

### Distinguishing Transient from Persistent Errors

An infrastructure error may be temporary or require intervention:

- A network timeout may be transient.
- A database undergoing failover may recover after a short interval.
- A misconfigured password usually will not recover without fixing the configuration.
- Missing file permissions usually require adjusting permissions or configuration.
- Database constraint violations may reflect a business error or data synchronization bug rather than a transient infrastructure error.

Only retry when the cause is likely recoverable, the operation is safe to repeat, and there are attempt/time limits. Never retry indefinitely or retry payment creation operations without an idempotency key.

## 8. Translating Errors into Responses at the Web Boundary

The Controller or centralized exception handling mechanism translates internal errors into responses for the client. Do not let each Service construct HTML or JSON itself, because Services should not depend on the HTTP protocol.

A common convention for web applications:

| Error Category | HTML Response | Common API Response |
|---|---|---|
| Invalid input | Return the form with field-level errors | `400 Bad Request` or `422 Unprocessable Content` per contract |
| Business state conflict | Notice page or form with business error | `409 Conflict` or semantically appropriate code |
| Resource not found | 404 page | `404 Not Found` |
| Unauthenticated / unauthorized | Login or access-denied page per policy | `401 Unauthorized` / `403 Forbidden` |
| Transient infrastructure failure | Retryable error page | `503 Service Unavailable` when appropriate |
| Unexpected error | Generic error page | `500 Internal Server Error` |

This is a common convention, not a rigid mapping for every system. Choose status codes according to HTTP semantics and the endpoint contract. For instance, not every infrastructure error is `503`; an unidentified internal error is usually `500`. Not every business error is `409`; some cases may be `422` or a documented domain response.

### Centralized Handling Example in Spring

~~~java
@RestControllerAdvice
public class ApiErrorHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> handleInvalidInput(
            MethodArgumentNotValidException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "One or more data fields are invalid.");
        problem.setTitle("Invalid input data");
        problem.setProperty(
                "errors",
                exception.getBindingResult().getFieldErrors().stream()
                        .map(error -> Map.of(
                                "field", error.getField(),
                                "message", safeMessage(error)))
                        .toList());
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(DuplicateIsbnException.class)
    public ResponseEntity<ProblemDetail> handleDuplicateIsbn(
            DuplicateIsbnException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "ISBN is already in use by another book.");
        problem.setTitle("Unable to create book");
        problem.setProperty("code", "BOOK_ISBN_DUPLICATE");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

    @ExceptionHandler(BookStoreUnavailableException.class)
    public ResponseEntity<ProblemDetail> handleStoreUnavailable(
            BookStoreUnavailableException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Storage service is temporarily unavailable. Please try again later.");
        problem.setTitle("Service temporarily interrupted");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(problem);
    }
}
~~~

This example uses Spring Framework 6's `ProblemDetail` and assumes the necessary helpers and imports exist. `safeMessage` must return a controlled message rather than copying exception text verbatim from a library or database. In a real application, there should be a final fallback handler for unexpected errors that logs internally and returns a safe `500` response.

For HTML-rendering applications, use `@ControllerAdvice` with `ModelAndView` or configured error pages. HTML and API handlers can be separated by package, controller, or content negotiation to avoid returning JSON to a browser page or HTML to an API client.

## 9. Exception or Error Result?

Not every error needs to be represented as an exception. Choose based on the nature of the situation and layer conventions:

**Exceptions** fit when an operation cannot continue along the normal flow, or when the framework already provides propagation and exception-handling mechanisms. Examples include an unreachable database, a missing required resource, or an action violating domain state.

**Result types** fit when failure is an expected outcome and the caller normally needs to branch. For instance, an eligibility check can return `Available` or `Unavailable` without necessarily throwing an exception. You can use a sealed interface or similar result type.

~~~java
public sealed interface BorrowDecision
        permits BorrowDecision.Allowed, BorrowDecision.Rejected {

    record Allowed(Loan loan) implements BorrowDecision {}

    record Rejected(String reasonCode) implements BorrowDecision {}
}
~~~

For example, a use case that pre-checks borrowing eligibility can return `Rejected("BOOK_ALREADY_LOANED")`. If the caller proceeds to issue a borrow command and state changed after the check, the Service must still re-verify the condition at write time to avoid race conditions.

Do not use Result to disguise a severe technical failure as a normal business state. Likewise, do not use exceptions for ordinary control-flow branches if doing so makes code harder to read and creates noisy logs.

## 10. Retries, Transactions, and Consistency

Error classification helps decide whether to retry:

- **Input errors:** do not retry the same request with the same data; ask for corrected data.
- **Business errors:** usually do not retry immediately because domain conditions have not changed; the user or process must take a different action.
- **Transient infrastructure errors:** may be retried within limits if the operation is safe and has a timeout.
- **Non-transient infrastructure errors:** require fixing configuration, permissions, or system state before retrying.

Transactions need clear boundaries. If a write operation fails, the transaction manager can roll back according to its configuration. In Spring, by default `RuntimeException` and `Error` usually trigger rollback, whereas checked exceptions do not roll back automatically unless `rollbackFor` or a corresponding rule is configured.

~~~java
@Transactional(rollbackFor = ExternalPartnerException.class)
public void registerAndNotify(RegistrationCommand command)
        throws ExternalPartnerException {
    Registration registration = registrations.save(create(command));
    partnerGateway.notifyRegistration(registration);
}
~~~

This example illustrates rollback for a checked exception; it does not by itself solve the problem of calling an external system inside a database transaction. If the database commit fails after the external service already received the notification, or the external service succeeds while the database rolls back, the two systems can drift out of sync. For critical integrations, consider transactional outbox, sagas, or appropriate compensating mechanisms.

Retries must have backoff, a maximum attempt limit, and an overall timeout. For side-effecting operations such as creating an order or payment, an idempotency key or duplicate-prevention mechanism is required. Only retry errors identified as transient; never blindly retry validation or business errors.

## 11. Logging and Error Observability

Logs must help developers and operators find root causes without leaking user data.

| Error Type | Typically Appropriate Logging |
|---|---|
| Common input errors | May record metrics or aggregated audits; avoid logging stack traces at error level for every invalid request |
| Expected business errors | Log error code, use case, and correlation ID if needed; log level according to importance |
| Infrastructure errors | Log root exception, dependency, duration, trace/correlation ID, and retry information |
| Unexpected errors | Log server-side stack trace, classify severity, and emit monitoring signals |

Do not log passwords, access tokens, session IDs, payment data, or full form payloads. When you need to know which request caused an error, use a correlation ID or trace ID instead of dumping all input data into logs.

Metrics can count errors by category, endpoint, and dependency. Monitoring error rates, latency, timeouts, and retry counts helps detect infrastructure issues before users report failures.

## 12. Common Mistakes

- **Collapsing all errors into `400 Bad Request`:** business and infrastructure errors have different semantics from input errors.
- **Collapsing all errors into `500`:** clients cannot tell when to fix input data or handle conflicts.
- **Validating only in the Controller:** other flows calling the Service can bypass business invariants.
- **Letting Services return HTTP status codes:** couples the business layer to the web protocol.
- **Catching `Exception` and returning success or an empty list:** hides failures and produces invalid states.
- **Converting every exception into an infrastructure error:** programming bugs can be masked and become hard to detect.
- **Returning raw exception messages to clients:** can expose SQL, table names, paths, configuration, or sensitive data.
- **Retrying every error:** can duplicate data-creating operations, increase load, or prolong outages.
- **Losing the `cause` when wrapping exceptions:** loses information needed for diagnosis.
- **Failing to distinguish transient errors from configuration errors:** retrying does not fix a wrong password or missing permissions.

## 13. Testing Error Classification and Mapping

Tests should verify not only the error type but also its effects:

| Scenario | Outcome to Verify |
|---|---|
| Missing title | Validation returns a field error; Service is not called |
| Malformed date | Binding fails; no Entity is created |
| Duplicate ISBN | Business error with a stable code; no new record is saved |
| Book already borrowed | Domain behavior rejects the state transition |
| Database timeout | Infrastructure error preserves cause and is mapped safely |
| External service temporarily down | Retries per policy or returns temporary response; no duplicated side effects |
| Unexpected error | Generic response; details stay only in server logs |
| Client sends internal field | Field is not bound or is rejected per contract |

**Unit tests** check validation, invariants, and that Services produce the right error types. **Controller tests** verify the View, status, body, and headers. **Integration tests** check exception translation, transaction rollback, database constraints, and centralized handlers. Retry tests should verify invocation count, configured backoff/timeout, and idempotency of the operation.

## 14. Conclusion

Input errors indicate that a request does not satisfy the data contract; business errors indicate that an action is invalid under domain rules or state; infrastructure errors indicate that a technical component cannot complete its work. These three categories require different detection, messaging, logging, and recovery strategies.

When designing error handling in MVC, identify which boundary an error belongs to, preserve its semantics as it propagates across layers, map it into a response at the web layer, and expose only necessary information to the client. Proper classification helps users know how to recover, prevents dangerous retries in the system, and helps operations teams find technical root causes.
