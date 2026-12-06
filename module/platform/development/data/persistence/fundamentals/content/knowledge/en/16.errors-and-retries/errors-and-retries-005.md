# Why Timeout Does Not Mean the Write Did Not Happen

A Java application sends a request to create an order, update a balance, or publish an event. After a few seconds, JDBC throws a timeout exception or the HTTP client receives 504 Gateway Timeout. The user asks: "Did the operation succeed?" A hasty answer like "timeout means nothing was written" can cause the system to perform the same business action **twice** when retried.

**A timeout only indicates that one party stopped waiting before receiving the expected result. It does not by itself tell you whether the processing side executed, committed, or completed the effect.** The request may never have reached the server, may be waiting, may be processing, may have committed before sending the response, or may have sent a response that got lost.

This lesson belongs to the **Errors and Retries** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. The focus is on understanding durability and transaction boundaries in Java persistence, handling connection errors, deciding when retries are allowed, and preventing duplicate execution of critical business effects.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish a timeout error from a definite outcome of committed or rolled back.
- Identify failure windows from when Java sends a SQL command until the database commits and the client receives a response.
- Explain why losing an ACK after commit leaves an **unknown outcome** even though the server already wrote the data.
- Distinguish pool acquisition timeout, connection timeout, query timeout, lock timeout, transaction timeout, and HTTP timeout.
- Identify operations that are safe to retry versus those requiring an idempotency key or status verification.
- Design data writes together with an idempotency record inside **one DB transaction**, protected by a UNIQUE constraint against duplicate requests.
- Coordinate transactions, retries, and reconciliation in JDBC/Spring without duplicating payments, orders, or messages.
- Verify behavior with fault injection at failure points rather than relying on a single lucky test run.

## 2. An Execution Schedule: Server Committed, Client Still Times Out

Suppose a client sends POST /orders to purchase an item. The API writes to PostgreSQL and returns an order ID:

~~~text
Time             Java Client                   Server / Database
    |
    |             POST /orders --------------> Receive request
    |                                         BEGIN
    |                                         INSERT orders
    |                                         COMMIT succeeded
    |                                         Prepare HTTP 201
    |             <---- response lost -------X--- send response
    |
    |             HTTP read timeout
    v
~~~

The client sees only an exception. Yet **the order already exists**. If the client concludes the order was not created, generates a new ID, and resends, the user can end up with two orders.

The same situation occurs directly with JDBC:

~~~text
JDBC client                    PostgreSQL
     |                              |
     |--- INSERT/UPDATE ----------->|
     |<-- statement success --------|
     |--- COMMIT ------------------>|
     |                         commit recorded
     |<-- COMMIT ACK lost --------X |
     |
SQLException / socket timeout
Commit outcome: unknown from client's perspective
~~~

A commit() call throwing an error **is not definitive proof that a rollback occurred**. If the database already finalized COMMIT, calling rollback() afterward over a broken connection cannot reverse the committed decision.

### 2.1. A Timeout Is an Event on the Waiting Side

A timeout is usually triggered by the **clock of the caller or an intermediary layer**:

- An HTTP client stops waiting after 3 seconds.
- An API gateway returns 504 because upstream did not respond within the deadline.
- A pool stops waiting for an idle connection.
- A JDBC driver stops waiting to read data from the socket.
- The database cancels a statement per statement_timeout, if the cancellation is processed and the result is confirmed.

These events mean different things. The right question is: **at which layer did the timeout occur, before or after sending what, and which milestone did the server confirm?**

## 3. Milestones to Distinguish When Writing Data

| Milestone | Event | What Can Be Concluded? |
|---|---|---|
| A | Java begins borrowing a Connection from the pool | No SQL has necessarily been sent yet |
| B | Java obtains a Connection and sends a SQL command | The request may be in transit on the network or have arrived at the DB |
| C | DB executes UPDATE/INSERT and returns statement result | Statement succeeded within current transaction context; if uncommitted, can still roll back |
| D | Java sends COMMIT | Outcome is unknown until confirmation arrives or state is queried |
| E | DB records COMMIT per configuration | Changes have committed under current DB guarantees |
| F | DB sends COMMIT ACK | The ACK might not reach the client |
| G | Client receives ACK and returns HTTP result | Client knows outcome within API contract; other services may not have finished |
| H | Replica, broker, payment system, or backup has the data | Must check each resource's individual guarantees |

A transaction can contain many statements. executeUpdate() returning 1 does not prove the transaction committed; EntityManager.flush() does not commit by itself either. Even when COMMIT is confirmed, survival across crashes, failovers, or regional outages still depends on WAL, fsync, synchronous replication, storage, and recovery policies.

**Two distinct cases:**

- **Known failure:** the database confirms the transaction rolled back or returned a serialization failure and aborted the transaction. Retrying the entire transaction per policy can be considered.
- **Ambiguous outcome:** connection/ACK drops right when commit may have happened. It is uncertain whether the operation ran; verify or resend a request **with idempotency**.

