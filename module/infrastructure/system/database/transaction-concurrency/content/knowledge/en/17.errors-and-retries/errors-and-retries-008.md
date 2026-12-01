# Connection Loss During COMMIT and Ambiguous Outcomes

When an application sends `COMMIT` to the database, it normally waits for a response confirming the transaction completed. However, the network connection can drop right while the server is processing the commit or after the server committed but before the response reaches the client. When that happens, the application receives a connection error and does not know whether the transaction committed or not.

This is an **unknown outcome** situation. A client-side connection error does not prove the transaction rolled back. The server may have successfully persisted the commit while the client simply lost the acknowledgment. If the application resends a non-idempotent operation—such as transferring money, creating an order, or deducting inventory—with a new request, the effect could occur twice.

To handle this safely, the application needs to distinguish execution errors from lost-acknowledgment errors, persist a unique identifier for the business request, and be able to look up the outcome after reconnecting. This lesson covers the sequence of events during commit, state recovery, idempotency design, and considerations for distributed transactions.

## 1. Why Does Losing Connection During COMMIT Create Ambiguity?

A typical transaction follows this sequence:

1. The client opens a connection and begins a transaction.
2. The client sends read and write statements.
3. The client sends `COMMIT`.
4. The database validates necessary conditions, completes the commit, and guarantees durability according to the DBMS configuration.
5. The database sends a success response back to the client.
6. The client receives the response and returns the result to the caller.

The difficulty is that steps 4 and 5 happen on opposite sides. The database completing the commit and the client receiving confirmation are two separate events.

Consider a 100,000 VND transfer transaction:

```text
Client                         Database
  |                                |
  | BEGIN                          |
  |------------------------------->|
  | UPDATE account ...             |
  |------------------------------->|
  | COMMIT                         |
  |------------------------------->|
  |                         Commit completes
  |                         Send success ACK
  |<-------------------------------|
  X Connection drops before ACK arrives
```

The database committed, yet the client receives a network error. If the client concludes the operation failed and sends a new transfer request, the account could be debited a second time.

Conversely, if the connection drops before the server receives `COMMIT`, the transaction may be rolled back when the server detects the lost session. The client also may not know the exact moment the server received the command. Therefore, the same type of connection error can correspond to different database outcomes.

## 2. Three States to Distinguish

When the client does not receive the final response, the situation can be classified by actual database state:

| Actual state | What happened | What can the client conclude? |
|---|---|---|
| Uncommitted and transaction rolled back | Server did not complete commit; changes in the transaction were discarded | Operation did not commit if rollback is evidenced or confirmed by lookup |
| Commit completed | Database recorded the transaction; response was lost on the way back | Operation succeeded even though the client received an error |
| Undetermined | Server or network does not yet allow confirming the outcome; transaction may still be processing or state cannot be queried yet | Client must keep a pending/unknown state and recover by looking up or resending the same request ID |

The third state describes the client's level of knowledge, not necessarily an internal transaction state stored by every database. For a local transaction, the database will eventually resolve to commit or rollback. Yet while the client is disconnected, the application lacks sufficient information to assert the outcome.

Never map every exception occurring during `commit()` to "transaction definitely rolled back." Nor should you return "success" merely because the client finished sending data. If no acknowledgment was received and the outcome has not been queried, the honest response is unknown.

## 3. Why Calling ROLLBACK After a COMMIT Error Does Not Solve It

When `COMMIT` returns an error because the connection was lost, the application might try calling `ROLLBACK`. However, if the session has closed or the socket is broken, the rollback command may not reach the server either. Even if the rollback call returns an error, that does not indicate whether the prior transaction committed or not.

Example:

```java
try {
    connection.commit();
} catch (SQLException commitError) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        commitError.addSuppressed(rollbackError);
    }

    throw commitError;
}
```

The snippet above can be useful for cleanup when the connection is still alive, but it cannot prove commit status if the connection dropped. Once the server has committed and the response was lost, a subsequent rollback command cannot reverse the completed transaction.

In JDBC, if a connection encounters a network error during commit, the application should treat that connection as no longer trustworthy, evict it from the connection pool, and avoid reusing that session. Calling `close()` or `rollback()` on a broken connection does not replace recovering over a fresh connection.

## 4. Distinguishing Errors Before COMMIT from Errors During COMMIT

