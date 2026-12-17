# Mid-Transaction Errors and Application States to Handle

An e-commerce application receives a payment request for order 1001. The database updates the order to `PAID` and executes `COMMIT` successfully, yet immediately afterward the network connection drops before the application receives the response. On screen, the user only sees a timeout. They click "Pay Again"; if the system executes another charge without recognizing the prior request, the customer can be charged twice.

Another scenario: an application debits account A, the next statement to credit account B hits an error, yet the error-handling code still returns "success." Or PostgreSQL has marked the transaction as errored, yet the application keeps sending another SQL statement on the same transaction and only receives more errors.

These scenarios demonstrate that **database transactions and application state are related but not identical**. The database manages transaction state and commit outcomes; the application manages requests, responses, UI, retries, and external service interactions. When an error occurs mid-flow, the system must determine **what was actually committed, what remains unknown, and whether the next operation is safe**.

This lesson belongs to the **Transactions** chapter of module **DATABASE_FUNDAMENTALS**. It focuses on error handling at the transaction–application boundary, PostgreSQL SQL examples, application states, idempotency, retries, outbox, connection pools, and post-incident reconciliation. Examples are learning models; real payment or financial systems also require security controls, ledgers, regulatory compliance, and thorough testing.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **RDBMS transaction state** from the business state that **the application** displays and persists.
2. Classify errors occurring before the transaction, inside a statement, at commit, after commit, or when calling external services.
3. Explain why losing connection during `COMMIT` leaves the application **uncertain of the outcome**.
4. Use `COMMIT`, `ROLLBACK`, and `SAVEPOINT` properly; understand failed transaction states in PostgreSQL.
5. Distinguish business errors, constraint errors, retryable errors, and errors with unknown outcomes.
6. Design **idempotency keys** so retries do not create duplicate business effects.
7. Build a state machine for requests and responses, avoiding reporting success before obtaining valid confirmation.
8. Understand transactional outbox, idempotent consumers, sagas, and transaction limits when external services are involved.
9. Manage timeouts, statement cancellation, connection pools, logging, and post-incident reconciliation.

## 2. Two Kinds of State to Track

### 2.1. Database Transaction State

A transaction passes through logical phases:

| State | Meaning | Next Action |
|---|---|---|
| Not started | No explicit transaction open, or running in autocommit mode | Start a transaction or run a statement |
| Active | Statements are executing inside the transaction | Continue operations, commit, or roll back |
| Failed | A statement hit an error making the transaction unable to continue normally | Full rollback or rollback to a valid savepoint |
| Committed | Changes of the transaction are confirmed | Cannot roll back that transaction with ordinary SQL commands |
| Rolled back | Uncommitted changes are discarded | Start a new transaction if needed |

In PostgreSQL, after a statement error occurs inside an explicit transaction, the transaction usually transitions to a **failed/aborted** state. Subsequent statements are rejected with error `25P02` until the application executes `ROLLBACK` or an appropriate `ROLLBACK TO SAVEPOINT`.

Not every driver exposes transaction state identically in its API. Applications must obey the driver/framework contract and never infer that "having sent the next SQL statement" means the transaction is still healthy.

### 2.2. Application Request State

The application maintains its own lifecycle for a business request. Example:

```text
RECEIVED
   |
   v
VALIDATING
   |
   v
PROCESSING
   |
   +------> SUCCEEDED
   |
   +------> FAILED
   |
   +------> UNKNOWN / RECONCILIATION_REQUIRED
```

- `RECEIVED`: the system received the request.
- `VALIDATING`: validating inputs, permissions, and business preconditions.
- `PROCESSING`: executing the transaction or awaiting external services.
- `SUCCEEDED`: sufficiently reliable evidence confirms the required effect completed.
- `FAILED`: verified that the operation failed and produced no successful effect.
- `UNKNOWN`: the application cannot yet determine whether the operation committed; requires status lookup or reconciliation.

`UNKNOWN` represents **the application's state of knowledge**, not necessarily the transaction's state inside the database. For example, the database may have committed while the response was lost; lacking proof, the application temporarily knows only that the outcome is unknown.

### 2.3. Do Not Equate Transactions With HTTP Requests

One HTTP request can:

- Run multiple independent transactions.
- Execute one transaction containing multiple statements.
- Call an external service after the transaction commits.
- Time out on the client side while the server continues processing.
- Be resent when a user clicks again or a proxy retries.

Thus, "request ended" does not automatically mean the transaction rolled back; "transaction committed" does not mean all external steps finished either.

## 3. Points Where Errors Can Occur

Consider a simple flow:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant DB as PostgreSQL
    U->>A: Send payment request
    A->>DB: BEGIN
    A->>DB: Check and update order
    A->>DB: COMMIT
    DB-->>A: Commit confirmation
    A-->>U: Return result
```

Errors can occur at different points in time:

| Point in Time | Example | What Does the Application Know? |
|---|---|---|
| Before sending transaction | Invalid input, cannot connect to DB | Can confirm no DB effects occurred if no commands were sent |
| Inside a statement | `CHECK`, `UNIQUE`, or FK violation | Receives statement error; transaction may have entered failed state |
| After some statements, before commit | App throws exception, loses connection | If transaction has not committed, changes are not persisted; must roll back/close connection and verify per situation |
| At commit explicitly rejected | Deferred constraint violated at commit | Receives commit error; transaction did not commit successfully |
| `COMMIT` sent but response lost | Connection dropped, timeout | **Does not know for sure** whether commit succeeded or not |
| After commit, before responding to user | DB returns success, app crashes before sending HTTP response | DB committed; user may think operation failed |
| After DB commit, when calling external service | Payment gateway, email, or shipping system errors | DB transaction may have succeeded while the overall workflow is incomplete |

**Never use one generic error message for every case.** Each point requires a different recovery strategy.

## 4. Basic Transaction-Handling Rules

### 4.1. COMMIT and ROLLBACK

`COMMIT` confirms the transaction's changes. `ROLLBACK` discards uncommitted changes in the current transaction.

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001
  AND status = 'NEW';

COMMIT;
```

