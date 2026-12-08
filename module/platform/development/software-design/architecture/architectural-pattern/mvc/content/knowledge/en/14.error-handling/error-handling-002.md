# Representing Failure Outcomes with Return Types or Exceptions

In an MVC application, an operation can succeed or fail for many reasons: invalid form data, a missing resource, insufficient user permissions, a current state that disallows the operation, or a storage system failure. How failures are represented directly affects how the Controller responds, how the Service orchestrates business logic, how transactions finish, and how users understand what happened.

Two common approaches are returning a data type that represents both success and failure (Result/Either) or throwing an exception. Neither approach fits every situation on its own. Choose based on the meaning of the failure, the caller's ability to handle it, and the boundary between business outcomes and technical errors.

## 1. Failure Is Part of the Processing Contract

A method is often written as if it always returns data:

~~~java
OrderReceipt submitOrder(SubmitOrderCommand command);
~~~

In practice, however, the operation might fail to produce a receipt. The order might not exist, might already be cancelled, might lack inventory, or the user might not be allowed to submit it. If the contract only describes the success type, the caller must learn the rest by reading documentation, catching exceptions, or checking special sentinel values.

A clear contract should answer:

- Which conditions can cause the operation to fail?
- Can the caller anticipate and handle each failure type?
- Is the failure a normal business outcome?
- Does the transaction need to be aborted or changes rolled back?
- Which HTTP code or message should the failure map to?
- Which details may be displayed to the user?

For example, "insufficient stock" is a predictable business outcome when submitting an order. "Unable to connect to the database" is an infrastructure error that prevents the application from completing the operation. Both cause the operation to fail, yet their handling and messaging are not the same.

## 2. Two Primary Representations

### 2.1. A Return Type Representing Success or Failure

A result type (Result, Either, or Outcome) holds one of two branches:

- The success branch holds the returned value.
- The failure branch holds an error code or structured error information.

Contract example:

~~~text
Result<OrderReceipt, OrderError>
    = Success(OrderReceipt)
    | Failure(OrderError)
~~~

The caller must handle both branches before proceeding. Failure is expressed right in the return type, so reading the method signature reveals the reasons why the operation may be rejected.

### 2.2. Exceptions

An exception represents a situation where normal execution flow cannot continue in the current manner. The method throws an exception; the nearest call frame with a matching catch block handles it, or the exception propagates up to the framework boundary.

Example:

~~~java
Order order = repository.findById(orderId)
    .orElseThrow(() -> new OrderNotFoundException(orderId));
~~~

If the order does not exist, the method does not return an empty Order. It throws an exception to signal that the current flow cannot proceed as requested.

### 2.3. Comparison

| Criterion | Result Type | Exception |
|---|---|---|
| Where failure is represented | In the return value | In control flow |
| Visibility from signature | Explicit if the error type is declared | Runtime exceptions usually do not appear in the signature |
| How it is handled | Caller inspects or folds/maps branches | Caught where handleable or propagated to a boundary |
| Well suited for | Expected business rejections, validation, multi-branch outcomes | Abnormal errors, infrastructure failures, invariant violations, or uncontinuable flows |
| Risks | Forgetting to check failure branch, deeply nested Results | Catching too broadly, using exceptions for routine control flow |
| MVC integration | Controller maps Result to a response | Exception handler maps exceptions to responses |

Result makes failure an explicit part of the contract. Exceptions separate the success path from the error path and enable centralized framework handling. Both require clear conventions.

## 3. Classify Failures Before Choosing a Representation

Do not decide between Result and Exception based solely on an error name. Look at whether the failure is an expected outcome of the operation and who can handle it.

### 3.1. Input Errors (Input Validation)

Examples:

- A required field is left blank.
- An email is malformed.
- A quantity is less than or equal to 0.
- An end date precedes a start date.

These errors are usually predictable before running business logic. For MVC forms, frameworks typically provide validation and `BindingResult` to return the form with per-field messages. For APIs, a structured validation error containing codes and a list of invalid fields can be returned.

