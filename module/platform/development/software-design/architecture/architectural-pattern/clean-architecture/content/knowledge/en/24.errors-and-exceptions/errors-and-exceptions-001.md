# Distinguishing Expected Business Errors, Technical Failures, and Programming Defects

A use case can fail to complete for many reasons: a customer requests a quantity exceeding stock, the database is temporarily unreachable, or code invokes an uninitialized object. All three prevent the current operation from succeeding, yet their **meaning, representation, and recovery strategies differ**.

In Clean Architecture, three categories must be distinguished:

- **Expected business error:** a valid outcome of the process permitted by business rules, such as insufficient stock or a closed order.
- **Technical failure:** an infrastructure component fails to fulfill its contract, such as a database timeout, a disconnected broker, or an unresponsive external service.
- **Programming defect:** code violates its own assumptions, such as an unexpected null, an impossible state, or missing configuration due to a deployment mistake.

If exceptions are used for every situation, callers struggle to distinguish business rejections from infrastructure outages. If every exception is turned into a generic result, programming defects can be masked and the system continues running in a corrupt state. This lesson explains how to classify errors by **meaning to the use case**, assign handling responsibilities to the right boundaries, and keep framework details inside adapters.

## 1. Where Do the Three Error Categories Differ?

Consider the **reserve inventory stock** use case. A customer requests to reserve 4 units of a product:

| Situation | Classification | Meaning | Appropriate Action |
| --- | --- | --- | --- |
| Requested quantity is 0 or negative | Invalid input, predictable | Command violates the use case contract | Return an explicit validation result |
| Product not found | Expected business outcome | No matching product exists to reserve | Return `ProductNotFound` |
| Stock is 2, customer requests 4 | Expected business error | Inventory rule rejects the request | Return `InsufficientStock` |
| Product was modified by another request | Expected concurrency conflict if defined in contract | Version precondition no longer holds | Return `VersionConflict` or perform bounded retry |
| Database cannot be reached | Technical failure | Use case cannot determine the outcome from the data store | Propagate technical failure to the error boundary |
| Database timeout after sending COMMIT | Technical failure, outcome may be unknown | Transaction may have committed, but client lost ACK | Report `OutcomeUnknown`, reconcile via operation ID |
| Code reads stock from an unexpected null object | Programming defect | Internal assumption was violated | Let the error propagate to the error boundary, log, and fix the bug |
| Mapper fails to handle a new enum in stored data | Data/infrastructure error or compatibility defect | Data cannot be restored into a valid domain object | Reject the data, investigate; do not assign a default value |
| Required bean is not configured | Configuration/deployment error | Application does not meet startup preconditions | Fail fast on startup, fix configuration |

**Classify based on meaning and evidence, not on exception class name alone.** `IllegalArgumentException` may respond to bad input from a caller, or it may indicate a bug if the use case already validated input yet still constructed an invalid argument. `DataIntegrityViolationException` may reflect a uniqueness rule that the API intends to report as a conflict, or it may indicate corrupted data. Cause and contract must be known before mapping.

### 1.1. A Business Error Is Not Necessarily an Exception

Insufficient stock is not an abnormal system incident. It is an outcome that the sales workflow must anticipate and handle. Callers can display the remaining quantity, suggest reducing the quantity, or offer an alternative product.

### 1.2. Technical Failures Are Not Always Retryable

A dropped database connection may be transient; a wrong schema or expired credentials can persist until someone fixes them. A timeout during a read differs from a timeout after sending `COMMIT`. Retry policies must be based on **transience, transaction state, and operation idempotency**.

### 1.3. Programming Defects Must Not Be Turned into Business Results

If code dereferences a null object due to a bug, returning `InsufficientStock` is semantically wrong. Callers will assume the customer requested too many units while the system actually has a defect. Let the error reach the centralized error boundary, preserve the stack trace for operators, and fix the root cause.

## 2. Distinguishing Errors, Exceptions, and Business Outcomes

In this lesson, the term **error** is used broadly: anything that prevents the use case goal from being achieved. An **exception** is a language/runtime mechanism for signaling a condition that requires transferring control flow. The two concepts are not identical.

A use case can return normal business outcomes:

```text
ReserveStock
  ├── Reserved
  ├── ProductNotFound
  ├── InvalidQuantity
  ├── InsufficientStock
  └── VersionConflict

Outside the result flow:
  ├── StorageUnavailable
  ├── OperationOutcomeUnknown
  └── Programming defect
```

Result branches are **part of the public contract** of the use case. Technical exceptions indicate that the use case could not complete according to its contract. Programming defects should never become a business result branch just to avoid handling exceptions.

### When to Use a Result vs. When to Use an Exception?

