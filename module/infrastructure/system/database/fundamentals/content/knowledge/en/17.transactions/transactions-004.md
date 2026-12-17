# Consistency and Business Invariants

Suppose two accounts have a combined balance of 1,500,000 VND. When transferring 200,000 VND from account A to account B, the system must debit A and credit B such that:

- Neither account ends up with a negative balance if the product disallows overdrafts.
- The combined balance of the two accounts **does not spontaneously increase or decrease simply from an internal transfer**.
- A transfer request is not executed twice when the application resends it.
- If an error occurs midway, the database must never leave behind a state where "A was debited while B was not credited."

These requirements are examples of **business invariants**: rules that must always hold true across accepted data states. In the **ACID** transaction model, **C – Consistency** describes the goal of transitioning the database from **one valid state to another valid state** according to defined constraints.

However, an RDBMS does not inherently understand every business rule. Consistency is only guaranteed to the extent that rules are **properly expressed and enforced** through data types, keys, constraints, transactions, concurrency control, and application logic. Thus, the critical question is not "Is the database ACID?" but rather: **Which invariants must hold, which mechanisms enforce them, and do those mechanisms still hold when multiple transactions run concurrently?**

This lesson belongs to the **Transactions** chapter of module **DATABASE_FUNDAMENTALS**, connecting knowledge of keys, integrity constraints, the relational model, SQL, concurrent access, and database operations. Practice code snippets use **PostgreSQL**; do not assume every RDBMS has identical syntax or isolation levels.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain **Consistency in ACID** without confusing it with distributed replica consistency.
2. Express business invariants as testable conditions.
3. Choose the right tools: **`PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK`**, transactions, locks, and application logic.
4. Distinguish **Atomicity** from **Consistency** and **Isolation**.
5. Write a money transfer transaction that leaves no partial writes, while explaining the limits of the solution.
6. Recognize **write skew**: two transactions observe a valid state yet violate a multi-row invariant when committing together.
7. Analyze which constraints can be **deferred until `COMMIT`** and which cannot be deferred in PostgreSQL.
8. Design tests for constraint violations, failed transactions, contention, retries, and data reconciliation.

## 2. What Does Consistency in ACID Mean?

ACID is a set of transaction properties:

| Property | Core Question | Example |
|---|---|---|
| **A – Atomicity** | Are changes within a transaction committed as a unit, or undone on failure? | Never leaving half a money transfer |
| **C – Consistency** | Does the committed state obey designed integrity rules and invariants? | No negative balances if prohibited; total money conserved in internal transfers |
| **I – Isolation** | How do concurrent transactions interact, and what anomalies can arise? | Two people booking the last seat |
| **D – Durability** | After a transaction is confirmed committed, do changes persist per the system's storage/recovery guarantees? | A paid order still exists after an application restart |

Consistency is about **obeying rules**, not "data in two places looking identical."

### 2.1. State Transition Model

Let the database state be denoted `S`, and the set of states satisfying all defined invariants be `V`:

```text
Initial state S0 ∈ V
       |
       | Transaction T
       v
Ending state S1 ∈ V
```

A **properly designed** transaction must keep the final state inside `V`, assuming it starts from a valid state and accounts properly for concurrent transactions. If a transaction cannot satisfy the rules, it must fail/roll back or not commit in a violating state.

```mermaid
flowchart LR
    A["S0: Valid state"] --> B["Steps inside transaction"]
    B --> C{"Constraints and\ninvariants protected?"}
    C -->|"Yes"| D["COMMIT → Valid S1"]
    C -->|"No / error"| E["ROLLBACK → no partial changes kept"]
```

The diagram above describes the **goal of a properly designed system**; it does not claim that simply wrapping statements in `BEGIN` and `COMMIT` automatically checks every business invariant.

### 2.2. Invariants Exist in Business Definitions, Not Automatically in the DB

For example, given an `inventory` table:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

The DBMS rejects storing `quantity = -1`. Yet if the business also requires "**never confirm more orders than reserved inventory**," `CHECK (quantity >= 0)` alone is not enough: the application must structure reservations and update stock safely when multiple transactions sell concurrently.

**Rules that are not declared or enforced are not automatically protected by ACID.** For instance, an `email` column without `UNIQUE` can store duplicates even if every `INSERT` runs inside a transaction.

## 3. What Is a Business Invariant?

A **business invariant** is a property of data and system state that business rules require to hold true across all valid operations. It can be expressed as a logical condition.

Examples:

| Invariant | Verifiable Statement | Scope |
|---|---|---|
| Non-negative inventory | `quantity >= 0` | Single row |
| Unique email per organization | No two people share `(organization_id, normalized_email)` | Multiple rows |
| Orders belong to existing customers | Every order's `customer_id` points to a matching customer row | Multiple tables |
| A room can be booked only once per discrete slot | No two records share `(room_id, slot_id)` | Multiple rows |
| Booking intervals do not overlap | Two time intervals for the same room do not intersect per rules | Multiple rows |
| Internal transfer preserves total | Total debits equal total credits; no money created | Multiple rows / multiple steps |
| Always at least one on-call doctor per shift | Count of doctors with `on_call = TRUE` per shift must be ≥ 1 | Multiple rows |
| A payment is never processed twice | One request ID / idempotency key produces only one business effect | Multiple operations / events |
| Only authorized users approve orders | Operator permissions match order status and scope | App / auth / transaction |

An invariant **differs from an eventually desired report**. For example, `order_total` in a summary table might be recomputed from line items; if the system accepts cache lag, "cache always equals source at every instant" is not a guaranteed invariant. Conversely, "at period close, the closed total equals valid transactions as of close time" can be a mandatory invariant.

### 3.1. Three Questions Before Writing Constraints

For each rule, answer:

1. **What is the exact condition?** For example, `amount > 0` or `amount >= 0`? Are missing values allowed?
2. **When must the condition hold?** After every statement, at `COMMIT`, on status transition, or when reading a report?
3. **Which operations can break the condition?** `INSERT`, `UPDATE`, `DELETE`, ownership transfers, cancellations, retries, concurrent updates across sessions, or external service updates?

All three are needed to pick the right enforcement mechanism.

## 4. Classifying Invariants by Enforcement Mechanism