### 3.2. Business Rule Rejections

Examples:

- An order cannot be submitted because it is in a cancelled state.
- Insufficient inventory to reserve the requested quantity.
- A user cannot make more reservations because they reached the limit.
- A leave request cannot be approved because it has already been processed.

These outcomes are often a normal part of business logic. A Result with a specific error type can make the contract easy to understand and help the Controller select the corresponding response. Some projects use domain exceptions for these cases; that can still work well if conventions are consistent and exceptions are handled at the boundary.

### 3.3. Not Found or Unauthorized

A missing resource may be an expected query outcome or an error preventing a use case from continuing. Using Result or Exception depends on the Service's contract.

Lack of authorization usually needs to be handled at the security boundary. An access error type can be returned in a Result, or `AccessDeniedException` can be thrown so the security mechanism or `ControllerAdvice` maps it. Never skip permission checks just because the UI hid the action button.

### 3.4. Technical or System Errors

Examples:

- Database connection lost.
- Timeout when calling an external service.
- Unable to read a file due to a device error.
- Required configuration missing.
- Programming bugs such as `NullPointerException`.

These errors are generally not business outcomes that a user can resolve by editing a form field. They are typically represented as exceptions, preserving the cause, logged at the boundary, and mapped to an appropriate generic error response.

### 3.5. Guidance Table

| Scenario | Typically Appropriate Representation | Application Action |
|---|---|---|
| Form missing required field | Validation result / `BindingResult` | Display error next to field |
| Order out of stock | Result or domain exception per convention | Notify insufficient stock |
| Order does not exist | Result or `NotFoundException` | Return 404 or not-found page |
| Stale data version | Conflict result or dedicated exception | Return 409/412, ask to reload |
| User lacks permission | Security exception or typed error | Return 403 or 404 per policy |
| Database disconnected | Exception | Log, return 5xx and generic message |
| Unexpected programming bug | Exception | Record error, return 500 |

This table is only a guide. What matters is that the same kind of failure has a consistent representation and mapping across the entire application.

## 4. Designing a Result Type with Clear Error Types

A Result is useful when it describes the valid branches of an operation. Do not merely return a boolean, because the caller will not know why the operation failed.

### 4.1. Example Result Type in Java

Java does not have a general-purpose Result type in its standard library. One can be defined using a sealed interface and records (Java 17 and later):

~~~java
import java.util.function.Function;

public sealed interface Result<T, E>
        permits Result.Success, Result.Failure {

    <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super E, ? extends R> onFailure
    );

    static <T, E> Result<T, E> success(T value) {
        return new Success<>(value);
    }

    static <T, E> Result<T, E> failure(E error) {
        return new Failure<>(error);
    }

    record Success<T, E>(T value) implements Result<T, E> {
        @Override
        public <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super E, ? extends R> onFailure) {
            return onSuccess.apply(value);
        }
    }

    record Failure<T, E>(E error) implements Result<T, E> {
        @Override
        public <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super E, ? extends R> onFailure) {
            return onFailure.apply(error);
        }
    }
}
~~~

This is an illustrative implementation. In a real project, place these types in an appropriate shared package or use a Result library chosen by the team. There is no need to build a complex functional framework if the application only has a few cases.

### 4.2. Declaring Business Error Types

If an error needs to carry data such as a resource ID or a list of short items, you can use a sealed hierarchy with each record describing one case:

~~~java
public sealed interface OrderError
        permits OrderNotFound, AccessDenied, InvalidOrderState, InsufficientStock {}

public record OrderNotFound(UUID orderId) implements OrderError {}

public record AccessDenied() implements OrderError {}

public record InvalidOrderState(String currentState)
        implements OrderError {}

public record StockShortage(
    UUID productId,
    int requested,
    int available
) {}

public record InsufficientStock(List<StockShortage> items)
        implements OrderError {}
~~~

Each public top-level type in the example belongs in its own Java file; imports such as `UUID` and `List` are omitted to focus on structure. Error data should be just enough for the calling layer to decide on a response. Do not put sensitive information or internal details such as SQL statements, passwords, or tokens into error objects.

