# Transaction Retries and the Meaning of Idempotent Operations

A customer clicks **Place Order**. The server records the order, decrements inventory, and commits successfully, yet the response is lost in transit. The browser sees only a timeout. The customer clicks again; if the server creates a new order and decrements stock a second time, the same purchase intent has been executed twice.

Another scenario: two concurrent update transactions cause the DBMS to detect a deadlock or serialization failure. The DBMS aborts one transaction to preserve correctness. The application can re-run that transaction, yet it must re-run **the right unit of work**, against fresh data, under a bounded retry policy.

These two situations lead to two related yet distinct concepts:

- **Transaction retry:** re-executing a transaction that failed or whose outcome is unknown, under appropriate conditions and policies.
- **Idempotency:** ensuring that sending the same business intent multiple times produces **an end effect equivalent to executing it once** under the defined contract.

An operation may need a retry yet not be safe to repeat blindly. Conversely, an idempotent operation can be called multiple times while leaving the business result equivalent to a single execution. A reliable system must design both **how to identify retryable failures** and **how to prevent a request from executing twice**.

This lesson belongs to the **Concurrent Access** chapter of the `DATABASE_FUNDAMENTALS` module. We will use an order-placement and stock-reservation workflow to learn error classification, transaction boundary definition, idempotency key design, commit-timeout recovery, external service coordination, and retry test design.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish retry, idempotency, at-least-once delivery, and the concept of "exactly once."
- Classify errors into business rejections, permanent failures, transient errors with confirmed rollback, and ambiguous commit outcomes.
- Explain why you must retry **the entire transaction** on serialization or deadlock errors rather than only re-running the last SQL statement.
- Design idempotency keys with scope, retention, and request payload fingerprints.
- Use unique keys and transactions to create only one business effect per request.
- Handle lost responses after commit by looking up or resending with the same idempotency key.
- Distinguish DBMS data changes from external non-transactional effects such as sending emails, charging payments, or creating shipping labels.
- Apply transactional outbox, inbox/deduplication, and retries with backoff/jitter when needed.
- Build tests for multiple sessions, timeouts, deadlocks, retries, and same-key/different-payload cases.

## 2. Running Scenario: Placing an Order Over an Unreliable Network

A store has product `P501` with available inventory 1. A customer sends an order creation request with:

| Attribute | Example Value |
|---|---|
| Customer | `C101` |
| Product | `P501` |
| Quantity | 1 |
| Confirmed unit price | 3,000,000 VND |
| Idempotency key | `checkout-7f2a...` |
| Business intent | Create one order for this checkout confirmation |

The server receives the request and executes:

1. Verify customer, quote, product, and quantity.
2. Decrement inventory if sufficient.
3. Create the order and order line items.
4. Record the request processing outcome.
5. Commit.
6. Return the order ID to the customer.

The hard part is that **server and client do not always know the same thing about the outcome**. The server may finish committing while the client times out. A proxy may resend the request. A worker may receive the same message again. A user may click the button twice.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as Database
    C->>A: POST checkout + idempotency key K
    A->>DB: BEGIN, create order and record K's result
    DB-->>A: COMMIT succeeded
    Note over A,C: Response lost on the network
    C->>A: Resend same request and key K
    A->>DB: Look up K
    DB-->>A: Return stored order result
    A-->>C: Return the same order_id
```

The goal is that the resend **neither creates an extra order nor decrements stock again**. The client receives the same committed result, even though the first response was lost.

## 3. Retry and Idempotency Solve Two Different Problems

### 3.1. Retry Is the Decision to Re-Run After an Error

A request can fail due to:

- Deadlock.
- Serialization failure.
- Lock wait timeout.
- Temporary database unavailability.
- Connection drop before the transaction begins.
- Connection drop mid-SQL execution.
- Connection drop right during or after COMMIT.

Not all cases mean the same thing. In some failures, the DBMS confirms the transaction rolled back; in others, the application **does not know whether commit succeeded**.

Retries must answer:

1. Is this error likely to resolve on its own after waiting briefly?
2. Is the previous transaction guaranteed to have rolled back?
3. Can the entire logic be re-run against a fresh snapshot?
4. If the previous attempt actually committed, would re-running cause duplicate side effects?
5. Is there enough time left within the request deadline?

### 3.2. Idempotency Is a Property of the Business Operation

An operation is considered idempotent when executing the same intent multiple times produces **a final effect equivalent to executing it once** per the defined contract.

Example of a state update:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT';
```

Transitioning state to `CANCELLED` can be designed idempotently: after the first execution, subsequent calls find no row in `PENDING_PAYMENT` left to transition. Yet if each call also restocks inventory, sends an email, or issues a refund without safeguards, the overall operation **is still not idempotent**.

Non-idempotent example:

```sql
UPDATE inventory
SET available = available + 1
WHERE product_id = 501;
```

Running once adds 1; running twice adds 2. If this is the restock step upon order cancellation, a duplicate cancel request could restock twice.

### 3.3. Idempotent Does Not Mean SQL Changes Nothing on the Second Call

An idempotent request can:

- On the first call, create the order and return the order ID.
- On the second call, create no extra order yet read back the already-created order ID.
- On the third call, return the same stored result.

Calls do not necessarily return identical timestamps or transport metadata, yet **the core business effect** must obey the contract. If responses contain time-varying fields, define clearly which parts replay from the original result and which are read fresh.

### 3.4. Four Terms to Distinguish

| Concept | Meaning |
|---|---|
| **At-most-once** | A message/operation is processed at most once; it may be lost if processing fails. |
| **At-least-once** | The system keeps resending until proper acknowledgment; messages may arrive multiple times. |
| **Idempotent processing** | Repeatedly processing the same request identifier produces no unintended extra effects. |
| **Exactly-once effect** | The observable business effect occurs only once within a defined system scope and contract. |

In distributed systems, guaranteeing "exactly-once" message delivery across networks, DBMSs, and external services as an absolute property is very hard. The common design is **at-least-once delivery + idempotent processing + unique keys/reconciliation** to achieve a once-only business effect within a defined boundary.

