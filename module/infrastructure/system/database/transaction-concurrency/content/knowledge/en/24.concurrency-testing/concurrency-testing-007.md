# Injecting Connection-Loss Faults Around COMMIT Time

A transaction can execute every `INSERT`, `UPDATE`, and `DELETE` without error, yet the application still does not know the final outcome if the connection drops right when calling `COMMIT`. The database may have committed and merely lost the confirmation acknowledgment on the return trip. Or the commit command may never have reached the server, or the transaction may have failed to finish and ultimately rolled back.

This is a critical scenario to test in transactional systems. Simply testing that SQL statements succeed or intentionally throwing exceptions before commit fails to simulate a client losing the ACK after the database commits. To test this properly, you must control fault timing across both network directions, inspect durable state from an independent connection, and verify retries do not execute the business operation a second time.

This lesson explains fault-injection points around commit, how to construct a controllable test environment, which scenarios to run, how to write Java/JDBC tests, and recovery principles using idempotency keys.

## 1. Why Inject Faults Around COMMIT?

In a normal transaction, the application sends write statements and then sends `COMMIT`. If the database confirms commit and the client receives the response, the application can return success. However, commit travels over the network, involving two separate events:

1. The database completes the commit.
2. The client receives the commit acknowledgment.

These two events are not atomic from the client's perspective. The connection can break between them.

Example transferring 100,000 VND:

```text
Application                         Database
    |                                  |
    | BEGIN                            |
    |--------------------------------->|
    | UPDATE account                   |
    |--------------------------------->|
    | COMMIT                           |
    |--------------------------------->|
    |                           Commit completed
    |                           Send success response
    X Connection reset before receiving ACK
```

The database may have deducted funds and recorded the transaction successfully. Meanwhile, the client receives an `SQLException` or connection error. If the application interprets that error as "guaranteed rollback" and creates a new transfer request, funds can be deducted twice.

Fault-injection testing answers practical questions:

- If the connection drops before the server receives `COMMIT`, is the transaction rolled back?
- If `COMMIT` was sent but the response was lost, does the application recognize the outcome is unknown?
- If the database committed but the client never received the ACK, does retrying the same request return the prior outcome?
- If the database process stops mid-commit, does data recover according to the durability configuration?
- If the HTTP response is lost after the transaction committed, does a user's retry request apply the effect a second time?

## 2. Distinguish Fault Points Around Commit

Not all connection failures around commit are equivalent. Pinpoint exactly where the fault is injected.

| Injection Point | What Has Happened? | Client-Side Result |
| --- | --- | --- |
| Before sending `COMMIT` | Statements may have run inside the transaction, but commit was not sent | Once the session closes and the server rolls back, the transaction does not commit; verify via durable state |
| While sending `COMMIT`, unknown if server received | Part or all of the command may have reached the server | Unknown outcome |
| Server received `COMMIT`, unknown if commit finished | Database is processing the commit decision | Unknown outcome if connection drops before clear response |
| Database committed, ACK blocked or lost | Changes are durable per database configuration | Client may still hit timeout/reset and not know commit succeeded |
| ACK reached client, HTTP response lost | Transaction committed and application likely received result | API caller does not know outcome; API-layer idempotency required |
| Database process/crash during commit | Recovery depends on logs, engine, and durability configuration | Must inspect post-recovery; never infer from client exception |

In tests, document clearly which point a scenario simulates. A test that only severs the connection prior to calling `commit()` does not prove the system handles the case where the database committed and the ACK was lost.

## 3. Both Network Directions Must Be Controlled Separately

A JDBC connection is a bidirectional stream:

- **Client → database:** SQL requests, parameters, `COMMIT` commands, and other protocol messages.
- **Database → client:** statement results, SQL errors, commit completion notifications, and session state.

To simulate faults around commit accurately, distinguish:

1. Blocking the `COMMIT` request before it reaches the database.
2. Letting `COMMIT` reach the database while blocking the response returning to the client.
3. Closing or resetting both directions so client and server detect connection loss at different times.

A TCP proxy sitting between the application and database enables controlling both directions. The proxy can forward traffic normally, pause one direction, drop bytes, close sockets, or reset connections on signals from the test.

Environment diagram:

```text
Java test / JDBC client
          |
          v
Controllable TCP proxy
    |             ^
    | app -> DB   | DB -> app
    v             |
     Database server
          ^
          |
Independent observer connection
```

