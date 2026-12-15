# Designing Business Exceptions and Translating Errors at System Boundaries

## 1. Goal: Meaningful Errors Without Leaking Implementation Details

In a Java 27 application, errors can come from many sources: a user enters invalid data, a business rule rejects an operation, a database does not respond, an external system times out, or code violates an invariant. These situations **should not be handled with the same message or the same recovery strategy**.

Good exception design must solve three problems:

1. **Classify errors accurately:** a valid request that encounters out-of-stock inventory is different from being unable to connect to the data store.
2. **Preserve context for diagnostics:** retain the technical root cause (*cause*), stable error codes, and required correlation information.
3. **Translate properly at boundaries:** the persistence layer may know about **SQLException**, but the business layer only needs to know the data store is unavailable; the HTTP API returns an appropriate status code and message without exposing passwords, SQL statements, or stack traces.

~~~mermaid
flowchart TD
    A["Client / HTTP request"] --> B["HTTP adapter: parse, authenticate, map errors"]
    B --> C["Application service / domain"]
    C --> D["Port / repository interface"]
    D --> E["Infrastructure adapter: JDBC, HTTP, filesystem"]
    E -->|"SQLException / IOException / timeout"| F["Translate to infrastructure exception"]
    F --> C
    C -->|"BusinessException or typed rejection"| B
    B -->|"HTTP status + public error code"| A
~~~

The core idea is to **translate errors where their full meaning is understood**, rather than letting a technical exception leak straight through every layer. This lesson uses language and standard library APIs current in Java 27; it does not rely on obsolete mechanisms like **finalize()** or require enabling preview features.

## 2. Classifying Errors by Cause and Recoverability

A practical classification:

| Category | Examples | Who should handle it? | Typical response |
|---|---|---|---|
| **Invalid input** | Negative quantity; blank required field | Data-ingress boundary or application | Reject with information to fix the input |
| **Business rejection** | Out of stock, insufficient account balance, state forbids cancellation | Application/domain | Return a business outcome or exception with a stable code |
| **Resource not found** | SKU does not exist according to a valid data store | Application/domain | Return Not Found when contextually appropriate |
| **State conflict** | Stale update version, duplicate transaction identifier | Application/domain | Require re-read/conflict handling per contract |
| **Transient infrastructure failure** | DB unavailable, network timeout | Adapter/infrastructure | May retry if the operation is safe; report service error |
| **Unprocessable infrastructure failure** | Missing configuration, incompatible schema | Adapter/operations | Report technical error; system fix required |
| **Programming/invariant error** | Unexpected null, flawed logic, impossible state | Developer/operator | Log, alert, and fix the bug; do not disguise as a user error |
| **Cancellation/interruption** | Thread interrupted, request canceled | Orchestration/lifecycle | Stop cleanly in a controlled manner, preserving cancellation signal |

A business error is **not synonymous** with an HTTP 500 error, nor is it automatically eligible for retry. For example, if an order lacks sufficient stock, retrying immediately does not create more inventory. Conversely, a timeout from another service might be transient, yet retrying without idempotency can create duplicate transactions.

**Stable error codes matter more than message wording.** Clients can use the code **INSUFFICIENT_STOCK** to render appropriate UI; user-facing wording can vary by language and product.

## 3. The Throwable Hierarchy and Choosing Checked vs. Unchecked

Java organizes throwable objects via **Throwable**:

~~~text
Throwable
├── Error
│   └── Severe JVM/environment errors
└── Exception
    ├── IOException, SQLException, InterruptedException, ...
    └── RuntimeException
        ├── IllegalArgumentException
        ├── IllegalStateException
        └── Custom application exceptions
~~~

Rules worth remembering:

- **Checked exceptions** are `Exception` subclasses outside `RuntimeException`; methods must catch them or declare **throws**. Examples include **IOException**, **SQLException**, and **InterruptedException**.
- **Unchecked exceptions** are `RuntimeException` and `Error`; Java does not require declaring them in **throws**.
- **Error** usually denotes severe problems that business logic is not designed to recover from. Do not catch **Throwable** or **Error** merely to turn every failure into a "success" or 500 response.
- **throw** initiates an abrupt exit flow; **throws** describes checked exceptions a method may allow to propagate.

There is no absolute rule that "every business exception must be checked" or "every exception must be unchecked." Choose according to contract and architecture:

| Situation | Usually appropriate choice |
|---|---|
| Caller has responsibility and ability to handle an expected situation | Typed result or checked exception depending on the API |
| Invariant/precondition violation where execution cannot continue | `RuntimeException` with a business code or `IllegalArgumentException` |
| Standard I/O API already declares checked exceptions | Respect or translate at the appropriate boundary |
| Infrastructure failure that must not leak into the domain | Infrastructure-specific `RuntimeException` with **cause** |
| JVM error or severe bug | Do not mask it; monitor and fix the root cause |