Never advertise "exactly once" without specifying **once where, with respect to which identifier, for how long keys are retained, and whether external services are included**.

## 4. Classifying Errors Before Retrying

### 4.1. Business Errors: Do Not Retry Automatically

Examples:

- Product out of stock.
- Customer lacks permission to order.
- Quote expired.
- Invalid quantity.
- Order already paid so it cannot be cancelled via the current flow.
- Unique key violation because the user genuinely submitted a disallowed duplicate business code.

These are outcomes or rejections that require **changing inputs or business workflow**, not waiting briefly and blindly resending endlessly.

### 4.2. Transient Errors Where Rollback Is Known

Examples:

- The DBMS detects a deadlock and aborts a transaction.
- The DBMS raises a serialization failure because the schedule violates the isolation level.
- Certain lock timeouts abort the transaction per DBMS/config.
- Connection fails before any write command reaches the server.

These cases can be retried, after confirming the old transaction ended or rolled back, by re-running **the entire unit of work**.

### 4.3. Ambiguous Outcome

The riskiest scenario:

1. Application sends `COMMIT`.
2. DBMS commits successfully.
3. Connection drops before the client receives confirmation.

The client sees only a network error. It cannot deduce that the transaction rolled back.

```mermaid
flowchart TD
    A["Client sends COMMIT"] --> B{"Received confirmation?"}
    B -->|"Yes"| C["Outcome confirmed"]
    B -->|"No / timeout"| D["Ambiguous outcome"]
    D --> E["Look up by idempotency key"]
    E --> F{"Completed result exists?"}
    F -->|"Yes"| G["Return stored result"]
    F -->|"No"| H["Retry same key per policy"]
```

Never assume **timeout = rollback**. This is why a stable idempotency key is critical.

### 4.4. Action Classification Table

| Error Type | Example | Auto Retry? | Handling |
|---|---|---|---|
| Invalid input | Negative quantity, missing customer ID | No | Return validation error. |
| Business rejection | Out of stock, expired quote | Do not retry blindly | Return business outcome; customer can form a new intent. |
| Constraint violation from data/logic | Unexpected FK, CHECK, UNIQUE | Usually no | Fix data or code bug; do not loop indefinitely. |
| Deadlock | DBMS aborts a transaction | Possible | Roll back and retry entire transaction with limits. |
| Serialization failure | Non-serializable schedule | Possible | Re-run entire transaction with fresh snapshot. |
| Lock timeout | Failed to acquire lock in time | Policy-dependent | Verify transaction state, backoff, and retry if appropriate. |
| DB unavailable before write | Connection cannot be established | Possible | Bounded retry within deadline. |
| Connection lost around commit | Unknown whether commit succeeded | Do not retry as a new transaction | Look up/retry using the same idempotency key. |
| Permission or syntax error | Permission denied, SQL syntax error | No | Fix deployment/configuration. |

## 5. When a Transaction Fails, What Scope Must Be Retried?

### 5.1. Why Not Re-Run Only the Last SQL Statement?

Suppose an order transaction:

1. Reads product price and status.
2. Checks sellable quantity.
3. Decrements inventory.
4. Creates the order.
5. Creates order line items.
6. Records the request outcome.
7. Commits.

If the DBMS reports a serialization failure at the final step, earlier read results may no longer hold. Retrying only `INSERT order_items` ignores decisions made against the old snapshot.

**The retry unit must encompass all logic requiring consistency**: start a fresh transaction, re-read data, re-check conditions, apply changes, and commit again.

### 5.2. Inventory Deduction Transaction Example

```sql
-- PostgreSQL: example transaction for a single product.
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;

-- Application checks affected row count.
-- If 0: ROLLBACK and return out-of-stock/invalid result.

INSERT INTO orders (
    order_id, customer_id, status
)
VALUES (
    :order_id, :customer_id, 'PENDING_PAYMENT'
);

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_at_order
)
VALUES (
    :order_id, 1, :product_id, :quantity, :confirmed_unit_price
);

COMMIT;
```

If a deadlock or serialization failure causes the transaction to roll back, the application must start a **new transaction** and execute from the beginning. On the fresh attempt:

- Prices/quotes must be re-validated per pricing rules.
- Inventory must be re-checked.
- Order status and customer permissions must be re-read.
- No changes from before the rolled-back transaction may be assumed to persist.

DDL and column names here are illustrative; real systems need properly generated primary keys, request keys, multiple line items, constraints, and pricing/tax rules.

### 5.3. Do Not Sleep/Wait While Still Holding a Transaction and Locks

An anti-pattern:

```text
BEGIN
  acquire inventory lock
  hit transient error
  SLEEP 5 seconds
  retry SQL statement inside the same transaction
COMMIT
```

If the transaction still holds locks or was marked failed by the DBMS, this neither recovers valid state nor releases resources promptly.

The proper sequence is typically:

1. Roll back / let the DBMS close the failed transaction.
2. Close or return the connection per pool rules.
3. Wait backoff **outside any transaction**.
4. Open a new transaction.
5. Re-run the entire logic.

## 6. Idempotency Key: Identifying One Business Intent

### 6.1. Generated per Confirmation, Not per Transmission

The client creates one unique key for **one checkout intent**. If the request times out and must be resent, the client reuses that exact same key.

- Same cart, same confirmation, retry due to timeout: **keep the same key**.
- Customer changes quantity or confirms a new order: generate a **new key**.
- Clients must not generate a new key simply because no response arrived; otherwise, the server cannot tell a resend apart from a brand-new intent.

Keys can be random UUIDs or hard-to-guess identifiers. Do not use simple sequential integers that could be guessed if keys are also used to query results.

### 6.2. Uniqueness Scope of Keys

All customers system-wide do not have to share a single flat key namespace. You can choose a composite key:

```text
(customer_id, operation_name, idempotency_key)
```

or:

```text
(tenant_id, endpoint_or_operation, idempotency_key)
```

The scope must ensure:

- Two different customers do not accidentally collide.
- Two different operation types do not unintentionally share a key.
- Retries of the same intent always find the exact same record.

If keys can be used across multiple tenants, never omit tenant/scope from the unique constraint.

### 6.3. Same Key with Different Payload Is an Error

Suppose key `K1` initially sends:

```json
{
  "product_id": 501,
  "quantity": 1
}
```

Later the client accidentally reuses `K1` with quantity 5. If the server inspects only the key and returns the old result, the user will be confused; if the server creates a new request, idempotency is broken.

Store a **request fingerprint**, typically a hash of a canonicalized representation of the payload and business-relevant attributes. When the key already exists:

- Same fingerprint: same intent; safe to replay the result.
- Different fingerprint: reject reusing the key for different content.

Canonicalize the payload before hashing: JSON field ordering, numeric formatting, currency, merged line items, API version, and meaningful attributes. Exclude non-business telemetry fields like timestamps if they change on each retry.

## 7. Storing Idempotency Outcomes Alongside Business Data

A common design is a request-tracking table:

```sql
-- PostgreSQL: illustrative schema.
CREATE TABLE idempotency_records (
    customer_id BIGINT NOT NULL,
    operation_name VARCHAR(40) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_fingerprint BYTEA NOT NULL,
    state VARCHAR(16) NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED')),
    order_id BIGINT REFERENCES orders(order_id),
    response_status INTEGER,
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (customer_id, operation_name, idempotency_key),
    CHECK (
        state <> 'COMPLETED'
        OR (response_status IS NOT NULL AND response_body IS NOT NULL)
    )
);
```

Meaning:

- `customer_id` and `operation_name` bound key scope.
- `idempotency_key` identifies one intent.
- `request_fingerprint` detects same key with different payload.
- `state` represents processing status.
- `order_id` links to the business effect.
- `response_status` and `response_body` allow replaying the stored result.
- The composite primary key prevents two records for the same scope and key.

In the **single atomic transaction** model, the `PROCESSING` row is inserted, the order is created, and then that row is updated to `COMPLETED` **before the same COMMIT**. Other transactions do not see uncommitted rows. If the transaction errors and rolls back, both the idempotency row and the order/inventory changes roll back together.

Therefore, in this design **never commit a PROCESSING row and abandon it**. If you want to persist in-progress state across multiple transactions, you need a different model with leases, owner tokens, timeouts, and recovery workflows; section 10 analyzes that.

The table above is a PostgreSQL example: `BYTEA` and `JSONB` are engine-specific types. Other DBMSs need equivalent types and syntax.

## 8. Idempotent Order Creation Flow in One Transaction

### 8.1. Execution Flow

```mermaid
flowchart TD
    A["Receive request + key K + fingerprint H"] --> B["BEGIN"]
    B --> C["Attempt to register (scope, K) with UNIQUE"]
    C --> D{"Key registration succeeded?"}
    D -->|"Yes"| E["Check inventory and create order"]
    E --> F["Save response and mark COMPLETED"]
    F --> G["COMMIT"]
    G --> H["Return stored result"]
    D -->|"No"| I["Read existing record"]
    I --> J{"Fingerprint matches?"}
    J -->|"No"| K["Reject: key reused for different payload"]
    J -->|"Yes"| L["Return stored result"]
```

### 8.2. SQL to Register the Key

In PostgreSQL, you can use `INSERT ... ON CONFLICT DO NOTHING RETURNING` to attempt claiming processing rights:

```sql
INSERT INTO idempotency_records (
    customer_id,
    operation_name,
    idempotency_key,
    request_fingerprint,
    state
)
VALUES (
    :customer_id,
    'CREATE_ORDER',
    :idempotency_key,
    :request_fingerprint,
    'PROCESSING'
)
ON CONFLICT (customer_id, operation_name, idempotency_key)
DO NOTHING
RETURNING customer_id;
```

If one row is returned, the current transaction created the key record and is the one executing the order creation flow.

If no row is returned, the key already exists or another transaction is concurrently competing to register it. The application reads the existing record in the next statement, compares fingerprints, and retrieves the completed result.

**Understand the contention mechanic:** when another transaction is inserting the same unique key without committing yet, PostgreSQL may have to wait for that transaction's outcome before deciding conflict. If the first commits, the second cannot insert; if the first rolls back, the second can insert successfully. At higher isolation levels or on serialization failures, the application still must handle errors and retry per policy.

### 8.3. Flow for the Winner Claiming the Key

After key registration returns one row:

```sql
-- PostgreSQL: remainder runs inside the same transaction.
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;

-- Application must confirm exactly 1 row was updated.
-- If 0 rows: order creation did not succeed; roll back or store
-- a final rejection outcome per the idempotency contract.

INSERT INTO orders (
    customer_id,
    status,
    created_at
)
VALUES (
    :customer_id,
    'PENDING_PAYMENT',
    CURRENT_TIMESTAMP
)
RETURNING order_id;

-- Insert order_items rows per confirmed quote.
-- Application builds response containing the returned order_id.

UPDATE idempotency_records
SET state = 'COMPLETED',
    order_id = :new_order_id,
    response_status = 201,
    response_body = :response_json,
    completed_at = CURRENT_TIMESTAMP
WHERE customer_id = :customer_id
  AND operation_name = 'CREATE_ORDER'
  AND idempotency_key = :idempotency_key;

COMMIT;
```

These commands are **an SQL skeleton paired with application orchestration**, not a standalone runnable script: the application captures `order_id` from `RETURNING`, inserts line items, checks updated row counts, and builds the response. All business changes and idempotency outcomes belong to the same transaction.

If inserting line items or updating the idempotency record fails, rollback cancels both inventory deduction and order creation. Never return HTTP success before commit is confirmed.

### 8.4. Flow for a Duplicate Request

If claiming the key returned nothing, read the existing record:

```sql
SELECT request_fingerprint,
       state,
       order_id,
       response_status,
       response_body
FROM idempotency_records
WHERE customer_id = :customer_id
  AND operation_name = 'CREATE_ORDER'
  AND idempotency_key = :idempotency_key;
```

Handling:

1. No record found because the competing transaction just rolled back or state changed: apply bounded retry with **the same key**.
2. Fingerprint mismatch: return key/payload conflict error; do not create a new order.
3. Fingerprint matches and state is `COMPLETED`: return the stored response.
4. A committed `PROCESSING` record in a multi-transaction design: do not blindly re-run right away; check lease/owner and recovery workflow.

In the single-transaction atomic model in this section, `PROCESSING` normally exists only inside an uncommitted transaction. If an application reads a committed `PROCESSING` record, that signals the implementation used a multi-transaction model or committed out of contract; handle it explicitly rather than treating it as completed.

### 8.5. What Business Outcome Should Be Stored?

Depending on the API, you can store:

- Order ID and creation status.
- HTTP response status code or outcome type.
- Response fields needed for stable replay.
- Completion timestamp.
- Fingerprint and scope.

Avoid storing full requests/responses containing personal data or secrets unnecessarily. Retain only what is needed for replay and reconciliation, per privacy and retention policies.

Also decide whether **business rejection results** are stored. For example, if key K receives a confirmed "out of stock" outcome, resending with the same key can replay that exact result; if the customer wants to try again after restocking, they create a new intent with a new key. Policy must match the API contract.

## 9. Timeout During COMMIT: Do Not Guess That the Transaction Rolled Back

### 9.1. Ambiguous Commit Outcome

Scenario:

```text
Client/API                    Database
   |                             |
   |------ BEGIN --------------->|
   |------ INSERT order -------->|
   |------ INSERT idempotency -->|
   |------ COMMIT -------------->|
   |                             | COMMIT succeeded
   |<----- connection lost ------X
   |
   | Client sees only timeout
```

The application receives no acknowledgment, yet the database may have committed. Generating a new key and sending another request could create a second order.

### 9.2. How to Recover

1. Keep the original intent's idempotency key and fingerprint unchanged.
2. Use a fresh connection or request to look up the record.
3. If a `COMPLETED` record exists with matching fingerprint, return the stored result.
4. If no record is found, do not immediately conclude the old transaction definitely rolled back; it may still be processing or unresolved.
5. Attempt registering **the same key** again. The unique constraint arbitrates between the old and new transactions; apply timeouts and wait handling.
6. If the outcome remains unresolved, return an in-progress/retryable timeout status rather than generating a new key.

### 9.3. Why Is a Unique Key More Important Than a Prior SELECT Check?

Unsafe pattern:

```sql
SELECT 1
FROM idempotency_records
WHERE customer_id = :customer_id
  AND idempotency_key = :key;

-- If no row found, application INSERTs.
```

Two sessions can both run SELECT, both see no row, and both INSERT. **A prior check does not replace a unique constraint**.

A primary key/UNIQUE constraint on scope and key is the final arbiter. Every record-creation path must handle conflicts under the same contract.

## 10. PROCESSING Across Multiple Transactions: Lease-Based Model

Some systems must record a request upon arrival to track long-running work. In those cases, you cannot keep a database transaction open for minutes or hours. The system can:

1. Use a short transaction to create a `PROCESSING` record and commit.
2. Have a worker acquire processing rights via a lease/owner token.
3. Have the worker execute steps, possibly calling external services.
4. Upon completion, have the worker record `COMPLETED`.
5. If the worker dies, the lease expires and another worker can recover it.

This model **differs** from writing and completing an idempotency record in a single transaction. It requires extra rules:

- `lease_owner` or unique token for the worker currently holding ownership.
- `lease_expires_at` and a renewal mechanism.
- Attempt count and error state.
- Workflow to reclaim expired leases.
- Safeguards ensuring two workers do not complete effects concurrently.
- Separate idempotency for any external side effects executed before a worker crashed.

Conceptual table example:

```sql
CREATE TABLE async_requests (
    request_id UUID PRIMARY KEY,
    request_fingerprint BYTEA NOT NULL,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    lease_owner UUID,
    lease_expires_at TIMESTAMPTZ,
    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_count >= 0),
    result_reference VARCHAR(200),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

This is an illustrative schema for **long jobs**, not a replacement for atomic checkout idempotency tables. Claiming a job must be a conditional atomic operation, such as updating the lease only if state is still pending or the lease has expired. An old worker must check its token when writing outcomes so it does not overwrite a newer worker's result.

**Do not treat lease expiration time as proof that the old worker actually stopped.** The old worker might merely be slow or temporarily disconnected and later resume. Fencing tokens/owner versions and destination-side idempotency prevent an old worker from causing duplicate side effects after losing ownership.

## 11. Which Operations Are Idempotent and Which Are Not?

| Operation | Safe to Repeat? | Conditions / Notes |
|---|---|---|
| Reading an order by ID | Usually yes | Result may vary over time; creates no write side effect. |
| Setting status to CANCELLED | Possible | Requires conditional state transition and no repeated side effects. |
| Adding 1 to inventory | No | Each call adds more. |
| Subtracting 1 from inventory | No | Can subtract multiple times. |
| Creating a new order | Not by default | Needs idempotency key and UNIQUE constraint. |
| Writing an event with a unique event_id | Possible | Receiver must deduplicate by event_id. |
| Sending an email | Not by default | Retries can send duplicate emails; requires provider key or send-state control. |
| Calling a payment gateway to charge | Not by default | Use provider-side idempotency key and transaction reconciliation. |
| Recording a webhook into inbox with unique event ID | Possible | Processing the same event ID produces no second effect. |
| Overwriting a setting to a fixed value | Usually yes | Though audit/version history and secondary notifications can repeat. |

### 11.1. Setting a Value Differs from Adding/Subtracting

Setting status:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT';
```

Adding stock:

```sql
UPDATE inventory
SET available = available + :quantity
WHERE product_id = :product_id;
```

The first has a state condition so an order transitions from pending to cancelled only once. The second has no business guard against repetition; every execution adds again. If restocking ties to order cancellation, only the transaction that succeeds in transitioning state may restock.

### 11.2. Preventing Double Restocking

A pattern within the same transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;

-- Only if RETURNING yields exactly one row:
-- restock inventory per the order's order_items.
-- If no row returned, do not restock.

COMMIT;
```

The application must branch based on the returned row count. If the restock statement fails, roll back the status change as well. A subsequent cancellation request can no longer transition from `PENDING_PAYMENT`, so it will not restock a second time.

This is an illustrative example; for multi-line orders, aggregate duplicate product lines properly and lock in a consistent order.

## 12. Retries and External Systems: Transactional Outbox

### 12.1. Why Not Call External Services Inside a Transaction Holding Locks?

A procedure or API might:

1. Decrement inventory.
2. Create an order.
3. Call a payment gateway.
4. Send a confirmation email.
5. Commit.

If the payment service already captured funds yet the database write fails, rollback cannot automatically refund the charge. If the database commits yet sending the email fails, the order exists without an email sent.

A standard ACID transaction protects only changes within **the DBMS's own transaction scope**. It does not make HTTP APIs, email servers, and message brokers part of an atomic rollback.

### 12.2. Writing Outbox Events in the Same Transaction

Create table:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(40) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

Inside the order-creation transaction:

```sql
BEGIN;

-- Update inventory and create order/order_items.

INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    event_type,
    payload
)
VALUES (
    :event_id,
    'ORDER',
    :order_id,
    'OrderCreated',
    :event_payload
);

COMMIT;
```

Order and outbox event commit or roll back together. A worker reads unpublished events and dispatches them to the broker/service after the transaction finishes.

### 12.3. Outbox Typically Delivers At Least Once

A worker can:

1. Successfully send the event to the broker.
2. Crash before updating `published_at`.
3. Restart and send the event again.

Hence, outbox **does not by itself guarantee once-only message delivery**. It guarantees the event is not detached from the business write transaction by design; receivers still must handle duplicates safely.

A worker claim pattern can use locks/leases or processing states so multiple workers do not claim the same batch simultaneously. Even so, crashing between sending and marking can cause duplicate delivery; consumers must deduplicate.

### 12.4. Consumer-Side Inbox / Deduplication

The receiver can record processed event IDs:

```sql
CREATE TABLE inbox_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside a transaction on the consumer:

1. Attempt to insert `(consumer_name, event_id)`.
2. If insert succeeds, apply business updates.
3. Commit both the inbox record and the business effect together.
4. On unique conflict, the event was already processed; skip duplicate side effects.

Crucial requirement: **the inbox insert and consumer business updates must share the same transaction** on the consumer's DBMS. If the inbox insert commits first and the consumer crashes before updating business state, the event could be marked processed even though its effect never occurred.

### 12.5. Payments Need Provider-Side Idempotency

When calling a payment gateway API, pass the provider-supported idempotency key if available, obeying their scope and retention rules. Store the provider transaction ID, status, and reconcile webhooks.

Never assume your application's internal key automatically stops a payment provider from charging twice. These are **two distinct idempotency boundaries**:

- Internal key protects order creation / DBMS writes.
- Payment gateway key protects charge requests at the provider.
- Event ID protects webhook/message handling at consumers.

## 13. Retry Policy: Backoff, Jitter, and Deadlines

### 13.1. Why Not Retry Continuously Right Away?

If a DBMS is overloaded, thousands of clients timing out and immediately resending cause traffic to surge, pushing the system deeper into overload. This is a **retry storm**.

Instead of retrying immediately, use exponential backoff:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where:

- `d_0` is the initial wait duration.
- `n` is the number of retries already attempted, starting from 0.
- `d_max` is the maximum wait cap.

### 13.2. Add Jitter to Avoid Synchronized Retries

You can use full jitter:

\[
wait_n \sim Uniform(0, d_n)
\]

Each client waits a random duration within the computed cap. This lowers the chance that many clients retry at the exact same instant.

Illustrative policy example:

| Retry Attempt | Backoff Ceiling | Actual Wait Duration |
|---:|---:|---|
| 1 | 100 ms | Random 0–100 ms |
| 2 | 200 ms | Random 0–200 ms |
| 3 | 400 ms | Random 0–400 ms |
| 4 | 800 ms | Random 0–800 ms |
| 5 | 1,000 ms (cap) | Random 0–1,000 ms |

Numbers are illustrative only; tune them to DBMS latency, request type, and application deadlines.

### 13.3. Bounded Attempts and Total Time

A retry policy should define:

- **Max attempts:** maximum tries, clearly specifying whether it counts the first attempt or retries only.
- **Deadline:** total time the client/server permits for the operation.
- **Retry budget:** cap on retry proportion so incidents are not amplified.
- **Backoff cap:** maximum wait for any single delay.
- **Jitter:** reduces synchronization.
- **Cancellation:** if the client cancels, clean up transactions/workers per clear rules.
- **Retry classification:** retry only errors classified as appropriate.

Do not let multiple layers retry blindly without knowing other layers also retry. For example, API retrying 3 times, repository retrying 3 times, and driver retrying 3 times can turn one request into dozens of executions.

### 13.4. Propagate Deadlines Across All Layers

If an API has a 3-second deadline, a retry should not sleep 2 seconds and then start a new transaction with insufficient time left to finish. Propagate deadline/cancellation contexts down to the DBMS access layer, bounding connection acquisition, lock waits, and SQL execution.

**Do not start a new attempt when remaining time is insufficient** to finish reasonably. Return a transient status so the client can retry with the same key later.

## 14. Classifying Errors by DBMS and Driver

Specific error codes differ; applications should classify based on **SQLSTATE or structured driver error codes**, rather than substring-matching error messages.