| Criterion | Result / Return Type | Exception |
| --- | --- | --- |
| Caller needs to anticipate and branch on the outcome | Appropriate | Can make control flow hard to read |
| Situation is a normal business branch | Appropriate | Usually discouraged |
| Contract cannot be fulfilled due to infrastructure failure | Typed failure can be used if the API is designed that way; exceptions are also common | Appropriate when stack unwinding is needed |
| A bug or internal invariant is violated | Should not be disguised as a normal outcome | Let the error propagate to the boundary |
| Caller has no useful action for that branch | No need to add a result just to enumerate every possibility | Exception can be used |

There is no rule that **every** technical failure must be an unchecked exception or every business rejection must be an enum. A library might define `Result<T, E>` including technical errors so callers handle them explicitly. What matters is that classification stays stable, does not lose the root cause, and does not force the domain to know about frameworks.

## 3. Expected Business Errors: Expressing with an Explicit Contract

Consider the inventory reservation use case with these outcomes:

```java
// application/reservation/ReserveStockResult.java
package com.example.inventory.application.reservation;

import java.util.UUID;

public sealed interface ReserveStockResult {
    record Reserved(UUID reservationId, int remaining)
            implements ReserveStockResult {}

    record InvalidQuantity(int supplied)
            implements ReserveStockResult {}

    record ProductNotFound(UUID productId)
            implements ReserveStockResult {}

    record InsufficientStock(int requested, int available)
            implements ReserveStockResult {}

    record VersionConflict()
            implements ReserveStockResult {}
}
```

This is a Java 17+ `sealed interface` with nested records. Each result carries the exact data callers need; no exception classes, SQL codes, or HTTP status codes enter the application layer.

`VersionConflict` is treated as an expected outcome **in this example** because the use case publicly accounts for concurrent stock modifications. If a conflict occurs due to an unidentified infrastructure failure or database corruption, that is not `VersionConflict` and must be classified separately.

### 3.1. Domain Protects Rules Without Knowing Protocols

```java
// domain/StockItem.java
package com.example.inventory.domain;

import java.util.Objects;
import java.util.UUID;

public final class StockItem {
    public enum ReservationDecision {
        RESERVED,
        INSUFFICIENT_STOCK
    }

    private final UUID id;
    private long version;
    private int available;

    private StockItem(UUID id, long version, int available) {
        this.id = Objects.requireNonNull(id);
        if (version < 0 || available < 0) {
            throw new IllegalArgumentException("INVALID_STOCK_STATE");
        }
        this.version = version;
        this.available = available;
    }

    public static StockItem rehydrate(
            UUID id, long version, int available) {
        return new StockItem(id, version, available);
    }

    public ReservationDecision reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "QUANTITY_MUST_BE_POSITIVE");
        }
        if (quantity > available) {
            return ReservationDecision.INSUFFICIENT_STOCK;
        }
        available -= quantity;
        return ReservationDecision.RESERVED;
    }

    public UUID id() { return id; }
    public long version() { return version; }
    public int available() { return available; }
}
```

The domain understands quantities and stock. It does not know `ResponseEntity`, `HttpStatus`, `SQLException`, or Spring. When stock is insufficient, the method returns an intentional domain decision. When a caller passes an invalid quantity, the guard protects the object's invariant; the use case must still validate input to turn client mistakes into an expected result before calling the domain.

In a real system, a `Quantity` value object could replace `int`; the example keeps the primitive integer to clarify classification rather than replace a full domain model.

### 3.2. Application Orchestrates and Returns Results

Output port owned by the application:

```java
// application/reservation/InventoryRepository.java
package com.example.inventory.application.reservation;

import com.example.inventory.domain.StockItem;
import java.util.Optional;
import java.util.UUID;

public interface InventoryRepository {
    Optional<StockItem> findById(UUID productId);

    // Updates stock and creates reservation in the same transaction.
    // SAVED is returned only after commit is confirmed.
    SaveOutcome saveReservationIfVersionMatches(
            StockItem item, UUID reservationId, long expectedVersion);

    enum SaveOutcome {
        SAVED,
        VERSION_CONFLICT
    }
}
```

Use case:

```java
// application/reservation/ReserveStock.java
package com.example.inventory.application.reservation;

import com.example.inventory.domain.StockItem;
import java.util.Objects;

public final class ReserveStock {
    private final InventoryRepository inventory;
    private final ReservationIdGenerator ids;

    public ReserveStock(
            InventoryRepository inventory,
            ReservationIdGenerator ids) {
        this.inventory = Objects.requireNonNull(inventory);
        this.ids = Objects.requireNonNull(ids);
    }

    public ReserveStockResult execute(ReserveStockCommand command) {
        Objects.requireNonNull(command, "command");
        Objects.requireNonNull(command.productId(), "productId");

        if (command.quantity() <= 0) {
            return new ReserveStockResult.InvalidQuantity(
                    command.quantity());
        }

        var found = inventory.findById(command.productId());
        if (found.isEmpty()) {
            return new ReserveStockResult.ProductNotFound(
                    command.productId());
        }

        StockItem item = found.get();
        long expectedVersion = item.version();
        var decision = item.reserve(command.quantity());

        if (decision == StockItem.ReservationDecision.INSUFFICIENT_STOCK) {
            return new ReserveStockResult.InsufficientStock(
                    command.quantity(), item.available());
        }

        var reservationId = ids.nextId();
        var saved = inventory.saveReservationIfVersionMatches(
                item, reservationId, expectedVersion);

        if (saved == InventoryRepository.SaveOutcome.VERSION_CONFLICT) {
            return new ReserveStockResult.VersionConflict();
        }

        return new ReserveStockResult.Reserved(
                reservationId, item.available());
    }
}
```

In this example, `productId` has already been parsed into a `UUID` by the input adapter before constructing the command. A null command or null product ID from an internal caller violates the programming contract; an unparseable HTTP path parameter must be handled by the adapter with a validation response before calling the use case.

Command and ID generator types owned by the application:

```java
// application/reservation/ReserveStockCommand.java
package com.example.inventory.application.reservation;

import java.util.UUID;

public record ReserveStockCommand(UUID productId, int quantity) {}
```

```java
// application/reservation/ReservationIdGenerator.java
package com.example.inventory.application.reservation;

import java.util.UUID;

public interface ReservationIdGenerator {
    UUID nextId();
}
```

The use case does not catch `Exception` around the whole method. If the repository throws a technical error standardized by the contract, it propagates up to the error boundary. If the code has a bug, the programming defect is not converted into a fake business result.


The sample code focuses on outcome classification and optimistic version checks and does not yet implement an idempotency key. When clients may retry after commit-unknown, the command should carry a stable operation ID and the adapter must check and store that ID atomically with the reservation to avoid creating a duplicate reservation.

### 3.3. Why Not Throw an Exception for "Insufficient Stock"?

This approach is poor:

```java
if (quantity > item.available()) {
    throw new RuntimeException("Not enough stock");
}
```

Callers cannot tell whether this is a business rejection or a bug. If a global error handler maps every `RuntimeException` to HTTP 500, the customer receives a server error for a predictable outcome. If the handler maps every exception to 409, a database timeout or `NullPointerException` is also misreported.

Typed results let the compiler enforce handling of the required branches and let HTTP/CLI/message adapters choose their own presentation.

## 4. Technical Failures: Adapters Translate Infrastructure Errors into Neutral Contracts

Technical failures occur when an adapter cannot fulfill its contract because an external resource or system has an issue:

- Database is unreachable, connection pool is exhausted, or a query times out.
- Message broker refuses connections or fails to publish.
- Payment service returns an operational failure or times out.
- File/object storage is unavailable.
- Stored data cannot be decoded according to the schema/domain contract.
- Transaction suffers a deadlock or serialization failure.

The application should not import `org.springframework.dao.DataAccessException`, `SQLException`, Kafka client exceptions, or HTTP library exceptions. Ports can define semantically neutral exceptions:

```java
// application/shared/StorageUnavailable.java
package com.example.inventory.application.shared;

public final class StorageUnavailable extends RuntimeException {
    public StorageUnavailable(Throwable cause) {
        super("INVENTORY_STORAGE_UNAVAILABLE", cause);
    }
}
```

Another failure that needs its own representation is an unverified commit outcome:

```java
// application/shared/OperationOutcomeUnknown.java
package com.example.inventory.application.shared;

public final class OperationOutcomeUnknown extends RuntimeException {
    public OperationOutcomeUnknown(Throwable cause) {
        super("OPERATION_OUTCOME_UNKNOWN", cause);
    }
}
```

Names and error codes belong to the application's contract. The root cause is preserved as `cause` for logging and diagnostics at the boundary; never send stack traces or driver details to clients.

### 4.1. Adapter Translates Framework Exceptions

Example persistence adapter using Spring Data JPA:

```java
// adapters/persistence/JpaInventoryAdapter.java
package com.example.inventory.adapters.persistence;

import com.example.inventory.application.reservation.InventoryRepository;
import com.example.inventory.application.shared.StorageUnavailable;
import com.example.inventory.domain.StockItem;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.stereotype.Repository;

import java.util.Optional;
import java.util.UUID;

@Repository
public final class JpaInventoryAdapter implements InventoryRepository {
    private final SpringDataInventoryRepository jpa;
    private final InventoryMapper mapper;

    public JpaInventoryAdapter(
            SpringDataInventoryRepository jpa,
            InventoryMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<StockItem> findById(UUID productId) {
        try {
            return jpa.findById(productId).map(mapper::toDomain);
        } catch (DataAccessResourceFailureException |
                 QueryTimeoutException ex) {
            throw new StorageUnavailable(ex);
        }
    }

    // saveReservationIfVersionMatches uses a conditional update and writes the reservation;
    // commit error translation must be handled at the transaction boundary.
}
```

This example illustrates handling **specific identified resource-access and timeout failures**; do not catch every `DataAccessException` and turn it into `StorageUnavailable`. Constraint errors, mapping errors, query syntax errors, and programming defects have different meanings. The adapter needs to classify based on the specific exception, `SQLState`/driver code, and operation being performed.

An important detail: if the commit is executed by a Spring transaction proxy **after the adapter method returns**, a `try/catch` inside the method cannot catch that commit error. An outer transaction decorator or transaction boundary must take responsibility for classifying errors on transaction completion. For connection loss around `COMMIT`, `OperationOutcomeUnknown` may be required.

### 4.2. Do Not Let Framework Exceptions Cross the Port

Do not write in the application layer:

```java
catch (DataIntegrityViolationException ex) {
    return new ReserveStockResult.InsufficientStock(4, 0);
}
```

`DataIntegrityViolationException` is a Spring detail. Moreover, a constraint violation could be a duplicate reservation, a schema mismatch, or invalid data; it does not automatically mean out of stock.

An adapter should convert an error into a neutral type only when there is sufficient evidence. If it cannot classify with certainty, preserve the `cause` and let the error reach the error boundary instead of fabricating a business result.

## 5. Programming Defects: Preserve the Signal to Find and Fix Bugs

Common programming defects:

- Null dereference because code failed to guard an assumption.
- Calling methods out of order or using an object after it has been closed.
- `IllegalStateException` from an internal unreachable branch.
- Enum mapping missing a case after the domain expanded.
- Using the wrong currency/time unit or omitting version checks.
- Required dependency not wired.
- Invariant violation because internal code constructed an invalid state.

**Not every `IllegalArgumentException` is a programming defect, and not every `IllegalStateException` is a business error.** Check who created the argument or state, at which boundary, and what the contract promised.

### 5.1. Distinguishing Bad Input from Internal Bugs

- HTTP body sends quantity `-2`: the input adapter or use case can return `InvalidQuantity`.
- An internal service created a valid `Quantity` and then code mutated it to `-2`: this is a bug; do not disguise it as bad user input.
- Database data contains `available = -2`: stored data violates the invariant; the adapter must refuse to rehydrate and report a data error rather than returning `InsufficientStock`.
- Domain method is called with an invalid argument even though the use case validated it: find the call path violating the contract.

### 5.2. Do Not Catch and Ignore Programming Defects

Avoid:

```java
try {
    reservation.confirm();
} catch (Exception ignored) {
    // Continue as if the operation succeeded.
}
```

This loses the stack trace and can leave data inconsistent. Also avoid:

```java
try {
    return useCase.execute(command);
} catch (Exception ex) {
    return new ReserveStockResult.InsufficientStock(0, 0);
}
```

A bug or database outage cannot become "insufficient stock." When error handling is needed, catch **specific error types** where recovery is possible and an explicit action exists.

### 5.3. `java.lang.Error` Is Not a Business Error

In Java, `java.lang.Error` usually represents serious JVM/runtime conditions such as `OutOfMemoryError` or `StackOverflowError`. Never use it to represent "insufficient stock" or "order not found," and never catch `Throwable` to continue processing as normal. Application error boundaries typically handle `Exception`; serious JVM conditions require separate operational policies.

## 6. Placing Error-Handling Responsibilities in the Right Layers

```mermaid
flowchart TD
    HTTP["HTTP / message / CLI input adapter"]
    UC["Application use case"]
    DOM["Domain entity / policy"]
    PORT["Output port"]
    ADAPTER["Persistence / remote adapter"]
    DB[("Database / external service")]
    EH["Input adapter error boundary"]

    HTTP --> UC
    UC --> DOM
    UC --> PORT
    PORT --> ADAPTER
    ADAPTER --> DB
    UC -. "business result" .-> HTTP
    ADAPTER -. "technical exception" .-> EH
    UC -. "unexpected defect" .-> EH
```

### Domain

- Enforces invariants and business decisions.
- Returns decisions/results when rejection is an expected business branch.
- Knows nothing about HTTP statuses, `SQLState`, Spring exceptions, or logging frameworks.
- Does not retry database calls or send operational alerts.

