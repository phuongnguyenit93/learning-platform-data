# Transaction Boundaries and the Atomic Meaning of Change Groups in SQL

In real-world systems, a single business operation may need to modify **multiple rows and multiple tables**. A money transfer must simultaneously decrease the sender's balance and increase the receiver's balance. Creating an order may simultaneously create the order header, insert line items, deduct inventory, and write a log entry. If only one step succeeds and another step fails, the database can end up in a state that **does not accurately reflect the business operation**.

An **SQL transaction** is the boundary that allows a group of changes to be processed as a single unit. The **atomicity** property means: for changes within **the same transaction-supporting transaction**, after the transaction finishes successfully or is aborted, those changes **are confirmed together or rolled back together**. There is no state where "only half of the change group" is committed.

Desired example:

~~~text
Transfer 250 from An's account to Binh's account

Before:
  An     1000
  Binh    400
  Total  1400

Within a transaction:
  Step 1: An   -250
  Step 2: Binh +250
  Step 3: Write transfer log

If all steps are valid:
  COMMIT
  An      750
  Binh    650
  Total  1400

If any step fails:
  ROLLBACK
  An     1000
  Binh    400
  Total  1400
~~~

Conversely, if each step commits on its own, the operation might deduct 250 from An without increasing Binh's balance. **That is an error of splitting the transaction boundary incorrectly**, not an error of addition or subtraction.

This lesson belongs to the **SQL Transactions** chapter of the **Database SQL** module. The primary examples use **PostgreSQL**, focusing on transaction boundaries, `BEGIN`/`COMMIT`/`ROLLBACK`, multi-table operations, the difference between atomicity and business correctness, nested-like control with savepoints, Java/JDBC applications, and limitations when multiple connections or external systems are involved.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **transaction boundary**: where a transaction starts, where it ends, and which statements belong together inside it.
2. Distinguish between **a single SQL statement**, **a transaction**, and **a business operation**; know when the three scopes overlap or differ.
3. Write and read `BEGIN`, `COMMIT`, and `ROLLBACK` in PostgreSQL.
4. Understand why autocommit can cause related changes to be committed separately.
5. Design a money transfer / order creation group of operations according to the **all-or-nothing** principle.
6. Recognize that **a statement executing without error** yet returning **0 affected rows** can still be a business failure requiring an explicit rollback.
7. Explain the role of foreign keys, CHECK, UNIQUE, request codes, and update conditions in preserving correctness.
8. Use `SAVEPOINT`/`ROLLBACK TO SAVEPOINT` to undo part of a transaction while still understanding that **only the outermost COMMIT** confirms the change group.
9. Distinguish **atomicity**, **consistency**, **isolation**, and **durability**; avoid confusing transactions with authorization mechanisms or sending emails/payments outside the database.
10. Design JDBC transactions using **the same Connection**, check affected row counts, and handle errors properly.
11. Know what to check when porting SQL across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.

## 2. What Is a "Transaction Boundary"?

A transaction boundary consists of a **starting point**, **the operations belonging to the same group**, and an **ending point**:

~~~text
          Transaction Boundary
    ┌───────────────────────────────┐
    │ BEGIN                         │
    │                               │
    │ UPDATE table A                │
    │ INSERT table B                │
    │ UPDATE table C                │
    │                               │
    │ COMMIT or ROLLBACK            │
    └───────────────────────────────┘
~~~

- **`BEGIN`** explicitly starts a transaction in PostgreSQL.
- Subsequent statements execute **within the same transaction of the current connection** until the transaction ends.
- **`COMMIT`** requests confirmation of the transaction's changes.
- **`ROLLBACK`** discards uncommitted changes belonging to the transaction.
- After COMMIT/ROLLBACK, subsequent statements begin a new transaction according to the session/driver mode.

A transaction can also be opened and closed implicitly depending on how the DBMS or client manages it, especially when **autocommit** is enabled.

### 2.1. Simple Example

~~~sql
BEGIN;

UPDATE tai_khoan
SET so_du = so_du - 250
WHERE id = 1;

UPDATE tai_khoan
SET so_du = so_du + 250
WHERE id = 2;

COMMIT;
~~~

`tai_khoan` in this conceptual example is an illustrative table name. Section 5 will create the `tx_tai_khoan` table with hands-on data and add conditions to prevent over-deducting the balance.

Both UPDATE statements lie between BEGIN and COMMIT, so they belong to **one transaction**. If ROLLBACK is issued before COMMIT, both unconfirmed changes are undone.

### 2.2. A Single Statement Is Not Necessarily a Multi-Step Transaction

A single INSERT statement can create multiple rows:

~~~sql
INSERT INTO bang_mau (ma, ten)
VALUES
    ('A', 'Alpha'),
    ('B', 'Beta');
~~~

This command is only **one statement**. On transactional tables and compliant DBMSs, a statement has its own statement-level atomicity; if one row violates a constraint and causes the entire statement to fail, typically half of the statement's rows are not committed.

However, when you write three separate statements and each statement autocommits, they are **not in the same multi-step transaction**:

~~~text
INSERT parent table  → separate commit
INSERT child lines   → separate commit
UPDATE inventory     → separate commit
~~~

Therefore, the atomicity of an individual statement **does not replace** a transaction spanning a multi-statement business operation.

### 2.3. A Transaction Is a Storage Scope; a Business Operation Is a Semantic Scope

An "order creation" business operation may include:

- Writing the order header record.
- Writing the order line items.
- Deducting inventory.
- Writing a change log.
- Sending a confirmation email.
- Calling a payment service.

Changes within **the same database transaction** are managed under the DBMS's ACID guarantees. However, sending an email or calling a payment API belongs to **external systems**, and will not automatically be rolled back just because the database transaction is aborted.

Therefore, do not assume that "because I have BEGIN/COMMIT, everything in this Java method is atomic." We must identify **which resources actually participate in the transaction**.

## 3. ACID and the Atomicity Focus

A transaction is commonly described by four ACID properties:

| Property | Core Question | Money Transfer Example |
|---|---|---|
| **Atomicity** | Do the changes commit together or roll back together? | Avoid deducting from An while forgetting to credit Binh |
| **Consistency** | How are constraints and invariants protected? | Disallow negative balances via CHECK; the business total must be verified |
| **Isolation** | How do concurrent transactions observe and affect one another? | Two competing transfers on the same account |
| **Durability** | After a successful commit, how does the DBMS guarantee persistence? | A committed transaction does not vanish when the session ends normally |

**Atomicity is not synonymous with Consistency.** The database can commit **two wrong UPDATE statements** if they are valid SQL and satisfy constraints. For example:

~~~sql
BEGIN;

UPDATE tai_khoan SET so_du = so_du - 250 WHERE id = 1;
UPDATE tai_khoan SET so_du = so_du + 200 WHERE id = 2;

COMMIT;
~~~

The two UPDATEs can be committed together—meaning **atomic**—yet the discrepancy of 50 between the debited amount and the credited amount violates the transfer rule. A transaction does not inherently know that a transfer must balance unless you program and constrain it properly.

Similarly, a transaction can commit the right amount into **the wrong recipient account** if the wrong ID is used while all constraints still pass. **Atomicity protects the change group**, not the business validity by itself.

### 3.1. What Does Atomicity Apply To?

On PostgreSQL with standard transactional tables, a transaction can encompass:

- INSERT, UPDATE, and DELETE across multiple tables.
- Relational changes managed by the DBMS.
- Certain DDL operations permitted by PostgreSQL inside a transaction.
- Changes performed by triggers running within the applicable transaction.

However, you should not assume the following are automatically and completely undone solely by ROLLBACK:

- Sequence values already allocated via `nextval` or identity columns.
- Emails already sent or push notifications already dispatched.
- Files written outside the database.
- Calls to payment gateways or external APIs.
- Effects on a connection, database, or engine outside the same transaction.

Exceptions and details depend on the DBMS, object type, and system architecture.

## 4. Autocommit: Why Multiple Statements Can Become Multiple Transactions

In many SQL clients and JDBC drivers, **autocommit** mode typically causes each successful statement to be confirmed in its own boundary unless a transaction is explicitly opened.

Dangerous example:

~~~text
autocommit = ON

UPDATE An -250      → statement succeeds, committed
UPDATE Binh +250    → connection error occurs, not executed

Result: only An is debited.
~~~

The database did not break atomicity: **there were two separate transactions**. The bug lies in the application setting boundaries that do not match the business operation.

### 4.1. BEGIN Groups Statements Together

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 250
WHERE id = 1;

UPDATE tx_tai_khoan
SET so_du = so_du + 250
WHERE id = 2;

COMMIT;
~~~

In PostgreSQL, BEGIN creates an explicit transaction, so intermediate statements are not committed independently. If one step fails and you ROLLBACK, earlier changes in the transaction are also discarded.

**Note:** this example snippet does not yet check the balance or affected row counts; the hands-on section will add the conditions needed for proper business logic.

### 4.2. When Does a Transaction End?

There are several situations:

- The client sends `COMMIT` or `ROLLBACK`.
- A transaction-management framework finishes the execution block.
- A connection closes abnormally while an uncommitted transaction is still open: PostgreSQL discards the unconfirmed changes of that transaction.
- A statement error causes PostgreSQL to mark the open transaction as aborted; it must be rolled back or recovered via a savepoint before proceeding.

Do not rely on disconnecting to substitute for `ROLLBACK`. If the network drops right as `COMMIT` is sent, **the application may not know for sure whether COMMIT succeeded**; that is the problem of handling indeterminate outcomes and safe retries.

### 4.3. SQL Clients May Manage Transactions in Their Own Way