**Exceptions are not a substitute for every conditional branch.** For expected outcomes that happen routinely, an explicit result type can be easier to work with.

## 4. Distinguishing Business Rejections from Technical Failures

Suppose business logic checks item quantity before confirming an order:

- **SKU does not exist:** a business outcome; can report **ITEM_NOT_FOUND**.
- **SKU exists but quantity is insufficient:** a business rejection; can report **INSUFFICIENT_STOCK**.
- **Database is unreachable:** stock availability is unknown; this is an infrastructure failure and **must not be turned into "out of stock"**.
- **Code reads a null value violating its contract:** programming/invariant bug; do not turn it into "invalid input" if the client sent valid data.

The key distinction: a business outcome implies **data was reliably read or verified**. When the data source is unavailable, the business layer cannot guess resource state.

Some systems use exceptions for business rejections, while others use result types such as a **sealed interface**. Both are valid choices as long as contracts are clear and handling across layers is consistent.

## 5. Stable Business Error Codes and Specialized Exceptions

You can define an enum to identify business errors alongside a `RuntimeException` holding the code. The snippet below illustrates a component that can be placed in its own file according to project structure:

~~~java
enum BusinessErrorCode {
    INVALID_QUANTITY,
    ITEM_NOT_FOUND,
    INSUFFICIENT_STOCK,
    ORDER_ALREADY_COMPLETED
}

final class BusinessException extends RuntimeException {
    private final BusinessErrorCode code;

    BusinessException(BusinessErrorCode code, String diagnosticMessage) {
        super(diagnosticMessage);
        this.code = java.util.Objects.requireNonNull(code, "code");
    }

    BusinessErrorCode code() {
        return code;
    }
}
~~~

Application usage:

~~~java
static void checkQuantity(int quantity) {
    if (quantity <= 0) {
        throw new BusinessException(
            BusinessErrorCode.INVALID_QUANTITY,
            "quantity must be positive"
        );
    }
}
~~~

**BusinessErrorCode** is the value the system inspects when handling the error; **diagnosticMessage** is information intended for developers and operators. Clients should not depend on the phrasing of **getMessage()**, nor should diagnostic messages be exposed externally by default.

A good error-code design should:

1. Have stable, business-meaningful names.
2. Avoid encoding framework, driver, or display-language details.
3. Document when each code occurs and how to handle it.
4. Map to retry policies, severity levels, or protocol responses at the appropriate layer.
5. Avoid using a vague code like **UNKNOWN_ERROR** for expected violations.

You do not need a separate `Exception` subclass for **every** error code. When errors share handling rules, a single class with an enum code is usually simpler. Create subclasses when catch behavior or semantics genuinely differ, such as infrastructure exceptions with distinct handling policies.

## 6. When to Use a Result Type Instead of Throwing an Exception?

If "credit not granted" is a normal outcome of an evaluation, a closed return type can express it more clearly than an exception:

~~~java
sealed interface CreditDecision
        permits Approved, Rejected {
}

record Approved(String approvalId) implements CreditDecision {
}

record Rejected(String reasonCode) implements CreditDecision {
}

static CreditDecision evaluate(int score) {
    return score >= 650
        ? new Approved("approval-demo")
        : new Rejected("SCORE_TOO_LOW");
}

static String describe(CreditDecision decision) {
    return switch (decision) {
        case Approved(var id) -> "Approved: " + id;
        case Rejected(var code) -> "Rejected: " + code;
    };
}
~~~

In Java 27, sealed types, records, record patterns, and pattern switches are all standardized features. This pattern **forces callers to consider all variants** when compiling a `switch` expression over a sealed hierarchy.

One selection guide:

| Context | Recommended design |
|---|---|
| "Approved/rejected" outcome is normal and caller must handle it | **Result/Decision type** |
| Precondition violated and the call cannot proceed | **BusinessException** with code |
| I/O operation encounters a failure | **IOException** or an appropriate adapter exception |
| Client needs to know which outcomes are retryable | Dedicated code and retry policy, not inferred solely from exception type |

Do not use exceptions to control loops or replace simple **if** branches on hot, routine paths. Exceptions remain the right tool for abnormal conditions and propagating failures across multiple call frames.

## 7. Validating Data at the Right Boundary

Validate errors belonging to each layer's responsibility:

- **Transport layer:** Is the JSON or payload well-formed? Do fields have valid types? Does payload size exceed limits?
- **Application layer:** Does the request include all required information, identifiers, and parameters?
- **Domain layer:** Does the request violate business invariants and state rules?
- **Infrastructure layer:** Do connections, permissions, or stored data satisfy the contract?