Where the error occurs provides useful clues, though it is not always enough to conclude the outcome.

### Errors While Executing Statements Before COMMIT

If an `UPDATE` statement explicitly returns an error before the application sends `COMMIT`, the transaction has normally not committed. The application can roll back according to session state. However, distinguish statement errors from connection errors: if the connection drops right after sending a statement, the server may have executed the statement even though the client received no response. When an uncommitted transaction's session closes, the server handles rollback according to engine semantics.

### Errors When Sending or Waiting for COMMIT

This is the most ambiguous case. The client cannot know whether:

- The `COMMIT` command never reached the server.
- The server received the command but has not finished yet.
- The server committed and the response was lost.
- The server hit an error while finalizing the transaction.

The client needs to use the business request identifier to look up or safely retry. Never create a new request ID just because the connection dropped.

### Receiving Confirmed Commit Success

If the driver returns successfully from `commit()` and no application-layer error occurs afterward, the client can treat the transaction as committed per the database contract and durability settings. If the HTTP response or user notification is lost afterward, that remains an API-layer retry problem using the same request ID.

## 5. Idempotency Key: Identifying One Business Request

Idempotency is the property that an operation can be resent without causing its business effect to happen additional times. An **idempotency key** is a unique code representing a single logical request, such as one payment or one transfer command.

The client generates this code once for the initial request, persists it, and reuses that same code across all retries of the same request. The server uses the code to recognize whether the request has already been processed.

For example, instead of sending:

```json
{
  "fromAccount": 100,
  "toAccount": 200,
  "amount": 50000
}
```

the application includes a request identifier:

```json
{
  "requestId": "transfer-7f4d9a2c",
  "fromAccount": 100,
  "toAccount": 200,
  "amount": 50000
}
```

If the response is lost, the client resends the same `requestId`. The server looks up or attempts to record this code in the database. If the prior transaction committed, the server returns the stored result. If the prior transaction did not commit and rolled back, the retry can execute the business logic. Thus, retrying does not create a second transfer.

An idempotency key must represent the exact same request content. If the client reuses the same key while changing the amount or destination account, the server should detect the payload mismatch and reject it instead of returning the old request's outcome.

## 6. Storing the Request Key and Outcome in the Same Transaction

A common implementation creates a table recording received operations:

```sql
CREATE TABLE transfer_request (
    request_id       VARCHAR(80) PRIMARY KEY,
    payload_hash     VARCHAR(128) NOT NULL,
    from_account_id  BIGINT NOT NULL,
    to_account_id    BIGINT NOT NULL,
    amount           DECIMAL(18, 2) NOT NULL,
    status            VARCHAR(20) NOT NULL,
    result_code       VARCHAR(40),
    from_balance_after DECIMAL(18, 2),
    to_balance_after   DECIMAL(18, 2),
    created_at        TIMESTAMP NOT NULL,
    CONSTRAINT ck_transfer_request_amount CHECK (amount > 0),
    CONSTRAINT ck_transfer_request_status
        CHECK (status IN ('PROCESSING', 'COMPLETED', 'REJECTED'))
);
```

`request_id` is the primary key, so the database prevents two transactions from storing two operations with the same ID. `payload_hash` or business fields are stored alongside to verify whether the client reused the key for identical content.

An illustrative flow:

```sql
BEGIN;

-- Step 1: record unique request ID.
INSERT INTO transfer_request (
    request_id, payload_hash,
    from_account_id, to_account_id, amount,
    status, created_at
)
VALUES (
    :request_id, :payload_hash,
    :from_id, :to_id, :amount,
    'PROCESSING', CURRENT_TIMESTAMP
);

-- Step 2: update accounts following lock rules and balance checks.
UPDATE account
SET balance = balance - :amount
WHERE account_id = :from_id
  AND balance >= :amount;
-- Application must verify exactly one row was updated.

UPDATE account
SET balance = balance + :amount
WHERE account_id = :to_id;
-- Application must verify exactly one row was updated.

-- Step 3: store final request result.
UPDATE transfer_request
SET status = 'COMPLETED',
    result_code = 'SUCCESS'
WHERE request_id = :request_id;

COMMIT;
```