### Application

- Orchestrates use cases and decides which outcomes are part of the contract.
- Defines required output ports and neutral technical error types callers may receive.
- Does not convert technical failures into business results merely to avoid exceptions.
- Does not catch generic programming defects to continue execution.

### Output Adapter

- Translates external data and protocols into application/domain types.
- Classifies driver/provider errors when evidence is clear; translates into neutral exceptions/contracts.
- Does not leak `SQLException`, Spring Data exceptions, or SDK exceptions across the port.
- Does not assign default values to corrupted data.

### Input Adapter and Error Boundary

- Translates business results into HTTP responses, message acknowledgements, or CLI output.
- Translates technical/unexpected exceptions into safe protocol responses.
- Logs/traces at the appropriate boundary, preserving correlation IDs and `cause`.
- Does not expose SQL, stack traces, credentials, or personal data to callers.

### Composition Root

- Configures error handlers, transaction boundaries, retry policies, and adapter implementations.
- Contains no business decisions such as "should this order be confirmed?".

## 7. Mapping Results to HTTP Without Pulling HTTP into Application

An HTTP controller can receive `ReserveStockResult` and choose the status code:

| Application Result | Illustrative HTTP | Notes |
| --- | --- | --- |
| `Reserved` | 201 Created | Return reservation resource or identifier |
| `InvalidQuantity` | 400 Bad Request | Invalid input |
| `ProductNotFound` | 404 Not Found | Per security and API policy |
| `InsufficientStock` | 409 Conflict or 422 Unprocessable Content | Choose consistently per API semantics |
| `VersionConflict` | 409 Conflict or 412 Precondition Failed | 412 fits conditional requests such as `If-Match` |
| `StorageUnavailable` | 503 Service Unavailable | Retryable according to guidance and idempotency |
| `OperationOutcomeUnknown` | 503 or agreed status code | Client should look up the operation, not retry blindly |
| Programming defect | 500 Internal Server Error | Generic response; details in logs only |

HTTP status codes are an **input adapter decision**, not domain values. The same `InsufficientStock` can be translated by a message consumer into a rejection event or displayed as a message by a CLI. If returning 404 could disclose the existence of a product or order that the caller is unauthorized to view, the adapter must follow the system's authorization and disclosure policies.

Example handler in Spring:

```java
@RestControllerAdvice
public class ApiErrorHandler {
    @ExceptionHandler(StorageUnavailable.class)
    ResponseEntity<ApiError> storageUnavailable(
            StorageUnavailable ex) {
        // Log cause on server; do not return ex.getMessage() to client.
        return ResponseEntity.status(503)
                .body(new ApiError("DEPENDENCY_UNAVAILABLE"));
    }

    @ExceptionHandler(OperationOutcomeUnknown.class)
    ResponseEntity<ApiError> outcomeUnknown(
            OperationOutcomeUnknown ex) {
        return ResponseEntity.status(503)
                .body(new ApiError("OPERATION_OUTCOME_UNKNOWN"));
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> unexpected(Exception ex) {
        // Log stack trace/correlation ID here or in error middleware.
        return ResponseEntity.status(500)
                .body(new ApiError("INTERNAL_ERROR"));
    }

    public record ApiError(String code) {}
}
```

This example only illustrates the error boundary; in a real application, logging should be structured and avoid duplicate logging across layers. The catch-all handler is the **last resort** for unhandled exceptions, not an excuse to catch `Exception` inside every use case. Never expose stack traces, SQL queries, or messages containing sensitive data.

## 8. Retry and Recovery: Act Only When the Error Type Is Known

### 8.1. Business Rejections Are Not Retry Signals

If a customer requests 4 units and only 2 remain, immediately resending the same request will not increase stock. Return `InsufficientStock` and let the caller decide whether to reduce the quantity, pick another product, or wait for replenishment.

A `VersionConflict` may be retried **after reloading fresh state and re-evaluating business rules**, if the contract permits. Never repeat the same stale-version command indefinitely.

### 8.2. Technical Failures Can Be Retried If Transient and Safe

| Error | Retry? | Conditions |
| --- | --- | --- |
| Connection reset before sending request | Possibly | Bounded attempts, backoff, dependency shows signs of recovery |
| Confirmed rolled-back deadlock/serialization failure | Possibly | Retry the entire transaction, not just a mid-transaction SQL statement |
| Rate limit from external service | Possibly | Respect `Retry-After`/policy and bounds |
| Invalid credentials, missing schema | Do not retry repeatedly | Fix configuration/deployment |
| Business result `InsufficientStock` | No | Requires changing input or business state |
| Commit timeout, unknown whether DB committed | Do not retry blindly | Reconcile operation ID/idempotency first |