Example record enforcing invariants at construction time:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record PurchaseCommand(String sku, int quantity, BigDecimal unitPrice) {
    PurchaseCommand {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku cannot be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
    }
}
~~~

At the HTTP boundary, suitable formatting/validation errors can be mapped to 400. However, **do not blindly catch every `IllegalArgumentException` from any layer and return HTTP 400**: an `IllegalArgumentException` raised inside an internal library could well be a bug.

A more reliable approach is to **convert external validation errors into explicit API codes where parsing/validation occurs**, while domain exceptions use dedicated business codes. That prevents turning programming bugs into client errors.

## 8. Ports and Adapters: Where Should Infrastructure Errors Be Translated?

In layered/hexagonal architecture, a domain service may depend on a **port**:

~~~java
import java.util.Optional;

record Stock(String sku, int available) {}

interface StockRepository {
    Optional<Stock> findBySku(String sku);
}
~~~

The contract here is unambiguous:

- **Optional.empty()**: query succeeded, and the SKU is absent from the data source.
- **Optional.of(stock)**: query succeeded and data exists.
- **InfrastructureException**: the query could not be completed reliably due to an infrastructure failure.

Example adapter exception:

~~~java
final class InfrastructureException extends RuntimeException {
    private final String operation;

    InfrastructureException(
            String operation,
            String diagnosticMessage,
            Throwable cause) {
        super(diagnosticMessage, cause);
        this.operation =
            java.util.Objects.requireNonNull(operation, "operation");
    }

    String operation() {
        return operation;
    }
}
~~~

Do not let the business layer depend directly on **SQLException**, **SQLState**, table names, or SQL queries when those details belong to the adapter. The domain service only needs to know that the operation could not be carried out. Technical details remain preserved in **cause** for diagnostics.

## 9. Translating SQLException into a Meaningful Error in a JDBC Adapter

A JDBC adapter can handle SQL exceptions right beside the query:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

final class JdbcStockRepository implements StockRepository {
    private final DataSource dataSource;

    JdbcStockRepository(DataSource dataSource) {
        this.dataSource =
            java.util.Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public Optional<Stock> findBySku(String sku) {
        String sql =
            "SELECT sku, available FROM stock WHERE sku = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setString(1, sku);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Stock(
                    rows.getString("sku"),
                    rows.getInt("available")
                ));
            }

        } catch (SQLException cause) {
            throw new InfrastructureException(
                "stock.findBySku",
                "Stock lookup failed",
                cause
            );
        }
    }
}
~~~

**try-with-resources** closes **ResultSet**, **PreparedStatement**, and **Connection** in reverse order, even when an operation fails. Resources that were initialized are closed, and any exception from **close()** may appear as a suppressed exception.

Do not catch **SQLException** and return **Optional.empty()**. That conflates "record not found" with "unable to query", causing the system to make wrong business decisions.

Depending on the adapter contract, you can classify further by `SQLState`, **SQLTransientException**, **SQLRecoverableException**, or unique-constraint violations. Classification must consider the driver, specific database, and operation idempotency; not every `SQLException` is retryable.

## 10. Do Not Translate Errors Too Early or Too Many Times

A technical error typically follows this chain:

~~~text
SQLException
  -> InfrastructureException(cause = SQLException)
  -> application service propagates
  -> HTTP adapter maps to 503
~~~

This path makes sense because each layer handles only what it understands. Approaches to avoid:

~~~java
// Wrong: silently turns a query error into empty data.
// catch (SQLException ex) {
//     return Optional.empty();
// }

// Wrong: drops the original cause.
// catch (SQLException ex) {
//     throw new RuntimeException("Database failed");
// }

// Wrong: translates every persistence failure into a "not found" error.
// catch (InfrastructureException ex) {
//     throw new BusinessException(ITEM_NOT_FOUND, "Not found");
// }
~~~

If you need to add context while translating an error, construct an exception with **cause**:

~~~java
throw new InfrastructureException(
    "invoice.save",
    "Could not persist invoice",
    originalSQLException
);
~~~

**One layer – one responsibility principle:**

- Persistence adapters understand SQL/network errors and translate them into infrastructure errors.
- The domain understands business rejection rules and emits corresponding codes.
- The transport boundary understands HTTP/JSON/gRPC and decides status codes or error envelopes.
- Logging/observability preserves cause chains, trace IDs, and safe metadata.

Do not catch and re-throw as a generic `RuntimeException` at every layer, as doing so creates pointless wrapper layers and obscures error meaning.

## 11. Mapping Errors to HTTP at the Outer Boundary

The domain should not know about **HTTP 404, 409, 422, or 503**. Mapping belongs to the HTTP adapter/controller. A guiding table might look like:

| Situation | Business/technical code | Commonly appropriate HTTP status |
|---|---|---|
| JSON body cannot be parsed or lacks contract-required fields | INVALID_REQUEST | 400 Bad Request |
| Resource does not exist and caller is permitted to know | ITEM_NOT_FOUND | 404 Not Found |
| Syntactically valid data violates a domain rule | BUSINESS_RULE_VIOLATION | 422 Unprocessable Content, or 409 for state conflict |
| Stale object version; operation conflicts with current state | VERSION_CONFLICT | 409 Conflict |
| Infrastructure dependency temporarily unavailable | DEPENDENCY_UNAVAILABLE | 503 Service Unavailable |
| System encounters an unexpected programming error | INTERNAL_ERROR | 500 Internal Server Error |
| Caller exceeds request rate limit | RATE_LIMITED | 429 Too Many Requests |

This is an example policy, **not a fixed mapping law**. HTTP status also depends on endpoint semantics, security, authorization model, API contracts, and external system requirements. For instance, in some security designs, hiding whether a resource exists may make 404 more appropriate than 403. Authentication/authorization codes should be decided by a dedicated security layer.

Example of a framework-independent response structure:

~~~java
record PublicError(String code, String message, String requestId) {}

record HttpFailure(int status, PublicError body) {}
~~~

Minimal fields that should remain stable: **code** for machine handling, **message** safe to display, and **requestId** or trace ID to aid tracing. For HTTP APIs, a standard Problem Details format chosen by the system can be used; there is no need to force domain exceptions to carry JSON structure.

## 12. Public Messages Differ from Diagnostic Information

A technical exception can contain sensitive details:

~~~text
Connection to jdbc:postgresql://internal-db:5432/orders failed
SQL: SELECT ... WHERE email = ...
Caused by: authentication/connection configuration
~~~

**Do not return** **exception.getMessage()**, stack traces, SQL statements, connection strings, or token details directly to clients. At the HTTP boundary, use predefined codes and messages:

~~~java
static String publicMessage(BusinessErrorCode code) {
    return switch (code) {
        case INVALID_QUANTITY -> "Quantity must be greater than 0";
        case ITEM_NOT_FOUND -> "Item not found";
        case INSUFFICIENT_STOCK -> "Insufficient stock";
        case ORDER_ALREADY_COMPLETED ->
            "Order already completed and cannot be modified";
    };
}
~~~

Client-facing messages may need localization, whereas **error codes should stay stable** across languages. Never use diagnostic messages as identifiers to drive program control flow: string matching breaks easily when wording changes.

When logging exceptions server-side, also consider personal data, request bodies, secret keys, and account details. Preserving the cause chain aids diagnostics, yet that does not mean every detail is permitted in every logging system.

## 13. Preserving the Cause Chain When Translating Errors

When an exception is created to provide new semantics to the calling layer, keep the original exception in the **cause** field.

~~~java
import java.io.IOException;

static String loadConfiguration(java.nio.file.Path file) {
    try {
        return java.nio.file.Files.readString(file);
    } catch (IOException cause) {
        throw new InfrastructureException(
            "configuration.load",
            "Could not read configuration file",
            cause
        );
    }
}
~~~

An outer layer can inspect it:

~~~java
try {
    loadConfiguration(java.nio.file.Path.of("app.conf"));
} catch (InfrastructureException failure) {
    System.err.println(failure.operation());
    System.err.println(failure.getCause().getClass().getSimpleName());
}
~~~

Benefits of the cause chain:

- Still identifies whether the error originated from I/O, JDBC, or another library.
- Preserves the stack trace where the failure occurred.
- Lets observability tools correlate application-level exceptions with deeper causes.

Do not use **getCause()** to make business decisions based on an inner exception's message string. If callers need to know whether a failure is transient or permanent, expose classified metadata at the adapter—such as a code or retry policy—instead of forcing the domain to understand JDBC exceptions.

## 14. Try-with-resources and Resource Lifecycle

