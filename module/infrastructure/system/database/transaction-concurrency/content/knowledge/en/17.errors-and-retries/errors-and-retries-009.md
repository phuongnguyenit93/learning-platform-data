# Request Cancellation, Statement Cancellation, and Verifying Transaction Termination

When a user clicks Cancel, a client closes the connection, or an application times out, it does not necessarily mean the database transaction has stopped. The request may only be canceled at the HTTP layer while the SQL statement continues running on the server. Even after a statement is canceled, the transaction may remain open and hold locks. If the application returns the connection to the pool while transaction state is unclear, the next request may receive a connection still carrying the old transaction.

To cancel safely, separate three distinct actions: canceling the application-level request, canceling the currently executing statement, and ending the transaction via `COMMIT` or `ROLLBACK`. Then verify the outcome at the right layer. Cancellation is a control request; rollback or commit determines the data outcome.

## 1. Three Frequently Confused Layers of Cancellation

| Layer | Examples | What is asked to stop | What is not guaranteed |
|---|---|---|---|
| Application request | User clicks Cancel, HTTP request disconnected, cancellation token triggered. | Request processing work or application task. | Running SQL in the database may continue if the application does not propagate cancel signals to the driver. |
| Database statement | JDBC `Statement.cancel()`, query timeout, DBMS cancel/kill command. | Running SQL statement or batch. | The surrounding transaction may stay open; earlier statements may still be pending. |
| Transaction | `ROLLBACK`, full transaction rollback, or closing the session per DBMS behavior. | Uncommitted changes in the transaction. | If commit already completed and the response was lost, a subsequent rollback cannot undo the commit. |

An upper-layer cancellation must propagate downward appropriately. For instance, canceling an HTTP request does not automatically call `Statement.cancel()` in every framework. Conversely, canceling a single `UPDATE` statement does not mean the entire transaction rolled back.

## 2. Distinguishing Request State from Transaction State

A system should track state separately for application work and database transactions. A simple model:

```text
REQUEST_RECEIVED
       |
       v
RUNNING ----------------------+
   |                          |
   | Cancel requested         | Work completed
   v                          v
CANCEL_REQUESTED           COMMITTING
   |                          |
   v                          +----> COMMITTED
STATEMENT_CANCELING          |
   |                          +----> COMMIT_FAILED
   v                          |
STATEMENT_CANCELED            +----> OUTCOME_UNKNOWN
   |                          |
   v                          |
ROLLING_BACK <----------------+
   |
   +----> ROLLED_BACK
   |
   +----> ROLLBACK_FAILED / CONNECTION_DISCARDED
```

This is a conceptual state model. DBMSs may use different internal states, and applications should distinguish at least:

- Cancellation request received.
- Cancel signal sent to driver or database.
- Statement finished or server confirmed cancellation.
- Transaction committed, rolled back, or outcome undetermined.
- Whether the connection is safe to reuse or must be evicted from the pool.

Do not immediately transition the job status to `CANCELLED` the moment the user clicks a button while the database is still processing. Record `CANCEL_REQUESTED` first, then mark `CANCELLED` only after the transaction has rolled back and the system confirms no business result was committed.

## 3. Application-Layer Request Cancellation

At the HTTP or job runner layer, the application typically receives a cancellation signal when the client disconnects, a deadline expires, or a user requests termination. This signal must be propagated down to the code executing the query.

Pseudocode:

```text
handleRequest(request, cancellationToken):
    cancellationToken.throwIfCancellationRequested()

    result = repository.performWork(cancellationToken)

    cancellationToken.throwIfCancellationRequested()
    return result
```

Checking cancellation between steps prevents starting additional work once canceled. However, if `repository.performWork()` is blocked waiting on a long-running SQL statement, checking the token only before and after the call is insufficient. The repository or database driver needs a mechanism to cancel the running statement.