These illustrative statements must be wrapped in full error handling: if debiting fails, crediting fails, or saving the outcome fails, the transaction must roll back. In a real system, lock accounts in a consistent order, verify both accounts exist, ensure valid amounts, and write ledger entries in the same transaction if a ledger is part of the domain.

The key point is that **the idempotency record, business changes, and return outcome commit atomically in the same transaction**. If the transaction rolls back, both the request record and account changes are discarded. If the transaction commits, both the outcome and the request ID exist.

In the example, `PROCESSING` is written inside the transaction and transitioned to `COMPLETED` before commit. Other transactions normally do not see the uncommitted intermediate state. After commit, they see the final result. Never commit a `PROCESSING` row separately and perform business logic in another transaction unless you have a design handling leases, timeouts, and recovery for abandoned requests.

## 7. Handling an Already-Existing Request ID

When the client resends the same `request_id`, the `INSERT` into the idempotency table encounters a primary key conflict if the prior request committed. The application handles it in steps:

1. Roll back the current transaction if the statement error left the transaction in an uncontinuable state.
2. Open a new transaction or connection.
3. Read the `transfer_request` record by `request_id` from a data source guaranteed to reflect the latest state, typically the primary database.
4. Compare the payload hash or business fields. If content differs, return an error for improper reuse of the idempotency key.
5. If content matches and the record has a final outcome, return the exact stored result without re-executing the transfer.

If the first transaction has not committed yet, a duplicate `INSERT` may have to wait for the transaction holding the unique lock to finish. Then, depending on the outcome:

- If the first transaction commits, the subsequent `INSERT` receives a unique conflict and can read the stored result.
- If the first transaction rolls back, the subsequent `INSERT` can succeed and execute the business logic.
- If the database remains unreachable or the check times out, the client keeps the unknown/pending state and tries looking up again later.

Do not read results from a lagging read replica and conclude the request does not exist yet. The replica may not have received the recently committed transaction. When determining the outcome of a recent request, read from the primary or use a strongly consistent read mechanism provided by the DBMS.

## 8. Do Not Reuse an Idempotency Key for a Different Payload

An idempotency key represents one specific business intent. The server should store a fingerprint of the canonicalized request, including fields affecting the outcome such as source account, destination account, amount, currency, and operation type.

Example:

| request_id | payload | Outcome |
|---|---|---|
| `transfer-A` | Transfer 50,000 from 100 to 200 | Processed for the first time |
| `transfer-A` | Resend exact same request above | Return stored result |
| `transfer-A` | Transfer 80,000 from 100 to 300 | Rejected because same key has different payload |
| `transfer-B` | Transfer 80,000 from 100 to 300 | A new business request |

The fingerprint must be computed from a canonical representation so two payloads with different JSON property ordering yet identical semantics are not treated as different. Do not put unnecessary sensitive data into logs. Important fields can be stored separately while hashing the canonicalized payload.

The uniqueness scope of the key must also be clear. Some systems use globally unique keys; others use pairs like `(tenant_id, request_id)` or `(client_id, request_id)`. The goal is to prevent two different users from accidentally colliding on keys if keys are only unique per client.

## 9. Storing Business Results So Retries Return the Same Response

Knowing a request exists is not always enough. The client needs an outcome equivalent to the initial execution, such as:

- Created transaction ID.
- Payment status.
- Balance after transfer.
- Order ID.
- Determined and persisted business error code.

Therefore, the idempotency table can store the status code and canonicalized response body, or store a reference key to the business outcome record. On retry, the server returns that outcome rather than recomputing against current state.

For example, the first transfer succeeds and returns `transfer_id = 987`. The client loses connection after commit. When resending the same key, the server returns `transfer_id = 987` rather than creating a new transfer ID.

### Should Rejection Outcomes Be Stored?

This depends on API semantics:

- If requests with the same key must always yield the same outcome, business rejections like "insufficient balance" can also be stored. Retries with the same key return the same outcome, even if funds are deposited later.
- If you only want to persist requests that executed successfully, roll back the request record upon rejection. Then the same key can be retried later and the outcome may differ.

Choose a clear rule, document it in the API contract, and keep it consistent. Transient errors like database unavailable should normally not be persisted as final business outcomes.

## 10. Safe Retry vs. Sending a New Request

When experiencing a timeout or connection drop, clients are often tempted to create a new request. For non-idempotent operations, this carries major risk.

