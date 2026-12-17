# Atomicity Through a Money Transfer Example

## Learning Objectives

After this lesson, learners can:

1. Explain **Atomicity** in database transactions and the **all-or-nothing** principle.
2. Analyze the risks when a business operation consists of multiple statements executed and committed individually.
3. Use `BEGIN`, `COMMIT`, and `ROLLBACK` to group multiple changes into a single transaction.
4. Design a money transfer example that validates accounts, balance, valid amount, and transfer history; understand why failure at any step must cancel all changes.
5. Distinguish Atomicity from Consistency, Isolation, and Durability in the ACID model.
6. Recognize the limits of database transactions regarding concurrent access and external side effects such as sending emails, calling APIs, or transferring funds via a payment provider.

This lesson belongs to the **Transactions** chapter in module `DATABASE_FUNDAMENTALS`. Transactions are the foundation for performing multi-step operations on related data. Atomicity helps the system avoid partial states, such as debiting the source account without crediting the destination account.

SQL examples in this lesson use **PostgreSQL**. The transaction concept exists across many relational DBMSs, though error handling, locking, and procedural syntax may differ among DBMSs.

## 1. One Business Operation Can Involve Multiple Changes

Suppose account A has 1,000,000 VND and account B has 500,000 VND. A customer wants to transfer 100,000 VND from A to B.

This business operation must at minimum perform:

1. Verify that both the source and destination accounts exist.
2. Verify that the transfer amount is valid and the source account has sufficient balance.
3. Deduct 100,000 VND from A.
4. Add 100,000 VND to B.
5. Record the transfer history.

If all steps succeed, the final balances are:

| Account | Before Transaction | Change | After Transaction |
| --- | ---: | ---: | ---: |
| A | 1,000,000.00 | -100,000.00 | 900,000.00 |
| B | 500,000.00 | +100,000.00 | 600,000.00 |
| **Total** | **1,500,000.00** | **0.00** | **1,500,000.00** |

If the system only debits A and hits an error before crediting B, money disappears from the total balance. If it credits B without debiting A, the system creates money out of thin air. Both are invalid states for the money transfer business operation.

**Atomicity** solves this problem: changes belonging to the same transaction are treated as **one unit of work**. Either all changes are confirmed, or the entire transaction's changes are rolled back.

## 2. Definition of Atomicity

**Atomicity** is the property requiring a transaction to execute under the principle:

> **Either all operations of the transaction succeed together and are confirmed, or none of the transaction's operations are retained as part of the committed outcome.**

For a money transfer:

- If debiting A, crediting B, and recording history all succeed, the transaction can `COMMIT`.
- If any step fails before confirmation, the DBMS cancels the transaction's changes via `ROLLBACK`.

```mermaid
flowchart TD
    A["Start transaction"] --> B["Debit account A"]
    B --> C{"Debit step valid?"}
    C -->|No| R["ROLLBACK<br/>Cancel all changes"]
    C -->|Yes| D["Credit account B"]
    D --> E{"Credit succeeded?"}
    E -->|No| R
    E -->|Yes| F["Record transfer history"]
    F --> G{"History recorded?"}
    G -->|No| R
    G -->|Yes| H["COMMIT<br/>Confirm all changes"]
```

Atomicity does not mean every individual statement is a complete business transaction. It means a **transaction boundary** groups statements that must travel together into one unit.

### 2.1. Atomicity Does Not Mean "Every Statement Always Succeeds"

A transaction can fail because:

- The source account does not exist.
- The destination account does not exist.
- Balance is insufficient.
- Amount is zero or negative.
- Foreign key, primary key, or `CHECK` constraint violation occurs.
- Connection loss, system failure, or transaction abort occurs.

Atomicity does not force the DBMS to turn an invalid transaction into a valid one. It guarantees that **incomplete changes are not saved as a committed result**.

## 3. Situating Atomicity Within the ACID Model

A relational transaction is typically described by four **ACID** properties:

| Property | Meaning | Verification Question in Money Transfer |
| --- | --- | --- |
| **Atomicity** | All or nothing. | If B cannot be credited, is A's debit cancelled? |
| **Consistency** | A valid transaction moves data from a constraint-satisfying state to another constraint-satisfying state. | Can balances go negative? Do accounts exist? Is the amount valid? |
| **Isolation** | Concurrent transactions do not observe or create intermediate states violating the guaranteed isolation level. | Can two concurrent withdrawals spend beyond the balance? |
| **Durability** | After the transaction is confirmed successfully, the outcome is durably stored per DBMS guarantees. | After receiving `COMMIT` confirmation, is data recovered after a crash under configured guarantees? |

The four properties are related but **do not replace each other**. This lesson focuses on Atomicity; issues of concurrent execution schedules and isolation levels require separate analysis.

## 4. Preparing the Accounts and Transfer History Tables

Let's create two tables:

- `tai_khoan`: stores the current balance of each account.
- `chuyen_tien`: stores each recorded money transfer transaction.

### 4.1. Creating Structure and Constraints

```sql
-- PostgreSQL: run in a dedicated practice database/schema.
CREATE TABLE tai_khoan (
    ma_tk VARCHAR(20) PRIMARY KEY,
    chu_tai_khoan TEXT NOT NULL,
    so_du NUMERIC(18, 2) NOT NULL
        CHECK (so_du >= 0)
);

CREATE TABLE chuyen_tien (
    ma_giao_dich BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_tk_nguon VARCHAR(20) NOT NULL
        REFERENCES tai_khoan(ma_tk),
    ma_tk_dich VARCHAR(20) NOT NULL
        REFERENCES tai_khoan(ma_tk),
    so_tien NUMERIC(18, 2) NOT NULL
        CHECK (so_tien > 0),
    thoi_diem TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ma_tk_nguon <> ma_tk_dich)
);
```

Explanation:

- `PRIMARY KEY (ma_tk)` ensures account codes are unique identifiers.
- `so_du NOT NULL CHECK (so_du >= 0)` prevents storing negative balances in the table.
- Two `FOREIGN KEY` constraints ensure history only references existing accounts.
- `CHECK (so_tien > 0)` forbids recording transfers with zero or negative amounts.
- `CHECK (ma_tk_nguon <> ma_tk_dich)` prevents transferring money from an account to itself in this example.

These constraints complement checks inside the transaction. `CHECK (so_du >= 0)` does not automatically verify whether the balance is sufficient for a specific transfer; the update statement must still include business conditions.

### 4.2. Loading Initial Data

```sql
INSERT INTO tai_khoan (ma_tk, chu_tai_khoan, so_du) VALUES
    ('TK01', 'Nguyễn An', 1000000.00),
    ('TK02', 'Trần Bình',  500000.00);

SELECT ma_tk, chu_tai_khoan, so_du
FROM tai_khoan
ORDER BY ma_tk;
```

Initial output:

| ma_tk | chu_tai_khoan | so_du |
| --- | --- | ---: |
| TK01 | Nguyễn An | 1,000,000.00 |
| TK02 | Trần Bình | 500,000.00 |

## 5. What Happens Without Using a Single Transaction?

Suppose the application sends two independent statements:

```sql
-- Illustrates the risk when each statement is auto-committed separately.
UPDATE tai_khoan
SET so_du = so_du - 100000
WHERE ma_tk = 'TK01';

UPDATE tai_khoan
SET so_du = so_du + 100000
WHERE ma_tk = 'TK02';
```

If **autocommit** mode is enabled, each independent statement can be committed immediately upon succeeding:

1. The first statement debits TK01 and is committed.
2. If TK02 does not exist, the second `UPDATE` usually just returns `UPDATE 0` — without raising an SQL error automatically. It could also encounter another execution or constraint error.
3. If the application fails to check the affected row count or handle errors properly, the debit in the first statement remains committed individually; there is no shared transaction left to cancel it automatically.

The result can be funds deducted from the source without reaching the destination account. This is a **transaction boundary design error**.

Autocommit is a convenient mode for single statements. It has no way of knowing that two `UPDATE` statements belong to the same money transfer operation.

