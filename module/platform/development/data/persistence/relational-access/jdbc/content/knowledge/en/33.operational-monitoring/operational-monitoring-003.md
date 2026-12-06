# Correlating Requests, Transactions, and SQL Operations in JDBC

## 1. Operational Problem: A JDBC Error Crosses Multiple Layers

An API receives an order payment request. The HTTP layer receives the request, the service starts a transaction, the repository executes two `UPDATE`/`INSERT` statements via `PreparedStatement`, and then calls `Connection.commit()`. Afterward, the database reports an error or a `ResultSet.next()` call fails.

If the logs only record:

```text
ERROR SQLException: connection reset
ERROR Could not update order
ERROR Request failed
```

the operations team cannot tell whether those three log lines belong to the same request. Nor do they know how many SQL statements ran, which one failed, whether the failure occurred **before or during commit**, and whether transaction reconciliation is needed.

In systems with multiple threads, services, and connection pools, one request can spawn multiple transactions, and one transaction can execute multiple SQL operations. Therefore, you need **correlation identifiers** across boundaries:

1. **Request/trace:** where did the work originate and which execution chain does it belong to?
2. **Application logical transaction:** which JDBC operations are coordinated under the same commit/rollback boundary?
3. **SQL operation:** how did a specific statement and a specific execution behave?

This lesson belongs to the **Operational Monitoring** chapter of the **JDBC** module. It is grounded in Java applications accessing relational databases through a driver, `DataSource`, `PreparedStatement`, and `ResultSet`, covering parameterized SQL, CRUD, connection management, transactions, batching, error handling, and performance observability through standard APIs.

**Lesson objectives:**

- Distinguish `requestId`, `traceId`, `transactionId`, and `sqlOperationId`; never equate them with business IDs or internal DB transaction IDs.
- Design a context structure and propagate identifiers across services, DAOs/repositories, statements, and transactions.
- Produce structured logs/traces for `getConnection()`, `executeUpdate()`, `executeQuery()`, `ResultSet` consumption loops, `commit()`, and `rollback()`.
- Keep correlation identifiers accurate across thread pools, retries, batches, and cross-service calls.
- Prevent data leaks, context leakage across reused connections, and metric cardinality explosions.
- Write tests verifying that event sequences match actual transaction outcomes.

> **Key point:** correlation IDs enable **tracing and reconciliation**, but by themselves they do not create transactions, prove data was committed, or replace idempotency mechanisms.

## 2. Types of Identifiers: One Request Can Contain Multiple Transactions

### 2.1. Hierarchical Model

```text
Request: requestId=REQ-A
  Trace: traceId=TRACE-X
    |
    +-- App transaction: transactionId=TX-1
    |     |
    |     +-- SQL operation: sqlOperationId=SQL-1  UPDATE orders
    |     +-- SQL operation: sqlOperationId=SQL-2  INSERT order_audit
    |     +-- Transaction outcome: COMMITTED
    |
    +-- App transaction: transactionId=TX-2
          |
          +-- SQL operation: sqlOperationId=SQL-3  SELECT order_audit
          +-- Transaction outcome: ROLLED_BACK/COMMITTED if applicable

Another request: requestId=REQ-B
    +-- App transaction: transactionId=TX-3
          +-- SQL operation: sqlOperationId=SQL-4
```

This is an **application-level logical model**, not a claim that every `SELECT` query needs its own transaction. A request might have no explicit transaction at all, running multiple statements in auto-commit mode; in that case, **do not fabricate a multi-statement transaction** in logs as if those statements were atomic.

| Identifier | Scope | Origin/source | Meaning |
|---|---|---|---|
| `requestId` | One HTTP request or one job run | Trusted entry point, usually server-generated | Filter logs for **one specific request** |
| `traceId` | One distributed trace across services | Tracing system following propagation standards | Link requests and spans across processes |
| `spanId` | One unit of work within a trace | Tracing SDK/instrumentation | Parent–child relationships and per-step timings |
| `transactionId` | One **application-owned logical transaction attempt** | Service/transaction runner layer | Group SQL statements sharing a commit/rollback boundary |
| `sqlOperationId` | One SQL execution or measured DB operation | DAO/repository/instrumentation | Distinguish multiple statements or retries |
| `businessOperationId` | Business action to reconcile (order, import batch...) | Business domain | Link technical outcomes to business entities |
| `idempotencyKey` | A business request that may be retried | Managed by business protocol | Prevent/reconcile duplicate effects; **distinct from** requestId |

The field names in the table are **recommended design conventions**, not built-in properties of `java.sql.Connection`.

### 2.2. Do Not Confuse Application transactionId with Database Transaction ID

A Java-generated UUID string:

```java
String transactionId = UUID.randomUUID().toString();
```

is an **application-layer correlation identifier**. It does not automatically become the internal transaction ID used by PostgreSQL, MySQL, or SQL Server on the database server.

A DBMS may expose its internal transaction ID, session ID, or server process ID via SQL or specific metadata. Those IDs have different lifecycles and semantics; they can be used for cross-referencing when needed, but **do not replace** application IDs in logs.

Similarly, a `Connection` obtained from a pool represents a temporarily leased logical handle. After `close()` returns it to the pool, another request may borrow the **same physical connection**. Never bind a `requestId` permanently to a physical connection and treat it as the identity of all subsequent statements.

### 2.3. Attempt IDs and Business IDs Must Stay Separate

Suppose an order-creation operation receives `idempotencyKey=checkout-123`:

```text
Business operation: checkout-123
    |
    +-- HTTP attempt 1: requestId=A
    |      transactionId=T1
    |      sqlOperationId=Q1, Q2
    |      outcome: timeout at commit
    |
    +-- HTTP attempt 2: requestId=B
           transactionId=T2
           sqlOperationId=Q3
           outcome: reconciliation finds business action already completed
```

The two requests have **different requestIds**, even though they serve the same business operation. Reusing one `transactionId` across retries makes logs look as if multiple attempts were a single long-lived transaction. Conversely, generating a new `transactionId` per retry while keeping the same idempotency key lets you trace every attempt accurately while reconciling the same business action.

## 3. Choosing Where to Generate and How to Propagate Identifiers

### 3.1. Generate Identifiers at Trusted Boundaries

For HTTP requests, correlation IDs should be normalized at the gateway/filter/controller layer **before** invoking services.

- If a client sends a correlation header, treat it as **untrusted input**: validate length, allowed characters, and reuse policy. Never pass arbitrary strings straight into logs.
- If no valid ID is provided, the server generates a new one; `UUID.randomUUID()` is a simple choice for opaque IDs in Java examples.
- Never use emails, phone numbers, usernames, or secret keys as `requestId`.
- If using OpenTelemetry/W3C Trace Context, obtain `traceId` and `spanId` from a **library-validated tracing context**, rather than manually parsing/copying an arbitrary header and treating it as trusted.

