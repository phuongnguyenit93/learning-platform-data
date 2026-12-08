# Translating Storage Errors into Errors Meaningful to the Caller

When an application reads or writes data, the database and persistence libraries can raise many kinds of errors: constraint violations, concurrent update conflicts, lost connections, timeouts, or configuration errors. These errors usually carry SQL, JDBC, JPA, or database-engine details. The caller needs to understand what happened to the business operation in order to decide how to respond, whether to retry, or whether to ask the user to take action.

Within the scope of `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED`, the goal is to learn how to organize software with layered architecture. For the **Data Access Layer** chapter, this lesson focuses on the error translation boundary: the data access layer recognizes storage-technology errors and converts them into results or exceptions meaningful to the contract used by the application layer. The application and presentation layers remain responsible for interpreting those errors in terms of the use case and external protocol.

## 1. Why Translate Errors at the Storage Boundary?

Suppose an order creation use case calls a repository to persist data. When the database reports a unique constraint violation, the driver may return a vendor-specific error code; Hibernate may wrap it in its own exception; Spring may further translate it into an exception in the `DataAccessException` hierarchy. If this technical exception passes straight through every layer, application services and controllers end up coupled to JPA, Hibernate, or SQL details.

This creates several problems:

- The application layer becomes coupled to the storage technology, making adapters hard to swap.
- The presentation layer might accidentally expose table names, SQL statements, server hostnames, or internal messages to clients.
- The same business situation may be handled inconsistently across endpoints as each controller catches different exceptions.
- Retry policies are easily misapplied, such as retrying invalid-data errors or ignoring update conflicts.

The data access layer should hide technical details and expose a stable error contract. That contract can use typed result values, semantic exceptions, or a combination of both. What matters is that the caller knows how the operation failed and how it can respond.

~~~mermaid
flowchart LR
    DB["Database / JDBC / JPA"]
    TECH["Technical errors<br/>SQLState, vendor code,<br/>Hibernate exception"]
    ADAPTER["Data access adapter<br/>classifies and translates"]
    CONTRACT["Stable error contract<br/>AlreadyExists / Conflict /<br/>Unavailable / StorageFailure"]
    APP["Application use case"]
    API["Presentation / HTTP"]
    DB --> TECH --> ADAPTER --> CONTRACT --> APP --> API
~~~

The arrows show the direction error information propagates upward. It does not mean the data access layer gets to decide HTTP status codes. The adapter knows why the storage operation failed; the application layer knows what that reason means for the use case; the presentation layer knows how to represent the outcome according to the protocol.

## 2. Distinguishing Storage Errors from Business Outcomes

Not every case where data is missing or cannot be saved is a technical error.

For example, an order lookup method can return `Optional.empty` when an order ID does not exist. That is a normal query result. The application layer decides whether that means "order not found" in the current use case.

Conversely, if a query cannot run because the database connection dropped, that is an infrastructure failure. If an update fails because the record's version was changed by another transaction, that is a concurrency conflict. If a specific unique constraint is violated, it may represent a conflict with business meaning, such as an order ID already being used.

| Situation | Meaning at the data boundary | What the caller can do |
|---|---|---|
| Record not found | Return an empty result such as `Optional.empty` | Decide whether to turn it into NotFound for the use case |
| Known unique constraint violation | Identifier or business key already exists | Report conflict or ask for a different value |
| Optimistic locking failure | Record was modified after being read | Ask to reload, merge, or retry the entire operation if appropriate |
| Connection or storage service temporarily unavailable | Unable to complete operation due to storage resource | Perform bounded retries if the operation is safe |
| Unexpected mapping, schema, or statement error | Adapter or storage configuration issue | Report system error, log, and investigate |
| Input data violates business rules before saving | Invalid request | Return business error; do not pretend it is a database error |

A foreign key violation does not automatically mean "customer does not exist." It can happen because data was deleted between checking and writing, due to incorrect mapping, or due to a programming bug. Only translate it into a specific business error when the adapter has sufficient evidence to identify the exact constraint and the use case contract defines that meaning.

## 3. Designing an Error Contract the Application Layer Can Understand

The repository contract should describe persistence capabilities at the business level needed by the application layer, without putting database-vendor exception types in its signatures. For example:

~~~java
public interface OrderRepository {
    Optional<Order> findById(UUID orderId);

    void save(Order order);
}
~~~

If an operation fails, the adapter can throw semantic exceptions. These exceptions belong to the contract package known to the application layer:

~~~java
public class OrderAlreadyExistsException extends RuntimeException {
    public OrderAlreadyExistsException(UUID orderId, Throwable cause) {
        super("Order already exists: " + orderId, cause);
    }
}

public class OrderWriteConflictException extends RuntimeException {
    public OrderWriteConflictException(UUID orderId, Throwable cause) {
        super("Order was changed concurrently: " + orderId, cause);
    }
}

public class OrderStorageUnavailableException extends RuntimeException {
    public OrderStorageUnavailableException(Throwable cause) {
        super("Order storage is temporarily unavailable", cause);
    }
}

public class OrderStorageFailureException extends RuntimeException {
    public OrderStorageFailureException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

The exception classes in the example can live in the application contract package or a clearly governed shared package. Names and counts of exceptions should reflect the cases the caller can actually handle. Avoid creating dozens of exception classes just to rename every SQL error code.

When translating, preserve the original exception as the `cause`. The cause supports logging and technical root-cause investigation without forcing the caller to depend on that specific technical type. The new exception's message should describe the situation at the contract level and never embed sensitive data such as connection passwords, SQL statements, or hostnames.

Some operations can use result types instead of exceptions. For instance, lookup by ID can return `Optional`; a command that can routinely be rejected by business rules can return a result type with `Success` or `Rejected`. Unexpected infrastructure failures usually still suit exceptions. Choose the representation based on whether the condition is an expected outcome of the use case or a failure preventing the operation from completing.

## 4. Recognizing and Classifying Spring/JPA Exceptions

In Java applications using Spring, persistence layers can throw exceptions from JDBC, the JPA provider, or Hibernate. Spring provides the `DataAccessException` family to normalize many data access failures into relatively vendor-independent runtime exceptions.

Common types include:

- **`DataIntegrityViolationException`:** the operation violated a data constraint such as unique, not-null, or foreign key. This type alone is not enough to conclude specifically that a duplicate key occurred.
- **`DuplicateKeyException`:** indicates a duplicate key error in adapters capable of identifying that condition.
- **`OptimisticLockingFailureException`:** an update or delete failed because the data changed under optimistic locking.
- **`TransientDataAccessException`:** an error classified as transient; some cases may be retried.
- **`DataAccessResourceFailureException`:** a data access resource failed, such as an unavailable connection or storage resource.
- **`DataAccessException`:** base class for many Spring data access errors; if only this generic type is known, do not guess at a business cause.

For repository beans configured with exception translation, Spring can translate persistence-provider exceptions into `DataAccessException` subtypes. Spring Data also uses standardized exception types for many repository operations. Exact behavior depends on application configuration and the persistence API in use.

Do not catch every `RuntimeException` and convert it into `OrderStorageUnavailableException`. A `NullPointerException`, a mapper bug in adapter code, or a programming error is not evidence that the database is temporarily down. Only classify errors the adapter can reliably identify; unknown errors should keep their context and flow through general system error handling.

## 5. Error Translation Example in a JPA Adapter

Suppose the application layer calls `OrderRepository`, while the adapter uses Spring Data JPA to save entities. The adapter can call `saveAndFlush` when early detection of certain constraint errors inside the method scope is needed:

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;
    private final OrderConstraintClassifier classifier;

    public JpaOrderRepository(
            SpringDataOrderJpaRepository jpa,
            OrderConstraintClassifier classifier) {
        this.jpa = jpa;
        this.classifier = classifier;
    }

    @Override
    public void save(Order order) {
        try {
            jpa.saveAndFlush(OrderEntity.from(order));
        } catch (OptimisticLockingFailureException ex) {
            throw new OrderWriteConflictException(order.id(), ex);
        } catch (DataIntegrityViolationException ex) {
            if (classifier.isOrderIdUniqueViolation(ex)) {
                throw new OrderAlreadyExistsException(order.id(), ex);
            }
            throw new OrderStorageFailureException(
                "Could not persist order", ex
            );
        } catch (TransientDataAccessException
                 | DataAccessResourceFailureException ex) {
            throw new OrderStorageUnavailableException(ex);
        } catch (DataAccessException ex) {
            throw new OrderStorageFailureException(
                "Could not persist order", ex
            );
        }
    }
}
~~~

This is an illustrative example; import the corresponding Spring exceptions and implement `OrderConstraintClassifier` according to the actual storage technology. The classifier must identify known constraints using reliable metadata such as constraint names, error codes, or driver-appropriate `SQLState`. Avoid matching free-form error message strings because wording can change across versions, locales, or vendors.