### 4.3. Service Returning Result

Example of a Service performing order submission:

~~~java
@Transactional
public Result<OrderReceipt, OrderError> submit(
        UUID orderId,
        UserId actor) {

    Optional<Order> found = orderRepository.findById(orderId);

    if (found.isEmpty()) {
        return Result.failure(new OrderNotFound(orderId));
    }

    Order order = found.get();

    if (!accessPolicy.canSubmit(actor, order)) {
        return Result.failure(new AccessDenied());
    }

    if (!order.canSubmit()) {
        return Result.failure(
            new InvalidOrderState(order.status().name())
        );
    }

    List<StockShortage> shortages =
        inventory.reserveIfAvailable(order.lines());
    if (!shortages.isEmpty()) {
        return Result.failure(new InsufficientStock(shortages));
    }

    order.submit();
    orderRepository.save(order);

    return Result.success(
        new OrderReceipt(order.id(), order.status())
    );
}
~~~

The example focuses on contract structure; the policy, inventory, and domain model types are application components. Here, `reserveIfAvailable` is assumed to be an atomic operation: either it reserves enough quantity for the whole order, or it returns the list of short items without partially reserving. If inventory lives in a separate service, you cannot assume the order's database transaction spans that service; an appropriate coordination and compensation workflow must be designed.

Database errors or timeouts are not turned into `OrderError` in this example. They continue to propagate upward as exceptions for the boundary to handle as technical errors.

### 4.4. The Caller Must Handle Both Branches

The Controller can use `fold` to map the outcome to an HTTP response:

~~~java
@PostMapping("/{id}/submit")
public ResponseEntity<?> submit(
        @PathVariable UUID id,
        Authentication authentication) {

    Result<OrderReceipt, OrderError> result =
        orderService.submit(id, currentUser.id(authentication));

    return result.fold(
        receipt -> ResponseEntity.ok(receipt),
        error -> mapOrderError(error)
    );
}

private ResponseEntity<?> mapOrderError(OrderError error) {
    if (error instanceof OrderNotFound) {
        return ResponseEntity.notFound().build();
    }
    if (error instanceof AccessDenied) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN).build();
    }
    if (error instanceof InvalidOrderState) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("INVALID_ORDER_STATE"));
    }
    if (error instanceof InsufficientStock) {
        return ResponseEntity.unprocessableEntity()
            .body(new ApiError("INSUFFICIENT_STOCK"));
    }
    throw new IllegalStateException("Unhandled order error: " + error);
}
~~~

The snippet uses a sealed hierarchy to illustrate exhaustive handling of cases. In a real project, mapping logic can be placed in a dedicated mapper or handled via `ControllerAdvice` to avoid repetition across endpoints.

If Result has many error types and multiple Controllers need the same mapping, define stable error codes and a shared converter component. Do not let individual Controllers interpret the same error differently.

## 5. Using Exceptions for Uncontinuable Error Flows

Exceptions are suitable when an operation cannot complete along the normal flow and the call site does not need to handle every case directly at the call line.

### 5.1. Creating Meaningful Exceptions

Use exception names that describe the problem and preserve necessary data:

~~~java
public class OrderNotFoundException extends RuntimeException {

    private final UUID orderId;

    public OrderNotFoundException(UUID orderId) {
        super("Order not found: " + orderId);
        this.orderId = orderId;
    }

    public UUID orderId() {
        return orderId;
    }
}
~~~

Do not use a single generic `RuntimeException` for every error if the application needs to distinguish handling behavior. Specific exceptions help handlers choose the right HTTP status code and appropriate logging.

### 5.2. Throwing Exceptions from a Service

~~~java
@Transactional
public OrderReceipt submit(UUID orderId, UserId actor) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new OrderNotFoundException(orderId));

    accessPolicy.requireCanSubmit(actor, order);
    order.submit();

    orderRepository.save(order);

    return new OrderReceipt(order.id(), order.status());
}
~~~

