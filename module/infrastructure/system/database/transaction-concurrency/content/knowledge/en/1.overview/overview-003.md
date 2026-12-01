# The Relationship Between Data, Business Invariants, and Transaction Boundaries

When designing a system with many concurrent requests, the critical question is not just **which table stores the data**, but also **which states are allowed to exist** and **which changes must be decided together**. These three questions correspond to three concepts: data, *business invariant*, and *transaction boundary*.

A database can record every individual SQL statement accurately without losing rows and still leave the application in a business-invalid state. That typically happens when two transactions each read a valid state, each makes a reasonable decision on its own, yet their combined outcome upon completion violates a shared rule. Understanding the relationship among these three concepts helps determine what to lock, what to check, which isolation level to choose, and where to place `COMMIT`.

## 1. Three Concepts That Must Be Distinguished

| Concept | Question to answer | Example in a ticketing system |
| --- | --- | --- |
| **Data** | What events and states does the system store? | Events, capacity, number of booked tickets, booking orders, customers. |
| **Business invariant** | What condition must always hold at committed checkpoints? | Valid ticket count does not exceed capacity; one seat does not belong to two active orders. |
| **Transaction boundary** | Which operations must succeed or fail together, with sufficiently strong isolation? | Holding a seat and creating the seat reservation record within the same transaction. |

**Data** is the stored representation: rows, columns, keys, relationships, and sometimes historical events. Data can be completely valid in type (`INTEGER`, `UUID`, `TIMESTAMP`) yet invalid in meaning. For example, two orders sharing the same `seat_id` are both valid SQL rows; they are only wrong if both orders hold exclusive claim over that seat simultaneously.

A **business invariant** is a predicate that must hold true for every state the system declares completed. We can denote the database state as `S` and the invariant as `I(S)`. The requirement is:

```text
I(S_before) = true
transaction applies changes to S_before
I(S_after_commit) = true
```

Examples: `balance >= 0`; `reserved <= capacity`; one booking code has only one owner; total debits and credits of an internal transfer entry must balance. Some rules are *strong invariants* that must hold immediately at commit time; others are *eventual consistency* targets allowed to diverge temporarily according to an approved business workflow. Classify them clearly before choosing a solution.

A **transaction boundary** is the set of work that the database management system handles as an atomic unit (`BEGIN` ... `COMMIT`/`ROLLBACK`). Transactions address the *all-or-nothing* execution of database-scoped operations, while correctness under concurrency additionally depends on data constraints, update patterns, locking mechanisms, and isolation levels. Putting two operations inside one transaction **does not automatically** guarantee every invariant involving them.

## 2. Why Does Concurrency Make Invariants Hard to Maintain?

Suppose an event has `capacity = 1`, `reserved = 0`. Two customers A and B book tickets nearly simultaneously. Each application thread executes:

```sql
SELECT capacity, reserved FROM events WHERE id = 10;
-- If reserved < capacity, proceed
INSERT INTO reservations (event_id, customer_id) VALUES (10, :customer_id);
UPDATE events SET reserved = reserved + 1 WHERE id = 10;
```

If both read `reserved = 0` before the other updates, both can pass the check in the application. Even if each flow's statements are inside a transaction, under `READ COMMITTED` the earlier conditional read does not reserve the booking right for that flow.

| Step | Transaction A | Transaction B |
| --- | --- | --- |
| 1 | Reads `reserved = 0`, sees available slot | |
| 2 | | Reads `reserved = 0`, sees available slot |
| 3 | Creates reservation for A | |
| 4 | | Creates reservation for B |
| 5 | Increments `reserved`, commits | |
| 6 | | Increments `reserved`, commits |
| Result | | Two valid reservations; `reserved = 2 > capacity = 1` |

This is a **check-then-act** bug: the condition is evaluated on state that may already be stale by the time the decision is written to the database. The invariant `reserved <= capacity` spans both *the counter value* and *accepting the reservation*. Therefore, the transaction boundary and coordination mechanism must protect that decision against competing transactions.

A simple fix for the capacity part is turning the check and counter increment into **a single conditional update statement**:

```sql
BEGIN;

UPDATE events
SET reserved = reserved + 1
WHERE id = 10 AND reserved < capacity
RETURNING id;

-- Only create the reservation when UPDATE returns exactly one row.
INSERT INTO reservations (event_id, customer_id)
VALUES (10, :customer_id);

COMMIT;
```