This is a minimal example. In a real application, check the updated row count; if zero rows matched, the order may not exist or is no longer in `NEW` status. Never observe that `UPDATE` raised no error and conclude the order transitioned status.

If business conditions are unmet:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001
  AND status = 'NEW';

-- If application determines no rows were updated:
ROLLBACK;
```

The application must rely on affected row counts or `RETURNING` to make decisions. `ROLLBACK` must be called on an open, still-usable transaction; if the connection is broken, the driver must discard that connection and the server cleans up uncommitted work upon detecting the session ended.

### 4.2. Do Not Continue an Errored PostgreSQL Transaction

Example intentionally violating a constraint:

```sql
CREATE TABLE demo_positive_values (
    value INTEGER NOT NULL CHECK (value > 0)
);

BEGIN;

INSERT INTO demo_positive_values VALUES (10);

-- This statement violates CHECK.
INSERT INTO demo_positive_values VALUES (-1);

-- Subsequent statement is also rejected because the transaction is in failed state.
SELECT * FROM demo_positive_values;

ROLLBACK;
```

After the `CHECK` error, PostgreSQL refuses to run the subsequent `SELECT` as if the transaction were still normal. The next error typically carries SQLSTATE `25P02` — `in_failed_sql_transaction`.

After `ROLLBACK`, row 10 inserted in this transaction is also discarded because it was never committed.

**Rule:** when a statement errors inside an explicit transaction, handle the exception and roll back the appropriate scope before reusing the transaction. Never swallow the exception and continue sending SQL.

### 4.3. SAVEPOINT for a Step Permitted to Fail Independently

If part of the work can be skipped while continuing the main transaction, use `SAVEPOINT`:

```sql
BEGIN;

INSERT INTO demo_positive_values VALUES (20);

SAVEPOINT optional_step;

-- Next statement is expected to violate CHECK.
INSERT INTO demo_positive_values VALUES (-5);

-- After error, return to the savepoint.
ROLLBACK TO SAVEPOINT optional_step;
RELEASE SAVEPOINT optional_step;

-- Transaction can continue after rolling back to the savepoint.
INSERT INTO demo_positive_values VALUES (30);

COMMIT;
```

The final result has two rows: 20 and 30. Row -5 is cancelled, while work prior to the savepoint is retained.

`SAVEPOINT` is not an independent nested transaction. It marks a point for rolling back partial operations inside an open transaction. If a severe error drops the connection or aborts the transaction externally, savepoints cannot rescue a terminated transaction.

Use savepoints only when business rules permit skipping the sub-step. For errors that invalidate the whole operation, roll back the entire transaction.

## 5. Classifying Errors by SQLSTATE

PostgreSQL returns `SQLSTATE` codes so applications can classify errors more reliably than parsing message strings. Common codes:

| SQLSTATE | Common Name | Meaning | Typical Handling Direction |
|---|---|---|---|
| `23502` | `not_null_violation` | Required column received `NULL` | Validate input data; do not retry blindly |
| `23503` | `foreign_key_violation` | Invalid parent reference or blocked deletion | Check relationships and business rules |
| `23505` | `unique_violation` | Duplicate unique key | Check business duplicates; may use `ON CONFLICT` if appropriate |
| `23514` | `check_violation` | `CHECK` constraint violation | Fix data or reject request |
| `40001` | `serialization_failure` | Schedule unacceptable under chosen isolation level | Retry **entire transaction** with bounds |
| `40P01` | `deadlock_detected` | Deadlock between transactions | Transaction aborted; can retry entire transaction |
| `25P02` | `in_failed_sql_transaction` | Transaction is in an error state | Rollback or rollback to savepoint |
| `57014` | `query_canceled` | Statement cancelled, e.g., timeout/cancel | Determine cause and transaction state |
| `08006` | `connection_failure` | Connection failed | Outcome may be unknown if occurring around commit |

The table lists common PostgreSQL examples; drivers may wrap errors in language-specific exception classes while still exposing `SQLSTATE`. Check your driver's documentation.

### 5.1. Business Errors vs. Infrastructure Errors

Errors can be grouped into:

- **Input/business errors:** negative amounts, disallowed order status, insufficient account balance. Return an appropriate message and never auto-retry with the same invalid data.
- **Constraint errors:** PK/FK/UNIQUE/CHECK violations. Usually indicate errors requiring request fixes or conflict handling; do not repeat the same statement unchanged.
- **Retryable contention errors:** serialization failures or deadlocks. Typically require re-running the entire transaction logic from the start with bounded retries.
- **Connection errors or timeouts:** uncertain whether the transaction committed. Requires looking up by request key or reconciliation.
- **Programming bugs:** misspelled column name, invalid type, mishandled exceptions. Fix the code rather than turning bugs into infinite retries.

**Not every SQL error should be retried.** Retrying a non-idempotent operation can duplicate business effects.

## 6. The Hardest Point: COMMIT Sent, Response Lost

### 6.1. Why Is the Outcome Unclear?

Suppose the application sends `COMMIT` over a TCP connection. PostgreSQL finishes committing successfully and sends the response. Yet the network breaks before the application receives the acknowledgment.

From the application's perspective, two scenarios look identical:

1. PostgreSQL committed; the response was lost on the return path.
2. The connection broke before PostgreSQL completed committing; the transaction ultimately rolled back.

The application sees only a connection error or timeout. **It cannot conclude commit failed merely because no response arrived.**

```mermaid
sequenceDiagram
    participant A as Application
    participant DB as PostgreSQL
    A->>DB: BEGIN and UPDATE
    A->>DB: COMMIT
    alt Commit succeeded, response lost
        DB->>DB: Commit transaction
        DB--xA: ACK lost
        Note over A: Application does not know outcome
    else Connection dropped before commit completed
        DB->>DB: Rollback uncommitted transaction
        DB--xA: Connection closed
        Note over A: Application still has no ACK
    end