Classification must rest on genuine signals from the DB/driver; never assume "any SQLException means rollback" or "any timeout means commit".

## 4. Detailed Failure Windows

Suppose a transaction creates an order and writes an audit record:

~~~sql
BEGIN;

INSERT INTO orders(id, customer_id, status)
VALUES ('af22e912-ecaf-42ce-9b0f-58246073ec31', 101, 'PENDING');

INSERT INTO order_audit(order_id, action)
VALUES ('af22e912-ecaf-42ce-9b0f-58246073ec31', 'CREATED');

COMMIT;
~~~

Connection drops at different times have different meanings:

| Failure Point | Possible State | Handling Strategy |
|---|---|---|
| Could not borrow connection | No SQL from this operation went through that handle | Can try borrowing again, while still accounting for other requests/attempts of the same business intent |
| Network fails before DB receives SQL | DB may have done nothing; client usually cannot prove exact failure point once bytes leave the process | Do not repeat an operation lacking safe identification |
| INSERT succeeded, transaction still open | DB holds uncommitted changes; if aborted, they roll back | Do not answer "order created" solely from UPDATE row count |
| DB reports SQL error and transaction aborts | Usually no commit for this transaction; end transaction properly | Retry only if error belongs to retryable category |
| Connection lost while sending COMMIT | Commit may or may not have occurred | Look up via business key; retry with same idempotency key |
| DB committed but ACK lost | Data committed without client knowing | Return existing result when request is resent |
| ACK reaches API but HTTP response to user is lost | API knows success, user does not | GET status or retry with same key, do not create another operation |
| Primary lost after ACK, async replica behind | Record may not exist on the new primary | Evaluate failover/RPO guarantees; do not confuse with mere timeout |

For writes with external side effects such as payments or sending email, the scope widens: a database rollback cannot undo a transaction already accepted by an external system.

### 4.1. Retrying a Statement Differs from Retrying an Entire Transaction

If an uncommitted UPDATE inside a transaction fails, you may need to roll back the entire transaction and start a new one. Do not re-run just the UPDATE on a connection in an error state, because data used to make prior decisions may now be stale.

If the **COMMIT outcome is unknown**, automatically catching the exception, starting a new transaction, and re-running the entire business flow with a new ID is even more dangerous: the first attempt may already have committed. A deduplication barrier is required.

## 5. Same Word "Timeout", Different Technical Layers

| Timeout | What Is Being Waited On? | Does It Prove the Write Did Not Happen? |
|---|---|---|
| **Pool acquisition timeout** | Waiting for an idle connection | If no connection was borrowed and nothing sent over it, that handle did not run SQL; says nothing about other attempts |
| **Connection establishment timeout** | TCP connect, TLS, authentication, or handshake | Likely no usable DB session opened; still identify which component timed out |
| **JDBC socket/read timeout** | Waiting for data from DB over the connection | **No.** DB may have processed or committed and the response was lost |
| **Statement/query timeout** | Driver/server limit on statement execution time | If server confirms cancellation, there is evidence for that statement; do not infer outcomes of other actions |
| **Lock timeout** | Waiting too long for a row/table lock | Check whether the DBMS aborted the transaction or only the statement; does not mean the whole workflow rolled back |
| **Transaction timeout** | Transaction exceeded framework/DB deadline | Verify whether the framework actually rolled back and commit timing; external side effects are not auto-undone |
| **HTTP connect timeout** | Connecting to another API | Insufficient to draw conclusions about another call or prior retry |
| **HTTP read timeout / 504** | Waiting for upstream response | **No.** Upstream may have committed and merely been slow or lost the response |
| **Message broker send timeout** | Waiting for publish ACK | **No.** Broker may have persisted the message while producer missed the ACK |

### 5.1. PostgreSQL statement_timeout Is Not Like Losing a COMMIT ACK

Example:

~~~sql
SET LOCAL statement_timeout = '2s';
UPDATE inventory
SET available = available - 1
WHERE sku = 'A' AND available > 0;
~~~

SET LOCAL applies inside an appropriate transaction; the specific threshold is illustrative. If PostgreSQL returns a statement-canceled error with SQLSTATE 57014 and puts the transaction into an aborted state, the application must roll back that transaction before reusing it.

However, **a socket timeout before receiving an error from PostgreSQL does not prove the command was canceled**. The client can time out while the server is still running, after the statement finished, or right during commit. Classify based on confirmed responses, not just the exception class name.

### 5.2. HTTP Client Timeouts Do Not Remotely Roll Back DB Transactions

An API gateway returning 504 does not automatically send a ROLLBACK to the upstream database. Upstream may keep running after the client closes the connection, depending on the framework, cancellation propagation, and request state. Even if upstream receives a cancellation signal, handling the cancel may happen after a side effect already committed.