The example uses PostgreSQL syntax. The `UPDATE` statement acquires a write lock on the event row; contending transactions wait for one another, and the condition is evaluated against the current state when applying the update. When sold out, `UPDATE ... RETURNING` returns **0 rows**: the application must `ROLLBACK` or finish without inserting a reservation and return a sold-out response. Do not execute `INSERT` unconditionally as shown in the control-flow illustration above. Adding `CHECK (reserved >= 0 AND reserved <= capacity)` can serve as a defense line on the `events` row itself.

If each customer may book only once, add `UNIQUE (event_id, customer_id)` for that rule; if each seat may be assigned only once, design a uniqueness key matching reservation states. An accurate counter **does not replace** constraints on seats or bookings.

## 3. Invariants Determine Which Data Must Be Protected

Not every invariant can be expressed as a `CHECK` on a single column. The scope of data a rule spans suggests the appropriate protection mechanism.

| Invariant scope | Example | Typically suitable mechanisms |
| --- | --- | --- |
| Single row | `balance_cents >= 0`, `reserved <= capacity` | `NOT NULL`, `CHECK`, conditional `UPDATE`, row locks. |
| Single key or rows sharing a key | Order code cannot duplicate; each seat has at most one active booking | `UNIQUE` or partial unique index where status conditions allow. |
| Cross-row relationship | Ticket booking must point to an existing event | Foreign key (`FOREIGN KEY`) and transactions creating related records. |
| Multi-row aggregate | A shift must always have at least one on-call doctor | Shared lock protocol, data model change, or `SERIALIZABLE` transactions with retries. |
| Multi-step write | Money transfer must debit, credit, and record consistent transaction log | A single transaction containing all internal changes that must commit together. |
| Multi-system | An order in the DB must trigger an event sent to a message broker | Transactional outbox, retry delivery, and idempotent consumers; do not assume one local transaction spans both systems. |

Three points to keep in mind:

1. **Invariants describe what must hold**, regardless of how many functions or services the application splits logic across.
2. **A transaction should encompass changes with an atomic relationship**, yet isolation must still be strong enough to prevent concurrent transactions from jointly breaking the invariant.
3. **Place constraints as close to the data as possible.** `UNIQUE`, `CHECK`, and `FOREIGN KEY` are enforced by the database across every write path, including batch jobs or admin tools; application-only checks only assist with error messaging and orchestration.

## 4. Multi-Row Example: Transferring Money Between Two Accounts

Suppose each account has an integer balance in the currency's smallest unit (`balance_cents`), and a valid internal transfer has these requirements:

- The source account is non-negative after the debit.
- The amount credited to the destination account equals the amount debited from the source account, assuming no fees or currency conversion.
- A transfer request with the same idempotency key must not produce two transfers.
- A transfer must not be recorded as successful if any required change fails.

Two update commands running in two separate transactions could leave the system in a state where money was debited without being credited if the process fails midway. Placing them in the same transaction guarantees atomicity:

```sql
-- PostgreSQL, simplified example; assumes amount_cents > 0 and two distinct accounts.
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL CHECK (balance_cents >= 0)
);

CREATE TABLE transfer_requests (
    request_id UUID PRIMARY KEY,
    from_account BIGINT NOT NULL REFERENCES accounts(id),
    to_account BIGINT NOT NULL REFERENCES accounts(id),
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    CHECK (from_account <> to_account)
);
```

```sql
BEGIN;

-- Idempotency key: duplicate request_id INSERTs are blocked by UNIQUE/PRIMARY KEY.
INSERT INTO transfer_requests (request_id, from_account, to_account, amount_cents)
VALUES (:request_id, :from_id, :to_id, :amount_cents);

-- Lock both accounts in a consistent order to reduce deadlock risk.
SELECT id
FROM accounts
WHERE id IN (:from_id, :to_id)
ORDER BY id
FOR UPDATE;

UPDATE accounts
SET balance_cents = balance_cents - :amount_cents
WHERE id = :from_id AND balance_cents >= :amount_cents
RETURNING id;

UPDATE accounts
SET balance_cents = balance_cents + :amount_cents
WHERE id = :to_id
RETURNING id;

-- COMMIT only when both accounts exist, both UPDATEs return 1 row,
-- the amount is valid, and all steps succeed; otherwise ROLLBACK.
COMMIT;
```

This is an **implementation skeleton**, not a SQL script to run verbatim without checking results. The application must verify that both accounts were locked, check returned row counts, handle insufficient-balance errors, enforce arithmetic bounds, and roll back when conditions fail. If `request_id` already exists, read the prior request and verify that the retry's parameters match the original request before returning the prior outcome; never treat two different payloads sharing the same key as the same request. For retries after an ambiguous commit outcome due to connection loss, the idempotency key enables querying and reconciling the earlier result.

This example demonstrates three complementary layers of protection:

- `CHECK (balance_cents >= 0)` protects the invariant **on each individual account**.
- `UPDATE ... WHERE balance_cents >= :amount_cents` turns the sufficient-funds check into a conditional write inside the database.
- The transaction combines **both updates and the request record**, preventing partial state; `PRIMARY KEY (request_id)` protects request uniqueness.

If accounting rules require strict reconciliation, a *ledger* composed of debit/credit entries and a zero-sum rule per transaction can be used. That requires designing write paths and controls at the entry-group level; a row-level `CHECK` alone cannot prove a zero sum across rows.

## 5. Harder Case: Multi-Row Invariants and *Write Skew*

Consider an on-call doctor schedule table:

```sql
CREATE TABLE shift_doctors (
    shift_id BIGINT NOT NULL,
    doctor_id BIGINT NOT NULL,
    on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
```

Invariant: **each shift must always have at least one doctor with `on_call = true`**.

Initially, shift 7 has both doctors A and B on call. Either may request time off if at least one other doctor remains on call. Two transactions execute similarly:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM shift_doctors
WHERE shift_id = 7 AND on_call = true;

-- If result > 1:
UPDATE shift_doctors
SET on_call = false
WHERE shift_id = 7 AND doctor_id = :self_id;

COMMIT;
```

In PostgreSQL, `REPEATABLE READ` uses snapshot isolation. Transactions A and B can both observe a count of 2, then A updates A's row and B updates B's row. Because the two transactions write to **two different rows**, no same-row write conflict necessarily occurs. Both can commit, leaving **0 doctors on call**. This is *write skew*: each individual transaction obeys the condition based on the snapshot it read, yet the combined state breaks the invariant.

```text
Before: A = on call, B = on call   => COUNT = 2, valid
T_A:    reads COUNT = 2 -> A goes off call
T_B:    reads COUNT = 2 -> B goes off call
After:  A = off call, B = off call => COUNT = 0, violated
```

No standard `CHECK` on A's or B's individual row fully expresses the condition "the entire shift must have at least one person." Merely wrapping `SELECT COUNT(*)` and `UPDATE` in the same transaction under `REPEATABLE READ` is also insufficient.

There are two common approaches to solving this:

**Approach A — Serialize the decision via a representative row.** Create or use a `shifts(id)` row for each shift, and require **every write path that can alter the on-call headcount** to lock that row before counting and modifying. In PostgreSQL under `READ COMMITTED`:

```sql
BEGIN;

SELECT id FROM shifts WHERE id = 7 FOR UPDATE;

SELECT COUNT(*)
FROM shift_doctors
WHERE shift_id = 7 AND on_call = true;

-- Update only if COUNT > 1 and the doctor is currently still on call.
UPDATE shift_doctors
SET on_call = false
WHERE shift_id = 7 AND doctor_id = :self_id AND on_call = true;

COMMIT;
```

Because every schedule-changing operation locks the same `shifts` row, the second transaction waits until the first completes before counting on the snapshot of the subsequent `SELECT`. Having **all write paths** obey the locking protocol is mandatory. If a batch job directly modifies `shift_doctors` while skipping the shared lock, this guarantee breaks. The locked row must exist; `SELECT ... FOR UPDATE` on an empty result cannot lock "rows that do not yet exist."

**Approach B — Use `SERIALIZABLE` and retry the entire transaction.** PostgreSQL can detect read/write dependency cycles that prevent an execution schedule from being equivalent to any serial order and abort one transaction with `SQLSTATE 40001`. The application must `ROLLBACK`, re-read state, and retry the **entire** transaction under a bounded retry policy. On retry, once one doctor has gone off call, the remaining doctor is no longer allowed to do so.

Choosing between the two approaches depends on contention volume, transaction throughput, ability to enforce the same protocol across all write paths, and retry cost. `SERIALIZABLE` does not mean every transaction commits; aborting a transaction to preserve correctness is expected behavior.

## 6. Defining Transaction Boundaries by Invariants, Not Function Structure

An HTTP request can invoke many functions, and one function can be invoked by many threads concurrently. Function or controller boundaries do not determine database atomicity. When defining transactions, start from business rules:

```mermaid
flowchart TD
    A[Define the business invariant] --> B[Identify data and operations that could violate the invariant]
    B --> C[Select changes that must commit or roll back together]
    C --> D[Choose contention control mechanism and isolation level]
    D --> E[Scope the transaction around required checks and writes]
    E --> F[Handle conflicts, rollbacks, and retries]