## 6. Using BEGIN, COMMIT, and ROLLBACK

Basic control commands:

| Command | Meaning |
| --- | --- |
| `BEGIN` or `START TRANSACTION` | Starts an explicit transaction. |
| `COMMIT` | Confirms all changes of the transaction. |
| `ROLLBACK` | Cancels all uncommitted changes of the transaction. |
| `SAVEPOINT ten_diem` | Marks a point inside the transaction to allow partial rollback. |
| `ROLLBACK TO SAVEPOINT ten_diem` | Cancels changes after the savepoint while keeping earlier changes in the transaction. |

### 6.1. Illustrating a Money Transfer in One Transaction

```sql
BEGIN;

UPDATE tai_khoan
SET so_du = so_du - 100000.00
WHERE ma_tk = 'TK01'
  AND so_du >= 100000.00;

-- Verify the statement above updated exactly 1 row.
-- If not 1 row, must ROLLBACK and stop the operation.

UPDATE tai_khoan
SET so_du = so_du + 100000.00
WHERE ma_tk = 'TK02';

-- Verify the statement above also updated exactly 1 row.
-- If not 1 row, must ROLLBACK and stop the operation.

INSERT INTO chuyen_tien (ma_tk_nguon, ma_tk_dich, so_tien)
VALUES ('TK01', 'TK02', 100000.00);

COMMIT;
```

**This is an illustrative workflow skeleton**, in which the application or SQL operator must verify the affected row count after each `UPDATE`. Do not skip the two checks and unconditionally run `COMMIT`:

- If updating TK01 yields `UPDATE 0`, the account does not exist or balance is insufficient; do not proceed to credit TK02.
- If updating TK02 yields `UPDATE 0`, do not retain the debit on TK01.
- If inserting history violates a foreign key or other constraint, the transaction must not be partially confirmed either.

In PostgreSQL, when a statement inside an explicit transaction hits an error, the transaction enters an error state; subsequent statements generally cannot proceed until `ROLLBACK` or rolling back to a valid savepoint.

### 6.2. Outcome After a Successful COMMIT

If every step affected exactly one row and `COMMIT` succeeded:

| Account | Balance Before | Balance After |
| --- | ---: | ---: |
| TK01 | 1,000,000.00 | 900,000.00 |
| TK02 | 500,000.00 | 600,000.00 |

The `chuyen_tien` table gains one record:

| ma_tk_nguon | ma_tk_dich | so_tien |
| --- | --- | ---: |
| TK01 | TK02 | 100,000.00 |

All three changes — debiting source, crediting destination, and recording history — are confirmed as **one unit**.

### 6.3. On Error, Perform ROLLBACK

Suppose the transaction debited TK01 but could not update TK02. If the error is detected before `COMMIT`, abort the transaction:

```sql
ROLLBACK;

SELECT ma_tk, so_du
FROM tai_khoan
ORDER BY ma_tk;
```

Uncommitted changes in the transaction are cancelled; balances return to the state before `BEGIN`. Do not think of `ROLLBACK` as manually adding back the amount using a formula. The DBMS uses its transaction management and recovery mechanisms to restore the transaction's data state.

**Attention:** Do not run `ROLLBACK` after a successful `COMMIT` expecting to undo the old transaction. Once confirmed, adjustments require creating **a new compensating transaction** according to business rules with a full audit trail.

## 7. Writing a Transfer Operation With Automatic Checks

In the previous section, checking `UPDATE 1` was left to the application. If forgotten, the program might execute the next step even though the preceding statement updated zero rows.

PostgreSQL allows using a **PL/pgSQL function** to bundle the steps and proactively raise an error when conditions are not met. When a function call fails, changes made by that function call are rolled back along with the calling statement.

### 7.1. Creating the Transfer Function