Therefore, write endpoints need a **protocol to recognize repeated requests** rather than simply raising timeouts higher.

## 6. Which Operations Are Safe to Retry?

| Operation Type | Example | Is Simple Retry Safe? |
|---|---|---|
| Read-only query with no side effects | Plain data SELECT | Usually safe regarding write effects, though consistency and cost must be assessed |
| Write with UNIQUE business key | Creating an order with fixed order_request_id | Can retry with same key if designed to return old result and validate payload |
| Update setting a fixed state | SET status='CANCELLED' | May be idempotent on final value, but check state transitions, versions, and side effects |
| Incrementing a counter | SET counter=counter+1 | **No**, resending increments it again |
| Debiting / transferring funds | UPDATE balance=balance-amount | **No**, requires a durable request identifier and deduplication |
| Creating records with a new random ID each time | Inserting a new order | **No**, can generate two orders |
| Sending email | sendEmail | Can send duplicates; DB rollback does not unsend email |
| Publishing event | broker.publish(OrderCreated) | Broker may receive then lose ACK; requires message ID/idempotent consumer |

**Idempotent** means processing *the same business request* again produces no extra unwanted effects. It is not merely "writing the same SQL." A SET status statement may be idempotent on one column, but if every execution sends an email or charges a fee, the overall workflow is not idempotent.

### 6.1. Retry Allowed ≠ Retry Immediately

Even for idempotent operations, you still need attempt limits, backoff with jitter, deadlines, concurrency limits, and observability. Massive retries while the DB is overloaded can spread the outage. Never retry invalid data, missing permissions, business-invariant violations, or payload conflicts on the same key.

## 7. Idempotency Key: Identifying One Business Intent

When a user clicks "Place Order" once, the application creates **one stable idempotency key**. If the request times out and is resent, **keep that same key**. Only generate a new key for a new business intent.

Example:

~~~text
POST /orders
Idempotency-Key: 4837d91b-635b-4114-a281-c68a76eb2b27

body = { customerId: 101, sku: "A", quantity: 2 }
~~~

The server must ensure:

1. The key is clearly scoped, such as tenant_id plus request_key, never blindly shared across customers.
2. Keys and business outcomes are stored **durably**, not solely in one instance's RAM.
3. A UNIQUE/PRIMARY KEY constraint prevents two concurrent requests with the same key from both creating effects.
4. Payload trace or a hash of normalized data is saved; **same key with different content must be rejected**.
5. The request-tracking record is committed in the **same transaction** as the DB changes it protects, when using the same database.
6. Replays return the stored outcome, or an in-progress/unknown state per the API contract.
7. A key retention policy aligns with how long clients can retry and risk levels; do not purge keys too early and allow old effects to be re-created.

Simply putting a key in an HTTP header without a database UNIQUE constraint or durable transaction **does not create idempotency**.

### 7.1. Use a Business Identifier Instead of a Fresh UUID per Attempt

A classic mistake:

~~~java
// Wrong: generates a new ID on every retry.
for (int attempt = 0; attempt < 3; attempt++) {
    UUID orderId = UUID.randomUUID();
    tryCreateOrder(orderId);
}
~~~

If the first attempt committed and lost its ACK, the next attempt creates a second order.

Better is to create requestKey once per business intent and **reuse it**:

~~~java
UUID requestKey = command.requestKey(); // Stable across retries.
for (int attempt = 0; attempt < maxAttempts; attempt++) {
    try {
        return orderClient.create(command, requestKey);
    } catch (RetryableTransportException ex) {
        // Backoff with jitter, keeping same requestKey and payload.
        // Server must support idempotency via durable data.
    }
}
throw new RetryExhaustedException("Result needs reconciliation");
~~~

Code only illustrates the pattern. Not every RetryableTransportException guarantees a send can be replayed arbitrarily; it is the **idempotency contract on the processing side** that makes resending safe.

## 8. Idempotent Design in PostgreSQL: Writing Key and Effect in One Transaction

Example of an internal transfer between two accounts in the same PostgreSQL database. This scenario requires strict protection because retrying without idempotency can debit money multiple times.

Minimal tables:

~~~sql
CREATE TABLE accounts (
    tenant_id bigint NOT NULL,
    id bigint NOT NULL,
    balance numeric(18, 2) NOT NULL CHECK (balance >= 0),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE transfer_requests (
    tenant_id bigint NOT NULL,
    request_key uuid NOT NULL,
    request_hash text NOT NULL,
    transfer_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, request_key),
    UNIQUE (tenant_id, transfer_id)
);

CREATE TABLE transfers (
    tenant_id bigint NOT NULL,
    id uuid NOT NULL,
    from_account_id bigint NOT NULL,
    to_account_id bigint NOT NULL,
    amount numeric(18, 2) NOT NULL CHECK (amount > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id)
);
~~~