| DBMS | Example Errors Commonly Handled | Handling Direction |
|---|---|---|
| PostgreSQL | `40001` serialization_failure; `40P01` deadlock_detected. | Roll back and retry entire transaction if safe. |
| MySQL InnoDB | Error 1213 deadlock; 1205 lock wait timeout. | Determine how far the transaction rolled back per error/config, end transaction cleanly, then retry. |
| SQL Server | Error 1205 deadlock victim. | Victim transaction rolled back; retry entire unit of work per policy. |
| SQLite | `SQLITE_BUSY` or `SQLITE_LOCKED` under contention. | Apply busy timeout/backoff; inspect transaction and connection state. |
| Oracle Database | Certain deadlock or serialization errors like `ORA-00060`, `ORA-08177`. | Handle by error code, roll back appropriate scope, and retry transaction. |

This is an example list, not a blanket map turning every error into "retryable." For instance, a lock timeout in one DBMS may roll back only the statement or the whole transaction depending on config/engine; the application must know **the transaction state after the error**.

### 14.1. Three Categories to Classify Separately

1. **Retryable and known-aborted:** DBMS confirms the transaction failed/rolled back; a fresh transaction can start.
2. **Retryable before execution:** failure occurred before the DBMS executed the operation; safe to retry if inputs and deadline remain valid.
3. **Outcome unknown:** connection dropped around commit or after the server may have committed; look up the idempotency key and never generate a new key.

A generic connection error alone cannot distinguish categories unless the driver indicates whether the statement was already sent to the server.

## 15. Things You Must Never Retry Blindly

### 15.1. Do Not Retry Business Errors as Infrastructure Errors

If inventory is 0, retrying repeatedly will not conjure new stock. If a customer lacks permissions, retrying will not grant permissions. If a quote expired, a fresh quote and confirmation are required.

### 15.2. Do Not Retry a Request with a New Key After Timeout

Changing the key makes the server treat the request as a brand-new intent. If the earlier request already committed, a second order/charge can result. **Keep the exact same key for the same intent** across all retries.

### 15.3. Do Not Retry a Non-Idempotent Write Without Guardrails

Example:

```sql
UPDATE wallet
SET balance = balance - 100000
WHERE wallet_id = 10;
```

If the client does not know whether the command committed and resends it, the balance can be deducted twice. You need transaction idempotency, an operation ID, a UNIQUE ledger entry, or an equivalent deduplication guardrail.

### 15.4. Do Not Send Emails or Charge Payments Directly Inside Each Transaction Retry

If transaction logic sends an email before commit and hits a deadlock, the retry sends another email. Similarly, calling a payment charge API inside a transaction and retrying can double-charge.

Write the intent to send into an outbox inside the transaction; let a worker send after commit with a stable event ID and destination-side deduplication.

### 15.5. Do Not Treat Every UNIQUE Violation as a Valid Duplicate Request

A UNIQUE error can come from:

- Existing idempotency key.
- Duplicate customer code or SKU due to a data bug.
- Another unique constraint in the table violated.
- Two transactions racing to create the same entity.

Only after verifying the exact **constraint and scope** should you interpret it as "this is a retry of an already-processed request." Never catch every unique error and return an arbitrary prior result.

## 16. Idempotency in Other Flows

### 16.1. Order Cancellation and Restocking

Each cancellation needs a business identifier or conditional state transition. Only the transaction that successfully transitions from `PENDING_PAYMENT` to `CANCELLED` restocks inventory. If refunding is an external operation, use a dedicated refund key and record the provider result.

### 16.2. Payment Webhooks

Providers can deliver the same event multiple times. Store `provider_event_id` with UNIQUE, verify signature and payload, and update order status in the same transaction as the inbox record.

Same event ID with a different payload must be flagged as an anomaly for investigation rather than silently treated as identical.

### 16.3. Batch Data Imports

An import file may be resent due to a worker timeout. You can use:

- Stable batch ID.
- Unique key on source + record ID.
- Staging tables and batch statuses.
- Reconciled imported row counts.
- Per-record or per-chunk checkpointed results.

Do not merely mark "file processed" at the very end if the system can crash mid-way; know precisely what already committed and how to resume without duplication.

### 16.4. Money Transfers and Ledgers

A money transfer should carry a unique **transfer_id**. Debit/credit entries reference the transfer ID with suitable unique constraints. Retries with the same transfer ID return the recorded result; a new transfer ID represents a new transfer order.

Do not rely only on final balances to catch duplicates. Ledger events/entries are the business evidence to reconcile.

## 17. Designing Tests for Retries and Idempotency

### 17.1. Testing Same Key, Same Payload

Send the exact same request 5 times:

- Only one order is created.
- Inventory decreases only once.
- All completed responses point to the same order ID.
- The idempotency table has one record for that scope and key.
- No duplicate outbox event business effects occur.

### 17.2. Same Key, Different Payload

1. Send key K with quantity 1.
2. Resend key K with quantity 2.
3. Expect the server to reject key reuse.
4. Orders and inventory remain unchanged.

This is a vital test to catch clients mis-reusing keys or fingerprints failing to cover business attributes.

### 17.3. Simulating Lost Response After Commit

The test harness should reproduce:

1. Database commits the order and idempotency record.
2. API intentionally drops the response or severs the connection.
3. Client resends the same key.
4. API looks up the record and returns the old result.
5. Verify order counts, line items, and inventory.

This directly tests **ambiguous commits**; testing only timeouts before a transaction starts is not enough.

### 17.4. Simulating Deadlocks / Serialization Failures

- Use two sessions locking rows in opposite orders to trigger a deadlock.
- Or construct a schedule causing Serializable to detect a conflict.
- Verify one transaction is aborted.
- Retry the entire transaction with the same idempotency key.
- Confirm only one business effect commits.