The observer connection connects straight to the database, bypassing the faulty proxy. It verifies whether an operation record has committed. If the observer also passed through the blocked proxy, the test could not separate database state from network state.

## 4. Choosing Fault-Injection Tools

Faults can be injected at multiple layers. Each layer tests something different.

### Application-Layer or JDBC Wrapper

A wrapper around `Connection` can throw an exception right before calling `delegate.commit()`. This is useful for testing error-handling branches in code, yet it does not simulate real network disconnects. The server never received the commit command because the wrapper never forwarded it.

A wrapper can also call `delegate.commit()` successfully and then throw a synthetic exception to the caller. That simulates the logic of "database committed but application lost ACK", though it does not test TCP, drivers, sockets, or connection pools.

### Controllable TCP Proxy

A proxy like Toxiproxy or a custom test proxy can add latency, close connections, send TCP RST, or block directional traffic. Proxies are well-suited for testing drivers and applications under realistic network faults.

For the post-commit lost-ACK scenario, the proxy must:

1. Forward the `COMMIT` request from client to database.
2. Block responses from database back to client.
3. Allow an independent observer to confirm the operation record is visible on the primary.
4. After the observer confirms commit, reset or close the client-side connection.

Do not simply sleep a fixed interval and cut the socket. Commit latency varies with load, filesystem, and database state. Synchronizing via barriers or an observer is far more reliable.

### Stopping the Database Process or Container

Killing the database process mid-commit tests engine and storage crash recovery. That is crash-recovery testing, distinct from dropping a network ACK. It requires an isolated test environment, disposable data, and a post-crash database restart procedure.

### Network Emulation

Tools like `tc netem` introduce latency, packet loss, or network partitions on Linux. They help with chaos testing, though fault timing is less exact than a barrier-synchronized proxy. Ensure effects stay scoped solely to the test network namespace or container.

Never run fault injection against production databases or connections carrying real user data. A socket-resetting test can disrupt other requests sharing the same proxy or pool if scoped incorrectly.

## 5. Preparing Data to Determine Commit Outcome

You cannot determine whether a transaction committed from client exceptions alone. Tests need a durable trail written in the **same transaction** as the business change.

Example operation table:

```sql
CREATE TABLE transfer_operation (
    request_id       VARCHAR(80) PRIMARY KEY,
    payload_hash     VARCHAR(128) NOT NULL,
    from_account_id  BIGINT NOT NULL,
    to_account_id    BIGINT NOT NULL,
    amount           DECIMAL(18, 2) NOT NULL,
    status           VARCHAR(20) NOT NULL,
    transfer_id      BIGINT,
    created_at       TIMESTAMP NOT NULL,
    CONSTRAINT ck_transfer_operation_amount CHECK (amount > 0),
    CONSTRAINT ck_transfer_operation_status
        CHECK (status IN ('PROCESSING', 'COMPLETED', 'REJECTED'))
);
```

`request_id` is the unique key representing one business intent. When the operation record and account updates live in the same transaction:

- If the transaction commits, both the operation record and account changes exist.
- If the transaction rolls back, neither the operation record nor account changes exist.

The observer can query `request_id` on the primary via a fresh connection. This verifies durable state instead of guessing from exception types.

Do not commit a separate `PROCESSING` row before doing business work unless you have designed leases, timeouts, and recovery for that state. If the operation record commits in a separate transaction, its existence no longer proves the business transaction finished.

## 6. Designing Transactions with an Idempotency Key

A transfer transaction can record the operation, update both accounts, and store the outcome in one transaction:

```sql
BEGIN;

INSERT INTO transfer_operation (
    request_id, payload_hash,
    from_account_id, to_account_id, amount,
    status, created_at
)
VALUES (
    :request_id, :payload_hash,
    :from_id, :to_id, :amount,
    'PROCESSING', CURRENT_TIMESTAMP
);

UPDATE account
SET balance = balance - :amount
WHERE account_id = :from_id
  AND balance >= :amount;
-- Must verify exactly one row was updated.

UPDATE account
SET balance = balance + :amount
WHERE account_id = :to_id;
-- Must verify exactly one row was updated.

INSERT INTO transfer_ledger(request_id, from_account_id, to_account_id, amount)
VALUES (:request_id, :from_id, :to_id, :amount);

UPDATE transfer_operation
SET status = 'COMPLETED',
    transfer_id = :transfer_id
WHERE request_id = :request_id;

COMMIT;
```