```

**This is an ambiguous outcome state.** The application must neither report "definitely failed" nor report "succeeded" without evidence.

### 6.2. Do Not Blindly Resend Non-Idempotent Operations

Suppose the operation is:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1;
```

If the first commit succeeded while the response was lost, running the statement again deducts another 100. Checking for sufficient balance does not stop double deduction if the balance remains high.

**Safer approach:**

1. Attach a **unique request key (idempotency key)** to the business operation.
2. Record the request key and the business effect in the same transaction.
3. Upon timeout around commit, use a **new connection** to query status by the request key.
4. If a completed record exists, return the stored result; do not re-apply the effect.
5. If no record exists, verify whether retrying is safe per design using the same request key.
6. If status still cannot be verified, keep a pending/reconciliation state rather than guessing.

A read query finding no record immediately might still reflect an in-flight old transaction or a lagging read replica. For critical operations, query the authoritative primary and design locks/idempotency clearly.

### 6.3. Distinguishing Pre-COMMIT Errors From Unknown COMMIT Outcomes

| Situation | Can Confirm Transaction Did Not Commit? | Can Retry? |
|---|---|---|
| Validation fails before sending write SQL | Yes, if no DB effects occurred | After fixing input |
| Statement fails and transaction is rolled back | Yes, once rollback is confirmed | May re-run after handling root cause |
| Deadlock/serialization clearly reported by DB and aborted | Yes, that transaction did not commit | Usually retry whole transaction with bounds |
| Server returns explicit commit error from deferred constraint | Transaction did not commit successfully | Only after fixing root cause |
| Connection lost while sending/awaiting `COMMIT` response | **Not sure** | Safe retry only with idempotency/status lookup |
| DB commit succeeded, app crashes before returning HTTP | DB committed; client may not know | Return stored result when client resends same key |

Never collapse the last two rows into "timeout so roll back." Rolling back after a successful commit cannot undo an already-committed transaction.

## 7. Idempotency: Retrying Without Duplicating Effects

**Idempotency** is the property where repeating a request with the same identifier creates no unintended extra business effects. In write APIs, the standard mechanism is an **idempotency key**.

### 7.1. Tables Storing Requests and Outcomes

PostgreSQL example:

```sql
CREATE TABLE payment_requests (
    request_key UUID PRIMARY KEY,
    request_fingerprint TEXT NOT NULL,
    state VARCHAR(12) NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

CREATE TABLE payment_events (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key UUID NOT NULL UNIQUE
        REFERENCES payment_requests(request_key),
    order_id BIGINT NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Meaning:

- `request_key` identifies one business request; the PK blocks creating two requests with the same key.
- `request_fingerprint` is a fingerprint of the normalized payload, detecting reuse of the same key with a different payload.
- `payment_events.request_key UNIQUE` guarantees one request cannot produce two payment events.
- `state` represents processing progress. In a synchronous single-database flow, the `PROCESSING` row is created and transitioned to `COMPLETED` **inside the same transaction**, so an incomplete state is never committed separately.

Never store raw card details or payment secrets inside fingerprints. Use a hash of normalized fields per security policy, or store required non-sensitive fields for comparison.

### 7.2. Processing Flow Within One Transaction

Applications can use this conceptual sequence:

```text
BEGIN

1. INSERT payment_requests(request_key, fingerprint, state='PROCESSING')
   ON CONFLICT DO NOTHING
   RETURNING request_key.

2. If INSERT created a new row:
   a. Conditionally verify and update order status.
   b. Create payment_events with the same request_key.
   c. Update payment_requests.state = 'COMPLETED'.
   d. COMMIT.
   e. Return the newly created result.

3. If INSERT did not create a row:
   a. Read payment_requests by request_key.
   b. Compare fingerprint against the current request.
   c. If different: reject reusing the key for a different payload.
   d. If state = 'COMPLETED': read payment_events and return the prior result.
   e. If no valid result yet: handle per state and recovery workflow.

