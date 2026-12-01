# Consistency: Data Invariants and Application Responsibility

In ACID, **Consistency** refers to a transaction moving the database from **one valid state to another valid state**. "Valid" does not simply mean that the SQL statements ran without error; it means the data continues to satisfy the rules the system must uphold, known as **data invariants**.

For example, a money transfer system may have the following rules:

- Every account's balance must not be negative.
- Each transfer request must be executed only once.
- The debit on the source account and the credit on the destination account must belong to the same transfer, with the exact same amount.
- Money cannot be transferred to a nonexistent account.

A transaction should only be **committed** when all relevant rules still hold. The database helps enforce declared rules and provides the transaction mechanism, but **the application must define the business rules, perform operations correctly, and handle concurrency contention**.

## 1. Understanding the "C" in ACID Precisely

Let S be a database state, I be the set of invariants, and T be a transaction. The goal is:

> If I(S) holds before executing T, then I(T(S)) must also hold when T is successfully committed.

There are three implicit conditions in this statement:

1. **You must know what states are valid.** The database does not inherently know "a shift must always have at least one doctor on duty" unless the application models or enforces that rule.
2. **The transaction must be programmed correctly.** A transaction can update both accounts incorrectly and still commit cleanly if no constraint catches the business error.
3. **Concurrent transactions must be properly coordinated.** Two individually valid-looking transactions can still combine into an invalid state if they only validate against stale snapshots.

*Intermediate* states within a transaction may temporarily not satisfy every business rule. What matters is that the committed state must be valid; however, some DBMS constraints are checked immediately as each statement executes, so not every intermediate state is allowed. For instance, PostgreSQL typically checks CHECK constraints immediately when a statement runs; only certain types of constraints support deferred checking.

### How Does Consistency Differ from the Other Three ACID Properties?

| Property | Main Question | Role Regarding Invariants |
|---|---|---|
| **Atomicity** | Do the changes in the transaction all succeed together or all roll back together? | Prevents recording partial operations, but does not determine whether the operation itself is business-valid. |
| **Consistency** | Does the committed state obey the data rules? | The goal concerning state validity. |
| **Isolation** | How do concurrently running transactions affect each other? | Provides mechanisms to prevent concurrent schedules from breaking invariants, depending on the isolation level and data access pattern. |
| **Durability** | Does committed data survive crashes as guaranteed by the DBMS? | Preserves committed outcomes; does not turn a business-invalid result into a valid one. |

Therefore, **atomicity and isolation are critical tools for achieving consistency**, rather than being synonymous with consistency.

It is also important to distinguish the C in ACID from other concepts such as *strong consistency*, *eventual consistency*, or *read-after-write consistency* in distributed systems. Those concepts mainly describe the visibility of data versions across replicas or services; Consistency in ACID focuses on **invariants of transactional state**.

## 2. At What Levels Do Data Invariants Appear?

Invariants can be as simple as "price must be non-negative," or they can span multiple rows, multiple tables, or an entire business workflow.

| Scope | Example Invariant | Commonly Used Mechanisms |
|---|---|---|
| Single column | Quantity must be positive; customer ID cannot be null | NOT NULL, CHECK, input validation |
| Single row | End date cannot precede start date | CHECK, domain logic |
| Multiple rows in one table | No two bookings for the same seat at the same event | UNIQUE or an appropriate unique index |
| Cross-table relationship | Every order must belong to an existing customer | FOREIGN KEY |
| Multiple rows or multiple tables | Total reserved seats must not exceed capacity; a shift always has someone on duty | Locks, appropriate data modeling, transactions with an appropriate isolation level |
| Business state | A cancelled order cannot transition directly to shipped | State machine and conditional updates |
| Multiple systems | A successful payment must lead to business-level exactly-once delivery | Coordination protocols, outbox, idempotent processing, and compensation mechanisms when needed |

**Invariants must be written explicitly as testable propositions**, rather than vaguely stating "the data must be accurate." For example:

- Vague: "Do not oversell tickets."
- Concrete: "For each event, the count of active seat reservations must not exceed the allowed capacity."
- Even more concrete with assigned seats: "Each (event_id, seat_no) pair has at most one active reservation."