Exceptions frequently occur right when resources need closing: streams, readers, file channels, JDBC connections, statements, or result sets. Java provides **try-with-resources** for objects implementing **AutoCloseable**:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String firstLine(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
~~~

The compiler ensures resource-closing logic matches the try-with-resources scope, even if the block body throws an exception or returns. You do not need to write a manual **finally** block for ordinary resource closing.

When using multiple resources:

~~~java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

Resources are closed in **reverse order of declaration**. Only resources that initialized successfully are closed. This matters if opening the second resource fails: the first resource must still be released.

Define resource ownership clearly. For example, a method creating an `InputStream` and transferring ownership to the caller must document who closes it; it must not close the stream before the caller has a chance to read.

## 15. Suppressed Exceptions: Close Errors Do Not Mask Primary Errors

When both the `try` body and **close()** throw exceptions, Java keeps the exception from the `try` body as the primary exception and attaches the exception thrown during `close` to the **suppressed exceptions** list.

Standalone example:

~~~java
final class FailingResource implements AutoCloseable {
    @Override
    public void close() {
        throw new IllegalStateException("close failed");
    }
}

static void demonstrateSuppressed() {
    try (FailingResource ignored = new FailingResource()) {
        throw new IllegalStateException("processing failed");
    }
}
~~~

Inspecting the result:

~~~java
try {
    demonstrateSuppressed();
} catch (IllegalStateException failure) {
    System.out.println(failure.getMessage()); // processing failed

    for (Throwable suppressed : failure.getSuppressed()) {
        System.out.println(suppressed.getMessage()); // close failed
    }
}
~~~

Never confuse **cause** with **suppressed**:

- **Cause:** technical root cause attached when translating an error into another exception.
- **Suppressed:** errors occurring during resource cleanup or explicitly attached to preserve secondary failures.

Good logging systems normally display both cause and suppressed exceptions, aiding investigation of both processing and cleanup failures. Avoid writing `finally` blocks whose `throw` statement **masks the primary exception**.

## 16. Why Not Return or Throw Arbitrarily Inside finally?

Java guarantees **finally** executes when exiting `try` under normal execution conditions, yet a **return** or **throw** inside `finally` can replace the result or exception currently propagating:

~~~java
// Do not use:
static int misleading() {
    try {
        throw new IllegalStateException("primary failure");
    } finally {
        return 42; // Hides the error from try!
    }
}
~~~

The snippet above illustrates an anti-pattern, not a recommended resource-handling technique. For `AutoCloseable` resources, use try-with-resources instead of closing manually and complicating exception flow.

**Do not swallow exceptions** with an empty catch:

~~~java
// Do not use:
// catch (Exception ignored) {}
~~~

If an error is genuinely safe to ignore, document the reason in code, narrow the catch to the exact expected exception type, and decide whether a metric or observability signal is needed. For unexpected infrastructure errors, "continuing as if nothing happened" usually produces inconsistent data.

## 17. Handling InterruptedException and Cancellation Signals

**InterruptedException** is not just a routine I/O error: it signals that the thread has been asked to interrupt while waiting. When catching `InterruptedException` without propagating it as a checked exception, **restore the interrupted status** so orchestrating layers can detect the cancellation request:

~~~java
static void awaitBriefly() {
    try {
        Thread.sleep(200);
    } catch (InterruptedException cause) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
            "Operation interrupted", cause
        );
    }
}
~~~

If the method can declare **throws InterruptedException** and the caller is responsible for handling it, letting the exception propagate is usually better. When you do catch and translate it into unchecked, be sure to preserve the interrupt signal.

**Do not do the following:**

- Catch `InterruptedException`, ignore it, and continue long-running work.
- Retry indefinitely without checking whether the thread has been canceled.
- Turn every interruption into "transient service failure, please retry", because that works against the caller's cancellation request.

**CancellationException** is typically a task/future cancellation signal and must be handled differently from "out of stock". The system should clearly identify who initiated cancellation and how far state has been persisted.

## 18. Asynchronous Errors and CompletableFuture

When working asynchronously with **CompletableFuture**, exceptions may be wrapped in **CompletionException** or **ExecutionException** depending on how the result is retrieved.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

CompletableFuture<String> work =
    CompletableFuture.supplyAsync(() -> {
        throw new IllegalStateException("Remote call failed");
    });

try {
    work.join();
} catch (CompletionException failure) {
    Throwable cause = failure.getCause();
    System.out.println(cause.getClass().getSimpleName());
}
~~~

- **join()** may throw `CompletionException` when a task fails, or `CancellationException` when canceled.
- **get()** under the `Future` contract may throw **ExecutionException** and **InterruptedException** (along with several other error types).
- Callbacks like **exceptionally(...)** or **handle(...)** can turn an error into a success value; do so only when a semantically valid fallback actually exists.

Dangerous fallback example:

~~~java
// Do not use if an empty list means "no products":
// return remoteStockFuture.exceptionally(error -> List.of());
~~~

Turning a failed DB request into an empty list can mislead the service into falsely reporting "no products". If a fallback is allowed, represent it with explicit service-quality data—such as a **stale cache result** with metadata—or an exception for upper layers to decide.

When unwrapping asynchronous errors, do not discard full context or assume **getCause()** is always non-null. Classify at a boundary that understands the semantics, and preserve the original cause for logging/diagnostics.

## 19. Retries, Timeouts, and Idempotency Do Not Come for Free

An infrastructure exception may be marked *potentially retryable*, yet **retrying is safe only if the operation tolerates repeated execution**.

Examples:

- A side-effect-free **GET** lookup may be suitable for retrying with controlled timeouts and retry budgets.
- **Sending an email** could send twice if the first request succeeded but the response was lost.
- **Recording a payment** can duplicate a transaction without an idempotency key or deduplication contract.
- **Deducting inventory** must remain consistent even if a client retries after a timeout.