When an order does not exist or cannot continue, the exception propagates out of the Service. The Controller does not need to wrap every line in `try/catch` if the application has centralized error handling.

### 5.3. Checked and Unchecked Exceptions

Java distinguishes:

- **Checked exceptions:** extend `Exception` without extending `RuntimeException`. Callers must catch them or declare `throws`.
- **Unchecked exceptions:** extend `RuntimeException` or `Error`. Callers are not forced to declare them in method signatures; `Error` is typically reserved for severe JVM conditions and should not be used for application business errors.

Checked exceptions are useful when the caller can and should handle a specific recoverable condition, such as a library API reporting a file-read error where the caller can prompt for another file. Unchecked exceptions are commonly used in many Java applications for business errors conventionally handled at the boundary, invalid state errors, or technical failures.

Do not choose checked vs. unchecked just to avoid writing `try/catch`. Consider who can handle the error, where it is handled, and which contract is clearest.

### 5.4. Preserving the Error Cause

When translating a low-level exception into a more meaningful exception, preserve the `cause`:

~~~java
try {
    paymentGateway.authorize(request);
} catch (GatewayTimeoutException exception) {
    throw new PaymentServiceUnavailableException(
        "Payment provider did not respond",
        exception
    );
}
~~~

Preserving `cause` helps logs and diagnostics trace the root reason. Never expose low-level exception messages directly in the UI because they may contain internal URLs, SQL, credentials, or sensitive data.

## 6. Boundary Between Result and Exception in MVC

A helpful rule is to represent predictable business failures in the use case's contract, while letting technical failures or uncontinuable situations travel as exceptions to the appropriate boundary. However, the application must be consistent—each Service should not pick a different style arbitrarily without reason.

### 6.1. Controllers Should Not Handle Errors Arbitrarily

The Controller should focus on:

- Binding and validating the request.
- Obtaining the authenticated identity.
- Calling the use case.
- Mapping the business outcome to a View or HTTP response.
- Passing appropriate error information to the interface.

If the Service returns a Result, the Controller or an adapter maps both success and failure branches. If the Service throws exceptions, `ControllerAdvice` or a shared handler can convert exceptions into responses.

### 6.2. Centralized Exception Handling with `@ControllerAdvice`

Spring MVC supports global exception handling with `@ControllerAdvice`:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested order was not found."
        );
        problem.setTitle("Resource not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(problem);
    }

    @ExceptionHandler(PaymentServiceUnavailableException.class)
    public ResponseEntity<ProblemDetail> handlePaymentUnavailable(
            PaymentServiceUnavailableException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Payment service is currently unavailable. Please try again later."
        );
        problem.setTitle("Service temporarily unavailable");
        problem.setProperty("code", "PAYMENT_UNAVAILABLE");

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(problem);
    }
}
~~~

This example uses `ProblemDetail` in Spring Framework 6+. For server-rendered applications, `@ControllerAdvice` can return `ModelAndView` or an error View name. For APIs, `@RestControllerAdvice` fits when returning JSON.

Handlers should map known error types specifically. Do not catch all `Exception` instances and return `400 Bad Request`, because database errors or programming bugs are not user request errors.

### 6.3. Form Validation

For server-rendered forms, Spring MVC can bind and validate data:

~~~java
@PostMapping("/orders")
public String create(
        @Valid @ModelAttribute("form") CreateOrderForm form,
        BindingResult bindingResult,
        Model model) {

    if (bindingResult.hasErrors()) {
        return "orders/new";
    }

    Result<OrderReceipt, OrderError> result =
        orderService.create(form.toCommand());

    return result.fold(
        receipt -> "redirect:/orders/" + receipt.orderId(),
        error -> {
            model.addAttribute("formError", errorMessage(error));
            return "orders/new";
        }
    );
}
~~~

`BindingResult` must be placed right after the validated parameter so Spring attaches binding/validation errors to the right object. When field errors occur, return the same View so users can fix them while preserving entered values.

