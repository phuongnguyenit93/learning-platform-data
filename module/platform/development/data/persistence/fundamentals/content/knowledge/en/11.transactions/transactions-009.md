# Handling Errors Before Commit, During Commit, and After Commit

In an application with **persistence**, transaction errors are not classified solely by exception type. **When an error occurs relative to `COMMIT`** determines what the application knows for sure about persisted data, whether `ROLLBACK` still has meaning, and which operations can be safely retried.

This lesson belongs to the **Transactions** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module aims to build understanding of durable data storage principles, schema design, queries, indexes, transactions, isolation, and concurrency control; as well as building Java persistence boundaries, handling connection errors, schema evolution, security, backups, and performance tuning. Within this lesson, we focus on the lifecycle of **a single database transaction**, failures around the commit boundary, and coordinating them with Java applications.

Examples use SQL and JDBC in common practical styles; specific behavior illustrations reference **PostgreSQL**. Details of SQLSTATE, savepoints, locks, durability, and commit acknowledgments may vary across DBMSs and operational configurations.

## 1. Why Must Three Error Timings Be Distinguished?

Consider the API `POST /orders` creating an order and a notification request record. Both rows are inserted within the same transaction:

```text
BEGIN
  INSERT orders(...)
  INSERT outbox_events(...)
COMMIT
  -> return response to caller
  -> another process dispatches notification from outbox
```

There are three distinct scenario groups:

| Timing | Example | What the Application Can Know | Primary Handling Direction |
|---|---|---|---|
| **Before commit** | Data validation failure, SQL error, deadlock during update | Since `COMMIT` was never issued, changes from this transaction have not been committed by this process | `ROLLBACK` or let the transaction abort, fix the cause; retry only when appropriate |
| **During commit** | Deferred constraint check fails; connection drops while awaiting `COMMIT` acknowledgment | May **know it was rejected**, or **not know the final outcome**, depending on the actual response | Distinguish confirmed rejection from indeterminate outcome; reconcile before retrying |
| **After a confirmed successful commit** | Sending HTTP response fails, emitting event fails, building DTO fails | DB confirmed commit per system semantics and durability configuration | Cannot roll back an already committed transaction; continue or compensate per business rules |

**Two easily confused situations**: (1) an exception thrown from `connection.commit()` does not always prove the transaction rolled back; (2) an error occurring in Java code *after* `commit()` returns successfully does not turn the committed transaction into a failed one.

## 2. State Model: Reality in the DB vs. What the Caller Knows

When designing error handling, separate **actual state in the DB** from **the application's level of certainty**.

```mermaid
flowchart TD
    A[BEGIN: open transaction] --> B[Execute SQL statements]
    B -->|Error before COMMIT| C[ROLLBACK or abort transaction]
    B -->|SQL statements complete| D[Send COMMIT]
    D -->|DB confirms success| E[COMMITTED]
    D -->|DB confirms rejection| F[NOT COMMITTED]
    D -->|Lost confirmation or connection drop| G[OUTCOME UNKNOWN at caller]
    G --> H[Reconcile by operation ID]
    H -->|Found committed result| E
    H -->|Verified not committed| F
    H -->|Insufficient evidence| I[Keep pending reconciliation state]
    E --> J[Post-commit operations]
    J -->|Error| K[Recover via post-commit workflow]
```

`OUTCOME UNKNOWN` is **the caller's epistemic state**, not a third state the DB must persist on disk. A local transaction ultimately either committed or did not; the issue is that the application may not have received reliable proof. In systems using **distributed transactions/2PC**, the concept of *in-doubt* has its own specific meaning; do not equate it with a simple JDBC connection timing out.

From this follow three foundational principles:

1. **Before `COMMIT` is sent**, knowing the transaction is held under `autoCommit=false`, the application can proactively roll back uncommitted work.
2. **After `COMMIT` is sent without a definitive reply**, calling `rollback()` on the old connection, closing the connection, or returning HTTP 500 is **not proof** that commit did not occur.
3. **Once successful commit confirmation is received**, subsequent error handling must rely on a new transaction, idempotent operations, or a compensating business action; you cannot reverse the prior commit with `ROLLBACK`.