### 17.5. Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Same key, same payload, sequential | Replays same result, creates no extra effects. |
| T02 | Same key, same payload, concurrent | Only one transaction wins; other requests read the result. |
| T03 | Same key, different payload | Rejects conflict, does not execute a second time. |
| T04 | Transaction deadlocks then retries | Only one order and one stock deduction. |
| T05 | Serialization failure at commit | Retries entire transaction with fresh snapshot. |
| T06 | Commit succeeds, response lost | Duplicate request retrieves stored result. |
| T07 | Transaction rolls back before commit | No order, no stock deduction, no completed record. |
| T08 | Order cancellation sent twice | Restocks only once. |
| T09 | Webhook with same event ID sent multiple times | Consumer applies effect only once. |
| T10 | Worker crashes after sending outbox | Event may be resent, yet consumer deduplicates. |
| T11 | Worker lease expires while old worker still running | Fencing/owner token stops old worker from writing stale results. |
| T12 | Deadline expires during retry | Stops retrying, returns appropriate status, keeps key for follow-up. |
| T13 | Unrelated UNIQUE violation | Not mistaken for idempotent replay. |
| T14 | Key expires/deleted too early | Test proves risk of duplicate effect and validates retention policy. |

## 18. Operating and Observing Retries

### 18.1. Metrics to Monitor

- Retried requests relative to total requests.
- Retry counts by endpoint, error type, and DBMS.
- Retry success rate and retry-budget exhaustion rate.
- Deadlock, serialization failure, and lock timeout counts.
- Requests with ambiguous commit outcomes.
- Idempotency replay counts and key/payload mismatches.
- `PROCESSING` records exceeding expected duration (if using multi-transaction jobs).
- Outbox backlog, oldest event age, and publish attempts.
- Inbox duplicate counts and consumer errors.
- Percentage of requests exceeding deadlines and connection pool wait times.

### 18.2. Logs Sufficient to Correlate Retry Attempts

Each attempt should record:

- Request/correlation ID.
- Idempotency key in a log-safe format (hashed or masked if needed).
- Transaction attempt number.
- Error type and DBMS/driver error code.
- Start time, backoff wait time, SQL/commit duration.
- Affected row count and commit status if known.
- Order ID or operation ID once determined.

Never log passwords, access tokens, full personal payloads, or sensitive payment data. Logs must suffice for investigation without becoming a leak vector.

### 18.3. Tracking Keys and Retention Policies

If idempotency records are deleted too early, a stale resent request afterward can create a fresh effect. Retention must cover:

- How long clients can retry.
- How long message brokers can redeliver.
- Provider webhook retry windows.
- Reconciliation and dispute-resolution workflows.
- Data retention and privacy policies.

You can store full records for the active window and transition to minimal tombstones if business rules require longer duplicate prevention. Purging must be tested and documented.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating timeout as transaction rollback | Creates duplicate orders or double charges. | Look up by idempotency key; never guess commit state. |
| Retrying only the last SQL statement | Uses decisions from a stale snapshot, skips earlier steps. | Retry the whole transaction after rollback. |
| Generating a new key per resend | Server treats each resend as a new intent. | Keep a stable key for the same intent. |
| Not storing a fingerprint | Same key can be misused with a different payload. | Hash canonicalized payload and reject mismatches. |
| SELECTing to check key then INSERTing | Two sessions can both see no record. | UNIQUE/PK and atomic conflict handling. |
| Saving idempotency record in a separate prior transaction | Record can stick in PROCESSING or mismatch effect state. | Same transaction for short ops; explicit lease/recovery for long jobs. |
| Committing PROCESSING with no lease | Unknown owner and unclear recovery timing. | Owner token, lease, fencing, and recovery workflow. |
| Catching every UNIQUE error and returning old response | Mistakes unrelated data errors for duplicate requests. | Check exact constraint/scope and fingerprint. |
| Retrying all errors | Endless loops on business or programming bugs. | Classify retryable, permanent, and ambiguous outcomes. |
| Immediate unbounded retries | Retry storm overloads the DBMS further. | Backoff, jitter, max attempts, deadline, and retry budget. |
| Sending email/charging inside a transaction then retrying | External side effects repeat despite DBMS rollback. | Outbox, provider idempotency, and reconciliation. |
| Marking inbox before consumer business updates in another transaction | Event can be permanently skipped after crash. | Inbox and consumer effects share the same transaction. |
| Deleting keys before retry window ends | Old requests trigger fresh effects. | Proper retention policy and tombstones when needed. |
| Retrying after unknown commit with a new key | Creates a second transaction. | Keep same key and look up state. |
| Assuming outbox guarantees once-only delivery | Consumer can receive duplicate events. | At-least-once + inbox/deduplication. |

## 20. Safe Retry Design Process

When a business operation needs retry capability, follow these steps:

1. **Identify the intent:** assign a stable key to a checkout/transfer/cancellation intent.
2. **Define the payload:** specify which fields form the fingerprint; canonicalize before hashing.
3. **Choose scope and retention:** unique key per customer/tenant/operation, retained long enough.
4. **Define transaction boundaries:** which business data and idempotency results commit together?
5. **Define outcome states:** success, final business rejection, processing, transient failure, ambiguous outcome.
6. **Classify errors:** which retry, which stop, which require lookup first.
7. **Design anti-duplication guards:** UNIQUE, conditional updates, request fingerprint, inbox/outbox, or provider keys.
8. **Design retry policy:** max attempts, exponential backoff, jitter, deadline, and retry budget.
9. **Isolate side effects:** write outbox in transaction; execute API/email after commit with dedicated keys.
10. **Test crashes and contention:** concurrent same key, commit lost response, rollback, deadlock, worker crash.
11. **Monitor operations:** retry counts, lock waits, duplicates, backlogs, key mismatches, and reconciliation results.
12. **Set retention rules:** purge/anonymize idempotency records on a defined schedule without breaking retry windows.

### Quick Decision Matrix