```sql
CREATE OR REPLACE FUNCTION chuyen_tien(
    p_tk_nguon VARCHAR(20),
    p_tk_dich  VARCHAR(20),
    p_so_tien  NUMERIC(18, 2)
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
    v_so_hang_khoa INTEGER;
    v_so_hang_cap_nhat INTEGER;
BEGIN
    -- 1. Validate inputs.
    IF p_tk_nguon IS NULL OR p_tk_dich IS NULL THEN
        RAISE EXCEPTION 'Source and destination accounts are required';
    END IF;

    IF p_tk_nguon = p_tk_dich THEN
        RAISE EXCEPTION 'Cannot transfer money to the same source account';
    END IF;

    IF p_so_tien IS NULL OR p_so_tien <= 0 THEN
        RAISE EXCEPTION 'Transfer amount must be greater than 0';
    END IF;

    -- 2. Lock both accounts in consistent code order to reduce
    --    deadlock risk when two transactions transfer in opposite directions.
    PERFORM ma_tk
    FROM tai_khoan
    WHERE ma_tk IN (p_tk_nguon, p_tk_dich)
    ORDER BY ma_tk
    FOR UPDATE;

    GET DIAGNOSTICS v_so_hang_khoa = ROW_COUNT;

    IF v_so_hang_khoa <> 2 THEN
        RAISE EXCEPTION 'Could not find both source and destination accounts';
    END IF;

    -- 3. Debit only if current balance is sufficient.
    UPDATE tai_khoan
    SET so_du = so_du - p_so_tien
    WHERE ma_tk = p_tk_nguon
      AND so_du >= p_so_tien;

    GET DIAGNOSTICS v_so_hang_cap_nhat = ROW_COUNT;

    IF v_so_hang_cap_nhat <> 1 THEN
        RAISE EXCEPTION 'Insufficient balance or unable to debit source account';
    END IF;

    -- 4. Credit the destination account.
    UPDATE tai_khoan
    SET so_du = so_du + p_so_tien
    WHERE ma_tk = p_tk_dich;

    GET DIAGNOSTICS v_so_hang_cap_nhat = ROW_COUNT;

    IF v_so_hang_cap_nhat <> 1 THEN
        RAISE EXCEPTION 'Unable to credit destination account';
    END IF;

    -- 5. Record history. If this step errors, the entire function call aborts.
    INSERT INTO chuyen_tien (ma_tk_nguon, ma_tk_dich, so_tien)
    VALUES (p_tk_nguon, p_tk_dich, p_so_tien);
END;
$$;
```

Key points:

- The function checks for a positive amount and distinct account codes.
- `SELECT ... FOR UPDATE` locks the relevant account rows for the duration of the transaction, preventing two transactions from modifying those rows concurrently without coordination.
- `ORDER BY ma_tk` acquires locks in a uniform order to **reduce deadlock probability** during reverse-direction transfers. The DBMS can still detect deadlocks in other complex interactions; applications need a strategy to retry transactions aborted due to deadlock.
- The debit `UPDATE` still checks `so_du >= p_so_tien`; this condition acts as an additional safeguard.
- `GET DIAGNOSTICS ... ROW_COUNT` verifies the exact number of locked/updated rows. If not exactly one row per operation, the function raises an error.
- The history record is inside the same function call. If `INSERT` fails, the balance changes are not retained as a committed result either.

### 7.2. Calling the Function in a Transaction

```sql
BEGIN;

SELECT chuyen_tien('TK01', 'TK02', 100000.00);

COMMIT;
```

If the call succeeds, inspect:

```sql
SELECT ma_tk, so_du
FROM tai_khoan
ORDER BY ma_tk;

SELECT ma_giao_dich, ma_tk_nguon, ma_tk_dich, so_tien, thoi_diem
FROM chuyen_tien
ORDER BY ma_giao_dich;
```

In PostgreSQL, if `SELECT chuyen_tien(...)` is run **outside an explicit transaction**, the function call statement itself still executes inside the statement's implicit transaction when autocommit is on. Therefore, changes inside a single function call are also committed or rolled back with that statement. Use an explicit `BEGIN` when you need to group additional business operations into the same transaction unit.

### 7.3. Testing the Insufficient Balance Case