## 3. Errors Before Commit: Discarding Unfinished Work

### 3.1. Typical Causes

Pre-commit errors can arise from inputs or from the system:

- **Immediate constraint violations:** foreign keys, `NOT NULL`, `CHECK`, `UNIQUE` (when not deferred).
- **Concurrency conflicts:** deadlocks or serialization failures; sometimes the entire transaction must be aborted and retried from the start.
- **Query errors:** syntax errors, wrong parameter types, statements exceeding resource limits, or timeouts.
- **Application-layer errors:** business validation failures, Java exceptions thrown while mapping or checking data.
- **Connection loss before commit:** uncommitted changes on the old connection do not become a committed transaction merely because the application lost connectivity; the DB usually aborts an open transaction when the session ends, though resource release timing may lag.

For example, transferring money between two accounts must happen within the same transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE id = 101 AND balance >= 500000;

-- Application must check affected rows = 1.
UPDATE accounts
SET balance = balance + 500000
WHERE id = 202;

-- If any step is invalid, ROLLBACK instead of COMMIT.
COMMIT;
```

If the debit returns `0` rows, the application must treat the balance condition as unmet and **stop before commit**. Also ensure the destination account exists and affected row counts match expectations; never assume that SQL running without throwing an exception means the entire business logic succeeded.

### 3.2. Rollback and Transaction State After an Error

In PostgreSQL, an ordinary statement error inside a transaction block can put the transaction into an *aborted* state: subsequent SQL statements are rejected until `ROLLBACK`, or a suitable `ROLLBACK TO SAVEPOINT`. This rule is **not identical** across all DBMSs.

```sql
BEGIN;
SAVEPOINT before_optional_change;

-- An optional operation that may violate a constraint.
INSERT INTO customers (id, email) VALUES (7, 'duplicate@example.com');

-- If the INSERT fails, the application can execute:
ROLLBACK TO SAVEPOINT before_optional_change;

-- Then continue valid operations and COMMIT,
-- or ROLLBACK everything if the error affects business correctness.
```

`SAVEPOINT` can preserve work done before the marker, yet **does not itself decide** whether continuing is business-valid. For atomic operations such as money transfers, handling errors by skipping the failed part and committing anyway is usually wrong; roll back everything if invariants cannot be preserved.

### 3.3. What Unit Must Pre-Commit Retries Repeat?

Certain errors are transient, such as `serialization_failure` (PostgreSQL SQLSTATE `40001`) or `deadlock_detected` (`40P01`). For these errors, you normally must **re-execute the entire transaction**, including reads and business decisions depending on DB state, in a fresh transaction. Re-running only the final `UPDATE` statement may use stale data and break invariants.

Conversely, error `23505` (`UNIQUE` violation) or invalid input data will not become valid simply by retrying. When `23505` occurs on an idempotency key, look up the original request's outcome and verify matching payloads rather than treating every key collision as a business failure.

Apply a **retry attempt cap**, backoff with jitter, and request deadlines. Each retry must use a new transaction; avoid infinite loops that amplify contention or overload the DB.

## 4. Errors During Commit: When Outcomes Can Be Indeterminate

`COMMIT` is not just "flipping a flag" on the client. The DBMS may have to validate deferred constraints, finalize the transaction, write commit records to recovery logs, and send confirmation per its durability configuration. Therefore, errors around commit fall into two cases.

### 4.1. DB Explicitly Rejects Commit

For example, PostgreSQL supports **DEFERRABLE INITIALLY DEFERRED** foreign-key constraints. Queries can run inside the transaction, while constraint errors are reported only at `COMMIT`:

```sql
CREATE TABLE departments (
    id BIGINT PRIMARY KEY
);

CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    department_id BIGINT REFERENCES departments(id)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;
INSERT INTO employees (id, department_id) VALUES (1, 999);
-- departments.id = 999 does not exist yet.
COMMIT; -- Foreign-key check fails: transaction is not committed.
```

If the DB **returns a definitive constraint error** and the application receives that response, the application has grounds to treat the transaction as rejected. Serialization errors can also be detected at commit depending on DBMS and isolation level. Classify based on the **actual returned information**, not solely on the fact that the exception came from `commit()`.

### 4.2. Connection Drop or Timeout During Commit

Consider this communication flow:

```text
Application                          Database
    |  COMMIT -----------------------> |
    |                                | Commit recorded successfully
    |               X  <------------- | Response lost due to connection drop
    |  receives SQLException/timeout |
