# Preserving the Cause and Context of Storage Errors

When a data persistence operation fails, what matters is not just a message saying "database error". Operators and developers also need to know **which operation failed, what error the DBMS/driver reported, which transaction it occurred in, how far the impact went, and whether it is safe to retry**. If a Java application wraps exceptions poorly, swallows errors during rollback, or returns a generic message that loses the root cause, diagnosing incidents can become nearly impossible.

For instance, two requests both return HTTP 500 yet require completely different handling:

- One request hits `SQLSTATE 23505` due to writing a duplicate unique key: this could be a business conflict or an operation that was already processed.
- Another request hits `SQLSTATE 40P01` due to a deadlock: the **entire transaction** can be retried under a bounded policy.
- A third request loses the connection while waiting for the `COMMIT` response: it is **unknown** whether the DB committed or not; blind retry can create duplicate data.

If all of them get turned into `throw new RuntimeException("Save failed")`, the application has thrown away the evidence needed to tell these situations apart.

This lesson belongs to the **Errors and Retries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, connecting exception handling with Java persistence boundaries, transactions, isolation, concurrency control, security, and operations. The focus is on preserving the **causal chain** and **structured context**, while permitting retries only when the semantics and operation state are clearly known.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish error messages, root causes, wrapper exceptions, suppressed exceptions, and business context.
2. Preserve `Throwable.getCause()`, `getSuppressed()`, and the `SQLException.getNextException()` chain when translating errors across Java layers.
3. Retain SQLSTATE, vendor error code, operation name, transaction boundary, retry attempt count, and correlation/trace ID without leaking secrets.
4. Decide which layer should translate `SQLException` into a persistence error or business error, and which layer should log.
5. Prevent rollback/close/connection-reset errors from masking the original failure.
6. Distinguish retryable errors, non-retryable data errors, and cases where the `COMMIT` outcome is uncertain.
7. Diagnose failures using structured logging/tracing, keeping evidence intact for operations and testing.

## 2. A Storage Error Has Multiple Causal Layers

Consider an API to confirm an order:

~~~text
HTTP POST /orders/{id}/confirm
        |
        v
OrderService.confirm(orderId)
        |
        v
OrderRepository.updateState(...)
        |
        v
JDBC PreparedStatement.executeUpdate()
        |
        v
Database: unique constraint / deadlock / timeout / connection failure
~~~

At each layer, the same incident can be described from a different perspective:

- **DBMS** detects a constraint violation, lock contention, or connection failure.
- **JDBC driver** translates protocol signals into `SQLException` and attributes such as SQLSTATE and vendor error code.
- **Repository** knows which operation the statement belongs to, such as `confirmOrder`.
- **Service** knows the business rules, transaction boundaries, and whether a retry is safe.
- **API** knows how to return an HTTP status and a safe message to the client, without exposing SQL or stack traces.

A useful handling model is:

~~~mermaid
flowchart TD
    A["DBMS / JDBC: SQLException"] --> B["Repository: persistence error with cause"]
    B --> C["Service: operation context, transaction, retry"]
    C --> D["Boundary: structured log, trace"]
    C --> E["API: stable error code, safe message"]
    A -.->|SQLSTATE / vendor code / nextException| D
~~~

**Preserving the cause** means not breaking the traceability chain from an API/service-layer error back to the original `SQLException` or driver error. **Preserving context** means retaining information that explains *which operation* failed and *under what conditions*, even if that information is absent from the DBMS message.

### 2.1. Distinguishing Key Attributes