Example request ID generation:

```java
import java.util.UUID;

String requestId = UUID.randomUUID().toString();
```

A UUID-generated identifier is technical data unlikely to contain log-breaking characters. For client-provided correlation IDs, some systems retain them under a separate field like `clientCorrelationId` after validation, while keeping the server-generated `requestId` independent to avoid ownership confusion.

### 3.2. Propagate Context Explicitly Across Layers

You can define a record holding only validated IDs:

```java
import java.util.Objects;

public record RequestContext(
        String requestId,
        String traceId
) {
    public RequestContext {
        Objects.requireNonNull(requestId, "requestId");

        // traceId may be null when tracing is disabled.
        if (requestId.isBlank() || requestId.length() > 80) {
            throw new IllegalArgumentException(
                    "Invalid requestId");
        }
    }
}
```

In a real application, the entry point handles validation and ID generation; `RequestContext` should not accept unvalidated header strings directly. For stricter enforcement, restrict allowed characters to alphanumerics/hyphens and bound length to prevent log injection.

Contract between layers:

```java
// Controller / job entry point:
RequestContext context = new RequestContext(
        requestId,
        currentTraceId
);

// Service:
paymentService.markOrderPaid(context, orderId);

// Repository or JDBC helper:
repository.updateStatus(connection, context, transactionId, orderId);
```

`currentTraceId` and `paymentService` are provided by the application. Each layer can use the same context without relying entirely on globals or `ThreadLocal`.

**Advantages of explicit passing:** easy to unit test, safe across thread hops, and method signatures immediately show what observability context is required. **Trade-off:** method signatures gain a parameter; in larger systems, pass a single typed context object rather than multiple loose strings.

## 4. Event Model: Measure Behavior Without Logging Sensitive Data

A SQL operation should have a **stable business or repository name**, for example:

```text
orders.mark_paid
order_audit.record_paid
orders.read_for_export
inventory.reserve
billing.capture_result
```

Names like `orders.mark_paid` do not depend on `orderId` values and work well for grouping logs and metrics.

An observability event should answer:

| Field | Example | Purpose |
|---|---|---|
| `event` | `jdbc.operation.finished` | Event type |
| `requestId` | UUID | Same request |
| `traceId` / `spanId` | ID issued by tracing SDK | Stitch distributed trace |
| `transactionId` | UUID | Same transaction attempt |
| `sqlOperationId` | UUID | Same SQL execution |
| `operation` | `orders.mark_paid` | Stable SQL operation name |
| `durationMs` | `14` | Latency across the measured boundary |
| `rowCount` | `1` | Row count reported by JDBC, if applicable |
| `outcome` | `success` / `failed` | Observed outcome of the operation |
| `sqlState` | `23505` (PostgreSQL example) | Classify SQL errors |
| `vendorCode` | Driver/DB error code | Vendor diagnostics |
| `attempt` | `2` on retry | Correlate retry attempts |
| `db.system` | `postgresql` | Distinguish DBs when multiple sources exist |
| `db.pool` | `orders-pool` | Identify pool using a bounded name |

Not every field appears on every event. For example, `rowCount` is meaningless on `getConnection()`; `sqlState` typically appears only when catching `SQLException`.

**Do not log by default:**

- Passwords, connection URLs with credentials, tokens, or session cookies.
- Full `PreparedStatement` text with interpolated parameters or all bind values.
- SQL text containing concatenated personal data.
- BLOB/CLOB payloads, payment card details, health data, or user payloads.
- Raw exception text if it may contain unmasked sensitive parameters.

Usually, log the **query operation name** and a fixed SQL template stripped of literals, or a normalized query fingerprint. When sensitive details are required for investigation, enforce dedicated access controls and retention policies rather than logging all parameters in production.

## 5. Lifecycle of a JDBC Request: Where to Attach Identifiers?

```mermaid
sequenceDiagram
    participant HTTP as HTTP / Job
    participant S as Service
    participant DS as DataSource
    participant DB as DB
    HTTP->>S: requestId, traceId
    S->>S: transactionId = new UUID
    S->>DS: getConnection()
    DS-->>S: Connection
    S->>S: log db.connection.acquired
    S->>DB: setAutoCommit(false)
    S->>S: sqlOperationId = Q1
    S->>DB: PreparedStatement UPDATE ... executeUpdate
    DB-->>S: update count or SQLException
    S->>S: log Q1 duration/outcome
    S->>S: sqlOperationId = Q2
    S->>DB: PreparedStatement INSERT ... executeUpdate
    DB-->>S: update count or SQLException
    S->>S: log Q2 duration/outcome
    alt All commands succeed
        S->>DB: commit()
        DB-->>S: commit response
        S->>S: log transaction committed
    else Error occurs
        S->>DB: rollback()
        DB-->>S: rollback response or error
        S->>S: log rollback / outcome unknown
    end
    S->>DS: close Connection / return to pool
    S-->>HTTP: result or error
```

Intervals to keep distinct:

1. **Acquire:** from before `dataSource.getConnection()` until a connection is obtained or an error occurs; with a pool, this may include borrow wait or creating a new connection.
2. **SQL execution:** from before `prepareStatement()`/binding until the statement executes and closes (per measurement contract); do not equate this with reading all rows of a large `SELECT`.
3. **Result consumption:** for `SELECT`, measure `ResultSet.next()`, getters, mapping, and the iteration loop separately, because the driver may fetch rows during `next()` calls.
4. **Commit/rollback:** measure separately and record outcomes; do not lump every failure under “slow SQL”.
5. **Connection held:** from borrowing the connection until returning it to the pool; useful for spotting long transactions and connection leaks.

If a transaction runs 5 statements, all use the **same transactionId** and the **same Connection** owned by the service, while each statement gets its own `sqlOperationId`. If a retry starts a new transaction, generate a new `transactionId`.

### 5.1. Observed Events Are Not Transaction Outcomes

Example:

```text
Q1 UPDATE orders             rowCount=1 outcome=success
Q2 INSERT order_audit        rowCount=1 outcome=success
T1 COMMIT                    outcome=failed sqlState=08006
```

Two SQL statements reporting success **do not prove** data was committed. A `commit()` failure from a dropped connection can leave an **UNKNOWN** outcome on the client even if the server committed. Reconcile using business keys/idempotency and DB state, not individual statement events alone.

## 6. Complete Example: Service Propagating requestId, transactionId, and sqlOperationId

### 6.1. Illustrative PostgreSQL Schema

We use an orders table and an audit table:

```sql
CREATE TABLE orders (
    order_id      BIGINT PRIMARY KEY,
    status        VARCHAR(16) NOT NULL,
    total_amount  NUMERIC(14, 2) NOT NULL
);

CREATE TABLE order_audit (
    audit_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    action     VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO orders (order_id, status, total_amount)
VALUES (101, 'PENDING', 250000.00);
```

The DDL uses PostgreSQL syntax; for MySQL, SQL Server, Oracle, or other DBs, adjust `IDENTITY`, data types, and syntax accordingly. The audit table here lives in the **same database and same transaction** as `orders`. It is not an operational log replacing the observability system.

Business rule: transition an order from `PENDING` to `PAID`, then insert an audit row. Both statements must **succeed together and commit**, or be rolled back together.

### 6.2. Java 17+ with Plain JDBC

The following sample uses standard `DataSource`, `PreparedStatement`, `Connection`, and JDK-built-in `System.Logger`. Neither Spring nor OpenTelemetry is required to understand correlation ID propagation.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class ObservableOrderService {
    public record RequestContext(
            String requestId,
            String traceId
    ) {
        public RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            if (requestId.isBlank() || requestId.length() > 80) {
                throw new IllegalArgumentException(
                        "Invalid requestId");
            }
        }
    }

    @FunctionalInterface
    private interface Binder {
        void bind(PreparedStatement ps) throws SQLException;
    }

    private static final System.Logger LOG =
            System.getLogger(ObservableOrderService.class.getName());

    private final DataSource dataSource;

    public ObservableOrderService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void markOrderPaid(RequestContext request, long orderId)
            throws SQLException {
        Objects.requireNonNull(request, "request");

        // Application ID for ONE transaction attempt.
        String transactionId = UUID.randomUUID().toString();
        long transactionStarted = System.nanoTime();
        long acquireStarted = System.nanoTime();

        try (Connection connection = dataSource.getConnection()) {
            event(request, transactionId, null,
                    "jdbc.connection.acquire", "acquired",
                    acquireStarted, -1, null);

            // This example owns the transaction and expects the pool
            // to supply a Connection in auto-commit mode as configured.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Connection already has an active transaction; "
                        + "proper transaction owner required");
            }

            connection.setAutoCommit(false);
            boolean resolved = false;
            boolean commitAttempted = false;
            Throwable primaryFailure = null;

            try {
                int changed = executeUpdate(
                        connection, request, transactionId,
                        "orders.mark_paid",
                        """
                        UPDATE orders
                        SET status = 'PAID'
                        WHERE order_id = ?
                          AND status = 'PENDING'
                        """,
                        ps -> ps.setLong(1, orderId));

                if (changed != 1) {
                    throw new SQLException(
                            "Order does not exist or "
                            + "is no longer in PENDING state");
                }

                executeUpdate(
                        connection, request, transactionId,
                        "order_audit.record_paid",
                        """
                        INSERT INTO order_audit
                            (order_id, action, created_at)
                        VALUES (?, 'PAID', CURRENT_TIMESTAMP)
                        """,
                        ps -> ps.setLong(1, orderId));

                commitAttempted = true;
                connection.commit();
                resolved = true;

                event(request, transactionId, null,
                        "jdbc.transaction", "committed",
                        transactionStarted, -1, null);

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    resolved = true;

                    // If commit was attempted, the outcome before
                    // rollback may be indeterminate from the client.
                    event(request, transactionId, null,
                            "jdbc.transaction",
                            commitAttempted
                                    ? "commit_outcome_unknown"
                                    : "rolled_back",
                            transactionStarted, -1,
                            failure instanceof SQLException sql
                                    ? sql : null);

                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);

                    event(request, transactionId, null,
                            "jdbc.transaction", "rollback_failed",
                            transactionStarted, -1, rollbackFailure);
                }
                throw failure;

            } finally {
                // Do not re-enable auto-commit unless the transaction
                // definitely ended: doing so could cause an unintended commit.
                if (resolved) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException restoreFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(restoreFailure);
                        } else {
                            throw restoreFailure;
                        }
                    }
                }
            }

        } catch (SQLException failure) {
            // Covers acquire, begin, operation, or close failures.
            // Do not assume every error means uncommitted.
            event(request, transactionId, null,
                    "jdbc.service", "failed",
                    transactionStarted, -1, failure);
            throw failure;
        }
    }

    private static int executeUpdate(
            Connection connection,
            RequestContext request,
            String transactionId,
            String operationName,
            String sql,
            Binder binder
    ) throws SQLException {
        String sqlOperationId = UUID.randomUUID().toString();
        long started = System.nanoTime();
        int changed;

        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            binder.bind(ps);
            changed = ps.executeUpdate();
        } catch (SQLException failure) {
            event(request, transactionId, sqlOperationId,
                    operationName, "failed",
                    started, -1, failure);
            throw failure;
        }

        event(request, transactionId, sqlOperationId,
                operationName, "success",
                started, changed, null);
        return changed;
    }

    private static void event(
            RequestContext request,
            String transactionId,
            String sqlOperationId,
            String operation,
            String outcome,
            long startedNanos,
            int rowCount,
            SQLException failure
    ) {
        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedNanos);

        String sqlState = failure == null
                ? "-"
                : String.valueOf(failure.getSQLState());

        int vendorCode = failure == null
                ? 0
                : failure.getErrorCode();

        try {
            // Illustrates key=value logging without logging SQL literals
            // or parameters containing user data.
            LOG.log(System.Logger.Level.INFO,
                    "operation={0} outcome={1} requestId={2} "
                    + "traceId={3} transactionId={4} "
                    + "sqlOperationId={5} durationMs={6} "
                    + "rows={7} sqlState={8} vendorCode={9}",
                    operation,
                    outcome,
                    request.requestId(),
                    request.traceId() == null
                            ? "-" : request.traceId(),
                    transactionId,
                    sqlOperationId == null ? "-" : sqlOperationId,
                    elapsedMs,
                    rowCount,
                    sqlState,
                    vendorCode);
        } catch (RuntimeException telemetryFailure) {
            // Do not let logging failures alter the transaction outcome.
            // Production needs alerts/fallbacks for this telemetry error.
        }
    }
}
```

### 6.3. Explaining Ownership and Observability Model

The code intentionally highlights:

- `request.requestId()` and `request.traceId()` flow through the same service call. `transactionId` is created **once** per transaction attempt.
- `executeUpdate(...)` creates a distinct `sqlOperationId` per SQL statement and logs a **stable operation name** instead of order IDs or interpolated SQL strings.
- `PreparedStatement` uses `?` placeholders and `setLong(...)` for the order ID; input is never concatenated into SQL.
- `executeUpdate(...)` uses `try-with-resources`, so the statement is closed after execution or on error; recorded timing includes prepare/bind/execute/close overhead.
- The same `Connection` serves both the order status update and the audit insert; `commit()` is called only after both succeed.
- When a statement fails, the code attempts `rollback()`; if rollback also fails, the secondary error is attached to the primary exception via `addSuppressed(...)`.
- When `commit()` throws a connection error, the code does not claim data was definitely rolled back. The `commit_outcome_unknown` event alerts operations to reconcile against business state.
- Restoring `autoCommit=true` runs only after confirming the transaction ended via a successful commit or rollback. When interoperating with a transaction manager or a pool providing connections in another state, use the appropriate owner instead of forcing every repository to manage transactions.
- `System.Logger` is used only for learning purposes. Production systems should integrate a structured logging backend, standardized field names, and configured retention/access controls.

**Accuracy note:** a `jdbc.transaction` event with `outcome=committed` means `commit()` **returned successfully**; that is a client observation, not an independent proof of storage durability. If an error occurs **after commit**, such as restoring state or closing the connection, logs may contain both a `committed` event and a `service failed` event. That is why service errors must not be conflated with transaction failure.

This example prioritizes clarity of technical boundaries and does not implement bounded retries, idempotency, automatic trace spans, data access controls, or full OpenTelemetry integration. Those topics are covered below.

### 6.4. Calling from the HTTP or Job Layer

```java
String requestId = UUID.randomUUID().toString();