Not all constraints share the same complexity.

| Rule Category | Example | Tools to Consider |
|---|---|---|
| **Domain and presence** | Non-negative balance, required order code | Data types, `NOT NULL`, `CHECK` |
| **Unique identification** | Order code, payment request ID | `PRIMARY KEY`, `UNIQUE` |
| **Referential integrity** | Order must belong to a valid customer | `FOREIGN KEY`, delete/update rules |
| **Same-row cross-column condition** | `starts_at < ends_at` | `CHECK` combined with appropriate `NOT NULL` |
| **Conditional uniqueness** | Each user has at most one primary address | Partial unique index in PostgreSQL or alternative modeling |
| **Aggregate / multi-row** | At least one doctor on call | Transactions, locks, isolation level, triggers/protocols |
| **Multi-step writes** | Debit A and credit B | Atomic transactions, condition checks, error handling |
| **External service interaction** | Debit in DB and call payment gateway | Distributed design, status states, outbox/idempotency, reconciliation |

A **multi-row** rule cannot be reliably replaced by a simple single-row `CHECK`. Similarly, a rule spanning **multiple independent services** is not automatically covered by a transaction on a single database.

## 5. First Example: Non-Negative Balance

Consider an accounts table:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name VARCHAR(100) NOT NULL,
    balance NUMERIC(14, 2) NOT NULL,
    CONSTRAINT accounts_balance_nonnegative CHECK (balance >= 0)
);
```

Protecting constraints:

- `PRIMARY KEY (account_id)`: each account has a unique identifier.
- `NOT NULL`: every account has a defined balance.
- `CHECK (balance >= 0)`: no negative balances stored.

If `NOT NULL` is omitted, `CHECK (balance >= 0)` **does not reject `NULL` by itself**: comparing against `NULL` yields `UNKNOWN`, and `CHECK` permits results that are not `FALSE`. Constraints must be combined properly.

### 5.1. Creating Valid Data

```sql
INSERT INTO accounts (account_id, owner_name, balance)
VALUES
    (1, 'An', 1000.00),
    (2, 'Bình', 500.00);
```

Initial total balance:

```sql
SELECT SUM(balance) AS total_balance
FROM accounts;
```

The result is `1500.00` (hypothetical currency units used for the example).

### 5.2. Trying an Invalid Update

```sql
-- Run separately to observe the CHECK error.
UPDATE accounts
SET balance = -20.00
WHERE account_id = 1;
```

The DBMS rejects this operation because it violates `accounts_balance_nonnegative`. If the statement runs inside an explicit PostgreSQL transaction, the error puts the transaction into an errored state requiring `ROLLBACK` before continuing.

**Yet a loophole remains:** a user with direct write privileges can do:

```sql
-- Does not violate CHECK, yet may violate business rules by creating money arbitrarily.
UPDATE accounts
SET balance = balance + 100
WHERE account_id = 1;
```

The balance remains non-negative, yet funds increased by 100 without a valid source or transaction. `CHECK` **does not know where that money came from**. This is a classic example of an invariant that **does not belong to a single row alone**.

To preserve the practice dataset for later sections, **do not run** this illustrative `UPDATE + 100`, or reset the data before continuing.

## 6. Money Transfer: What Atomicity Helps With vs. What Consistency Demands

Suppose we transfer `200` from account 1 to account 2. Desired state:

| Account | Before Transfer | After Transfer |
|---:|---:|---:|
| 1 | 1000.00 | 800.00 |
| 2 | 500.00 | 700.00 |
| **Total** | **1500.00** | **1500.00** |

An unsafe approach is running two independent statements in autocommit mode:

```sql
-- DO NOT implement business logic as two independent commits.
UPDATE accounts SET balance = balance - 200 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 200 WHERE account_id = 2;
```

If the first statement commits successfully and the second fails due to an application or connection error, the final state may retain **account 1 debited by 200** while account 2 received nothing.

### 6.1. Grouping Changes Into One Transaction

A transaction can enclose both changes:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200
WHERE account_id = 1
  AND balance >= 200;

UPDATE accounts
SET balance = balance + 200
WHERE account_id = 2;

COMMIT;
```

`BEGIN` and `COMMIT` create an atomic scope: the changes are committed together or, if the transaction is aborted, undone per transaction guarantees.

**However, the snippet above is still insufficient as-is for real business logic:** if the source account lacks funds, the first `UPDATE` can update **0 rows** without raising an error, while the second statement still credits the destination account. Likewise, if the destination account does not exist, the second statement can update 0 rows. Merely wrapping two statements in `BEGIN ... COMMIT` **does not make the business logic automatically right**.

This distinguishes two concepts:

- **Atomicity:** all changes actually executed within a transaction are committed together.
- **Consistency:** the execution flow must **make valid decisions**, checking funds and accounts, and refusing to commit an invalid state.

A transaction can be **atomic yet business-wrong** and still commit an invalid state.

## 7. PostgreSQL Example: Conditional Money Transfer Transaction

Let's design a PostgreSQL function performing a money transfer under these assumptions:

- Every internal transfer goes through **one controlled write path**.
- Both accounts must exist and must be **distinct**.
- The amount must be **positive**, and the example allows at most **two decimal places**.
- The source account balance cannot go negative.
- Both account rows are locked in a **fixed ID order** to reduce deadlock risk when two flows transfer in opposite directions.
- A transfer record is stored in the **same transaction** as both updates.

> **Scope:** This is an academic example of coordinating constraints and transactions, not a complete banking system design. Real financial systems require currencies, ledgers, transaction authorization, limits, duplicate-request protection, reconciliation, auditing, and many other controls.

### 7.1. Transfer Event Table

```sql
CREATE TABLE transfer_events (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_account BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account BIGINT NOT NULL REFERENCES accounts(account_id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account <> to_account)
);
```

Foreign keys guarantee both referenced accounts actually exist **when inserting the event record**. They do not automatically guarantee the invariant "the amount deducted equals the amount credited": that responsibility rests with the transaction workflow implemented below.

### 7.2. Transfer Function