```

For example, booking a ticket involves three operations: decrementing available capacity, creating a reservation, and determining order status. If the business promises "booking succeeded" only when both the capacity hold and the reservation are persisted, those two changes must commit together. Sending a confirmation email can happen after commit and be retried on delivery failure; keeping a transaction open across an email call does not turn the email into an atomic database component.

A transaction that is **too narrow** can leave data in a half-finished state. A transaction that is **too wide** holds locks longer, increasing wait times and deadlocks—especially if it includes HTTP calls, payments, or slow tasks. The right boundary is the smallest scope that protects a strict invariant within one database, paired with an explicit coordination mechanism for work outside that scope.

In domain-driven design, an *aggregate* is often chosen as the unit protecting internal invariants. However, labeling an object an `Aggregate` does not automatically make database transactions safe. If an invariant genuinely spans multiple aggregates, you must adjust the model, protect the cross-aggregate rule with appropriate transactions/coordination, or explicitly confirm that the business accepts eventual consistency.

## 7. Which Tools Should Be Combined?

### Data Constraints

`NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY` are the foundation for stopping invalid states directly in the database. For a uniqueness rule expressible via a unique index, that is usually far more reliable than running a `SELECT` to check existence before `INSERT`. For example, creating two orders with the same code in concurrent transactions can both pass the `SELECT`, whereas the unique constraint permits only a valid committed state.

Some rules involving aggregates, time, or multiple rows cannot be represented by a single `CHECK`. They require additional data modeling, conditional updates, and concurrency protocols.

### Conditional Updates and Locks

When an invariant resides on a single row, prefer statements like `UPDATE ... WHERE version = :expected_version` or `UPDATE ... WHERE quantity >= :requested`. The affected row count provides a clear success/conflict signal. `SELECT ... FOR UPDATE` fits when you need to read, decide, and write based on specific rows, though it only locks rows the database actually selects; it does not automatically protect future rows or count predicates without an additional protocol.

Example of *optimistic concurrency control*:

```sql
UPDATE carts
SET total_cents = :new_total,
    version = version + 1
WHERE id = :cart_id AND version = :version_read;
```

If the result is 0 rows, the data may have been modified, deleted, or the read version is stale. The application must determine why, re-read, and decide whether to recompute or return a conflict error. Overwriting based on a stale read without checking version risks causing a *lost update*.

### Isolation Levels and Commit Points

| Isolation level (in common usage) | What to watch out for regarding invariants |
| --- | --- |
| `READ COMMITTED` | Each statement can see a different committed snapshot; separate `SELECT` then `UPDATE` is not inherently safe. |
| `REPEATABLE READ` | Depends on DBMS; in PostgreSQL it is based on snapshot isolation and can still exhibit *write skew*. |
| `SERIALIZABLE` | Aims for equivalence to a serial execution order; application must be ready to retry on serialization failures. |

Exact behavior varies across DBMSs; do not extrapolate PostgreSQL's mechanics to MySQL, SQL Server, or Oracle merely because the isolation level name matches. Furthermore, a transaction ends on rollback or commit; a check executed **after commit** cannot retroactively guarantee the atomicity of the already-finished transaction.

### Retries and Idempotency

Concurrent contention can trigger serialization errors (`40001`) or deadlock errors (`40P01`) in PostgreSQL. Retries must cover the **entire business operation**, with a bounded retry limit and typically backoff. Never retry indefinitely, and never blindly repeat external side effects. Idempotency keys and conditional writes help separate "retrying an old request" from "executing a new business action."

## 8. When Invariants Cross Beyond One Database

Suppose a transaction creates an order in PostgreSQL and then sends a message to a broker for fulfillment. If the DB commit succeeds but the process crashes before sending, the order exists without downstream knowing. Conversely, if the message is sent before commit, downstream may see an event for an order that later rolls back.

A local transaction cannot by itself guarantee atomicity across both a database write and a broker publish. The **transactional outbox** pattern stores the event record to be published inside the same transaction as the business data:

```sql
BEGIN;

INSERT INTO orders (id, customer_id, status)
VALUES (:order_id, :customer_id, 'CREATED');

