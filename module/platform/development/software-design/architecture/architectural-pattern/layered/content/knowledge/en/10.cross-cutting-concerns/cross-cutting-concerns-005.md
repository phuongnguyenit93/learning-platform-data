# Consistent Error Mapping Across Layers Without Hiding Root Causes

In the **Cross-Cutting Concerns** chapter, this lesson focuses on how an error is identified, propagated, and represented consistently as it passes through the layers of an application. In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is organizing software using layered architecture: the presentation layer handles protocols, the application layer coordinates use cases, the business layer protects rules, and the data access layer interacts with storage mechanisms.

An error can originate from invalid input data, a violated business rule, a missing record, a lost database connection, or an unexpected programming bug. If each layer catches every exception and returns `null`, a generic message, or a new exception lacking the original cause, the system becomes hard to diagnose and cannot respond accurately to callers. Conversely, returning raw SQL messages, stack traces, or internal class names through an API can leak implementation details and create a contract coupled to the framework.

The goal is classifying errors by meaning, translating at the right boundaries, and preserving the technical information needed for investigation. **Consistent error mapping** does not mean every error turns into the same exception type or the same HTTP status. It means each layer has clear rules for the errors it owns, how errors are propagated upward, and how they are translated into outcomes appropriate for the recipient.

After this lesson, you will be able to:

- Distinguish protocol errors, input errors, business errors, infrastructure errors, and programming bugs.
- Decide when to preserve an exception and when to translate it into a meaningful exception at a layer boundary.
- Preserve the cause chain when wrapping or translating exceptions.
- Map application errors into stable HTTP responses without disclosing internal details.
- Combine logging, correlation IDs, transactions, and retries with the error-handling policy.
- Test both error classification and error representation at each boundary.

## 1. How Do Errors Travel Across Layers?

Consider an order creation use case. The client sends a request, the controller converts the request into a command, the application service coordinates business logic, and the repository persists data. Errors can arise at any step:

~~~mermaid
flowchart TD
    A[HTTP Request] --> B[Presentation Adapter]
    B -->|Malformed data| E1[Protocol / input error]
    B --> C[Application Use Case]
    C -->|Rule violated| E2[Business error]
    C --> D[Data Access Adapter]
    D -->|Timeout / constraint / SQL| E3[Storage error]
    E1 --> F[Error Mapping at boundary]
    E2 --> F
    E3 --> F
    F --> G[HTTP Response / Log / Metric]
~~~

Each layer understands a different part of the error:

- The presentation layer knows whether the request satisfies protocol structure and which contract governs the response.
- The application layer knows which step the use case is executing and how consumers can handle that error.
- The business layer knows which condition was violated, such as insufficient stock or an order state that disallows a transition.
- The data access layer knows details of SQL, ORM, constraints, and connections; it can recognize certain technical or storage-constraint errors.

No layer needs to know every detail of all other layers. The data layer should not decide HTTP status codes; the business model should not depend on `HttpServletResponse`; the controller should not inspect SQL error codes to guess domain rules.

## 2. Classifying Errors by Meaning

Before deciding to translate an exception, determine which category the error belongs to and who is responsible for handling it.

| Error Category | Examples | Typically Identified At | Handling Approach |
|---|---|---|---|
| Protocol and decoding | Malformed JSON, malformed UUID in path, missing body | Presentation adapter / framework | Reject request per protocol contract, usually HTTP 400. |
| Input constraints | Empty required field, non-positive quantity | Presentation layer or input validator | Return structured validation error specifying invalid fields. |
| Authentication and permissions | Unauthenticated, actor lacks permission | Security adapter and application layer | Map according to auth/authorization policy, typically HTTP 401 or 403. |
| Business | Order already closed, insufficient stock, disallowed state | Business or application layer | Return stable business result/error; may be 404, 409, or 422 per contract. |
| Infrastructure and storage | Database timeout, connection lost, external service unresponsive | Infrastructure adapter and application layer | Preserve technical cause, classify recoverability, and respond appropriately. |
| Programming bugs or unexpected state | Unexpected null, broken invariant, misconfiguration | Any layer | Log fully for investigation, return a safe response, and never disguise as a user error. |

A Java exception does not by itself tell how to map to a protocol. For instance, `IllegalArgumentException` may result from bad user input, yet it may also result from a developer calling an API incorrectly. Do not map every `IllegalArgumentException` to HTTP 400 solely by class name. Use exceptions or result types with clear semantics at the boundary where classification occurs.

## 3. Principles for Translating Exceptions Across Layers

### Translate when semantics change