In this example, request_hash is a digest of **normalized business content** (tenant, source/target accounts, amount, currency, operation type). To prevent the same key from being used for another request, the system must reliably compare content; you can store either the normalized data or a suitable cryptographic hash. Columns, currencies, and constraints in a real schema must be designed more thoroughly.

### 8.1. Single-Transaction Algorithm

~~~text
Receive tenantId, requestKey, validated transfer payload
        |
        v
BEGIN
        |
        v
INSERT transfer_requests(tenantId, requestKey, hash, transferId)
ON CONFLICT (tenant_id, request_key) DO NOTHING
        |
        +-- Key already existed?
        |       |
        |       +-- Yes: read record, compare request payload
        |                    |
        |                    +-- Payload differs: report conflict
        |                    +-- Matches: return original transferId
        |
        +-- Did not exist:
                |
                +-- Conditional UPDATE debit checking sufficient balance
                +-- UPDATE credit recipient
                +-- INSERT transfers
                |
                v
             COMMIT
                |
                v
             Return result
~~~

**Key point:** the transfer_requests record and all balance changes commit **in the same transaction on the same database**. If the debit fails, rollback also removes the uncommitted idempotency record; another attempt with the same key can still process. If commit succeeds and the response is lost, the idempotency record and balance changes coexist so a later retry finds them.

### 8.2. Java Example With Spring JdbcTemplate

Assume PostgreSQL, a Spring transaction manager on the same DataSource, and an already-validated command: amount > 0, source account distinct from target account, valid tenant, and requestHash stable across all attempts.

~~~java
public record TransferCommand(
        long tenantId,
        UUID requestKey,
        String requestHash,
        long fromAccountId,
        long toAccountId,
        BigDecimal amount
) {}

public record StoredTransferRequest(String requestHash, UUID transferId) {}

@Service
public class TransferTransactionService {
    private final JdbcTemplate jdbc;

    public TransferTransactionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID transfer(TransferCommand command) {
        UUID proposedTransferId = UUID.randomUUID();

        int inserted = jdbc.update(
            """
            INSERT INTO transfer_requests
                (tenant_id, request_key, request_hash, transfer_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (tenant_id, request_key) DO NOTHING
            """,
            command.tenantId(),
            command.requestKey(),
            command.requestHash(),
            proposedTransferId
        );

        if (inserted == 0) {
            StoredTransferRequest previous = jdbc.queryForObject(
                """
                SELECT request_hash, transfer_id
                FROM transfer_requests
                WHERE tenant_id = ? AND request_key = ?
                """,
                (rs, rowNumber) -> new StoredTransferRequest(
                    rs.getString("request_hash"),
                    rs.getObject("transfer_id", UUID.class)
                ),
                command.tenantId(),
                command.requestKey()
            );

            if (previous == null ||
                    !previous.requestHash().equals(command.requestHash())) {
                throw new IllegalArgumentException(
                    "Idempotency key belongs to a different request"
                );
            }
            return previous.transferId();
        }

        int debited = jdbc.update(
            """
            UPDATE accounts
            SET balance = balance - ?
            WHERE tenant_id = ? AND id = ? AND balance >= ?
            """,
            command.amount(), command.tenantId(),
            command.fromAccountId(), command.amount()
        );
        if (debited != 1) {
            throw new IllegalStateException(
                "Source account missing or insufficient funds"
            );
        }

        int credited = jdbc.update(
            """
            UPDATE accounts
            SET balance = balance + ?
            WHERE tenant_id = ? AND id = ?
            """,
            command.amount(), command.tenantId(), command.toAccountId()
        );
        if (credited != 1) {
            throw new IllegalStateException("Target account missing");
        }

        jdbc.update(
            """
            INSERT INTO transfers
                (tenant_id, id, from_account_id, to_account_id, amount)
            VALUES (?, ?, ?, ?, ?)
            """,
            command.tenantId(), proposedTransferId,
            command.fromAccountId(), command.toAccountId(), command.amount()
        );

        return proposedTransferId;
    }
}
~~~

This code demonstrates the core mechanism and is not a complete transfer service: you still need account administration, opposite-direction concurrency, quotas, audits, anti-fraud, deadlines, and proper accounting constraints. The example uses PostgreSQL with READ COMMITTED and a normalized requestHash. Transactions may wait on one another at the UNIQUE constraint or row locks; if deadlocks or serialization failures occur, perform bounded retries per error type.

**Why not just run SELECT to check the key first and then INSERT?** Two concurrent requests can both see the key absent. The UNIQUE constraint is what prevents two transactions from committing the same key. In PostgreSQL, an INSERT ON CONFLICT may wait for the competing transaction inserting the duplicate key; once the conflict commits, the subsequent SELECT in READ COMMITTED sees the committed record.

For requests using the same key with a different payload, the API should return a clear conflict error, usually HTTP 409 per contract. Do not proceed to execute the command with new parameters.

### 8.3. Timeouts Can Still Happen at the COMMIT Step