The last two rules may require different implementation strategies. Choosing a good data representation can turn a complex multi-row rule into a UNIQUE constraint that is much easier to protect.

## 3. Database Layer: Turning Invariants into Constraints

The examples below use **PostgreSQL** syntax. Other DBMSs may differ in syntax, deferred constraint support, and concurrency behavior.

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_id BIGINT NOT NULL,
    balance NUMERIC(19, 2) NOT NULL DEFAULT 0,
    CONSTRAINT accounts_balance_nonnegative CHECK (balance >= 0)
);

CREATE TABLE transfers (
    request_id UUID PRIMARY KEY,
    source_account_id BIGINT NOT NULL REFERENCES accounts(id),
    destination_account_id BIGINT NOT NULL REFERENCES accounts(id),
    amount NUMERIC(19, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT transfers_amount_positive CHECK (amount > 0),
    CONSTRAINT transfers_distinct_accounts
        CHECK (source_account_id <> destination_account_id)
);
~~~

These declarations provide concrete guarantees:

- **PRIMARY KEY** uniquely identifies each account and each transfer request; `request_id` can also serve as a deduplication key.
- **NOT NULL** prevents missing required values. If NOT NULL is omitted, a CHECK condition may fail to reject NULL because the expression evaluates to UNKNOWN.
- **CHECK** protects row-level invariants, such as `balance >= 0` and `amount > 0`.
- **FOREIGN KEY** prevents a transfer record from referencing a nonexistent account.
- **NUMERIC(19, 2)** is preferable to binary floating-point types when representing monetary amounts with two decimal places. Currency and rounding rules must still be explicitly defined.

For seat-based reservations, a structural constraint could be:

~~~sql
CREATE TABLE seat_reservations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id BIGINT NOT NULL,
    seat_no VARCHAR(20) NOT NULL,
    CONSTRAINT one_reservation_per_seat UNIQUE (event_id, seat_no)
);
~~~

In this design, the table only stores currently reserved seats, and an event–seat pair cannot appear twice. If the system also keeps cancellation history in the same table, a table-wide UNIQUE constraint might be too restrictive; in that case, you need to adjust the data model or use a **partial unique index** for active statuses, according to the defined business rules.

Notably, two concurrent requests could both ask "is this seat available?" and both receive "yes." Yet when both attempt to write, the UNIQUE constraint in the database remains the decisive line of defense. Pre-checking with a SELECT only improves user-facing feedback; it does not replace the constraint.

### Limitations of Constraints

A standard CHECK constraint evaluates an expression on the **current row**; it is not a reliable tool for counting or summing data across multiple rows. For example, the rule "there must remain at least one doctor on duty in the shift" cannot be solved solely by a CHECK on each doctor's `on_duty` column.

You must choose among **redesigning the data structure**, **locking a shared resource**, **using an appropriate isolation level**, or **another dedicated mechanism**. Triggers can assist with certain business rules, but a trigger that reads and checks counts must also handle concurrency contention; adding a trigger does not automatically eliminate race conditions.

## 4. Complete Example: Money Transfer in One Transaction

Suppose two accounts in the same currency have balances of 500 and 200 respectively; the user wants to transfer 120.

Expected valid state:

| Account | Before | After |
|---|---:|---:|
| Source | 500 | 380 |
| Destination | 200 | 320 |
| **Total** | **700** | **700** |

These are two distinct invariants: **each balance is non-negative** and **the total amount remains unchanged for this internal transfer operation**. `CHECK(balance >= 0)` can support the first invariant. The second invariant depends on how the application performs both updates.

A processing flow can be written as follows:

~~~sql
BEGIN;

-- request_id is kept stable by the caller across retries.
-- This statement also checks that accounts exist, the amount is positive,
-- and the two accounts are distinct.
INSERT INTO transfers (
    request_id, source_account_id, destination_account_id, amount
) VALUES (
    :request_id, :source_account_id, :destination_account_id, :amount
);