If the Service returns a Result for a business error, the Controller can display a general message or attach the error to the relevant field if a clear mapping exists. Do not simulate a field validation error for an infrastructure failure.

### 6.4. Sharing the Same Service Between HTML and API

A Service can be called by both an HTML Controller and an API Controller. The Service should not return localized message strings or HTTP status codes, because those are presentation/protocol responsibilities.

For example, the Service returns a stable `OrderError`. The HTML Controller translates it into a message according to `Locale`; the API Controller converts it into an error code and `ProblemDetail`. The same business outcome can have different presentations while preserving the same meaning.

## 7. Mapping Failures to HTTP Responses

HTTP status codes are part of the contract between server and client. Do not map every error to a single status code.

| Failure Type | Common Status | Notes |
|---|---:|---|
| Malformed request or invalid parameter | 400 | For example, data type that cannot bind |
| Syntactically valid content failing validation | 422 or 400 per contract | Must be consistent across the API |
| Unauthenticated | 401 | Client needs to authenticate |
| Authenticated but insufficient permissions | 403 | Can use 404 if policy requires hiding the resource |
| Resource not found | 404 | Do not confuse with an empty list |
| State or version conflict | 409 | For example, data was already updated |
| HTTP precondition not met | 412 | For example, `If-Match` mismatch |
| Rate limit exceeded | 429 | May include `Retry-After` |
| Temporary system failure | 503 | Retryable per policy |
| Unexpected server error | 500 | Do not expose internal details |

A business error does not automatically correspond to a single fixed status code. Consider HTTP semantics and the API contract. For example, insufficient stock could be modeled as `409` due to a resource state conflict or `422` because the content cannot be processed under business rules. What matters is choosing consistently and documenting it.

## 8. Transactions When Using Result or Exception

This is an important technical distinction in Spring: a transaction does not automatically roll back merely because a method returns `Result.failure`.

### 8.1. Exceptions and Rollback

By default, Spring transactions typically roll back when a `RuntimeException` or `Error` exits a transactional method. Checked exceptions do not automatically trigger rollback by default unless `rollbackFor` or another policy is configured.

Example:

~~~java
@Transactional
public void transfer(Account from, Account to, Money amount) {
    from.withdraw(amount);
    to.deposit(amount);
    accountRepository.save(from);
    accountRepository.save(to);

    throw new IllegalStateException("Unexpected failure");
}
~~~

If an unchecked exception escapes the transaction boundary, the transaction rolls back under default settings. If the exception is caught and not rethrown, Spring may treat the method as completing normally and commit, unless the transaction has already been marked rollback-only.

### 8.2. `Result.failure` Does Not Automatically Roll Back

Example:

~~~java
@Transactional
public Result<Receipt, TransferError> transfer(Command command) {
    debit(command);
    if (!creditAllowed(command)) {
        return Result.failure(TransferError.CREDIT_REJECTED);
    }
    credit(command);
    return Result.success(new Receipt());
}
~~~

If `debit` already wrote changes and the method returns Failure normally, Spring can commit the transaction. That can leave partial state behind.

Safer design:

- Check all checkable conditions before writing.
- Perform atomic updates inside the transaction.
- If a step fails after writes occurred, mark rollback-only or throw an internal exception so the transaction rolls back.
- Do not return `Result.failure` as if nothing changed if data was partially written.

Example illustrating pre-checks:

~~~java
@Transactional
public Result<Receipt, TransferError> transfer(Command command) {
    Account from = loadSource(command);
    Account to = loadTarget(command);

    if (!from.canWithdraw(command.amount())) {
        return Result.failure(TransferError.INSUFFICIENT_FUNDS);
    }

    if (!to.canReceive(command.amount())) {
        return Result.failure(TransferError.RECEIVER_REJECTED);
    }

    from.withdraw(command.amount());
    to.deposit(command.amount());

    return Result.success(new Receipt());
}
~~~

In practice, conditions can change concurrently between checking and writing. Combine locking, versioning, or conditional updates to preserve atomicity. The example above only illustrates the ordering of checking before mutating.

### 8.3. When Using Checked Exceptions