| Question | If Yes | Action |
|---|---|---|
| Did DBMS confirm transaction rollback? | Yes | Can retry entire transaction if error is retryable. |
| Does client not know whether COMMIT succeeded? | Yes | Look up or resend with the same idempotency key. |
| Does the operation add/subtract or insert a new record? | Yes | Needs operation key/constraint to block duplicate effects. |
| Are external services called? | Yes | Use outbox/saga and idempotency at the receiving service. |
| Same key yet payload changed? | Yes | Reject key reuse. |
| Is a `PROCESSING` state committed separately? | Yes | Needs lease, owner token, fencing, and recovery. |
| Can retry exceed the deadline? | Yes | Stop retrying and return status resumable with the same key. |

## 21. Case Study Exercises

**Scenario 1 — Lost response after placing an order.** The database created and committed the order, yet the client timed out. Should the client resend with a new key or the old key?

**Hint:** keep the old key because it is still the same intent. The server looks up the result or attempts to register the same key to return the committed result without creating a second order.

**Scenario 2 — Deadlock at the final step.** A transaction decremented stock and created an order, then hit a deadlock before commit. Should you re-run only the line-item INSERT?

**Hint:** no. The transaction rolled back; re-running only the last statement misses earlier steps or uses stale data. Retry the entire transaction, re-read conditions, and keep the same idempotency key.

**Scenario 3 — Same key, different quantity.** First request sends key K with quantity 1; next sends key K with quantity 3. Should the server create a new order or return the old result?

**Hint:** compare fingerprints. If the payload differs, reject reusing the key; the user must create a new intent with a new key.

**Scenario 4 — Double restocking.** Two workers both receive an order-cancelled event and each runs `available = available + quantity`. Where should protection sit?

**Hint:** inbox/deduplication by event ID inside a transaction, or conditional order state transition where only the winning worker restocks. Both changes must share the same transaction.

**Scenario 5 — Out of stock.** A request gets an out-of-stock result. Should it retry every second until stock arrives?

**Hint:** not by default. This is a business outcome, not a transient DBMS failure. Return the result and let the user form a new intent when stock changes.

**Scenario 6 — DBMS disconnects during COMMIT.** The driver reports a network error without stating whether the server committed. Can you treat the request as failed and create a new key?

**Hint:** no. The outcome is unknown; use the old key to look up/re-register, relying on UNIQUE and stored outcomes to arbitrate.

**Scenario 7 — Worker sends event then crashes.** A worker publishes OrderCreated to the broker successfully, yet dies before marking outbox published. On restart, the event is sent again. What should be done?

**Hint:** accept at-least-once delivery and deduplicate on the consumer by event ID; consumer inbox insert and business update must share the same transaction.

**Scenario 8 — Abandoned PROCESSING.** A request table has a committed `PROCESSING` row. The owning worker is no longer active. Can you delete the row and let a new request run?

**Hint:** not yet. You need leases, owner tokens, state checks, attempt history, and verification of external side effects that may already have occurred. Recovery must protect against the old worker returning.

**Scenario 9 — Retry storm.** An incident causes 5,000 requests to retry immediately together. Database load spikes further. What should change?

**Hint:** exponential backoff with jitter, max attempts, deadlines, retry budgets, circuit breakers/load shedding as needed, and avoiding nested multi-layer retries.

**Scenario 10 — Unrelated UNIQUE error.** The request key does not exist yet, but product INSERT hits a duplicate SKU. The application catches any unique violation and returns an old order response. What is the bug?

**Hint:** misclassified constraint. Only a conflict on the exact idempotency scope/key counts as a replay; an SKU error must be handled as a data/business error.

**Scenario 11 — Order cancellation and email.** A cancellation procedure updates status, restocks inventory, and sends an email. Later the transaction rolls back. Does the sent email vanish automatically?

**Hint:** no. Sending email is an external side effect outside the transaction. Record an outbox event inside the cancellation transaction; have a worker send after commit and deduplicate by event ID.

**Scenario 12 — Key deleted too soon.** Retention keeps keys for only 10 minutes, yet a webhook provider can retry after 48 hours. What is the risk?

**Hint:** an old webhook can be treated as a brand-new intent and create duplicate effects. Retention must cover retry/redelivery windows and reconciliation needs, or keep tombstones longer.

**Scenario 13 — Retrying a money transfer.** A client sends a 500,000 VND transfer, hits a timeout, and resends. Is checking whether the current balance is sufficient enough to prevent debiting twice?

**Hint:** no. You need a unique transfer ID/idempotency key, recording debits/credits and outcome in the same transaction, and replaying the outcome for the same transfer ID.

**Scenario 14 — Are rejection outcomes stored?** Key K receives an out-of-stock result. An hour later stock is replenished and the client resends the same key K. Should the server automatically create the order?

**Hint:** depends on the contract. If out-of-stock is the final outcome of intent K, replay the old outcome; the customer creates a new intent with a new key. If the system defines the request as pending/waiting, it needs dedicated pending/lease states and recovery rules.

**Scenario 15 — "Exactly once."** A team says their message broker provides exactly-once, so the database consumer needs no idempotency. Can you trust that claim?

**Hint:** not by default. The broker's exactly-once scope may cover only broker-internal operations or a narrow integration; DBMS transactions and other external side effects still need deduplication, outbox/inbox, and reconciliation.

## Summary

**Retries recover from transient failures; idempotency protects business effects when the same intent is sent or processed multiple times.** Both mechanisms must work together in systems involving networks, workers, and concurrent transactions.

Retry **the entire transaction** after deadlocks or serialization failures when the DBMS confirms the transaction failed. When connections drop around COMMIT, treat the outcome as **ambiguous** until resolved via idempotency key lookup. Unique keys, fingerprints, storing outcomes in the same transaction, and retention policies separate retries from new intents.

For emails, payments, webhooks, and message brokers, DBMS transactions cannot automatically roll back external effects. Use outbox/inbox patterns, boundary-specific keys, backoff with jitter, deadlines, and reconciliation to handle duplicate deliveries. Good design does not promise networks will never fail; it ensures **failures, retries, and duplicate sends never cause the system to execute a business action multiple times unintentionally**.