| Component | Example | Purpose |
|---|---|---|
| Error type | `SQLException`, `SQLIntegrityConstraintViolationException` | Distinguishes error groups at the Java layer, though mapping depends on the driver |
| Message | "duplicate key value violates unique constraint" | Provides description from driver/DBMS; may contain sensitive data |
| SQLSTATE | `23505`, `40001`, `40P01` | Partially standardized code; must interpret with DBMS and version in mind |
| Vendor code | `getErrorCode()` | Specific code provided by the DBMS/driver |
| Cause | `getCause()` | Trace path back to the exception that caused the current exception |
| Next exception | `getNextException()` | Chain of related SQL errors provided by the driver, distinct from the causal chain |
| Suppressed | `getSuppressed()` | Secondary errors during cleanup, rollback, close, or try-with-resources |
| Operation | `confirmOrder` | Application-assigned context, independent of DB messages |
| Correlation/trace ID | System-issued request ID | Connects logs across HTTP, service, repository, and DB |
| Transaction/retry context | attempt 2/3, transaction scope | Explains which attempt failed and whether state may have changed |

A single message string cannot replace all of these components.

## 3. Three Channels for Preserving Exception Evidence in Java

### 3.1. `getCause()`: The Primary Causal Chain

When translating an exception into a meaningful upper-layer error type, pass the **original exception as the cause**:

~~~java
try {
    statement.executeUpdate();
} catch (SQLException cause) {
    throw new PersistenceFailure("confirmOrder", cause);
}
~~~

Wrapper exception:

~~~java
public final class PersistenceFailure extends RuntimeException {
    private final String operation;
    private final String sqlState;
    private final int vendorCode;

    public PersistenceFailure(String operation, SQLException cause) {
        super(
            "Persistence operation failed: " + operation
                + " [SQLState=" + cause.getSQLState()
                + ", vendorCode=" + cause.getErrorCode() + "]",
            cause
        );
        this.operation = operation;
        this.sqlState = cause.getSQLState();
        this.vendorCode = cause.getErrorCode();
    }

    public String getOperation() {
        return operation;
    }

    public String getSqlState() {
        return sqlState;
    }

    public int getVendorCode() {
        return vendorCode;
    }
}
~~~

`operation` should come from an **application-defined catalog of operation names** (for example `"confirmOrder"`); never inject arbitrary user input into messages or metric labels.

The snippet above preserves `cause` and the needed classification fields. It does not force clients to receive detailed DBMS messages. The API can map the error to a concise response while internal systems retain technical traceability.

**Common mistakes:**

~~~java
catch (SQLException error) {
    // Wrong: creates a new exception but loses the original cause and stack trace.
    throw new RuntimeException("Database unavailable");
}

catch (SQLException error) {
    // Wrong: copies only the message, losing error type, SQLSTATE, cause, and original stack.
    throw new RuntimeException(error.getMessage());
}
~~~

Another variant is `throw new RuntimeException(error.toString())`, which still produces only a text string. Better is `throw new RuntimeException("...", error)` when translating exceptions. If the same layer can handle or declare `SQLException`, `throw error` preserves it verbatim, though the API contract of upper layers must be considered.

### 3.2. `getNextException()`: JDBC's Own Diagnostic Chain

`SQLException` has two distinct chains:

- `getCause()` belongs to the `Throwable` hierarchy.
- `getNextException()` belongs to `SQLException`, allowing the driver to attach a chain of related SQL errors.

Do not assume that calling `getCause()` will traverse the full `getNextException()` chain or that logging tools always print all secondary SQL errors identically across every driver. When an incident needs deep investigation, extract **diagnostic codes** from this chain.

Example helper that extracts only codes, limiting uncontrolled messages in logs:

~~~java
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class SqlErrorDiagnostics {
    private SqlErrorDiagnostics() {}

    public static List<String> codes(SQLException first) {
        List<String> result = new ArrayList<>();
        for (SQLException current = first;
             current != null;
             current = current.getNextException()) {
            result.add(
                "SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode()
            );
        }
        return result;
    }
}
~~~

This example illustrates normal drivers. If building a generic traversal utility for untrusted exceptions, guard against circular/abnormal reference chains and cap the item count to avoid oversized logs.

Information from `getNextException()` can be especially useful when batch execution produces multiple related errors. However, availability, ordering, and details of the chain are driver-dependent.