A layer should translate an exception when it can add meaning belonging to its responsibility. For example, a storage adapter receives a database constraint error. If the adapter reliably determines that the constraint corresponds to the rule "order number is already used", it can translate it into an application-meaningful exception such as `OrderNumberAlreadyUsedException`.

If the cause cannot be identified or the error does not belong to a published contract, let the technical exception continue to be handled at a layer with sufficient context. Do not catch every `RuntimeException` and convert it into a generic `BusinessException`; that destroys the ability to distinguish data errors, infrastructure failures, and programming bugs.

### Preserve the cause chain

When wrapping an exception, always keep the original exception as the `cause` when changing semantics or adding context. Java supports the `super(message, cause)` constructor:

~~~java
public final class OrderNumberAlreadyUsedException
        extends RuntimeException {

    public OrderNumberAlreadyUsedException(
            String orderNumber,
            Throwable cause) {
        super("Order number is already in use: " + orderNumber, cause);
    }
}
~~~

This code preserves the database error inside the cause chain so logs can trace back to the technical cause. The exception's message targets application semantics and does not need SQL statements or table names. When the new exception is thrown, the stack trace stays linked to the original exception.

Avoid patterns like the following:

~~~java
try {
    repository.save(order);
} catch (DataAccessException exception) {
    throw new RuntimeException(exception.getMessage());
}
~~~

The snippet above creates a new exception with only the message, discarding the cause chain and the original exception's semantics. When investigating production, logs may show only a generic message without revealing what the database reported.

### Do not translate merely to rename

If a layer adds no semantics, does not change a contract, and has no reason to hide internal details, wrapping exceptions may merely deepen stack traces. Preserving the exception is often better. Translation needs a clear purpose: shielding framework APIs, expressing the error in the layer's language, or providing a stable contract for consumers.

### Do not catch errors and continue as if successful

Never return `null`, an empty list, or a default value for every error just to avoid exceptions. Those values can be valid outcomes, preventing consumers from distinguishing "no data" from "unable to read data." If an error is recoverable, return an explicit stateful result type or let the appropriate exception propagate to where the handling policy resides.

## 4. Example: Translating a Database Error into a Meaningful Error

Suppose `order_number` has a unique constraint. A repository adapter using Spring JDBC or Spring Data may receive `DataIntegrityViolationException` on a duplicate write. Only when identifying the exact constraint matching the order number should the adapter translate it into an application exception:

~~~java
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class JdbcOrderRepository implements OrderRepository {
    private final JdbcTemplate jdbc;

    JdbcOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        try {
            jdbc.update(
                    "insert into orders (id, order_number) values (?, ?)",
                    order.id(), order.orderNumber());
        } catch (DataIntegrityViolationException exception) {
            if (isOrderNumberUniqueConstraint(exception)) {
                throw new OrderNumberAlreadyUsedException(
                        order.orderNumber(), exception);
            }
            throw exception;
        }
    }

    private boolean isOrderNumberUniqueConstraint(Throwable exception) {
        // Adapter-specific: inspect vendor error / constraint metadata.
        return DatabaseErrors.matchesConstraint(
                exception, "uk_orders_order_number");
    }
}
~~~

`isOrderNumberUniqueConstraint` and `DatabaseErrors` are illustrative parts that must be implemented for the database in use; avoid matching error-message text if the driver provides more reliable error codes or constraint names. A `DataIntegrityViolationException` can also come from a foreign key, `NOT NULL`, or another constraint, so never convert every case into "order number already exists."

If the adapter cannot accurately identify the constraint, it rethrows the original exception. Then the general error-handling layer can record it as an unclassified storage failure and return an appropriate system error. This preserves the root cause instead of assigning a wrong business meaning.

Spring provides exception translation for several persistence adapters. `JdbcTemplate` uses the `DataAccessException` hierarchy; properly configured JPA repositories can also translate persistence exceptions into Spring's exception hierarchy. This reduces consumer coupling to driver- or ORM-specific exceptions. Nevertheless, framework exception translation does not automatically understand all business semantics; adapters still need to translate specific cases when there is sufficient evidence.

## 5. Business Errors Should Be Independent of HTTP and Database

The business layer expresses domain conditions. For example:

~~~java
import java.util.UUID;

public final class InsufficientStockException extends RuntimeException {
    private final String productId;

    public InsufficientStockException(String productId) {
        super("Insufficient stock for product " + productId);
        this.productId = productId;
    }

    public String productId() {
        return productId;
    }
}

public final class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(UUID orderId) {
        super("Order not found " + orderId);
    }
}
~~~

These exceptions express business meaning. They do not extend `ResponseStatusException`, contain `HttpStatus`, or depend on `SQLException`. If the same use case is invoked from HTTP, CLI, or batch, each adapter can handle them in its own way.