```sql
CREATE OR REPLACE FUNCTION transfer_money(
    p_from BIGINT,
    p_to BIGINT,
    p_amount NUMERIC
)
RETURNS BIGINT
LANGUAGE plpgsql
AS $$
DECLARE
    v_transfer_id BIGINT;
BEGIN
    -- Validate input conditions.
    IF p_from IS NULL
       OR p_to IS NULL
       OR p_from = p_to
       OR p_amount IS NULL
       OR p_amount <= 0
       OR p_amount <> ROUND(p_amount, 2)
    THEN
        RAISE EXCEPTION 'Invalid transfer arguments';
    END IF;

    -- Lock accounts in fixed order to avoid inverted lock ordering.
    PERFORM 1
    FROM accounts
    WHERE account_id = LEAST(p_from, p_to)
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Account not found';
    END IF;

    PERFORM 1
    FROM accounts
    WHERE account_id = GREATEST(p_from, p_to)
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Account not found';
    END IF;

    -- Debit only if balance remains sufficient.
    UPDATE accounts
    SET balance = balance - p_amount
    WHERE account_id = p_from
      AND balance >= p_amount;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Insufficient balance';
    END IF;

    -- Receiver exists and was already locked above.
    UPDATE accounts
    SET balance = balance + p_amount
    WHERE account_id = p_to;

    -- Record event in the same transaction scope.
    INSERT INTO transfer_events (from_account, to_account, amount)
    VALUES (p_from, p_to, p_amount)
    RETURNING transfer_id INTO v_transfer_id;

    RETURN v_transfer_id;
END;
$$;
```

**Explanation of each statement group:**

1. `IF ... RAISE EXCEPTION` rejects invalid parameters, identical accounts, non-positive amounts, or precision exceeding two decimal places.
2. `SELECT ... FOR UPDATE` locks **both account rows** inside the transaction. Ascending lock order by ID reduces deadlocks across callers following the same protocol.
3. `UPDATE ... WHERE balance >= p_amount` is a conditional write ensuring we never debit more than the available balance.
4. `IF NOT FOUND` verifies that the debit statement actually affected the account.
5. The credit statement updates the exact `p_amount`. If the subsequent statement fails, PostgreSQL rolls back all uncommitted changes in the transaction.
6. The `transfer_events` record is created in the same transaction for traceability.

The function **does not issue `COMMIT` itself**. It runs within the caller's transaction; the application can call it inside an explicit transaction to coordinate additional steps as appropriate.

### 7.3. Calling a Successful Transfer

Starting with sample data `(1, 1000)` and `(2, 500)`:

```sql
BEGIN;

SELECT transfer_money(1, 2, 200.00) AS transfer_id;

COMMIT;

SELECT account_id, balance
FROM accounts
ORDER BY account_id;

SELECT SUM(balance) AS total_balance
FROM accounts;
```

Expected:

| account_id | balance |
|---:|---:|
| 1 | 800.00 |
| 2 | 700.00 |

Total remains `1500.00`. One row in `transfer_events` is recorded with `from_account = 1`, `to_account = 2`, `amount = 200.00`.

### 7.4. Testing Insufficient Balance

Run separately during practice:

```sql
BEGIN;

-- Expected to fail since account 1 only has 800.
SELECT transfer_money(1, 2, 900.00);

-- After error, need to roll back the transaction.
ROLLBACK;
```

In PostgreSQL, when a function raises an exception inside an explicit transaction, the transaction cannot continue normal writes until `ROLLBACK` or handling via an appropriate savepoint mechanism. Never tell the user "transfer succeeded" before the transaction has actually committed successfully.

After the failure test, both balances remain `800` and `700`. No committed `transfer_events` record exists for that failed transfer.

### 7.5. Limitations the Example Does Not Solve by Itself

This is a **correct write path under the stated assumptions**, yet it does not protect the entire system if:

- Another database role has permission to run `UPDATE accounts` directly and add arbitrary balances.
- The application sends **the same transfer request twice** and both attempts have sufficient balance. The function currently accepts no idempotency key, so it could transfer twice.
- The transfer also affects external services outside the database; a PostgreSQL `COMMIT` does not confirm external service execution.
- Deposits, withdrawals, fee collections, or ledger adjustments exist that do not follow uniform accounting rules.

In real systems, you must protect **every write path**, restrict DML privileges, design **unique request IDs**, keep logs, and reconcile. One valid stored procedure cannot compensate for allowing other paths to write invalidly.

## 8. Multi-Row Invariants: Why CHECK Is Not Enough

`CHECK` in PostgreSQL is designed to evaluate conditions based on **values within a single row**. It is not a general mechanism for computing `SUM`, `COUNT`, or inspecting data in other tables whenever that data changes.

Suppose we want to enforce:

```text
SUM(accounts.balance) = 1500
```

A `CHECK (balance >= 0)` on individual accounts does not enforce a table-wide sum. You cannot write an ordinary `CHECK` containing a subquery `SELECT SUM(balance) FROM accounts` in PostgreSQL and expect it to re-evaluate whenever any account changes.

Similarly:

- "At most 5 reserved tickets for an event" requires counting multiple rows.
- "At least one doctor on call per shift" requires counting rows in the same shift.
- "No two overlapping room bookings" requires comparing multiple time intervals.
- "Order total equals the sum of line items" requires aggregating a child table.

**Solution direction:** redesign the schema to use `UNIQUE`/FK/exclusion constraints if suitable; or build a transaction protocol with locks, isolation levels, and additional checks. Writing a check in the application **before writing** is usually insufficient when transactions can contend.

## 9. Consistency and Isolation: Write Skew Example

A classic example is the on-call schedule of two doctors.

**Invariant:** Every shift must always have **at least one doctor on call**. Initially, shift 10 has both An and Bình on call.

### 9.1. Creating Data

```sql
CREATE TABLE shift_assignments (
    shift_id BIGINT NOT NULL,
    doctor_id BIGINT NOT NULL,
    on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);

INSERT INTO shift_assignments (shift_id, doctor_id, on_call)
VALUES
    (10, 1, TRUE),
    (10, 2, TRUE);
```

The primary key prevents duplicate `(shift_id, doctor_id)` pairs. However, it does not guarantee **at least one row has `on_call = TRUE`** per shift.

### 9.2. Two Transactions Reading Stale State Simultaneously