### 3.3. `getSuppressed()`: Secondary Errors During Resource Cleanup

Suppose a query fails, and then another error occurs when Java closes the `ResultSet`, `Statement`, or `Connection`. With `try-with-resources`, Java preserves the **first exception** as the primary exception and attaches exceptions thrown during resource closing to `getSuppressed()`.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("SELECT id FROM orders WHERE id = ?")) {
    statement.setLong(1, orderId);
    try (ResultSet rows = statement.executeQuery()) {
        // Process results.
    }
}
~~~

If `executeQuery()` throws the primary error and `close()` subsequently fails too, `try-with-resources` protects the primary error by recording the close failure as a **suppressed exception**.

Do not log only `error.getMessage()` and discard the entire stack/cause/suppressed exceptions; doing so loses clues related to both the query and cleanup.

## 4. Preserve Context by Operation, Avoid Passing Only Messages

An error saying "cannot execute statement" lacks context about the user's action. Context should be **structured** with clear responsibilities at each layer:

| Layer | Context to Include | What Not to Attach |
|---|---|---|
| Repository | Operation name, logical data source name, SQLSTATE/vendor code | Passwords, connection strings with credentials, full SQL containing sensitive values |
| Service | Business type, transaction state, attempt, decision conditions | Card data, profile contents, auth tokens |
| Transaction manager | Commit/rollback outcome, isolation, timeout, secondary failures | Claims that rollback succeeded without confirmation |
| API boundary | Correlation ID, stable error code, HTTP status | Stack trace, internal SQL, raw DBMS messages |
| Observability | Bounded operation name, elapsed time, stage, error kind | Personal data in high-cardinality labels |

Example of a structured incident record:

~~~json
{
  "event": "storage_operation_failed",
  "operation": "confirmOrder",
  "trace_id": "req-7f12c9",
  "attempt": 2,
  "db_role": "primary",
  "sql_state": "40P01",
  "vendor_code": 0,
  "transaction_outcome": "rolled_back",
  "elapsed_ms": 482,
  "retry_decision": "retry_entire_transaction"
}
~~~

This is **illustrative data**, not a real log. Each field should be recorded only when the application has evidence for it. For example, `transaction_outcome = "rolled_back"` is valid only when rollback confirmation was received; if rollback failed due to network loss, represent `unknown` or an equivalent state.

### 4.1. The "Root Cause" Is Not Always the Last Exception

A `SocketException` buried deep in `cause` explains that the connection broke. Yet the business root cause needing a fix may be a transaction held open too long, a network drop after COMMIT, or a misconfigured pool. Therefore, keeping the **entire cause chain along with timing and operation context** is better than grabbing only the deepest exception and discarding the rest.

Similarly, the same `SQLSTATE 23505` can carry different meanings:

- Adding a user with a duplicate email: report a valid data conflict.
- Re-processing a request with a previously recorded idempotency key: look up the stored outcome and potentially return the prior result.
- Generating internal data with an application-generated key that unexpectedly collides: could be a design or ID-allocation bug.

An error code is a technical signal; **it is not enough by itself to determine business handling**.

## 5. Translate Exceptions at the Right Layer

Not every layer should catch every error. An intentional design typically assigns responsibilities as follows:

1. **Repository** catches necessary driver errors, attaches the operation name, and preserves the exception via `cause`. The repository does not decide HTTP retries or assume a transaction rolled back.
2. **Service/use case** knows business boundaries, idempotency, and executed operations; decides whether to retry, report conflict, or stop.
3. **Infrastructure/transaction manager** manages `commit`, `rollback`, connection state, and cleanup.
4. **API boundary** translates errors into HTTP responses and logs where the full trace ID is present, avoiding pointless duplicate logging at every layer.