A database GUI/client may provide **Auto-commit**, **Commit**, and **Rollback** buttons, or wrap scripts in a transaction automatically. Therefore, when practicing:

1. Check whether the client is using autocommit or manual commit.
2. Avoid mixing a client-managed open transaction with another `BEGIN` unless you understand the behavior.
3. Observe how the client handles errors.
4. Run examples in a test database, avoiding production tables.

In PostgreSQL, issuing `BEGIN` when a transaction is already open **does not create an independent nested transaction inside it**; PostgreSQL may merely warn that a transaction is already in progress. For internal rollback points, use **SAVEPOINT**.

## 5. Preparing the PostgreSQL Hands-On Dataset

The examples create three accounts, a transaction movement log, products, and orders. All tables use the `tx_` prefix and are **TEMP TABLE**s to scope them to the practice connection session.

**Run these in a test database on the same PostgreSQL connection.** If you open another connection, these TEMP tables will not appear there. After creating the data, the write examples instruct you to use ROLLBACK to preserve the baseline dataset.

### 5.1. Accounts Table

~~~sql
CREATE TEMP TABLE tx_tai_khoan (
    id INTEGER PRIMARY KEY,
    chu_tai_khoan TEXT NOT NULL,
    so_du NUMERIC(14,2) NOT NULL CHECK (so_du >= 0),
    trang_thai TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (trang_thai IN ('ACTIVE', 'BLOCKED'))
);

INSERT INTO tx_tai_khoan
    (id, chu_tai_khoan, so_du, trang_thai)
VALUES
    (1, 'An',   1000.00, 'ACTIVE'),
    (2, 'Binh',  400.00, 'ACTIVE'),
    (3, 'Chi',   150.00, 'ACTIVE');
~~~

Initial total balance:

\[
1000 + 400 + 150 = 1550
\]

`CHECK (so_du >= 0)` prevents a row from being written with a negative balance. However, it **does not prevent** a transaction from transferring money to the wrong account or writing an incorrect log if all values still satisfy CHECK.

### 5.2. Balance Movement Log Table

~~~sql
CREATE TEMP TABLE tx_bien_dong (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_giao_dich TEXT NOT NULL,
    tai_khoan_id INTEGER NOT NULL
        REFERENCES tx_tai_khoan(id),
    loai TEXT NOT NULL
        CHECK (loai IN ('DEBIT', 'CREDIT')),
    so_tien NUMERIC(14,2) NOT NULL
        CHECK (so_tien > 0),
    ghi_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (ma_giao_dich, tai_khoan_id, loai)
);
~~~

Each transfer in the examples will record:

- One `DEBIT` row for the sender account.
- One `CREDIT` row for the receiver account.

`id` is a surrogate auto-generated key; `ma_giao_dich` identifies a single transfer. The three-column UNIQUE constraint prevents recording duplicate movements of the same type for the same account within the same transaction code, yet **is not enough on its own to prove the entire transaction balances**.

### 5.3. Transfer Request Table

~~~sql
CREATE TEMP TABLE tx_chuyen_tien (
    ma_giao_dich TEXT PRIMARY KEY,
    tai_khoan_gui INTEGER NOT NULL
        REFERENCES tx_tai_khoan(id),
    tai_khoan_nhan INTEGER NOT NULL
        REFERENCES tx_tai_khoan(id),
    so_tien NUMERIC(14,2) NOT NULL CHECK (so_tien > 0),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (tai_khoan_gui <> tai_khoan_nhan)
);
~~~

A unique `ma_giao_dich` helps identify a request on retry, but a real system must also verify **whether a duplicate-code request has the same payload**, whether the previous transaction finished, and whether the old result needs to be returned.

### 5.4. Inventory and Orders Tables

~~~sql
CREATE TEMP TABLE tx_san_pham (
    id INTEGER PRIMARY KEY,
    ten TEXT NOT NULL,
    ton_kho INTEGER NOT NULL CHECK (ton_kho >= 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0)
);

INSERT INTO tx_san_pham
    (id, ten, ton_kho, don_gia)
VALUES
    (10, 'SQL Book', 10, 100.00),
    (20, 'Pen',       4,  20.00);

CREATE TEMP TABLE tx_don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_don TEXT NOT NULL UNIQUE,
    khach_hang TEXT NOT NULL,
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TEMP TABLE tx_dong_don (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    don_hang_id BIGINT NOT NULL
        REFERENCES tx_don_hang(id),
    san_pham_id INTEGER NOT NULL
        REFERENCES tx_san_pham(id),
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0),
    UNIQUE (don_hang_id, san_pham_id)
);
~~~

Model:

~~~text
tx_tai_khoan (1) ─── (N) tx_bien_dong
        │
        └── tx_chuyen_tien (sender / receiver accounts)

tx_don_hang (1) ─── (N) tx_dong_don (N) ─── (1) tx_san_pham
                                               │
                                               └── ton_kho
~~~

Temporary tables make practicing safe, but they do not make transactions "fake." UPDATE, INSERT, and DELETE statements inside a transaction still modify real session data until COMMIT or ROLLBACK.

### 5.5. Baseline State for Reference

~~~sql
SELECT id, chu_tai_khoan, so_du, trang_thai
FROM tx_tai_khoan
ORDER BY id;

SELECT id, ten, ton_kho
FROM tx_san_pham
ORDER BY id;

SELECT COUNT(*) AS so_don FROM tx_don_hang;
SELECT COUNT(*) AS so_bien_dong FROM tx_bien_dong;
~~~

Expected state:

| Account | Balance |
|---|---:|
| An (1) | 1000.00 |
| Binh (2) | 400.00 |
| Chi (3) | 150.00 |

Stock for SQL Book is 10, and Pen is 4. There are no orders or movement rows yet.

## 6. BEGIN, COMMIT, and ROLLBACK Step by Step

### 6.1. Start, Update, Read Inside the Transaction, Then Roll Back

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 100
WHERE id = 1;

SELECT id, chu_tai_khoan, so_du
FROM tx_tai_khoan
WHERE id = 1;

ROLLBACK;

SELECT id, chu_tai_khoan, so_du
FROM tx_tai_khoan
WHERE id = 1;
~~~

Timeline within the same connection:

| Point in Time | An's Balance |
|---|---:|
| Before BEGIN | 1000 |
| After UPDATE, before ROLLBACK | 900 |
| After ROLLBACK | 1000 |

Within a transaction, your connection can **read changes made by that very transaction** even before committing. This is crucial behavior: a `SELECT` after an UPDATE on the same connection does not mean the row is visible to others.

### 6.2. When Using COMMIT Instead of ROLLBACK

If you replace `ROLLBACK` with `COMMIT` in the example above, the balance of 900 is confirmed. Yet that operation only deducted money from An; it can be **business-incorrect** even though COMMIT succeeded.

In this lesson, you should use ROLLBACK in mechanism-demonstration exercises so subsequent sections continue to have the baseline data.

### 6.3. ROLLBACK Does Not Reverse a Prior Commit

~~~text
BEGIN → UPDATE → COMMIT → ROLLBACK
~~~

After `COMMIT`, the old transaction has ended. A later `ROLLBACK` **cannot undo** the committed updates of that transaction.

To fix committed data, you need a valid compensating action or a data restore per backup/recovery policy—you cannot issue a rollback "back to an already closed transaction."

## 7. Money Transfer: A Group of Changes That Must Share One Transaction

Requirement: transfer **250.00** from An (ID 1) to Binh (ID 2), while recording the transfer request and two movement rows.

### 7.1. Define the Invariants Upfront

For the basic example:

- Both sender and receiver accounts **must exist**.
- The two accounts must be distinct.
- Both must be ACTIVE.
- The amount must be **greater than 0**.
- An's balance must be **sufficient**.
- The deduction on An and the addition on Binh must be **the exact same amount**.
- One request row and two log rows must be recorded.
- All operations either **confirm together** or **leave no changes**.

CHECK and FOREIGN KEY constraints enforce some of these rules; the rest require SQL/application logic.

### 7.2. Sample Multi-Statement Transaction

~~~sql
BEGIN;

