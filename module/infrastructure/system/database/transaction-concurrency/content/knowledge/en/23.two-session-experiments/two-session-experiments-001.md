# Designing Sample Data, Initial State, and Expected Outcomes

A two-session concurrency control experiment is only valuable when learners can reproduce the same execution schedule and explain the outcome. If the initial data is unclear, the two sessions run out of order, or a leftover transaction remains open from a previous attempt, the observed results are easily misinterpreted.

Therefore, before writing statements for Session A and Session B, three things must be designed: **the sample dataset**, **a known initial state**, and **the expected outcome for each step**. Every experiment must be able to answer which data was read, which rows were modified, which transaction committed or rolled back, and which final state proves the concurrency mechanism is working.

This lesson builds a small dataset to be reused across multiple experiments: dirty read, lost update, non-repeatable read, phantom read, write skew, lock wait, deadlock, and unique-key conflict. The SQL examples use PostgreSQL as the reference syntax; important differences in SQL Server and MySQL/InnoDB are noted separately. When running on another DBMS, adjust the DDL and isolation level syntax to match that database engine.

## 1. Goals of a Good Experiment Dataset

An experiment dataset does not need to resemble production data. It needs to be small, accurately resettable, and able to clearly expose the phenomenon under study.

Desirable criteria include:

1. **Explicit initial state:** know the exact value of every row before Session A and Session B begin.
2. **Readable business keys:** small, fixed, meaningful IDs such as account 1, account 2, and product 101.
3. **Minimal data yet sufficient for conflict:** one or two rows are usually enough for lost update; phantom requires a set of rows and a predicate; write skew requires at least two rows participating together in an invariant.
4. **No dependence on random data:** avoid unpredictable auto-generated IDs, current timestamps, or unstable ordering unless they are the subject of the experiment.
5. **Resettable:** before each run, restore tables to the exact same defined state.
6. **Verifiable outcomes:** use a final SELECT, affected row counts, exceptions, or lock waits to confirm behavior.
7. **Isolated data between exercises:** reset the relevant tables properly and leave no prior transactions open.

A good experiment describes an execution schedule like this:

```text
Initial state S0
    |
    +--> Session A: step A1
    |
    +--> Session B: step B1
    |
    +--> Session A: step A2
    |
    +--> Session B: step B2
    |
    v
Commit / Rollback per schedule
    |
    v
Final state S1 and expected observed result
```

Do not run all of script A and then all of script B if the goal is to produce a specific interleaving. The two SQL windows must be stepped through according to the written schedule.

## 2. Choosing a Reference DBMS and Documenting Differences

DBMSs differ in syntax and isolation semantics. To avoid ambiguity in results, experiment documentation should specify:

- DBMS name and version.
- Storage engine (especially for MySQL, confirm that tables use InnoDB).
- Actual isolation level of each session.
- Whether autocommit is enabled or disabled.
- Settings that affect versioned reads, such as SQL Server RCSI/Snapshot.
- The reset script executed and confirmation of the initial state.

In this lesson, PostgreSQL serves as the reference syntax for `BEGIN`, `COMMIT`, `ROLLBACK`, `SET TRANSACTION`, and `RETURNING` scripts. Several important differences:

| DBMS | Key points to remember during experiments |
|---|---|
| PostgreSQL | `READ UNCOMMITTED` is treated like `READ COMMITTED`; `REPEATABLE READ` uses snapshots and can allow write skew; `SERIALIZABLE` uses SSI and can abort a transaction with a serialization failure. |
| MySQL/InnoDB | The default is typically `REPEATABLE READ`; consistent reads and locking reads have different semantics; `READ UNCOMMITTED` can read uncommitted data; gap/next-key locks can affect phantoms. |
| SQL Server | `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, and Snapshot/RCSI modes have distinct behaviors; `READ COMMITTED` can use locking or row versioning depending on configuration. |

If the goal is to compare multiple DBMSs, run the same logical schedule on each system and record the results separately. Do not take PostgreSQL results and assume MySQL or SQL Server must produce the exact same outcome.

## 3. Creating the Experiment Schema

The tables below are designed for reuse across multiple exercises. IDs are declared explicitly for easy resets, without relying on sequences or identity columns.

```sql
CREATE TABLE lab_account (
    account_id INTEGER PRIMARY KEY,
    owner_name VARCHAR(50) NOT NULL,
    balance DECIMAL(12, 2) NOT NULL,
    version INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT ck_lab_account_balance CHECK (balance >= 0)
);

