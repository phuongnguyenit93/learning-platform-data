# Database Transactions and Limits With External System Operations

> **Chapter:** Transactions  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrent access, indexes, and principles for selecting, connecting to, and operating data systems.

## 1. One Business Operation Often Crosses Multiple Systems

When a customer places an order, the system may need to perform several tasks:

1. Create the order in the database.
2. Record line items and amounts.
3. Reserve inventory.
4. Send a payment request to an external provider.
5. Send a confirmation email.
6. Emit an event for shipping services or reporting systems to process.

From the user's viewpoint, this is **one order placement action**. Technically, however, it may traverse a DBMS, a payment service, a message broker, an email service, and other components. Those components do not automatically participate in the same database transaction.

Suppose an application opens a transaction, creates an order, calls a payment gateway, and then the DBMS errors on commit. The database transaction can roll back, yet the payment gateway may already have charged the customer. Conversely, if the database commits successfully and the application stops before sending the email, the order exists while the email remains unsent.

**A database transaction protects a group of changes within the resources managed by that DBMS. It does not automatically make an HTTP call, a payment gateway operation, an email, or a message broker publish an atomic part of that transaction.**

This lesson focuses on two questions:

- How do you ensure related data changes succeed or fail together?
- When a workflow also includes operations on external systems, how do you handle errors, retries, duplicate events, and unknown outcomes?

### Learning Objectives

After this lesson, you can:

1. Explain transactions and the four ACID properties.
2. Use `BEGIN`, `COMMIT`, `ROLLBACK`, and `SAVEPOINT` for their intended purposes.
3. Distinguish a transaction, an SQL statement, and a multi-service business process.
4. Recognize concurrency issues such as lost updates, non-repeatable reads, phantoms, and write skew.
5. Choose suitable locking mechanisms, isolation levels, and version controls.
6. Handle deadlocks, timeouts, connection errors, and ambiguous commit outcomes.
7. Explain why a local transaction cannot roll back an already-succeeded HTTP/email/payment action.
8. Apply transactional outbox, inbox, idempotency, and sagas at an introductory level.
9. Design retries and reconciliation to avoid duplicate effects or dropped events.
10. Distinguish guarantees inside a database from commitments across an entire distributed workflow.

## 2. What Is a Transaction?

A **transaction** is a unit of work containing one or more data operations managed by a DBMS within a defined boundary. The application begins the transaction, executes statements, and then requests commit or rollback.

For example, transferring 500,000 VND from account A to account B needs two changes:

- Debit 500,000 VND from A.
- Credit 500,000 VND to B.

If A is debited without crediting B, the total balance becomes wrong. Both operations must run inside **the same transaction** so the DBMS never leaves a partial state behind when the transaction fails.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 10;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 20;

COMMIT;
```

This is merely a structural illustration. In real systems, you must verify balances, affected row counts, account existence, valid amounts, transaction permissions, and concurrency protection. Placing two `UPDATE` commands side by side without conditional checks is insufficient for safe money transfers.

### 2.1. Transaction Boundaries

Transaction boundaries determine which operations must succeed or fail together.

For example, when creating an order:

- Save the order.
- Save order line items.
- Deduct inventory in the same database.

If policy requires these three changes to be atomic and they reside in the same DBMS, they can share one transaction.

However, if sending a confirmation email through an external provider, sending the email does not belong to the DBMS transaction merely because it was called between `BEGIN` and `COMMIT` in application code.

**Technical boundaries must match the boundaries the system can genuinely guarantee.** Never label a code block "order transaction" and assume every external service can roll back.

## 3. Four ACID Properties

ACID is the property set commonly used to describe database transaction characteristics.

| Property | Meaning | Example |
|---|---|---|
| **Atomicity** | Changes belonging to the transaction commit together or roll back together | Never leave a source account debited without crediting the receiver |
| **Consistency** | A valid transaction takes the database from a constraint-satisfying state to another constraint-satisfying state | Non-negative balance when enforced by constraints |
| **Isolation** | Concurrent transactions do not observe or affect one another beyond the guaranteed isolation level | Two transactions do not spend the same funds while both believe enough remains |
| **Durability** | After commit is confirmed under DBMS guarantees, changes are durably stored per system configuration | Committed orders survive crashes and restarts per storage guarantees |

### 3.1. Atomicity Does Not Make All External Business Steps Atomic

Suppose a transaction writes an order and calls:

```text
BEGIN
  INSERT order
  HTTP POST payment-provider
  INSERT payment-result
COMMIT
```

The DBMS can roll back both `INSERT` operations, yet there is no SQL command that makes the payment gateway automatically refund money. If the provider processed the request, that effect lies outside the database transaction's rollback capability.

This is a critical distinction between:

- **Atomicity inside a single DBMS transaction**.
- **Consistency of a business process spanning multiple systems**.

Coordinating multiple systems requires distributed workflow designs such as outbox, idempotency, sagas, or an explicitly supported transaction coordination protocol.

### 3.2. Consistency Relies on Modeled Rules

The DBMS does not automatically know every business policy. It can enforce rules expressed via:

- `PRIMARY KEY`, `UNIQUE`.
- `FOREIGN KEY`.
- `NOT NULL`, `CHECK`.
- Triggers, procedures, or transaction logic.
- Access privileges and security policies.

If the policy "a student can enroll in at most one active class per term" is not modeled or enforced, you cannot simply invoke ACID transactions and assume that rule is guaranteed.

### 3.3. Durability Depends on Configuration and Operational Infrastructure

A confirmed commit is an important DBMS commitment, yet the exact scope of protection depends on log writing, replication, storage, and synchronous confirmation settings. For instance, a system with asynchronous replication may carry different risks if the primary is completely lost before replicas receive sufficient WAL.

When designing recovery requirements, understand:
- Which mode the DBMS used to confirm commit.
- How WAL/redo logs are written and synced to storage.
- Whether replication is synchronous or asynchronous.
- How backups, point-in-time recovery, and restore tests are operated.

## 4. Basic Transaction Commands in SQL

The syntax below uses PostgreSQL and is similar across many relational DBMSs.

### 4.1. BEGIN, COMMIT, and ROLLBACK

```sql
BEGIN;

INSERT INTO audit_notes(note_text)
VALUES ('Create test order');

UPDATE sales_orders
SET status = 'PAID'
WHERE order_id = 101;

COMMIT;
```

- `BEGIN` starts an explicit transaction.
- Subsequent operations belong to the active transaction on that connection.
- `COMMIT` confirms the changes.
- `ROLLBACK` discards uncommitted changes in the transaction.

If an error is detected before commit:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 10;

ROLLBACK;
```

The balance change in this transaction is cancelled per DBMS transaction semantics.

**Attention:** PostgreSQL sequences are a special case: values issued via `nextval` are not returned on rollback. Therefore, rolling back table data does not mean every state of every DB object reverts to pre-transaction values.

### 4.2. Automatic Transactions (Autocommit)