With TK01 initially holding 1,000,000 VND, attempt to transfer 2,000,000 VND:

```sql
BEGIN;

SELECT chuyen_tien('TK01', 'TK02', 2000000.00);

-- The function call raises an error due to insufficient balance.
-- The current transaction is in an error state in PostgreSQL.
ROLLBACK;
```

Expected outcome:

- The function rejects the transfer before crediting the receiver account.
- The transaction is rolled back (`ROLLBACK`).
- Balances of TK01, TK02, and the transfer history remain unchanged by the failed call.

If an error occurs inside the function call, PostgreSQL marks the explicit transaction as failed. You must `ROLLBACK`; do not ignore the error and attempt to `COMMIT` earlier changes.

## 8. SAVEPOINT: Partial Rollback When Business Rules Allow

Atomicity is typically presented for the whole transaction: `COMMIT` or `ROLLBACK`. SQL also provides **savepoints** to mark a point to roll back to within a transaction.

Example:

```sql
BEGIN;

UPDATE tai_khoan
SET so_du = so_du - 10000
WHERE ma_tk = 'TK01';

SAVEPOINT sau_khi_ghi_no;

-- A subsequent optional operation that might fail.
UPDATE tai_khoan
SET so_du = so_du + 10000
WHERE ma_tk = 'TK02';

-- If changes after the savepoint need to be cancelled:
ROLLBACK TO SAVEPOINT sau_khi_ghi_no;

-- Could continue another execution path if business rules permit.
ROLLBACK;
```

This example only illustrates syntax. **Do not use savepoints to turn a failed money transfer into a successful transaction** by keeping the debit. For a money transfer, if crediting the receiver fails, business rules require cancelling the debit as well; therefore, you must `ROLLBACK` the entire transaction.

Savepoints are appropriate when a business process has optional steps whose failure **does not invalidate the correctness of the main work**, and that rule is clearly defined. They do not replace designing proper transaction boundaries.

## 9. What Does Atomicity Protect, and What Does It Not Protect Automatically?

### 9.1. Protecting Against Partial Update States

In a money transfer, Atomicity guarantees:

- Never keeping only TK01's debit if the transaction did not complete.
- Never keeping only TK02's credit if the rest of the transaction failed.
- Never persisting a history record as a completed outcome if the associated balance changes were cancelled.
- Never keeping a subset of changes from a transaction that executed `ROLLBACK`.

This is the core property enabling multiple operations across multiple rows and tables to be treated as **one business unit**.

### 9.2. Atomicity Does Not Replace Consistency

If an atomic transaction writes a negative amount into a column lacking a constraint, the DBMS can still confirm **a business-invalid result** if the statement is permitted to execute.

For instance, `CHECK (so_du >= 0)` and `CHECK (so_tien > 0)` help preserve certain invariants. The application still needs to validate account eligibility, transfer limits, freeze statuses, fees, and business policies.

**Atomic does not mean valid.** It only guarantees that all changes in the transaction unit are kept together or cancelled together.

### 9.3. Atomicity Does Not Replace Isolation

Suppose TK01 has 1,000,000 VND. Two concurrent transactions both want to transfer 800,000 VND:

- If both read the balance of 1,000,000 before writing and lack proper locking or checks, the application could compute based on stale state.
- Atomicity alone does not guarantee that two transactions together will not violate balance rules.

In the function example in Section 7, `FOR UPDATE` locks both account rows during processing and `UPDATE ... WHERE so_du >= p_so_tien` evaluates the condition against the updated data. These are **concurrency and isolation** measures complementing Atomicity.

If multiple transactions lock accounts in different orders, a **deadlock** can occur. PostgreSQL detects and aborts one transaction to break the wait cycle; the application should handle the error appropriately and retry the entire unit of work when safe.

### 9.4. Atomicity Does Not Replace Durability

A successful `COMMIT` means the DBMS confirms the transaction according to the configuration's durability guarantee. **Durability** focuses on ensuring confirmed results survive crashes and recovery.

Atomicity focuses on the **completeness of a single transaction**; Durability focuses on the **persistent survival of committed results**. The two properties are related but address different questions.