-- Debit only if the current balance is sufficient.
UPDATE accounts
SET balance = balance - :amount
WHERE id = :source_account_id
  AND balance >= :amount
RETURNING balance;

-- The application MUST verify that exactly 1 row was updated.
-- If not: ROLLBACK, report insufficient funds or invalid account.

UPDATE accounts
SET balance = balance + :amount
WHERE id = :destination_account_id
RETURNING balance;

-- The application MUST verify that exactly 1 row was updated.
-- If not: ROLLBACK, do not COMMIT a partial transfer.

COMMIT;
~~~

This is an **application-checkpointed processing flow pattern**, not an SQL script run blindly from top to bottom. Whenever a step fails its condition, the application must stop and roll back the transaction. Account ownership, transfer limits, currency, authorization, and anti-fraud policies must also be checked according to business logic.

In PostgreSQL under the **READ COMMITTED** isolation level, an UPDATE like the one above locks the target row and re-evaluates the WHERE condition when encountering concurrent updates on the same row. Thus, two competing debits on the **same account** cannot both rely on the stale balance to pass the `balance >= amount` condition. The CHECK constraint continues to block negative balances if another code path attempts to write directly.

On the other hand:

- If the application **forgets to update the destination account**, committing the `transfers` record and the debit could still pass all declared constraints. The database does not automatically infer that "the total balance must be conserved."
- If the application **does not check the affected row count**, an UPDATE affecting 0 rows does not necessarily cause the transaction to fail.
- If two calls use the **same `request_id`**, the PRIMARY KEY blocks the second INSERT; the application must look up the previous processing result, compare the payload, and return the appropriate response. Generating a new `request_id` on every retry defeats idempotency.
- If two transfers lock accounts in opposite orders, a **deadlock** can occur. The application needs a retry policy for transient errors; designing account locks in a deterministic order can reduce the likelihood of deadlocks.

Thus, a transaction allows steps to commit or roll back together; **execution logic, per-step outcomes, and business checks remain the application's responsibility**.

## 5. Why Can a Transaction That Works in Isolation Fail Under Concurrency?

Consider an on-call schedule with the rule:

> Each shift must have at least one doctor on duty.

Initially, doctors A and B are both on duty. Either may request time off if the system sees that at least one other doctor remains on duty.