// Obtain from a trusted tracing context if tracing is enabled;
// do not blindly trust a raw client trace header.
String traceId = trustedTraceIdOrNull;

var context = new ObservableOrderService.RequestContext(
        requestId, traceId);

orderService.markOrderPaid(context, 101L);
```

`trustedTraceIdOrNull` and `orderService` are supplied by the application. `UUID` requires importing `java.util.UUID`. A failed request may return `requestId` to the client as a **support correlation ID** if application policy permits; never return raw stack traces, sensitive SQL text, or connection credentials.

## 7. Measuring Large SELECTs: executeQuery Time Is Not Full SQL Time

For a `SELECT` returning thousands or millions of rows, the driver may receive only part of the data when `executeQuery()` returns. Subsequent `ResultSet.next()` calls continue pulling data over the network.

If you only log:

```java
long started = System.nanoTime();
ResultSet rs = ps.executeQuery();
logDuration("query", System.nanoTime() - started);
```

the measurement omits result iteration and data mapping time.

### 7.1. Proper Measurement Scope for a Read

```java
String sqlOperationId = UUID.randomUUID().toString();
long started = System.nanoTime();
long rows = 0;

try (PreparedStatement ps = connection.prepareStatement(
        """
        SELECT order_id, status
        FROM orders
        WHERE status = ?
        ORDER BY order_id
        """)) {
    ps.setString(1, "PAID");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            String status = rs.getString("status");

            // Synchronously process the current row's data.
            consumeOrder(orderId, status);
            rows++;
        }
    }
}

long elapsedNanos = System.nanoTime() - started;
recordSqlRead(requestId, transactionId, sqlOperationId,
        "orders.list_paid", rows, elapsedNanos);
```

This snippet is intended to live inside a class providing `connection`, `requestId`, `transactionId`, `consumeOrder(...)`, and `recordSqlRead(...)`; import `PreparedStatement`, `ResultSet`, and `UUID`. Finish reading rows and close the statement **before** emitting the completion event; production code needs `catch/finally` branches to log mid-loop failures as well, not just successes.

For a slow read loop:

- Split `executeQuery` and `result.consume` if you need to distinguish DB/driver slowness from mapper/callback overhead.
- Do not log **every row** unless specifically needed with appropriate sampling; dense logging slows queries and consumes storage.
- Log the count of rows actually consumed; do not assume it equals the query's full row count if the caller stops early.
- Do not let `ResultSet` escape the `Connection` scope; correlation IDs do not replace resource management.

## 8. Batches and Multi-Operation Transactions: Correlating Per Execution

JDBC batching uses `addBatch()` and `executeBatch()`; one batch can contain many items. Distinguish:

- `batchOperationId`: one batch call at the application layer.
- `sqlOperationId`: can represent the entire `executeBatch()` call or each constituent command if the system has reliable mapping.
- `batchItemId`: a log-safe business key or item index, used when pinpointing a failing row.
- `transactionId`: the enclosing transaction, if an explicit boundary exists.
- `requestId`: the request/job that triggered the batch.

Example log:

```text
event=jdbc.batch.started
requestId=REQ-A
transactionId=TX-9
sqlOperationId=SQL-B1
operation=inventory.import_batch
batchSize=200

event=jdbc.batch.failed
requestId=REQ-A
transactionId=TX-9
sqlOperationId=SQL-B1
operation=inventory.import_batch
sqlState=23505
reportedCountSize=87

event=jdbc.transaction.rolled_back
requestId=REQ-A
transactionId=TX-9
```

**Do not** infer from `BatchUpdateException.getUpdateCounts()` that 87 items were committed. The counts array reflects the driver's execution report; the transaction may have rolled back or the driver may have continued past errors. When verifying what was actually persisted, run an independent query after the transaction finishes.

With `Statement.SUCCESS_NO_INFO`, the driver reports execution succeeded without knowing the row count; `EXECUTE_FAILED` indicates a failed command. These two sentinel codes must **not** be summed as affected row counts.

If an error occurs at item 87, record the **element index** and a safe business key if permitted. Do not log the verbatim item payload, as it may contain personal data.

### 8.1. A Batch Split Across Multiple Transactions

If a job splits 10,000 records into 50 chunks, committing each chunk separately, the correlation structure is:

```text
jobId=JOB-2026-11
  requestId=JOB-RUN-A
    chunk=0  transactionId=T-0  sqlOperationId=B-0 -> committed
    chunk=1  transactionId=T-1  sqlOperationId=B-1 -> committed
    chunk=2  transactionId=T-2  sqlOperationId=B-2 -> rolled_back
    ...