```

SQL for registering the request:

```sql
INSERT INTO payment_requests (
    request_key,
    request_fingerprint,
    state
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    'sha256:normalized-payload-hash',
    'PROCESSING'
)
ON CONFLICT (request_key) DO NOTHING
RETURNING request_key;
```

If one row returns, the current transaction registered a new key. If no row returns, read the existing record and verify the fingerprint. Under PostgreSQL `READ COMMITTED`, a unique conflict may wait for the transaction currently inserting that key to finish; the next statement can read the committed result. Under other isolation levels, a serialization failure may occur and must follow the retry policy.

**Important:** this is a structural skeleton, not a standalone executable procedure. Registration, order update, payment event creation, and completion marking must reside in the **same transaction**; the duplicate-key branch must never re-execute the effect.

### 7.3. Same Key, Different Payload

If key `K` was first used to pay order 1001 for 500, and later used for order 1002 for 900, the application must reject it. Never treat "duplicate key" simply as "return old result for any payload."

The fingerprint should cover key normalized business fields, such as:

```text
order_id
amount
currency
customer_id
payment_method_reference
```

Never put sensitive secrets directly into logs or error messages.

### 7.4. How Are Unknown COMMIT Outcomes Resolved?

If connection drops after sending commit:

- The old connection is no longer trustworthy to keep using.
- Open a new connection and look up `payment_requests` by the same `request_key`.
- If `COMPLETED` and the matching payment event exist, return the stored result.
- If not found, verify whether the old transaction ended and whether the read source is up to date; do not rely on a lagging replica to decide to re-execute.
- If still unverifiable, mark the application request **UNKNOWN/RECONCILIATION_REQUIRED** and continue reconciling.

Idempotency keys do not make the network more reliable; they let the application **recognize the same business intent** across multiple submissions.

## 8. Application States: Do Not Report Success Prematurely

### 8.1. Suggested State Machine

A workflow can use these states:

| State | Meaning | Safe to Report Complete to User? |
|---|---|---|
| `RECEIVED` | Request received | Not yet |
| `VALIDATING` | Validating inputs | Not yet |
| `PROCESSING` | Executing | Not yet |
| `SUCCEEDED` | Verified that required effects completed | Yes |
| `FAILED` | Confirmed failure with no successful effect | Yes, with appropriate reason |
| `UNKNOWN` | Could not determine outcome after communication error | No; show verifying status |
| `RECONCILIATION_REQUIRED` | Needs inspection of authoritative source or external service | No; route to operational handling |

Not every application must use these exact state names. What matters is **never merging "processing," "confirmed failed," and "unknown outcome" into a single state**.

### 8.2. When to Transition to SUCCEEDED?

For an operation solely within PostgreSQL, confirm success only after receiving an explicit commit confirmation or verifying committed state by idempotency key.

For a workflow combining DB and external services, define what **business success** means. For example, creating an order successfully while payment is pending may be `ORDER_CREATED / PAYMENT_PENDING`, not `ORDER_PAID`.

### 8.3. What Should the UI Say on Timeout?

Appropriate messaging when the outcome is unknown:

> Your request is being verified. Please do not submit a new request; the system will check the result of your current request.

If possible, display the request ID so users or support teams can look it up. Avoid showing "Payment failed" when money might actually have been charged; avoid showing "Payment succeeded" just because the application sent a commit command.

### 8.4. Business State vs. UI State

A browser tab may close or time out before the backend finishes. Therefore:

- Local UI state is not the source of truth.
- The backend should store a queryable request ID and business state.
- Users reopening the page can look up the same request.
- Webhooks or callbacks must be authenticated, deduplicated, and validated against the current state.

## 9. Retries: When to Retry, When to Stop?

Retries are essential for transient failures, yet flawed retries amplify outages.

### 9.1. Retry the Entire Transaction When the DB Confirms Abort

For `40001` or `40P01` in PostgreSQL, the current transaction was aborted. Standard handling is:

1. Roll back or close the transaction per driver instructions.
2. Wait briefly with jitter.
3. Start a new transaction.
4. Re-read data and execute **all business logic from the beginning**.
5. Cap retry attempts; if still failing, return a handleable error or enqueue for deferred processing.

Never re-run just the final statement. Decisions in the old transaction could rely on a snapshot or data that already changed.

### 9.2. Why Not Retry Only the UPDATE Statement?

Suppose the flow is:

```text
1. Read balance.
2. Check balance >= amount.
3. Debit.
4. Credit.
5. Record event.
```

If step 4 deadlocks and the transaction aborts, retrying step 4 alone will not restore step 3, which was rolled back. You must re-run the whole transaction with fresh checks.

### 9.3. Bounded Retries and Backoff

A typical policy:

- Retry at most a small configured number of attempts.
- Increase delay between attempts (*exponential backoff*).
- Add jitter so concurrent clients do not collide at the exact same instant.
- Enforce an overall timeout and load cap.
- Log SQLSTATE, attempt number, and correlation ID.
- Stop retrying when the error is invalid input or a business violation that cannot resolve itself.

Never write unbounded retry loops. If a system is overloaded, aggressive retries worsen congestion.

### 9.4. Do Not Blindly Retry Unknown COMMIT Outcomes

If the error is a dropped connection while awaiting `COMMIT`, you do not know whether the transaction committed. Retries must go through **idempotency/status lookup** first. Re-execute only when mechanisms guarantee the prior request left no effect or the same key prevents duplication.

| Error Type | Auto-Retry? | Condition |
|---|---|---|
| Bad data, `CHECK`/`NOT NULL` | No | User or business logic must fix |
| Unique violation from concurrent action | Do not retry blindly | Handle conflict or return current state |
| `40001` serialization failure | Usually yes | Retry entire transaction, bounded |
| `40P01` deadlock | Usually possible | Retry entire transaction, bounded |
| `25P02` failed transaction | Do not send more SQL | Roll back first |
| Connection lost before sending writes | Possible | Verify no prior effects and open new connection |
| Connection lost while awaiting `COMMIT` | Do not retry blindly | Look up status by idempotency key |
| External service call timeout | Unclear | Use provider-side request key, lookup, and reconcile |

## 10. Timeouts and Statement Cancellation

Timeouts can originate at multiple layers:

- **Client timeout:** application stops waiting for a response.
- **Proxy/load balancer timeout:** HTTP connection closes or response truncates.
- **Driver timeout:** driver stops waiting for SQL execution.
- **Database statement timeout:** PostgreSQL cancels the statement per configuration.
- **Lock timeout:** waiting for a lock exceeds allowed duration.
- **Transaction timeout or system limits:** depends on RDBMS and platform.

### 10.1. Client Timeout Does Not Prove the Database Stopped

The application can time out while the server is still executing. The driver may send a cancel request, yet the cancel can arrive too late or fail to arrive. If the transaction committed before the cancel processed, cancellation does not reverse the commit.

Therefore, on client timeout:

1. Log the request key and correlation ID.
2. Determine whether the driver sent a cancel or closed the connection.
3. Do not reuse the connection if its state is unclear.
4. Look up the result by key on the authoritative source.
5. Retry only once safe rules are confirmed.

### 10.2. Configuring Timeouts in PostgreSQL

Example setting transaction-local limits:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';

-- Queries inside transaction...

COMMIT;
```