Key points in this snippet:

1. Optimistic locking is caught before broader transient errors so it translates into a meaningful update conflict.
2. `DataIntegrityViolationException` only becomes `OrderAlreadyExistsException` when the classifier confirms the exact unique constraint tied to the order ID.
3. Other integrity errors are not mislabeled as duplicate IDs. They stay in the general storage failure category, or can be classified separately if the contract truly requires it.
4. Resource and transient failures translate into storage-unavailable errors; callers may consider retrying per policy.
5. Unrecognized `DataAccessException` errors preserve their cause and are represented as general storage failures.

Not every project needs a custom classifier. If Spring Data or the driver already raises a sufficiently specific and stable exception for the scenario being handled, the adapter can catch it directly and translate it to the contract exception. If the adapter cannot distinguish safely, fall back to the general error category instead of guessing.

## 6. Beware of Errors Occurring at Flush or Commit Time

An easily missed detail is that `save` does not always execute SQL immediately. With JPA, an entity may only be registered in the persistence context; SQL statements are emitted during flush. Some constraints are only checked on flush or when the transaction commits.

Calling `saveAndFlush` forces early synchronization of the persistence context and surfaces many errors directly inside the repository method. However, **flush is not the same as commit**. A transaction can still fail later due to deferred constraints, connection failures, deadlocks, or transaction manager issues.

When `@Transactional` is placed on an application service, Spring usually invokes the method through a proxy. The service method body can finish executing, and only then does the proxy commit the transaction. Consequently, a `try/catch` inside the service method body will not catch errors that only occur at commit time.

Two common ways to organize this:

- Keep declarative transactions on the application service and place a boundary outside the proxy to translate recognized commit errors. The HTTP handling layer can map translated contract exceptions while maintaining a safe fallback for unclassified transaction errors.
- Use an explicit transaction boundary, such as `TransactionTemplate`, and perform error translation outside the `execute` call. A `try/catch` wrapping `execute` sees both errors inside the callback and errors raised when the template commits.

Do not sprinkle `@Transactional` across multiple layers arbitrarily. Clarify who owns the transaction, what propagation is used, and at which boundary exceptions are translated. If commit fails after the repository method has already returned, the adapter cannot catch that error by wrapping only the `save` call.

## 7. The Application Layer Interprets Errors by Use Case

Exceptions produced by the adapter form a contract the application layer can act upon. The application layer decides what they mean for the action in progress.

For example, if creating an order with a system-generated ID encounters an already-existing ID, the application layer can turn that into a conflict rejection. If a transient storage error occurs, the application layer can let the exception propagate so a retry policy at the appropriate boundary can handle it. If a query returns `Optional.empty`, the application layer can throw `OrderNotFoundException` because the use case requires the order to exist.

Never turn a technical failure into a business outcome just to make the response look friendlier. For instance, an unavailable database does not mean the order does not exist; a foreign key error does not always mean the customer was deleted; a timeout does not prove the write did not occur.

An operation can fail on the client side while still committing successfully on the server if the connection drops right after commit. This is an uncertain-outcome state. For commands like creating an order or payment, an idempotency key or unique request ID stored alongside the result allows the client to retry safely without duplicating side effects.

## 8. Mapping Contract Errors to HTTP

The data access layer should not depend on `HttpStatus`. Once an error carries use-case meaning, the presentation layer can map it to a response according to the API contract:

| Error understood by the application layer | Typical HTTP response | Meaning to client |
|---|---|---|
| `OrderAlreadyExistsException` | `409 Conflict` | Order ID already used; pick another ID or look up the existing order |
| `OrderWriteConflictException` | `409 Conflict`; sometimes `412 Precondition Failed` when using HTTP preconditions | Data changed concurrently; reload before updating |
| `OrderStorageUnavailableException` | `503 Service Unavailable` | Service temporarily unable to complete operation; may retry per guidance |
| `OrderStorageFailureException` | `500 Internal Server Error` | Server error; client must not receive technical details |
| `OrderNotFoundException` from application layer | `404 Not Found` | Requested resource does not exist |

The exact HTTP status code depends on the API contract. For example, an update conflict might use `412` if the client sent `If-Match` and the precondition no longer holds. Another business error might use `422` if the API chose that representation. What matters is responding consistently for the same class of situation.