Never assume a client disconnect means the server stopped work. Some servers continue processing after the client socket closes; some frameworks merely stop sending the response. If work must stop to release resources, the application must manage cancellation tokens and link them to database operations.

## 4. Canceling a Running Statement

### 4.1. JDBC `Statement.cancel()`

JDBC provides `Statement.cancel()` to request canceling a currently executing statement if supported by the driver and DBMS. This API is usually called from another thread while the execution thread awaits results.

Illustrative example:

```java
Connection connection = dataSource.getConnection();
connection.setAutoCommit(false);

Statement statement = connection.createStatement();
try {
    // Another thread may call statement.cancel()
    // when the user requests cancellation.
    statement.execute("UPDATE large_table SET ... WHERE ...");

    connection.commit();
} catch (SQLException error) {
    // Handle rollback and connection state in transaction management.
    throw error;
} finally {
    statement.close();
    connection.close();
}
```

This merely illustrates API placement. In a real application, synchronize the lifecycle of `Statement` and the canceling thread; never arbitrarily close or reuse a statement while another thread is executing. Driver cancel support and how signals are sent to the server depend on the product.

`Statement.cancel()` requests statement cancellation. It does not invoke `Connection.rollback()` and does not prove the transaction has ended. After the statement stops, the application must still determine whether the transaction remains valid, was marked errored, or needs rollback.

### 4.2. Query Timeout

JDBC allows setting a statement execution timeout:

```java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setQueryTimeout(15);
    statement.executeUpdate();
}
```

When the timeout expires, the driver attempts to cancel the statement and raises an appropriate error. Timeout precision, how cancellation is dispatched, and how quickly the server actually stops vary across drivers and DBMSs. A timeout is not a guarantee that the entire transaction rolled back.

### 4.3. DBMS Cancel/Kill Commands

Some DBMSs allow sending a statement cancellation signal by session or request ID. Distinguish canceling a statement from terminating a session:

- Cancel query usually tries to stop the current statement while keeping the session.
- Kill/terminate session closes the session and rolls back uncommitted transactions, yet can incur heavy cleanup overhead and affect other operations on that session.

Do not use session termination as a routine cancellation mechanism if the driver already supports cancel. Identify the exact session/request of the target work to avoid killing a connection serving another request.

## 5. Statement Cancellation Does Not Mean Full Transaction Rollback

Suppose a transaction contains three statements:

```sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 1;

UPDATE account
SET balance = balance + 100
WHERE account_id = 2;

INSERT INTO transfer_audit (...);

COMMIT;
```

If the `INSERT` statement is canceled, the two preceding `UPDATE` statements may already have executed inside the transaction without committing. The application must roll back the transaction if business logic requires the entire transfer and audit to succeed together.

Behavior after a statement is canceled depends on the DBMS:

- Some DBMSs mark the current transaction as errored; subsequent statements are rejected until rollback.
- Some DBMSs roll back only the canceled statement and allow the transaction to continue, while prior changes still await commit.
- Some errors or cancellations may render the connection unusable.

Therefore, do not write generic code assuming every database automatically rolls back the entire transaction when a statement is canceled. After an error, explicitly roll back if the transaction is still active and its state is determinable; if unconfirmed, evict the connection from the pool and handle outcomes per driver/DBMS rules.

## 6. Ending the Transaction with COMMIT or ROLLBACK

A transaction only has a definitive data outcome when the system confirms a successful commit or rollback, or has reliable evidence that the server ended the transaction in a specific outcome.

| Outcome | Meaning | Application action |
|---|---|---|
| `COMMIT` confirmed successful | Changes were committed. | Mark work completed; cannot treat operation as canceled merely because client later closed connection. |
| `ROLLBACK` confirmed successful | Uncommitted changes in transaction were discarded. | Mark work rolled back/canceled; release or return connection to pool if state is clean. |
| Statement canceled while transaction remains open | Only current statement stopped; transaction may still hold locks and earlier changes. | Execute rollback or proceed per business rules; do not return connection to pool as if finished. |
| Rollback failed or connection lost | Cannot confirm session/transaction state. | Mark connection unsafe, evict from pool; verify outcome via independent mechanism if needed. |
| Connection lost during commit | Client does not know whether server committed. | Mark outcome unknown and reconcile; do not blindly retry non-idempotent operations. |