| Scenario | Appropriate behavior |
|---|---|
| Client has not sent any request yet | Generate request ID and send for the first time |
| Request sent, success confirmation received | Use received result |
| Request sent, connection lost during COMMIT | Keep same request ID; query or retry with same key |
| Request sent, server reported a deterministic error before commit | Handle by error code; only retry if error allows |
| Cannot reach database to look up status | Keep unknown/pending state, retry lookup later |
| User genuinely wants to perform a new operation | Generate a new request ID after confirming this is a new intent |

"Exactly-once" cannot be guaranteed by network retries alone. A message may be transmitted many times; what must be guaranteed is that multiple transmissions of the same intent create only one business effect in the database. Idempotency keys combined with unique constraints and transactions build those semantics at the application level.

## 11. API States When the Outcome Is Undetermined

APIs should distinguish request state from client connection state. If the client did not receive a commit response, do not return a definitive "failed" message when the outcome is unknown.

A possible state model:

```text
RECEIVED
   |
   v
PROCESSING
   |
   +------> COMPLETED
   |
   +------> REJECTED
   |
   +------> UNKNOWN (client has not confirmed outcome)
```

`UNKNOWN` is usually a state of knowledge at the client or gateway side. The committed database record may already be `COMPLETED`; an uncommitted record may not exist. When the client queries by request ID, the server returns the stored status or reports not found and instructs retrying with the same key.

The API can provide a lookup endpoint:

```http
GET /transfer-requests/transfer-7f4d9a2c
```

Illustrative response once completed:

```json
{
  "requestId": "transfer-7f4d9a2c",
  "status": "COMPLETED",
  "transferId": 987,
  "resultCode": "SUCCESS"
}
```

If no record exists yet, do not hastily conclude the prior transaction definitely rolled back if the old request might still be processing or reads are hitting a lagging replica. The system can ask to retry with the same key, wait briefly before querying again, or return a pending status per API contract.

## 12. Side Effects Outside the Database and Transactional Outbox

A database idempotency record protects changes within that same database transaction. Yet many workflows also send emails, call payment gateways, emit events, or update external systems. If the application triggers side effects before commit, the transaction can roll back after the email is already sent. If triggered after commit, the application can lose connection after commit and before sending the event.

Transactional Outbox bridges the gap between database updates and event emission:

1. In the same transaction, update business data.
2. In the same transaction, insert an outbox row with a unique event ID.
3. Commit both business data and outbox atomically.
4. A worker reads unsent outbox rows and dispatches events.
5. The worker marks sent or records delivery results under a retry mechanism.

Example:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;

INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload, created_at)
VALUES (:event_id, 'OrderPaid', :order_id, :payload, CURRENT_TIMESTAMP);

COMMIT;
```

If the commit succeeds yet the response to the application is lost, both order data and the outbox row already exist. If the transaction rolls back, neither exists. The worker can replay the event as needed.

An outbox usually provides at-least-once delivery semantics, because a worker may publish an event successfully and lose connection before marking it sent. Consumers should use `event_id` to deduplicate and process idempotently. An outbox does not make the network exactly-once; it makes database effects and event-emission intent atomic while making retries controllable.

## 13. Calling External Payment Services

If a workflow calls a payment provider, avoid holding a database transaction open across the entire network wait whenever possible. A common pattern:

1. Create a payment intent or operation record in the database with a unique request ID.
2. Commit the pending processing state.
3. A worker sends the request to the provider using a stable idempotency key.
4. The worker persists the provider's response and updates state in a new transaction.
5. If the worker loses connection after the provider processed it, resend the same idempotency key so the provider returns the original operation's result per their contract.

Verify the provider's idempotency policy, key retention window, and lookup capabilities. Not every external API supports idempotency. Where unavailable, design reconciliation, settlement checks, or manual intervention workflows for undetermined states.

## 14. Distributed Transactions and In-Doubt States

In local transactions, losing connection during COMMIT primarily creates ambiguity for the client. The database recovers using its logs and ultimately determines whether the transaction committed or rolled back.

In distributed transactions using two-phase commit (2PC/XA), there is an additional **prepared** state. A resource manager may have recorded the transaction in the prepared state and held resources without yet receiving the final commit/rollback decision from the coordinator. If the coordinator or network fails, the transaction can remain in an in-doubt state until recovery resolves the decision.

General 2PC flow:

```text
Coordinator              Resource manager
     |                           |
     |------ PREPARE ------------>|
     |<----- PREPARED ------------|
     |                           |
     | log COMMIT decision       |
     |------ COMMIT ------------->|
     |<----- ACK -----------------|