~~~sql
CREATE TABLE on_call (
    shift_id BIGINT NOT NULL,
    doctor_id BIGINT NOT NULL,
    on_duty BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
~~~

Two transactions run concurrently in PostgreSQL under **REPEATABLE READ** (based on snapshot isolation):

| Step | Transaction T1: Doctor A requests time off | Transaction T2: Doctor B requests time off |
|---|---|---|
| 1 | Reads on-duty count: 2 | |
| 2 | | Reads on-duty count: 2 |
| 3 | Sees A can go off duty | Sees B can go off duty |
| 4 | Updates A's row to `on_duty = FALSE` | |
| 5 | | Updates B's row to `on_duty = FALSE` |
| 6 | COMMIT | COMMIT |

**Result: 0 doctors on duty**, violating the invariant even though each transaction checked the condition using the data it observed. Because the two transactions wrote to different rows, no direct write-write conflict occurred. This anomaly is **write skew**.

This is also why you cannot claim that "using a transaction" or "setting REPEATABLE READ" automatically makes every multi-row rule safe.

### How to Protect Multi-Row Invariants

**Approach 1 — SERIALIZABLE and retrying the entire transaction.** PostgreSQL SERIALIZABLE uses mechanisms to detect dependency patterns that could lead to non-serializable outcomes. In the two-doctor example, one transaction may be aborted with a serialization failure; the application must retry **from the beginning**, including the read and condition check.

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM on_call
WHERE shift_id = :shift_id AND on_duty = TRUE;

-- Allow the current doctor to go off duty only if the count is at least 2.
-- Both the check and the UPDATE must be in the SAME transaction.

UPDATE on_call
SET on_duty = FALSE
WHERE shift_id = :shift_id
  AND doctor_id = :doctor_id
  AND on_duty = TRUE;

COMMIT;
~~~

If the SELECT returns 1, the application must not execute the UPDATE. If COMMIT reports a serialization failure, the transaction did not succeed: you must start a new transaction and re-check. Retrying only the UPDATE using the stale SELECT result would be incorrect.

**Approach 2 — Locking a shared representative row for the shift.** If the schema has a `shifts` table with one row per shift, all on-duty change operations can follow the same protocol: lock the `shifts` row first, then count on-duty doctors, then update. Example first statement:

~~~sql
SELECT id
FROM shifts
WHERE id = :shift_id
FOR UPDATE;
~~~

That lock acts as a coordination point for transactions modifying the same shift. This approach is only safe if **all related write paths follow the locking protocol** and a consistent operation order.

**Approach 3 — Changing the data model.** In some problems, you can directly store an exclusive resource or remaining count in a single row and use a conditional UPDATE. Contention then concentrates on that same row, which is easier to guard than having multiple transactions count a set of rows.

Choose the strategy based on the **invariant and actual contention pattern**. Higher isolation levels can increase retries or overhead; explicit locks can reduce parallelism; structural constraints are often simpler when the business model permits them.

## 6. Responsibilities of the Database vs. the Application

A sound design uses **defense in depth**. The two layers do not fully replace each other.

| Task | Database | Application |
|---|---|---|
| Disallow negative values, nulls, invalid foreign keys | Enforce via NOT NULL, CHECK, FK | Validate early for clear user feedback |
| Prevent duplicate business keys | Enforce via UNIQUE/index | Define uniqueness scope and handle conflicts |
| Execute all steps of a transfer | Provide atomic transactions | Define operation order and verify each step's result |
| Prevent overselling capacity | Provide locks, isolation, conditional updates | Choose concurrency strategy protecting the invariant |
| Check whether a user has permission | Does not inherently understand full app policies | Authenticate, authorize, verify ownership |
| Avoid reprocessing requests | Store unique request key and related outcome | Maintain idempotency key, match request, return prior result |
| Notify other systems | Only guarantees transactions within its own DB scope | Coordinate external tasks, retries, and deduplication |

### Distinguishing Three Types of Checks

1. **Input validation:** "Is the amount submitted by the user greater than 0?" Can run before the transaction to return user-friendly messages; constraints are still needed because data may arrive from other paths.
2. **Current-state check:** "Does the account still have sufficient balance at the moment of writing?" Must be coupled with a safe write operation such as a conditional UPDATE or locking mechanism; checking first and writing later without coordination introduces a race condition.
3. **Global invariant check:** "After letting this person go off duty, is there still someone covering the shift?" Must consider the full scope of related data and the concurrent transaction strategy.

Core business rules should never live only in the controller or UI. Other write paths such as batch jobs, message consumers, admin scripts, or a new service can bypass UI-level validation.

## 7. Valid States Must Be Preserved Across the Business Lifecycle

Invariants are often tied to **state**. For example, an order has states CREATED, PAID, SHIPPED, and CANCELLED. The system might specify:

- Only CREATED orders can be paid.
- Only PAID orders can be shipped.
- CANCELLED orders cannot transition to SHIPPED.

One way to enforce this is a conditional update on the **current state**:

~~~sql
UPDATE orders
SET status = 'SHIPPED'
WHERE id = :order_id
  AND status = 'PAID'
RETURNING id;
~~~

If 0 rows are updated, the application must determine the cause: the order does not exist, the state has already changed, or the request was already processed. Putting the condition inside the UPDATE combines "check then transition state" into a single write command, avoiding a race window between a separate SELECT and UPDATE.

A CHECK column or ENUM type can restrict the **valid set of states**, but it is usually insufficient to express all **valid state transitions** over history. The application must guard transition rules, and for complex requirements may need versioning, event logs, or dedicated control mechanisms.

## 8. When a Transaction Fails: From Database to Application Behavior

In PostgreSQL, some useful SQLSTATE codes are:

| SQLSTATE | Situation | Typical Response |
|---|---|---|
| 23505 | unique_violation | Treat as conflict or duplicate request; look up prior result when using an idempotency key |
| 23503 | foreign_key_violation | Cannot link to nonexistent data or perform an operation that breaks the relationship |
| 23514 | check_violation | Data fails a declared invariant; fix input or logic |
| 40001 | serialization_failure | Retry the **entire transaction** with fresh reads |
| 40P01 | deadlock_detected | May retry transaction with a bounded policy and contention reduction |

This is database-level classification; the application should map these into appropriate business/API errors rather than exposing raw SQL error messages to users.

When retrying, distinguish between:

- **Deterministic business errors:** insufficient balance, CHECK violation, already-taken seat. Do not retry infinitely under the same conditions.
- **Transient concurrency errors:** serialization failure or deadlock. Retry with a limit, use backoff where appropriate, and re-run the entire read–check–write flow.
- **Ambiguous commit outcome due to lost connection:** the caller may not know whether the transaction committed. A stable idempotency key helps verify state and avoid repeating side effects.

In particular, do not place calls to an external payment service, email sender, or message broker directly between steps while assuming a database rollback will undo them. **A rollback in one database does not reverse effects that already succeeded in another system.** A common approach is to write the event to an **outbox in the same transaction** as the business data; a worker publishes the event after commit, and the consumer handles delivery idempotently because delivery may be retried.

## 9. Common Misconceptions

| Misconception | Accurate Explanation |
|---|---|
| "Using BEGIN/COMMIT makes the data automatically correct." | Transactions group operations under ACID guarantees; the application can still commit a sequence of business-invalid operations. |
| "Having validation in code means constraints aren't needed." | Concurrent requests and other write paths can bypass isolated code checks. Constraints should serve as the final line of defense for rules expressible in the DB. |
| "Using REPEATABLE READ eliminates all concurrency bugs." | Snapshot isolation in PostgreSQL can still suffer from write skew on multi-row invariants. |
| "Just adding a trigger that checks COUNT is enough." | A trigger also needs coordination with concurrent transactions; checking against a stale snapshot can be wrong. |
| "A successful COMMIT means all services are in sync." | A DB transaction only covers operations within that specific system's transaction scope. |
| "Consistency means every reader sees the latest data." | That is a visibility concern in concurrency or distributed systems, distinct from ACID invariants. |

## 10. How to Analyze a Real-World Problem

When designing a multi-step operation, answer these questions in order:

1. **What are the invariants?** Write them as testable conditions, e.g., "tickets sold <= capacity," "balance >= 0," "each request_id is applied at most once."
2. **Which data does the invariant involve?** A single column, a single row, a unique key pair, multiple rows, multiple tables, or multiple systems?
3. **Which parts can be expressed in the schema?** Prefer NOT NULL, CHECK, UNIQUE, FK, and appropriate modeling for stable rules.
4. **What happens if two requests arrive simultaneously?** Trace interleaved schedules of reads, checks, and writes. Determine whether they update the same row or different rows.
5. **Which steps does the transaction cover?** Place state checks, updates, and idempotency key persistence within an appropriate transaction boundary.
6. **What happens on conflict?** Check affected row counts, roll back when invariants fail, retry only appropriate error types, and keep request keys stable.
7. **Are there effects outside the database?** If so, define appropriate coordination protocols, idempotency, outbox, or compensating actions.

### Thought Exercise

A system sells 100 unnumbered tickets. Each request runs `SELECT COUNT(*)` to count tickets sold; if less than 100, it executes `INSERT` for a new ticket.

- If two requests both see `COUNT(*) = 99`, what can happen under an isolation level that allows both INSERTs to commit?
- Why can't a CHECK on an individual ticket row express the capacity of the entire event?
- Can that rule be converted into a conditional UPDATE on the `event` row with a `remaining_tickets` column? If so, what must the application check when the updated row count is 0?
- When switching to SERIALIZABLE, if a transaction reports a serialization failure, which steps must be re-executed?

The key lesson of Consistency is: **invariants define valid state; the database enforces the invariants that can be expressed in schema; transactions and isolation provide mechanisms to preserve them under concurrency; and the application is responsible for business rules, transaction orchestration, and error handling.**