Example with Spring MVC:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderAlreadyExistsException.class)
    ResponseEntity<ApiError> handleDuplicate(OrderAlreadyExistsException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("ORDER_ALREADY_EXISTS",
                               "Order ID already exists"));
    }

    @ExceptionHandler(OrderWriteConflictException.class)
    ResponseEntity<ApiError> handleConflict(OrderWriteConflictException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("ORDER_WRITE_CONFLICT",
                               "Order has changed; please reload data"));
    }

    @ExceptionHandler(OrderStorageUnavailableException.class)
    ResponseEntity<ApiError> handleUnavailable(
            OrderStorageUnavailableException ex) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(new ApiError("STORAGE_UNAVAILABLE",
                               "Service is temporarily unavailable"));
    }
}
~~~

This example shows only a subset of cases. A real system needs handlers for general storage failures and unexpected errors, as well as server-side logging. Responses must never contain SQL, table names, hostnames, stack traces, credentials, or raw driver messages.

## 9. Retries: Retry Only When You Understand the Failure Nature

Some errors clear up on their own after a brief delay, such as a temporary database disconnect or a transaction deadlock. However, retrying should not be a default reflex for every exception.

| Error group | Should it be retried automatically? | Notes |
|---|---|---|
| Validation or fixed data-rule violations | No | Input data must be corrected |
| Confirmed unique constraint violation | No | Retrying the same data will usually keep failing |
| Optimistic locking conflict | Conditionally | Usually requires re-reading, merging, and re-running the whole business operation |
| Timeout or transient resource failure | Possibly | Use bounded attempts, backoff, and jitter |
| Mapping/schema error or unknown error | Do not retry automatically | Needs investigation; retries can add load without fixing the cause |

Retries should live in a layer with enough context to know whether the entire operation can be re-executed safely. With transactions, you usually must retry the entire unit of work in a new transaction, not merely re-invoke a single `save` statement after the previous transaction rolled back.

A retry policy should define maximum attempts, increasing wait intervals, jitter, and a total time limit. Avoid stacking retries at multiple layers simultaneously, as attempt counts can multiply unexpectedly. For non-idempotent operations, require an idempotency key or deduplication mechanism before retrying automatically.

In particular, when a connection drops during commit, the application may not know whether the transaction committed. Never assume the operation definitely failed and create a duplicate record. Design unique request IDs, state lookups, or deduplication suited to the business.

## 10. Testing Error Translation

Tests must verify both that the adapter classifies errors accurately and that the caller receives a stable contract.

| Test type | How it is done | What to verify |
|---|---|---|
| Unit test for classifier | Feed sample exceptions with known constraints or error codes | Only supported constraints classify into corresponding business errors |
| Unit test for adapter | Mock Spring Data repository to throw specific exceptions | Adapter translates accurately to `OrderAlreadyExists`, `OrderWriteConflict`, `OrderStorageUnavailable`, or `OrderStorageFailure` |
| Persistence integration test | Use a test database to trigger unique/FK violations or optimistic locking | Real exceptions raised by Spring/JPA are handled properly by the adapter |
| Application-layer test | Use a mock/fake repository throwing contract exceptions | Use case reacts properly without depending on Hibernate exceptions |
| MVC test | Call endpoints when use cases throw each contract exception | Consistent HTTP status, error code, and response body |
| Transaction test | Trigger errors that only appear at flush or commit | Error-handling boundary catches the error at the right time and transaction rolls back as expected |

Mocking a `DataAccessException` in a unit test does not prove the real database raises that exact exception type. For rules relying on constraints, `SQLState`, locks, or commit behavior, include at least one integration test running against a database compatible with deployment.

Tests should also confirm that the original `cause` is preserved for diagnostics and that external responses leak no internal details. Do not assert on specific vendor message strings as a public application contract.

## 11. Checklist When Adding an Error Translation

Before adding a `catch` block or creating a new exception, answer:

- Is this error an expected business outcome or a storage-technology failure?
- Does the adapter have solid evidence to classify it accurately, or is it guessing from an error message?
- Does the new error name convey what the caller needs to know, and does it preserve the original `cause`?
- Can the error surface during `save`, `flush`, or only upon `commit`?
- Which layer owns retries, and is the operation idempotent?
- Does the presentation layer map the error per the API contract without leaking storage details?
- Are there tests verifying real provider/database exceptions and rollback behavior?

A good design keeps the data access layer responsible for understanding storage technologies, the application layer responsible for understanding use cases, and the presentation layer responsible for external representation. When this boundary is clear, you can change JPA, JDBC, or the database engine without forcing the entire application to relearn vendor-specific error codes.