Many drivers and SQL tools default to executing each independent statement inside an automatic transaction if the application has not opened an explicit transaction.

For example, a single statement:

```sql
UPDATE products
SET stock_quantity = stock_quantity - 1
WHERE product_id = 501;
```

may auto-commit on completion depending on driver/session mode. If the application needs multiple statements to be atomic together, it must configure transactions explicitly.

Never assume a series of statements across multiple API calls automatically shares one transaction. Transactions are bound to a connection/session and must be managed properly across connection pools.

### 4.3. SAVEPOINT and ROLLBACK TO SAVEPOINT

Savepoints mark a position inside a transaction so partial changes can be undone without cancelling the entire transaction.

```sql
BEGIN;

INSERT INTO orders(customer_id)
VALUES (42);

SAVEPOINT before_optional_note;

INSERT INTO order_notes(order_id, note_text)
VALUES (currval('orders_order_id_seq'), 'Optional note');

-- If the note step fails and only that part should be skipped:
ROLLBACK TO SAVEPOINT before_optional_note;

-- Continue other valid operations.
COMMIT;
```

In this example, order creation can still commit even though the note was rolled back to the savepoint, if business policy permits.

A savepoint is not an independent transaction. It remains inside the parent transaction; if the parent transaction rolls back, all remaining changes in that transaction are also discarded.

### 4.4. RELEASE SAVEPOINT

```sql
RELEASE SAVEPOINT before_optional_note;
```

`RELEASE SAVEPOINT` discards the savepoint marker without committing the transaction. Some DBMSs differ in syntax or detailed behavior; check target product documentation.

### 4.5. Handling Transactions in an Error State

In PostgreSQL, after a statement inside a transaction hits an error, the transaction normally enters an aborted state. Subsequent statements report errors until rolling back the entire transaction or rolling back to a still-valid savepoint.

This is why some applications use savepoints when handling an optional operation that might fail and then continuing the rest. However, savepoints should never hide critical data errors or keep a workflow going after a primary invariant was violated.

## 5. Conditional Money Transfer Example

Let's create a simple accounts table:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO accounts(account_id, balance)
VALUES
    (10, 1000000.00),
    (20, 250000.00);
```

Requirement: transfer 200,000 from account 10 to account 20.

### 5.1. Do Not Validate Balance Only in the UI

An unsafe pattern:

1. App reads A's balance as 1,000,000.
2. App checks 1,000,000 > 200,000.
3. Another concurrent transaction spends 900,000.
4. First transaction still deducts 200,000 based on the stale read.

This is the **check-then-act** problem: the condition was checked earlier, yet data can change before the write occurs.

### 5.2. Using Conditional UPDATE

Use a write statement carrying the balance condition:

```sql
UPDATE accounts
SET balance = balance - 200000.00
WHERE account_id = 10
  AND balance >= 200000.00
RETURNING account_id, balance;
```

If no row returns, the debit cannot be considered successful. The condition is evaluated inside the `UPDATE` operation against row state managed by the DBMS.

Yet a transfer also needs to credit the receiver account. Both changes must share the same transaction.

### 5.3. Transfer Transaction With Row-Count Checks

Illustrative application flow:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200000.00
WHERE account_id = 10
  AND balance >= 200000.00
RETURNING account_id;

-- Application must confirm the first UPDATE returned exactly 1 row.
-- If not: ROLLBACK and return insufficient balance / account not found error.

UPDATE accounts
SET balance = balance + 200000.00
WHERE account_id = 20
RETURNING account_id;

-- Application must confirm the second UPDATE returned exactly 1 row.
-- If not: ROLLBACK the entire transaction.

COMMIT;
```

This is a logic pattern where the application must check each step's result before committing. In real implementations, wrap it in a stored procedure or transaction service to avoid forgetting checks.

If the receiver account does not exist, the second `UPDATE` returns 0 rows. The application must roll back, restoring the deduction on the sender account.

### 5.4. Row Locking and Lock Ordering

If two transfers run concurrently in opposite directions A→B and B→A, each can lock one row and wait on the other, creating deadlock risk.

One way to reduce risk:
- Identify both account IDs upfront.
- Lock rows in a consistent order (e.g., ascending `account_id`).
- Verify both rows exist.
- Perform debit/credit inside the same transaction.
- If the DBMS reports a deadlock, roll back and retry the entire transaction per policy.

Consistent lock ordering does not eliminate every deadlock in a system, yet it reduces a common source of deadlocks.

### 5.5. Recording a Transaction Ledger

In financial systems, updating balances alone is usually insufficient. A ledger recording entries is required for auditing, reconciliation, and reconstructing balances.

A ledger model typically records:
- Transfer transaction ID.
- Source and destination accounts.
- Amount and currency.
- Timestamp and status.
- Double-entry debit/credit postings or an equivalent structure.
- Idempotency key to avoid recording the same request twice.

Balances can be derived or materialized from the ledger, requiring clear rules for balancing, adjustments, and reconciliation.

## 6. Concurrency and Phenomena to Understand

Multiple transactions can execute simultaneously. The DBMS manages how they read and write to uphold promised isolation levels.

### 6.1. Dirty Read

A transaction reads data written by another transaction that **has not committed**. If the writing transaction later rolls back, the reading transaction observed data that never became committed state.

This is a dirty read. PostgreSQL disallows dirty reads across supported SQL isolation levels; PostgreSQL's `READ UNCOMMITTED` runs identically to `READ COMMITTED`.

### 6.2. Non-Repeatable Read

A transaction reads the same row twice and gets different values because another transaction committed an update between the reads.

Example:
- T1 reads balance as 500.
- T2 updates balance to 400 and commits.
- T1 reads again under a new snapshot per isolation rules and sees 400.

Higher isolation levels can protect snapshot consistency across reads, depending on the DBMS.

### 6.3. Phantom Read

A transaction runs the same query condition twice, yet the number of matching rows changes because another transaction added or deleted matching rows.

Example:
- T1 counts 3 `PAID` orders for a customer.
- T2 inserts a `PAID` order and commits.
- T1 re-runs the same query and sees 4 under an isolation level taking a fresh snapshot per statement.

This is a change in the set of matching rows, not merely a value change in a single already-read row.

### 6.4. Lost Update

Two transactions read a value and write back calculations derived from the stale read, causing one update to be overwritten.

Example with like count currently at 10:
- T1 reads 10, computes 11.
- T2 reads 10, computes 11.
- T1 writes 11.
- T2 writes 11.
- Result is 11 instead of 12.

Better approach using atomic increment:

```sql
UPDATE posts
SET like_count = like_count + 1
WHERE post_id = 42;
```

The DBMS performs the increment on the updated row rather than the application sending a value calculated from an old read. However, if an event is retried twice, the counter can still increment twice; idempotency is needed if each event must count only once.

### 6.5. Write Skew