Handling rules:

1. Classify recoverable vs. permanent errors based on adapter semantics.
2. Configure maximum attempts, overall timeout, and reasonable **backoff**; consider jitter when many clients retry concurrently.
3. Verify idempotency and transaction state before automatically retrying write operations.
4. Respect cancellation/interruption and the request's time budget.
5. For expected business errors such as **INSUFFICIENT_STOCK**, normally do not retry mechanically.
6. Record retry/failure metrics while avoiding unbounded duplicate logs.

Not every **SQLTransientException** permits retrying every operation, nor does a generic **SQLException** carry enough information about the outcome of a statement already sent to the DB.

## 20. Transactions and Partially Mutated State

A sequence of side-effecting operations can fail midway:

~~~text
Validate order
    ↓
Reserve stock        (succeeded)
    ↓
Charge payment       (timed out)
    ↓
Send notification    (not executed)
~~~

Wrapping the whole sequence in **try/catch** does not automatically create a transaction across multiple systems. A payment timeout also **does not prove the payment did not happen**: the response may have been lost after the receiver processed it.

For workflows requiring consistency:

- Within a single DB, use transactions according to datasource capabilities and appropriate rollback policies.
- Across multiple services, design **idempotency**, **outbox**, workflow state, or **compensation** mechanisms as needed.
- Determine precisely which steps can be retried and which must re-read state.
- Do not report success before confirming required business guarantees.
- Never let exception translation strip metadata needed for recovery.

A **BusinessException** thrown after writing data does not automatically undo those writes. Transactions and resource lifecycles must be designed independently of `throw` statements.

## 21. Logging, Tracing, and Alerting at the Right Level

A sound error-observability policy:

| Place | What to do | What to avoid |
|---|---|---|
| **Repository adapter** | Add operation name and cause when translating exceptions | Logging the full stack and rethrowing on every call |
| **Domain service** | Throw meaningful business codes, uphold invariants | Logging routine business rejections as severe infrastructure incidents |
| **HTTP boundary** | Map HTTP status, log unexpected exceptions once, attach request ID | Returning stack traces or SQL to the client |
| **Observability** | Count errors by code/status/operation and track retry rates | Using email, tokens, or raw payloads as metric labels |
| **Operations** | Alert on SLOs, error rates, and impact severity | Alerting on every valid validation exception |

**"Log once at the boundary"** is a generally useful guideline, not a rigid rule for every architecture: an adapter may emit a valuable technical event of its own, but avoid duplicating the exact same stack trace at every layer. With structured logging, include fields such as **errorCode**, **operation**, **requestId**, and status code; do not rely solely on message text.

Always separate **public client messages** from **internal operational diagnostics**, along with proper retention and sensitive-data masking policies.

## 22. Standalone Runnable Example: Business Errors and HTTP Boundary

The following example uses purely standard Java with no framework dependencies. It simulates an inventory-check application; in a real system, the port would be implemented by a JDBC/HTTP adapter instead of an in-memory `Map`.

Save as **BusinessErrorBoundaryDemo.java**:

~~~java
import java.io.IOException;
import java.util.Map;
import java.util.Objects;

public class BusinessErrorBoundaryDemo {
    enum Code {
        INVALID_REQUEST,
        ITEM_NOT_FOUND,
        INSUFFICIENT_STOCK
    }

    static final class BusinessException extends RuntimeException {
        private final Code code;

        BusinessException(Code code, String diagnosticMessage) {
            super(diagnosticMessage);
            this.code = Objects.requireNonNull(code);
        }

        Code code() {
            return code;
        }
    }

    static final class StorageFailure extends RuntimeException {
        StorageFailure(String operation, Throwable cause) {
            super("Storage operation failed: " + operation, cause);
        }
    }

    record CheckStock(String sku, int quantity) {}
    record Availability(String sku, int available) {}

    record ApiReply(int status, String code, String message) {}

    interface StockPort {
        Availability find(String sku);
    }

    static final class InMemoryStockPort implements StockPort {
        private final Map<String, Integer> stock =
            Map.of("PEN", 5, "BOOK", 2);

        @Override
        public Availability find(String sku) {
            if ("DOWN".equals(sku)) {
                throw new StorageFailure(
                    "stock.find",
                    new IOException("simulated connection failure")
                );
            }

            Integer quantity = stock.get(sku);
            return quantity == null
                ? null
                : new Availability(sku, quantity);
        }
    }

    static final class StockService {
        private final StockPort stockPort;

        StockService(StockPort stockPort) {
            this.stockPort = Objects.requireNonNull(stockPort);
        }