Not every business error needs to be an exception. For operations expected to have multiple outcomes, explicit result types such as `ApprovalResult` or `Either<Failure, Success>` can be clearer. Exceptions fit when the normal flow is interrupted or when application conventions use exceptions for errors. Be consistent within a contract and clearly distinguish valid outcomes from errors.

## 6. Mapping Errors at the Presentation Boundary

The HTTP adapter converts application errors into status codes and bodies per the API contract. The business layer does not need to know about `404`, `409`, or `422`; that is a presentation adapter decision.

A common categorization:

| Application or Protocol Error | Common HTTP Response | Meaning to Client |
|---|---|---|
| Malformed JSON, malformed parameter | `400 Bad Request` | Request does not satisfy API structure. |
| Unauthenticated | `401 Unauthorized` | Client must supply valid authentication credentials. |
| Not permitted to execute | `403 Forbidden` | Identity is authenticated yet not allowed. |
| Resource does not exist | `404 Not Found` | Requested object was not found. |
| State or unique key conflict | `409 Conflict` | Request cannot be applied to current state. |
| Syntactically valid data failing contract rules | `422 Unprocessable Content` or `409` | Client must adjust request content or state. |
| Dependent service temporarily unavailable | `503 Service Unavailable` | Client may retry if allowed by contract. |
| Unexpected error | `500 Internal Server Error` | System encountered an error; client receives no internal details. |

This is a guideline, not a mandatory mapping table for every API. An API may choose `409` or `422` for certain cases according to published semantics. What matters is that status codes, error codes, and retry behaviors are stable, documented, and do not change arbitrarily with underlying exception classes.

### Using `@RestControllerAdvice` to centralize mapping

With Spring MVC, `@RestControllerAdvice` can centrally translate known exceptions into responses. Example using Spring Framework 6 `ProblemDetail`:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException exception) {
        var problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "Order does not exist.");
        problem.setTitle("Order not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(OrderNumberAlreadyUsedException.class)
    ResponseEntity<ProblemDetail> handleDuplicateOrderNumber(
            OrderNumberAlreadyUsedException exception) {
        var problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Order number is already in use.");
        problem.setTitle("Cannot create order");
        problem.setProperty("code", "ORDER_NUMBER_ALREADY_USED");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
~~~

Clients receive stable error codes such as `ORDER_NOT_FOUND` or `ORDER_NUMBER_ALREADY_USED` without needing to know which layer threw the exception or what database constraint name was violated. `ProblemDetail` allows adding extension properties such as error code, field-error lists, or correlation ID if specified by the API.

### Validation errors

Request Bean Validation errors are usually handled separately because clients need to know which field failed. They can be mapped into a structured list containing field names and stable error codes. Avoid returning raw validator messages if those messages contain class names, sensitive values, or implementation details. User-facing messages can be localized in the presentation layer.

### Fallback for unexpected errors

A catch-all handler should log the full exception server-side and return a safe message:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
@Order(Ordered.LOWEST_PRECEDENCE)
class UnexpectedErrorHandler {
    private static final Logger log =
            LoggerFactory.getLogger(UnexpectedErrorHandler.class);

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {
        var incidentId = IncidentContext.currentId();
        log.error("Unexpected request failure, incidentId={}",
                incidentId, exception);

        var problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "An error occurred. Please try again later or provide the incident ID when contacting support.");
        problem.setTitle("System error");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("incidentId", incidentId);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(problem);
    }
}
~~~

`IncidentContext` is an illustrative component for reading an incident/correlation ID generated and managed in the request context. Do not trust an arbitrary ID value from the client without bounding format and length. If the system does not yet have an incident ID, omit that property or use the trace ID generated by observability middleware.

The catch-all handler is the last line of defense. Known errors should be mapped specifically beforehand. Never return `exception.getMessage()`, stack traces, SQL, hostnames, file paths, or credentials in the response. Detailed information belongs in logs and access-controlled observability systems.

In the example, the catch-all advice is given lowest precedence so advice classes with specialized handlers are tried first. A project can also place the fallback inside the same `@RestControllerAdvice` as specific handlers; avoid letting an `Exception.class` handler in a higher-precedence advice shadow specialized mappings.

## 7. Preserving Root Causes While Protecting External Information

Two goals must be met simultaneously:

- **Inside the system:** preserve the original exception, cause chain, stack trace, database error codes, or technical details sufficient for investigation.
- **Outside the system:** expose only error codes, messages, and details that the contract permits callers to see.

For example, a database error can contain table names, constraints, input data, or endpoints. Those details can help operations engineers, yet they are not necessarily safe to send to clients. The presentation layer should map exceptions to a stable public error rather than serializing exception objects.

Never discard the cause when creating a public error. You can keep the original exception in logs while sending only a curated DTO/`ProblemDetail`. Likewise, do not store entire request bodies or credentials in logs when investigating; strip tokens, passwords, personal data, or sensitive fields per data-protection policy.

## 8. Logging, Correlation, and Avoiding Duplicate Logging

Logs must help connect events belonging to the same request or use case. A useful record usually contains:

- Timestamp, severity level, and component name.
- Correlation ID or trace ID to link logs across layers and services.
- Use-case identifier, safe object identifier, and invocation source when needed.
- Internal error code or classified exception type.
- Stack trace at the place responsible for recording the error, when investigation is needed.

Do not log the same exception at every layer and then rethrow it. That creates multiple identical stack traces, adds alert noise, and makes one incident look like many independent errors. Typically, lower layers translate the exception with the cause preserved, and then the boundary or the place actually handling the decision logs it once at an appropriate level.

There are exceptions: a layer may log a recovery or fallback event right where it happens, such as a retry succeeding on the second attempt. In that case, the log should describe the meaningful event rather than merely repeating the same stack trace. Expected errors such as invalid user input can be logged at `INFO` or recorded as metrics without `ERROR`-level stack traces.

Correlation IDs should be propagated across linked calls, including messages or background jobs. Do not rely solely on HTTP request thread-locals because asynchronous tasks may run on other threads. With messaging, put trace context into message metadata and restore it in the consumer according to the observability standard in use.

## 9. Impact of Errors on Transactions and Data

An exception does not merely determine the response; it can also determine whether a transaction commits or rolls back. In Spring, default transactions typically roll back when a transactional method exits with a `RuntimeException` or `Error`. Checked exceptions do not automatically roll back by default unless configured via `rollbackFor` or corresponding rules.

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    var order = orders.getById(orderId);
    order.confirm();
    orders.save(order);
    inventory.reserve(order);
}
~~~