With a @Transactional method creating a new transaction via a Spring proxy, the method body can return transferId to the proxy **before** the proxy executes commit. If commit loses connectivity, the caller may receive an exception instead of the return value even though the data committed.

Do not catch exceptions inside the transaction and re-call the UPDATEs. Let the transaction manager finish/release the connection, then have an outer orchestration layer decide to look up or retry using the **same requestKey**.

Example API-layer policy:

~~~text
Send transfer(R, payload P)
    |
    +-- Confirmed success: return transferId
    |
    +-- Confirmed business error: return business error, no unconditional retry
    |
    +-- Unknown outcome (network/commit timeout):
          |
          +-- Borrow new connection when DB is available
          +-- Query transfer_requests by (tenantId, R) on primary
          |      |
          |      +-- Exists, matching hash: return stored transferId
          |      +-- Exists, different hash: reject conflict
          |      +-- Not found yet: old attempt may still be running
          |
          +-- Retry transfer(R, P) per backoff and deadline
                 UNIQUE + shared transaction protect against duplicate commits
~~~

A single "not found" read **does not prove** the old transaction rolled back: it may still be processing or uncommitted. Thus retries must keep the **same key** and be protected at the database; do not rely solely on an empty SELECT.

### 8.4. Limits of the Guarantee

This pattern prevents multiple attempts **with the same key** from committing multiple transfers inside one database with proper constraints. However:

- It does not prevent two different idempotency keys for the same business intent if the client generates a new key.
- It does not automatically make external payment APIs safe if those services lack idempotency support.
- It does not detect a malicious client intentionally submitting a different operation; authentication/authorization is needed.
- It does not preserve retry evidence if idempotency records are purged early or lost when restoring from a replica/backup missing that commit.
- It does not guarantee exactly-once delivery of email/message brokers; separate mechanisms are needed.

## 9. Separating Retryable Errors from Indeterminate Commit Outcomes

Never write a catch SQLException block that retries every error. In PostgreSQL, specific error codes assist classification, but you must check the statement, transaction state, and actual exception-translation layer.

| Signal | Common Meaning | Appropriate Policy |
|---|---|---|
| **40001** serialization_failure | A transaction was rejected due to serialization conflict | Retry **entire transaction** on fresh snapshot/state, with backoff |
| **40P01** deadlock_detected | DB chose one transaction as a deadlock victim | Retry entire transaction if operation is safe and budget remains |
| **23505** unique_violation | Violated UNIQUE constraint | Usually a business outcome or duplicate indicator; re-read/compare key, do not retry blindly |
| **23514** check_violation | Violated CHECK constraint | Usually invalid data/business rule, do not retry |
| **57014** query_canceled | Statement canceled by server signal (possibly statement_timeout) | Assume transaction aborted, roll back as needed; do not infer the whole workflow had no effect |
| **08xxx** connection_exception | Connection/protocol issue | Outcome may be unknown, especially at commit; verify by business key |
| HTTP 502/503/504 or read timeout | Gateway/upstream failed to return normal response | Do not infer remote rollback; retry per idempotency contract |
| Broker publish timeout | Producer did not receive ACK in time | Broker may have received it; retry with same message ID, idempotent consumer |

This table reflects PostgreSQL examples and how drivers/frameworks report errors. A Java exception class does not always map one-to-one to SQLSTATE; in Spring you may need to walk the cause chain and examine logs/traces to classify.

**Critical note:** a transaction aborted by PostgreSQL with 40001 differs from losing a response during COMMIT. With a confirmed 40001, the transaction did not commit; with a network error at COMMIT, the state may be unknown. Retry logic must never treat these two identically.

## 10. Backoff, Retry Budget, and Avoiding Retry Storms

If 1,000 requests time out simultaneously and immediately retry three times, the system can get hit with 3,000 extra requests while the database is already weak. Retries must be throttled:

- **Attempt limit:** e.g., a few controlled attempts rather than an infinite loop.
- **Exponential backoff with jitter:** spread out retry timings across many clients.
- **Overall business deadline:** do not keep retrying beyond when results are still useful.
- **Concurrency limit:** do not let retries exhaust the connection pool or thread pools.
- **Retry by error type:** 40001, deadlocks, or transient network errors may fit; permission failures, invalid data, and business conflicts generally do not.
- **Keep key/payload unchanged:** do not change the idempotency key when retrying the same intent.
- **Reconciliation:** when budget runs out while outcome remains unknown, record a state needing reconciliation instead of declaring definite failure.

A successful retry does not necessarily mean the earlier attempt failed. It may simply be a replay returning the committed outcome of the first attempt.

## 11. Timeouts When Calling External Resources

A local transaction protects SQL statements inside one database, but does not automatically span HTTP, message brokers, email, or object storage. If an application calls those resources, indeterminate states can appear at **every boundary**.