```

From the application's perspective, the observable result looks identical to a different case:

```text
Application                          Database
    |  COMMIT ----X                   |
    |  connection breaks before DB    | Never receives COMMIT
    |  receives command               | Transaction not committed
```

In both cases, the caller may only see an `SQLException`, network error, or timeout. **You cannot conclude with certainty from that exception** whether the DB committed or not. Calling `rollback()` after `commit()` may have already been processed does not undo a completed commit; the connection may already be broken so it cannot even send a rollback command.

The accurate status to report up to the business layer at this moment is **indeterminate / pending reconciliation**. Never automatically create a second order or issue a second transfer under a new identifier simply because the first request timed out.

### 4.3. Limits of Commit Confirmation and Durability

Normally, a successful `COMMIT` confirmation from the DB indicates the transaction committed per DB guarantees and **current durability configuration**. For instance, PostgreSQL with `synchronous_commit=off` can return confirmation before the commit record is durably flushed; a server crash right afterward can lose a transaction that was reported as successful. Replication and failover configurations also affect result observability.

Therefore, "commit succeeded" is an assertion grounded in system contracts and configuration, not an absolute promise against every possible form of data loss. For financial workflows or high-durability requirements, explicitly verify and test WAL, synchronization, and DB recovery policies.

## 5. Errors After Commit: Data Is Finalized, Subsequent Work Must Recover

After `commit()` returns successfully, several operations can still fail:

- The API fails to send the HTTP response to the client; the client sees a timeout even though the order was created.
- Sending an email, updating a search index, or publishing an event fails.
- Application code building a DTO, writing logs, emitting metrics, or running post-commit callbacks throws an exception.
- The application process crashes between commit and the next step.

These errors **do not change the confirmed commit outcome**. `ROLLBACK` at this point cannot delete already committed records; if business rules require reversing the stored effect, a new **compensating transaction** is needed, with its own concurrency controls and audit trail.

Example: an order was created, yet sending the email failed. An unreliable handling pattern is:

```text
commit order succeeded
send email -> error
return API 500, client retries -> creates another order
```

A safer approach is storing the **intent to send email** in an outbox table inside the same order-creation transaction. After commit, a worker reads and sends notifications. If sending fails, the worker can retry without creating a new order.

Distinguish DB transactions from systems outside the DB: **a local `COMMIT` does not encompass emails, HTTP requests, brokers, or payment gateways**. If coordinating across multiple systems is required, design consistency protocols, idempotency, and recovery; never assume Spring `@Transactional` will automatically roll back effects already applied in external systems.

## 6. Idempotency: The Foundation for Handling Indeterminate Commits

**Idempotency** at the business level means submitting *the same logical request* multiple times produces no new side effects beyond the first execution. It matters more than knowing which exception class was thrown, because clients can retry after connection loss even following a successful commit.

### 6.1. Using a Stable Operation ID per Logical Request

The client generates a unique `operation_id`, such as a UUID, and **keeps the same ID** across every retry of that request. The server stores this ID with a unique constraint inside the same transaction that writes business data.

```sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id UUID NOT NULL UNIQUE,
    request_hash TEXT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (operation_id, event_type)
);

BEGIN;

INSERT INTO orders (operation_id, request_hash, customer_id, status)
VALUES (:operation_id, :request_hash, :customer_id, 'CREATED');

INSERT INTO outbox_events (operation_id, event_type, payload)
VALUES (
    :operation_id,
    'OrderCreated',
    jsonb_build_object('operationId', :operation_id, 'customerId', :customer_id)
);