        String check(CheckStock request) {
            if (request == null
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new BusinessException(
                    Code.INVALID_REQUEST,
                    "Invalid request parameters"
                );
            }

            Availability current = stockPort.find(request.sku());

            if (current == null) {
                throw new BusinessException(
                    Code.ITEM_NOT_FOUND,
                    "Unknown SKU: " + request.sku()
                );
            }

            if (current.available() < request.quantity()) {
                throw new BusinessException(
                    Code.INSUFFICIENT_STOCK,
                    "Available=" + current.available()
                );
            }

            return "Available: " + request.sku();
        }
    }

    static ApiReply handle(CheckStock request, StockService service) {
        try {
            return new ApiReply(200, "OK", service.check(request));

        } catch (BusinessException failure) {
            return switch (failure.code()) {
                case INVALID_REQUEST ->
                    new ApiReply(400, "INVALID_REQUEST",
                        "Invalid request parameters");
                case ITEM_NOT_FOUND ->
                    new ApiReply(404, "ITEM_NOT_FOUND",
                        "Item not found");
                case INSUFFICIENT_STOCK ->
                    new ApiReply(409, "INSUFFICIENT_STOCK",
                        "Insufficient stock");
            };

        } catch (StorageFailure failure) {
            // In a real app: log internally with cause, requestId,
            // operation; never expose IOException to the client.
            return new ApiReply(503, "DEPENDENCY_UNAVAILABLE",
                "Service temporarily unavailable");

        } catch (RuntimeException unexpected) {
            // Outermost boundary: record unexpected failure for investigation.
            return new ApiReply(500, "INTERNAL_ERROR",
                "System encountered an error");
        }
    }