```

If the coordinator logs the commit decision but loses connection before the resource manager receives it, recovery must consult the coordinator's log to resend the decision. The resource manager stays in the prepared state until it receives the decision or executes recovery procedures as configured.

In-doubt in XA is a genuine distributed transaction state that can persist inside a resource manager. It differs from a local JDBC application merely missing a `commit()` response. Never arbitrarily force-commit or force-rollback a prepared transaction without checking the coordinator's decision; taking the wrong action can leave resource managers inconsistent.

With XA/JTA, you need a transaction manager, durable recovery logs, restart procedures, and monitoring for lingering prepared transactions. In operations, cross-check transaction IDs and coordinator logs against resource manager states before manual intervention.

## 15. Logging and Observability for Recovery

To investigate requests with unknown outcomes, the system must log enough information linking requests, transactions, and database results:

- Idempotency key or request ID.
- Tenant/client ID and operation type.
- Hash of the canonicalized payload.
- Transaction ID or correlation ID if available.
- Timestamp when COMMIT was sent, timestamp when error was received, and connection error type.
- Lookup outcome after reconnecting.
- Created business record ID and final outcome.

Do not log passwords, auth tokens, or sensitive payment card data. Use reference IDs and minimized details for tracking.

Useful metrics include count of requests in unknown/pending states, unresolved duration, retries with the same key, recognized duplicate keys, and distributed transactions remaining in prepared state longer than a threshold.

## 16. Testing Connection Loss During COMMIT

A normal test confirming `commit()` returns success is insufficient for verifying this scenario. Simulate lost responses at different points in time.

### Testing Commit Succeeds but ACK Is Lost

1. Create a request with a fixed idempotency key.
2. Let the transaction apply business changes and save the operation record.
3. Let the database commit succeed.
4. Use a proxy or fault injection to drop the connection before the commit response reaches the client.
5. Verify the client records an unknown outcome rather than asserting rollback.
6. Resend the same request ID.
7. Verify the server returns the stored result and the business effect occurred only once.

### Testing Unfinished COMMIT Command

1. Create a request with a fixed key.
2. Drop the connection before the server receives the COMMIT command or before the transaction can finish.
3. Wait for the server to detect the lost session and handle rollback.
4. Reconnect and retry with the same request ID.
5. Verify the new transaction executes the operation strictly once.

### Testing Two Concurrent Requests Using the Same Key

1. Send two concurrent requests with the same idempotency key and payload.
2. Verify the unique constraint permits only one operation record.
3. Verify the other request waits, receives a duplicate signal, or reads the stored result depending on implementation.
4. Send the same key with a different payload and verify the server rejects it.

### Testing Replica Lag and External Services

If read replicas exist, test the case where the primary committed yet the replica has not caught up; the lookup endpoint must avoid falsely concluding the request does not exist. If an outbox or payment provider is involved, test when a worker sends successfully yet loses the response before marking completion, and verify idempotent handling by the consumer/provider.

## 17. Key Takeaways

- Connection loss during COMMIT does not prove the transaction rolled back; the server may have committed while the response was lost.
- Unknown state represents uncertainty on the client side. Query over a new connection or retry using the same request identifier.
- Calling `ROLLBACK` on a broken connection cannot undo a committed transaction and does not prove final state.
- Never generate a new request ID when retrying the same business intent. Use a stable idempotency key to prevent double execution.
- Store the idempotency key, payload fingerprint, business changes, and outcome in the same transaction so they commit or roll back together.
- If the key already exists, roll back any errored transaction, read the old result from a sufficiently fresh data source, and verify the payload matches.
- Store the response or outcome ID so retries return the old result instead of re-executing business logic.
- Use a Transactional Outbox for events emitted after commit; consumers must still handle duplicate events.
- Distributed XA has genuine prepared/in-doubt states requiring recovery from coordinator logs; never force commit/rollback arbitrarily.
- Test by dropping ACKs after commit, dropping connections before commit, and sending concurrent duplicate requests to verify business effects happen strictly once.