### 5.1. Repository Example With Context While Preserving Cause

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean markPaid(long orderId) {
        String sql = """
            UPDATE orders
            SET status = 'PAID'
            WHERE id = ? AND status = 'PENDING'
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            return statement.executeUpdate() == 1;
        } catch (SQLException cause) {
            throw new PersistenceFailure("markOrderPaid", cause);
        }
    }
}
~~~

Here, a result of `0` updated rows is **not automatically an infrastructure error**: the row may not exist or may no longer be in `PENDING` state. The service must determine whether this is a business conflict, a duplicate request, or requires re-reading state.

This snippet illustrates a standalone SQL operation under the `DataSource`'s transaction mode. When a use case requires multiple atomic steps, **do not open separate connections in each repository** assuming they share a transaction. Use a transaction manager or pass the same connection across the entire unit of work.

### 5.2. When Multi-Step Transactions Fail: Keep Both the Original Failure and Rollback Errors

In JDBC, when a transaction fails mid-way, `rollback()` itself can fail because the connection is broken. If you write only:

~~~java
catch (SQLException original) {
    connection.rollback(); // rollback can also throw, losing original
    throw original;
}
~~~

the rollback failure can **mask the primary SQL error**. A safer approach:

~~~java
catch (SQLException original) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        original.addSuppressed(rollbackFailure);
    }
    throw original;
}
~~~

If code also catches `RuntimeException` inside a transaction, apply the same rule: roll back, keep the original business exception, and attach the rollback failure via `addSuppressed()`.

Distinguish **rollback errors** from **ambiguous commit outcomes**: calling rollback after a `commit()` error does not prove the preceding transaction did not commit. Do not log `rollback_success` without proper evidence.

### 5.3. Complete Transaction Example: Do Not Let Cleanup Mask the Cause

The following example illustrates a self-managed JDBC transaction that rolls back when a required step fails and restores `autoCommit` before returning the connection. Frameworks like Spring have their own transaction managers; do not mix the two mechanisms arbitrarily.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class PaymentWriter {
    private final DataSource dataSource;

    public PaymentWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void confirm(long paymentId) {
        try (Connection connection = dataSource.getConnection()) {
            boolean previousAutoCommit = connection.getAutoCommit();
            Throwable primary = null;

            try {
                connection.setAutoCommit(false);

                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE payments SET status = 'CONFIRMED' "
                      + "WHERE id = ? AND status = 'PENDING'")) {
                    statement.setLong(1, paymentId);
                    if (statement.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Payment not found or state changed");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                primary = failure;
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                try {
                    connection.setAutoCommit(previousAutoCommit);
                } catch (SQLException restoreFailure) {
                    if (primary != null) {
                        primary.addSuppressed(restoreFailure);
                    } else {
                        throw restoreFailure;
                    }
                }
            }
        } catch (SQLException cause) {
            throw new PersistenceFailure("confirmPayment", cause);
        }
    }
}
~~~

This is an exception-handling illustration, not production payment logic. Points to read carefully:

- `primary` stores the main failure when an error occurs during transaction execution. Rollback/connection-restore failures are attached to `suppressed` if a primary error already exists.
- `try-with-resources` ensures `Connection.close()` is called; if closing fails while an exception is already active, Java preserves the close failure as suppressed.
- If there was no business error yet **restoring autoCommit failed**, that becomes an error to propagate, not swallow.
- `PersistenceFailure` wraps only `SQLException` with `cause`. A business `IllegalStateException` still propagates as-is for upper layers to decide handling.
- If `commit()` was sent and returned a network error, the **commit outcome may be uncertain**. Do not assume rollback erased all changes just because `rollback()` was called afterward.
- In systems with a connection pool, verify the pool's session reset and broken-connection eviction policies. This snippet cannot replace full lifecycle, logging, and retry requirements.

In real code, transaction management can be encapsulated in a shared helper so individual repositories do not repeat complex rollback/cleanup branches. The critical requirement is that the shared helper **never loses the original exception**.

## 6. SQLSTATE and Error Codes: Preserve Them Without Over-Interpreting

`SQLException.getSQLState()` returns a diagnostic code, typically a five-character string following SQLSTATE conventions. `SQLException.getErrorCode()` returns a vendor-specific code. SQLSTATE defines common classes used to categorize errors, though details and support vary by DBMS, driver, operation type, and version.

Some **PostgreSQL** examples:

| SQLSTATE | Situation | Initial Reaction |
|---|---|---|
| `23505` | Unique constraint violation | Check business conflict or idempotency; do not retry blindly |
| `23503` | Foreign key violation | Check data and referential rules; usually not transient |
| `23502` | Not-null violation | Check input data/mapping and schema |
| `40001` | Serialization failure | Can retry entire transaction if business allows |
| `40P01` | Deadlock detected | Can retry entire transaction with limits and backoff |
| `55P03` | Lock not available/lock timeout | Report busy or retry per SLA |
| `57014` | Query canceled (e.g., statement timeout or external cancel) | Determine cancel source before deciding to retry |
| `08006` | Connection failure | Investigate connection; if near COMMIT, handle uncertain state |
| `42P01` | Undefined table | Usually schema/deployment bug; retrying same SQL will not fix it |

These codes are **not a universal contract** for MySQL, SQL Server, and Oracle. For instance, SQL Server uses its own vendor code for deadlock victims; MySQL/InnoDB commonly uses error 1213 for deadlocks. Handling must be based on **DBMS + version + driver + failure point + business semantics**.

### 6.1. Separate Technical Classification from Retry Decisions

A classifier should return only a **technical hint**, while the service decides retries based on idempotency and transaction state:

~~~text
SQLException + DB metadata
         |
         v
classifier -> CONCURRENCY_RETRY_CANDIDATE / CONSTRAINT / CONNECTION / UNKNOWN
         |
         v
business use case:
  - Can the entire transaction be repeated?
  - Have any side effects already executed?
  - Is the COMMIT outcome deterministic?
  - Is there remaining time and retry budget?
         |
         v
RETRY / RECONCILE / REPORT CONFLICT / FAIL FAST
~~~

For example, a **connection failure** does not mean retrying is safe in every scenario. If it occurs after the client sends `COMMIT`, a retry can write duplicates.

## 7. Retries Must Preserve the Cause of Each Attempt Failure

To handle transient errors, an application can perform bounded transaction retries:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    begin new transaction
    try:
        read fresh business state
        validate conditions
        write changes
        commit
        return success
    catch recognized retryable concurrency failure:
        rollback if appropriate
        record attempt + original cause/diagnostic code
        if attempt == MAX_ATTEMPTS:
            propagate final failure with attempt context
        backoff with jitter
        start the whole transaction again
~~~

Retrying only the **final step** of a failed transaction is usually wrong: the transaction may be marked aborted, previously read data may be stale, or business constraints may need re-evaluation.

### 7.1. Should All Attempt Failures Be Retained?

When retries fail multiple times, the final exception remains the evidence closest to when the error is returned. Additionally, context from prior attempts can be retained:

- Emit a **structured event per attempt** at an appropriate log/tracing level, with trace ID and attempt number.
- Or attach prior failures to the final error's `suppressed` list after **filtering/bounding** the count so the causal chain can be inspected.
- Do not build an unbounded exception chain or log full stack traces on every attempt when errors repeat thousands of times; that causes log storms and slows down the system.

**Strictly avoid**:

~~~java
// Wrong: final exception loses the actual cause.
throw new RuntimeException(
    "Retried three times and failed"
);
~~~

If constructing a summary exception:

~~~java
// "lastFailure" is the Throwable from the final attempt, preserving cause.
throw new IllegalStateException(
    "Storage operation failed after 3 attempts",
    lastFailure
);
~~~

For earlier attempts, record a concise event with SQLSTATE, vendor code, timestamp, latency, and error kind. Keep/log detailed stack traces only at a controlled observation point if needed. Never expose raw errors in public responses.

### 7.2. Retries Can Change Business Meaning

Suppose an "atomically deduct one unit of stock" operation committed, but the `COMMIT` response was lost. If the request automatically retries, stock could be deducted twice. Retry eligibility must depend on **idempotency** and a state-verification mechanism.

A commonly used design:

~~~sql
CREATE TABLE processed_commands (
    operation_id UUID PRIMARY KEY,
    result_code TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

The idea is to attach a stable `operation_id` per business command and record the outcome in the **same transaction** as data mutations. On retry/reconciliation, query by `operation_id` to see whether the command was already processed.

This example table only illustrates the idempotency hook and is **not sufficient** for a complete implementation: you must design the claim/write order, unique constraints, concurrency behavior, error states, result storage, and cleanup policy. If the outcome is ambiguous, the application must **reconcile** rather than assert rollback succeeded.

## 8. Security: Preserving Context Does Not Mean Logging Everything

Driver messages can contain:

- SQL with literals/parameter values.
- Internal table, column, constraint, or schema names.
- Host addresses, database names, usernames, or connection strings.
- Personally identifiable data.
- Topology or security configuration details.

Therefore, separate **internal technical evidence** from **client-facing information**.

### 8.1. Example of Safe Logging and Clean Response

Server-side log pattern (illustrative):

~~~text
event=storage_failure
trace_id=req-9ab27
operation=confirmPayment
db_role=primary
sql_state=40P01
vendor_code=0
attempt=1
retry_candidate=true
elapsed_ms=482
~~~

API returns a response with a stable error code:

~~~json
{
  "code": "STORAGE_TEMPORARILY_UNAVAILABLE",
  "message": "Unable to complete the operation at this time.",
  "traceId": "req-9ab27"
}
~~~

**Clients must not receive `SQLException.toString()` or stack traces.** Operations needs sufficient information to trace incidents, but log access permissions, retention periods, sensitive-data masking, and personal-data policies should be enforced.

### 8.2. Do Not Put User Data in Metric Labels

For metrics/time series, labels should have bounded cardinality, such as `operation=confirmPayment`, `error_class=deadlock`, `db_role=primary`. Do not use `customer_id`, verbatim SQL, exception messages, request IDs, or stack traces as high-cardinality labels.

Trace IDs can appear in logs/event spans for individual tracing, but generally should not be metric labels.

### 8.3. SQL Text and Parameters

In production logs, prefer **query name/fingerprint** (SQL structure without user values) over SQL containing embedded values. `PreparedStatement` reduces SQL injection risk when used properly, but does not guarantee every driver log hides parameters. Never assume DBMS error messages are already sanitized.

## 9. Log Once at a Sensible Boundary

An error travels through repository, service, controller, and exception handler. If every layer calls `logger.error(..., exception)` and rethrows, you may get **four stack traces for a single incident**. This:

- Bloats log volume and adds noise during investigation.
- Causes dashboards to miscount one request as multiple independent errors.
- Can expose additional information in layers that should not log data.

A generally better approach:

1. At lower layers, **wrap the error with cause and add context** when genuinely needed.
2. At the service layer, determine handling and retry policies; optionally emit concise logs per attempt if needed.
3. At the request/job boundary, log **one complete event** for the final failure (with trace ID and exception chain) and map it to a safe outcome for the caller.

This is a common design guideline, not a rigid rule. Sometimes a lower layer must log an event that is no longer rethrown, such as a background cleanup failure, but that should be intentional.

### 9.1. Swallowed Errors Are More Dangerous Than Duplicate Logs

Bad example:

~~~java
try {
    repository.save(entity);
} catch (Exception error) {
    logger.warn("Ignored storage error");
}
return Success.INSTANCE;
~~~

If persistence fails yet the API returns success, the system violates its business contract. If *best-effort* semantics are truly required (such as updating a secondary cache), clearly mark the outcome as optional, record appropriate metrics/alerts, and never return a false success for primary data.

Do not catch overly broad `Exception` or `Throwable` just to convert every error into a default value. Programming bugs like `NullPointerException` must be handled differently from transient DB errors.

## 10. Places Where Cause Is Easily Lost in Asynchronous Environments

In Java, errors from async tasks may be wrapped in `CompletionException` or `ExecutionException`. When propagating errors, do not discard `cause`:

~~~java
try {
    future.join();
} catch (java.util.concurrent.CompletionException failure) {
    Throwable cause = failure.getCause();
    // Decide error translation and log with proper context.
    // Do not create a new exception using only cause.getMessage().
    throw failure;
}
~~~

When calling blocking `Future.get()`, `InterruptedException` means the thread was requested to interrupt. If you choose not to propagate it in the current signature, restore the interrupt flag via `Thread.currentThread().interrupt()` and terminate work per policy; do not turn an interruption into a random DB error and retry.

Asynchronous flows also require **propagating trace/correlation context** across thread and task boundaries. Never assume MDC/ThreadLocal is automatically inherited across every executor. Without context propagation, stack traces still exist but lose their link to the originating request.

## 11. Diagnosing by Cause and Context

Example production incident:

~~~text
14:02:07  POST /payments/confirm   trace=req-81b
14:02:07  attempt=1; operation=confirmPayment
14:02:08  SQLException SQLSTATE=40P01 deadlock
14:02:08  rollback completed; retry scheduled
14:02:08  attempt=2 starts new transaction
14:02:09  SQLException SQLSTATE=23505 unique violation
14:02:09  operation failed; no blind retry
~~~

If only the final error is kept, the reader sees `23505`. If attempt context and cause are preserved, the reader also knows a deadlock occurred on the first attempt followed by a unique conflict on the next attempt. This may indicate two code paths creating the same data, missing idempotency, or mismatched retry semantics.

**Suggested investigation procedure:**

1. Identify trace ID, operation, timestamp, and running application version.
2. Inspect the final exception, `cause`, `suppressed`, `getNextException()`, and DBMS-specific SQLSTATE/vendor codes.
3. Place the failure at the exact point in time: connection acquisition, statement preparation, SQL execution, commit, rollback, or close?
4. Check whether the transaction finished, rolled back, or has an **uncertain outcome**.
5. Correlate with DB logs, lock wait durations, deadlocks, pool metrics, network events, and recent deployments.
6. Choose a fix: fix data/schema/query, adjust transaction boundaries, reduce contention, fix connectivity, or design idempotency.
7. Only after establishing evidence, define the retry policy or caller error mapping.

Do not assume every `SQLSTATE 08xxx` allows retrying the exact same operation: at the `COMMIT` boundary, you must determine the outcome of the prior attempt.

## 12. Scenario Handling Table

| Situation | Initial Error | Context to Preserve | Typical Appropriate Action |
|---|---|---|---|
| Duplicate email insert | Unique violation | Constraint/operation, safe user-facing code | Return conflict, do not retry blindly |
| Transaction deadlocked | Deadlock SQLSTATE/vendor | Transaction scope, attempt, rollback result | Bounded retry of **entire transaction** |
| SERIALIZABLE aborted | Serialization failure | Contention schedule, attempt, re-read data | Roll back and re-evaluate from start |
| Statement hit timeout | Query canceled | Query name, elapsed, DB load, wait type | Investigate SQL/DB; retry per SLA |
| Cannot acquire connection | Pool acquisition timeout | Active/idle/pending, pool size, request context | Investigate pool/long transactions, control load |
| Driver lost connection before query | Connection failure | Failure phase, endpoint, vendor code | Reconnect per policy |
| Lost connection during COMMIT | Network/connection error | Operation ID, unknown commit state | Reconcile/idempotency before resending |
| Rollback also failed | Primary SQL error and rollback failure | Cause and suppressed | Propagate primary error, keep rollback error as evidence |
| Cleanup error | Close/reset failure | Connection/session state, suppressed | Check pool/driver, do not mask business error |

## 13. Self-Check Exercises

### Exercise 1: Choosing How to Throw Errors

A repository contains:

~~~java
catch (SQLException e) {
    throw new RuntimeException(e.getMessage());
}
~~~

**Question:** What error information is lost? Fix it.

**Hint:** `cause`, the `SQLException` stack trace, driver details reachable through the object, and the `nextException` chain are lost. Fix to `throw new PersistenceFailure("saveOrder", e)` or `new RuntimeException("saveOrder failed", e)`.

### Exercise 2: Rollback Error Masking the Primary Error

The first SQL statement fails with `23503`, then `connection.rollback()` throws a connection failure. If the code throws only the rollback exception, what will operators see? How should it be fixed?

**Hint:** Operators will not see the initial foreign key violation. Keep the original SQL error as primary and attach the rollback failure via `addSuppressed()`.

### Exercise 3: Can 40P01 Be Retried?

PostgreSQL reports `40P01` for an inventory-update transaction. The service also sends an external notification before commit.

**Hint:** Deadlocks are candidates for retrying the **entire transaction**, but sending notifications inside the retryable scope causes duplicate side effects. Move notifications to an outbox/idempotent delivery mechanism before applying bounded retries.

### Exercise 4: SQLSTATE 23505 on Duplicate Request

Two requests use the same operation ID to create an order. The first request committed; the second hits a unique violation on the operation ID.

**Hint:** Do not automatically conclude the second request failed from a business standpoint. Read the stored outcome for that operation ID and return it if the request payload matches and the idempotency contract permits.

### Exercise 5: Connection Lost After COMMIT

The application sends `COMMIT` and then loses network connectivity before the response. The error has `SQLSTATE` class `08`. Is it certain the transaction rolled back?

**Hint:** No. The state is uncertain. Reconcile by operation ID and idempotency mechanisms; do not retry the write blindly.

### Exercise 6: Log Context

A log includes both the DB password inside the JDBC URL and a customer's card number in SQL parameters. The log has complete diagnostic details, but is it acceptable?

**Hint:** No. Keep SQLSTATE, vendor code, operation, trace ID, and query fingerprint; strip/mask secrets, minimize parameter details, and enforce log access permissions and retention policies.

### Exercise 7: Same Error Logged Four Times

A single `SQLException` is logged with `logger.error` and full stack trace by the repository, service, controller, and global exception handler.

**Hint:** Preserve `cause` when crossing layers; prefer detailed logging at one appropriate boundary, and use structured spans/metrics to track retries or intermediate handling outcomes.

## 14. Takeaways

- **Do not keep only the message.** Preserve the exception object via `cause`; use `suppressed` to retain rollback/close errors and inspect `SQLException.getNextException()` when needed.
- **Errors need context.** Operation name, trace ID, SQLSTATE, vendor code, attempt, transaction boundaries, and failure phase give diagnostics a solid basis.
- **Preservation does not mean exposure.** Controlled internal logs must stay separate from client responses; never log credentials, sensitive parameters, or SQL containing personal data indiscriminately.
- **Classify errors before retrying.** Unique/constraint violations usually require data/business handling; deadlocks/serialization failures may retry the **whole transaction**; connection drops around COMMIT require reconciliation.
- **Do not mask the primary failure with cleanup.** If rollback, state reset, or close also fails, preserve those secondary failures for investigation while keeping the primary incident cause intact.
- **Observe at the transaction level.** A complete error chain together with commit/rollback state and retry attempts supports accurate recovery far better than a generic "Database failed" message.

Preserving the cause and context of storage errors makes Java systems both **easier to operate and easier to verify**, while preventing retry decisions that corrupt data. When an incident happens, let exceptions carry technical evidence, services own business decisions, and APIs expose only the information clients genuinely need.