Write skew occurs when two transactions read an overall condition and then update **different rows**, violating a cross-row invariant even though neither overwrote the same row.

On-call shift policy example:
- At least one doctor must always be on call.
- Both doctors A and B are on call.
- T1 reads that B is still on call and takes A off call.
- T2 reads that A is still on call and takes B off call.
- Both transactions update different rows and commit under an isolation level that does not prevent write skew.
- Result: nobody on call.

This is why locking only the row being modified can be insufficient for rules spanning multiple rows. Serializable isolation, suitable range locking, a shared coordinator row, or constraint redesign may be needed.

### 6.6. Anomaly Summary Table

| Anomaly | What Changes? | Risk |
|---|---|---|
| Dirty read | Reading uncommitted changes | Acting on data that may roll back |
| Non-repeatable read | Row value between two reads | One transaction sees two versions |
| Phantom read | Set of rows matching predicate | Aggregate or filtered results change |
| Lost update | Overwriting another transaction's update | Losing an update |
| Write skew | Different rows violate shared invariant | Individual updates look valid while overall outcome is wrong |

## 7. Transaction Isolation Levels

SQL defines isolation levels to specify bounds on observable anomalies. DBMSs implement them via locks, MVCC, or a combination.

| SQL Isolation Level | Dirty Read | Non-Repeatable Read | Phantom per Standard | Notes |
|---|---|---|---|---|
| READ UNCOMMITTED | Possible | Possible | Possible | Lowest level per standard |
| READ COMMITTED | Not possible | Possible | Possible | Statements generally see fresh snapshots |
| REPEATABLE READ | Not possible | Not possible per standard | Standard permits phantoms | Exact implementations vary |
| SERIALIZABLE | Not possible | Not possible | Not possible under serial model | May need transaction abort/retry |

### 7.1. PostgreSQL READ COMMITTED

This is PostgreSQL's common default. Each statement in a transaction sees a snapshot of changes committed before that statement starts.

Thus, two `SELECT` statements in the same transaction can see different data if another transaction commits in between, depending on operations and held locks.

### 7.2. PostgreSQL REPEATABLE READ