### 11.1. Payment API: Timeout After Funds Are Charged

~~~text
Order Service                 Payment Provider
      |                              |
      |---- Charge(paymentKey=P) --->|
      |                         Record/capture charge
      |<----- response lost -----X---|
      |
   Timeout
      |
      +-- If calling charge with P2: may double-charge
      +-- If querying by P and retrying same P per contract:
          can return old outcome without double-charging
~~~

For payment providers:

1. Use a stable payment request identifier within the scope supported by the provider.
2. Save paymentKey and business state in your own database.
3. On timeout, transition to **UNKNOWN / RECONCILING** per system contract; do not automatically treat as FAILED.
4. Call status-query APIs, process verified webhooks, or reconcile data to determine the outcome.
5. If resending the charge is necessary, verify the provider's idempotency policy, key TTL, and semantics.
6. Transition the order to PAID or FAILED only with proper evidence.

Even when an HTTP request carries an idempotency key, do not assume the provider keeps keys forever or prevents every side effect; read and test **that API's contract**.

### 11.2. Broker Received Message but ACK Was Lost

~~~text
Producer                 Message broker                  Consumer
   |                           |                             |
   |--- publish(eventId=E) --->| persist message             |
   |<------ ACK lost ------X---|                             |
   |        timeout            |--- deliver E -------------->|
   |--- publish(E) again ----->|--- deliver E again -------->|
~~~

If the producer misses the ACK, it may resend E. If the consumer updates its DB and crashes before acknowledging processing, E may also be redelivered. Hence, for **at-least-once** messaging systems, consumers must be idempotent by eventId and business key.

Example table marking processed events:

~~~sql
CREATE TABLE processed_messages (
    consumer_name text NOT NULL,
    event_id uuid NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer should record processed_messages and its business changes in the **same local transaction**. If the transaction fails, both roll back so redelivery can try again. If the transaction committed and then the ACK was lost, redelivery hits the duplicate tracking record and skips repeating the effect.

This protects the **consumer's resource**; it does not mean the broker or database enforces system-wide exactly-once semantics.

### 11.3. Database Committed but Publish Never Happened

An application that creates an order and then calls broker.publish can hit:

~~~text
DB COMMIT succeeded
      |
process crashes before publish
      |
Consumer never learns of new order
~~~

Conversely, publishing before DB COMMIT can emit events for uncommitted or rolled-back orders. A **transactional outbox** stores the order and the intent to publish in the same DB transaction. A dispatcher publishes after commit and retries on lost ACKs; consumers still deduplicate.

Timeouts are not just about retrying a single SQL statement; sometimes you must redesign **consistency boundaries** so business steps are never dropped.

## 12. Business States Must Express "Unknown"

A safe write API should support an intermediate state when it cannot return a definitive answer.

~~~mermaid
flowchart TD
    A["Client sends requestKey R"] --> B["Processing"]
    B -->|Commit confirmed| C["COMPLETED"]
    B -->|Known business error| D["REJECTED"]
    B -->|Connection lost / ACK lost| E["UNKNOWN / RECONCILING"]
    E --> F["Look up by R on authoritative source"]
    F -->|Valid outcome exists| C
    F -->|Confirmed failed| D
    F -->|Still unknown| G["Retry same R / continue monitoring"]
    G --> F
~~~

**UNKNOWN does not equal FAILED.** While the outcome remains uncertain, phrasing like "request is being verified" is more accurate than "no changes were saved".

An asynchronous API contract might use:

~~~text
POST /transfers
Idempotency-Key: R

202 Accepted
{
  "requestId": "R",
  "status": "PROCESSING",
  "statusUrl": "/transfers/requests/R"
}

GET /transfers/requests/R

200 OK
{
  "requestId": "R",
  "status": "COMPLETED",
  "transferId": "T"
}
~~~

This is an illustrative contract example; return HTTP 202 only if the workflow was genuinely accepted for async processing and a lookup path exists. A synchronous API can return 201/200 after a successful commit while still supporting idempotent replay. When the API truly cannot determine state yet, it should not return "definitely failed" merely because an HTTP response timed out.

**Lookup note:** reading from an asynchronous replica can return stale data even though the primary committed. When verifying an ambiguous commit, prefer the authoritative/primary source or a read mechanism with matching consistency guarantees. During primary failover, evaluate replication and RPO, as the idempotency record itself could be lost if the commit had not reached the promoted replica.

## 13. JDBC and Spring: Place Retries at the Right Layer

### 13.1. A Self-Managed JDBC Transaction

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        performAllDatabaseWrites(connection, command);
        connection.commit();
        // Commit was confirmed by the DB per current configuration.
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }
        // If error occurred at COMMIT due to connection loss:
        // rollback here DOES NOT prove commit did not occur.
        throw ex;
    }
}
~~~

When code catches an exception, record the **stage where it occurred**: borrowing a connection, running SELECT/UPDATE, during COMMIT, or after COMMIT while returning the response. Without recording the stage, retry decisions are guesswork.