Retries require **bounds**, exponential backoff with jitter when appropriate, an overall timeout, and a circuit breaker/bulkhead if a dependency can be overloaded. Retries nested across multiple layers can multiply request volume; establish a single clear owner.

### 8.3. Unknown Commit Outcomes Are a Special Case

If a client sends `COMMIT` and loses connection before receiving confirmation, the database may already have committed. A new retry with a different reservation ID could deduct stock a second time.

An appropriate design may include:

- A stable `operationId`/idempotency key per caller request;
- Storing the operation ID and outcome in the same transaction as the inventory update;
- On retry, looking up the already-processed operation before creating a new reservation;
- Providing an endpoint/query to inspect operation status if the client needs reconciliation;
- Clearly distinguishing `NOT_COMMITTED`, `COMMITTED`, and `OUTCOME_UNKNOWN` when evidence supports it.

**Do not assume rollback just because the client timed out.** Likewise, do not assume an idempotency key works automatically if the key and side effect are not recorded and checked atomically.

## 9. How Should Transactions and Business Results Coordinate?

Transaction managers typically roll back when an exception escapes the transaction boundary according to the configured rollback policy. A normally returned business result usually **does not trigger rollback automatically**.

This has two consequences:

1. If the use case checks `InsufficientStock` **before writing data**, returning a normal result is appropriate; there is no write to roll back.
2. If the use case writes partial data and then returns a business rejection, the transaction may commit those writes unless code marks rollback or uses an explicit transaction decision contract.

Incorrect example:

```java
@Transactional
public ReserveStockResult reserve(Command command) {
    auditRepository.recordAttempt(command); // already written
    if (command.quantity() > availableStock()) {
        return new InsufficientStock();
    }
    // Normal return may commit the audit write.
}
```

If an audit record must persist even on rejection, that is a separate business decision requiring clearly defined transaction semantics. If a write is merely part of an operation that must roll back, roll back deliberately. Never assume Spring/JPA rolls back automatically just because a "result is named after an error."

**Principle:** the returned result describes the business outcome; the transaction boundary decides commit/rollback according to contract. The two concepts are related, not interchangeable.

## 10. Testing the Three Error Categories Separately

Tests should prove that each category is represented accurately and never mis-mapped.

The tests below use simple fixtures: `PRODUCT_ID` is a fixed UUID, `fixedIds()` returns a deterministic ID, and a fake repository stores an in-memory `StockItem` copy. Fakes are for sequential unit tests only; they do not replace concurrency integration tests against a real database.

```java
private static final UUID PRODUCT_ID =
        UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");

private static ReservationIdGenerator fixedIds() {
    return () -> UUID.fromString(
            "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb");
}

final class FakeInventoryRepository implements InventoryRepository {
    private StockItem current;
    private final java.util.Set<UUID> reservationIds =
            new java.util.HashSet<>();

    FakeInventoryRepository(StockItem initial) {
        this.current = initial;
    }

    @Override
    public Optional<StockItem> findById(UUID id) {
        if (!current.id().equals(id)) return Optional.empty();
        return Optional.of(StockItem.rehydrate(
                current.id(), current.version(), current.available()));
    }

    @Override
    public InventoryRepository.SaveOutcome saveReservationIfVersionMatches(
            StockItem item, UUID reservationId, long expectedVersion) {
        if (!current.id().equals(item.id())
                || current.version() != expectedVersion) {
            return InventoryRepository.SaveOutcome.VERSION_CONFLICT;
        }
        current = StockItem.rehydrate(
                item.id(), expectedVersion + 1, item.available());
        reservationIds.add(reservationId);
        return InventoryRepository.SaveOutcome.SAVED;
    }

    int available(UUID id) {
        if (!current.id().equals(id)) {
            throw new IllegalArgumentException("UNKNOWN_PRODUCT");
        }
        return current.available();
    }
}
```

### 10.1. Use Case Tests for Business Outcomes

```java
@Test
void insufficientStockIsAnExpectedResult() {
    var repository = new FakeInventoryRepository(
            StockItem.rehydrate(PRODUCT_ID, 3, 2));

    var useCase = new ReserveStock(repository, fixedIds());

    var result = useCase.execute(
            new ReserveStockCommand(PRODUCT_ID, 4));

    assertEquals(
            new ReserveStockResult.InsufficientStock(4, 2),
            result);
    assertEquals(2, repository.available(PRODUCT_ID));
}
```

This test verifies that insufficient stock is a business result and leaves inventory unchanged.

### 10.2. Use Case Tests for Technical Failures