COMMIT;
```

Parameters `:operation_id`, `:request_hash` are illustrative notation; in plain JDBC, convert them to `?` placeholders and bind proper types.

`request_hash` helps detect clients reusing an ID while sending a **different payload**. Compute the hash from a canonical, stable representation of business-significant fields; depending on the system, you can also store the request copy for verification and auditing. Never accept an old ID with different content merely because a record exists.

The `UNIQUE (operation_id)` constraint prevents two concurrent transactions from both creating a business record for the same ID. If a retry hits a collision, the server must read back the original record, verify `request_hash`, and return the appropriate outcome rather than immediately generating a new operation ID.

**Scope of guarantee:** a unique key in one DB only guarantees no two rows share that key in that DB. It does not prove every operation outside the DB happened exactly once. If an operation requires multiple records or multiple systems, clarify transaction boundaries and deduplication mechanisms for each participant.

### 6.2. Reconciling Outcomes After Timeout

When commit confirmation is not received, client/server can look up by `operation_id` on the authoritative data source:

```sql
SELECT id, operation_id, request_hash, status
FROM orders
WHERE operation_id = :operation_id;
```

If an already committed order is found with the **same request hash**, return the result of the original operation. If the same ID is found with a different hash, return a request-conflict error. If no record is found yet, **do not rush to conclude** the original transaction definitely failed: that transaction might still be in flight, results might not yet be visible, or a replica read might be lagging.

A safe approach combines a `UNIQUE` constraint with a retry workflow that preserves the ID. Writing again may wait for a competing transaction to finish or receive a unique-key error, yet will never create two records with the same `operation_id`. If systems remain uncertain (network partition, failover), hold in a reconciliation-pending state, enforce time limits, and escalate to manual handling when needed. For hard-to-reverse operations, **never use the absence of a single `SELECT` row** as proof to replay external side effects.

Query the primary or a read source with suitable consistency; a lagging replica may not reflect newly committed data. Manage idempotency-key retention according to practical retry windows: purging keys too early turns a late retry into a fresh request.

## 7. Structuring Error Handling in JDBC and Spring

### 7.1. Control Flow of a JDBC Transaction

For a local transaction, the logic can be described with the following pseudocode:

```text
operationId = stable ID of logical request
connection = open new connection
setAutoCommit(false)

try:
    write business rows + outbox rows in the same transaction
catch error BEFORE calling commit:
    roll back if connection is still usable
    classify error: bad data / conflict / transient error
    return matching result; bounded retry if permitted

try:
    commit()
catch error DURING commit:
    if DB returns definitive rejection evidence -> NOT_COMMITTED
    if outcome cannot be confirmed -> UNKNOWN
    reconcile operationId before deciding to retry

if commit() returns success:
    record COMMITTED
    return response or proceed to post-commit work
    if post-commit work fails -> recover separately, do not roll back

finally:
    close/reclaim connection; log resource cleanup errors separately
```

In Java, `setAutoCommit(false)` is essential when coordinating multiple SQL statements in one transaction. If omitted, JDBC normally enables auto-commit; each statement can commit independently, defeating the "before commit" meaning for the overall business operation.

The commit-boundary example below uses `writeBusinessAndOutbox` (properly typed `INSERT` statements sharing the same connection) to focus on outcome classification:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

enum TxState { COMMITTED, NOT_COMMITTED, UNKNOWN }

record TxAttempt(TxState state, SQLException cause) {}

public class OrderTransaction {
    private final DataSource dataSource;

    public OrderTransaction(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public TxAttempt create(UUID operationId, long customerId) throws SQLException {
        Connection connection = dataSource.getConnection();
        boolean commitAttempted = false;
        try {
            connection.setAutoCommit(false);
            writeBusinessAndOutbox(connection, operationId, customerId);

            commitAttempted = true;
            connection.commit();
            return new TxAttempt(TxState.COMMITTED, null);
        } catch (SQLException failure) {
            if (!commitAttempted) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                return new TxAttempt(TxState.NOT_COMMITTED, failure);
            }
            // Conservative: no proof of commit success or rejection yet.
            return new TxAttempt(TxState.UNKNOWN, failure);
        } finally {
            // Do not turn connection-closing errors into proof of rollback.
            try {
                connection.close();
            } catch (SQLException closeFailure) {
                // Log/emit metric via the application's actual logger.
            }
        }
    }

    private void writeBusinessAndOutbox(
            Connection connection, UUID operationId, long customerId)
            throws SQLException {
        // PreparedStatements writing orders and outbox_events,
        // along with checking all required business constraints.
    }
}
```