INSERT INTO outbox_events (event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderCreated', :payload);

COMMIT;
```

A separate process reads the outbox and publishes messages, retrying on failure. Consumers must handle duplicates safely (*idempotent*), such as recording processed `event_id` values. This pattern guarantees that **business data and publishing intent are committed together**, rather than promising the broker receives strictly one copy under all circumstances.

If a business workflow spans multiple services, each with its own database, you must define which invariants must hold immediately and which intermediate states are acceptable. Sagas, time-bounded reservations, compensating actions, and reconciliation help manage multi-step workflows, though a compensating action is not an atomic rollback. For instance, a payment already cleared by a bank may require a subsequent refund; the system cannot assume a refund erases every immediate side effect of the initial payment.

## 9. How to Derive Transactions from a Business Requirement

When given a requirement like "do not oversell tickets" or "do not let all doctors on the same shift go off call," answer step by step:

1. **Write the invariant as a verifiable predicate.** For example `0 <= reserved <= capacity`, or `COUNT(on_call WHERE shift_id = X) >= 1`. Specify when the predicate must hold.
2. **List all write paths that could affect it.** Not just the primary API: also batch jobs, scheduled tasks, admin flows, payment callbacks, and data migrations.
3. **Identify the involved data set.** One row, one unique key, multiple rows in one table, multiple tables, or multiple systems? If the rule relies on row non-existence, watch for phantoms and insert races.
4. **Place writes that must succeed together into one transaction.** Every error branch must roll back; inspect `UPDATE`/`INSERT` results rather than assuming SQL success implies business success.
5. **Select contention protection.** Prefer DB constraints and conditional updates where suitable; use consistent lock ordering, versioning, or `SERIALIZABLE` for complex cases.
6. **Define error and retry policies.** When to return sold-out, when to report version conflict, when to retry serialization/deadlocks, and how to avoid repeating side effects?
7. **Keep transactions short and monitor outcomes.** Track conflict counts, deadlocks, transaction durations, lock wait times, and any detected invariant violations.

A useful self-check for design correctness is asking: **"If two sessions both observe the condition as satisfied, what in the database prevents both from committing a state that violates the rule?"** The answer should cite a specific constraint, lock, conditional update, or isolation level. Simply saying "we used a transaction" is not enough.

## 10. Common Misconceptions

- **"Every SQL statement is atomic, so business logic is safe."** Statement-level atomicity does not automatically combine multiple operations and decisions into one consistent change.
- **"Doing all checks in the service layer is enough."** Two service instances can read the same stale state simultaneously; other write paths may also bypass that service check.
- **"`REPEATABLE READ` prevents all concurrency bugs."** In PostgreSQL, write skew still happens if transactions update different rows while relying on the same aggregate invariant.
- **"`SELECT ... FOR UPDATE` locks count results or non-existent rows too."** It locks selected rows; it does not automatically turn every conditional query into a lock over all potential matching rows.
- **"Just raising the isolation level solves everything."** You must understand DBMS specifics, handle serialization failures, and weigh throughput, contention, and transaction length.
- **"Longer transactions are safer."** Transactions containing network calls or user waits extend lock durations and do not provide cross-system atomicity.
- **"Retrying HTTP requests is safe."** If the first attempt committed but the response was lost, retrying without idempotency can create duplicate transactions.

## 11. Applied Scenarios

**Scenario A — Stock quantity.** A warehouse has 5 units of a product. Two customers buy 4 units each concurrently. If each reads `stock = 5` and writes stock based on that read, overselling or lost updates can happen. Use `UPDATE inventory SET stock = stock - :qty WHERE sku = :sku AND stock >= :qty RETURNING stock` and create the order in the same transaction. `CHECK (stock >= 0)` can serve as an extra safety check. If an order spans multiple SKUs, decide whether all SKUs must be reserved together and lock them in a consistent order.

**Scenario B — Last person on call.** Two doctors request off on the same shift that has two doctors. Locking only each doctor's individual row does not prevent write skew. You need a shared lock on the shift and re-counting inside a protocol-compliant transaction, or serializable isolation with retries.

**Scenario C — Payment and confirmation email.** Payment succeeds, and email delivery fails. Do not roll back the payment just because the email has not arrived yet. Record the outbound event in an outbox inside the same transaction as the payment state, then deliver with controlled retries. If a refund is needed, that is a separate business operation with its own state and failure modes.

**Scenario D — Time-bounded reservations.** A seat can have reservations in `HELD`, `CONFIRMED`, or `EXPIRED` states. The invariant "at most one active reservation per seat" must be defined precisely: when does a hold expire, who may transition states, which transaction releases the seat, and which reassigns it. Checking an application clock alone is insufficient if two requests race to update state. Depending on the model and expiration rules, you can model a single seat-status row as the contention point or use a unique constraint on the active ownership key.

## Conclusion

**Data** represents state, **business invariants** define which states are acceptable, and **transaction boundaries** specify which changes must be committed atomically. For invariants to remain true under concurrency, transactions must be paired with database constraints, conditional updates, locks, or appropriate isolation levels; decisions spanning multiple rows must be protected as a cohesive whole. For workflows crossing beyond one database, clearly separate what must be strictly consistent at commit from what is completed via events, retries, and reconciliation.