Suppose two concurrent PostgreSQL sessions run at `READ COMMITTED` or an appropriate schedule under `REPEATABLE READ`:

| Time | Session A (doctor 1) | Session B (doctor 2) |
|---|---|---|
| T1 | `BEGIN` | `BEGIN` |
| T2 | Counts 2 doctors on call | Counts 2 doctors on call |
| T3 | Sets `doctor_id=1` to `on_call=FALSE` | Sets `doctor_id=2` to `on_call=FALSE` |
| T4 | `COMMIT` | `COMMIT` |
| Result | Both go off call | **0 doctors on call**, invariant violated |

Specifically, each session might check:

```sql
SELECT COUNT(*) AS on_call_count
FROM shift_assignments
WHERE shift_id = 10
  AND on_call = TRUE;
```

Then each session updates **a different row**:

```sql
-- Session A:
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 1;

-- Session B:
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 2;
```

If both rely on the stale count, the final state may leave nobody on call. This is a form of **write skew**: transactions read overlapping related data and then write **different rows**, so normal row write locks do not necessarily contend on the same row.

**Key takeaway:** Every transaction may be atomic, every PK and `NOT NULL` may be valid, yet **a multi-row business invariant is still broken** if concurrency control is insufficient.

### 9.3. One Way to Protect: Lock a Shared Parent Row Before Checking

You can create a parent table representing shifts:

```sql
CREATE TABLE shifts (
    shift_id BIGINT PRIMARY KEY,
    shift_name TEXT NOT NULL
);

INSERT INTO shifts (shift_id, shift_name)
VALUES (10, 'Morning shift');
```

If **every flow modifying the shift schedule** follows the same protocol, each transaction must **lock the `shifts` row before counting and updating**:

```sql
BEGIN;

SELECT shift_id
FROM shifts
WHERE shift_id = 10
FOR UPDATE;

SELECT COUNT(*) AS on_call_count
FROM shift_assignments
WHERE shift_id = 10 AND on_call = TRUE;

-- Application only proceeds to take doctor 1 off call when
-- the count of on-call doctors at check time >= 2.
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 1;

COMMIT;
```

This is an **illustrative protocol skeleton**, not a self-enforcing snippet: the application must check the `COUNT` result and updated row count, and `COMMIT` only if all conditions pass. Other transactions must also lock **the same parent row before checking**, otherwise the mechanism cannot protect the system as a whole.

Under `READ COMMITTED`, once one transaction holds the parent row lock and other transactions for the same shift wait for the lock, the `SELECT COUNT` executed after acquiring the lock reads changes committed earlier via the statement snapshot. This serializes decisions to take doctors off call for the same shift.

### 9.4. Alternative: SERIALIZABLE Isolation Level

PostgreSQL provides `SERIALIZABLE`. When transactions perform checks and updates concurrently in this mode, PostgreSQL can **refuse to commit one transaction** with a serialization failure if the execution schedule cannot match any valid serial order.

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM shift_assignments
WHERE shift_id = 10 AND on_call = TRUE;

-- Update status only when business logic permits.
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 1;

COMMIT;
```

The application must:

1. Perform **all checks and writes** inside the serializable transaction.
2. **Handle serialization errors**, typically SQLSTATE `40001` in PostgreSQL.
3. **Re-run the entire transaction from the beginning**, not just retry `COMMIT`, with a bounded retry policy.
4. Still check the invariant itself; `SERIALIZABLE` does not understand "at least one doctor on call" if the application never reads/checks the corresponding data.

Even under `SERIALIZABLE`, a poorly written transaction that skips business checks can still commit an invalid state. Isolation is a mechanism allowing valid checks to operate safely under concurrency, not a source of checks itself.

## 10. UNIQUE and Multi-Row Invariants

Some multi-row invariants **should be expressed directly via unique constraints**, rather than only checked manually in the application.

### 10.1. Preventing Double Booking of the Same Room and Time Slot

Suppose time slots are represented by discrete `slot_id` values:

```sql
CREATE TABLE room_bookings (
    booking_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    slot_id BIGINT NOT NULL,
    booked_by BIGINT NOT NULL,
    CONSTRAINT room_bookings_unique_slot
        UNIQUE (room_id, slot_id)
);
```

Invariant: **a room cannot have two booking records with the same `slot_id`**. If two concurrent transactions attempt to insert `(room_id=5, slot_id=20)`, the `UNIQUE` constraint prevents both from committing duplicate records.

An application check like "`SELECT` shows no booking yet, then `INSERT`" **cannot replace `UNIQUE`**, because two sessions can both observe an empty slot before either writes.

### 10.2. Conditional Uniqueness

Suppose a user can have multiple addresses but only **one primary address**. PostgreSQL allows:

```sql
CREATE TABLE user_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    address_text TEXT NOT NULL,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE UNIQUE INDEX one_primary_address_per_user
ON user_addresses (user_id)
WHERE is_primary = TRUE;
```

This index enforces **at most one** primary address per user. It **does not enforce at least one** primary address; that is a separate rule that may require checking at state transitions or restructuring the model.

### 10.3. Unique Slot vs. Overlapping Time Ranges

`UNIQUE (room_id, slot_id)` only protects slots **having the exact same identifier**. If rooms are booked by arbitrary `[starts_at, ends_at)` intervals, two different yet overlapping intervals **do not violate this `UNIQUE` constraint**.

PostgreSQL provides **exclusion constraints** suited for certain non-overlapping problems, or they can be controlled via transactions/locks. The choice depends on data types, overlap rules, indexes, and deployment constraints. Never assume a unique constraint on start timestamp alone prevents schedule overlaps.

## 11. FOREIGN KEY and Referential Consistency

If `orders` contains `customer_id`, a common invariant is "every order belongs to a real customer."

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT orders_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

The RDBMS enforces that an order's `customer_id` must reference a valid customer row. If someone deletes a customer referenced by orders, behavior depends on the FK's `ON DELETE` rule:

- `RESTRICT`/`NO ACTION`: prevents deletion while unhandled references remain, per the system's constraint-checking timing.
- `CASCADE`: deletes child records according to the chosen rule.
- `SET NULL`: suitable only if the child column accepts `NULL` and business logic permits losing the reference.

This provides **referential data consistency**, but does not ensure "the customer is active," "the customer is allowed to order," or "orders may only be cancelled before shipment": those rules require additional constraints and workflows.

**Note:** since the example has `customer_id BIGINT NOT NULL`, `ON DELETE SET NULL` is incompatible while `NOT NULL` remains, as setting the column to `NULL` would be rejected.

## 12. Must Consistency Hold at Every Intermediate Point Inside a Transaction?

Not every rule has to hold at **every internal point** inside a transaction. Verification timing depends on the constraint type and DBMS.

A transaction may execute two steps whose **intermediate state** differs from the final state. In a money transfer, after debiting account A and before crediting B, summing both accounts inside **that same transaction** may temporarily look lower. Yet if the transaction commits both steps properly, the sum after `COMMIT` is preserved.

**Do not interpret this as permission to violate any constraint freely and fix it before `COMMIT`.** Many constraints such as `NOT NULL` and `CHECK` in PostgreSQL are checked immediately when a statement touches a row, whereas certain other constraints can be declared **`DEFERRABLE`**.

### 12.1. Example of a FOREIGN KEY Deferrable Until COMMIT

Create two standalone tables for this example:

```sql
CREATE TABLE project_groups (
    group_id BIGINT PRIMARY KEY,
    group_name TEXT NOT NULL
);