```java
@Test
void storageFailureIsNotConvertedToBusinessRejection() {
    InventoryRepository repository = new InventoryRepository() {
        @Override
        public Optional<StockItem> findById(UUID id) {
            throw new StorageUnavailable(
                    new RuntimeException("connection refused"));
        }

        @Override
        public InventoryRepository.SaveOutcome saveReservationIfVersionMatches(
                StockItem item, UUID reservationId, long version) {
            throw new AssertionError("must not be called");
        }
    };

    var useCase = new ReserveStock(repository, fixedIds());

    assertThrows(
            StorageUnavailable.class,
            () -> useCase.execute(
                    new ReserveStockCommand(PRODUCT_ID, 1)));
}
```

The use case does not pretend a database outage is `ProductNotFound` or `InsufficientStock`.

### 10.3. Testing That Programming Defects Are Not Swallowed

```java
@Test
void programmingDefectIsNotMappedToInsufficientStock() {
    InventoryRepository repository = new InventoryRepository() {
        @Override
        public Optional<StockItem> findById(UUID id) {
            throw new NullPointerException("unexpected internal defect");
        }

        @Override
        public InventoryRepository.SaveOutcome saveReservationIfVersionMatches(
                StockItem item, UUID reservationId, long version) {
            throw new AssertionError("must not be called");
        }
    };

    var useCase = new ReserveStock(repository, fixedIds());

    assertThrows(
            NullPointerException.class,
            () -> useCase.execute(
                    new ReserveStockCommand(PRODUCT_ID, 1)));
}
```

In real tests, Mockito or fake repositories can be used; the key requirement is **never catching a programming defect and returning a business result**.

### 10.4. Adapter and HTTP Boundary Tests

| Layer | Checks |
| --- | --- |
| Domain | Reserve succeeds when stock suffices; returns decision when short; invalid quantity is rejected |
| Application | Each business outcome yields the right result; technical exceptions propagate |
| Persistence adapter | SQL/ORM failures are classified accurately; invalid enum/null is not defaulted |
| Transaction boundary | Commit/rollback; pre-COMMIT errors and commit-outcome-unknown differ |
| HTTP adapter | Results map to proper statuses; technical errors become 503; bugs become generic 500 |
| Retry policy | Retry only retryable transient failures; idempotency prevents duplicate writes |
| Observability | Correlation ID, error category, and metrics present without leaking PII/secrets |

Do not assert only status codes. Verify **side effects**: did the database get written on a business rejection, did a retry deduct stock twice, and did the client receive internal details?

## 11. Logging, Metrics, and Error Information Security

Errors need enough detail for operations without leaking sensitive data.

| Category | Appropriate Telemetry | Avoid |
| --- | --- | --- |
| Business rejection | Counter by outcome code, rejection rate, correlation ID when needed | Stack traces for every invalid user input |
| Technical failure | Dependency, operation, retryability, duration, filtered cause/`SQLState` | Logging tokens, passwords, full payloads/PII |
| Programming defect | Stack trace, build/version, trace ID, severity-based alerts | Turning them into generic business messages in logs |
| Outcome unknown | Operation ID, transaction boundary, reconciliation state | Logging definite "rolled back" without evidence |

There should be **one place responsible for logging unhandled exceptions** to avoid logging the same stack trace multiple times across layers. Lower layers can add context by wrapping exceptions with `cause`, while preserving the original type and semantics.

Clients should receive only stable codes and actionable information, such as `DEPENDENCY_UNAVAILABLE` or `INTERNAL_ERROR`. Technical details belong in access-controlled logs and traces. Never put stack traces, SQL, sensitive table names, connection strings, or personal data in responses.

## 12. Common Handling Mistakes

| Anti-pattern | Consequence | How to Fix |
| --- | --- | --- |
| Throwing exceptions for every business rejection | Normal flow turns into system errors | Return typed results for expected outcomes |
| Catching `Exception` in every use case | Hides bugs and corrupts classification | Catch specific types where recovery action exists |
| Mapping every exception to HTTP 400/409 | Database outages and bugs look like invalid input | Map results and technical exceptions separately |
| Mapping every `DataAccessException` to "not found" | Loses incident signal, misleads callers | Classify in adapter based on cause/evidence |
| Returning `null` to signal multiple errors | Callers do not know the reason | Use `Optional` for presence/absence, results for multiple outcomes |
| Using a single generic `ERROR` result | Callers do not know what to do next | Create stable, sufficient outcome types |
| Automatically retrying every `RuntimeException` | Repeats side effects and amplifies load | Retry transient failures with idempotency and bounds |
| Catching commit errors and reporting rollback | Can create duplicate data when clients retry | Represent unknown outcome and reconcile |
| Assigning a default when mapper sees an unknown enum | Corrupted data becomes fake valid state | Refuse to rehydrate, investigate/migrate |
| Logging exceptions at every layer | Duplicate stack traces, harder root-cause search | Pick a single error boundary responsible for logging |
| Returning stack traces to clients | Leaks internal details | Return generic error code, trace ID |
| Using `java.lang.Error` for business cases | Wrong semantics and runtime behavior | Use results or appropriate application exceptions |