If `inventory.reserve` throws an unchecked exception and the exception exits the method through the transaction proxy, changes within the transaction will roll back under standard configuration. If the method catches the exception and returns normally, Spring may commit because the transaction interceptor no longer sees an escaping exception. When translating errors, throw a new exception with the cause or explicitly mark the transaction rollback-only when intended.

Do not switch business exceptions between checked and unchecked solely to trigger rollback without considering the contract. Decide clearly which errors abort the unit of work, which are handled to continue, and configure rollback accordingly. If a batch processes individual records independently, each record may need its own transaction so one failure does not roll back the entire batch.

For distributed operations spanning a database and a message broker, a database rollback cannot recall an already published message. If consistent event emission with committed data is required, consider transactional outbox or an appropriate coordination mechanism.

## 10. Retries and Distinguishing Recoverable Errors

Not every error should be retried. They can be categorized as:

| Error Type | Retry? | Rationale and Policy |
|---|---|---|
| Malformed data | No | Caller must fix the request. |
| Business rule violation | Usually no | Retrying with the same data rarely changes the condition. |
| Unauthorized / lacking permission | No | Identity or permissions must change. |
| Transient timeout or disconnect | Possible | Use bounded attempts, exponential backoff, and jitter; verify idempotency. |
| Deadlock or transient lock conflict | Possible | Retry the entire unit of work in a new transaction after the previous one rolled back, with clear limits. |
| Programming or configuration bug | Not automatically | Root cause must be fixed; continuous retries can overload the system. |

Retries should live in the layer that knows whether the operation is safe to repeat and knows the attempt limits. For instance, a message consumer can retry transient connection errors; an order placement use case needs an idempotency key or unique constraint to avoid creating two orders if the client times out after server commit.

Do not map every error to HTTP 503 merely to encourage the client to retry. Status codes must reflect actual state; if the API supports retries, documentation should describe the conditions, wait times, and how duplicate side effects are prevented. For messages or jobs, define retry limits, dead-letter queues, or failure states to avoid infinite loops.

## 11. Errors in Background Tasks, CLIs, and Batches

Not every error becomes an HTTP response. A use case can be invoked from multiple adapters, each representing errors according to its own contract:

| Adapter | Error Representation | What to Preserve |
|---|---|---|
| HTTP | Status code, error code, ProblemDetail | Safe, stable, client-appropriate message. |
| CLI | Short message and non-zero exit code | Operator understands the failed step; logs keep technical details. |
| Scheduled job | Run status, metrics, logs, and alerts | Distinguish per-item errors from errors failing the whole run. |
| Batch | Per-row report, success/failure counts | Continue on expected data errors; stop or retry when infrastructure failure affects the entire batch. |
| Message consumer | Retry, dead-letter, or mark handled | Do not ack an unprocessed message if policy requires retrying. |