-- 1. Create the request code; duplicates will hit UNIQUE.
INSERT INTO tx_chuyen_tien
    (ma_giao_dich, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('CT-DEMO-01', 1, 2, 250.00);

-- 2. Debit the sender if ACTIVE and balance is sufficient.
UPDATE tx_tai_khoan
SET so_du = so_du - 250.00
WHERE id = 1
  AND trang_thai = 'ACTIVE'
  AND so_du >= 250.00
RETURNING id, so_du;

-- 3. Credit the receiver if ACTIVE.
UPDATE tx_tai_khoan
SET so_du = so_du + 250.00
WHERE id = 2
  AND trang_thai = 'ACTIVE'
RETURNING id, so_du;

-- 4. Record both movements.
INSERT INTO tx_bien_dong
    (ma_giao_dich, tai_khoan_id, loai, so_tien)
VALUES
    ('CT-DEMO-01', 1, 'DEBIT', 250.00),
    ('CT-DEMO-01', 2, 'CREDIT', 250.00)
RETURNING id, ma_giao_dich, tai_khoan_id, loai, so_tien;

-- 5. Only COMMIT after verifying both UPDATEs affected
--    exactly one row, INSERT wrote both rows,
--    and all business conditions hold.
--    Since this is a simulation exercise, roll back:
ROLLBACK;
~~~

**Important:** this is a script illustrating the sequence with valid numbers on sample data, **not an SQL procedure that automatically aborts when an UPDATE returns 0 rows**. In a real system, the application or stored procedure must check the updated row count before allowing the next step and COMMIT.

### 7.3. Expected Result Before ROLLBACK

If the dataset is unmodified:

- INSERT request: 1 row.
- UPDATE An: 1 row, balance 750.
- UPDATE Binh: 1 row, balance 650.
- INSERT log: 2 rows, one DEBIT and one CREDIT.
- Total balance across all three accounts remains **1550** (Chi stays 150).

Verification queries can be placed before ROLLBACK:

~~~sql
SELECT id, chu_tai_khoan, so_du
FROM tx_tai_khoan
ORDER BY id;

SELECT ma_giao_dich, tai_khoan_id, loai, so_tien
FROM tx_bien_dong
WHERE ma_giao_dich = 'CT-DEMO-01'
ORDER BY tai_khoan_id;
~~~

After ROLLBACK, balances return to 1000 and 400; the `tx_chuyen_tien` and `tx_bien_dong` rows created inside the transaction also disappear. However, the sequence for `tx_bien_dong.id` may have consumed a few numbers and **does not roll back allocated values**.

### 7.4. Why Should the Transaction Cover the Log as Well?

If only the two UPDATEs are inside the transaction while the log is written after COMMIT in another statement, a state can occur where the money moved without a complete history record. Conversely, writing the log before transferring and committing separately can create history entries with no corresponding transfer.

When the log is relational data that must stay consistent with balances, include it in **the same transaction**. If the log is an event sent to an external system, a dedicated event-delivery pattern (such as transactional outbox) is needed, which is discussed later.

## 8. Unmet Conditions Do Not Automatically Error: UPDATE Returning 0 Rows

This is the most commonly overlooked pitfall when using transactions.

Suppose An has only **1000**, yet the application requests a transfer of **2000**. Conditional UPDATE:

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 2000.00
WHERE id = 1
  AND so_du >= 2000.00
RETURNING id, so_du;

ROLLBACK;
~~~

Result: **0 rows updated**, because `so_du >= 2000` is FALSE. PostgreSQL does not raise an error: an UPDATE matching 0 rows is still a valid command.

### 8.1. Risk of Partial Commit If 0 Rows Are Ignored

Broken flow:

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 2000.00
WHERE id = 1 AND so_du >= 2000.00;
-- 0 rows, no SQL error.

UPDATE tx_tai_khoan
SET so_du = so_du + 2000.00
WHERE id = 2;
-- 1 row, Binh is credited 2000.

COMMIT;
-- Database can commit, even though the transfer logic is wrong.
~~~

**Do not run this broken snippet on data you want to keep.** It demonstrates: **atomicity only guarantees that changes actually performed in the transaction commit or roll back together; it does not manufacture changes that were skipped**.

In the broken flow, the debit statement **modified no rows**, while the credit statement modified one row. COMMIT confirms all existing changes—meaning only crediting Binh 2000.

### 8.2. Proper Handling

After a conditional UPDATE, check:

~~~text
Sender debit row count = 1?
    No  → ROLLBACK and report insufficient funds / invalid ID.
    Yes → continue.

Receiver credit row count = 1?
    No  → ROLLBACK and report invalid receiver account.
    Yes → write log, verify row counts, COMMIT.
~~~

In a JDBC application, `executeUpdate()` returns the affected row count per API/driver semantics, or PostgreSQL `RETURNING` identifies the specific rows. In PL/pgSQL, `GET DIAGNOSTICS ... = ROW_COUNT` or `FOUND` can be used as appropriate.

### 8.3. CHECK Constraints Can Block Negative Balances, but Are Not Enough

If you write:

~~~sql
UPDATE tx_tai_khoan
SET so_du = so_du - 2000.00
WHERE id = 1;
~~~

with the sample data, CHECK `so_du >= 0` will reject a negative balance. However, relying solely on a CHECK error to verify "sufficient funds" is not a complete design. The `WHERE so_du >= so_tien` condition expresses clear intent; CHECK serves as a database-level safety net.

Likewise, CHECK does not ensure the receiver account is credited the exact right amount. Complete constraints and business logic are required.

## 9. How Does a Statement Error Affect a PostgreSQL Transaction?

Inside a PostgreSQL transaction, when a statement raises a normal SQL error without a savepoint handling it, the transaction is marked **aborted**. Subsequent statements will not execute normally until ROLLBACK.

### 9.1. Example Intentionally Violating CHECK

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 100.00
WHERE id = 1;

-- Violates CHECK while An has 900.
UPDATE tx_tai_khoan
SET so_du = -1
WHERE id = 2;

-- The transaction is now in an error state.
-- PostgreSQL requires ending it with ROLLBACK:
ROLLBACK;
~~~

Because the second statement attempts to write a negative balance, PostgreSQL raises a CHECK constraint error. On ROLLBACK, the earlier -100 change to An is also undone.

### 9.2. SQL Errors vs. 0 Rows

Comparison:

| Scenario | Necessarily raises a PostgreSQL error? | Business Decision |
|---|---|---|
| UPDATE matches 0 rows | No | Usually must check and roll back if exactly 1 is required |
| UPDATE matches 1 row, valid values | No | Can proceed if the target is met |
| INSERT violates FOREIGN KEY | Yes | Transaction must roll back or handle via savepoint |
| UPDATE violates CHECK | Yes | Transaction must roll back or handle via savepoint |
| INSERT duplicates UNIQUE | Yes, if no conflict branch exists | Decide on retry/idempotency |
| Syntax error in SQL command | Yes | Fix bug, end the aborted transaction |

Therefore, the application must handle **two layers of failure**:

1. Technical failures: exceptions, constraint violations, deadlocks, timeouts.
2. Business failures: 0 rows, wrong row counts, missing accounts, disallowed status, unbalanced amounts.

### 9.3. Explicit ROLLBACK Is Needed After an Error

If you run:

~~~sql
BEGIN;
UPDATE ...;
INSERT ...;   -- error
SELECT ...;   -- may receive a transaction-aborted error
COMMIT;       -- cannot commit successfully as a valid transaction
~~~

the standard recovery is `ROLLBACK` and starting a new transaction. Do not continue executing business steps as if the failed INSERT never happened.

In a Java program, use a `try/catch` block to call rollback when a statement or business check fails.

## 10. Creating an Order and Deducting Inventory: Boundaries Across Multiple Tables

Business operation: customer An buys **2 SQL Books**, requiring:

1. Creating the parent order.
2. Creating the order line item.
3. Deducting 2 units from SQL Book inventory.
4. Committing only if all three steps succeed.

### 10.1. Why Must All Three Operations Be in the Same Transaction?

If you create the order + line item and commit without deducting inventory, you can oversell available stock. If you deduct inventory first and order creation fails, stock disappears with no corresponding order.

Proper boundary:

~~~text
BEGIN
    ├── INSERT tx_don_hang
    ├── INSERT tx_dong_don
    ├── UPDATE tx_san_pham.ton_kho
    ├── verify row counts / business conditions
    └── COMMIT or ROLLBACK
~~~

### 10.2. Creating Parent and Child Line Using RETURNING in One Statement

PostgreSQL can pass the newly generated order ID via a data-modifying CTE:

~~~sql
BEGIN;

WITH don_moi AS (
    INSERT INTO tx_don_hang (ma_don, khach_hang)
    VALUES ('DON-DEMO-01', 'An')
    RETURNING id
)
INSERT INTO tx_dong_don
    (don_hang_id, san_pham_id, so_luong, don_gia)
SELECT
    d.id,
    sp.id,
    2,
    sp.don_gia
FROM don_moi AS d
JOIN tx_san_pham AS sp
    ON sp.id = 10
RETURNING
    don_hang_id,
    san_pham_id,
    so_luong,
    don_gia;

-- Verify the INSERT returned exactly one child row before continuing.

UPDATE tx_san_pham
SET ton_kho = ton_kho - 2
WHERE id = 10
  AND ton_kho >= 2
RETURNING id, ton_kho;

-- Only if both the child INSERT and stock UPDATE affect exactly one row
-- and all business conditions hold does the application COMMIT.
-- This example rolls back to preserve the test data:
ROLLBACK;
~~~

On the initial dataset, after the temporary UPDATE, SQL Book stock drops from **10 to 8**. After ROLLBACK, the new order and line item vanish; SQL Book stock returns to 10.

### 10.3. What If the Inventory UPDATE Returns 0 Rows?

The condition:

~~~sql
WHERE id = 10 AND ton_kho >= 2
~~~

can return 0 rows if the product does not exist, changed status, or lacks sufficient stock. SQL does not necessarily raise an error. **You must not COMMIT the order and line item when inventory deduction fails** if the business rules require immediate stock allocation.

This is another example of why a transaction **alone is not enough**: the application must inspect the UPDATE row count and roll back when unmet.

### 10.4. Deducting Relative to Current Stock, Not Based on an Old SELECT

Unsafe approach:

~~~text
SELECT ton_kho = 10
Application computes: 10 - 2 = 8
UPDATE tx_san_pham SET ton_kho = 8 WHERE id = 10
~~~

If another transaction also deducts stock in between, writing `8` based on a stale read can overwrite the other transaction's update.

Better approach for a simple deduction:

~~~sql
UPDATE tx_san_pham
SET ton_kho = ton_kho - 2
WHERE id = 10
  AND ton_kho >= 2
RETURNING ton_kho;
~~~

This is a conditional relative update. PostgreSQL uses row locks and evaluates conditions under the appropriate MVCC/isolation rules, helping prevent many lost-update scenarios when concurrent transactions deduct stock. Still, lock waits, deadlocks, serialization errors, and other system invariants must be handled.

### 10.5. Pricing and Line Quantities Are Also Business Logic

A transaction can commit an order with **wrong prices** or **missing product lines** if the application does not validate them. Thus, before COMMIT, verify:

- Exactly one order was created.
- All expected lines and quantities from the request were created.
- Product IDs match.
- Exact quantities were deducted from inventory.
- Stored prices reflect approved pricing rules.
- No UNIQUE/FK/CHECK or authorization violations occurred.

Atomicity ensures the steps are confirmed together; ensuring **it is the right set of steps** is the responsibility of business logic.

## 11. One Statement vs. Many: Boundaries Are Not Defined by Line Count

There are different ways to structure operations:

### 11.1. A Single Statement

~~~sql
UPDATE tx_tai_khoan
SET so_du = so_du + 100
WHERE id = 2;
~~~

This is one statement affecting one row. When only a single simple change is needed, the DBMS's implicit transaction is usually sufficient.

### 11.2. Multiple Statements in One Transaction

~~~sql
BEGIN;
UPDATE ...;
INSERT ...;
DELETE ...;
COMMIT;
~~~

All three statements are confirmed together if the transaction completes. This is the pattern for a business operation involving related writes.

### 11.3. Multiple Statements Across Three Commits

~~~text
BEGIN → UPDATE A → COMMIT
BEGIN → INSERT B → COMMIT
BEGIN → UPDATE C → COMMIT
~~~

There are three transactions, not one. If step C fails, changes A and B that were already committed **are not undone by C's ROLLBACK**.

### 11.4. An Oversized Transaction Is Not Always Good Either

Conversely, you should not bundle a multi-hour batch job, UI waiting for user input, and multiple external API calls into a single massive DB transaction.

Transactions hold resources, row versions, locks, and memory depending on the DBMS. An overly long transaction can increase lock contention, bloat, WAL pressure, or deadlock risk.

**A good boundary** is typically the smallest scope required to maintain the invariants that need atomicity, rather than an entire business workflow from opening a screen to sending notifications.

## 12. SAVEPOINT: Partial Undo, Not an Independent Transaction

PostgreSQL does not support independent nested transactions simply by writing multiple `BEGIN` statements. When you need an internal **rollback point** inside a transaction, use `SAVEPOINT`.

### 12.1. Savepoint Example

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du + 50
WHERE id = 3;
-- Chi: 150 → 200.

SAVEPOINT truoc_thu_nghiem;

UPDATE tx_tai_khoan
SET so_du = so_du + 70
WHERE id = 3;
-- Chi: 200 → 270.

ROLLBACK TO SAVEPOINT truoc_thu_nghiem;
-- Chi reverts to 200 within the transaction.

SELECT id, so_du
FROM tx_tai_khoan
WHERE id = 3;

-- Observation exercise only:
ROLLBACK;
~~~

Progression:

| Step | Chi's Balance Seen on Connection |
|---|---:|
| Initial | 150 |
| After UPDATE +50 | 200 |
| After SAVEPOINT and UPDATE +70 | 270 |
| After ROLLBACK TO SAVEPOINT | 200 |
| After outermost ROLLBACK | 150 |

### 12.2. RELEASE SAVEPOINT Is Not COMMIT

~~~sql
BEGIN;
SAVEPOINT sp1;
UPDATE tx_tai_khoan SET so_du = so_du + 10 WHERE id = 3;
RELEASE SAVEPOINT sp1;
ROLLBACK;
~~~

After `RELEASE SAVEPOINT`, the +10 change is **not independently committed**. When the outermost transaction executes `ROLLBACK`, that change is still discarded.

`RELEASE SAVEPOINT` only destroys the rollback marker; **COMMIT of the outermost transaction** is what confirms the remaining changes.

### 12.3. When Is Partial Rollback Reasonable?

For instance, when importing data containing optional supplemental rows where one optional row can be skipped while the overall operation remains valid. You can place a SAVEPOINT before the optional step and roll back to it on error.

However, if the business rule requires **transferring the full 250 from An to Binh**, you must not roll back the credit to Binh and commit the debit to An. Savepoints **must not be used to break invariants** required by the business.

### 12.4. Handling SQL Errors with SAVEPOINT

In PostgreSQL, when a statement fails inside a transaction, you can roll back to a savepoint created before the failing statement:

~~~sql
BEGIN;

SAVEPOINT truoc_lenh;

-- Attempt a statement that might fail.
UPDATE tx_tai_khoan
SET so_du = -10
WHERE id = 1;
-- CHECK fails.

ROLLBACK TO SAVEPOINT truoc_lenh;

-- After rolling back to the savepoint, the transaction can continue
-- with other valid operations.

ROLLBACK;
~~~

This snippet intentionally triggers a CHECK failure. If your SQL client halts scripts on the first error, you may need to execute `ROLLBACK TO SAVEPOINT` separately on the same connection. For business operations that must succeed as a whole, you should typically ROLLBACK the entire transaction rather than ignoring errors.

## 13. Transaction Scope Is Bound to a Connection

In most applications accessing an RDBMS via JDBC, a transaction belongs to **a single connection/session** and does not automatically propagate to another connection.

### 13.1. Two Connections Do Not Mean One Transaction

~~~text
Connection A:
    BEGIN
    UPDATE An -250        (uncommitted)

Connection B:
    UPDATE Binh +250
    COMMIT                (committed separately)

Connection A:
    ROLLBACK

Result:
    An remains unchanged.
    Binh already received +250.
~~~

If connection B can execute an independent update, the operation on B is not rolled back alongside A. Even though both connections connect to the same PostgreSQL database, they are still **two separate transactions**.

### 13.2. You Cannot "Append Statements" to an Already COMMITted Transaction

After COMMIT, the old transaction closes. If the application subsequently calls another repository without a wrapping transaction, that repository cannot extend the old transaction.

This is why in layered Java systems, the **business service layer** is typically where the transaction boundary is placed, while repositories execute SQL within that context.

### 13.3. Sharing a Connection Is Not Enough If Auto-Commit Is On

If you use the same connection with `autoCommit = true` and do not disable it or open a transaction via the API, statements can still commit individually.

Necessary conditions are:

1. Same connection / properly contextualized transaction manager.
2. An explicit transaction boundary spanning the statements.
3. Checking the result of each step.
4. Committing or rolling back at the right time.

## 14. JDBC: Multi-Step Transaction on a Single Connection

Java 17+ example using the PostgreSQL JDBC driver. The method demonstrates transferring 250 from a sender account to a receiver account, recording the transfer header and two movements, all within one transaction.

To avoid conflicting transaction boundaries, the method below assumes **it is allowed to manage the Connection's transaction** and that the Connection starts in auto-commit mode. In applications using Spring/JTA/a transaction manager, let the transaction manager control transactions instead of toggling auto-commit inside a framework-managed transaction.

### 14.1. Transfer Method

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferService {

    private TransferService() {}

    public static void transfer(
            Connection conn,
            String transferCode,
            int senderId,
            int receiverId,
            BigDecimal amount
    ) throws SQLException {

        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be greater than 0"
            );
        }
        if (senderId == receiverId) {
            throw new IllegalArgumentException(
                "Sender account must differ from receiver account"
            );
        }

        boolean oldAutoCommit = conn.getAutoCommit();
        if (!oldAutoCommit) {
            throw new IllegalStateException(
                "Connection already has an externally managed transaction"
            );
        }

        conn.setAutoCommit(false);

        try {
            insertTransfer(
                conn, transferCode, senderId, receiverId, amount
            );

            int debitRows = updateBalance(
                conn, senderId, amount.negate(), amount
            );
            if (debitRows != 1) {
                throw new SQLException(
                    "Failed to debit exactly one sender account"
                );
            }

            int creditRows = updateBalance(
                conn, receiverId, amount, null
            );
            if (creditRows != 1) {
                throw new SQLException(
                    "Failed to credit exactly one receiver account"
                );
            }

            insertMovement(
                conn, transferCode, senderId, "DEBIT", amount
            );
            insertMovement(
                conn, transferCode, receiverId, "CREDIT", amount
            );

            conn.commit();

        } catch (SQLException | RuntimeException ex) {
            try {
                conn.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;

        } finally {
            conn.setAutoCommit(oldAutoCommit);
        }
    }

    private static void insertTransfer(
            Connection conn,
            String code,
            int senderId,
            int receiverId,
            BigDecimal amount
    ) throws SQLException {

        String sql = """
            INSERT INTO tx_chuyen_tien
                (ma_giao_dich, tai_khoan_gui, tai_khoan_nhan, so_tien)
            VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, code);
            ps.setInt(2, senderId);
            ps.setInt(3, receiverId);
            ps.setBigDecimal(4, amount);

            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                    "Failed to insert transfer request"
                );
            }
        }
    }

    private static int updateBalance(
            Connection conn,
            int accountId,
            BigDecimal delta,
            BigDecimal minimumBalance
    ) throws SQLException {

        String sql = """
            UPDATE tx_tai_khoan
            SET so_du = so_du + ?
            WHERE id = ?
              AND trang_thai = 'ACTIVE'
              AND (? IS NULL OR so_du >= ?)
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setBigDecimal(1, delta);
            ps.setInt(2, accountId);
            ps.setBigDecimal(3, minimumBalance);
            ps.setBigDecimal(4, minimumBalance);
            return ps.executeUpdate();
        }
    }

    private static void insertMovement(
            Connection conn,
            String code,
            int accountId,
            String type,
            BigDecimal amount
    ) throws SQLException {

        String sql = """
            INSERT INTO tx_bien_dong
                (ma_giao_dich, tai_khoan_id, loai, so_tien)
            VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, code);
            ps.setInt(2, accountId);
            ps.setString(3, type);
            ps.setBigDecimal(4, amount);

            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                    "Failed to insert balance movement"
                );
            }
        }
    }
}
~~~

### 14.2. Why Does the Code Use BigDecimal?

Monetary amounts should avoid `double` when decimal precision is required. In the PostgreSQL example, `NUMERIC(14,2)` and Java `BigDecimal` are suitable for passing monetary amounts without relying on binary floating-point approximations.

However, a real system must also define rules for **currency units, decimal places, rounding, and value limits**; choosing BigDecimal alone is not enough.

### 14.3. Why Does the UPDATE Condition Have `(? IS NULL OR so_du >= ?)`?

The `updateBalance` method is used for two cases:

- Debit: `delta = -amount` and `minimumBalance = amount`. The condition checks sufficient balance.
- Credit: `delta = amount` and `minimumBalance = null`. No sufficient-balance check is needed.

Both calls require exactly **1 updated row**. If the account is BLOCKED, does not exist, or has insufficient funds during debit, the UPDATE returns 0 rows and the application throws an exception to trigger rollback.

With PostgreSQL SQL, in some situations where a NULL parameter is bound without an explicit type, the `? IS NULL` form may cause the driver to require type metadata. To avoid that dependency in production code, you can use **two separate UPDATE statements**—one with `so_du >= ?` for debiting and one without that condition for crediting—or use `setNull(..., Types.NUMERIC)` or an explicit cast when nullable parameters are truly needed. This lesson emphasizes transaction boundaries and does not mandate merging both updates into one SQL statement.

### 14.4. Why Catch Both SQLException and RuntimeException?

JDBC calls can throw `SQLException`; application logic can throw `RuntimeException` during processing. If an error occurs before COMMIT, the method must attempt a ROLLBACK so it does not leave an open transaction.

The example uses `ex.addSuppressed(rollbackError)` to preserve any rollback failure alongside the original exception. The `finally` block attempts to restore auto-commit mode; if the connection is broken, the connection pool layer must also evict/close the connection appropriately.

### 14.5. Minimal Pattern for Understanding JDBC Transactions

If you do not need the full example yet, remember the core structure:

~~~java
boolean oldAutoCommit = conn.getAutoCommit();
conn.setAutoCommit(false);

try {
    // INSERT / UPDATE / DELETE on the same conn.
    // Verify row counts and business conditions.
    conn.commit();
} catch (SQLException | RuntimeException ex) {
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
} finally {
    conn.setAutoCommit(oldAutoCommit);
}
~~~

This is the control pattern for **a method that owns the transaction**. If the connection is already inside an externally managed transaction, do not call COMMIT or ROLLBACK yourself. With frameworks, prefer the framework's transaction manager.

## 15. Transactions with Spring: Boundaries at the Service Layer

In a Spring application, you will commonly see:

~~~java
@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final InventoryRepository inventoryRepository;

    public OrderService(
            OrderRepository orderRepository,
            InventoryRepository inventoryRepository
    ) {
        this.orderRepository = orderRepository;
        this.inventoryRepository = inventoryRepository;
    }

    @Transactional
    public long placeOrder(OrderRequest request) {
        long orderId = orderRepository.insertOrder(request);

        for (OrderLineRequest line : request.lines()) {
            orderRepository.insertLine(orderId, line);

            int changed = inventoryRepository.decreaseIfEnough(
                line.productId(), line.quantity()
            );

            if (changed != 1) {
                throw new IllegalStateException(
                    "Insufficient stock or product does not exist"
                );
            }
        }

        return orderId;
    }
}
~~~

This is a **conceptual pattern**, not a runnable program with complete classes, imports, and configuration. Key points:

- `@Transactional` defines a transaction boundary corresponding to the configured Spring transaction manager.
- Repositories must use the data source/connection participating in that same transaction.
- If a step fails, rollback behavior must be configured appropriately.

### 15.1. Do Not Assume All Exceptions Roll Back the Same Way

In standard Spring configurations, unchecked exceptions such as `RuntimeException` trigger rollback by default; checked exceptions may require `rollbackFor` or explicit rules.

Do not write `catch (Exception e) { log(e); return success; }` inside a `@Transactional` method and assume the framework automatically recognizes this as a failure and rolls back. If you swallow the exception and return normally, the transaction manager may COMMIT.

### 15.2. Self-Invocation and Transaction Proxies

In many proxy-based Spring setups, calling a `@Transactional` method via `this.method()` **inside the same object** can bypass the transaction proxy, so the annotation on the called method does not create the boundary the developer expects.

Therefore, service boundaries must be designed and verified against the framework's actual transaction mechanism, not merely by assuming "seeing the annotation is enough."

### 15.3. Multiple Databases Do Not Automatically Share One Transaction

If two repositories write to two different databases through two independent transaction managers, a standard `@Transactional` annotation does not automatically create an atomic distributed transaction across them. Distributed transaction architecture or compensating workflows are needed depending on the problem.

## 16. Isolation: Concurrent Transactions Are Not Just About COMMIT/ROLLBACK

Atomicity answers "are the changes in a group committed together?" **Isolation** answers "how do two concurrent transactions observe and affect each other?"

### 16.1. Two Concurrent Withdrawals

Suppose An has 1000; transactions A and B both want to withdraw 700.

If the application does:

~~~text
A: SELECT so_du → 1000
B: SELECT so_du → 1000
A: compute 1000 - 700 = 300
B: compute 1000 - 700 = 300
A: UPDATE so_du = 300
B: UPDATE so_du = 300
~~~

this risks a **lost update** or decisions based on stale data if proper controls are missing. Two withdrawals totaling 1400 occur, yet the final balance may reflect only one withdrawal.

A better approach:

~~~sql
UPDATE tx_tai_khoan
SET so_du = so_du - 700
WHERE id = 1
  AND so_du >= 700
RETURNING id, so_du;
~~~

With PostgreSQL and common isolation levels, concurrent UPDATEs on the same row must resolve row locking/row versions; only one transaction can successfully debit when the remaining balance is insufficient for the second. The application must still handle **0 rows updated** or concurrency/serialization errors rather than assuming every transaction succeeds.

### 16.2. READ COMMITTED: SELECT Results Can Differ

In PostgreSQL, the default `READ COMMITTED` isolation level generally allows **each statement** to see a snapshot of committed data as of when that statement begins.

Example:

~~~text
Connection A: BEGIN
Connection A: SELECT An's balance → 1000

Connection B: UPDATE An -100, COMMIT

Connection A: SELECT An's balance → may see 900
Connection A: COMMIT
~~~

Two SELECTs in the same transaction A can see different values under READ COMMITTED. Thus, **BEGIN does not mean freezing all data until the end of the transaction**.

### 16.3. REPEATABLE READ and SERIALIZABLE

PostgreSQL also provides stronger isolation levels:

- **REPEATABLE READ**: gives the transaction a more consistent snapshot; concurrent update conflicts can cause errors requiring retry.
- **SERIALIZABLE**: aims for behavior equivalent to some valid serial execution order; PostgreSQL can detect conflicts and abort a transaction with a serialization failure.

Isolation levels do not replace business conditions, row-count checks, FK/UNIQUE constraints, or retry handling. Higher levels also carry overhead and abort potential, so choose based on the invariants to protect.

### 16.4. SELECT FOR UPDATE

When you need to lock a row to inspect and then update it in the same transaction:

~~~sql
BEGIN;

SELECT id, so_du, trang_thai
FROM tx_tai_khoan
WHERE id = 1
FOR UPDATE;

-- Execute business logic and the appropriate UPDATE
-- while the transaction remains open.

ROLLBACK;
~~~

`FOR UPDATE` locks the retrieved row in PostgreSQL, preventing other transactions from modifying or deleting that row until your transaction ends. However, it does not automatically lock future new rows that match the filter condition.

Avoid holding a transaction with FOR UPDATE while waiting for a user button click, calling slow APIs, or doing unnecessary work.

## 17. Deadlocks and Lock Ordering

Two transactions can lock resources in opposite orders:

~~~text
Transaction A:
  Locks account 1
  Wants to lock account 2

Transaction B:
  Locks account 2
  Wants to lock account 1

→ Deadlock possible.
~~~

DBMSs typically have deadlock detection and abort one transaction to break the wait cycle. PostgreSQL can return SQLSTATE `40P01` for a deadlock. The application must roll back and may retry the entire transaction per an appropriate policy.

### 17.1. Reducing Risk with Consistent Lock Ordering

For transfers between two accounts, a practical rule is to **lock accounts in ascending ID order**, regardless of transfer direction:

~~~sql
BEGIN;

SELECT id, so_du
FROM tx_tai_khoan
WHERE id IN (1, 2)
ORDER BY id
FOR UPDATE;

-- After locking, perform checks and conditional UPDATEs.

ROLLBACK;
~~~

A **consistent lock acquisition order** can reduce deadlocks, though it cannot promise to eliminate all deadlocks: triggers, FKs, other tables, and execution plans can also play a role.

### 17.2. Retries Must Retry the Entire Transaction

If a transaction is aborted due to a deadlock or serialization failure, do not merely re-run **the last statement** inside a failed transaction context. You must start a new transaction and re-run **all required validation + mutation logic**, while handling idempotency if a prior commit status might be ambiguous.

## 18. When COMMIT Encounters a Network Failure: Uncertain Outcome

Scenario:

~~~text
Application → sends COMMIT
Database    → COMMIT succeeds
Network drops before response reaches application
Application → sees timeout / connection lost
~~~

The application may **not know** whether the transaction committed. Re-running "transfer money" with a **new transaction code** could transfer the money a second time.

### 18.1. Unique Business Codes Help Handle Retries

The `tx_chuyen_tien` table has primary key `ma_giao_dich`. When a request is resent with the **same code**, a duplicate INSERT can be blocked by UNIQUE if the earlier transaction committed.

However, do not simply catch the unique violation and return "success": you must verify that the same transaction code belongs to the same user, same accounts, same amount, and that the recorded state is complete.

### 18.2. ON CONFLICT DO NOTHING Is Not Enough for the Entire Business Operation

~~~sql
INSERT INTO tx_chuyen_tien
    (ma_giao_dich, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('CT-RETRY-01', 1, 2, 250)
ON CONFLICT (ma_giao_dich) DO NOTHING
RETURNING ma_giao_dich;
~~~

If the code already exists, PostgreSQL may return **0 rows**. You must not proceed to debit/credit money as if a new transfer was created; the application must branch to **reconciling the previous request's result**.

A multi-table transaction requires idempotency spanning **the request header, balances, and movement log**, not just a single deduplicated INSERT.

### 18.3. Atomicity and Exactly-Once Are Different Problems

Atomicity only defines how changes within **a single transaction** are confirmed or discarded. It does not by itself guarantee an external API is called only once amid retries, flaky networks, or multiple workers.

To prevent duplicate transfers, you also need business locks, status checks, idempotent methods, or suitable distributed consistency mechanisms.

## 19. Database Transactions Do Not Roll Back Emails or External APIs

Suppose the workflow is:

~~~text
BEGIN
  INSERT order
  Send "Order placed successfully" email  ← external mail service
  UPDATE inventory → fails
ROLLBACK
~~~

The database can erase the order inserted in the transaction, yet **the sent email cannot be recalled automatically**. The user may receive an email about an order that does not exist.

### 19.1. Do Not Arbitrarily Trigger Non-Rollbackable Side Effects Mid-Transaction

One design approach is:

- Finalize database transaction data before emitting notifications.
- Send notifications only after COMMIT when losing a notification is acceptable.
- Or use a **transactional outbox**: write an event-to-send record into an outbox table **in the same transaction**, and let an out-of-transaction worker send the email and mark status with retry handling.

### 19.2. What Scope Does Outbox Solve?

Example:

~~~text
BEGIN
  INSERT order
  UPDATE inventory
  INSERT outbox_event ("ORDER_CREATED")
COMMIT

Separate worker:
  Reads committed outbox
  Sends email / event
  Marks done or retries
~~~

The database transaction guarantees that the order, inventory update, and **outbox record** exist together or do not exist together. However, sending the email may be retried, so consumers need proper idempotency/deduplication.

Outbox **does not turn emails or APIs into rollbackable operations**. It is a pattern for organizing consistency between DB changes and potentially failing event dispatch.

### 19.3. Other Real-World Side Effects

The same applies to:

- Writing files to object storage.
- Sending SMS messages.
- Calling payment APIs.
- Updating caches outside the database.
- Publishing messages to a broker.

When cross-system correctness is needed, you must design around each resource's transactional capabilities, or use sagas/compensation, outbox/inbox, idempotency, or 2PC where appropriate. A simple `BEGIN` in PostgreSQL does not automatically cover those systems.

## 20. Nested Operations, Savepoints, and Library Boundaries

An application method may call multiple layers:

~~~text
OrderService.createOrder()
    ├── OrderRepository.insertOrder()
    ├── OrderLineRepository.insertLines()
    └── InventoryRepository.decreaseStock()
~~~

**The business boundary** is usually placed in the service and wraps the repositories. Repositories should not commit on their own if the service requires the entire group to be atomic.

### 20.1. Failure When Each Repository Commits Individually

~~~text
OrderRepository.insertOrder():
    BEGIN; INSERT; COMMIT;

InventoryRepository.decreaseStock():
    BEGIN; UPDATE; ROLLBACK;
~~~

The order still exists after inventory fails. The two methods have two separate transactions, regardless of being called sequentially inside the same service.

### 20.2. SAVEPOINT Does Not Mean "Commit Sub-Part"

If a library creates a savepoint and calls RELEASE upon success, the outer transaction can still ROLLBACK everything. Do not describe a savepoint as "an independently committed sub-transaction."

### 20.3. Transaction Propagation Is Controlled by the Framework

Frameworks have propagation modes: join an existing transaction, require a new transaction, create a savepoint, or run without a transaction. A "REQUIRES_NEW" branch in a framework can create an independent transaction and COMMIT even if the outer transaction later rolls back.

Therefore, you must know your actual transaction configuration; **a Java call stack is not automatically a single transaction**.

## 21. Transaction Boundaries Involving DDL

In PostgreSQL, many DDL statements such as `CREATE TABLE` or `ALTER TABLE` can run inside a transaction and be rolled back if uncommitted.

Example:

~~~sql
BEGIN;

CREATE TEMP TABLE tx_bang_thu (
    id INTEGER PRIMARY KEY
);

INSERT INTO tx_bang_thu (id) VALUES (1);

ROLLBACK;

-- After rollback, the table created in the transaction also disappears
-- in the PostgreSQL session, provided it did not exist beforehand.
~~~

However, **not every PostgreSQL administrative command is allowed inside a transaction**. For example, `CREATE DATABASE` cannot be executed inside a normal transaction block.

### 21.1. Major Differences Across DBMSs

Some DBMSs such as MySQL have DDL statements that cause an **implicit commit** or do not roll back the same way PostgreSQL does, even when data tables use InnoDB. SQL Server, Oracle, and SQLite also have their own rules.

Do not bundle risky DDL with DML in a migration assuming `ROLLBACK` can always revert everything on every DBMS. Verify the transaction semantics of the specific command and database engine.

### 21.2. Sequences and IDENTITY Are Not Guaranteed to Roll Back Allocated Numbers

In PostgreSQL, allocated sequence values may **not be returned** when a transaction rolls back. Thus, after a failed INSERT transaction rolls back, the next new ID may skip a number.

This **does not violate business data atomicity**: rows inserted in the aborted transaction were not committed, while sequences are objects with distinct allocation semantics.

## 22. Distinguishing Atomicity from "Absolute Safety"

A transaction can be atomic and still wrong:

### 22.1. Wrong Target

~~~sql
BEGIN;
UPDATE tx_tai_khoan SET so_du = so_du - 50 WHERE id = 1;
UPDATE tx_tai_khoan SET so_du = so_du + 50 WHERE id = 3;
COMMIT;
~~~

If the business operation needed ID 2 to receive the funds but the code used ID 3, the database can commit both. Atomicity does not know ID 3 is the wrong recipient.

### 22.2. Wrong Amount

~~~sql
BEGIN;
UPDATE tx_tai_khoan SET so_du = so_du - 100 WHERE id = 1;
UPDATE tx_tai_khoan SET so_du = so_du + 90 WHERE id = 2;
COMMIT;
~~~

This can commit successfully while decreasing the total by 10. Transfer balance parity must be verified.

### 22.3. Wrong Row Count

~~~sql
BEGIN;
UPDATE tx_tai_khoan SET so_du = so_du - 100 WHERE id = 999;
UPDATE tx_tai_khoan SET so_du = so_du + 100 WHERE id = 2;
COMMIT;
~~~

The first UPDATE can affect 0 rows and the second 1 row, creating money out of thin air. Check affected rows and roll back when the outcome is wrong.

### 22.4. Wrong External Side Effects

If an email was sent mid-transaction and COMMIT fails, the email can still arrive. Database atomicity does not cover delivery outside the DB.

### 22.5. Wrong Under Concurrency

Two transactions that are each correct when run alone can still conflict when run concurrently. Appropriate isolation levels, locking, constraints, optimistic concurrency, or retry mechanisms are required.

**Conclusion:** atomicity is **a foundation** for correctness, not a guarantee that every business rule is satisfied merely by writing BEGIN and COMMIT.

## 23. ROLLBACK and Visibility Across Multiple Connections

### 23.1. The Same Connection Can Read Uncommitted Changes

~~~sql
BEGIN;
UPDATE tx_tai_khoan SET so_du = 900 WHERE id = 1;
SELECT so_du FROM tx_tai_khoan WHERE id = 1;
ROLLBACK;
~~~

Within the transaction itself, the SELECT after UPDATE sees 900. After rollback, it returns to 1000.

### 23.2. Other Connections Normally Do Not See Uncommitted Data

In PostgreSQL, another connection will not read uncommitted changes as a "dirty read" under normal operation. It sees the old committed value or is affected by locks/concurrency depending on the operation type and isolation level.

**The TEMP tables in this lesson exist only in the session that created them**, so you cannot use a connection B to read the same TEMP table directly for this observation. To practice with two connections, create **regular tables in a test database** accessible to both sessions, and drop them safely afterward.

### 23.3. PostgreSQL READ UNCOMMITTED

Although PostgreSQL accepts the isolation name `READ UNCOMMITTED` syntactically, its actual behavior is treated equivalently to READ COMMITTED. Do not expect to read uncommitted data between two PostgreSQL connections by switching isolation to READ UNCOMMITTED.

## 24. Atomicity When One Statement Updates Multiple Rows

Even a single UPDATE statement affecting multiple rows has statement-level atomicity on a standard transactional table.

Example:

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du + 10
WHERE id IN (1, 2, 3)
RETURNING id, so_du;

ROLLBACK;
~~~

If successful, all three rows are updated in the transaction; rollback cancels all three. If the statement fails a constraint on one row, PostgreSQL does not commit half of the changes from that same statement.

### 24.1. Distinguish SQL Statement Success from Business Success

If one ID does not exist, the UPDATE may affect only two rows without error. The statement is atomic over the two rows actually updated, yet the business requirement "update exactly three accounts" was not met.

Must check:

~~~text
Expected affected IDs = {1, 2, 3}
Actual affected IDs   = {1, 3}
→ Do not COMMIT if the business rule requires all three.
~~~

### 24.2. Comparing ID Sets Can Matter More Than Just COUNT

The sets `{1, 2, 3}` and `{1, 3, 4}` both have three elements. Checking only affected rows = 3 will not catch wrong accounts. For sensitive operations, retrieve the actual IDs via `RETURNING` and compare them against the approved set, or use validated business keys.

## 25. Special Case: Deleting Parent–Child Rows in One Transaction

Suppose an order has detail lines and a FK from `tx_dong_don.don_hang_id` to `tx_don_hang.id`, **without ON DELETE CASCADE**. To delete an authorized order and its lines:

~~~sql
BEGIN;

-- Step 1: delete child lines.
DELETE FROM tx_dong_don
WHERE don_hang_id = :don_hang_id;

-- Step 2: delete parent.
DELETE FROM tx_don_hang
WHERE id = :don_hang_id;

-- Only COMMIT after verifying business conditions.
COMMIT;
~~~

`:don_hang_id` is an **illustrative parameter**, not raw PostgreSQL SQL syntax to paste directly into every client. In JDBC, use `?` and the same Connection.

### 25.1. Why Child First, Parent Second?

If the FK blocks deleting the parent while child rows remain, attempting to DELETE the parent first will error. Deleting children then parent in **the same transaction** allows rolling back both if the second step fails.

### 25.2. 0-Row DELETE Also Needs Attention

If the order does not exist, the parent DELETE can delete 0 rows without error. If the business rule requires deleting exactly one order, you must detect this and decide to roll back / not commit.

### 25.3. CASCADE Changes the Effect, Not the Boundary

If the FK is defined with `ON DELETE CASCADE`, deleting the parent can automatically delete matching child rows within the same statement/transaction. You still must inspect affected tables and delete permissions beforehand; atomicity does not verify that cascading deletion is business-appropriate.

### 25.4. Soft Deletes Also Need Transactions

If canceling an order only updates a status column yet must also restock inventory and write a log, that is still a **change group** requiring a transaction, even without a physical DELETE.

## 26. How Do SQL DBMSs Differ?

| DBMS | Start Transaction | Confirm/Cancel | Notes |
|---|---|---|---|
| **PostgreSQL** | `BEGIN` or `START TRANSACTION` | `COMMIT` / `ROLLBACK` | MVCC, SAVEPOINT; many DDLs transactional; statement errors usually abort the transaction |
| **MySQL (InnoDB)** | `START TRANSACTION` / `BEGIN` | `COMMIT` / `ROLLBACK` | Verify tables use a transactional engine; many DDLs trigger implicit commit |
| **MariaDB** | `START TRANSACTION` | `COMMIT` / `ROLLBACK` | Details depend on storage engine and version |
| **SQL Server** | `BEGIN TRANSACTION` | `COMMIT TRANSACTION` / `ROLLBACK TRANSACTION` | Watch `@@TRANCOUNT`, `XACT_STATE()`, `SET XACT_ABORT`, and savepoints |
| **Oracle** | Transactions usually start implicitly on first DML | `COMMIT` / `ROLLBACK` | DDL usually causes implicit commit; SAVEPOINT is supported |
| **SQLite** | `BEGIN`, `BEGIN IMMEDIATE`, or `BEGIN EXCLUSIVE` depending on mode | `COMMIT` / `ROLLBACK` | Locking/concurrency differs from server RDBMSs; DDL can be transactional depending on context |

### 26.1. PostgreSQL: BEGIN/COMMIT

~~~sql
BEGIN;
UPDATE tx_tai_khoan SET so_du = so_du + 10 WHERE id = 3;
COMMIT;
~~~

If actually executed in the practice session, Chi increases from 150 to 160. Subsequent examples assuming baseline data need ROLLBACK or dataset recreation if mutating commands were committed.

### 26.2. MySQL: The Engine Must Support Transactions

On an InnoDB table:

~~~sql
START TRANSACTION;

UPDATE tai_khoan
SET so_du = so_du - 100
WHERE id = 1 AND so_du >= 100;

UPDATE tai_khoan
SET so_du = so_du + 100
WHERE id = 2;

COMMIT;
~~~

You must still check affected row counts just as in PostgreSQL. If a table uses a non-transactional storage engine, you cannot assume ROLLBACK will undo changes merely because START TRANSACTION was written.

### 26.3. SQL Server: BEGIN TRANSACTION

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.TaiKhoan
SET SoDu = SoDu - 100
WHERE Id = 1 AND SoDu >= 100;

UPDATE dbo.TaiKhoan
SET SoDu = SoDu + 100
WHERE Id = 2;

COMMIT TRANSACTION;
~~~

SQL Server provides transaction inspection tools such as `@@TRANCOUNT`, `XACT_STATE()`, and `TRY...CATCH`. Do not blindly apply PostgreSQL's "one error rejects all subsequent statements until ROLLBACK" assumption to every SQL Server configuration; `SET XACT_ABORT` and error severity affect behavior.

### 26.4. Oracle: DDL Can Implicitly Commit

Oracle typically manages transactions started by DML without needing a PostgreSQL-style `BEGIN TRANSACTION` command. In PL/SQL, `BEGIN ... END` is a code block, **not synonymous with starting a new SQL transaction**.

If DDL is placed mid-workflow, many Oracle DDL commands perform an implicit commit. Thus, rollback boundaries must be designed for Oracle rather than copied directly from PostgreSQL logic.

### 26.5. SQLite: Locking and Concurrency Differ from PostgreSQL

SQLite supports transactions, but its reader/writer handling and BEGIN modes have distinct characteristics. In multi-threaded or multi-process applications, you may encounter `SQLITE_BUSY` or lock waits; appropriate timeouts and retries are needed.

**The universal principle remains:** choose transaction boundaries matching the business operation and verify actual changes before COMMIT.

## 27. Common Mistakes and Misconceptions

| Misconception | Why It Is Wrong | How to Handle |
|---|---|---|
| Having BEGIN makes the business logic automatically right | BEGIN only opens a transaction | Verify invariants, row counts, IDs, conditions |
| All statements in one Java method are atomic | They may use different connections or autocommit | Use the same transaction/connection |
| UPDATE affecting 0 rows triggers rollback | 0 rows is usually not an SQL error | Check affected rows and roll back explicitly |
| Committing a transaction commits external APIs/emails too | External resources are outside the DB transaction | Outbox/idempotency/compensation |
| ROLLBACK after COMMIT undoes data | The transaction is already closed | Design compensation or recovery |
| Each repository committing separately still protects orders | Boundaries split into multiple transactions | Place transactions at the business service layer |
| ROLLBACK returns allocated sequence numbers | Sequences generally do not roll back | Accept ID gaps |
| SAVEPOINT is an independently committed sub-transaction | RELEASE is not the outermost COMMIT | Treat savepoints as undo markers |
| Two Connections automatically share a transaction | Each connection has its own session/transaction | Consistent transaction manager/connection |
| BEGIN freezes all SELECTs until the end | READ COMMITTED can see newer snapshots | Choose appropriate isolation or locking |
| Atomicity prevents lost updates on its own | Isolation/concurrency is a separate property | Conditional UPDATEs, locks, versions, retries |
| CHECK >= 0 guarantees balanced transfers | CHECK only validates each row's balance | Enforce balanced debit/credit logic |
| If a statement doesn't error, enough rows must have changed | INSERT SELECT / UPDATE WHERE can affect 0 rows | Verify row counts and locks |
| Holding locks while waiting for user input is safe | Causes long waits and deadlocks | Keep transactions short, re-validate |
| MySQL/Oracle/PostgreSQL roll back DDL identically | Differences exist around implicit commits | Verify DBMS/engine behavior |
| Network error after COMMIT guarantees rollback | COMMIT may already have succeeded | Idempotency and outcome verification |
| Retrying only the last statement after deadlock | The transaction may already be aborted | Retry the entire workflow in a new transaction |
| Deleting parent before child always works | FKs may block it | FK policy, delete children first or proper CASCADE |

## 28. Exercises with Solutions

These exercises use the `tx_tai_khoan`, `tx_bien_dong`, `tx_chuyen_tien`, `tx_san_pham`, `tx_don_hang`, and `tx_dong_don` tables created in Section 5. When an exercise modifies data, use **BEGIN ... ROLLBACK** so the sample state stays intact for subsequent exercises.

### Exercise 1. Identify the Boundaries

**Prompt:** Given:

~~~sql
BEGIN;
UPDATE A SET x = 1;
UPDATE B SET y = 2;
COMMIT;

BEGIN;
UPDATE C SET z = 3;
ROLLBACK;
~~~

How many transactions are there? Which changes are confirmed?

**Answer:** Two transactions. The UPDATEs on A and B are in the first transaction and are committed. UPDATE C belongs to the second transaction and is rolled back. The second ROLLBACK cannot undo the already committed A/B changes.

### Exercise 2. Atomicity of a Money Transfer

**Prompt:** An has 1000, Binh has 400. After transferring 250 successfully in one transaction, what are the two balances?

**Answer:** An 750, Binh 650. The initial sum An+Binh is 1400 and remains 1400 after the transfer. If rolled back before commit, they revert to An 1000, Binh 400.

### Exercise 3. Observe Then ROLLBACK

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 50
WHERE id = 1;

SELECT id, so_du
FROM tx_tai_khoan
WHERE id = 1;

ROLLBACK;

SELECT id, so_du
FROM tx_tai_khoan
WHERE id = 1;
~~~

**Answer:** The first SELECT inside the transaction sees 950; the SELECT after ROLLBACK sees 1000 assuming the sample data was unmodified beforehand.

### Exercise 4. Why Does a 0-Row UPDATE Not Auto-Rollback?

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 2000
WHERE id = 1 AND so_du >= 2000
RETURNING id;

ROLLBACK;
~~~

**Answer:** The UPDATE returns 0 rows because An only has 1000. There is no forced error; the application must observe the 0 result and explicitly roll back if the business rule requires debiting/transferring exactly one account.

### Exercise 5. Spot the Transfer Bug

**Prompt:** Inside a transaction, UPDATE An -200 matches 0 rows while UPDATE Binh +200 matches 1 row. The application COMMITs because no exception occurred. Is there a problem?

**Answer:** Yes. The transaction is atomic over **the changes actually executed**, yet the debit step was missing; the total balance increased by 200. You must check affected rows = 1 on both steps and roll back if unmet.

### Exercise 6. Check Constraint and Rollback

~~~sql
BEGIN;

UPDATE tx_tai_khoan
SET so_du = so_du - 100
WHERE id = 1;

UPDATE tx_tai_khoan
SET so_du = -1
WHERE id = 2;

ROLLBACK;
~~~

**Answer:** The second UPDATE violates CHECK `so_du >= 0`, PostgreSQL raises an error, and the transaction must roll back. After ROLLBACK, An's balance remains 1000 and Binh's remains 400.

### Exercise 7. Setting Order–Inventory Boundaries

**Prompt:** Create an order for An and deduct 2 SQL Books. The order INSERT succeeds, but the stock UPDATE returns 0 rows. Should you COMMIT?

**Answer:** No, if business rules require the order to be backed by inventory immediately at creation time. ROLLBACK the transaction covering the order INSERT, order line INSERT, and stock UPDATE, or use an explicitly designed backorder policy.

### Exercise 8. Which Changes Does SAVEPOINT Keep?

~~~sql
BEGIN;
UPDATE tx_tai_khoan SET so_du = so_du + 10 WHERE id = 3;
SAVEPOINT sp;
UPDATE tx_tai_khoan SET so_du = so_du + 20 WHERE id = 3;
ROLLBACK TO SAVEPOINT sp;
SELECT so_du FROM tx_tai_khoan WHERE id = 3;
ROLLBACK;
~~~

**Answer:** The SELECT inside the transaction returns 160 (150 + 10). After the outermost ROLLBACK, Chi's balance returns to 150.

### Exercise 9. Does RELEASE SAVEPOINT Commit?

**Prompt:** A transaction has SAVEPOINT, UPDATE +30, RELEASE SAVEPOINT, and then an outermost ROLLBACK. Does UPDATE +30 persist?

**Answer:** No. RELEASE discards the savepoint without independently committing the changes. The outermost ROLLBACK discards all uncommitted changes.

### Exercise 10. Multiple Connections or One Transaction?

**Prompt:** Connection A debits An, Connection B credits Binh; both commit separately. Is this an atomic money transfer transaction?

**Answer:** No. Those are two separate transactions. Transaction A rolling back does not automatically roll back B. If within the same RDBMS, use one appropriate transaction/connection; if across different systems, use a distributed transaction or compensation model.

### Exercise 11. Missing Data Does Not Cause an SQL Error

**Prompt:** The application wants to update account ID 999, but UPDATE WHERE id = 999 returns 0 rows. Should it return "updated" merely because the statement executed without error?

**Answer:** No. Check the row count / RETURNING result and report account not found or handle according to business rules.

### Exercise 12. Email Boundary

**Prompt:** INSERT an order inside a transaction, send an email, stock UPDATE fails and triggers ROLLBACK. Is the email automatically recalled?

**Answer:** No. Email is a side effect outside the DB. An outbox can be used to record only the email event within the same DB transaction, after which a worker sends it post-commit; the worker still needs idempotency/retries.

### Exercise 13. Lost Update

**Prompt:** A and B both read balance 1000, each wants to withdraw 700, and both write a hardcoded 300. Why is this wrong?

**Answer:** Both compute from a stale value and risk overwriting/losing one withdrawal. Use a conditional relative UPDATE `so_du = so_du - 700 WHERE so_du >= 700`, check for exactly 1 row, and handle concurrency/rollback.

### Exercise 14. Uncertain COMMIT After Timeout

**Prompt:** A client sends COMMIT for a transfer, then loses connection and receives no response. Can it conclude for sure that it rolled back and resend with a new code?

**Answer:** No. COMMIT may have succeeded. You must check the request using a stable idempotency key and follow a safe retry workflow; a new code could transfer the money twice.

### Exercise 15. Difference Between Atomicity and Consistency

**Prompt:** In a transaction, An is debited 250, Binh is credited only 200, both UPDATEs succeed and COMMIT. Is atomicity broken?

**Answer:** Not necessarily. Both changes were committed together, so atomicity was not broken. However, the transfer invariant is violated because 50 is missing; that is a logic/consistency bug, requiring verification that debits and credits balance.

### Exercise 16. Deleting an Order with Child Lines

**Prompt:** Table `tx_dong_don` has a FK to `tx_don_hang` without ON DELETE CASCADE. What must be done to delete an approved order along with its lines?

**Answer:** Validate the target order, delete permissions, and dependencies; delete child lines and then the parent order within one transaction (or use CASCADE if designed that way in the schema/business rules), check affected rows, and roll back if conditions are not met. Do not delete the parent first and ignore FK errors.

### Exercise 17. PostgreSQL DDL and Sequences

**Prompt:** Inside a transaction, create a new table, INSERT a row using identity, then ROLLBACK. The table can be rolled back; is the allocated sequence value guaranteed to be reused?

**Answer:** For supported DDL in PostgreSQL, creating the table can be rolled back. However, you must not assume every allocated sequence value is returned when a transaction aborts. IDs can have gaps; that is not a loss of committed data.

### Exercise 18. Designing an Appropriate Boundary

**Prompt:** An order-placement API creates an order, inserts line items, deducts inventory, updates history in the same PostgreSQL database, and then sends an SMS. Propose the boundary.

**Answer:** Place **order creation + lines + stock deduction + audit/outbox** inside a single database transaction; every step must verify its results. COMMIT if everything is valid, ROLLBACK if anything fails. Send the SMS outside the transaction after commit or via a worker reading the outbox; do not treat SMS as an operation PostgreSQL can roll back.

## 29. Business Transaction Design Checklist

Before finalizing a workflow with multiple SQL changes, ask yourself:

1. **Which business operation must succeed or fail as an indivisible unit?**
2. **Which tables/rows participate in that invariant?**
3. **Where does the transaction start and where does it end?**
4. **Is autocommit enabled or disabled?**
5. **Do all statements use the same Connection/transaction manager?**
6. **Is a step returning 0 rows considered a failure?** If so, check it and roll back explicitly.
7. **Do you need exact row counts and exact key sets?** Do not just check for absence of exceptions.
8. **Are CHECK/FK/UNIQUE constraints in place?** They protect structure, not business semantics.
9. **Can any status/column change between statements due to another transaction?**
10. **Are conditional updates and row locks appropriate?**
11. **Is deadlock/serialization failure possible?** If so, retries must wrap the entire transaction.
12. **Do PostgreSQL errors put the transaction into an aborted state?** Handle rollback/savepoints properly.
13. **Are you using SAVEPOINT thinking it is an independent COMMIT?**
14. **Which steps involve emails, payment APIs, files, or external message brokers?**
15. **If the COMMIT response is lost, is there a way to identify whether the transaction completed?**
16. **Is there a request code/business key to handle retries?**
17. **Is the transaction held open too long during network calls or user wait times?**
18. **Do DDL and sequences have different rollback semantics?**
19. **If using another DBMS, have the engine and transaction syntax been verified?**
20. **Upon commit, does the application return the accurate status and business identifier?**

## 30. Summary

**Transaction boundaries** define precisely **which changes are processed as a single unit**. The **atomicity** property guarantees that changes inside a valid transaction **are confirmed together or canceled together**.

- `BEGIN` opens an explicit transaction; `COMMIT` confirms changes; `ROLLBACK` discards uncommitted changes.
- **Autocommit** can cause consecutive statements to belong to separate transactions. If a business operation requires multiple steps to succeed together, you must explicitly open a transaction spanning all related steps.
- Money transfers, order–line–inventory creation, and parent–child deletion are classic scenarios requiring an atomic boundary.
- **SQL returning no error does not guarantee business success**: UPDATE/DELETE/INSERT SELECT can affect 0 or fewer rows than expected. The application must verify row counts and key sets, and roll back when requirements are unmet.
- CHECK, FK, UNIQUE, UPDATE conditions, and isolation levels protect different aspects; **atomicity does not guarantee correct amounts, recipients, or permissions by itself**.
- `SAVEPOINT` allows partial rollback within a transaction, but **does not commit sub-parts independently**.
- Transactions are bound to a connection/transaction manager; two independent connections do not automatically share a transaction.
- Sending emails, calling external APIs, allocating sequences, and DDL in some DBMSs have different semantics from transactional data changes; do not assume ROLLBACK undoes all side effects.
- Under concurrency, proper update conditions, locking/isolation, and sensible retries are needed; when the COMMIT response is uncertain, idempotency is required to avoid executing the business operation twice.

Once you accurately identify **business invariants → scope of changes → transaction boundaries → commit/rollback conditions**, you will design reliable multi-step data operations rather than merely wrapping `BEGIN` and `COMMIT` around SQL statements and hoping they always behave correctly.