```

Do not assign a single `transactionId` to the entire job and report `COMMITTED` when each chunk is actually its own transaction. Reconciliation needs to know **which chunk committed and which failed**. When retrying chunk 2, generate a new `transactionId` and `sqlOperationId` while keeping `jobId`/`chunkId` stable to tie the new attempt to the original business slice.

## 9. Propagating Context Across Thread Pools, Callbacks, and Async Tasks

### 9.1. Why ThreadLocal/MDC Leaks Easily

Many Java logging libraries provide a *Mapped Diagnostic Context* (MDC), commonly storing fields like `requestId` in a `ThreadLocal`. This is convenient when every layer executes on the **same thread**. However, thread pools reuse worker threads; if context is not cleared after request A, logs for request B can accidentally inherit A's old `requestId`.

Lifecycle bug example:

```java
MDC.put("requestId", requestId);
service.handle();
// Missing remove/clear: the thread is reused.
```

`MDC` here is a logging library API such as SLF4J, **not** a JDBC or Java SE API. For specific frameworks, follow that framework's propagation/context documentation.

When using MDC manually:

```java
MDC.put("requestId", requestId);
try {
    service.handle();
} finally {
    MDC.remove("requestId");
}
```

On reused threads, setting and cleanup must be **balanced**. If another MDC context already existed at scope entry, removing a single key may not fully restore state; some frameworks support snapshotting and restoring the full context.

### 9.2. Executors Do Not Automatically Copy Context in All Models

Suppose code offloads work to an executor:

```java
executor.submit(() -> {
    repository.updateStatus(...);
});
```

The thread executing `updateStatus` may lack the original request's MDC or tracing context. Never expect arbitrary `ThreadLocal` values to propagate across pools automatically.

The easiest approach to test in plain JDBC is **explicit context passing**:

```java
RequestContext captured = requestContext;

executor.submit(() -> {
    service.processChunk(captured, chunkId);
});
```

`RequestContext` here is an immutable record; `executor`, `service`, and `chunkId` are supplied by the application. If using MDC/tracing, install a framework-supported adapter or context propagation utility that restores state in `finally`.

More importantly: **do not pass the same `Connection` and `ResultSet` across multiple threads** and commit arbitrarily on another thread. You may pass immutable context and DTOs, while connection/transaction lifecycles still require a single clear owner and concurrency policy.

### 9.3. Trace Context Differs from Arbitrary ThreadLocals

Modern tracing systems manage propagation via a *context carrier* and scope:

```text
HTTP request span
    |
    +-- service span
          |
          +-- JDBC acquire span
          +-- JDBC execute span
          +-- JDBC commit span
```

When work hops to another thread or a message queue, create/restore the scope properly via the SDK. Do not simply copy the `traceId` string and assume parent–child span links were preserved; `spanId`, flags, and baggage must also be handled per the tracing SDK/standard.

Without a tracing SDK, an explicitly passed `requestId` remains very useful for logs, though it does not automatically become a distributed trace.

## 10. OpenTelemetry: Integrating Without Mixing Correlation Sources

A system may use OpenTelemetry Java instrumentation to create spans automatically around JDBC calls. This is an **external library/instrumentation beyond standard JDBC**, not a new method on `DataSource`.

Typically, tracing instrumentation can produce:

- HTTP/gRPC server spans.
- Service or transaction spans created explicitly by the application.
- JDBC client spans for `SELECT`/`UPDATE`/`INSERT`.
- Attributes describing DB system, operation, duration, and error status.

When adding custom repository events, check existing instrumentation to avoid **double-counting a single SQL statement** as two spans or duplicate metrics. A manageable approach:

1. Let JDBC instrumentation capture low-level technical spans.
2. Add a business-stable `operation.name` or repository identifier.
3. Attach automatic spans to the active request context.
4. Add logical `transactionId` to logs or controlled span attributes.
5. Correlate trace IDs in logs with the trace backend.

**Do not assume auto-instrumentation knows the business commit outcome** merely because it observed `executeUpdate()` succeeding. Transaction outcomes must be recorded at the layer owning `commit()`/`rollback()`.

### 10.1. Traces, Logs, and Metrics Have Distinct Roles

| Tool | Best suited for asking | Should not be used as |
|---|---|---|
| **Traces** | Which spans did a request traverse and where was it slow? | Authoritative source of whether data committed |
| **Logs with correlation IDs** | Which specific SQL error, transaction, and events happened together? | Storage for all sensitive parameters |
| **Aggregate metrics** | What are p95 latency, timeout rate, pool pending, and errors by operation? | An index of every `requestId` or `sqlOperationId` |
| **DB audit/transaction data** | Which business records actually exist? | Replacement for error logs and traces |

With trace sampling, **not every request has a stored trace**. Logs carrying a stable `requestId` still assist investigation when a trace is sampled out. However, if both logs and traces are sampled or dropped during an infrastructure outage, correlation IDs cannot reconstruct unrecorded events.

## 11. Correlating Application Logs with Database Logs

### 11.1. Establish Stable Operation Names Before Session Tags

Using `requestId`, `transactionId`, and `sqlOperationId` in application logs already ties together service and repository steps, even when the DB does not support tagging.

When DB log correlation is also needed, options **depend on the DBMS and driver**:

- Record an application/pool name or client metadata accepted by the DB.
- Use DB session/application name mechanisms to distinguish **connection sources**.
- Record the server connection/session identifier and cross-reference driver/DB logs.
- Correlate by timestamp, operation type, query fingerprint, and trace when supported by infrastructure.
- Use DB-supported transaction-scoped metadata mechanisms with clear limits and cleanup.

A related JDBC API is `Connection.setClientInfo(...)`:

```java
connection.setClientInfo("ApplicationName", "order-service");
```

However, the property name `ApplicationName` and whether it propagates to the server **are not universally standardized across all drivers**. `setClientInfo` may throw `SQLClientInfoException` or record client-side metadata only depending on the driver. Never assume this call updates session labels identically across PostgreSQL, MySQL, and SQL Server.

### 11.2. Be Careful with Connection Pools

If you attach `requestId` or `transactionId` to **DB session state**, remember that physical connections are reused:

```text
Request A -> borrows connection P -> sets tag A -> returns to pool
Request B -> borrows connection P -> tag not reset
B's DB logs may be misattributed to A
```

Therefore:

1. Prefer **stable application-level labels** for general session state.
2. If per-request tags are needed, use DB-supported **transaction-local** mechanisms where appropriate, or guarantee tag reset in `finally` before returning the connection.
3. Do not rely on JDBC `Connection.close()` resetting every vendor-specific attribute; verify your pool and driver policy.
4. Never place sensitive IDs or unvalidated user input into SQL comments or session metadata.
5. If a tag cannot be reset due to a broken connection, let the pool discard or recover the connection per policy.

### 11.3. SQL Comments and Query Fingerprints

Some systems inject SQL comments into statements to link app logs with DB logs:

```sql
/* app=orders operation=mark_paid */
UPDATE orders SET status = 'PAID' WHERE order_id = ?;
```

This is an **example of a fixed comment**, containing no per-request ID or user data. Injecting a per-SQL varying `requestId` can cause:

- Proliferation of SQL text variants in logs or plan caches depending on DB/driver.
- Exposure of IDs to systems authorized to read DB logs.
- Rapid growth in log volume and cardinality.
- SQL injection or comment-breakout risks if raw untrusted input enters comments.

Do not treat SQL comments as a standard JDBC trace-propagation mechanism. If used, rely on vetted libraries/infrastructure, enforce sanitization policies, and measure impact on prepared statement caching and plan reuse.

## 12. Metrics: Never Use requestId as a Label

A common operational mistake is turning every correlation ID into a **metric label**:

```text
jdbc_query_duration_ms{
    requestId="uuid-1",
    transactionId="uuid-2",
    sqlOperationId="uuid-3"
}
```

With 100,000 distinct requests, those three fields can generate hundreds of thousands or more separate time series. That is the **high-cardinality** problem, driving up storage, RAM, and metric query times.

Instead, metrics should use **bounded-value labels**:

| Metric | Recommended labels |
|---|---|
| `jdbc_connection_acquire_seconds` | `pool`, `outcome` |
| `jdbc_sql_duration_seconds` | `operation`, `db_system`, `outcome` |
| `jdbc_transaction_duration_seconds` | `operation`, `outcome` |
| `jdbc_sql_errors_total` | `operation`, `sqlstate_class` |
| `jdbc_pool_connections` | `pool`, `state` |
| `jdbc_batch_size` | `operation` |
| `jdbc_result_rows` | `operation` |

Depending on your observability stack, names and units may differ, but the rule holds: **never use requestId, transactionId, sqlOperationId, email, user ID, or SQL text with literals as metric labels**.

If your backend supports *exemplars*, you can link a metric observation to a sampled trace ID via the backend's mechanism without turning the trace ID into a primary label across all series.

### 12.1. Grouping Errors by SQLState Class

`SQLException.getSQLState()` can return a 5-character code, such as:

- Class `08`: connection exception.
- Class `22`: data exception.
- Class `23`: integrity constraint violation.
- Class `40`: transaction rollback / serialization / deadlock per standard semantics.

However, SQLState can be `null`, vendor-specific, or vary by driver. In metrics, typically group by the **first two characters** or a bounded application-defined classification; avoid using the full error message as a label.

For investigating an individual failure, logs and traces may store the **full SQLState and vendor code** alongside correlation IDs under proper access control.

## 13. Errors, Rollback, and Indeterminate Commit Outcomes

### 13.1. Do Not Log “Transaction Failed” Simply Because One SQL Failed

If an `UPDATE` throws a constraint error, the service may roll back the transaction cleanly. Accurate event structure:

```text
jdbc.operation.finished
  operation=orders.mark_paid
  sqlOperationId=Q1
  outcome=failed
  sqlState=23xxx