For example, a batch importing 1,000 orders can continue when one row has a malformed order number and write the error to a report. Yet if the database loses connection after 10 rows, continuing through the remaining 990 rows may only generate further errors. The adapter must distinguish per-row data errors from infrastructure failures that incapacitate the whole batch.

The application layer can return meaningful errors such as `OrderAlreadyExists`; a CLI adapter can print a message, HTTP can return 409, and a batch can write the error code to a result column. Different representations do not change the meaning of the error in the application contract.

## 12. Testing the Error Mapping Policy

Tests should verify both that root causes are preserved and that only appropriate information is exposed externally:

| Scope | What to Verify | Examples |
|---|---|---|
| Business unit test | Rule throws the right meaningful error | Ineligible order throws `InsufficientStockException`. |
| Persistence adapter test | Only known constraints translate into business errors | Unique violation on `order_number` becomes `OrderNumberAlreadyUsedException`; other errors pass through. |
| Cause-chain test | New exception retains original cause | `assertThat(exception.getCause()).isInstanceOf(DataIntegrityViolationException.class)`. |
| Controller advice test | Correct HTTP status and error code | `OrderNotFoundException` maps to 404 and `ORDER_NOT_FOUND`. |
| Security / error disclosure test | Response leaks no internal information | Body contains no SQL, stack trace, hostname, or credentials. |
| Transaction test | Errors lead to commit/rollback per policy | Uncaught exception rolls back transaction; deliberately handled error leaves no partial state. |
| Retry test | Only transient errors retry within bounds | Timeout retries within limits; validation and business errors do not retry. |

With Spring MVC, `MockMvc` can verify responses from `@RestControllerAdvice`. For persistence adapters, integration tests against an appropriate database confirm the actual exceptions produced by the driver/ORM. For transactions, tests should inspect persisted data state after a method fails rather than only asserting that an exception was thrown.

Do not assert only error message text. Error codes are usually the more stable part of the contract and can be used by clients to decide UI display or actions. Messages may be translated, edited, or rephrased without changing the error code.

## 13. Error-Handling Anti-Patterns to Avoid

- **Catching `Exception` in every layer:** destroys classification and treats programming bugs as expected errors.
- **Swallowing errors and returning default values:** consumers cannot distinguish failure from valid results.
- **Wrapping exceptions without preserving cause:** loses the trail to the root cause.
- **Returning `exception.getMessage()` in APIs:** can disclose SQL, schemas, paths, data, or internal details.
- **Mapping mechanically by class name:** the same Java exception can carry different meanings depending on context.
- **Logging the same stack trace in every layer:** creates noise and makes incident counting difficult.
- **Retrying every error:** increases load and repeats unsafe side effects.
- **Turning infrastructure failures into business errors:** misleads users and hides operational incidents.
- **Putting HTTP status codes in domain exceptions:** couples the business model to a specific adapter.

## 14. Design Self-Review

When reviewing an error-handling flow, ask:

1. Does the error belong to protocol, input, business, infrastructure, or programming bugs?
2. Which layer has enough context to classify and translate the error accurately?
3. If wrapping an exception, is the original cause preserved?
4. Do exposed exceptions carry stable semantics, or do they depend on SQL/ORM/framework?
5. Does the API return stable error codes and safe information?
6. Do logs contain correlation IDs and sufficient cause chains for investigation without logging sensitive data?
7. Do transactions roll back properly when errors occur or are caught?
8. Are retries bounded and restricted to recoverable errors and safe-to-repeat operations?
9. Can HTTP, CLI, job, and batch adapters represent the same application error in their own appropriate ways?

If an upper layer must understand low-level exception details, consider translating at the adapter owning those details. If responses expose stack traces or SQL messages, restrict information in the presentation mapping layer. If errors turn into generic untraceable messages, restore the cause chain and add controlled context.

## Conclusion

Good error mapping begins with classifying meaning accurately and translating at boundaries with sufficient context. The business layer expresses rules, the data adapter identifies storage errors, the application layer coordinates behavior, and the presentation layer translates errors into the protocol contract. When wrapping exceptions, preserve the cause; when logging, retain investigative info while avoiding duplicate stack traces and sensitive data; when returning errors to clients, expose only permitted error codes and messages. Combining transaction, retry, and testing policies keeps error handling consistent while leaving real causes traceable.