This is high-level SQL; real applications must verify accounts exist, verify source and destination differ if required by business rules, lock accounts in consistent order, and roll back on any failure. Insert the operation record only after validating the request, or record rejections under a separate transaction/contract.

When the client retries the same `request_id`:

1. The server attempts to record the unique request ID.
2. If INSERT succeeds, the new transaction owns processing that request.
3. If it hits a unique violation because the request already committed, the server reads the operation record on a fresh connection and returns the saved outcome.
4. If the first transaction is still in flight, the unique check may wait until that transaction commits or rolls back.
5. If the first transaction rolls back, the retry request can insert the same key and execute the operation.

Stored payload hashes or business fields must be compared. Reusing the same key while changing accounts or amounts must be rejected; the server must never return the outcome of a different request.

## 7. Scenario A: Disconnect Before Sending COMMIT

The goal is verifying that a transaction that never sent commit produces no committed changes.

Test sequence:

1. Generate a new `request_id` and record initial balances.
2. Open a transaction through the proxy.
3. Execute the UPDATE statements and INSERT the operation record.
4. Pause the test right before calling `connection.commit()`.
5. Reset the client-side connection without forwarding COMMIT.
6. Wait for the database to detect the closed session and finish rolling back.
7. Use the direct observer connection to read the operation record and balances.
8. Retry the same `request_id` over a fresh connection.
9. Verify the new attempt commits exactly once.

Expected results:

- The first transaction's operation record does not exist once the server processes disconnect/rollback.
- Balances do not reflect an uncommitted transfer.
- Retrying with the same key creates exactly one transfer record and updates balances once.

Do not query the operation record immediately and conclude rollback occurred before the server detects the dropped connection. Wait for session state to settle, or retry with the same key so the unique constraint coordinates against the old transaction. "Record not found at a point in time" is not always full proof that the old request is no longer active.

## 8. Scenario B: Disconnect While COMMIT Is In Flight

The goal is simulating the situation where the client does not know whether the commit command reached the server.

Sequence:

1. Begin a transaction and apply business updates.
2. Let the test call `commit()`.
3. Proxy forwards part or all of client → database bytes, then resets the connection at a controlled moment.
4. Do not assume whether the server received commit or not.
5. Capture the client exception and mark the operation `UNKNOWN` at the request-handling layer if applicable.
6. Open a direct observer connection to the primary to look up the operation record.
7. If indeterminate because the old transaction is still settling, wait or retry with the same idempotency key.
8. Verify that ultimately only one business effect exists.

This scenario must accept either valid outcome: the first transaction committed, or the first transaction rolled back. What is mandatory is that the application never produces a double effect when the initial outcome is ambiguous.

Never assert that every reset at this point must roll back. The actual outcome depends on when commit bytes arrived at the server and when the server finalized the transaction.

## 9. Scenario C: Database Committed, but ACK Was Lost

This is the most important scenario for testing idempotency. The test must prove the database finished committing before cutting the client connection.

Controllable sequence via proxy and observer:

1. Client submits transaction through proxy using a fixed `request_id`.
2. Client calls `COMMIT`.
3. Proxy forwards client → database traffic.
4. Proxy temporarily blocks database → client responses so the commit ACK cannot reach the JDBC client.
5. An independent observer connection polls the primary by `request_id`.
6. Once the observer sees the committed operation record, the test has proof the database finished the transaction.
7. Proxy resets the client-side connection before unblocking the stalled response stream.
8. The JDBC client receives a connection error or timeout even though the database committed.
9. Client retries the same `request_id` over a fresh connection.
10. Server detects the existing key, reads the saved outcome, and returns the same transfer ID.
11. Test verifies balances and ledger reflect exactly one transfer.

Diagram:

```text
JDBC client          Proxy             Database        Observer
    |                  |                   |                |
    |--- COMMIT ------>|                   |                |
    |                  |--- COMMIT ------->|                |
    |                  |                   | commit done    |
    |                  |<-- ACK (held) ----|                |
    |                  |                   |<-- SELECT -----|
    |                  |                   |--- operation ->|
    |                  |<------------------------------ sees committed
    |<-- RESET --------|                   |                |
    | SQLException     |                   |                |
    |                  |                   |                |
    |--- retry same request_id ----------->|                |
    |<-- saved result ---------------------|                |
```