PostgreSQL uses snapshot isolation for this level: statements in the transaction generally observe the same snapshot of data committed when the transaction began (plus the transaction's own changes). This prevents many typical forms of non-repeatable reads and phantoms.

However, **snapshot isolation is not always equivalent to Serializable**. Certain write skew schedules can still occur at this level unless the invariant is protected otherwise.

### 7.3. PostgreSQL SERIALIZABLE

PostgreSQL implements Serializable Snapshot Isolation. The DBMS tracks dependencies that could produce non-serializable schedules and may abort a transaction with a serialization error.

Applications must:
1. Detect serialization errors.
2. Roll back the failed transaction.
3. Retry **the entire transaction unit** from the start with fresh data.
4. Bound retry counts and use suitable backoff.
5. Ensure external side effects are not unintentionally repeated when retrying.

Serializable does not mean "never errors"; it may reject a concurrent schedule to keep results equivalent to a valid serial order.

### 7.4. Setting Isolation Level in PostgreSQL

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Statements belonging to the transaction.

COMMIT;
```

Or:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

-- Statements belonging to the transaction.

COMMIT;
```

The setting must be placed at the proper time per DBMS rules, typically before the first data query in the transaction.

**Do not elevate every transaction to SERIALIZABLE out of habit.** Higher isolation can increase conflicts and retries; choose based on invariants to protect, load, and error-handling capability.

## 8. Row Locks, Table Locks, and Version Control

### 8.1. SELECT ... FOR UPDATE

PostgreSQL supports row locking so another transaction cannot modify or delete locked rows in conflicting ways until the transaction ends.

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id = 10
FOR UPDATE;

-- Check balance and apply updates inside the same transaction.

COMMIT;
```

`FOR UPDATE` is useful when the application must read rows and decide updates based on the locked state. Locks exist only until commit or rollback.

### 8.2. Row Locks Do Not Lock Every Future Matching Row

```sql
SELECT *
FROM sales_orders
WHERE status = 'PENDING'
FOR UPDATE;
```

This locks the selected rows under PostgreSQL semantics. It does not mean every future row inserted with status `PENDING` is preemptively locked. If an invariant spans sets of rows or ranges, consider isolation, Serializable predicate locks, advisory locks, or another data model.

### 8.3. SELECT ... FOR UPDATE and Deadlocks

Two transactions can lock rows in opposite orders:

- T1 locks A then waits for B.
- T2 locks B then waits for A.

The DBMS detects the wait cycle and picks a victim transaction to roll back. Applications must handle deadlock errors and retry the entire transaction when safe to repeat.

Reduce risk by:
- Locking in a stable order.
- Keeping transactions short.
- Avoiding waiting for users or HTTP calls while holding locks.
- Accessing tables by a consistent convention.
- Creating suitable indexes to limit row-search duration.

### 8.4. Optimistic Concurrency With a Version Column

Another option is a version column:

```sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
```

The application reads `version = 7`. When saving, it sends the version it read:

```sql
UPDATE documents
SET body = 'New content',
    version = version + 1
WHERE document_id = 100
  AND version = 7
RETURNING version;
```

- If one row returns, the update based on the current version succeeded.
- If 0 rows return, the document may have been updated by someone else or no longer exists; the application must reload and resolve the conflict.

This is commonly called optimistic locking or data-level compare-and-swap. It fits when conflicts are relatively infrequent and you want to avoid holding locks across user editing time.

## 9. Deadlocks, Timeouts, and Retries

### 9.1. What Is a Deadlock?

A deadlock occurs when transactions wait for resources held by one another, forming a cycle that cannot advance on its own.

Example:

```text
T1 holds lock A, waits for lock B.
T2 holds lock B, waits for lock A.

T1 ---- waits for B ----> T2
T2 ---- waits for A ----> T1
```

DBMSs usually detect deadlocks and abort one transaction to break the cycle. The application receives an error and must handle it.

### 9.2. Lock Timeout vs. Deadlock

- **Deadlock:** a wait cycle exists; the DBMS actively aborts one transaction.
- **Lock timeout:** an operation waited for a lock beyond the configured duration; there may be no deadlock cycle.
- **Statement timeout:** a statement ran longer than allowed.
- **Connection timeout:** unable to connect to DBMS or acquire a connection.

These errors have different root causes and recovery paths. Never catch every error and retry infinitely.

### 9.3. Retries Must Encompass the Whole Transaction

If a serialization/deadlock error fails the transaction, do not re-run just the final statement. Earlier decisions could be based on a stale snapshot or state.

Typical procedure:

1. Roll back the current transaction.
2. Wait briefly using bounded backoff if needed.
3. Start a new transaction.
4. Re-read data.
5. Re-execute all DB operations.
6. Commit and return result.

Auto-retry only after classifying retryable errors and ensuring all external side effects are guarded by idempotency or separate design.

### 9.4. Never Retry Blindly When Unknown Whether COMMIT Succeeded

A difficult case:

1. App sends `COMMIT`.
2. DBMS commits successfully.
3. Network drops before app receives response.
4. App only knows "no response received," unaware whether the transaction committed.

This is an **ambiguous outcome**. If the app creates a brand-new order right away, it could create two orders.

Common solution:
- Give each business request a stable **idempotency key**.
- Store the key alongside the business outcome in the DB with a `UNIQUE` constraint.
- On retry, look up the processed result by key.
- If status is unknown, query status by business key before repeating the operation.

Losing a response does not mean the operation definitely failed.

## 10. DB Transactions and External Operations: Two Different Boundaries

Consider this code:

```text
BEGIN DATABASE TRANSACTION
  INSERT order
  CALL payment-provider
  SEND confirmation-email
  COMMIT DATABASE TRANSACTION
```

Though wrapped in `BEGIN`/`COMMIT`, only the DB operations participate in that transaction. The payment provider and email service do not receive a rollback command when the database rolls back.

### 10.1. Case A: External Call Succeeds, DB Rolls Back

```text
1. DB: create PENDING order in transaction.
2. HTTP: provider successfully charged funds.
3. DB: another statement errors.
4. DB: ROLLBACK.
5. Outcome: database has no committed order,
            yet the external payment may have occurred.
```

This is a **side effect that escaped the transaction boundary**.

### 10.2. Case B: DB Commits Successfully, External Call Fails

```text
1. DB: create order and COMMIT.
2. App calls email service.
3. Email service times out or errors.
4. Outcome: order exists, yet email was not sent.
```

If the app did not durably record the need to send an email, the send event can be lost if the process stops.

### 10.3. Case C: Provider Succeeds Yet Response Is Lost

```text
1. App sends payment request.
2. Provider processes and charges.
3. Response is lost on the network.
4. App times out, unsure whether payment succeeded or failed.
```

If retrying with a fresh payment request lacking an idempotency key, the customer can be charged twice. If prematurely marked `FAILED`, the database diverges from the provider's actual state.

### 10.4. Why Not Hold a DB Transaction Open During HTTP Calls?

External calls can take seconds or longer. While waiting:
- DB locks remain held long.
- Connections stay occupied.
- Long transactions increase MVCC/cleanup pressure.
- Deadlock and timeout risks rise.
- The DB could roll back after the external service already performed side effects.

A common design principle is **never keep a DB transaction open while waiting on external networks**, unless there is a clear reason and well-designed coordination model. Break the workflow into short local transactions, durable states, and retryable processing steps.

## 11. Transactional Outbox: Writing Data and Events in the Same Transaction

A common requirement is that an application must both:
1. Write a change to the database.
2. Publish an event to a message broker.

If writing DB first then publishing to broker, the process can stop after commit and before publishing. If publishing first then rolling back DB, consumers receive events for changes that never existed.

**Transactional outbox** records events to publish in an outbox table **inside the same transaction as the business change**. A separate worker reads the outbox and dispatches messages after commit.

### 11.1. Creating Orders and Outbox Tables

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(50) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (occurred_at)
    WHERE published_at IS NULL;
```

`event_id` uniquely identifies the event. `aggregate_id` points to the business entity associated with the event. `payload` stores event data per the defined contract.

### 11.2. Writing Order and Outbox in the Same Transaction

```sql
BEGIN;

WITH new_order AS (
    INSERT INTO orders (customer_id, status)
    VALUES (42, 'PENDING')
    RETURNING order_id, customer_id, status
)
INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    event_type,
    payload
)
SELECT
    gen_random_uuid(),
    'Order',
    order_id,
    'OrderCreated',
    jsonb_build_object(
        'orderId', order_id,
        'customerId', customer_id,
        'status', status
    )
FROM new_order;

COMMIT;
```

Here creating the order and writing the outbox event happen in the same statement/transaction:
- If the transaction rolls back, neither the order nor the outbox event commits.
- If the transaction commits, both appear in the database.
- A worker can detect the outbox event post-commit and publish it.

Verify UUID generation functions and PostgreSQL extensions/versions in your environment; if unavailable, the application can generate UUIDs and pass them as parameters.

### 11.3. Worker Publishing Events

A worker can:
1. Read unpublished rows.
2. Send payloads to the broker.
3. Mark `published_at` after broker acknowledgment.

With multiple workers, row-locking mechanisms like `FOR UPDATE SKIP LOCKED` can partition work:

```sql
BEGIN;

SELECT event_id, event_type, payload
FROM outbox_events
WHERE published_at IS NULL
ORDER BY occurred_at
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Worker sends fetched events to the broker.
-- Calling the broker does not belong inside the DB transaction.

COMMIT;
```

The snippet above only demonstrates claiming work. In real deployments, **never hold transactions and row locks for the duration of broker calls**. Claim/lease a batch of events in a short transaction, commit the claim state, publish outside the transaction, and mark completion in another transaction. Handle workers dying between steps.

### 11.4. Why Can an Outbox Emit Duplicate Events?

Sequence:
1. Worker sends event successfully to the broker.
2. Broker acknowledges.
3. Worker dies before updating `published_at`.
4. Another worker sees the unpublished event and sends it again.

Outbox guarantees business changes and **event emission intent** are saved together. It does not by itself guarantee the broker receives each event strictly once.

Therefore, consumers need idempotency or deduplication by `event_id`. The standard model is **at-least-once delivery + idempotent consumer**.

### 11.5. Outbox Is Not a Distributed Transaction

Outbox solves dual-write between **the local database and event emission intent** by committing them in one transaction. Dispatching messages to the broker remains a separate step capable of retries and duplicates. It is a practical fault-tolerant design, not magic turning the DB and broker into a single ACID transaction.

## 12. Inbox and Idempotent Message Processing

On the consumer side, a message may be redelivered multiple times. If a consumer adds revenue, deducts stock, or generates invoices on every delivery, data can suffer duplicate effects.

The **Inbox pattern** stores processed message IDs in the consumer's database with a unique constraint.

### 12.1. Inbox Table

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
```

The composite primary key allows the same message to be processed by different logical consumers while each consumer records a given ID only once.

### 12.2. Recording Message and Business Change in the Same Transaction

Example of a consumer receiving an `OrderPaid` event and updating order state in its database:

```sql
BEGIN;

INSERT INTO processed_messages (consumer_name, message_id)
VALUES ('shipping-service', $1)
ON CONFLICT DO NOTHING
RETURNING message_id;

-- Application verifies INSERT returned 1 row:
-- if no row returned, message was already processed; skip.
-- if returned, perform business update in the same transaction.

UPDATE shipments
SET payment_confirmed = TRUE
WHERE order_id = $2;

COMMIT;
```

This is a logic pattern: the consumer must check the `INSERT` result before updating and roll back if the business operation is invalid. In real code, use a CTE to combine conditions or handle inside a transaction service.

If the process crashes before commit, both the inbox record and business change roll back; the broker can redeliver the message. If commit succeeds, a redelivery hits the primary key conflict and the consumer knows not to apply it again.

### 12.3. What Is Idempotency?

An **idempotent** operation has the property that executing the same logical request multiple times creates no extra business effects compared to executing it once, within the defined key and retention scope.

Examples:
- `SET status = 'PAID'` can be idempotent if conditional on transition and producing no duplicate side effects.
- `balance = balance + 100` is not idempotent if re-run.
- Recording an event with a unique `event_id` and applying only on first insertion yields idempotent behavior.
- Sending an email is not inherently idempotent if the provider sends a new email on every received request.

**Idempotency keys must remain stable across retries.** Generating a fresh key per attempt prevents the system from recognizing it as the same request.

## 13. External Payments: Idempotency and Unknown States

Payment gateways are a classic example because a request may succeed at the provider while the response fails to reach the application.

### 13.1. Do Not Mark PAID Just Because the Request Was Sent

Reasonable states might include:

- `PENDING_PAYMENT`: order awaiting payment outcome.
- `PAYMENT_PROCESSING`: request in flight or needing verification.
- `PAID`: valid confirmation received.
- `PAYMENT_FAILED`: provider confirmed failure.
- `PAYMENT_UNKNOWN`: outcome undetermined after timeout/connection loss.
- `REFUNDED`: refunded per dedicated workflow.

Not every system needs these exact states, yet you must separate **request sent**, **processing**, **confirmed**, and **outcome unknown**.

### 13.2. Safer Payment Flow

Reference flow:

1. DB transaction creates order `PENDING_PAYMENT` and a payment attempt with an idempotency key.
2. Commit transaction.
3. Worker or request handler calls provider outside DB transaction.
4. Send **the same idempotency key** if retrying the same payment attempt, per provider contract.
5. Receive confirmed response or unknown status.
6. DB transaction updates payment attempt and order status; writes outbox event if notifying other systems.
7. Provider webhooks are verified, deduplicated, and applied transactionally.
8. Reconciliation jobs check stuck/unknown payment attempts.

### 13.3. Example Storing Payment Attempts

```sql
CREATE TABLE payment_attempts (
    payment_attempt_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    provider_name VARCHAR(50) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    provider_reference VARCHAR(150),
    status VARCHAR(24) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (provider_name, idempotency_key)
);
```

The `UNIQUE` constraint prevents the application from creating two internal payment attempts with the same key on the same provider. Yet it **does not replace** the idempotency that the provider must support on their side.

### 13.4. Timeout Is Not Proof of Failure

If HTTP times out:
- Do not assume funds were charged.
- Do not assume funds were not charged.
- Keep an appropriate status like `UNKNOWN` or `PROCESSING`.
- Query by provider reference/idempotency key if supported by the provider.
- Accept authenticated webhooks.
- Reconcile periodically.
- Retry payment creation only strictly per the provider's idempotency contract.

If a provider lacks idempotency or reliable status lookup, investigation/reconciliation procedures and possibly manual handling are needed. You cannot manufacture exactly-once guarantees merely by retrying HTTP calls.

### 13.5. Webhooks Can Also Duplicate or Arrive Out of Order

Providers can send webhooks multiple times; networks redeliver, and older events can arrive after newer ones. Consumers should:
- Verify signatures and sender origin.
- Store provider event IDs with a unique constraint.
- Check current state and valid state transitions.
- Record the event and update business state in the same transaction.
- Handle out-of-order events via provider timestamp/sequence/version if available.
- Reconcile final status against the provider on conflict.

Never trust a payload merely because it says `status = 'PAID'`; verify authenticity and cross-check amount, currency, and order reference.

## 14. Saga: Coordinating Multi-Local-Transaction Workflows

When a business process spans multiple services with separate databases, there is usually no single ACID transaction covering all of them. A **Saga** models the workflow as a sequence of local transactions; if a subsequent step fails, the system executes appropriate **compensating actions**.

Order placement example:

```mermaid
flowchart TD
    A["Create PENDING order"] --> B["Reserve inventory"]
    B --> C["Request payment"]
    C --> D{"Payment succeeded?"}
    D -->|Yes| E["Confirm order"]
    E --> F["Emit shipping event"]
    D -->|No| G["Cancel inventory reservation"]
    G --> H["Mark order PAYMENT_FAILED"]
    B -->|Inventory reservation failed| I["Cancel order"]
```

Each step commits inside the database of the service owning that step. If payment fails after inventory was reserved, the system sends a compensating command to **release the reserved inventory**.

### 14.1. Compensation Is Not Time-Travel Rollback

DB rollback discards uncommitted changes within the same transaction. Compensation is a new business action bringing the system back to an acceptable state.

Examples:
- Inventory reserved → compensation releases reservation.
- Shipment label created → may request cancellation, though the carrier may have already picked up the parcel.
- Funds charged → may issue a refund, though refunds take time and may incur fees.
- Email sent → cannot reliably "unsend an email."

Thus, compensation does not necessarily restore the exact starting state; it follows business rules and can itself fail, requiring retries and reconciliation.

### 14.2. Orchestration vs. Choreography

Two common ways to organize a Saga:

- **Orchestration:** a central coordinator stores workflow state and sends commands to services step by step.
- **Choreography:** each service reacts to events from other services and emits subsequent events.

Orchestration makes overall workflow state easier to inspect while placing coordination responsibility on the orchestrator. Choreography avoids a central coordinator while making long event chains harder to trace.

### 14.3. Every Saga Step Needs Durable State

A real saga must persist:
- Saga ID / correlation ID.
- Current state and completed steps.
- Local transaction or event IDs.
- Start/update timestamps.
- Retry counts and last error.
- Requested/completed compensating actions.
- Deadlines or timeout policies.
- Sufficient data to resume after process restarts.

Never keep saga state solely in the RAM of a web request. A process can terminate between two steps.

### 14.4. Sagas Do Not Turn All Services Into One Atomic Transaction

While a saga runs, users or other systems may observe intermediate states such as `PENDING`, `RESERVING_INVENTORY`, or `PAYMENT_UNKNOWN`. Your design must decide:
- Which actions are allowed in intermediate states?
- Can the user cancel?
- When is a failure considered final?
- What is the deadline for compensation?
- Who handles failed compensations?

Sagas provide **business-level recovery workflows**, not global isolation like a single DB transaction.

## 15. Two-Phase Commit and Practical Limits

**Two-phase commit (2PC)** is a protocol coordinating distributed transactions across participating resource managers, typically via a transaction coordinator:

1. **Prepare phase:** coordinator asks participants to prepare to commit and hold the ability to complete afterward.
2. **Commit/abort phase:** if all participants are ready, coordinator instructs commit; otherwise abort.

2PC can provide atomicity across participating resource managers if all components, drivers, coordinators, and configurations support the protocol properly.

However:
- Standard payment gateway HTTP APIs do not participate in XA/2PC.
- Email services or webhooks lack prepare/commit primitives.
- Transactions can hold resources and remain blocked if the coordinator fails.
- Operating distributed transactions demands specialized infrastructure and monitoring.

Therefore, never treat "open a DB transaction and call an API" as equivalent to 2PC. For most HTTP/broker integrations, outbox, idempotency, and sagas are far more practical.

## 16. Combining Transactional Outbox and Saga

A saga still needs a reliable way to emit commands/events from a local database. Outbox can be used in each service:

1. Service A updates local state and writes the next event/command to its outbox in the same transaction.
2. Publisher sends the event.
3. Service B receives the event, records its inbox row, and updates local state in the same transaction.
4. B writes to its outbox for the next step.
5. The coordinator or relevant service updates saga state.

```mermaid
flowchart LR
    A[("Order Service DB")] --> OA["Outbox A"]
    OA --> M["Message broker"]
    M --> IB["Inventory Service Inbox"]
    IB --> B[("Inventory Service DB")]
    B --> OB["Outbox B"]
    OB --> M
    M --> IC["Payment Service Inbox"]
    IC --> C[("Payment Service DB")]
```

Each service protects its own **local transaction**. Message delivery can redeliver; inbox/idempotency ensures consumers do not apply the same event twice. Events still need versioning, correlation IDs, schemas, and error policies.

## 17. Designing Business States Instead of Assuming Instant Success

When workflows are asynchronous, data states should reflect real progress.

Example order states:

| State | Meaning |
|---|---|
| `DRAFT` | Order being edited |
| `PENDING_PAYMENT` | Order created, awaiting payment |
| `PAYMENT_PROCESSING` | Payment request sent / processing |
| `PAID` | Payment verified successful |
| `PAYMENT_FAILED` | Deterministic failure received |
| `PAYMENT_UNKNOWN` | Cannot conclude outcome yet |
| `CANCEL_PENDING` | Cancelling / releasing resources |
| `CANCELED` | Cancelled per workflow |
| `REFUND_PENDING` | Awaiting refund |
| `REFUNDED` | Refund confirmed |

Not every system needs all of these states. Yet if you only have `PAID` and `FAILED`, the application is forced to shoehorn an unknown outcome into one of two wrong states.

### 17.1. Conditional State Transitions

A state transition should verify the current state:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = $1
  AND status IN ('PENDING_PAYMENT', 'PAYMENT_PROCESSING')
RETURNING order_id, status;
```

If no row returns, the status may have already changed or the ID does not exist. The application must re-read and handle per contract rather than assuming success.

For duplicate webhooks, an already-`PAID` state can prevent the update from modifying rows; however, if the workflow also writes ledgers, sends emails, or emits events, those side effects need their own idempotency too.

## 18. Types of Guarantees and What Not to Promise

| Mechanism | What It Protects | What It Does Not Automatically Guarantee |
|---|---|---|
| DB Transaction | Group of changes inside one DB transaction | Rolling back already-succeeded payment/email APIs |
| DB Constraints | Declared PK, FK, unique, value domains | Unmodeled rules across multiple services |
| Isolation/locking | Controls concurrent schedules per DBMS level | Transactions inside other systems |
| Retry | Recovers transient errors if safe to repeat | Preventing duplicate side effects without idempotency |
| Outbox | Saves business changes and event intent in one transaction | Broker/consumer processing strictly once |
| Inbox/dedup | Stops consumer from re-applying same message ID within retention | Two different message IDs with identical business meaning |
| Idempotency key | Recognizes same logical request across retries | Provider lacking support or altered keys |
| Saga | Coordinates multiple local transactions and compensation | Instant global rollback across all systems |
| 2PC/XA | Atomic commit across protocol-participating resource managers | Arbitrary HTTP APIs or services without prepare support |

When describing architectures, use exact terminology:
- **Atomic inside the DB**.
- **At-least-once delivery**.
- **Idempotent consumer**.
- **Eventual consistency**.
- **Compensating action**.
- **Reconciliation**.

Avoid promising "system-wide exactly-once" when in reality you have redelivering brokers, retrying workers, and local DB transactions.

## 19. Testing Transactions and Distributed Failures

A transaction design is never verified by a single sequential happy-path run. Test failure and concurrency cases.

### 19.1. Testing Atomicity

- Intentionally fail the second statement after the first succeeds.
- Verify transaction rollback leaves no half-done changes.
- Verify savepoints roll back only the intended scope.
- Verify FK/UNIQUE/CHECK constraints remain enforced.

### 19.2. Testing Contention

- Two requests claiming the last item.
- Two transfers in opposite directions.
- Two requests updating the same row.
- Two transactions exercising a write-skew rule on different rows.
- Check isolation levels and serialization/deadlock errors.

### 19.3. Testing Outbox/Inbox

- DB commits while worker has not run yet.
- Worker publishes to broker successfully then crashes before marking published.
- Broker delivers the same message multiple times.
- Consumer commits successfully then loses ACK.
- Out-of-order messages.
- Worker restarts between claim and publish.
- Persistently failing events needing dead-letter or operator intervention.

### 19.4. Testing Payments

- Explicit provider rejection.
- Provider succeeds yet response times out.
- Retry with the same idempotency key.
- Duplicate webhooks.
- Webhook arrives before HTTP response.
- Stale webhook arrives after newer status.
- Amount/currency/provider reference mismatches.
- Reconciliation catching a provider transaction missing from DB.

### 19.5. Testing Compensation

- Inventory reserved, payment fails.
- Compensation releases inventory successfully.
- Compensation transiently fails and retries.
- Order partially shipped so initial cancellation is invalid.
- Workflow stalled long needing operator intervention.

Include logs and correlation IDs to stitch workflow steps across services.

## 20. Observing and Operating Transactions

In production, transaction problems typically surface through wait times, long-running transactions, retries, and pending states.

### 20.1. Metrics to Monitor

- Transactions per second and transaction duration.
- Count of long-open transactions.
- Lock wait time, deadlocks, and lock timeouts.
- Serialization errors and retry rates.
- Transaction rollback counts.
- Connection pool usage and connection wait times.
- Outbox backlog and age of unpublished events.
- Consumer lag and message retry counts.
- Overdue `UNKNOWN`/`PROCESSING` payment attempts.
- Stuck sagas and failed compensations.
- Reconciliation discrepancies between DB and providers.

### 20.2. What Pressure Do Long Transactions Create?

Long-open transactions can:
- Hold locks and force other transactions to wait.
- Hold old snapshots, impeding stale-version cleanup in MVCC DBMSs.
- Occupy connections in pools.
- Increase WAL volume or versioned data requiring management.
- Complicate migrations/DDL deployments.

Never wait on user confirmation, file uploads, or network calls while holding a DB transaction when avoidable by splitting the workflow.

### 20.3. Tracing a Multi-Service Workflow

Use consistent IDs:
- `order_id`: business entity.
- `payment_attempt_id`: a single payment attempt.
- `idempotency_key`: same logical request across retries.
- `event_id`: a specific event.
- `correlation_id` or `saga_id`: links steps across the workflow.

Never overload one ID for concepts with different lifecycles. Logs should capture enough detail to locate steps without logging card details or unnecessary sensitive data.

## 21. Process for Designing a Business Flow With Both DB and External Systems

When designing "place order and pay," follow this order:

1. **List which data belongs to which DB.** Identify sources of truth for orders, inventory, payments, and shipping.
2. **Identify local transactions.** Which changes in the same DB must commit/roll back together?
3. **Define states.** Which states exist for orders, payment attempts, and reservations?
4. **Identify side effects.** At which step do HTTP calls, event publishing, emails, and shipment creation happen?
5. **Define idempotency.** Can retries of the same request be recognized as one operation?
6. **Choose event-publishing mechanism.** Outbox, CDC, broker transactions, or another suitable mechanism.
7. **Define consumers.** Do they have inbox/dedup, unique keys, and local transactions?
8. **Design timeouts and unknown outcomes.** How do you look up provider status?
9. **Define compensation.** If a later step fails, what compensating action is needed and can it fail?
10. **Design reconciliation.** By which IDs do you compare DB against providers, brokers, or external systems?
11. **Set deadlines and operator ownership.** Who handles stuck sagas, failed events, and incomplete refunds?
12. **Test failures and concurrency.** Simulate crashes at every boundary between steps.

### 21.1. Example Decision Table

| Step | Mechanism | Guaranteed Boundary |
|---|---|---|
| Create order and write `OrderCreated` to outbox | One DB transaction | Order and event emission intent commit together |
| Publish `OrderCreated` | Worker + broker | Can retry / deliver duplicates |
| Reserve inventory | Local transaction in inventory service | Non-negative stock per constraint/logic |
| Payment request | HTTP with idempotency key | Provider must honor key contract |
| Update payment outcome | Local DB transaction | Payment attempt and order status update together |
| Emit `OrderPaid` | Outbox inside status-update transaction | `PAID` status and event intent commit together |
| Create shipment | Consumer inbox + transaction + carrier API | Consumer dedupes; external API needs its own idempotency |
| Release reservation on payment failure | Saga compensation | New business action with retries/reconciliation |

## 22. Common Misconceptions

**"Putting an HTTP call between `BEGIN` and `COMMIT` rolls back the HTTP call too."** No. A DBMS transaction only manages resources participating in that transaction. External APIs need idempotency, compensation, or supported coordination protocols.

**"If the DB rolls back, the customer definitely wasn't charged."** No. The provider may have succeeded before the DB rolled back or before the response was lost.

**"If the DB commits, the email was definitely sent."** No. Committing does not confirm the email service received or delivered the message. Outbox/workers and delivery status tracking are needed.

**"Retrying every error makes the system more reliable."** Blind retries can duplicate orders, payments, emails, or events. Classify errors, use stable idempotency keys, and bound retries.

**"Timeout means the request failed."** Timeout only means the caller did not receive a result within the allowed window. Side effects may already have occurred.

**"Exactly once only needs broker configuration."** In practice, it usually requires coordinating delivery, inbox/dedup, local transactions, and idempotency at every side effect. A message may be delivered multiple times.

**"Outbox guarantees the broker receives each message once."** Outbox guarantees business data and event intent commit together. Publishers can send duplicates if crashing between ACK and marking published.

**"A Saga rolls back every step like a DB transaction."** Compensation is a new action, not turning back time. It can fail or only restore an equivalent business state.

**"Serializable means transactions never error."** The DBMS can abort a transaction to preserve serializability; applications must retry the whole unit of work when appropriate.

**"`FOR UPDATE` locks all future rows matching the predicate."** Normally it locks selected rows, not every row inserted afterward. Handle phantoms/write skew with appropriate mechanisms.

**"Two consecutive `UPDATE`s make a safe money transfer."** They need the same transaction, row-count checks, balance checks, and concurrency handling.

**"Increasing IDs show commit order."** Sequences can allocate IDs early to a transaction that commits later; IDs are not business ordering.

**"Longer transactions are safer because they bundle more work."** Long transactions hold locks, connections, and snapshots longer, increasing contention and operational risk. Group only changes requiring atomicity within the same DB boundary.

**"With an outbox, reconciliation is unnecessary."** Workers can error, payloads can be invalid, consumers can stall. Outboxes need monitoring, retries, dead-letter handling, and reconciliation.

## 23. Practice Exercises

### Exercise 1. Identifying ACID Boundaries

A money transfer has two `UPDATE` statements in the same database. Which property prevents leaving a state where funds were deducted without being added?

*Answer:* Atomicity within the same DB transaction; shared commit/rollback and step-by-step outcome checks are required.

### Exercise 2. HTTP Inside a DB Transaction

An application starts a transaction, inserts an order, calls a payment provider successfully, and then the DB rolls back. What can happen?

*Answer:* No committed order exists in the database, yet the payment at the provider may have occurred. Reconciliation/refund/compensation procedures are needed, never treating DB rollback as payment rollback.

### Exercise 3. Distinguishing Timeout Errors

A client calls a payment API and times out. Can it immediately mark the payment `FAILED`?

*Answer:* No without evidence the provider rejected it. Timeout is an unknown outcome; look up status by provider reference/idempotency key or await webhook/reconciliation.

### Exercise 4. Lost Update

Two transactions both read `like_count=10` and both write 11. Why is the result wrong? Write an atomic increment statement.

*Answer:* Both relied on a stale read so one update was lost. Use `UPDATE posts SET like_count = like_count + 1 WHERE post_id = ...`; if events retry, add idempotency.

### Exercise 5. Write Skew

Two doctors are on call. Each transaction sees the other is still on call and takes itself off call. Both transactions update different rows and commit together. What phenomenon is this and how do you protect against it?

*Answer:* Write skew. Use Serializable with retries, lock/coordinate on a shared parent row, or design suitable constraints.

### Exercise 6. Deadlock

T1 locks row A and needs B; T2 locks B and needs A. What can the DBMS do?

*Answer:* Detect the wait cycle and roll back one transaction. The application handles the error and retries the whole transaction when safe; consistent lock ordering reduces risk.

### Exercise 7. Savepoint

A transaction creates an order and adds an optional note. The note errors while the order remains valid. What can be used?

*Answer:* Place a `SAVEPOINT` before the note, roll back to the savepoint on error, and continue to commit the order, if business policy permits.

### Exercise 8. Lost Commit Response

An application sends `COMMIT` yet the connection drops before receiving ACK. Should it immediately create a new order?

*Answer:* No. It may have committed. Use an idempotency key/request key to look up status before retrying creation.

### Exercise 9. Dual-Write

An application commits an order and then publishes an event. The process dies between the two operations. Consequence?

*Answer:* The order exists while the event was never sent. Transactional outbox writes order and event in the same transaction; a worker publishes post-commit.

### Exercise 10. Duplicate Outbox Publishing

A worker sends a message successfully and crashes before marking published. A new worker resends it. What must the consumer do?

*Answer:* Use a stable `event_id`, inbox/unique constraint, and apply the business change inside the same transaction as recording processed status.

### Exercise 11. Idempotency Key

A client times out and retries a payment request. Why must it reuse the same idempotency key?

*Answer:* The provider can recognize the same logical request and return the processed result rather than creating a new charge. A new key will not deduplicate the prior attempt.

### Exercise 12. Compensation

Inventory was reserved, yet payment failed. What is the compensating action? Is it a DB rollback?

*Answer:* Send a command to release the reservation / restore stock. This is a new business transaction in the inventory service, not a rollback of the old transaction; it can fail and require retries.

### Exercise 13. Choosing Isolation

A transaction must preserve the rule "at least one doctor always on call" while multiple users update concurrently. Is `READ COMMITTED` alone guaranteed to suffice?

*Answer:* No. This is a cross-row invariant prone to write skew. Consider Serializable, a coordinating lock, or suitable data models/constraints.

### Exercise 14. Is Outbox Exactly-Once?

The outbox recorded an event in the same transaction as the order. Can you guarantee the broker receives it strictly once?

*Answer:* No. The publisher can send successfully and crash before marking, causing a resend. Consumers must be idempotent; the practical guarantee is at-least-once delivery with safe duplicate handling.

### Exercise 15. Distinguishing Payment States

The provider timed out and no webhook arrived yet. Should you record `PAID`, `FAILED`, or what state?

*Answer:* An undetermined state such as `PAYMENT_UNKNOWN`/`PROCESSING`, depending on the model. Afterward query the provider, await authenticated webhooks, and reconcile; never guess success or failure.

### Exercise 16. Checking Updated Row Count

A debit `UPDATE` has `WHERE balance >= amount` yet returns 0 rows. What should the application do?

*Answer:* Do not proceed to credit the receiver account. Handle as missing account or insufficient balance per policy; roll back the transaction if part of a transfer.

### Exercise 17. Long Transactions

An application opens a transaction, locks an order row, and waits 30 seconds for user confirmation on the UI. What are the risks?

*Answer:* Holds locks and connections far too long, increasing wait times, deadlocks, and MVCC pressure. Save a timed pending/reservation state, end the short transaction, and handle confirmation in a separate step.

### Exercise 18. Exactly-Once in Consumers

A consumer updates the DB successfully and crashes before ACKing the broker. When receiving the message again, what must it do?

*Answer:* Inbox/dedup by `message_id` inside the same transaction as the business update. Redelivery sees the message already processed, skips re-applying the effect, and then ACKs.

### Exercise 19. Stuck Saga

A saga reserved stock successfully yet received no payment result for hours. What data is needed for recovery?

*Answer:* Saga ID, order ID, payment attempt/provider reference, idempotency key, per-step statuses, timestamps/deadlines, retry counts, event IDs, and compensation state. Reconciliation jobs or operators can query the provider and resume or compensate.

### Exercise 20. Distinguishing Transactions From Business Workflows

An order is created in a DB, paid via a provider, an email is sent, and a shipment is created. Can you call the entire chain a single DB ACID transaction?

*Answer:* No. The DB has local transactions; the provider/email/carrier are external systems. Outbox, idempotency, inbox, saga/compensation, and reconciliation are required to coordinate the workflow.

## 24. Checklist for Designing Transactions and External System Integrations

- [ ] Clearly identified which changes belong to the same DB transaction.
- [ ] Every transaction has explicit `BEGIN`/`COMMIT`/`ROLLBACK` boundaries.
- [ ] Updated row counts and business preconditions are verified before commit.
- [ ] DB constraints protect required PK/FK/UNIQUE/CHECK invariants.
- [ ] Isolation level chosen based on invariants and possible concurrency anomalies.
- [ ] Write paths use consistent lock ordering or handle deadlocks.
- [ ] Transactions are short; never wait for users or external networks while holding locks.
- [ ] Serialization/deadlock errors are classified and retried at full-transaction scope with bounds.
- [ ] Unknown `COMMIT` outcomes are handled via idempotency/status lookup rather than blindly creating new records.
- [ ] All external side effects are identified separately: payment, email, broker, shipping, APIs.
- [ ] Never assume DB rollback undoes external side effects.
- [ ] Business writes and outbox events share the same transaction when reliable publishing is needed.
- [ ] Publishers tolerate duplicate sends; consumers implement inbox/dedup.
- [ ] Idempotency keys remain stable across retries and are scoped properly.
- [ ] Payment timeouts/unknowns have lookup, webhook, and reconciliation flows.
- [ ] Sagas have durable state, deadlines, retries, and compensations.
- [ ] Compensations are treated as new business actions that can fail.
- [ ] Correlation IDs, logs, and metrics exist to trace across services.
- [ ] Crash, timeout, duplicate, out-of-order, deadlock, and retry tests exist.
- [ ] Monitoring tracks outbox backlog, consumer lag, stuck sagas, and reconciliation discrepancies.

## 25. Takeaways

- A **transaction** is a DBMS-managed unit of work; `BEGIN` opens a transaction, `COMMIT` confirms, `ROLLBACK` discards uncommitted changes, and `SAVEPOINT` supports partial rollback.
- **ACID** comprises Atomicity, Consistency, Isolation, and Durability. Concrete guarantees depend on constraints, isolation levels, DBMS settings, and operational infrastructure.
- **Concurrency** can cause dirty reads, non-repeatable reads, phantoms, lost updates, write skew, and deadlocks; choose isolation, locks, and optimistic versions according to invariants.
- **Retries** must be bounded, error-classified, and usually re-run the entire failed transaction; never blindly retry external side effects.
- **Lost `COMMIT` responses or HTTP timeouts do not prove operations failed**. Outcomes may be unknown and require idempotency/status lookups.
- **DB transactions do not automatically roll back HTTP calls, payments, emails, or brokers**. Each system has its own commit boundary.
- **Transactional outbox** writes business changes and event emission intent in the same transaction; publishers can resend duplicates, so consumers need idempotency/inbox.
- **Sagas** coordinate multiple local transactions using state and compensating actions; compensation is a new action, not time-travel rollback.
- **Two-phase commit** applies only when participating resource managers support the protocol; ordinary HTTP APIs do not participate in 2PC automatically.
- **Good designs include reconciliation and observability**: event backlogs, unknown payments, stuck sagas, retries, deadlocks, and state mismatches must be detected and resolved.

By understanding transaction boundaries, you can safeguard data integrity inside the database and integrate external services realistically. The goal is not promising that every component always succeeds simultaneously, but designing so that **successes, failures, timeouts, retries, and recovery all have clear states, traceability, and safe handling**.