## 10. Database Transactions Do Not Automatically Undo External Side Effects

Suppose after debiting and crediting, the application calls an SMS service. If the SMS was already sent and the database transaction subsequently executes `ROLLBACK`, the DBMS **cannot recall the sent message**.

Similarly, standard SQL transactions cannot automatically undo:

- Sent emails.
- HTTP requests already processed by an external service.
- Transfer orders already confirmed by a payment provider.
- Files already written to an independent storage system.

Therefore, systems often need **processing order and coordination mechanisms**:

1. Record the data changes and an event to be sent in an **outbox table** within the same transaction.
2. `COMMIT` the transaction.
3. Another process reads committed events and sends notifications or data externally.
4. Record delivery results with appropriate retry and deduplication mechanisms.

This is the **transactional outbox** idea at a high level. It synchronizes persisting data with recording the intent to emit an event within the same transaction boundary; external delivery still requires handling duplicates, failures, and idempotency.

**Do not send SMS/emails first and assume SQL `ROLLBACK` can recall those effects.**

## 11. Atomicity Under Errors and Failures

### 11.1. Statement Error Before COMMIT

If a statement violates `CHECK`, `FOREIGN KEY`, `PRIMARY KEY`, or encounters another execution error in a PostgreSQL transaction, the transaction can enter an error state. The caller must abort the transaction or roll back to an appropriate savepoint; it cannot continue as if the failed statement never happened.

### 11.2. Application Loses Connection During COMMIT

A trickier situation: the application sends `COMMIT` but the connection drops before receiving a response. The application may **not know for sure** whether the server committed or not. You must not immediately resend the transfer as a brand-new transaction, as there is a risk of transferring twice if the first attempt succeeded.

Financial systems typically require a **unique request ID / idempotency key**, a transaction request table, and a way to query status so a retried request does not create duplicate transactions. This is an application-layer design complementing Atomicity.

### 11.3. Server Crash Recovery

DBMSs use transaction logs and recovery mechanisms (such as write-ahead logging in PostgreSQL) to restore a consistent state after a crash:

- Uncommitted transactions are not kept as completed transactions.
- Committed transactions are recovered according to durability commitments and system configuration.

Recovery details depend on the DBMS, storage configuration, and backup/replication architecture. Do not equate **having transactions** with having a complete backup, disaster recovery, and high-availability strategy.

## 12. Common Mistakes When Using Transactions

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Running each `UPDATE` with separate autocommit. | Half of the business operation can be confirmed. | Place related steps inside the same transaction. |
| Always running `COMMIT` even when `UPDATE` affects 0 rows. | May credit the receiver even though the sender was not debited. | Check updated row count; abort all changes on failure. |
| Checking balance with `SELECT` and updating without concurrency control. | Values can change between checking and writing. | Use locks, conditional updates, and appropriate isolation levels. |
| Thinking `ROLLBACK` can reverse a successful `COMMIT`. | Causes misunderstanding of transaction state. | Create a new compensating transaction with an audit trail. |
| Sending email/SMS before data is confirmed. | Notifications may report success even when DB rolled back. | Emit events after commit, using outbox when reliable coordination is needed. |
| Ignoring deadlock/serialization errors. | Transactions are aborted and the application may lose operations. | Catch errors and retry the entire transaction when appropriate. |
| Updating only the new balance without business history. | Difficult to reconcile and audit. | Record the transaction ledger within the same atomic boundary. |
| Splitting one operation into multiple transactions without compensation design. | System can stop in an intermediate state between transactions. | Define proper business boundaries or design saga/compensation when splitting is mandatory. |

## 13. Process for Designing an Atomic Transaction

When tackling a multi-step business operation, follow this sequence:

### Step 1 — Identify the Business Unit

Explicitly list which outcomes must coexist. For money transfer, that is **debit source + credit destination + record history**.

### Step 2 — Identify Input Preconditions

Verify:

- Source and destination accounts exist.
- Both accounts are distinct.
- Amount is greater than 0.
- Balance is sufficient and accounts are permitted to transact.