### Transaction Management Pattern

The pseudocode below emphasizes distinguishing commit, rollback, and unknown state:

```text
connection = pool.borrow()
outcome = NOT_COMMITTED
connectionReusable = true

try:
    beginTransaction(connection)

    executeWork(connection)
    checkCancellation()

    outcome = COMMITTING
    commit(connection)
    outcome = COMMITTED

catch error:
    if outcome == COMMITTING and connectionLostOrCommitResultUnknown(error):
        outcome = UNKNOWN
        connectionReusable = false
    else:
        try:
            rollback(connection)
            outcome = ROLLED_BACK
        catch rollbackError:
            outcome = UNKNOWN
            connectionReusable = false
            recordSuppressed(error, rollbackError)

    raise error

finally:
    if connectionReusable and outcome in [COMMITTED, ROLLED_BACK]:
        returnCleanConnectionToPool(connection)
    else:
        discardPhysicalConnection(connection)
```

This is pseudocode, not a specific pool's API. In practice, classify errors per driver and DBMS. A serialization error or deadlock can be a clear rejection outcome, while a network failure right during `commit()` can make the outcome unknown.

## 7. The Danger Window: Client Loses Response During COMMIT

The hardest situation occurs when the application sends `COMMIT`, the database commits successfully, yet the connection drops before the client receives the response.

```text
Application              Database
   |                         |
   |------ COMMIT ---------->|
   |                         | Commit transaction
   |                         | Record success
   |<--- response lost ------X
   |
   +-- Client sees timeout/connection loss
```

The client cannot infer from a timeout that commit failed. Nor can it call rollback on a lost connection and assume data was reverted. The transaction might have committed, or the server might never have received the request; the outcome is unknown from the client's perspective.

If the application automatically resends a transfer, order creation, or stock deduction, data could be written twice. A business identifier/idempotency key stored in the same transaction as the main change is needed.

Example:

```sql
CREATE TABLE processed_request (
    request_id VARCHAR(100) PRIMARY KEY,
    result_payload TEXT,
    completed_at TIMESTAMP NOT NULL
);
```

In the same transaction, the application writes the unique `request_id` and business data. When the client does not know the commit outcome, it can use a new connection to query `request_id`:

- If it already exists, the prior transaction recorded the request; return the stored result.
- If it does not exist yet, apply a controlled retry workflow still using the same idempotency key so two transmissions do not create two effects.

Reconciliation must rely on durable committed data, not on in-memory state from the old request.

## 8. Verifying That a Statement Has Stopped

After issuing cancel, the application needs to know whether the statement actually finished. Depending on driver and DBMS, the following signals can be used:

1. The execution thread receives a result or exception from the driver, indicating the statement call finished on the client side.
2. The driver confirms the cancel operation or returns a specific error state; interpret this signal per driver documentation.
3. Database monitoring tools show the session/request is no longer running that statement.
4. A check over an independent connection confirms data or job status matches expected outcomes.

Not every driver offers a separate "server stopped" callback. Normal return from `Statement.cancel()` only indicates the cancel request was sent/processed per driver contract; do not over-extrapolate it as proof the transaction rolled back.

A successful `SELECT 1` on a connection only proves the connection can execute a new query. It does not prove the previous statement rolled back, the old transaction ended, or data was not committed. Confirming data outcomes requires relying on commit/rollback results or durable business reconciliation.

## 9. Verifying That the Transaction and Connection Are Clean

Before reusing a connection, the application or connection pool needs to know:

- No statement is still running on the session.
- The previous transaction committed or rolled back.
- No open transaction remains holding locks or snapshots.
- Session properties have been reset to pool-expected defaults, such as auto-commit, isolation level, schema, role, and session variables.
- The connection remains valid and the driver has not marked it broken.

Do not call `Connection.getAutoCommit()` and conclude the transaction has ended. That method returns the auto-commit mode, not proof that no active transaction remains. Similarly, `Connection.close()` in a pooled environment normally returns the logical connection to the pool; it does not necessarily close the physical session immediately.

A good pool typically rolls back unfinished transactions and resets session state when connections are returned. Nevertheless, if rollback fails, the connection disconnects, or protocol state is no longer reliable, the connection must be discarded instead of handed out to another request.

### Observing from the Database

When server-side verification is needed, use appropriate DBMS monitoring tools to inspect sessions, running queries, transaction states, and wait events. For instance, PostgreSQL has `pg_stat_activity`; SQL Server has session/request and transaction DMVs; other products provide equivalent views.

These views may lag or only show point-in-time snapshots. They are useful for investigating still-running sessions or lock waits, yet the final outcome of a commit operation should still be reconciled via business keys or committed data.

## 10. Differences Across DBMSs

Statement cancellation and post-error transaction states are not uniform across DBMSs. Common characteristics:

| DBMS | Points to note |
|---|---|
| PostgreSQL | Query cancel typically stops the current statement. Inside a transaction block, a statement error normally puts the transaction in an aborted state until `ROLLBACK` or rolling back to a valid savepoint. Inspect the session and resolve errored transactions before reusing the connection. |
| MySQL InnoDB | `KILL QUERY` cancels the current statement; the transaction may remain active and changes from earlier statements may still await commit. `KILL CONNECTION` terminates the session and rolls back uncommitted transactions per engine cleanup. |
| SQL Server | Client cancel/attention can stop a batch or statement; transaction state depends on error and configuration. Check `XACT_STATE()`/`@@TRANCOUNT` while still connected and roll back when needed. |
| Oracle Database | Canceling a SQL statement normally stops the current statement; the uncommitted transaction may remain active with earlier changes intact. Explicitly roll back if intending to cancel the whole transaction. |

This table outlines general behaviors to watch for. Drivers, versions, error types, savepoints, distributed transactions, and configuration can change specifics. Before implementing cancellation, consult official documentation for the exact DBMS and driver.

## 11. Canceling Mid-Way Through Multiple Statements

A transaction may span multiple phases:

```text
BEGIN
  SELECT data
  UPDATE row A
  UPDATE row B
  INSERT audit
COMMIT
```

If cancellation arrives after `UPDATE A` but before `UPDATE B`, the application must decide:

- If steps must be atomic, roll back the entire transaction.
- If a prior commit boundary already occurred, the committed part cannot be rolled back; record partial state and proceed/compensate per business rules.
- If the current statement is merely an optional step, roll back to a savepoint if supported by DBMS and transaction design, then continue along a predefined branch.

A savepoint is not equivalent to a new transaction. Rolling back to a savepoint only undoes changes after the savepoint; earlier changes remain inside the transaction and still require an eventual commit or rollback.

Example:

```sql
BEGIN;

UPDATE orders
SET status = 'PROCESSING'
WHERE order_id = :order_id;

SAVEPOINT optional_step;

-- A secondary step that may be canceled.
UPDATE order_summary
SET recalculated = TRUE
WHERE order_id = :order_id;

-- If only the secondary step failed and business logic allows:
ROLLBACK TO SAVEPOINT optional_step;

-- Transaction is still open; must decide commit or rollback.
COMMIT;
```

Do not use savepoints to hide errors that break core invariants. Only proceed to commit if the remaining state is permitted by business rules.

## 12. Cancellation Tokens and Timeouts Must Be Bounded