`SET LOCAL` applies only to the current transaction and resets when the transaction ends. These numbers are examples only, not universal recommendations.

If `statement_timeout` cancels a statement inside an explicit transaction, the transaction enters an error state; the application must roll back or roll back to a savepoint. Never continue using that transaction normally.

## 11. SAVEPOINT and Handling an Optional Sub-Step That Can Fail

A transaction may contain mandatory steps and an optional step. For instance, creating an order is mandatory, whereas writing an auxiliary note may be skipped on failure.

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES (2001, 101, DATE '2026-12-15', 'NEW');

SAVEPOINT optional_note;

-- Illustrates a step that may fail.
INSERT INTO order_notes (order_id, note)
VALUES (2001, NULL);

-- If the note step fails and business rules permit skipping:
ROLLBACK TO SAVEPOINT optional_note;
RELEASE SAVEPOINT optional_note;

COMMIT;
```

The `order_notes` table is not created in this example; the snippet only demonstrates syntax. If the note were mandatory for order creation, you must not skip the error and commit the order. Deciding between rolling back to a savepoint vs. rolling back everything depends on **business semantics**, not merely whether savepoints exist.

In an application, pseudocode might look like:

```text
BEGIN
  execute main operations

  SAVEPOINT optional_part
  attempt secondary operation

  if secondary operation errors and skipping is allowed:
      ROLLBACK TO SAVEPOINT optional_part
  else:
      full ROLLBACK