## 13. Triage Checklist Before Handling an Error

When an operation fails, answer in order:

1. **Is this an outcome the use case expects?** If yes, represent it with a typed result and define what the caller should do.
2. **Does it violate the input contract?** If yes, return a validation outcome at the boundary; avoid unnecessary infrastructure calls.
3. **Did a dependency fail to fulfill its contract?** If yes, the adapter classifies the technical failure and preserves `cause`.
4. **Is there evidence of a bug or violated internal invariant?** If yes, let the exception propagate to the error boundary and investigate.
5. **Did any side effects already occur?** Verify transaction state, commit/rollback, and external system state.
6. **Is it safe to retry?** Retry only transient errors with appropriate bounds and idempotency.
7. **What information should the caller receive?** Stable error codes, not stack traces or database details.
8. **Who logs and measures?** One boundary owns logging unhandled errors, and metrics distinguish business rejections from system failures.

## 14. Practice Exercises

**Exercise A — Classification:** An order request yields these situations: negative quantity, product not found, out of stock, database timeout, unknown status enum in the DB, and `NullPointerException` in the mapper. Classify each case and state where it should be handled.

**Exercise B — Result Design:** Extend `ReserveStockResult` for a discontinued product and a version conflict. Decide what data should be returned to callers; avoid putting HTTP statuses or SQL errors into the result.

**Exercise C — Exception Translation:** Write an adapter translating selected connection/query timeout errors into `StorageUnavailable`. Explain why you should not catch every `DataAccessException` and why commit failures may need handling at the transaction boundary.

**Exercise D — Programming Defect:** A use case already checked that quantity is greater than 0, yet the domain receives a negative quantity from another caller. Decide whether this is a business result or a programming defect, and design a test preventing it from turning into `InsufficientStock`.

**Exercise E — Retry:** A database deadlock confirmed rolled back; a timeout occurs after sending `COMMIT`; a 429 response arrives from a partner API. Which cases can be retried, what conditions must hold, and who owns the retry policy?

**Exercise F — HTTP Mapping:** Map `InvalidQuantity`, `InsufficientStock`, `StorageUnavailable`, `OperationOutcomeUnknown`, and programming defects into HTTP responses. Explain why the application layer should not return `ResponseEntity`.

**Exercise G — Transaction:** A use case writes an audit log before detecting insufficient stock and then returns a normal result. Analyze the likelihood of transaction commit and propose how to express rollback if the audit write must not be saved.

### Self-Check Questions

1. Why is "insufficient stock" a business outcome rather than a technical exception by default?
2. When should you use a result type and when should you use an exception?
3. Why should you not catch `Exception` and return a generic result?
4. What is the adapter's responsibility when translating Spring/JPA/SQL errors into application contracts?
5. Does `DataIntegrityViolationException` always mean a business conflict?
6. Why must `NullPointerException` never be turned into `ProductNotFound`?
7. What differs between a timeout before a request and a timeout around `COMMIT`?
8. When is `VersionConflict` an expected outcome?
9. Why does a normally returned business result not automatically roll back a transaction?
10. Who decides whether a business result maps to HTTP 404, 409, or 422?
11. When can a technical failure be retried safely?
12. Why is an idempotency/operation ID needed when the commit outcome is unknown?
13. How should business rejections be logged differently from programming defects?
14. How does `java.lang.Error` differ from application exceptions?
15. Which tests prove that the three error categories are not mis-mapped?

## 15. Conclusion

**Expected business errors, technical failures, and programming defects must be classified by their meaning to the use case.** A business rejection is an expected outcome and should normally be represented by a result type. A technical failure indicates that an adapter or dependency could not fulfill its contract; preserve the root cause, translate framework errors into neutral contracts, and retry only when safe. Programming defects must propagate to the error boundary to be recorded and fixed—never disguised as business outcomes.

In Clean Architecture, the domain protects invariants and makes business decisions; the application defines results/ports and orchestrates use cases; adapters understand drivers/frameworks and translate infrastructure failures; input adapters map outcomes to protocols. When each error category is handled at the right boundary, callers receive accurate information, the system recovers under control, and programming defects are never hidden behind seemingly valid business messages.