If a transactional method throws a checked exception and business logic requires rollback, configure:

~~~java
@Transactional(rollbackFor = PaymentRejectedException.class)
public PaymentReceipt charge(PaymentCommand command)
        throws PaymentRejectedException {
    accountRepository.debit(command.accountId(), command.amount());
    paymentLedger.record(command); // May throw checked PaymentRejectedException
    return new PaymentReceipt(command.paymentId());
}
~~~

Declare the exact exception types that require rollback. Do not arbitrarily enable rollback for all `Throwable` if the application follows different conventions.

## 9. Do Not Hide Errors or Turn Technical Errors into Business Errors

A common mistake is catching exceptions too broadly and returning a default value:

~~~java
public Order findOrder(UUID id) {
    try {
        return repository.findById(id).orElse(null);
    } catch (Exception exception) {
        return null;
    }
}
~~~

This turns "order not found", "database disconnected", and "programming bug" all into `null`. The caller cannot tell what happened and may continue with wrong data.

A clearer approach:

~~~java
public Optional<Order> findOrder(UUID id) {
    return repository.findById(id);
}
~~~

`Optional` fits when absence is a normal outcome of a query. If a use case requires the resource to exist, it can be converted into a typed Result or `NotFoundException` at the application boundary.

Principles to maintain:

- Do not catch `Exception` just to return `null` or an empty list.
- Do not log and swallow an exception if the caller needs to know the operation failed.
- Do not turn every technical error into "invalid data".
- Do not return internal messages or stack traces to the client.
- When wrapping exceptions, preserve `cause`.
- Only catch where you can recover, add context, or translate contracts.

## 10. Designing Error Codes and User Messages

Error codes should be stable and independent of translated wording. Example:

| Error code | Meaning | User Message |
|---|---|---|
| ORDER_NOT_FOUND | Order not found | Order was not found |
| INVALID_ORDER_STATE | State does not allow action | This order cannot perform this action right now |
| INSUFFICIENT_STOCK | Insufficient inventory | The requested quantity is currently unavailable |
| STALE_VERSION | Data changed | The data was recently updated. Please reload before saving |
| VALIDATION_FAILED | Invalid input data | Please check the highlighted fields |
| INTERNAL_ERROR | Unexpected error | The system could not process the request |

Error codes for clients or logs can be stored in an enum or error object. Display messages should live in a message bundle to support multiple Locales.

Do not include sensitive information in messages. For example, instead of saying "This account exists but belongs to organization X", use a generic message if revealing that creates a security risk.

## 11. Logging, Tracing, and Error Observability

Not every failure needs to be logged at the same level:

- Validation errors caused by user input mistakes usually do not need stack traces logged at `ERROR`.
- Business rejections can be recorded at `INFO` or in audit logs if required.
- Timeouts, disconnections, or infrastructure failures need enough context logged for investigation.
- Unexpected programming bugs need stack traces at the boundary and appropriate alerts.

Avoid logging the same exception at every layer. If Repository, Service, Controller, and the exception handler all log the same error, one incident creates multiple duplicate records. Usually log thoroughly at the final handling boundary, while lower layers add context by wrapping or attaching a correlation ID.

Do not log passwords, access tokens, session cookies, card data, or full payloads containing personal information unless there is a genuine need and an appropriate protection policy.

## 12. Testing Result and Exception

Each representation should be tested where it holds responsibility.

### 12.1. Testing Result

For a Service returning Result, test each branch:

- Success returns the expected data.
- Each business error type returns the right error code.
- No data is written upon failure.
- The caller handles all branches.
- Technical failures are not turned into business Results unintentionally.

Example:

~~~java
@Test
void submitReturnsInsufficientStockWhenInventoryIsLow() {
    Result<OrderReceipt, OrderError> result =
        service.submit(orderId, userId);

    assertThat(result).isInstanceOf(Result.Failure.class);
    verify(orderRepository, never()).save(any());
}
~~~