In self-managed transactions, a retry attempt must borrow a fresh connection if the old one errored, and re-run all checks and writes. Before re-running logic that might already have committed, make sure it is idempotent using durable DB records.

### 13.2. Spring Proxy May Commit After Method Return

~~~java
@Service
public class OrderTransactionService {
    private final OrderRepository repository;

    public OrderTransactionService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public UUID createOrder(UUID requestKey, CreateOrderCommand command) {
        // Repository writes idempotency key and order in the same DB transaction.
        return repository.insertOrFindOrder(requestKey, command);
    }
}
~~~

When a proxy opens a new transaction, the method body returns a value and only then does the transaction manager execute COMMIT. If COMMIT fails or the ACK is lost, the caller may receive an exception even though the method already created the order in the database.

Therefore:

- Retry at a layer **outside** the @Transactional method, after Spring finishes the current attempt.
- Each new attempt must go through the proxy to start a fresh transaction; self-invocation via this.method() usually fails to trigger the proxy as expected.
- If the method only joins an outer transaction (propagation REQUIRED), it does not commit when the method returns; place retries at the boundary that actually owns the commit.
- On confirmed serialization failure, roll back and retry the **entire transaction**, including read and decision steps.
- On network errors at COMMIT, use the stable requestKey to **find the prior result or perform an idempotent replay**, never assuming the first attempt rolled back.

If adding an annotation- or library-based retry layer, verify the interceptor ordering of retry and transaction: **each retry attempt must get its own transaction**, not accidentally run multiple attempts inside an already-failed transaction.

### 13.3. Exception Translation Does Not Replace State Analysis

Spring can translate SQLException into DataAccessException subclasses. Classifying retryable errors by exception type is helpful, but verify how your PostgreSQL driver, transaction manager, and Spring version map each SQLSTATE.

Never write a broad catch (Exception ex) that retries three times regardless of error. It will loop pointlessly on wrong passwords, missing grants, CHECK violations, payload conflicts, or cases where commit already succeeded.

## 14. Observability and Logging to Distinguish Timeouts from Business Outcomes

During incident analysis, log fields sufficient for tracing without exposing sensitive data:

| Observed Data | Purpose |
|---|---|
| requestId/idempotencyKey, tenantId | Link multiple attempts of the same business intent |
| operation/transferId/orderId | Locate already-committed outcomes |
| attempt_number | Know how many tries occurred |
| stage (acquire, execute, commit, respond) | Pinpoint which step timed out |
| SQLSTATE or error category | Distinguish serialization, constraint, connection, and cancellation |
| request_deadline, query_timeout, pool_timeout | Cross-check deadlines across layers |
| transaction_duration, commit_latency | Spot long transactions and bottlenecks |
| outcome (confirmed, rejected, unknown, reconciled) | Avoid equating lost ACK with rollback |
| retry_count, reconciliation_backlog | Track extra load and unresolved work |
| pool_active/pending, DB lock waits | Detect timeouts caused by resource exhaustion or lock waits |

Do not log card numbers, passwords, tokens, full payloads containing personal data, or connection strings with secrets. Hashes and business keys must also be handled per applicable security requirements.

A single "timeout_count" metric is hard to investigate. Separate pool acquisition timeouts, statement timeouts, HTTP read timeouts, and commit-time lost responses. The rate of prolonged **UNKNOWN** outcomes or requests needing reconciliation is just as important as p95/p99 latency.

## 15. Practice: Fault Injection at Failure Windows

Single-threaded functional tests covering only the happy path miss most lost-response bugs. In an isolated test environment with a database and representative data, actively inject these scenarios:

| Scenario | How to Verify | Expected Result |
|---|---|---|
| Timeout before borrowing connection | Cap pool and keep handles busy | No new effect created by that attempt; API reports right error layer |
| Statement error before COMMIT | Intentionally violate a constraint inside transaction | Transaction rolls back, no partial business records persisted |
| Serialization error 40001 | Force two transactions into an appropriate conflict | Aborted attempt retries in full, preserving invariants |
| Lost ACK right after DB COMMIT | Fault injection at network proxy after DB confirms commit | Client receives error, yet retry with same key returns old result |
| Client times out while server keeps running | Drop HTTP response while DB finishes executing | Server does not create two business records on client replay |
| Two concurrent requests with same key | Use a barrier before the idempotency insert | UNIQUE/transaction allows only one effect to commit |
| Same key, different payload | Send R with P1 then R with P2 | Second request rejected, original data untouched |
| Broker receives message but ACK lost | Drop ACK after broker stores message | Producer retries with same event ID; consumer does not repeat side effect |
| Primary failover with lagging replica | Test in a controlled staging cluster | Clearly report RPO and risk of data missing from new primary |
| Reconciliation temporarily cannot reach DB | Temporarily cut lookup connection | Keep UNKNOWN state, continue bounded checks |