A request can have multiple deadlines: HTTP timeout, application deadline, pool acquisition timeout, query timeout, and transaction timeout. These limits must be coordinated so the application has enough time to cancel statements, roll back, and release connections before the request fully closes.

For example, if the HTTP deadline is 10 seconds while the query timeout is 30 seconds, the client may disconnect before the database receives cancel. If the query timeout is 10 seconds yet rollback cleanup needs extra time, the request may expire before the connection is cleaned up.

Design should reserve time for cleanup:

```text
Request deadline:       20 s
  Work/query budget:    16 s
  Cancel + rollback:     3 s
  Response/cleanup:      1 s
```

Numbers are illustrative only. Choose based on real latency and SLAs. Once the deadline expires, the cancellation handler should have a bounded window to send cancel and roll back; if cleanup does not finish, mark the connection for discard and let the DBMS complete session cleanup.

## 13. Do Not Let Cancellation Cause Duplicate Side Effects

Cancellation can happen after the database committed yet before the application sent the response. The user might click again or the client might auto-retry thinking the request failed. Therefore, operations with side effects require an idempotency key or unique business identifier.

A safe workflow typically includes:

1. Client sends a stable operation ID for the logical request.
2. Transaction writes the operation ID and business data changes in the same commit.
3. If the client loses connection, retries use the exact same operation ID.
4. Server checks whether the operation ID was already processed and returns the stored result if present.
5. External side effects are emitted via an outbox or equivalent idempotent mechanism.

If the operation already committed, canceling the response does not revert the data. The API must reflect that the outcome may have completed and allow the client to query by operation ID.

## 14. Safe Request Cancellation Workflow

A general workflow can follow these steps:

1. Record `CANCEL_REQUESTED` for the specific operation ID.
2. Prevent the application from starting new statements or processing steps.
3. If a statement is running, invoke the driver/DBMS cancel mechanism and wait for the execution call to exit within the cleanup window.
4. Classify the returned error: query canceled, deadlock, serialization failure, timeout, connection loss, or business error.
5. If the transaction has not committed and the connection is still controllable, perform `ROLLBACK` or roll back to a savepoint per business rules.
6. Confirm rollback succeeded; if unconfirmable, mark the outcome unknown and evict the connection from the pool.
7. If an error occurs during commit or commit acknowledgment is lost, reconcile the operation ID over a new connection before retrying.
8. Only mark the job `CANCELLED` after confirming no committed outcome must be kept; if commit succeeded, return completed status rather than claiming successful cancellation.
9. Log cancel request timestamp, statement stop timestamp, rollback/commit outcome, session ID, and reason for discarding any connection.

## 15. Pre-Implementation Cancellation Checklist

- [ ] Distinguished HTTP/request cancellation, statement cancellation, and transaction rollback.
- [ ] Cancellation token propagated down to the database layer executing queries.
- [ ] Chosen cancel mechanism supported by driver and DBMS.
- [ ] Query timeout, request deadline, and cleanup window coordinated.
- [ ] After a statement is canceled, application determines whether the transaction is still active or errored.
- [ ] Rollback executed explicitly when needed, with rollback error checks.
- [ ] Connections with uncertain state evicted from the pool.
- [ ] `getAutoCommit()` or `SELECT 1` never treated as proof that a transaction ended.
- [ ] Connection loss during commit treated as a potentially unknown outcome.
- [ ] Operations with side effects equipped with idempotency keys or reconciliation mechanisms.
- [ ] Monitoring in place for running sessions/queries, lock waits, and open transactions.
- [ ] Tested canceling before execution, mid-statement, between statements, during rollback, and during commit.

Canceling a request is only the first step. The application must stop running statements, terminate the transaction per DBMS semantics, and determine whether the connection is safe to reuse. In particular, when losing the response during commit, the outcome can be unknown from the client's perspective; reconcile by operation ID and design idempotently rather than guessing the transaction rolled back.