CREATE TABLE project_workers (
    worker_id BIGINT PRIMARY KEY,
    group_id BIGINT NOT NULL,
    CONSTRAINT project_workers_group_fk
        FOREIGN KEY (group_id)
        REFERENCES project_groups(group_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

With `DEFERRABLE INITIALLY DEFERRED`, within one transaction you can insert a worker referencing a group **not yet created**, and then insert the group before `COMMIT`:

```sql
BEGIN;

INSERT INTO project_workers (worker_id, group_id)
VALUES (501, 10);

-- Here group 10 does not exist yet, but the FK check is deferred.
INSERT INTO project_groups (group_id, group_name)
VALUES (10, 'Data Platform');

COMMIT;
```

`COMMIT` succeeds because by the end of the transaction `group_id = 10` is valid. If inserting the group is omitted, `COMMIT` fails due to FK violation and changes in the transaction are not committed.

In PostgreSQL, you can control the checking time of **constraints declared deferrable** using `SET CONSTRAINTS` inside a transaction.

```sql
BEGIN;
SET CONSTRAINTS project_workers_group_fk DEFERRED;
-- Execute related data operations...
COMMIT;
```

This **does not turn every constraint into a deferrable one**. In PostgreSQL, `CHECK` and `NOT NULL` are not deferrable under this same mechanism.

### 12.2. Consistency at Commit Still Depends on Valid Rules

Deferrable constraints allow flexible insertion ordering, but **do not mean skipping checks**. The transaction must end in a valid state if it is to commit.

This is why explaining Consistency requires distinguishing:

- **Invariants that must hold when the transaction commits**.
- **Conditions enforced immediately by the RDBMS**.
- **Conditions deferrable via explicit declaration and mechanism**.
- **Conditions not declared at all**, which therefore have no automatic verification.

## 13. ACID Consistency Is Not Distributed Replica Consistency

The word **consistency** appears in at least two distinct conceptual domains that are easy to confuse.

### 13.1. Consistency in ACID

The question is: "**Is the committed data state valid according to the system's constraints and invariants?**"

For example: transfers balance out, no orphaned foreign keys, no missing required columns, transactions commit only if business rules are met.

### 13.2. Consistency in Distributed Systems

Here the question is: "**When data is replicated or stored across multiple nodes, how do read/write operations observe ordering and data freshness?**"

Examples:

- Primary committed `status = 'PAID'`, while an asynchronous replica has not yet received the change.
- A user writing a value and immediately reading from a replica may not see it yet (*read-your-writes* is not guaranteed on that read path).
- A distributed system may provide one of several models such as linearizability, sequential consistency, or eventual consistency, depending on architecture and guarantees.

The two concepts are **not synonymous**. A transaction on a primary can satisfy ACID while an asynchronous read replica temporarily **does not reflect the change**. Conversely, two replicas can match each other identically while **both containing data violating business invariants** if write rules were wrong.

### 13.3. Do Not Confuse With the C in CAP

In the CAP theorem, **C** typically refers to a form of **strong consistency (linearizability)** in distributed systems, distinct from `Consistency` in ACID. Never say "this system is ACID so it obviously has CAP C" or vice versa.

| Question | ACID Consistency | Distributed / Replica Consistency |
|---|---|---|
| Focus | Validity rules of data state | Ordering, visibility, and freshness of writes across nodes |
| Example | Disallowing negative balances | How up-to-date a replica reads recent transactions |
| Primary tools | Constraints, transaction logic, isolation, invariant checks | Replication protocols, quorum/leader, read/write models, fault tolerance |
| Can one hold without the other? | Yes | Yes |

## 14. Idempotency and Retries Are Also Business Invariants

Even the `transfer_money` function in Section 7 can be called **twice** if the application fails to receive the first commit response and retries. If both attempts run normally, one request to "transfer 200" becomes **two transfers of 200**.

To guarantee "one business request produces only **one effect**," you must design an **idempotency key** or equivalent mechanism.

An illustrative structure:

```sql
CREATE TABLE transfer_requests (
    request_key TEXT PRIMARY KEY,
    from_account BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account BIGINT NOT NULL REFERENCES accounts(account_id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    state VARCHAR(12) NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED', 'FAILED')),
    transfer_id BIGINT UNIQUE REFERENCES transfer_events(transfer_id),
    CHECK (from_account <> to_account)
);
```

`PRIMARY KEY (request_key)` prevents two request rows with the same key. However, **merely creating the table above does not make `transfer_money` idempotent automatically**. The processing flow must:

1. Register or look up the request by `request_key` inside a controlled transaction.
2. If the request is already `COMPLETED`, return the prior result and **do not execute the transfer again**.
3. If it is a new request, verify parameter consistency; never reuse the same key for two different transaction payloads.
4. Execute the transfer, attach `transfer_id`, and update status **within the appropriate transaction scope**.
5. Handle concurrency among requests sharing the same key, retries, ambiguous outcomes after network failures, and reconciliation.

**Lesson:** `UNIQUE` is a necessary component to enforce uniqueness, yet the full invariant "do not process twice" depends on how the application coordinates transactions and state.

## 15. Invariants Between the Database and External Services

A PostgreSQL transaction covers only changes made inside PostgreSQL's transaction scope. It **does not automatically roll back** an action already successfully dispatched to a payment gateway, email system, or shipping provider.

Example workflow "create order and charge via payment gateway":

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order Service
    participant DB as PostgreSQL
    participant P as Payment Gateway
    U->>A: Place order
    A->>DB: Record order in transaction
    DB-->>A: COMMIT succeeded
    A->>P: Charge request
    Note over A,P: Network errors may occur
    P-->>A: Success or unknown response
```

If `COMMIT` finished but calling the gateway fails, PostgreSQL **does not automatically delete the order**. If the gateway charged the customer but the response was lost, retrying without idempotency can **double-charge**.

Design directions to consider:

- Clear state modeling: `PENDING_PAYMENT`, `PAID`, `PAYMENT_FAILED`, ...
- Unique payment request IDs on both the application side and, if supported, the gateway side.
- **Transactional outbox** to record messages to emit in the same transaction updating source data.
- **Idempotent** event consumers, bounded retries, and ordering controls.
- **Compensation** workflows or **sagas** when steps across different systems cannot commit atomically.
- Periodic reconciliation against authoritative sources.

**A saga is not equivalent to a single ACID transaction across all services.** It coordinates local transactions and business compensating steps; during execution, systems may expose controlled intermediate states.

## 16. Verifying Consistency Through Testing

Having a statement claiming "data is always consistent" is not enough. Build test cases targeting **specific invariants**.

### 16.1. Boundary Value Testing

| Invariant | Passing Test | Failing Test |
|---|---|---|
| `balance >= 0` | Balance equals 0 | Negative balance |
| `amount > 0` | Transfer 0.01 | Transfer 0 or negative |
| Unique `PRIMARY KEY` | Two distinct IDs | Insert duplicate ID |
| Valid `FOREIGN KEY` | References existing customer | References non-existent customer |
| Unique room/slot | Book different slot | Two bookings for same room–slot pair |
| Keep at least one doctor on call | One doctor leaves when another remains | Last doctor leaves shift |
| No duplicate request processing | Retry returns prior result | Retry creates another transfer |

The `NULL` case must be tested explicitly: `CHECK` does not replace `NOT NULL`; a nullable column can make a condition evaluate to `UNKNOWN` and pass `CHECK`.

### 16.2. Testing Rollback After Failure

For `transfer_money`:

1. Record balances before the test.
2. Invoke transfer with an amount exceeding the source balance.
3. Verify the transaction fails and performs `ROLLBACK`.
4. Compare post-test balances with pre-test balances.
5. Verify **no successful transfer event exists** for the failed attempt.

Account state may validly change due to other transactions if the environment has concurrent writes; for simple tests, use isolated test data or concurrency-controlled test harnesses.

### 16.3. Testing Two Competing Sessions

For the on-call doctor problem, open **two genuinely independent DB connections** to reproduce write skew. Running sequentially in one session does not prove the system is safe under contention.

Construct the execution schedule:

1. Both sessions start a transaction.
2. Both read the state "two doctors currently on call."
3. Each decides to take a different doctor off call.
4. Both attempt to update and commit.
5. Verify afterward whether at least one doctor remains on call.

Repeat with parent-row locking or `SERIALIZABLE` plus retry handling to observe the difference. Concurrency tests should use test synchronization mechanisms to deterministically reproduce the schedule rather than hoping conflicts happen by chance.

### 16.4. Testing Write Paths Outside the Main Application

If multiple services, ETLs, admin scripts, and UI screens exist, an invariant must be protected across **all authorized write paths**. Do not test only one screen.

For example, try inserting a duplicate `(room_id, slot_id)` directly via SQL using the application role; the `UNIQUE` constraint must reject it even when the operation bypasses the API.

## 17. Reconciliation and Observing Consistency in Operations

Not every multi-row invariant can be expressed as a single declarative SQL constraint. Therefore, systems need **reconciliation** mechanisms and state observability.

### 17.1. Checking for Negative Inventory

```sql
SELECT product_id, quantity
FROM inventory
WHERE quantity < 0;
```

If the table already has `CHECK (quantity >= 0)` and the constraint is actively enforced, the query normally returns no violating rows. On migrated data, legacy tables, unvalidated constraints, or external feeds, reconciliation remains valuable.

### 17.2. Detecting Shifts With No On-Call Doctors

```sql
SELECT shift_id
FROM shift_assignments
GROUP BY shift_id
HAVING COUNT(*) FILTER (WHERE on_call = TRUE) = 0;
```

This query finds shifts **having at least one assignment row** yet zero doctors on call. If the system also permits shifts **with no assignment rows at all**, detecting those requires starting from the `shifts` table and `LEFT JOIN`ing `shift_assignments` before aggregating. A reconciliation query must cover the **entire domain of objects requiring protection**, not just groups that happen to appear in a child table.

### 17.3. Total Balance Reconciliation

For real money transfer systems, valid transaction records must be reconciled against balance movements, accounting for inflows, outflows, fees, adjustments, and cutoff times. `SELECT SUM(balance)` in the two-account example only verifies a **minimal model**; it does not prove correctness for a multi-transaction ledger.

### 17.4. Monitoring Operational Signals

- Counts of `UNIQUE`, `FOREIGN KEY`, and `CHECK` violations.
- Serialization errors `40001`, deadlocks `40P01`, and retry frequency.
- Failed transactions where the application still reported success.
- Duplicate idempotency requests and unknown-status incidents.
- Number of invariant discrepancies detected by reconciliation.
- Lock wait durations, long-running transactions, and abandonment rates.
- Inputs accepted that violate domain rules.

Do not judge "good consistency" solely by the absence of database errors: a design flaw may leave the RDBMS **nothing to reject**. Monitor **business outcomes** as well.

## 18. Changing Invariants Through Migrations

Business rules evolve. For instance, orders might previously lack a warehouse ID, whereas a new version requires every order to belong to a valid warehouse. Adding `NOT NULL` or an FK to a table with existing data can fail if invalid rows remain.

A migration workflow should include:

1. **Define the new invariant** and when enforcement begins.
2. **Identify existing violating data** and classify root causes.
3. **Design backfill or data remediation** with the business, never guessing values.
4. **Add constraints** on a rollout path suited to data volume and traffic.
5. **Validate legacy data**, monitor new writes, and handle incompatibilities.
6. **Update all write paths and run concurrency tests** before considering the invariant protected.

PostgreSQL supports `NOT VALID` for certain constraints like `CHECK` and `FOREIGN KEY` when adding them to tables with existing data, allowing legacy data validation in a later step; new writes must still comply with the applied constraint. Example:

```sql
-- Illustrates adding CHECK to an existing table.
ALTER TABLE accounts
ADD CONSTRAINT accounts_reasonable_upper_bound
CHECK (balance <= 1000000000000) NOT VALID;

-- After remediating existing data, validate the constraint.
ALTER TABLE accounts
VALIDATE CONSTRAINT accounts_reasonable_upper_bound;
```

This only illustrates the **migration workflow**, not a recommendation for a specific business balance threshold. Before real deployment, evaluate DDL locks, data volume, performance impact, rollback plans, and whether older application versions might send invalid data.

**Note:** `NOT VALID` does not mean "disable the constraint for all new writes." If existing data violates it, you cannot yet claim the full historical state is consistent with the new invariant until validation succeeds.

## 19. Common Mistakes

| Incorrect or Incomplete Belief | Consequence | Correct Understanding |
|---|---|---|
| "Having `BEGIN`/`COMMIT` makes every business operation consistent." | Can commit flawed logic even if changes are atomic | Must verify invariants and step-by-step outcomes |
| "Consistency means replicas always match." | Confuses ACID with distributed read/write models | Separate data validity rules from replica synchronization |
| "`CHECK (balance >= 0)` prevents creating money." | Checks only one row, does not conserve total | Protect all write paths and transfer workflow |
| "`CHECK` automatically checks row counts in another table." | Multi-row invariants go unenforced | Use specialized constraints or suitable transactions/locks |
| "`SELECT COUNT` before `UPDATE` is enough." | Two transactions read the same stale state | Need concurrency control/`SERIALIZABLE` and retries |
| "`UNIQUE` only speeds up queries." | Overlooks integrity enforcement role | `UNIQUE` is a uniqueness-protection mechanism |
| "`CHECK` always rejects `NULL`." | Missing values slip through | Combine with `NOT NULL` if the column is required |
| "`SERIALIZABLE` automatically knows every business rule." | Poorly written transactions can still commit | Must write proper checks inside the transaction |
| "If an `UPDATE` returns no error, it must have updated 1 row." | Debit could hit 0 rows while credit still succeeds | Inspect row count/`RETURNING`/`FOUND` |
| "Resending a transaction is safe if the first lost its response." | Can transfer or charge twice | Design idempotency and unknown-outcome handling |
| "A DB `COMMIT` covers external APIs too." | Two systems can diverge in state | Outbox, state machines, compensation, and reconciliation |
| "Deferrable constraints mean no checking is needed." | Violations are caught at commit time | Understand `DEFERRABLE` and `SET CONSTRAINTS` |
| "No SQL errors means data is right." | Undeclared invariants have nothing checking them | Test and reconcile business conditions |
| "Concurrency testing can be skipped." | Write skew only appears across multiple sessions | Create two-session schedules, test retries and locks |

## 20. Process for Designing Invariant-Preserving Transactions

When building a critical write feature, follow this sequence:

### Step 1. State the Valid State in Business Language

For example: "A shift must have at least one doctor," "A room cannot be sold twice in the same time slot," "A transfer must preserve the sum across two accounts."

Avoid vague statements like "data must be consistent" without saying **consistent with respect to what**.

### Step 2. Express Verifiable Conditions

```text
SUM(on_call = TRUE for shift_id = X) >= 1
UNIQUE(room_id, slot_id)
balance(account) >= 0
balance(A) + balance(B) before = after internal transfer
```

For multi-table or multi-point-in-time rules, explicitly specify **scope**, **units**, and **timing**.

### Step 3. Prefer Declarative Mechanisms When Expressible

- `NOT NULL` and `CHECK` for single-row values.
- `PRIMARY KEY` and `UNIQUE` for identity/uniqueness.
- `FOREIGN KEY` for references.
- Partial unique indexes, exclusion constraints, or complementary modeling if suitably supported by the RDBMS.

In-DB mechanisms protect multiple write paths, though only within the exact scope of rules they actually express.

### Step 4. Define Transaction Boundaries

Which changes must commit together? Are source tables, derived tables, audit logs, and idempotency keys updated? Are there actions outside the DB? If so, design compensation/synchronization separately.

### Step 5. Analyze Concurrent Execution Schedules

If two transactions both read and write:

- Could they read the same stale state?
- Do they write the same row or different rows?
- Is `READ COMMITTED` sufficient if re-checking after acquiring a lock?
- Do you need a shared row lock, conditional update, or `SERIALIZABLE`?
- On serialization failure or deadlock, where will the application **retry the entire transaction**?

### Step 6. Test and Reconcile

Test valid cases, boundary values, `NULL`, step-by-step errors, rollbacks, two concurrent sessions, retries, and crash/network unknown-outcome scenarios. Reconcile real data against your written invariants.

### Step 7. Restrict Modification Privileges

You cannot protect a business rule if other write paths are permitted to bypass all protection logic. For money transfers, restrict direct `UPDATE` rights on the accounts table; for room bookings, all write paths must obey the designed constraints/transaction protocol.

## 21. Applied Exercises

### Exercise 1. Classifying ACID

An application has two statements: debit A and credit B. After debiting A, the application crashes without crediting B. If both statements commit separately, which ACID property is missing first in this workflow?

**Suggested Answer:** **Atomicity** at the money-transfer business scope, because the two changes are not executed as one unit. At the same time, the outcome can **violate Consistency** (total money is not conserved). Both properties are related but distinct.

### Exercise 2. Is CHECK Enough?

Given the table:

```sql
CREATE TABLE wallets (
    wallet_id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) CHECK (balance >= 0)
);
```

Does this `CHECK` automatically reject `balance = NULL`?

**Answer:** **No.** `NULL >= 0` evaluates to `UNKNOWN`, so `CHECK` does not reject it. If balance is required, specify `balance NUMERIC(14,2) NOT NULL CHECK (balance >= 0)`.

### Exercise 3. Atomic Yet Business-Wrong Transaction

Transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 999 AND balance >= 100;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
```

Account 999 **does not exist**. What can happen?

**Answer:** The first `UPDATE` updates **0 rows**; the second statement can add 100 to account 2; `COMMIT` still succeeds without error. The transaction is atomic yet **does not conserve money**. You must check the debit row count and roll back / raise an error if not matched.

### Exercise 4. Uniqueness Under Concurrent Writes

Two requests simultaneously book room 5, slot 20. Both run `SELECT` and see no booking yet.

**Question:** Is checking first and then `INSERT` enough? What is the direct protection?

**Answer:** **Not enough** if both sessions check before either writes. Use `UNIQUE(room_id, slot_id)` when business rules identify slots by discrete IDs; the application must handle duplicate errors and respond appropriately.

### Exercise 5. On-Call Doctor Write Skew

Two doctors A and B are on the same shift; each wants to go off call if at least one other doctor remains on call. Both transactions count 2 and each turns off their own flag.

**Question:** Why are PK and per-row `CHECK` insufficient?

**Answer:** The PK only protects row identity, and each row's `on_call` flag remains individually valid. The invariant "at least one doctor" depends on **multiple rows**. Both transactions modify different rows and can commit together, breaking the condition. A shared locking/coordination protocol or `SERIALIZABLE` combined with retries and proper checks is needed.

### Exercise 6. Consistency or Replica Lag?

A user changes an order status to `PAID` and commits on the primary. An asynchronous replica still returns `NEW` a few seconds later.

**Question:** Can you conclude the transaction on the primary violated **ACID Consistency**?

**Answer:** **No**, not from that symptom alone. It demonstrates replication lag / change visibility on the replica. Business invariants of the committed state on the primary and the read guarantees of the distributed system must be evaluated separately.

### Exercise 7. Deferring Constraints Until COMMIT

An FK in PostgreSQL is declared `DEFERRABLE INITIALLY DEFERRED`. Inside the same transaction, the application inserts a child row referencing ID 10 first, then inserts parent row ID 10.

**Question:** Must `COMMIT` necessarily fail simply because of insertion order?

**Answer:** **No.** If the FK is deferred and a valid parent row exists by commit time, `COMMIT` can succeed. If the parent row is still missing at the end of the transaction, committing is rejected.

### Exercise 8. Preventing Duplicate Processing

A money transfer transaction committed, but the network dropped the response. The application resends the same payload, and the account still has enough funds.

**Question:** Does the transfer function in Section 7 automatically prevent transferring twice?

**Answer:** **Not yet.** The function checks balance and performs both updates, but has no **idempotency key**. You must manage unique request IDs, check prior outcomes, and handle duplicates inside a controlled transaction.

### Exercise 9. Scope of CHECK

An order has `total_amount`; rows in `order_items` have `quantity` and `unit_price`. Can the rule "`total_amount` equals the sum of all line item totals" be enforced solely with a `CHECK` on the `orders` row in PostgreSQL?

**Answer:** **No**, not with an ordinary `CHECK`: the rule aggregates multiple rows from another table. You need a compute-on-read model, a safe transaction-maintained total or another suitable mechanism, with concurrent write controls and reconciliation.

### Exercise 10. Finding a Design Flaw

A ticketing system has `UNIQUE(event_id, seat_id)` yet allows cancelling tickets and reselling seats. All tickets, including cancelled ones, remain in the table.

**Question:** How might a unique constraint on these two columns be too strict?

**Answer:** It blocks **any** second record with the same `(event_id, seat_id)`, even after the old ticket is cancelled. If business rules allow resale, you may need a **current seat status** model separate from history, or a **unique partial index** covering only seat-occupying statuses. Clearly define which statuses hold a seat before selecting the uniqueness condition.

### Exercise 11. Invariants and Write Paths

The application only allows changing `accounts.balance` via `transfer_money`, yet another service's database account still has permission to run `UPDATE accounts SET balance = ...`.

**Question:** Can you say the money-conservation invariant is protected across the whole system?

**Answer:** **Not yet.** Another write path can bypass the validation flow and alter balances arbitrarily. You must design privileges and enforcement across **all** write paths, along with auditing and reconciliation.

### Exercise 12. Multiple-Choice Question

Which statement is most accurate?

A. A transaction with `COMMIT` always preserves any invariants the user did not declare.

B. `SERIALIZABLE` makes every business operation automatically valid without checks.

C. Consistency in ACID concerns valid state according to defined constraints and invariants, requiring the right combination of enforcement mechanisms.

D. Consistency in ACID means all replicas always return identical data immediately.

**Answer:** **C**. The other options confuse having transactions/isolation levels with properly encoding rules, or confuse ACID with replica consistency models.

## 22. Summary

**Consistency in ACID** is the requirement that properly designed transactions transition data from **one valid state to another valid state** according to defined invariants. "Valid" only has meaning when the system knows **what the rules are** and has reliable mechanisms to enforce them.

Remember five things:

1. **Invariants must be stated concretely:** non-negative balances, valid references, no duplicate seats, conserved totals, always an on-call doctor.
2. **SQL constraints protect what they express:** `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` do not replace multi-row rules or multi-step logic.
3. **Atomicity does not make business logic right automatically:** a transaction can commit wrongly if it fails to check updated row counts, states, and input conditions.
4. **Isolation determines safety under concurrency:** multi-row invariants can be broken by write skew if reading and writing without protecting the execution schedule; shared locks or `SERIALIZABLE` with retries may be required.
5. **ACID Consistency does not mean replica consistency:** replica freshness, cross-service idempotency, asynchronous messaging, and reconciliation are separate problems requiring dedicated design.

When building reliable database systems, start with the question: **"What must absolutely never be wrong after a transaction commits?"** Only then choose schemas, constraints, transaction boundaries, isolation levels, and test strategies—so consistency becomes an **explainable and verifiable** property rather than a vague promise.