This is an **illustrative state-handling example**, not a complete repository class: data writes are abbreviated; production code must also handle `RuntimeException`, `operationId`/payload validation, pool return errors, deadlines, logging, metrics, and classifying commit errors explicitly rejected by the DB. In the example, every `SQLException` after starting `commit()` is conservatively labeled `UNKNOWN`, though certain errors in practice carry enough evidence to conclude `NOT_COMMITTED`. `NOT_COMMITTED` in the pre-commit branch refers to the **current attempt**; it does not rule out that an earlier attempt with the same `operationId` succeeded.

With connection pools, ensure connections are returned clean per pool contracts; avoid leaking an open transaction to another request. An error during `close()` after a successful commit should be recorded as a resource-cleanup failure, **never changing the label of a confirmed transaction outcome**.

### 7.2. Spring `@Transactional` and Limits of Automatic Rollback

```java
@Transactional
public OrderReceipt placeOrder(CreateOrderCommand command) {
    // Save order and outbox in the same transaction.
    // When the method returns, the transaction interceptor performs commit.
    return orderRepository.saveWithOutbox(command);
}
```

In Spring's proxy-managed transaction model, **commit usually happens after the method body returns**, inside the transaction interceptor. Consequently, a `try/catch` *inside* `placeOrder` will not catch exceptions thrown when the interceptor commits. Callers outside the proxy boundary receive the commit exception and must evaluate the operation's outcome by operation ID.

Under Spring's common defaults, `RuntimeException` and `Error` mark rollback, whereas checked exceptions do not always trigger rollback unless `rollbackFor` or equivalent rules are configured. Rollback can also be marked by a failing child method, resulting in `UnexpectedRollbackException` when the outer layer attempts to commit. Verify your active transaction manager, propagation, proxy calls, and actual rollback configuration.

Do not call external payment services, send emails, or publish directly to a broker expecting `@Transactional` to roll back those effects if SQL fails. When connecting to the world outside the DB, use an outbox and idempotency or an appropriate coordination protocol.

## 8. Transactional Outbox and Handling Errors Outside the DB

The **dual write** problem arises when an application attempts to write to a DB and publish an event as two independent operations:

```text
Case A: DB write succeeds -> crash before publish -> missing event
Case B: publish succeeds -> DB rolls back -> event has no source data
```

**Transactional outbox** bridges the gap between business data and *intent to emit an event* by storing both in a single DB transaction:

```mermaid
flowchart LR
    A[Java service] --> B[DB transaction]
    B --> C[orders]
    B --> D[outbox_events]
    D --> E[Outbox worker]
    E --> F[Message broker]
    F --> G[Consumer]
    G --> H[Inbox/dedupe key]
```

The worker can fail after the broker receives the message and before updating `published_at`; on restart, it may **re-emit the same event**. Therefore, outboxes typically provide *at-least-once* delivery, and consumers must handle duplicates via `event_id` or `operation_id` with a unique constraint inside the consumer's transaction.

Even if a consumer deduplicates, calling an external service outside the DB still requires matching idempotency on that target service. Never claim "exactly once" across multiple systems merely because an outbox is used.

At the post-commit business boundary, clearly define what is complete: `order persisted`, `event queued`, `event published`, `customer notified`. Each milestone has different evidence and retry policies. Returning HTTP 201 may fit when the API contract means *the order has been saved*, not necessarily that the notification was already sent.

## 9. Decision Table When Errors Occur

| Scenario | Conclusion That Can Be Drawn | Recommended Action |
|---|---|---|
| Java validates data and stops before running SQL | No write transaction from this operation | Return input error; do not auto-retry |
| SQL violates `CHECK`/`FOREIGN KEY` before commit | Current transaction did not commit | Roll back; fix data or business rules |
| Deadlock/serialization failure aborted by DB | That attempt did not commit | Bounded retry of the **entire transaction**, keeping the same operation ID |
| DB explicitly returns constraint error at `COMMIT` | Transaction rejected | Do not treat as committed; handle root cause |
| `commit()` times out/drops connection, no confirmation received | **UNKNOWN** | Do not generate new operation ID; reconcile via idempotency key and authoritative state |
| `commit()` returns success, then writing response fails | Committed per DB durability contract | Client retrying same ID receives the stored result |
| Commit succeeds, event publishing fails | Data and outbox remain committed | Worker retries publish; consumer deduplicates |
| Commit succeeds, then business data is found to need reversal | Old transaction is finished | Create compensating/audit transaction; do not call rollback on old transaction |