COMMIT if all mandatory conditions pass
```

Never catch an exception and ignore it without restoring transaction state. In PostgreSQL, statement errors inside a transaction must be handled via rollback to savepoint or full rollback before continuing.

## 12. Connection Pools and Abandoned Transaction States

Applications typically borrow connections from a pool, do work, and return connections to the pool. A PostgreSQL connection preserves session and transaction state across checkouts if the pool reuses it.

### 12.1. Never Return a Connection in a Failed Transaction State to the Pool

Scenario:

1. Request A starts a transaction.
2. A statement errors; PostgreSQL marks the transaction failed.
3. Application code catches the exception yet forgets to roll back.
4. Request A returns the connection to the pool.
5. Request B checks out that same connection.
6. Request B sends `SELECT` and receives `25P02`.

This is a connection-lifecycle management bug. Every return to the pool must ensure the transaction has committed or rolled back, session state is cleaned per pool conventions, and the connection remains healthy.

### 12.2. Broken Connections Must Not Be Reused

If a socket closed or the driver marks a connection broken, do not try sending `ROLLBACK` over an unusable connection and keep using it. Mark/discard the connection via the driver/pool API. The server cleans up uncommitted transactions when it detects the session ended, though detection may not be instantaneous.

### 12.3. Session State Outside Transactions

Session settings such as search path, role, session variables, temporary tables, or advisory locks can leak across requests if the pool does not reset session state. Transactions are not the only state that can leak. Understand pool modes and checkout/checkin reset policies.

**Rule:** connection pools manage physical connections, not each request's business state. Applications must return connections in a clean state or discard them.

## 13. Transactions and External Services: No Automatic Shared COMMIT

A PostgreSQL transaction cannot roll back an action already performed by an external service. For example:

- Saving an order in PostgreSQL.
- Calling a payment gateway to charge funds.
- Sending a confirmation email.
- Calling an inventory service to reserve stock.

If the database commits successfully while the payment gateway fails, overall state is incomplete. If the gateway charged money while the response was lost, the application must query by transaction ID instead of issuing an uncontrolled new request.

### 13.1. Transactional Outbox

The **transactional outbox** pattern saves business changes and the message to publish inside the same database transaction:

```sql
CREATE TABLE orders_outbox_demo (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

When creating an order:

```sql
BEGIN;

INSERT INTO orders_outbox_demo (order_id, status)
VALUES (3001, 'PAYMENT_PENDING');

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload
)
VALUES (
    '22222222-2222-4222-8222-222222222222',
    3001,
    'OrderCreated',
    '{"order_id": 3001}'
);

COMMIT;
```

If commit succeeds, both order and outbox message exist. If the transaction rolls back, both are cancelled. A separate worker reads the outbox and dispatches events to brokers or external services.

**Outbox does not guarantee strict once-only delivery.** The worker may send successfully and crash before setting `published_at`, re-sending on restart. Consumers must therefore be idempotent by `event_id` or business key, supported by retries, dead-letter handling, and reconciliation.

### 13.2. State Machine for Asynchronous Workflows

Payment example:

```text
ORDER_CREATED
     |
     v
PAYMENT_PENDING
     |
     +------> PAYMENT_SUCCEEDED
     |
     +------> PAYMENT_FAILED
     |
     +------> PAYMENT_UNKNOWN
                  |
                  v
             RECONCILING
               /     \
              v       v
         SUCCEEDED   FAILED
```

`PAYMENT_UNKNOWN` does not mean payment failed. It means the system has not determined the outcome yet, e.g., after a provider timeout. Workers can query status by provider reference, handle webhooks, or run reconciliation.

### 13.3. Sagas and Compensating Steps

When a process spans multiple services that cannot share a single transaction, use a **saga**: each service executes local transactions, and when a later step fails, the system executes defined compensating actions.

Example: inventory reservation succeeded, payment failed, so the system sends a request to **release reserved inventory**. Compensation is not a physical rollback as though nothing ever happened; it is a new business operation with its own status and audit trail.

Do not call a saga a "distributed ACID transaction." Steps complete at different times and intermediate states must be managed.

## 14. Explicit Commit Errors vs. Unknown Commit Errors

Two cases must be separated:

### 14.1. Commit Returns an Explicit Error

A `DEFERRABLE INITIALLY DEFERRED` constraint can be evaluated at commit time. If data still violates it, PostgreSQL returns an error and the transaction does not commit.

The application receives the appropriate SQLSTATE, can record a confirmed failure, and notify the caller. Never treat this as "commit succeeded but response lost."

### 14.2. Connection Lost While Awaiting Commit Response

The application receives no final result. It cannot tell whether the server committed or not. Here it must query status by idempotency key or unique business record.

### 14.3. After Commit, Returning the Response Fails

If the driver received commit confirmation yet the application crashed before sending the HTTP response, the transaction committed. When the client retries, the system must return the old result based on the request key rather than repeating the operation.

| Case | Did DB Commit? | Handling |
|---|---|---|
| Commit returns success | Yes | Update application status to succeeded |
| Commit returns constraint error | No | Report confirmed failure; fix data/logic |
| Connection lost awaiting commit | Unknown to application | Query status; do not retry blindly |
| Commit succeeded, HTTP response lost | Yes | Retry with same key and return prior result |

## 15. Logging, Correlation IDs, and Observability

During incidents, operations teams must correlate a request across client, application, database, and external services. Log these identifiers:

- **Request ID / correlation ID:** identifies a client call attempt.
- **Idempotency key:** identifies the retryable business intent.
- **Transaction/business ID:** identifies the order, payment, transfer, or batch.
- **Provider reference:** transaction ID from the payment gateway or external system.
- **SQLSTATE:** error classification from PostgreSQL.
- **Attempt number:** current retry attempt.
- **Transaction outcome:** commit success, rollback, aborted, or unknown.
- **Timestamps:** request receipt, transaction start, commit, response receipt, and reconciliation completion.

Never log raw passwords, tokens, card numbers, or sensitive payloads verbatim. Use masked/normalized fields per security policy.

### 15.1. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Transaction commit/rollback ratio | Write-path health |
| `40001` and `40P01` error counts | Concurrency contention level |
| Connection errors around commit | Risk of unknown outcomes |
| Count of requests in `UNKNOWN` state | Reconciliation backlog needing action |
| Age of `PROCESSING` requests | Stuck requests |
| Average retry count | Stability and extra load |
| Duplicate idempotency requests | Client retry/duplicate rate |
| Outbox backlog and event age | Event publishing lag |
| Consumer duplicates/retries | Message processing quality |
| Reconciliation mismatches | Drift between source DB and external systems |

A system can show low SQL error rates while abandoning many requests in `UNKNOWN` state. Tracking **business outcomes** is just as important as tracking database errors.

## 16. Reconciliation and Post-Error Recovery

Reconciliation compares state stored across authoritative sources to determine which requests succeeded, failed, or remain unknown.

A workflow for unresolved requests might be:

1. Fetch overdue `UNKNOWN` or `PROCESSING` requests.
2. Query the primary DB by idempotency key.
3. If a completed record exists, synchronize application state and return the stored result.
4. If no record exists, verify that the old transaction terminated and the read source is authoritative.
5. If external services are involved, check provider references or received webhooks.
6. Retry only when idempotency rules and authoritative state permit.
7. Record the recovery decision and preserve an audit trail.

### 16.1. Querying Pending Requests

Example:

```sql
SELECT request_key, request_fingerprint, state, created_at
FROM payment_requests
WHERE state = 'PROCESSING'
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '10 minutes'
ORDER BY created_at;
```

In a single-transaction synchronous model like Section 7, `PROCESSING` rows should not commit separately; therefore this query normally returns zero committed rows in that state. It is more useful when a system deliberately commits a pending state and processes asynchronously. Understand your architecture before treating this as a monitoring query.

### 16.2. Checking Completed Requests

```sql
SELECT
    r.request_key,
    r.state,
    p.payment_id,
    p.order_id,
    p.amount
FROM payment_requests AS r
LEFT JOIN payment_events AS p
  ON p.request_key = r.request_key
WHERE r.request_key =
    '11111111-1111-4111-8111-111111111111';
```

This query simply demonstrates reading stored state and results. In real systems, ensure reads go to the primary or a source with consistency suitable for resolving ambiguous commits.

### 16.3. Never Manually Edit Data Just to "Make It Balance"

When discovering mismatched balances, order statuses, or payment records, do not run manual updates solely to make two numbers match. Determine authoritative sources, transaction history, fees, refunds, retries, and cutoff timestamps before adjusting. Every adjustment must carry a documented reason, proper authorization, audit log, and business approval workflow.

## 17. Deliberate Failure Testing

A transactional system must be tested not only on happy paths, but also at failure points.

### 17.1. Testing Statement Errors

- `NOT NULL` violations.
- `CHECK` violations.
- `UNIQUE` violations.
- FK violations.
- Type errors or out-of-domain values.
- Verify transactions are marked failed and rolled back cleanly.

### 17.2. Testing Concurrency Errors

- Two transactions updating the same account.
- Deadlocks when two transactions lock accounts in opposite orders.
- Serialization failures.
- Two concurrent requests with the same idempotency key.
- Retrying after the first request already committed.

### 17.3. Testing Commit-Boundary Failures

- Dropping the connection before sending commit.
- Dropping the connection while awaiting commit response.
- Commit succeeds, then stopping the app before returning HTTP response.
- Client timeout while the database keeps processing.
- Restarting the worker after sending an event yet before marking it sent.

These tests require controlled environments, synthetic data, and observable outcomes. Never randomly kill connections on production systems.

### 17.4. Test Assertions

After each test case, verify:

- Final transaction state.
- Balances or business data before/after.
- Whether duplicate business records exist.
- Whether idempotency keys return the same result across retries.
- Whether request state accurately reflects DB outcomes.
- Whether outbox/consumers skipped or duplicated work.
- Whether logs capture correlation IDs and SQLSTATE without leaking sensitive data.

## 18. Common Mistakes and Misconceptions

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating timeout as guaranteed rollback | May execute the operation a second time after first commit succeeded | Look up by idempotency key |
| Returning success immediately upon sending `COMMIT` | App reports success when DB has not confirmed | Transition to `SUCCEEDED` only with proof |
| Catching exception and continuing SQL in failed transaction | PostgreSQL returns `25P02` | Roll back or roll back to savepoint |
| Retrying only the last statement | Skips earlier checks and writes | Retry the entire transaction when aborted |
| Retrying all SQL errors | Repeats business errors, adds load, duplicates effects | Classify by SQLSTATE and semantics |
| Retrying unknown commit outcomes without a key | Can double-charge or double-create orders | Idempotency, lookup, and reconciliation |
| Reusing the same key for a different payload | Returns wrong prior result | Compare payload fingerprints |
| Thinking DB transaction includes external APIs | DB commits while external service fails or vice versa | Outbox, state machine, saga, and compensation |
| Returning connection in failed transaction to pool | Next request hits `25P02` | Roll back and reset, or discard connection |
| Treating client cancel as guaranteed server stop | Server may have finished or still be running | Look up status and control timeouts |
| Marking `PROCESSING` and forgetting to finish | Stuck requests nobody recovers | Monitor state age and reconcile |
| Logging only message text | Hard to classify errors reliably | Log SQLSTATE, request key, and transaction outcome |
| Treating outbox as exactly-once delivery | Consumer can receive duplicate events | Idempotent consumers and deduplication |
| Manually editing numbers without auditing | Loses root cause and history | Reconcile, approve, and record proper adjustments |

## 19. Error-Handling Workflow for a Write Request

Reference flow:

```mermaid
flowchart TD
    A["Receive request + idempotency key"] --> B["Validate data and permissions"]
    B --> C{"Valid input?"}
    C -->|"No"| F["Return deterministic error"]
    C -->|"Yes"| D["BEGIN transaction"]
    D --> E["Register key + check prior outcome"]
    E --> G{"New key?"}
    G -->|"No"| H["Read fingerprint and prior outcome"]
    H --> I{"Same payload and completed?"}
    I -->|"Yes"| J["Return prior outcome"]
    I -->|"No"| K["Reject or route to reconciliation"]
    G -->|"Yes"| L["Check invariants and update"]
    L --> M{"Error?"}
    M -->|"Yes"| N["ROLLBACK / classify error"]
    M -->|"No"| O["COMMIT"]
    O --> P{"Received commit confirmation?"}
    P -->|"Yes"| Q["SUCCEEDED"]
    P -->|"Unknown"| R["UNKNOWN: look up by key"]
    N --> S["Conditional retry or FAILED"]
```

This is a conceptual flow; the `New key?` branch must be implemented properly using DB uniqueness and transaction guarantees. Never return a prior result if the fingerprint differs, and never create a new effect simply because a temporary read did not immediately show a record.

### Pre-Release Checklist

- [ ] All mandatory multi-step operations sit inside appropriate transaction boundaries.
- [ ] Application verifies updated row counts or uses `RETURNING`.
- [ ] All exceptions inside transactions roll back the appropriate scope.
- [ ] SQLSTATE codes are classified; retries are bounded.
- [ ] Errors around commit are handled as potentially unknown outcomes.
- [ ] Critical write APIs enforce idempotency keys or equivalent protection.
- [ ] Same key with a different payload is rejected.
- [ ] State machine distinguishes pending, success, failed, and unknown.
- [ ] Connection pool never receives failed transactions or broken connections.
- [ ] External service interactions use outbox/idempotency/reconciliation appropriately.
- [ ] Correlation IDs are logged and commit-boundary failures are tested.

## 20. Self-Check Exercises

### Exercise 1. Error After First Statement

A PostgreSQL transaction executes a successful `INSERT`, and the second statement violates `CHECK`. The application catches the exception and runs `SELECT` on the same transaction.

**Question:** What happens?

**Answer:** The transaction is in an error state; the subsequent `SELECT` is rejected, typically with `25P02`. You must `ROLLBACK` or roll back to a savepoint before continuing.

### Exercise 2. Timeout During COMMIT

An application sends `COMMIT` and receives a connection-loss error. Can it conclude the transaction rolled back?

**Answer:** **No.** The server may have committed with the response lost, or failed to finish and rolled back. From the application's view this is an unknown outcome; look up by idempotency key or reconcile.

### Exercise 3. Retrying a Money Transfer

A request to debit 100 from account A and credit 100 to B committed, yet the HTTP response was lost. The client resends the request without an identifier.

**Question:** What is the risk?

**Answer:** The system can execute the transfer a second time. A unique idempotency key is required, storing the result in the same transaction and returning the prior result when the same key arrives.

### Exercise 4. Retrying a Serialization Failure

PostgreSQL returns SQLSTATE `40001` in a multi-step transaction.

**Question:** Should you re-run the last statement or the entire transaction?

**Answer:** Typically you must **retry the entire transaction from the start**, including reads, checks, and writes, because earlier decisions may have relied on a snapshot that is no longer valid.

### Exercise 5. Deadlock

Two transactions lock accounts in opposite orders and PostgreSQL aborts one with `40P01`.

**Question:** How do you reduce the risk and handle the error?

**Answer:** Standardize lock ordering (e.g., ascending account ID), keep transactions short, and retry the entire aborted transaction with bounds and backoff.

### Exercise 6. Transaction and External Service

The DB committed an order in `PAYMENT_PENDING` status, yet calling the payment gateway timed out.

**Question:** Should you immediately roll back the order with an SQL command?

**Answer:** Not by default. The gateway may have received or charged the payment. Query by provider reference/idempotency key, update the state machine, and reconcile; use outbox or saga per architecture.

### Exercise 7. Connection Pool

A request encounters a `CHECK` error, catches the exception, and fails to roll back before returning the connection to the pool. The next request receives the same connection and gets `25P02`.

**Question:** Where is the bug and how do you fix it?

**Answer:** This is a transaction/connection management bug in the application. Always roll back/reset connections before returning them to the pool; if a connection is broken, discard it rather than reusing it.

### Exercise 8. Reused Idempotency Key

Key `K` paid order 1001 for 500. The client sends key `K` again for order 1002 for 900.

**Question:** What should the system do?

**Answer:** Compare fingerprints; if the payload differs, reject the request and record the conflict. Neither return the old result as if the requests matched nor execute a second transaction under the same key.

### Exercise 9. SAVEPOINT

A transaction creates an order and then writes an optional note. Writing the note errors, yet business rules permit the order to exist without a note.

**Question:** What is the appropriate handling?

**Answer:** Place a savepoint before the note step; on error, roll back to the savepoint, release the savepoint, and commit the order creation if all mandatory conditions remain valid. If the note were mandatory, roll back everything.

### Exercise 10. Classifying State

An application times out awaiting payment from a provider. There is no explicit success or failure response.

**Question:** Should it mark `FAILED` or `UNKNOWN`?

**Answer:** `UNKNOWN` or an equivalent state such as `RECONCILIATION_REQUIRED`, because it is not yet established whether the provider processed the payment. Query status before retrying.

### Exercise 11. Outbox and Duplicate Delivery

A worker publishes an outbox event successfully yet crashes before updating `published_at`. The worker restarts and publishes the event again.

**Question:** How do you prevent duplicate business effects?

**Answer:** Consumers must be idempotent / deduplicate by `event_id` or business key; an outbox preserves the link between source commit and event intent, yet does not guarantee strict once-only delivery by itself.

### Exercise 12. Multiple-Choice

Which statement is most accurate?

A. If a client times out, PostgreSQL definitely rolled back.

B. If `COMMIT` returns no response, the transaction definitely did not commit.

C. Every SQL error should retry the same statement.

D. When connection drops around `COMMIT`, the application may not know the outcome; idempotency and status lookup are needed for safe recovery.

**Answer:** **D**. A and B draw false conclusions from timeouts; C can duplicate effects or repeat business errors.

## 21. Summary

When errors occur between a transaction and an application, the most critical step is **determining which boundaries completed and which states remain unknown**. A transaction can commit while the application misses the response; the application can report an error when a business effect already exists; or PostgreSQL can mark a transaction failed while application code continues sending statements.

Remember these principles:

1. **Separate transaction state from application state.** Request timeout does not equal transaction rollback.
2. **Handle failed transactions properly.** PostgreSQL requires full rollback or rollback to a savepoint before continuing after a statement error.
3. **Never retry blindly.** Retrying serialization/deadlock errors usually requires re-running the entire transaction; unknown commit outcomes must be looked up first.
4. **Use idempotency keys for retryable operations.** Persist key, fingerprint, and outcome inside the same transaction to recognize duplicate requests.
5. **Keep unknown states separate from confirmed failures.** Use state machines, lookups, and reconciliation instead of guessing.
6. **Do not assume DB transactions cover external services.** Outbox, idempotent consumers, sagas, and compensating steps manage multi-system workflows.
7. **Keep connections clean and observable.** Roll back/reset before returning to pools, discard broken connections, log SQLSTATE/correlation IDs, and deliberately test failure paths.

A reliable system is not one that never hits timeouts or deadlocks. It is one that **classifies errors accurately, prevents duplicate effects, verifies outcomes, and recovers under control** when components fail to observe the same result together.