Because the observer only sees the operation record after commit, the test can prove the ACK was dropped post-commit. To avoid races, the proxy must keep holding responses until the observer confirms commit before resetting the client side.

Expected results:

- The initial client call may throw an exception; that is not a test failure.
- The operation record exists on the primary.
- Retrying with the same key creates no new transfer record.
- The retry response returns the same `transfer_id` or stored outcome.
- Total balance changes equal exactly one business operation.

## 10. Scenario D: Database Process Stops Mid-COMMIT

Network disconnects and database crashes are distinct fault models. When the database process stops, an in-flight transaction may be at various stages: commit record not written yet, commit record written but not durably flushed per settings, or commit already completed.

Crash-recovery testing requires:

1. Running the database in an isolated test container or VM.
2. Creating initial data and a unique operation ID.
3. Using hooks/observers to stop the database at controllable points around commit if engine-supported; otherwise repeating chaos experiments while noting timing determinism limits.
4. Restarting the database and waiting for recovery to finish.
5. Opening a new connection to the primary and checking the operation record, ledger, and balances.
6. Retrying with the same request ID and verifying no double effect occurs.

Results depend on the database engine, filesystem, storage, and `synchronous`/durability settings. Never claim every database must preserve every acknowledged commit across every power loss if durability settings trade that off. Tests must record the exact configuration used.

Never run arbitrary kills or delete volumes in environments holding data you need to keep. Since the goal is recovery testing, data and storage must be completely disposable.

## 11. Scenario E: Database Commit Succeeds, HTTP Response Lost

Another failure window sits after JDBC commit:

```text
Application -> Database: COMMIT
Database -> Application: ACK success
Application: committed, preparing HTTP 200
Network: HTTP response lost
Client: times out and resends request
```

In this scenario, the application knows the transaction committed, while the end client does not. The API layer must also use a stable idempotency key. If only the database service enforces idempotency while the gateway assigns a fresh request ID on every incoming HTTP call, duplicates can still happen.

Tests should send the same API request twice with the same idempotency key, deliberately drop the first response after the service commits, and verify the second call returns the prior outcome without creating a second order or payment.

## 12. Building a Java/JDBC Test with Two Connections

A test requires at least two independent connections:

- **Business connection:** routed through the proxy capable of resetting/blocking traffic.
- **Observer connection:** connected directly to the primary to inspect operation records.

Illustrative JDBC business logic:

```java
void executeTransfer(
        Connection connection,
        String requestId,
        long fromId,
        long toId,
        BigDecimal amount) throws SQLException {

    connection.setAutoCommit(false);

    try {
        insertOperation(connection, requestId, fromId, toId, amount);
        debit(connection, fromId, amount);
        credit(connection, toId, amount);
        insertLedger(connection, requestId, fromId, toId, amount);

        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
```

This is an illustrative skeleton. When a network error happens inside `commit()`, the subsequent `rollback()` call will likely also fail and cannot prove the transaction rolled back. That connection must be treated as broken and evicted from the pool; domain state must be queried via a fresh connection.

Observer side:

```java
Optional<TransferResult> findCommittedOperation(
        DataSource observerDataSource,
        String requestId) throws SQLException {

    try (Connection connection = observerDataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT transfer_id, status " +
             "FROM transfer_operation WHERE request_id = ?")) {

        statement.setString(1, requestId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return Optional.empty();
            }

            return Optional.of(new TransferResult(
                result.getLong("transfer_id"),
                result.getString("status")
            ));
        }
    }
}
```

The observer must read from the primary or a strongly consistent source. Reading an asynchronous replica may miss the newly committed transaction and return empty even though the primary committed.

## 13. Pseudocode for Post-Commit Lost-ACK Test

Proxy and test framework APIs vary, so the snippet below describes the coordination sequence without assuming a specific library:

```java
@Test
void retryAfterCommitAckWasDroppedDoesNotDuplicateTransfer() {
    String requestId = "test-transfer-ack-lost-001";

    proxy.forwardClientToDatabase();
    proxy.blockDatabaseToClientResponses();

    Future<?> firstAttempt = executor.submit(() -> {
        try (Connection connection = proxiedDataSource.getConnection()) {
            executeTransfer(connection, requestId, 100, 200,
                            new BigDecimal("50000"));
        } catch (SQLException expectedNetworkFailure) {
            // Test expects the connection to be reset after database commit.
        }
    });

    observer.awaitCommittedOperation(requestId, timeout);
    proxy.resetClientSideConnection();
    await(firstAttempt);

    TransferResult retryResult = service.retry(
        requestId, 100, 200, new BigDecimal("50000"));

    assertEquals(observer.transferId(requestId), retryResult.transferId());
    assertEquals(1, observer.countOperations(requestId));
    assertBalancesReflectExactlyOneTransfer(100, 200);
    assertEquals(1, observer.countLedgerEntries(requestId));
}
```