CREATE TABLE lab_inventory (
    product_id INTEGER PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    product_name VARCHAR(100) NOT NULL,
    stock INTEGER NOT NULL,
    version INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT ck_lab_inventory_stock CHECK (stock >= 0)
);

CREATE TABLE lab_order (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE lab_doctor_duty (
    doctor_id INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL,
    doctor_name VARCHAR(50) NOT NULL,
    on_call BOOLEAN NOT NULL
);

CREATE TABLE lab_booking (
    booking_id INTEGER PRIMARY KEY,
    room_id INTEGER NOT NULL,
    start_at TIMESTAMP NOT NULL,
    end_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT ck_lab_booking_interval CHECK (start_at < end_at)
);
```

The tables intentionally have different characteristics:

- `lab_account`: used for same-row updates, lost updates, version checks, lock waits, and deadlocks.
- `lab_inventory`: used for conditional inventory updates and unique-key conflicts.
- `lab_order`: used for predicate queries and non-repeatable/phantom reads.
- `lab_doctor_duty`: used for multi-row invariants and write skew.
- `lab_booking`: used to illustrate time-interval predicates. This table intentionally lacks an overlap prevention constraint because some exercises need to observe failures when relying only on SELECT checks.

If the DBMS does not support the `BOOLEAN` type, replace it with `BIT`, `SMALLINT`, or the equivalent type. For SQL Server, use `DATETIME2` instead of `TIMESTAMP` because `TIMESTAMP` in SQL Server is a legacy synonym for `rowversion`, not a date/time type. The table name `lab_order` is used to avoid the reserved keyword `ORDER`.

## 4. Sample Data and Standard Initial State

After creating the tables, load fixed data:

```sql
INSERT INTO lab_account (account_id, owner_name, balance, version) VALUES
(1, 'An', 1000.00, 0),
(2, 'Binh', 1000.00, 0);

INSERT INTO lab_inventory (product_id, sku, product_name, stock, version) VALUES
(101, 'SKU-101', 'Keyboard', 5, 0),
(102, 'SKU-102', 'Mouse', 2, 0);

INSERT INTO lab_order (order_id, customer_id, status, created_at) VALUES
(1001, 7, 'OPEN',      TIMESTAMP '2026-11-01 09:00:00'),
(1002, 7, 'OPEN',      TIMESTAMP '2026-11-02 09:00:00'),
(1003, 7, 'CANCELLED', TIMESTAMP '2026-11-03 09:00:00'),
(1004, 8, 'OPEN',      TIMESTAMP '2026-11-04 09:00:00');

INSERT INTO lab_doctor_duty
    (doctor_id, department_id, doctor_name, on_call) VALUES
(1, 10, 'Doctor A', TRUE),
(2, 10, 'Doctor B', TRUE),
(3, 10, 'Doctor C', FALSE);

INSERT INTO lab_booking
    (booking_id, room_id, start_at, end_at, status) VALUES
(501, 20, TIMESTAMP '2026-11-20 09:00:00',
          TIMESTAMP '2026-11-20 10:00:00', 'CONFIRMED'),
(502, 20, TIMESTAMP '2026-11-20 11:00:00',
          TIMESTAMP '2026-11-20 12:00:00', 'CONFIRMED'),
(503, 21, TIMESTAMP '2026-11-20 09:00:00',
          TIMESTAMP '2026-11-20 10:00:00', 'CONFIRMED');
```

The initial state must be recorded before running any experiment:

**Accounts**

| account_id | owner_name | balance | version |
|---:|---|---:|---:|
| 1 | An | 1000.00 | 0 |
| 2 | Binh | 1000.00 | 0 |

**Inventory**

| product_id | sku | product_name | stock | version |
|---:|---|---|---:|---:|
| 101 | SKU-101 | Keyboard | 5 | 0 |
| 102 | SKU-102 | Mouse | 2 | 0 |

**Orders for customer 7**

| order_id | customer_id | status | Counted as open? |
|---:|---:|---|---|
| 1001 | 7 | OPEN | Yes |
| 1002 | 7 | OPEN | Yes |
| 1003 | 7 | CANCELLED | No |

**Duty roster for department 10**

| doctor_id | doctor_name | on_call |
|---:|---|---|
| 1 | Doctor A | TRUE |
| 2 | Doctor B | TRUE |
| 3 | Doctor C | FALSE |

**Bookings for room 20**

| booking_id | Time interval | status |
|---:|---|---|
| 501 | 09:00–10:00 | CONFIRMED |
| 502 | 11:00–12:00 | CONFIRMED |

These values are chosen deliberately. For example, customer 7 has exactly two OPEN orders and one CANCELLED order; this gives phantom queries an initial count of 2 rather than an arbitrary hard-to-remember number.

## 5. Verifying State Before Opening Two Sessions

After loading the data, run the following queries in an administrative session:

```sql
SELECT * FROM lab_account ORDER BY account_id;
SELECT * FROM lab_inventory ORDER BY product_id;
SELECT order_id, customer_id, status
FROM lab_order
ORDER BY order_id;
SELECT doctor_id, department_id, on_call
FROM lab_doctor_duty
ORDER BY doctor_id;
SELECT booking_id, room_id, start_at, end_at, status
FROM lab_booking
ORDER BY booking_id;
```

The results must match the initial state tables above. If they do not match, do not start Session A/B yet. Reset first.

### Reset Script for Subsequent Runs

Once the experiment is finished and no transactions remain open on the lab tables, you can reset the data using:

```sql
DELETE FROM lab_booking;
DELETE FROM lab_doctor_duty;
DELETE FROM lab_order;
DELETE FROM lab_inventory;
DELETE FROM lab_account;

INSERT INTO lab_account (account_id, owner_name, balance, version) VALUES
(1, 'An', 1000.00, 0),
(2, 'Binh', 1000.00, 0);

INSERT INTO lab_inventory (product_id, sku, product_name, stock, version) VALUES
(101, 'SKU-101', 'Keyboard', 5, 0),
(102, 'SKU-102', 'Mouse', 2, 0);

INSERT INTO lab_order (order_id, customer_id, status, created_at) VALUES
(1001, 7, 'OPEN',      TIMESTAMP '2026-11-01 09:00:00'),
(1002, 7, 'OPEN',      TIMESTAMP '2026-11-02 09:00:00'),
(1003, 7, 'CANCELLED', TIMESTAMP '2026-11-03 09:00:00'),
(1004, 8, 'OPEN',      TIMESTAMP '2026-11-04 09:00:00');

INSERT INTO lab_doctor_duty
    (doctor_id, department_id, doctor_name, on_call) VALUES
(1, 10, 'Doctor A', TRUE),
(2, 10, 'Doctor B', TRUE),
(3, 10, 'Doctor C', FALSE);

INSERT INTO lab_booking
    (booking_id, room_id, start_at, end_at, status) VALUES
(501, 20, TIMESTAMP '2026-11-20 09:00:00',
          TIMESTAMP '2026-11-20 10:00:00', 'CONFIRMED'),
(502, 20, TIMESTAMP '2026-11-20 11:00:00',
          TIMESTAMP '2026-11-20 12:00:00', 'CONFIRMED'),
(503, 21, TIMESTAMP '2026-11-20 09:00:00',
          TIMESTAMP '2026-11-20 10:00:00', 'CONFIRMED');
```

If a run ends in a deadlock or serialization failure, the victim transaction may have been automatically rolled back by the DBMS. Still inspect the state of all tables before resetting; do not assume all statements prior to the error were committed.

## 6. Rules for Controlling Two Sessions

Open two independent connection windows to the same database and the same schema: call them **Session A** and **Session B**. Do not share a single connection between the two windows.

Before starting:

- Disable autocommit if your SQL client provides that option, or use explicit `BEGIN`/`COMMIT` blocks.
- Ensure neither session has a stale transaction open. In PostgreSQL, you can run `ROLLBACK;` in each window before a new exercise.
- Run the reset script from an admin session once A/B have finished.
- Do not execute a script containing all steps A1, A2, A3 continuously if B needs to interleave steps between them.
- Record the actual isolation level of each session.
- When a statement blocks, let it wait as long as needed to observe the behavior; do not click execute repeatedly.

Schedule notation used in this documentation:

| Notation | Meaning |
|---|---|
| A1, A2, ... | Next step to execute in Session A |
| B1, B2, ... | Next step to execute in Session B |
| A-commit / B-commit | Commit the corresponding session's transaction |
| A-rollback / B-rollback | Rollback the corresponding session's transaction |
| `BLOCKED` | Statement has not completed because it is waiting on a resource |
| `ERROR` | DBMS rejected the statement/transaction; record the error code |

Each experiment should contain four parts: reset, operation schedule, expected outcome, and verification queries.

## 7. Experiment 1: Dirty Read

**Goal:** observe whether Session B can read an uncommitted value written by Session A.

Initial state: `lab_account.account_id = 1` has `balance = 1000.00`.

### Execution Schedule

**Session A**

```sql
BEGIN;

UPDATE lab_account
SET balance = 700.00
WHERE account_id = 1;

-- Do not COMMIT or ROLLBACK yet.
```

**Session B**

On a DBMS that supports `READ UNCOMMITTED`:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT balance
FROM lab_account
WHERE account_id = 1;
```

After observing the result, end transaction B:

```sql
COMMIT;
```

Return to **Session A**:

```sql
ROLLBACK;
```

### Expected Outcome

| DBMS/isolation | Value B can read while A is uncommitted |
|---|---:|
| PostgreSQL `READ UNCOMMITTED` | 1000.00; PostgreSQL treats this level as `READ COMMITTED` |
| MySQL/InnoDB `READ UNCOMMITTED` | Can read the uncommitted 700.00 |
| SQL Server `READ UNCOMMITTED` or `NOLOCK` hint | Can read the uncommitted 700.00 |
| Standard `READ COMMITTED` | Does not read the dirty value; may wait or read the committed version depending on DBMS mechanism |

After A rolls back, the final state must be `balance = 1000.00`. If B read 700.00 while A rolled back, B observed a value that was never committed: that is a dirty read.

Do not conclude "the DBMS does not allow dirty reads" solely because the query does not return immediately; check whether the session is blocking or reading a committed version.

## 8. Experiment 2: Lost Update When Writing Absolute Values

**Goal:** demonstrate that two transactions reading the same value, computing independently, and writing absolute values can lose one of the updates.

Initial state: account 1 has `balance = 1000.00`.

### Execution Schedule

**A1 — Session A reads the balance**

```sql
BEGIN;
SELECT balance FROM lab_account WHERE account_id = 1;
```

Value read by A: `1000.00`. The application computes `1000 + 100 = 1100`.

**B1 — Session B also reads the balance**

```sql
BEGIN;
SELECT balance FROM lab_account WHERE account_id = 1;
```

Value read by B: `1000.00`. The application computes `1000 + 200 = 1200`.

**A2 — Session A writes the computed result and commits**

```sql
UPDATE lab_account
SET balance = 1100.00
WHERE account_id = 1;

COMMIT;
```

**B2 — Session B writes the result computed from the stale snapshot and commits**

```sql
UPDATE lab_account
SET balance = 1200.00
WHERE account_id = 1;

COMMIT;
```

### Expected Outcome

| Checkpoint | balance |
|---|---:|
| Initial | 1000.00 |
| After A commits | 1100.00 |
| After B commits | 1200.00 |
| Correct result if both deposits were applied | 1300.00 |

The final value `1200.00` shows that A's deposit of 100 was overwritten. This is a lost update caused by the application sending an absolute value calculated from stale data.

### Safe Variant: Relative Update in SQL

Reset account 1 to 1000.00. Then run:

**Session A**

```sql
BEGIN;
UPDATE lab_account
SET balance = balance + 100.00
WHERE account_id = 1;
COMMIT;
```

**Session B**

```sql
BEGIN;
UPDATE lab_account
SET balance = balance + 200.00
WHERE account_id = 1;
COMMIT;
```

The final result must be `1300.00`, regardless of which transaction runs first. The DBMS coordinates the two updates on the same row, and each addition operates on the current value when each UPDATE is applied.

## 9. Experiment 3: Optimistic Version Check

**Goal:** use a version column to detect when a transaction attempts to write based on stale state.

Initial state after reset: account 1 has `balance = 1000.00`, `version = 0`.

**A1 — Session A reads**

```sql
BEGIN;
SELECT balance, version
FROM lab_account
WHERE account_id = 1;
```

A receives `(1000.00, 0)`.

**B1 — Session B reads the same version**

```sql
BEGIN;
SELECT balance, version
FROM lab_account
WHERE account_id = 1;
```

B also receives `(1000.00, 0)`.

**A2 — A performs a conditional update**

```sql
UPDATE lab_account
SET balance = 1100.00,
    version = version + 1
WHERE account_id = 1
  AND version = 0;
```

Expected result: affected rows = 1. A commits.

**B2 — B uses the previously read version**

```sql
UPDATE lab_account
SET balance = 1200.00,
    version = version + 1
WHERE account_id = 1
  AND version = 0;
```

Expected result: affected rows = 0 because the current version is already 1. B rolls back or ends the transaction according to application rules.

### Expected Final State

| account_id | balance | version |
|---:|---:|---:|
| 1 | 1100.00 | 1 |

The application must treat affected rows = 0 as a conflict or not-found condition and must not report the update as successful. This statement protects updates on the account 1 row; it does not automatically protect multi-row aggregate invariants.

## 10. Experiment 4: Non-Repeatable Read

**Goal:** Session A reads the same row twice and receives different values because Session B committed an update in between.

Initial state: account 1 has balance 1000.00.

### Schedule under READ COMMITTED

**A1 — Session A**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT balance FROM lab_account WHERE account_id = 1;
```

Result of first read: `1000.00`.

**B1 — Session B**

```sql
BEGIN;
UPDATE lab_account
SET balance = 1250.00
WHERE account_id = 1;
COMMIT;
```

**A2 — Session A re-reads the same row**

```sql
SELECT balance FROM lab_account WHERE account_id = 1;
COMMIT;
```

In PostgreSQL `READ COMMITTED`, each statement gets a new snapshot; the second read typically sees `1250.00`. This is a non-repeatable read.

### REPEATABLE READ Variant

Reset account 1 to 1000.00. Start A with `BEGIN ISOLATION LEVEL REPEATABLE READ;`, perform the first read, then have B update and commit. When A re-reads, PostgreSQL typically continues to see the initial snapshot value `1000.00`. In other DBMSs, the `REPEATABLE READ` implementation may differ; record the DBMS and read type (consistent read vs. locking read).

The outcome to compare is the value A read the first time versus the second time, not just the final state of the table.

## 11. Experiment 5: Predicate-Based Phantom Read

**Goal:** Session A queries a set of rows matching a predicate; Session B inserts a new row matching that predicate; A re-runs the same predicate.

Initial state for customer 7: two `OPEN` orders (1001, 1002), one `CANCELLED` order (1003).

### READ COMMITTED Schedule

**A1 — Session A**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*) AS open_orders
FROM lab_order
WHERE customer_id = 7
  AND status = 'OPEN';
```

First result: `2`.

**B1 — Session B**

```sql
BEGIN;

INSERT INTO lab_order (order_id, customer_id, status, created_at)
VALUES (1005, 7, 'OPEN', TIMESTAMP '2026-11-05 09:00:00');

COMMIT;
```

**A2 — Session A re-runs the exact same predicate**

```sql
SELECT COUNT(*) AS open_orders
FROM lab_order
WHERE customer_id = 7
  AND status = 'OPEN';

COMMIT;
```

Under PostgreSQL `READ COMMITTED`, the second result is `3`. Row 1005 is a phantom for A's query.

### REPEATABLE READ/SERIALIZABLE Variant

Reset `lab_order` to its initial state. Re-run the same schedule while starting A at the isolation level under test. PostgreSQL `REPEATABLE READ` preserves the snapshot so the repeated query typically still sees 2; `SERIALIZABLE` may detect the dependency and abort one transaction depending on the full schedule. SQL Server `SERIALIZABLE` may use key-range locks and cause B to wait; MySQL/InnoDB `REPEATABLE READ` has snapshot semantics for consistent reads, whereas locking reads and range locks follow their own rules.

Do not merely record "phantom prevented" or "phantom occurred". Record explicitly which transaction blocked, which committed, and whether A received a serialization error.

## 12. Experiment 6: Write Skew on a Multi-Row Invariant

**Goal:** demonstrate that two transactions can update different rows while jointly violating a business rule.

Invariant: department 10 must always have at least one on-call doctor. Initial state has doctors 1 and 2 on call, and doctor 3 off call.

### Schedule under Snapshot Isolation / PostgreSQL REPEATABLE READ

**A1 — Session A**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS active_doctors
FROM lab_doctor_duty
WHERE department_id = 10
  AND on_call = TRUE;
```

A reads `2`.

**B1 — Session B**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS active_doctors
FROM lab_doctor_duty
WHERE department_id = 10
  AND on_call = TRUE;
```

B also reads `2`.

**A2 — A takes doctor 1 off call**

```sql
UPDATE lab_doctor_duty
SET on_call = FALSE
WHERE doctor_id = 1;
```

**B2 — B takes doctor 2 off call**

```sql
UPDATE lab_doctor_duty
SET on_call = FALSE
WHERE doctor_id = 2;
```

The two UPDATE statements affect different rows. Under PostgreSQL `REPEATABLE READ`, both transactions can commit because there is no write-write conflict on the same row:

```sql
-- Session A
COMMIT;

-- Session B
COMMIT;
```

The final state can have 0 doctors on call, violating the invariant. This is write skew.

### SERIALIZABLE Variant

Reset the duty table. Run the same schedule with `SERIALIZABLE` for both sessions. PostgreSQL SSI can allow one transaction to commit and abort the other with a serialization failure. Record which session commits and which receives the error; the victim order can vary.

If the DBMS uses locking serializability, a transaction may block or deadlock rather than returning the same error type. The expected business-level outcome is that a state with 0 on-call doctors must not be committed.

## 13. Experiment 7: Lock Wait on the Same Row

**Goal:** observe one transaction holding a write lock while another transaction must wait.

Initial state: account 1 has balance 1000.00.

**A1 — Session A**

```sql
BEGIN;

UPDATE lab_account
SET balance = balance + 100.00
WHERE account_id = 1;

-- Keep transaction open, do not commit yet.
```

**B1 — Session B**

```sql
BEGIN;

UPDATE lab_account
SET balance = balance + 200.00
WHERE account_id = 1;
```

B typically enters the `BLOCKED` state while A continues holding the conflicting lock.

**A2 — Session A**

```sql
COMMIT;
```

Once A commits, B can proceed. **B2 — Session B**:

```sql
COMMIT;
```

The final state must be `balance = 1300.00`. Record the time B started waiting and when B resumed. If B does not wait, check whether both sessions are actually connected to the same database, targeting the same row, and that transaction A is still open.

## 14. Experiment 8: Deadlock via Reverse Update Ordering

**Goal:** create a wait cycle across two account rows.

Initial state: account 1 and account 2 both have balance 1000.00.

**A1 — Session A locks row 1**

```sql
BEGIN;
UPDATE lab_account
SET balance = balance + 10
WHERE account_id = 1;
```

**B1 — Session B locks row 2**

```sql
BEGIN;
UPDATE lab_account
SET balance = balance + 20
WHERE account_id = 2;
```

**A2 — Session A requests row 2**

```sql
UPDATE lab_account
SET balance = balance + 10
WHERE account_id = 2;
```

A must wait on B.

**B2 — Session B requests row 1**

```sql
UPDATE lab_account
SET balance = balance + 20
WHERE account_id = 1;
```

At this point, the DBMS can detect the deadlock and abort one transaction. Record which session was chosen as the victim and its error code. The surviving session can proceed once locks are released; if it does not continue automatically, inspect its transaction state and terminate it cleanly.

### Expected Outcome

- One transaction becomes the deadlock victim and is rolled back.
- The surviving transaction can commit both of its updates.
- Do not assume both A and B commit.
- The final state depends on which transaction was aborted; inspect the actual values and cross-check against the deadlock log.

After the exercise, reset accounts 1 and 2 to 1000.00 before running the next exercise. Do not re-run one side while the other side's transaction is still open.

## 15. Experiment 9: Unique-Key Conflict When Two Sessions Create the Same Key

**Goal:** verify that a unique constraint acts as the final guard for the same business key.

Use `lab_inventory.sku`, which currently contains `SKU-101` and `SKU-102`. Pick a non-existent SKU such as `SKU-NEW`.

**A1 — Session A**

```sql
BEGIN;
INSERT INTO lab_inventory
    (product_id, sku, product_name, stock, version)
VALUES
    (201, 'SKU-NEW', 'New Product A', 3, 0);
-- Do not commit yet.
```

**B1 — Session B**

```sql
BEGIN;
INSERT INTO lab_inventory
    (product_id, sku, product_name, stock, version)
VALUES
    (202, 'SKU-NEW', 'New Product B', 4, 0);
```

B may wait on A's outcome because both contend on the same unique key. If A commits, B receives a unique violation. If A rolls back, B can insert successfully.

To observe the first branch:

```sql
-- Session A
COMMIT;
```

After B receives the error, roll back transaction B if required by the DBMS:

```sql
-- Session B
ROLLBACK;
```

The final state must have exactly one `SKU-NEW` row, specifically product 201 if A committed. There must never be two rows with the same SKU.

## 16. Recording Results in a Standardized Template

Each experiment should have a brief log record. Example:

```text
Experiment ID:
DBMS / version:
Storage engine:
Isolation A:
Isolation B:
Autocommit:
Initial fixture/reset time:

Initial state:
  account 1 balance/version:
  account 2 balance/version:
  inventory 101 stock/version:
  customer 7 OPEN order count:
  department 10 active doctor count:

Interleaving:
  A1:
  B1:
  A2:
  B2:
  A commit/rollback:
  B commit/rollback:

Observed behavior:
  blocked session:
  SQL error / SQLSTATE:
  affected rows:
  values read by each session:

Final state:
  exact rows/values:
  invariant satisfied? yes/no

Conclusion:
  expected result:
  actual result:
  explanation:
```

Record both the expected result and the actual result. If they differ, first verify the reset, isolation level, autocommit setting, and step ordering; do not jump to concluding that the DBMS violates its isolation semantics.

## 17. Mistakes That Make Experiments Non-Reproducible

| Preparation mistake | Consequence | Prevention |
|---|---|---|
| Not resetting data before an exercise | Results depend on the previous run | Use fixed fixtures and verification queries for S0 |
| Sharing one connection for A and B | Does not create two independent transactions as intended | Open two separate sessions/connections |
| Autocommit accidentally enabled | UPDATE commits immediately without holding locks across later steps | Use explicit transactions and check client settings |
| Running all of Session A before Session B | Fails to create the intended interleaving | Execute step-by-step according to the A1/B1/A2/B2 schedule |
| Not recording isolation levels | Difficult to explain dirty reads/phantoms/write skew | Set isolation explicitly at the start of the transaction |
| Using current timestamps or random data | Results vary across runs | Use fixed IDs and timestamps |
| Not distinguishing blocked vs. errored statements | Misinterprets a lock wait as a deadlock | Record statement state and error codes |
| Not rolling back after an error | Session may remain in an aborted transaction state | Roll back before resetting or starting a new exercise |
| Using one expected result for every DBMS | Misses isolation/engine differences | Record DBMS, version, and actual semantics |
| Checking only the final state | Misses values read by a session while transactions were uncommitted | Record each SELECT output and commit timestamp |

## 18. Resetting and Cleanup After an Experiment

After each exercise:

1. Explicitly commit or roll back both sessions.
2. If a transaction encountered a deadlock or serialization failure, check its transaction state and roll back if still needed.
3. Verify that no sessions remain holding transactions on the lab tables.
4. Run queries to confirm the final outcome before resetting so evidence is preserved.
5. Run the reset script in an administrative session.
6. Re-run the initial state SELECT queries and confirm they match the standard fixture.

When using SQL Server, you may need `SET XACT_ABORT` or `XACT_STATE()` handling in some scripts to clean up transactions after errors. In PostgreSQL, after a statement error inside a transaction, the transaction usually enters an aborted state until `ROLLBACK` or rolling back to a savepoint. In MySQL, some errors roll back only the statement while others can affect the whole transaction; check the transaction state according to the specific error type.

Do not use `DROP DATABASE` or delete data outside the lab schema to reset. It is best to run exercises in a dedicated database or dedicated schema for experimentation.

## 19. Summary of Expected Outcomes

The table below provides a quick check for final states or phenomena to observe:

| Experiment | Initial state | Main schedule | Expected outcome |
|---|---|---|---|
| Dirty read | Account 1 = 1000 | A writes 700 uncommitted; B reads at RU; A rolls back | Only DBMSs supporting RU may let B see 700; final DB remains 1000 |
| Lost update | Account 1 = 1000 | A/B both read; A writes 1100; B writes 1200 | Final 1200, whereas applying both additions should yield 1300 |
| Atomic increment | Account 1 = 1000 | A adds 100; B adds 200 | Final 1300 |
| Optimistic version | Balance 1000, version 0 | A updates version 0 to 1; B still uses version 0 | A affected rows 1; B affected rows 0; final 1100/version 1 |
| Non-repeatable read | Account 1 = 1000 | A reads; B updates 1250 and commits; A re-reads | Under RC may see 1000 then 1250; RR snapshot typically sees 1000 both times |
| Phantom | Customer 7 has 2 OPEN orders | A counts; B inserts OPEN; A counts again | RC may see 2 then 3; higher levels depend on DBMS/isolation |
| Write skew | Department 10 has 2 on-call doctors | A/B both count 2; each turns off a different doctor | Snapshot isolation may let both commit leaving 0; serializable must prevent non-serializable state |
| Lock wait | Account 1 = 1000 | A updates and holds transaction; B updates same row | B waits; after A commits, B proceeds; final 1300 |
| Deadlock | Account 1/2 both 1000 | A locks 1 then requests 2; B locks 2 then requests 1 | DBMS picks a victim; cannot assume both commit |
| Unique conflict | SKU-NEW does not exist | A inserts uncommitted; B inserts same SKU | If A commits, B cannot create another row with the same SKU |

Outcomes marked "may" should be recorded alongside the specific DBMS and isolation level. They describe the semantics to verify, not a guarantee that every product shares the exact same blocking schedule or error codes.

## 20. Extending the Dataset for New Experiments

When adding an exercise, add only the minimal data needed to expose the target condition:

- If a single-row conflict is needed, just one shared ID updated by two sessions suffices.
- If a deadlock is needed, at least two resources and two transactions acquiring them in opposite order are required.
- If a phantom is needed, a predicate able to admit new rows and an inserted row satisfying that predicate are required.
- If write skew is needed, at least two rows participating in one invariant with each transaction writing a different row are required.
- If a unique conflict is needed, a non-existent unique key and two INSERTs of the same value are required.
- If range/gap locks are needed, data with values bracketing an empty gap is needed to pinpoint the protected index range.

Avoid adding many unrelated rows because they make queries and execution plans harder to predict. When an exercise needs to demonstrate index effects, create a dedicated fixture variant with/without the index and record the execution plan; do not alter indexes mid-exercise without resetting and documenting the configuration.

A reproducible experiment design always starts from a known state S0, runs two sessions along a specific schedule, and ends at a verifiable state S1. By recording the values read by each session, the statements each session ran, the affected row counts, commit/rollback outcomes, and the final state, learners can distinguish genuine concurrency control phenomena from data-preparation errors or out-of-order execution.