jdbc.transaction.finished
  transactionId=T1
  outcome=rolled_back
```

From this we can conclude **the application called rollback and the DB responded successfully** in the modeled flow. However, if another repository inside the same transaction emitted a queue message or called an HTTP endpoint, JDBC rollback does not undo external side effects.

### 13.2. Commit Failures Can Leave State UNKNOWN

```text
Service: COMMIT sent to DB
    |
DB may have completed the commit
    |
Network drops before response reaches Java
    |
Connection.commit() throws SQLException
    |
Client cannot know for sure whether commit succeeded
```

This case requires a distinct event:

```text
event=jdbc.transaction.finished
outcome=commit_outcome_unknown
transactionId=T1
requestId=R1
sqlState=08006
```

**Do not** overwrite this into `ROLLED_BACK` merely because `rollback()` was called after the error. If the server already committed, a subsequent rollback cannot undo that transaction. This is where idempotency keys, business IDs, and DB state reconciliation are essential.

Also distinguish `rollback_failed` from `commit_outcome_unknown`. A transaction can fail on SQL before commit and then fail during rollback on a dead connection; that outcome must likewise be recorded cautiously rather than assuming it reverted cleanly.

### 13.3. Exception Chains and Cleanup Failures

`SQLException` exposes `getSQLState()`, `getErrorCode()`, and `getNextException()`; Java `Throwable` exposes `getCause()` and `getSuppressed()`. When rollback, statement close, or connection close fails alongside a primary failure, preserve the root error and attach subsequent errors via `addSuppressed(...)` instead of logging only the last message.

Do not automatically retry every error with SQLState class `08` or subclass `SQLTransientException`. If the failure happened **after the server may have executed a write**, retrying without idempotency risks duplicate side effects.

Correlation IDs let you find **all attempts** and inspect persisted business IDs, while retry eligibility must be dictated by the data contract and transaction state.

## 14. Real-World Scenario: Tracing a Slow Request Through Logs

Suppose an order-processing request emits these events:

```text
10:00:00.000 request.started
  requestId=R-123 traceId=abc... operation=payment.confirm

10:00:00.020 jdbc.connection.acquired
  requestId=R-123 transactionId=T-11
  pool=orders-pool durationMs=19

10:00:00.023 jdbc.operation.finished
  requestId=R-123 transactionId=T-11
  sqlOperationId=Q-1 operation=orders.mark_paid
  durationMs=3 rows=1 outcome=success

10:00:00.047 jdbc.operation.finished
  requestId=R-123 transactionId=T-11
  sqlOperationId=Q-2 operation=order_audit.record_paid
  durationMs=24 rows=1 outcome=success

10:00:00.063 jdbc.transaction.finished
  requestId=R-123 transactionId=T-11
  outcome=committed durationMs=43

10:00:00.068 request.finished
  requestId=R-123 status=200 durationMs=68