Note: SQLSTATE and exception types are **signals for classification**, not substitutes for communication context. For example, PostgreSQL uses class `08` for connection errors, `40001` for serialization failure, `40P01` for deadlock, and `23505` for unique violation. A connection error occurring *before calling commit* and one occurring *while waiting for a commit reply* have very different meanings.

## 10. Operations: How to Trace and Reconcile After an Incident?

The system must maintain enough audit trail to answer: "Which logical request occurred, does the DB transaction have a success trace, and which step is awaiting continuation?"

**Propagate identifiers end-to-end:** use `operation_id` for idempotency; add `trace_id`/`request_id` to correlate logs across API, repository, outbox, and consumer. Never use a freshly generated `trace_id` on each retry in place of a business idempotency key.

**Measure distinct states:** pre-commit errors, indeterminate commits, transactions requiring reconciliation, outbox lag, retry counts, duplicate events, and compensating transactions. Log exception causes and timing relative to `COMMIT`, while avoiding logging passwords, tokens, PII, or full sensitive payloads.

**Provide incident resolution paths:** operators need lookup by operation ID, request hash, business records, and outbox; identification of `COMMITTED`, `NOT_COMMITTED`, or `UNKNOWN` outcomes; and mechanisms to hold, retry under control, or escalate to manual handling. For money or asset operations, reconcile immutable ledgers/records and never replay effects solely because a metric reported a timeout.

**Test failure windows:** simulate pre-commit constraint errors; deferred constraints at commit; connection drops while awaiting commit; crashes right after commit before response; worker publishing then crashing before marking sent. Verify row counts per operation ID, balance invariants, reconciliation capability, and retry effectiveness under concurrent load. Not all network faults can be reproduced in a simple unit test; use integration tests and fault injection where appropriate.

## 11. Synthesis Scenario: Payment Times Out

A client submits a payment creation request with `operation_id = A`; the server inserts a payment record and an outbox entry in one transaction. Right at `commit()`, the connection drops; the API returns an *indeterminate* status for that request. The client resends the same operation ID.

Correct handling flow:

1. Look up `A` from the authoritative data source, checking request hash and status; if the record already committed, return the prior result.
2. If `A` is not yet observed, check whether the initial transaction might still be in progress or failover/replication has not stabilized; keep the operation pending reconciliation while evidence is insufficient.
3. If writing again is permitted, **preserve `A`** and let the unique constraint protect the DB write; for external payment providers, also use provider-supported idempotency keys or dedicated reconciliation mechanisms.
4. Once the outcome is determined, continue outbox processing and record observability metrics; never blindly re-run payment with a new ID.

For standard order-creation systems, automated retries may be acceptable after deduplication design is in place. For transfers, payments, or irreversible changes, reconciliation and duplicate-effect prevention must be built into the **API contract and data model** from the start.

## 12. Principles to Remember

- **Before commit:** the open transaction can be discarded; evaluate business errors and whether the entire transaction can be retried.
- **During commit:** distinguish explicit DB rejection from lost confirmation; `SQLException` alone does not tell whether the transaction committed.
- **After a successful commit:** committed effects cannot be rolled back; handle remaining work via retries, outbox, idempotency, or compensating transactions.
- **At every stage:** attach a durable `operation_id` to the logical request; reconcile when outcomes are indeterminate and never blindly replay side effects outside the DB.
- **In Java:** establish clear transaction boundaries, distinguish SQL errors from connection errors, manage JDBC/Spring resources cleanly, and verify behavior under real faults.

Proper transaction error handling means preserving **business correctness when the application no longer knows for sure what happened**. Commit is a critical persistence boundary; idempotency design, reconciliation mechanisms, and post-commit recovery make that boundary resilient against timeouts, network failures, and process crashes.