### Step 3 — Identify Data Invariants

For example:

- Non-negative balance.
- Unique account codes.
- History references only valid accounts.
- Transaction amount must be positive.

Express invariants with `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` where appropriate; more complex rules must be enforced in transaction or business logic.

### Step 4 — Choose Update Ordering and Concurrency Control

Determine which resources to lock, the lock acquisition order, and update conditions. Consider deadlocks, retries, and appropriate isolation levels.

### Step 5 — Place BEGIN and COMMIT at the Right Boundaries

Group operations that must succeed together. If any mandatory step errors, `ROLLBACK` the entire transaction.

### Step 6 — Record History and Handle External Side Effects

Write the transaction ledger inside the same atomic boundary. Notifications or external integrations should follow recoverable patterns, such as an outbox.

### Step 7 — Verify Outcomes After Commit

Reconcile source/destination balances, history records, amounts, and request IDs. For operations that may be resent, include deduplication mechanisms.

## 14. Self-Check Exercises

**Question 1.** A money transfer transaction consists of debiting A, crediting B, and recording history. If recording history fails before `COMMIT`, what is the right outcome under Atomicity?

*Suggested Answer:* The entire transaction is aborted, including both A's debit and B's credit. Updated balances must not be kept without the history required by business rules.

**Question 2.** Why do two `UPDATE` statements running independently under autocommit fail to guarantee atomicity for a money transfer?

*Suggested Answer:* Each statement can be committed individually. If the second statement fails, the first has already committed and is not automatically cancelled.

**Question 3.** What are the roles of `BEGIN` and `COMMIT`?

*Suggested Answer:* `BEGIN` opens an explicit transaction boundary; `COMMIT` confirms the transaction's changes as a single outcome.

**Question 4.** Can `ROLLBACK` undo a previously `COMMIT`ted transaction?

*Suggested Answer:* No. Adjusting a committed result requires creating a new compensating transaction.

**Question 5.** Does `CHECK (so_du >= 0)` automatically guarantee an account has enough funds for every transfer?

*Suggested Answer:* It prevents storing a negative balance, but the transfer operation still needs debit conditions and concurrency control to verify sufficient funds.

**Question 6.** Does Atomicity mean the same thing as Isolation?

*Suggested Answer:* No. Atomicity ensures all-or-nothing for a single transaction; Isolation coordinates interactions among concurrently executing transactions.

**Question 7.** Why can't a database `ROLLBACK` recall an SMS that already succeeded?

*Suggested Answer:* Sending an SMS is an external side effect outside the DBMS transaction; `ROLLBACK` only undoes changes within the database transaction's scope.

**Question 8.** If the application loses connection right after sending `COMMIT`, why shouldn't it resend the transfer request as a brand-new transaction?

*Suggested Answer:* It cannot be sure whether the server committed or not; resending could transfer money twice. A unique request key and status lookup / idempotency mechanism are needed.

**Question 9.** What problem can two opposite-direction transfer transactions encounter when locking two accounts?

*Suggested Answer:* Deadlock can occur if each transaction holds one lock and waits for the other. Locking in a uniform order reduces the risk; retry handling is still needed when the DBMS aborts a transaction due to deadlock.

**Question 10.** Why should the transfer history record be written in the same transaction as the balance updates?

*Suggested Answer:* To avoid changed balances lacking history, or history claiming a transfer happened when balances did not change. Both parts must be committed or cancelled together.

## Summary

**Atomicity** ensures a transaction executes according to the **all-or-nothing** principle. For a money transfer, the debit, credit, and history record must be confirmed together; if a mandatory step fails, all uncommitted changes must be cancelled.

To implement it, define accurate business boundaries, use `BEGIN`/`COMMIT`/`ROLLBACK`, check updated row counts, and declare appropriate constraints. Atomicity does not replace business validation, concurrent transaction isolation, post-commit durability, or coordination mechanisms with external services. Understanding this scope clearly enables developers to build reliable multi-step operations and avoid saving incomplete states in the database.