```

This is **illustrative data**, not real logs from a production system. An operator can:

1. Search `requestId=R-123` to gather every in-process event.
2. Look up `traceId` in the tracing backend if available to check across services.
3. Filter `transactionId=T-11` to verify both SQL statements belonged to the same transaction attempt.
4. Compare `durationMs` across acquire, both SQL operations, and the transaction to locate slowness.
5. Inspect `sqlOperationId=Q-2` if cross-referencing a specific statement in driver/DB logs.
6. Confirm `commit()` succeeded before the request returned HTTP 200.

If Q-2's `jdbc.operation.finished` reported `sqlState=23505`, also check `jdbc.transaction.finished` to verify whether rollback was confirmed. **Never stop investigation at an isolated SQL error.**

### 14.1. When Logs Show Context Skew

Suppose logs show:

```text
request.started requestId=R-200
jdbc.operation.finished requestId=R-199
request.finished requestId=R-200
```

Possible causes:

- Previous request's MDC was not cleared when the thread pool reused a worker thread.
- Async work lacked proper context propagation.
- A repository generated a new ID instead of using the caller's context.
- Logs arrived out of order and lacked a stable linking ID.
- A `DataSource` wrapper or interceptor set context asymmetrically.

Cross-check thread names, parent spans, message/job IDs, and context-capture points. Never conclude R-200's transaction used R-199's data from one log line alone; it may be an **observability tagging bug** that must be verified before treating it as a business defect.

## 15. Which Behaviors Should Dashboards and Alerts Track?

Correlation IDs help investigate individual incidents, whereas dashboards and alerts should rely on aggregate metrics:

| Signal | What to watch | Suggested action |
|---|---|---|
| p95/p99 connection acquisition rising | Pool saturation, slow connection opens | Check active/idle/pending, DB connect time |
| Transaction duration rising | Transactions holding connections/locks too long | Filter by operation, hunt long-running txs |
| SQLState class `08` errors rising | Network/driver/DB failures | Check network, failover, health |
| Constraint `23` errors rising | Business input issues, data conflicts | Locate operation/fixture and inspect validation |
| Rollback rate rising | Fraction of transactions failing | Group by operation and root cause |
| `commit_outcome_unknown` > 0 | Requests requiring reconciliation | Trigger reconciliation workflow |
| Batch partial failures rising | Bad input batch or changed batch policy | Inspect counts, chunks, idempotency |
| ResultSet consume taking long | Queries returning many rows, slow downstream | Check fetch, mapping, backpressure |
| Telemetry loss rising | Logging/tracing overloaded or failing | Inspect exporter/queues and fallback metrics |

Never create separate alerts per `requestId` or `sqlOperationId`. Alerts should state “operation=orders.mark_paid error rate > threshold” or “pool=orders-pool acquisition p99 too high”; once alerted, on-call engineers use correlation IDs to drill into specific requests.

### 15.1. Measurement Precision

`System.nanoTime()` measures **elapsed durations**. Never use `System.currentTimeMillis()` as a monotonic latency clock: system clocks can jump.

If logs display integer milliseconds, operations faster than 1 ms appear as `durationMs=0`. For short operations, retain `durationNanos` or decimal precision, keeping dashboard units consistent.

Across multi-server systems, comparing absolute timestamps requires attention to clock synchronization. **Trace parent/child links and correlation IDs** are generally far more reliable than sorting log lines across hosts to the millisecond.

## 16. Testing Correlation Across Layers

### 16.1. Unit Testing with an In-Memory Event Sink

To test observability without a real database, define an internal interface:

```java
@FunctionalInterface
interface JdbcEventSink {
    void record(JdbcEvent event);
}