`proxy`, `observer`, and `service.retry()` here are project-built test/application components, not built-in JUnit APIs. The key detail is that the test waits for the observer to confirm commit before resetting the connection, and only then retries with the same key.

In real tests, do not catch every `SQLException` and assume it is the expected failure. Verify the exception matches the connection reset/timeout injected by the fault injector; constraint, authentication, or SQL syntax errors must fail the test.

## 14. Testing Same-Key Retry While the Old Transaction Is Still Settling

Another test must prove retries cause no double effects even while the server is still finishing the old transaction.

1. T1 inserts the operation record with `request_id = K` and executes business updates.
2. The proxy disconnects client T1 after the server receives COMMIT but before the client learns the result.
3. Before the server finishes or rolls back T1, T2 resends the same key K.
4. The unique constraint on `request_id` forces T2 to coordinate with the transaction holding the key or receive the duplicate outcome once T1 ends.
5. If T1 commits, T2 reads the saved outcome.
6. If T1 rolls back, T2 can become the transaction processing request K.
7. Verify only one final operation committed.

This scenario tests the soundness of unique keys and transaction boundaries. It also exposes flawed designs where the operation record commits separately prior to business updates or where request keys lack a unique constraint.

## 15. Timeout, FIN, RST, and Packet Drop Are Not the Same

A fault injector can generate multiple kinds of network disruption:

| Fault Type | Network Behavior | What the Test Should Observe |
| --- | --- | --- |
| FIN / orderly close | One side closes the socket via TCP teardown | Driver may read EOF or error on next exchange; previously sent bytes may still be processed |
| RST / connection reset | Connection abruptly aborted | Client usually gets fast reset; server detects dead session on next read/write |
| Drop packet / blackhole | Packets dropped silently, no immediate response | Client waits until socket/read timeout or TCP timeout |
| High latency | Responses arrive very late | Can trigger client timeout even while server completes the transaction |
| Database process termination | Server process halts | Inspect crash recovery and post-restart state |

These faults cause drivers to raise different exceptions. Never write tests that depend solely on exception message text, which changes across JDBC drivers and OSes. Inspect SQLState, vendor error codes, exception causes, and connection state when classifying.

A client-side timeout does not immediately cancel the server-side transaction. The server may continue processing until it detects the closed connection or hits an explicit transaction timeout. Therefore, observer/retry logic must allow time for the old transaction to settle.

## 16. Connection Pools Must Evict Broken Connections

After a network error during or around commit, a JDBC connection may be out of sync with database protocol state. Never return that connection to the pool as healthy.

Principles:

- Mark/close connections whenever the driver reports severe connection errors.
- Let the pool evict broken connections and open fresh ones for subsequent attempts.
- Never reuse an old connection merely because `isClosed()` returns false; the client socket may look open even after the server closed the session.
- Never treat a successful `rollback()` on a different connection as proof the prior transaction rolled back.
- Never retry on the same transaction or session after an indeterminate protocol error.
- Use a fresh connection and the original request ID to look up state or run an idempotent retry.

Pools like HikariCP handle broken connections automatically, yet applications still need to separate business SQL errors from connection errors and configure validation/eviction properly. Test through the exact pool used in production, not solely via direct `DriverManager`.

## 17. Never Blindly Retry COMMIT or the Final Statement

When `commit()` throws due to a disconnect, sending `COMMIT` alone on a new connection will not commit the old transaction. Transactions belong to the old session/database transaction ID; a new connection cannot resume that transaction.

Likewise, never resend only the final `UPDATE` or `INSERT`. Earlier statements may have committed with the transaction, or business decisions may rest on a stale snapshot.

The recovery flow should be:

1. Mark request outcome as unknown when no unambiguous commit confirmation exists.
2. Evict the broken connection.
3. Reconnect to the primary or a consistent read source.
4. Look up the operation record by idempotency key.
5. If a final outcome already exists, return it.
6. If no outcome exists and the old transaction has settled, retry the entire business operation with the same key.
7. If still indeterminate, keep status pending/unknown and poll again under a bounded policy.

Retrying the entire transaction requires business-level idempotency. For order creation, use the same order request ID and unique constraint; for transfers, store the transfer operation/ledger by request ID; for event emission, use an outbox and unique event IDs.

## 18. Side Effects Outside the Database

A database transaction can commit successfully while the application disconnects before sending an email, calling a payment provider, or publishing a message. Conversely, an application might emit a message before commit and then roll back.

Never place non-rollbackable side effects mid-transaction assuming they will commit atomically. For events emitted post-commit, use a Transactional Outbox:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;

INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'OrderPaid', :order_id, :payload);

COMMIT;
```

A worker reads the outbox and emits events afterward. If the process crashes after commit but before sending, the event stays in the outbox. If the worker sends successfully and loses the ACK before marking sent, the event may be resent; consumers must deduplicate by `event_id` and process idempotently.

For payment providers, use provider-supported idempotency keys when available. If a provider lacks idempotency or lookup APIs, implement a reconciliation process; you cannot guarantee exactly-once over a network through retries alone.

## 19. Minimum Test Matrix

A test suite should cover these cases:

| Test Case | Fault Injection Point | Key Verification |
| --- | --- | --- |
| A. Disconnect before COMMIT | Client never sends commit | Old transaction rolls back; same-key retry executes once |
| B. Disconnect while COMMIT in flight | Proxy resets around request arrival at server | Client marks unknown; both commit and rollback paths handled safely |
| C. Drop ACK after commit | Forward COMMIT, block response, observer confirms commit, then reset client | Retry returns saved result; zero business duplication |
| D. Database crash around commit | Stop server process in disposable environment | Recovery matches durability config; operation state consistent |
| E. HTTP response lost | DB commits and app gets ACK, but client loses response | Retry with same API key returns saved outcome |
| F. Two concurrent requests, same key | Two clients send identical idempotency key | Only one operation commits; second reads that outcome |
| G. Same key, different payload | Retry reuses key with modified content | Server rejects invalid key reuse |
| H. Broken connection pool reuse | Reset connection, then next request uses pool | Broken connection evicted; new request uses clean session |
| I. Replica lag | Primary commits, replica lags | No wrong conclusion from stale read; verification reads primary/consistent token |
| J. Outbox worker loses ACK | Event sent, worker crashes before marking done | Event redelivery creates no double effect at consumer |

Every test must verify both database state and API responses. Checking only exceptions or status codes is insufficient.

## 20. Essential Assertions

After each scenario, verify these invariants using the observer connection:

- Operation record count for a request ID is 0 or 1, never greater than 1.
- If the operation record has status `COMPLETED`, ledger and balance changes reflect exactly one transfer.
- Total balance before and after transfer is conserved if business rules require it.
- Retrying with the same key returns the same operation/transfer ID.
- Same key with a different payload is rejected.
- No broken connection is reused after a reset.
- If the database committed, subsequent cache/message/email failures do not cause the application to re-run the database operation.
- If the transaction rolled back, no committed operation record or outbox event exists from that transaction.
- When the outcome is indeterminate, the API does not assert success or failure without evidence.

Run verification queries against the primary in a fresh transaction. Querying on an old connection or stale snapshot may miss recently committed state.

## 21. Logging and Observability During Fault Injection

To understand what happened, tests must correlate application, proxy, and database logs using a single request ID / correlation ID.

Useful details:

- `request_id` / idempotency key.
- Timestamps for transaction begin, each statement, commit call, and exception received.
- Proxy actions: forward, pause, drop, FIN, or RST; affected traffic direction.
- Database backend/session ID if exposed by the engine.
- Operation record and transfer ID after reconnecting.
- SQLState, vendor error code, and exception cause.
- Timestamp when the observer sees the committed operation record.
- Retry count and final outcome.

Never write passwords, auth tokens, or sensitive payment details to logs. Test environments use synthetic accounts and amounts, yet production-grade safe logging practices still apply.

A synchronized timeline makes the sequence clear:

```text
10:00:00.100 client sends COMMIT
10:00:00.110 proxy forwards COMMIT
10:00:00.125 database commits operation K
10:00:00.130 observer reads committed operation K
10:00:00.135 proxy resets client-side connection
10:00:00.140 JDBC throws connection reset
10:00:00.200 client retries with same key K
10:00:00.220 server returns existing transfer outcome
```

This timeline proves the failure occurred after commit rather than before commit.

## 22. Common Test Design Mistakes

### Only Throwing an Exception Before Calling Commit

This only tests the pre-commit rollback branch, not post-commit ACK loss. You need a proxy or wrapper that lets commit execute before dropping the response.

### Using Sleep to Guess Commit Timing

Commit duration varies with load and storage. A 100 ms sleep does not prove the server committed. Use an observer or barrier with a confirmation signal.

### Routing the Observer Through the Faulty Proxy

When the proxy blocks traffic, the observer cannot inspect database state either. Use a dedicated direct connection to the primary.

### Reading from an Asynchronous Replica

A replica may not yet have applied the committed transaction. An empty read does not prove rollback. Query the primary or use appropriate consistency tokens/replication positions.

### Generating a New Idempotency Key on Retry

A new key represents a new business request. It never protects the original request from running twice.

### Saving the Idempotency Record in a Separate Transaction

If the record commits independently, it can exist while business changes rolled back or vice versa. The record proving outcome must share the same transaction as the protected updates.

### Checking Only Final Balances Without Checking the Ledger

Two opposite bugs can accidentally cancel out in balances. Check operation count, ledger count, transfer IDs, and balances together to catch duplicates accurately.

### Catching Every SQLException as an Expected Network Error

Constraint violations, deadlocks, auth failures, or SQL syntax errors must fail a test simulating ACK loss. Classify exceptions and verify exact fault-injector actions.

### Sharing a Proxy/Database Across Parallel Tests

One test resetting connections can break another test. Use separate proxy endpoints, databases/schemas, or containers; disable parallelism for tests controlling a shared network stream.

## 23. Step-by-Step Process to Build the Test Suite

1. Spin up an isolated test database with operation/idempotency schemas and synthetic account data.
2. Assign a fixed request ID per test and record initial balances.
3. Route JDBC traffic through a TCP proxy controllable per direction.
4. Create an observer datasource connected directly to the primary.
5. Start with the basic test: sever the connection before sending commit and confirm rollback.
6. Add a barrier so the proxy forwards COMMIT while holding database → client responses.
7. Use the observer to wait for the committed operation record, then reset the client-side connection.
8. Retry with the same key and verify the prior outcome is returned.
9. Add concurrent same-key tests and payload-mismatch tests.
10. Run the same suite through the real connection pool.
11. Add dedicated crash-recovery tests if durability guarantees need verification.
12. Document engine version, JDBC driver version, pool config, isolation level, `synchronous`/durability settings, and proxy behavior.

Keep fault-injection tests separated with their own runtime budget and resources. They are slower and more timing-sensitive than unit tests; run them in integration-test or nightly suites while running pure application idempotency logic tests more frequently.

## 24. Key Takeaways

- Connection drops during `COMMIT` can leave the client unsure whether the transaction committed or rolled back; exceptions alone do not determine the outcome.
- Clearly separate errors before sending commit, errors while commit is in flight, and cases where the database committed but the ACK was lost.
- A TCP proxy lets you control client → database and database → client directions independently; the observer connection must go directly to the primary.
- To prove an ACK was lost post-commit, hold responses at the proxy, wait until the observer sees the committed operation record, and only then reset the client connection.
- Write the idempotency key, business changes, ledger, and outcome in the same transaction so state can be looked up after reconnecting.
- Retries must reuse the exact same key and payload; an existing key returns the saved outcome, while same key with a different payload must be rejected.
- If the old transaction has not settled yet, a unique constraint on request ID forces retries to coordinate with it instead of creating a second effect.
- Never retry `COMMIT` or the final statement alone on a new connection; look up state first, then retry the full business operation idempotently.
- Connections hit by severe protocol/network errors must be evicted from the pool; never reuse untrustworthy sessions.
- Database crash tests differ from network disconnect tests; recovery depends on engine, storage, and durability configuration.
- HTTP responses can be lost after database commit, so idempotency must hold end-to-end through the API layer.
- External side effects outside the database should use an outbox and idempotent consumers; retries alone cannot guarantee exactly-once delivery over a network.
- Tests must verify operation counts, ledgers, balances, and returned responses, not merely exceptions.