When testing lost ACK right after COMMIT, use tools capable of blocking responses at the exact checkpoint; randomly killing sockets does not prove you hit the right failure window. Inspect the authoritative database directly to confirm whether the effect committed during the test.

**Key assertions:** at most one committed business effect per requestKey; mismatched payloads rejected; replay results consistent; JDBC resources released; no external side effects duplicated beyond contract tolerances.

## 16. Self-Check Exercises

### Exercise A — Timeout with HTTP 504

A user clicks "Place Order". The API gateway returns 504, yet the database committed the order. The mobile app generates a new orderId and resends.

**Question:** What risk occurs and how should client/server be fixed?

**Hint:** Two orders can be created. Client keeps the same requestKey across retries; server saves key and order in one DB transaction with a UNIQUE constraint and returns the stored outcome on replay.

### Exercise B — executeUpdate Returns 1

Inside a transaction with autoCommit=false, executeUpdate() returns 1. Then COMMIT fails because the connection dropped.

**Question:** Can you say "the record definitely did not commit"?

**Hint:** No. Statement success does not prove commit, and a network error at commit creates an unknown outcome. Use a business key and reconcile; do not resend with a new ID.

### Exercise C — SQLSTATE 40001 and Socket Timeout

One transaction gets PostgreSQL serialization_failure 40001. Another loses the socket right during COMMIT.

**Question:** Do these two errors share the same retry policy?

**Hint:** 40001 confirms the transaction aborted; perform bounded full-transaction retry. Lost ACK at COMMIT may have succeeded; require idempotency/reconciliation before or during replay with the same key.

### Exercise D — Borrowing a Connection Times Out

A pool has 10 connections, all busy. A new request's getConnection() times out without receiving a Connection.

**Question:** Can you say this new request's write was not sent over that handle? Can you infer previous attempts never wrote?

**Hint:** The new request never borrowed a handle to run SQL over it; that says nothing about whether earlier attempts for the same intent committed. Check the idempotency key and multi-attempt timeline.

### Exercise E — Publish Event Times Out

A producer sends OrderCreated with eventId E; the broker receives E but the ACK is lost. The producer retries and the consumer receives E twice.

**Question:** Where should duplicates be stopped?

**Hint:** Keep eventId across retries and use processed_messages with a PRIMARY KEY on consumer/eventId in the same transaction as business changes. If publishing events from DB changes, use a transactional outbox to prevent losing intent after commit.

### Exercise F — Same Key With Different Payload

A client sends requestKey R to transfer 100,000, then after a timeout resends R with the amount changed to 200,000.

**Question:** What must the server do?

**Hint:** Reject the key/payload conflict; do not treat it as a valid retry. Store normalized data or a verified hash for comparison.

### Exercise G — Checking on a Replica

The primary committed a transaction and the ACK was lost. The API queries an asynchronous replica, does not see the order, and concludes it rolled back.

**Question:** Where is the flaw in this conclusion?

**Hint:** The replica may be lagging; query the primary or use a read mechanism with guaranteed consistency. If the primary was lost and failed over to a lagging replica, also account for RPO targets and durability policies.

## 17. Checklist for Designing Timeout and Retry Handling

- [ ] Distinguish pool, connect, statement, lock, transaction, HTTP, and broker timeouts.
- [ ] Never equate a timeout or SQLException with a write definitely not having happened.
- [ ] Know whether the command is before, inside, or after transaction COMMIT.
- [ ] Never equate executeUpdate/flush success with COMMIT success.
- [ ] Use a stable idempotency key for one business intent across all attempts.
- [ ] Scope keys properly by tenant/actor and pair them with payload matching.
- [ ] Enforce with UNIQUE/PRIMARY KEY, not merely SELECT before INSERT.
- [ ] Commit idempotency record and DB effects atomically when in the same database.
- [ ] When commit outcome is unknown, look up state from an authoritative source; replay with the same key.
- [ ] Retry entire transaction after confirmed serialization/deadlock; never blindly retry business errors.
- [ ] Configure backoff, jitter, budget, deadlines, and concurrency limits.
- [ ] Never repeat external DB side effects during transaction retries; use external keys, outbox, or compensation.
- [ ] Support UNKNOWN/PROCESSING states and reconciliation mechanisms in client/API.
- [ ] Account for replica lag, failover, and data durability scope.
- [ ] Emit logs/metrics by requestId, stage, attempt, and outcome without leaking sensitive data.
- [ ] Test lost ACK after commit, concurrent replay, key conflicts, and duplicate message handling.

**Takeaway:** a timeout is **a component's waiting time limit**, whereas whether data was written and committed is **the state of the processing system**. Those two events may not align. Reliable Java persistence design handles the possibility of committed-but-unacknowledged writes using **durable idempotency, reconciliation queries, and retries aligned with transaction boundaries**.