record JdbcEvent(
        String requestId,
        String traceId,
        String transactionId,
        String sqlOperationId,
        String operation,
        String outcome,
        long durationNanos
) {}
```

This is a **design skeleton**; in a real application, replace `System.Logger` from section 6 with an adapter accepting `JdbcEventSink`. Tests create a sink backed by `ArrayList<JdbcEvent>` to verify:

- Both SQL operations in the same transaction share one `transactionId`.
- Each SQL statement receives its own `sqlOperationId`.
- `requestId` remains intact from controller to repository.
- A transaction retry creates a new `transactionId` while staying linked to the same `businessOperationId`.
- On failure, the corresponding failure and rollback/unknown events are emitted.
- No sensitive bind values appear in events.
- Logging failures never alter the transaction outcome.

If tests run in parallel, use a thread-safe collection or give each test an isolated sink; never share an unsynchronized global `ArrayList` across concurrent threads.

### 16.2. Integration Tests with a Real DataSource and DB

| Scenario | How to test | Expectation |
|---|---|---|
| Valid order update | `markOrderPaid(context, 101)` | Two successful SQL operations; one committed transaction |
| Non-existent order | Pass missing ID | Update returns 0 rows; service rolls back; no audit row inserted |
| Already PAID order | Call twice with same ID | Second call does not update; gets a new transaction ID |
| Audit insert fails | Trigger constraint error on audit in test DB | Prior update rolls back with audit; request/tx IDs stay consistent |
| SQLException on execute | Fault injection or invalid test statement | SQLState/vendor code logged; original error preserved |
| Successful rollback | Service throws before commit | `rolled_back` event emitted and DB holds no uncommitted changes |
| Failed rollback | Controlled proxy/fault test | `rollback_failed` event; exception chain preserves root error |
| Error around commit | Fault injection on test DB/network | `UNKNOWN` outcome; never asserts rollback |
| Error after commit | Connection close or cleanup fails | Separate `committed` event and cleanup error |
| Multiple SQL in one tx | Add third repository operation | Same `transactionId`, distinct `sqlOperationId`s |
| Concurrent requests | Run on executor/HTTP test | Distinct `requestId`s; no MDC/context bleed |
| Reused thread pool worker | Request A then B on single worker | B's logs carry no IDs from A |
| Business retry | Two transaction attempts for one business op | Scoped request/tx/op IDs; idempotency avoids duplicate effect |
| Shared physical DB connection | Borrow/return through pool across requests | Session tags do not leak; connection reset/controlled |
| Multi-row SELECT | Iterate full result and early exit in two cases | Accurate consumed row count; resources closed |
| Multi-item batch | Batch with mid-batch item failure | Accurate batch diagnostics; commit verified via DB |
| Telemetry backend error | Event sink throws `RuntimeException` | Transaction outcome unchanged; fallback alert if designed |

**DB state assertions** must query from an independent connection after the transaction finishes—never assume `rows=1` in logs means data survived a rollback.

### 16.3. Testing Metric and Log Safety

- Send 1,000 requests with 1,000 distinct IDs: the number of **metric series** per operation must not grow with `requestId` count.
- Verify logs contain no raw passwords, tokens, full query parameters, or PII.
- Send correlation headers containing newlines/delimiters into the controller: validation must reject them or replace with a fresh ID before logging.
- When traces are sampled, unsampled requests must still emit valid `requestId`s in application logs per policy.
- Temporarily disable the DB in test: service records an acquire failure; never fabricates “SQL executed” events when no connection was obtained.
- Submit the same business operation twice with the same idempotency key: logs show two separate attempts while DB state is not duplicated per contract.

## 17. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging only `SQLException.getMessage()` | Cannot link error to request/tx | Add context and stable operation names |
| Reusing one ID for request, transaction, and every SQL | Cannot distinguish multiple txs/statements | Scope IDs cleanly with parent–child hierarchy |
| Attaching `transactionId` to auto-commit SQL | Falsely implies multi-statement atomicity | Scope transactions strictly to actual boundaries |
| Generating a fresh `requestId` inside each repository | Breaks event chain | Propagate `RequestContext` from entry point |
| Logging full SQL and bind values | Data leaks and inflated log costs | Stable query shapes, redaction, access controls |
| Using `requestId` as a Prometheus label | Cardinality explosion | Use operation/outcome/pool labels |
| Leaving MDC populated after request | Request B logs carry A's ID | `try/finally` cleanup and snapshot/restore |
| Assuming `ThreadLocal` crosses executors | Async tasks lose context | Framework propagation or explicit parameter passing |
| Storing `requestId` on pooled connection without reset | DB session logs misattribute requests | Transaction-local tags/reset, verify pool behavior |
| Logging SQL success as committed | Wrong when rollback or commit error occurs | Separate commit/rollback outcome events |
| Labeling every `SQLException` as `rolled_back` | Hides indeterminate outcomes | Distinguish pre-commit, rollback, and commit unknown |
| Issuing new IDs on business retry without idempotency | Cannot reconcile duplicate side effects | Separate `businessOperationId`/`idempotencyKey` |
| Double-counting auto + manual JDBC spans | Dashboard doubles latency/counts | Audit instrumentation and span scopes |
| Not logging acquisition time | Pool waits go unseen | Measure `getConnection()` separately |
| Measuring only `executeQuery()` | Misses fetch/mapping time | Measure result consumption |
| Logging every row of million-row scans | Log I/O slows down the system | Sampling and aggregate events |
| Assuming `setClientInfo` works on every driver | DB drops tags or throws at runtime | Verify driver behavior; fall back to app logs |
| Using unsynchronized host timestamps for latency | Wrong event ordering | Local monotonic timers + tracing context |

## 18. Implementation Checklist

Before rolling out correlation in a real JDBC application, verify:

1. **Entry point:** does every HTTP request or job have a valid `requestId` generated/accepted at a trusted boundary?
2. **Tracing:** are `traceId`/`spanId` taken from a standard tracing SDK with propagation across services and threads?
3. **Transaction boundary:** does `transactionId` represent exactly one transaction attempt without reuse across retries?
4. **SQL boundary:** does every statement/batch execution get its own `sqlOperationId` and stable operation name?
5. **Ownership:** do all SQL statements in a transaction share one owner-managed `Connection`, with repositories never committing/closing caller-supplied connections?
6. **Key events:** do you log acquire, SQL success/failure, result consumption, commit, rollback, and cleanup errors?
7. **Clear outcomes:** do events distinguish `COMMITTED`, `ROLLED_BACK`, `COMMIT_OUTCOME_UNKNOWN`, and `ROLLBACK_FAILED`?
8. **SQLState:** are full `SQLState`/vendor codes captured in diagnostic logs while metrics use bounded classes only?
9. **Security:** are IDs opaque, headers validated, and credentials, SQL literals, tokens, payloads, and PII excluded from logs?
10. **Async:** is context captured/restored cleanly so MDC never leaks across worker threads or requests?
11. **Pool:** do session/client-info tags avoid carrying stale request IDs across connection reuse?
12. **Metrics:** are label cardinalities bounded, with no `requestId`/`transactionId`/`sqlOperationId` labels?
13. **Performance:** have you measured telemetry overhead, throughput, sampling, and per-row logging risks?
14. **Integration tests:** have you verified event sequences against the real driver, DB, and pool across error/rollback/commit-unknown paths?
15. **Reconciliation:** do business keys/idempotency exist to resolve indeterminate commits and retries?

## 19. Practice Exercises

### Exercise 1 — Tracing a Two-Statement Transaction

Using `ObservableOrderService` from section 6:

1. Create both test tables and a `PENDING` order.
2. Generate a `requestId` and obtain a `traceId` if available.
3. Call `markOrderPaid` once.
4. Collect logs and identify two distinct `sqlOperationId`s sharing the same `transactionId` and `requestId`.
5. Run a `SELECT` on a new connection to confirm the order status and audit row committed.
6. Call again on the already `PAID` order; inspect the new request/transaction attempt and the zero-rows-updated failure path.

### Exercise 2 — Failing the Second SQL Statement

In the test schema, add a constraint forcing `INSERT order_audit` to fail for selected inputs. Then:

1. Run the transaction transitioning an order from `PENDING` to `PAID`.
2. Observe `orders.mark_paid` reporting success while `order_audit.record_paid` fails.
3. Verify the rollback event and confirm via a fresh `Connection` that `orders` **remains PENDING**.
4. Explain clearly why the first SQL reported success yet the transaction did not commit.
5. Make the logging backend throw an exception; verify telemetry failures do not alter the business outcome.

### Exercise 3 — Debugging Thread Pool Context Bleed

Submit two tasks A and B onto a single-worker-thread executor:

1. Assign different `requestId`s to A and B.
2. Intentionally omit MDC cleanup in an adapter and observe B's logs picking up A's ID.
3. Fix it using `try/finally` and framework context propagation.
4. Re-implement using explicit `RequestContext` passing and compare.
5. Never share the same `Connection` between the two tasks.

### Exercise 4 — Distinguishing Logging from Metrics

Issue 5,000 test repository calls with distinct `requestId`s but only two operation names:

- `orders.mark_paid`
- `orders.read_for_export`

Confirm logs/traces can locate individual requests when retained, while aggregate metrics grouped by operation/outcome do not spawn 5,000 time series per `requestId`. Report resource costs with full logging enabled versus sampling.

### Exercise 5 — Simulating an Indeterminate Commit Outcome

In a test database environment with controlled fault injection:

1. Create a fixed business key/idempotency key.
2. Drop the connection around `commit()`.
3. Emit `commit_outcome_unknown` instead of definitively logging `rolled_back`.
4. Query via a new `Connection` once the DB recovers to determine whether the business change persisted.
5. Retry per idempotency policy and verify no duplicate effect occurs.

Never run network-drop experiments on production or disrupt real user resources.

## 20. Key Takeaways

- **Correlation IDs must match their scope:** `requestId` per request, `traceId` per distributed trace, `transactionId` per transaction attempt, and `sqlOperationId` per SQL execution.
- **Application-generated IDs are not DB transaction IDs.** When correlating with DB logs, verify driver/session semantics instead of assuming `setClientInfo` works everywhere.
- **Multiple SQL statements in one transaction share a Connection and transactionId, each with its own sqlOperationId**; retries need fresh attempt IDs alongside a stable business/idempotency key.
- **Log SQL execution separately from commit/rollback.** A succeeding statement can still be rolled back, and a commit error can leave an indeterminate outcome.
- **Propagate context explicitly or via framework-supported propagation**, always cleaning up MDC when threads are reused.
- **Metrics use bounded labels; logs/traces carry correlation IDs per policy.** Never use `requestId` as a metric label.
- **Observe performance at accurate boundaries:** connection acquisition, statement execution, `ResultSet` consumption, commit/rollback, and connection held.
- **Never log secrets or personal data**; control client inputs, retention, sampling, and observability access permissions.
- **Trust transaction outcomes only after proper verification**, combining logs/traces with DB reconciliation queries and idempotency when commit outcomes are unknown.