    public static void main(String[] args) {
        StockService service = new StockService(new InMemoryStockPort());

        System.out.println(handle(new CheckStock("PEN", 2), service));
        System.out.println(handle(new CheckStock("PEN", 99), service));
        System.out.println(handle(new CheckStock("UNKNOWN", 1), service));
        System.out.println(handle(new CheckStock("PEN", 0), service));
        System.out.println(handle(new CheckStock("DOWN", 1), service));
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac -encoding UTF-8 BusinessErrorBoundaryDemo.java
java BusinessErrorBoundaryDemo
~~~

Expected output:

~~~text
ApiReply[status=200, code=OK, message=Available: PEN]
ApiReply[status=409, code=INSUFFICIENT_STOCK, message=Insufficient stock]
ApiReply[status=404, code=ITEM_NOT_FOUND, message=Item not found]
ApiReply[status=400, code=INVALID_REQUEST, message=Invalid request parameters]
ApiReply[status=503, code=DEPENDENCY_UNAVAILABLE, message=Service temporarily unavailable]
~~~

Key takeaways:

- **StockService** distinguishes not found from insufficient stock.
- **StorageFailure** carries the simulated `IOException` as its **cause**, yet the outer layer returns only a safe message.
- **handle** translates exceptions into HTTP statuses at the boundary, keeping the domain free of HTTP dependencies.
- The final **catch RuntimeException** acts as a safeguard for unexpected errors, not a replacement for real logging and monitoring.
- The demo only **checks availability** and does not reserve stock: reading inventory and confirming/placing an order are separate operations requiring transactions or proper concurrency control in real systems.

In production code, `StockPort` should generally return **Optional<Availability>** instead of `null` to express "not found". The example uses `null` in the simulated adapter to keep the demo brief; do not adopt that as a standard repository contract.

## 23. Testing Contracts and Error Mapping

Do not test only the happy path. A valuable test suite must verify **error codes, status codes, public messages, and cause preservation**.

Example testing the demo logic with explicit assertions:

~~~java
static void verifyBoundary() {
    var service = new BusinessErrorBoundaryDemo.StockService(
        new BusinessErrorBoundaryDemo.InMemoryStockPort()
    );

    var insufficient = BusinessErrorBoundaryDemo.handle(
        new BusinessErrorBoundaryDemo.CheckStock("PEN", 50),
        service
    );

    if (insufficient.status() != 409
            || !"INSUFFICIENT_STOCK".equals(insufficient.code())) {
        throw new AssertionError("Expected stock conflict");
    }

    var unavailable = BusinessErrorBoundaryDemo.handle(
        new BusinessErrorBoundaryDemo.CheckStock("DOWN", 1),
        service
    );

    if (unavailable.status() != 503
            || unavailable.message().contains("connection")) {
        throw new AssertionError("Unexpected infrastructure response");
    }
}
~~~

This example illustrates the technique; it can be placed as a test method inside the class or moved into a project unit test suite. Real tests should additionally cover:

1. `null` values, blank strings, and negative or zero quantities.
2. Non-existent SKU vs. unreachable adapter.
3. Valid data that violates business rules.
4. Technical exceptions preserving **cause** and **suppressed** on close failures.
5. No leaking of connection details, tokens, SQL queries, or stack traces in responses.
6. Retry and cancellation policies matching contract.
7. Concurrent requests when business logic mutates shared data.
8. Avoiding duplicate log floods or unbounded metric label cardinality.

For real repositories, write *contract tests* for the port: **Optional.empty()** means only "not found", whereas connection failures must become infrastructure errors. This prevents a new adapter from accidentally swallowing JDBC errors into fake empty results.

## 24. Common Anti-Patterns

| Anti-pattern | Harm | Replacement |
|---|---|---|
| **catch (Exception e) { return null; }** | Masks errors, causes NPEs far from the root cause | Catch only expected errors and return clear result types |
| Catching `SQLException` and throwing `BusinessException ITEM_NOT_FOUND` | Confuses "not found" with "cannot read" | Translate into an infrastructure error with cause |
| Throwing `RuntimeException` without preserving cause | Loses error origin, complicates investigation | Use a constructor taking cause |
| Returning `exception.getMessage()` over HTTP | Leaks SQL, file paths, tokens, internal details | Controlled public error codes and messages |
| Catching every `IllegalArgumentException` as HTTP 400 | Disguises programming bugs as client errors | Boundary validation with dedicated error codes |
| Catching `Throwable` or `Error` to keep running | Hides critical errors beyond recovery scope | Handle only defined system error types |
| Logging full stack traces at every layer | Duplicate records, higher cost, harder tracing | Clear logging strategy at the appropriate boundary |
| `return`/`throw` inside `finally` | Masks prior exceptions | Use `try-with-resources` |
| Ignoring suppressed exceptions | Loses resource-closing errors | Preserve stack/cause/suppressed in logging |
| Ignoring `InterruptedException` | Defeats cancellation requests | Propagate or restore interrupt status |
| Retrying all timeouts on write operations | Can cause duplicate transactions | Idempotency keys, workflow state, and retry budgets |
| Using one exception for every business branch | Client cannot distinguish recovery actions | Stable error codes or typed results |
| Turning external service failures into an empty list | Produces false yet seemingly valid results | Use failure results or fallbacks with explicit metadata |
| Letting the domain throw HTTP-specific exceptions | Couples domain to transport | Map status codes in the HTTP adapter |

## 25. Error Design Checklist for Java 27 Services

- [ ] Distinguish validation errors, business rejections, missing data, conflicts, infrastructure failures, and bugs.
- [ ] Provide stable error codes for cases clients must handle.
- [ ] Consider typed results when rejection is an ordinary business outcome.
- [ ] Never use exception messages as a machine-readable contract.
- [ ] Translate infrastructure errors in adapters with adequate technical context.
- [ ] Preserve `cause` when wrapping exceptions and never accidentally drop suppressed exceptions.
- [ ] Never return sensitive data or stack traces in HTTP responses.
- [ ] Avoid overly broad catches at every layer; map only expected errors and have a fallback at the outermost boundary.
- [ ] Use `try-with-resources` for `AutoCloseable`, defining ownership and closing order.
- [ ] Never use `return`/`throw` in `finally` to drop an earlier exception.
- [ ] Respect `InterruptedException` and cancellation requests.
- [ ] Bound retries and apply them only when idempotent/safe semantics hold.
- [ ] Distinguish timeouts from certainty that an operation did not occur.
- [ ] Have transaction and compensation strategies for multi-step side-effecting operations.
- [ ] Include adequate context in logs/metrics/traces without duplicating events or exposing sensitive data.
- [ ] Test contracts at persistence, application, and transport boundaries.
- [ ] Do not treat HTTP 400/404/409/422/503 as automatic mappings for every domain.
- [ ] Keep error rules consistent across real implementations, mocks, and test doubles.

**Conclusion:** Exception design in Java 27 is not merely choosing between checked and unchecked exceptions. The essence lies in **error semantics, responsibility ownership, and translation boundaries**. The domain must clearly express reasons for rejection; adapters preserve technical failure details without leaking implementation internals; transport translates them into clear, safe responses. Combined with `try-with-resources`, cause chains, suppressed exceptions, cancellation, and retry/idempotency policies, a system can fail in ways that are understandable, diagnosable, and reliable.

## References

- [Java Language Specification 27 — Chapter 11: Exceptions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-11.html): exception classification, checked/unchecked, exception handling.
- [Java SE 27 — Throwable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html): cause, suppressed exceptions, stack trace.
- [Java SE 27 — AutoCloseable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html): resource contract and `close()`.
- [Java SE 27 — SQLException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html): SQLState codes, JDBC error cause chains.
- [Java SE 27 — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): exceptional completion and asynchronous error handling.
- [Java SE 27 — InterruptedException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/InterruptedException.html): interruption and task lifecycle.
- [Java SE 27 — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): I/O APIs and using `try-with-resources`.