In real tests, configure fixtures and mock inventory to clearly establish low stock. When using a sealed Result hierarchy, you can assert using `fold` or dedicated assertion helpers.

### 12.2. Testing Exceptions

Verify:

- The right exception type is thrown.
- The exception preserves `cause` when wrapping technical errors.
- The transaction rolls back per configuration.
- The exception handler maps to the right HTTP status and error code.
- Responses do not contain stack traces or sensitive data.

Example:

~~~java
assertThatThrownBy(() -> service.submit(missingOrderId, userId))
    .isInstanceOf(OrderNotFoundException.class);
~~~

### 12.3. Testing the MVC Boundary

With Spring MVC, use `MockMvc` or an equivalent integration tool to verify:

- Malformed requests return 400.
- Validation failures return the form or validation response per contract.
- `NotFoundException` returns 404.
- Conflicts return 409.
- Technical failures are not mistakenly mapped to 400.
- HTML pages display messages matching the Locale.
- APIs return a stable JSON error contract.

### 12.4. Testing Transactions

For errors occurring after a write operation, confirm the transaction rolls back and data is not left in a partial state. This is an integration test requiring a real database or persistence environment; a unit test checking only `Result.failure` does not prove the transaction rolled back.

## 13. Common Design Mistakes

### Using Booleans to Represent All Failures

A boolean only states success or failure, not the cause. If the caller needs to respond differently, use a typed Result or dedicated exception.

### Using `null` as an Error Signal

`null` easily loses information and causes `NullPointerException` elsewhere. Use `Optional` for queries that may have no result, or Result/Exception for meaningful failures.

### Using Exceptions for Every Routine Business Branch

If an operation is frequently rejected due to an expected condition, using exceptions as control flow can make code harder to read and generate many unnecessary stack traces. Consider Result for rejections the caller needs to handle directly.

### Returning Result but Letting the Caller Ignore the Failure Branch

Result is only useful if callers are forced or conventionally required to handle both branches. Use `fold`, `match`, or clear helpers; do not extract the value without checking.

### Catching Too Broadly and Swallowing Errors

Catching all `Exception` instances and returning default data hides system errors and corrupts business logic. Only catch errors the current layer can handle or translate.

### Mapping Every Exception to 400

Database errors, configuration errors, and bugs are not input errors. Classify errors and map status codes according to HTTP semantics.

### Returning Technical Messages Directly to Users

Stack traces, table names, SQL statements, and internal URLs can leak information. Use stable error codes and controlled messages.

### Returning Failure After Partial Writes

`Result.failure` does not roll back transactions automatically. Check before writing, use atomic updates, or mark rollback when a step fails after modifying data.

## 14. Process for Choosing a Failure Representation

Before designing a Service or Controller signature, ask:

1. Is the failure a normal, predictable outcome of the business logic?
2. Does the caller need to handle each failure type right at the call site?
3. Is there a finite, stable set of error codes?
4. Must the failure trigger a transaction rollback?
5. Does the framework already have an appropriate exception or validation mechanism?
6. Does the same Service need to serve both HTML and API?
7. What error information is allowed to be exposed externally?
8. Can other modules understand and handle this contract without depending on implementation details?

Selection guidelines:

- Use **Result** when failure is an expected business branch and the caller needs to decide how to proceed.
- Use **Exception** when execution cannot continue, technical errors occur, or the framework already has a centralized handling boundary.
- Use **Optional** when you only need to represent a query that may have no result, without describing multiple error types.
- Use **BindingResult/validation result** for form binding and validation errors.
- Do not mix multiple representations for the same kind of error without clear boundaries.

## Conclusion

Result types and Exceptions are two complementary tools for representing failures in MVC applications. Result makes expected business branches explicit in a Service's contract and requires the calling layer to choose how to respond. Exceptions fit uncontinuable flows, technical errors, or situations meant to be handled at a shared boundary. Controllers map failures to Views or HTTP responses; Services and Models enforce business rules; and transactions must be designed so partial data is never committed. When the right representation is chosen and handled consistently, the application becomes easier to test, observe, and clearer in its error reporting.
