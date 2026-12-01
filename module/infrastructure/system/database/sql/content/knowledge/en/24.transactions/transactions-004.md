# SAVEPOINT, ROLLBACK TO, and RELEASE SAVEPOINT in SQL Transactions

When processing a multi-step transaction, not every step carries the same level of requirement. For example, an application confirms an order and then tries to add a gift-wrapping service. If gift wrapping is rejected, the application may want to **cancel only that service** while **keeping the order confirmation** inside the open transaction. SQL provides **savepoints** to perform this kind of partial rollback.

Three key statements in PostgreSQL and several other DBMSs:

~~~sql
BEGIN;
-- Mandatory part of the transaction.

SAVEPOINT truoc_buoc_tuy_chon;
-- Optional part that may fail.

ROLLBACK TO SAVEPOINT truoc_buoc_tuy_chon;
RELEASE SAVEPOINT truoc_buoc_tuy_chon;

COMMIT;
~~~

**SAVEPOINT** sets a marker inside a transaction; **ROLLBACK TO** undoes changes made after that marker while keeping the transaction open; **RELEASE SAVEPOINT** removes the savepoint when it is no longer needed. **RELEASE is not a COMMIT of the parent transaction.**

This lesson belongs to **Database SQL → SQL Transactions**, using PostgreSQL as the primary practice environment, and then explaining equivalent usage in MySQL/InnoDB, SQL Server, Oracle, and SQLite. Examples focus on rollback boundaries, error handling, nested savepoints, application transactions, locking, DDL, dialect differences, and real-world scenarios.

## 1. One Transaction Can Have Multiple Rollback Levels

Suppose a transaction performs three parts: A (confirm order), B (add gift wrapping), C (record required info). If a savepoint is placed between A and B, and B turns out invalid, you can roll back B alone and proceed with C.

~~~mermaid
flowchart LR
    A["BEGIN"] --> B["Execute A"]
    B --> C["SAVEPOINT p"]
    C --> D["Execute B"]
    D --> E{"Is B valid?"}
    E -->|"No"| F["ROLLBACK TO p"]
    E -->|"Yes"| G["RELEASE p"]
    F --> H["Continue C"]
    G --> H
    H --> I{"Is entire transaction valid?"}
    I -->|"Yes"| J["COMMIT"]
    I -->|"No"| K["Full ROLLBACK"]
~~~

| Point in Time | A | B | Transaction |
| --- | --- | --- | --- |
| After doing A and creating savepoint | Present, uncommitted | Not yet present | Open |
| After doing B | Present, uncommitted | Present, uncommitted | Open |
| After **ROLLBACK TO p** | **Kept** | **Canceled** | **Still open** |
| After **RELEASE p** without rolling back B | Kept | Kept | **Still open** |
| After **COMMIT** | Confirmed | Confirmed if not canceled | Ended |
| After full **ROLLBACK** | Canceled | Canceled | Ended |

Key point: a savepoint is a **rollback boundary**, not an independent transaction. Any uncommitted change in the outer transaction can still be canceled by a full **ROLLBACK**, including changes made before the savepoint or after **RELEASE**.

### 1.1. Distinguish Statement, Savepoint, and Transaction

- **Statement**: a single SQL command such as INSERT, UPDATE, or DELETE. The DBMS has rules for handling a single failing statement.
- **Savepoint**: an internal marker within a transaction that can roll back a sequence of statements after the marker.
- **Transaction**: the unit of work confirmed by COMMIT or canceled by full ROLLBACK.

For instance, a failing INSERT does not automatically let you keep half the rows that same statement intended to insert. Savepoints are typically used to roll back **previously completed statements before another error** within the post-marker scope.

## 2. PostgreSQL Syntax and Command Meanings

~~~sql
BEGIN;

SAVEPOINT ten_moc;

-- One or more SQL statements in the cancelable part.

ROLLBACK TO SAVEPOINT ten_moc;

-- Can continue executing SQL here.

RELEASE SAVEPOINT ten_moc;

COMMIT;
~~~

| Statement | Purpose | Ends Transaction? |
| --- | --- | --- |
| `BEGIN` | Opens an explicit transaction | No |
| `SAVEPOINT p` | Marks the transaction state at a point | No |
| `ROLLBACK TO SAVEPOINT p` | Undoes changes made after marker p | **No** |
| `RELEASE SAVEPOINT p` | Removes marker p without undoing changes | **No** |
| `COMMIT` | Confirms all remaining changes | **Yes** |
| `ROLLBACK` | Cancels all uncommitted changes | **Yes** |

In PostgreSQL you can also use the shorter forms:

~~~sql
ROLLBACK TO p;
RELEASE p;
~~~

However, spelling out **SAVEPOINT** helps learners distinguish it from **ROLLBACK**, which ends the entire transaction.

### 2.1. A Savepoint Belongs to the Current Connection and Transaction

A savepoint is not a table or long-lived persistent checkpoint. It exists inside **one transaction on one session/connection**. Invalid mental models include:

- Creating a savepoint on connection A and running ROLLBACK TO on connection B.
- Committing the transaction and later calling ROLLBACK TO a marker from the old transaction.
- Opening a new connection the next day and trying to roll back data committed yesterday.
- Creating a savepoint after an error occurred expecting the new marker to remember pre-error state.

In PostgreSQL specifically, if a client runs in **autocommit** mode without a **BEGIN ... COMMIT** block, calling SAVEPOINT outside an explicit transaction cannot create a useful marker across subsequent SQL commands; PostgreSQL may issue a warning.

### 2.2. Savepoint Names Are SQL Identifiers

Examples:

~~~sql
SAVEPOINT truoc_goi_qua;
SAVEPOINT truoc_ghi_nhat_ky;
SAVEPOINT truoc_tinh_chiet_khau;
~~~

Names should describe **the protected step**, rather than generic `a`, `x`, or `s1` in complex application code. Never construct SQL names by directly concatenating user input; use static names or safely generated identifiers per driver rules.

## 3. PostgreSQL Practice Dataset

Examples use **temporary tables** to avoid touching real business data. TEMP tables exist only in the corresponding PostgreSQL session; use the same connection when running the examples.

~~~sql
CREATE TEMP TABLE don_hang_sp (
    id INTEGER PRIMARY KEY,
    ten_khach TEXT NOT NULL,
    tong_tien NUMERIC(12, 2) NOT NULL CHECK (tong_tien >= 0),
    trang_thai TEXT NOT NULL DEFAULT 'MOI'
        CHECK (trang_thai IN ('MOI', 'DA_XAC_NHAN', 'DA_HUY'))
);

INSERT INTO don_hang_sp (id, ten_khach, tong_tien, trang_thai)
VALUES
    (101, 'An',   150000, 'MOI'),
    (102, 'Binh',  70000, 'MOI'),
    (103, 'Chi',  300000, 'MOI');

CREATE TEMP TABLE dich_vu_sp (
    id INTEGER PRIMARY KEY,
    don_hang_id INTEGER NOT NULL REFERENCES don_hang_sp(id),
    ma_dich_vu TEXT NOT NULL,
    phi NUMERIC(12, 2) NOT NULL CHECK (phi >= 0),
    CONSTRAINT uq_dich_vu_sp UNIQUE (don_hang_id, ma_dich_vu)
);

CREATE TEMP TABLE tai_khoan_sp (
    id INTEGER PRIMARY KEY,
    chu_so_huu TEXT NOT NULL,
    so_du NUMERIC(12, 2) NOT NULL CHECK (so_du >= 0)
);

INSERT INTO tai_khoan_sp (id, chu_so_huu, so_du)
VALUES
    (1, 'An',   500000),
    (2, 'Binh', 200000);
~~~

The dataset contains three orders currently in **MOI** status, an empty add-on services table, and two accounts with balances totaling 700,000.

| Table | Granularity | Notable Constraints |
| --- | --- | --- |
| `don_hang_sp` | One row per order | Primary key, valid status |
| `dich_vu_sp` | One service per order | FK to order, non-negative fee, UNIQUE per order and service |
| `tai_khoan_sp` | One row per account | Primary key, non-negative balance |

~~~sql
SELECT id, trang_thai FROM don_hang_sp ORDER BY id;
SELECT id, don_hang_id, ma_dich_vu FROM dich_vu_sp ORDER BY id;
SELECT id, so_du FROM tai_khoan_sp ORDER BY id;
~~~

Many examples in this lesson end with a **full ROLLBACK** to restore sample data. Examples using COMMIT are explicitly noted because they mutate data within the practice session.

## 4. Hands-On: Keep the Main Step, Cancel the Optional Step

Suppose confirming order 101 is mandatory; gift wrapping is optional and the customer changes their mind.

~~~sql
BEGIN;

UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

-- Place the marker AFTER completing the mandatory step.
SAVEPOINT truoc_goi_qua;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1001, 101, 'GOI_QUA', 30000);

-- Undo only the newly added part.
ROLLBACK TO SAVEPOINT truoc_goi_qua;

-- Inspect inside the still-open transaction.
SELECT id, trang_thai
FROM don_hang_sp
WHERE id = 101;

SELECT id, ma_dich_vu
FROM dich_vu_sp
WHERE id = 1001;

RELEASE SAVEPOINT truoc_goi_qua;

-- Demo only: cancel everything to restore sample data.
ROLLBACK;
~~~

Right after ROLLBACK TO:

- Order 101 is **DA_XAC_NHAN** inside the transaction because the update ran **before the savepoint**.
- Service 1001 **is gone** because it was INSERTed **after the savepoint**.
- The transaction is **still open**.
- The savepoint remains valid until RELEASE or transaction end.

After the final ROLLBACK, even the order confirmation is undone and the order returns to MOI. This highlights the difference between **ROLLBACK TO** and full **ROLLBACK**.

### 4.1. If You Want to Keep the Main Part

Same scenario, choosing COMMIT after canceling gift wrapping:

~~~sql
BEGIN;

UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

SAVEPOINT optional_service;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1002, 101, 'GOI_QUA', 30000);

ROLLBACK TO SAVEPOINT optional_service;
RELEASE SAVEPOINT optional_service;

COMMIT;
~~~

After COMMIT, order 101 stays DA_XAC_NHAN, while service 1002 does not exist. **If you run this snippet, order 101's status is durably changed in the test session**, so later examples expecting MOI must reset data or use a fresh session.

### 4.2. Placing the Marker Before the Main Step Yields a Different Result

~~~sql
BEGIN;

SAVEPOINT truoc_xac_nhan;

UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 102;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1003, 102, 'GOI_QUA', 30000);

ROLLBACK TO SAVEPOINT truoc_xac_nhan;
RELEASE SAVEPOINT truoc_xac_nhan;
ROLLBACK;
~~~

Here **both the order 102 UPDATE and the service 1003 INSERT** are undone because both came after the savepoint. SQL does not know which step is more important; a marker's effect depends purely on **where it was placed**.

## 5. RELEASE SAVEPOINT Does Not Mean COMMIT

Example:

~~~sql
BEGIN;

SAVEPOINT p1;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1101, 101, 'GOI_QUA', 30000);

RELEASE SAVEPOINT p1;

-- Row still appears inside the transaction.
SELECT id FROM dich_vu_sp WHERE id = 1101;

-- Yet the entire transaction can still be canceled.
ROLLBACK;
~~~

Result after the final ROLLBACK: service 1101 **does not exist**. RELEASE only means **marker p1 is no longer needed**; it does not shield data from a full transaction rollback.

A helpful summary:

| Statement | Undoes changes after marker? | Removes marker? | Commits parent transaction? |
| --- | --- | --- | --- |
| `SAVEPOINT p` | No | Creates marker | No |
| `ROLLBACK TO p` | **Yes** | **Keeps p** in PostgreSQL | No |
| `RELEASE p` | **No** | **Yes** | **No** |
| `COMMIT` | No | Invalidates all markers | **Yes** |
| `ROLLBACK` | Discards all uncommitted changes | Invalidates all markers | No, transaction is canceled |

**SQLite exception:** when an outermost SAVEPOINT is used **outside a BEGIN** to start a transaction, releasing that outermost savepoint can commit. Distinguish that case from releasing an inner marker inside an already open transaction; see the dialect section.

### 5.1. You Cannot Roll Back to a Released Marker

~~~sql
BEGIN;
SAVEPOINT p;
RELEASE SAVEPOINT p;

-- Invalid: p no longer exists.
-- ROLLBACK TO SAVEPOINT p;

ROLLBACK;
~~~

If you need a rollback point for future statements, you must create a **new savepoint before those statements**.

## 6. ROLLBACK TO Keeps the Savepoint Itself in PostgreSQL

An easy-to-miss detail: after **ROLLBACK TO p**, savepoint **p still exists**, so it can be reused.

~~~sql
BEGIN;
SAVEPOINT thu_dich_vu;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1201, 101, 'GOI_QUA', 30000);

ROLLBACK TO SAVEPOINT thu_dich_vu;

-- Try a second option.
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1202, 101, 'GOI_QUA', 20000);

ROLLBACK TO SAVEPOINT thu_dich_vu;

SELECT COUNT(*) AS so_dich_vu_con_lai
FROM dich_vu_sp
WHERE id IN (1201, 1202);

RELEASE SAVEPOINT thu_dich_vu;
ROLLBACK;
~~~

`so_dich_vu_con_lai` equals **0**; both attempts were rolled back. In PostgreSQL, rolling back to a marker does not automatically destroy that marker.

Even so, do not leave a transaction open for tens of minutes just to test endless variations via savepoints. Long transactions carry locking, snapshot, and resource costs.

## 7. Multiple Nested Savepoints

A transaction can have multiple savepoints:

~~~sql
BEGIN;

-- A: confirm order 101.
UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

SAVEPOINT sau_a;

-- B: confirm order 102.
UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 102;

SAVEPOINT sau_b;

-- C: add service.
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1301, 101, 'GOI_QUA', 30000);

-- Cancel C, keep A and B.
ROLLBACK TO SAVEPOINT sau_b;
RELEASE SAVEPOINT sau_b;

-- Cancel B, leave A.
ROLLBACK TO SAVEPOINT sau_a;
RELEASE SAVEPOINT sau_a;

SELECT id, trang_thai
FROM don_hang_sp
WHERE id IN (101, 102)
ORDER BY id;

ROLLBACK;
~~~

At the SELECT inside the transaction, order 101 is confirmed; order 102 is still MOI; service 1301 is absent. Full ROLLBACK afterward restores everything to pre-transaction state.

### 7.1. Rolling Back to an Older Marker Removes Newer Markers

Suppose:

~~~text
BEGIN
  SAVEPOINT a
    SAVEPOINT b
      SAVEPOINT c
~~~

When running **ROLLBACK TO b** in PostgreSQL:

- Changes after b are undone.
- Savepoints created **after b** (here, c) are discarded.
- **b still exists** and can be rolled back to again.
- **a still exists**.

When running **RELEASE b**, PostgreSQL discards b and markers created after b, without undoing data changes remaining in the transaction. Marker a can still undo changes made after it.

### 7.2. Tracking Savepoint Lifetimes

| Action | Markers Still Referenceable Afterward |
| --- | --- |
| Create a, then b, then c | a, b, c |
| ROLLBACK TO b | a, b |
| RELEASE b | a |
| ROLLBACK TO a | a |
| COMMIT or full ROLLBACK | None; transaction has ended |

Savepoints form a chronological stack, not three independent copies of the database.

## 8. Duplicate Savepoint Names

Duplicate savepoint names can be handled **differently across DBMSs**.

In PostgreSQL, creating a new savepoint with the same name **shadows** the older one when referenced by name; releasing the most recent one exposes the older same-named savepoint again per PostgreSQL rules.

~~~sql
BEGIN;

SAVEPOINT thu;
UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

SAVEPOINT thu;
UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 102;

ROLLBACK TO SAVEPOINT thu;  -- Most recent "thu" marker.
RELEASE SAVEPOINT thu;

ROLLBACK TO SAVEPOINT thu;  -- Older "thu" marker.
RELEASE SAVEPOINT thu;

ROLLBACK;
~~~

In MySQL, a savepoint with the same name **replaces** the old same-named marker under InnoDB rules. Oracle repositions the same-named savepoint; SQL Server also targets the most recent matching marker.

**Recommendation:** use clear, distinct names within a transaction, especially when frameworks or libraries also create savepoints automatically.

## 9. Recovering from SQL Errors in PostgreSQL

In PostgreSQL, if an SQL statement encounters an error inside a transaction, the transaction normally enters an **aborted** state: subsequent ordinary commands are rejected with a message like:

~~~text
current transaction is aborted,
commands ignored until end of transaction block
~~~

If a valid savepoint was created before the error, **ROLLBACK TO** can restore the transaction state so remaining permitted work can continue.

### 9.1. Foreign Key Error Example

Run the snippets below sequentially on **the same connection**, without combining them into an automated script configured to stop on first error:

~~~sql
BEGIN;

UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

SAVEPOINT truoc_tuy_chon;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1401, 101, 'GOI_QUA', 30000);
~~~

The next statement **intentionally fails** because order 999 does not exist:

~~~sql
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1402, 999, 'BAO_HIEM', 10000);
~~~

After PostgreSQL reports the error, run:

~~~sql
ROLLBACK TO SAVEPOINT truoc_tuy_chon;

SELECT id FROM dich_vu_sp WHERE id IN (1401, 1402);
SELECT id, trang_thai FROM don_hang_sp WHERE id = 101;

RELEASE SAVEPOINT truoc_tuy_chon;
ROLLBACK;
~~~

Inside the transaction after rollback-to:

- Service 1401 (inserted successfully yet **after the marker**) is also undone.
- Service 1402 was not created due to the foreign key violation.
- Order 101 remains DA_XAC_NHAN because it was modified **before the marker**.
- The transaction can execute SQL normally again.

**Client note:** some tools such as `psql` with stop-on-error, migration runners, ORMs, or drivers may abort a batch on receiving an error. Applications must catch the exception and explicitly send ROLLBACK TO on the right connection when the error class allows continuing.

### 9.2. You Cannot Create a Marker After an Error to Rescue the Past

If a PostgreSQL transaction is already aborted and **no savepoint existed** before the error, you cannot create a new savepoint and roll back to it to recover pre-error state. Standard recovery is **ROLLBACK the whole transaction and start over**.

Markers must be set **before operations that might need undoing**.

### 9.3. RELEASE Does Not Fix an Error

After an error, **RELEASE p** is not a substitute for **ROLLBACK TO p**. Release does not undo the offending statement. In PostgreSQL, when a transaction is aborted, you must use a valid recovery command such as ROLLBACK TO a pre-error savepoint or full ROLLBACK.

### 9.4. Not Every Error Is Recoverable with a Savepoint

Some errors drop the connection, terminate the backend, force the server to abort the transaction, or leave the transaction uncontinuable. In those cases, no live transaction remains to roll back to a marker.

Therefore, programs must classify **recoverable constraint errors**, **contention errors needing retry**, and **fatal transaction/connection failures**, rather than silently ignoring every `SQLException`.

## 10. Statement Atomicity vs. Rolling Back a Group of Statements

Suppose an operation has three statements:

~~~text
SAVEPOINT p
  INSERT A
  UPDATE B
  INSERT C
~~~

If INSERT C fails, **ROLLBACK TO p** undoes A and B as well since they succeeded after p. This is useful when canceling **the whole group**.

If the requirement is **keep A and B while canceling only C**, place another savepoint **right before C**, or restructure the groups by design.

~~~sql
BEGIN;

SAVEPOINT truoc_nhom;
UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

SAVEPOINT truoc_dich_vu;
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1501, 101, 'GOI_QUA', 30000);

ROLLBACK TO SAVEPOINT truoc_dich_vu;
RELEASE SAVEPOINT truoc_dich_vu;

-- Order confirmation step remains in the transaction.
SELECT id, trang_thai FROM don_hang_sp WHERE id = 101;

ROLLBACK TO SAVEPOINT truoc_nhom;
RELEASE SAVEPOINT truoc_nhom;
ROLLBACK;
~~~

Each savepoint protects a **temporal scope** starting from marker creation, rather than selectively picking rows belonging to a business feature.

## 11. SAVEPOINT Is Not a Nested COMMIT

People sometimes call savepoints "nested transactions." The phrase is convenient yet **not completely accurate**.

| Property | Savepoint | True Independent Transaction |
| --- | --- | --- |
| Has its own rollback point | Yes | Yes |
| Commits durably without parent transaction | **No** | Possibly, depending on mechanism |
| Undone by parent transaction full ROLLBACK | **Yes** | Not necessarily for autonomous transactions |
| Belongs to same connection/parent transaction | Yes | May differ depending on model |
| Used to protect an optional statement group | Suitable | Often overkill and risks consistency |

Example:

~~~text
BEGIN
  Update A
  SAVEPOINT p
    Update B
  RELEASE p
  Update C
ROLLBACK
~~~

Result: **A, B, and C are all canceled**. RELEASE does not turn B into committed data.

### 11.1. Calling BEGIN Again Does Not Substitute for SAVEPOINT

In PostgreSQL, issuing BEGIN while a transaction is already open does not start an independent inner transaction with its own rollback. In SQL Server, multiple `BEGIN TRANSACTION` statements increment `@@TRANCOUNT`, yet should likewise not be mistaken for fully independent nested commits.

To roll back a segment inside a transaction, use the DBMS's savepoint mechanism.

## 12. Business Boundaries: Money Transfer Example

Transferring 100,000 from An to Binh has **two mandatory steps**:

1. Deduct 100,000 from An;
2. Add 100,000 to Binh.

Both steps **must succeed together** per transfer business logic. Adding a service or note can be an optional step **after both mandatory steps**.

~~~sql
BEGIN;

UPDATE tai_khoan_sp
SET so_du = so_du - 100000
WHERE id = 1 AND so_du >= 100000;

UPDATE tai_khoan_sp
SET so_du = so_du + 100000
WHERE id = 2;

SAVEPOINT truoc_tuy_chon;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1601, 101, 'GOI_QUA', 10000);

ROLLBACK TO SAVEPOINT truoc_tuy_chon;
RELEASE SAVEPOINT truoc_tuy_chon;

SELECT id, so_du FROM tai_khoan_sp ORDER BY id;

ROLLBACK;
~~~

Right before the full ROLLBACK, the two balances are **400,000** and **300,000**, totaling 700,000; service 1601 has been canceled.

**Warning:** this illustrates savepoint placement, **not a production financial program**. A real application must check affected row counts after each UPDATE, protect concurrent operations, write balanced ledger entries, prevent duplicate execution, handle locks/idempotency, and enforce all business constraints.

If the debit affects **0 rows** due to insufficient funds, never proceed to credit as if the transfer succeeded.

### 12.1. A Dangerous Way to Place a Marker

~~~text
BEGIN
Deduct 100,000 from An
SAVEPOINT p
Credit 100,000 to Binh
If credit fails: ROLLBACK TO p
COMMIT
~~~

Following that approach risks **committing the debit while discarding the credit**. SAVEPOINT syntax cannot substitute for defining the **atomic boundary of the business operation**.

## 13. Importing Data with Optional Steps

During bulk imports, each record sometimes has a non-critical supplemental part. You can set a savepoint before the optional part and choose whether to keep or roll back that part.

~~~sql
BEGIN;

SAVEPOINT dich_vu_mot;
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1701, 101, 'GOI_QUA', 30000);
RELEASE SAVEPOINT dich_vu_mot;

SAVEPOINT dich_vu_hai;
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1702, 101, 'BAO_HIEM', 10000);
RELEASE SAVEPOINT dich_vu_hai;

SAVEPOINT dich_vu_ba;
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1703, 101, 'THIEP_CHUC_MUNG', 5000);
ROLLBACK TO SAVEPOINT dich_vu_ba;
RELEASE SAVEPOINT dich_vu_ba;

SELECT id, ma_dich_vu
FROM dich_vu_sp
WHERE id IN (1701, 1702, 1703)
ORDER BY id;

ROLLBACK;
~~~

Inside the transaction, only the first two services exist; the third was rolled back. If COMMIT were called, the first two would persist.

### 13.1. One Savepoint per Row Is Not Always Ideal

With millions of rows, creating too many savepoints in a long transaction increases metadata overhead, lock retention time, and transaction resource consumption. Consider instead:

- Validating and normalizing before writing;
- Using staging tables to classify valid rows;
- Batching and committing at appropriate boundaries;
- Using upsert / conflict-ignore mechanisms where business-valid;
- Using native bulk-insert features with per-row error reporting from the tool/driver.

If the requirement is **whole file succeeds or whole file fails**, never commit batch by batch arbitrarily. If partial success is allowed, **clearly report succeeded rows, failed rows, and recovery steps**.

### 13.2. Where Should Error Logs Be Written?

Error logs INSERTed in **the same transaction** can still be wiped out by a full ROLLBACK, even if the log segment was RELEASEd from a savepoint. To durably record logs when the main transaction fails, design logging **after the transaction** or via an appropriate independent mechanism; weigh consistency between logs and data carefully.

## 14. SAVEPOINT Does Not Disable Constraints

UNIQUE, FOREIGN KEY, CHECK, and NOT NULL constraints still apply inside a transaction. A savepoint only helps **revert to before an invalid operation**, not make that operation valid.

~~~sql
BEGIN;
SAVEPOINT truoc_dich_vu;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (1801, 101, 'GOI_QUA', 30000);

-- If executed, the next statement violates UNIQUE (don_hang_id, ma_dich_vu):
-- INSERT INTO dich_vu_sp
--     (id, don_hang_id, ma_dich_vu, phi)
-- VALUES (1802, 101, 'GOI_QUA', 40000);

ROLLBACK TO SAVEPOINT truoc_dich_vu;
RELEASE SAVEPOINT truoc_dich_vu;
ROLLBACK;
~~~

Reverting to before INSERT 1801 removes that UNIQUE pair from the transaction, so a different value can be attempted if no external conflict exists.

### 14.1. Constraints Can Be Checked at COMMIT

PostgreSQL supports **DEFERRABLE constraints** for eligible constraint types. Some violations may be checked late when switching constraint modes or at COMMIT.

If a violation surfaces only as the transaction prepares to finish, you cannot assume an opportunity to "roll back to a savepoint after COMMIT." When business logic needs early detection for savepoint handling, you may have to **explicitly check constraints at an appropriate time before COMMIT**, within DBMS limits.

## 15. SAVEPOINT and Locking

Rolling back to a savepoint can affect **locks** acquired inside the transaction. This varies noticeably across DBMSs.

### 15.1. PostgreSQL

In PostgreSQL, locks acquired **after a savepoint** can generally be released when rolling back to that marker, while locks acquired **before the marker** remain held per transaction rules.

~~~sql
BEGIN;

SELECT id FROM don_hang_sp WHERE id = 101 FOR UPDATE;

SAVEPOINT sau_khoa_101;

SELECT id FROM don_hang_sp WHERE id = 102 FOR UPDATE;

ROLLBACK TO SAVEPOINT sau_khoa_101;
RELEASE SAVEPOINT sau_khoa_101;

ROLLBACK;
~~~

Never assume that after ROLLBACK TO, the transaction holds zero locks: the lock on row 101 acquired **before the marker** remains active.

### 15.2. MySQL/InnoDB

In InnoDB, ROLLBACK TO SAVEPOINT reverts data, yet **does not necessarily release all in-memory row locks acquired after the savepoint**. Locks involving newly inserted rows also have specific rules. Therefore, never copy PostgreSQL lock-release assumptions over to MySQL.

### 15.3. SQL Server

SQL Server has its own rules: rolling back to a savepoint may release locks acquired after the marker, **except for certain lock escalations and conversions**, which do not necessarily revert to prior levels. Moreover, a transaction can enter an uncommittable state that rollback-to cannot rescue.

### 15.4. Savepoints Do Not Prevent Lost Updates

If two transactions modify the same row, savepoints do not automatically solve **lost updates**, deadlocks, phantoms, or race conditions. You still need locks, version columns, affected-row checks, proper isolation levels, and solid concurrency design.

## 16. What Is NOT Reverted?

A savepoint manages only the database transaction scope. Not every effect occurring after a savepoint can be rolled back.

| Effect | Does ROLLBACK TO revert it? | Reason |
| --- | --- | --- |
| Regular transaction INSERT/UPDATE/DELETE rows | Normally **Yes** if after marker | Data lives inside the transaction |
| PostgreSQL sequence values fetched via `nextval()` | **No** | Sequence allocation does not roll back like row DML |
| Emails already sent | **No** | Email server is outside the database |
| HTTP requests already made | **No** | External API has its own transaction |
| Files written to the filesystem | **Not automatically** | Outside SQL transaction |
| Committed changes from another session | **No** | Not part of current transaction |
| DDL causing implicit COMMIT | **Not as expected** | Transaction/marker may already have closed |
| Committed Oracle autonomous transaction | **Not part of parent transaction** | Has independent commit boundary |

### 16.1. Sequences Do Not Wind Backward

PostgreSQL example:

~~~sql
CREATE TEMP SEQUENCE so_demo_sp START WITH 1;

BEGIN;
SAVEPOINT truoc_cap_so;

SELECT nextval('so_demo_sp') AS so_dau;

ROLLBACK TO SAVEPOINT truoc_cap_so;
RELEASE SAVEPOINT truoc_cap_so;

SELECT nextval('so_demo_sp') AS so_tiep;

ROLLBACK;
~~~

The subsequent call does not return the first number again. Gaps in sequences/IDENTITY columns can appear whenever transactions or savepoints roll back. Never use savepoints to "guarantee gapless sequential IDs."

### 16.2. Emails Cannot Be Recalled via ROLLBACK TO

~~~text
BEGIN
  SAVEPOINT p
  UPDATE order
  Send "order confirmed" email
  ROLLBACK TO p
COMMIT
~~~

The database will not keep the UPDATE, yet the email **was already sent**. When DB changes must align with notifications, consider a **transactional outbox**, idempotency, and post-commit dispatch; savepoints do not replace cross-system consistency design.

## 17. DDL and Implicit COMMIT

### 17.1. PostgreSQL: Many DDLs Are Transactional

In PostgreSQL, many common DDLs can be rolled back inside a transaction:

~~~sql
BEGIN;
SAVEPOINT truoc_bang_thu;

CREATE TEMP TABLE bang_thu_sau_savepoint (
    id INTEGER PRIMARY KEY
);

ROLLBACK TO SAVEPOINT truoc_bang_thu;
RELEASE SAVEPOINT truoc_bang_thu;
ROLLBACK;
~~~

The temporary table created after the marker is reverted and no longer exists after ROLLBACK TO. **However, not all PostgreSQL commands are permitted inside a transaction block**, especially certain administrative commands.

### 17.2. MySQL and Oracle: Many DDLs Trigger Implicit COMMIT

Many **CREATE TABLE, ALTER TABLE**, and other DDL statements in MySQL or Oracle cause an **implicit COMMIT** per server rules. When that happens, a savepoint created before the DDL is gone and cannot be rolled back to as expected.

~~~sql
-- Do not treat this as a cross-DBMS portable pattern:
-- BEGIN;
-- SAVEPOINT p;
-- ALTER TABLE ...;
-- ROLLBACK TO SAVEPOINT p;
~~~

Verify transactional DDL support for your exact **DBMS and version**, especially during schema migrations.

## 18. MySQL/InnoDB and MariaDB

For tables using a transactional storage engine such as InnoDB:

~~~sql
START TRANSACTION;

UPDATE don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

SAVEPOINT truoc_dich_vu;

INSERT INTO dich_vu
    (id, don_hang_id, ma_dich_vu, phi)
VALUES
    (1901, 101, 'GOI_QUA', 30000);

ROLLBACK TO SAVEPOINT truoc_dich_vu;
RELEASE SAVEPOINT truoc_dich_vu;

COMMIT;
~~~

This is a **MySQL/MariaDB example**, assuming the tables already exist. Core syntax for SAVEPOINT, ROLLBACK TO, and RELEASE closely resembles PostgreSQL.

Key points to watch:

- Requires an **active transaction**; start explicitly via START TRANSACTION or suitable autocommit configuration.
- Tables must use a **transaction-capable engine**. Never assume every engine rolls back data.
- If a SAVEPOINT with the same name already exists, MySQL **replaces the old marker**.
- Many DDLs trigger an **implicit COMMIT**.
- InnoDB has **different row-lock release/retention rules** from PostgreSQL after rollback-to.
- Never confuse RELEASE SAVEPOINT with committing the outermost transaction.

## 19. SQL Server: SAVE TRANSACTION Instead of SAVEPOINT

SQL Server uses **SAVE TRANSACTION** to create a marker, and **ROLLBACK TRANSACTION marker_name** to revert to it:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.DonHang
SET TrangThai = N'DA_XAC_NHAN'
WHERE Id = 101;

SAVE TRANSACTION TruocDichVu;

INSERT INTO dbo.DichVu
    (Id, DonHangId, MaDichVu, Phi)
VALUES
    (2001, 101, N'GOI_QUA', 30000);

ROLLBACK TRANSACTION TruocDichVu;

COMMIT TRANSACTION;
~~~

This is **T-SQL**, not runnable on PostgreSQL. SQL Server **has no direct RELEASE SAVEPOINT equivalent** in standard SQL syntax.

### 19.1. SAVE TRANSACTION Does Not Increment @@TRANCOUNT

~~~sql
BEGIN TRANSACTION;
SAVE TRANSACTION p;
ROLLBACK TRANSACTION p;
COMMIT TRANSACTION;
~~~

SAVE TRANSACTION is not a true nested BEGIN TRANSACTION. **ROLLBACK TRANSACTION p** does not decrement `@@TRANCOUNT` the way rolling back the full transaction does.

### 19.2. XACT_STATE and Unrecoverable Local Errors

SQL Server provides the `XACT_STATE()` function:

| Value | Transaction State | Interpretation |
| ---: | --- | --- |
| 1 | Active, committable transaction | Can consider rolling back to a valid savepoint |
| 0 | No active transaction | No savepoint transaction to roll back |
| -1 | Uncommittable transaction | Cannot rollback-to and commit; must roll back completely |

Handling pattern inside a T-SQL CATCH block (must align with **who owns the transaction**):

~~~sql
IF XACT_STATE() = 1
BEGIN
    ROLLBACK TRANSACTION TruocDichVu;
END
ELSE IF XACT_STATE() = -1
BEGIN
    ROLLBACK TRANSACTION;
END;
~~~

Certain errors—especially under `XACT_ABORT` settings and corresponding behaviors—place the transaction into an uncommittable state. Never assume **every error in TRY...CATCH can be rescued by a savepoint**. If a procedure runs inside a caller's transaction, avoid arbitrarily rolling back or committing the caller's transaction without an explicit contract.

### 19.3. Duplicate Marker Names and Limitations

SQL Server permits duplicate marker names; `ROLLBACK TRANSACTION` by name typically targets the most recent matching marker. Savepoints have limitations inside distributed transactions; consult official docs when using TransactionScope or distributed transactions.

## 20. Oracle Database: SAVEPOINT and ROLLBACK TO

Oracle uses the pattern:

~~~sql
-- Assumes DON_HANG and DICH_VU tables already exist.
UPDATE don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;

SAVEPOINT truoc_dich_vu;

INSERT INTO dich_vu
    (id, don_hang_id, ma_dich_vu, phi)
VALUES
    (2101, 101, 'GOI_QUA', 30000);

ROLLBACK TO SAVEPOINT truoc_dich_vu;

COMMIT;
~~~

Oracle **has no direct RELEASE SAVEPOINT statement like PostgreSQL**. Savepoints are managed inside the transaction; full commit/rollback invalidates all markers.

In Oracle SQL, DML normally starts a transaction per Oracle rules; do not copy PostgreSQL's **BEGIN;** into Oracle expecting equivalent transaction-start syntax. In PL/SQL, **BEGIN ... END** is a block structure, different from PostgreSQL's `BEGIN TRANSACTION`.

### 20.1. Oracle and DDL

Many Oracle DDLs perform an **implicit COMMIT**. If you create a savepoint and then run a committing DDL, you cannot roll back to the earlier marker as if DDL were an ordinary PostgreSQL transactional change.

### 20.2. Autonomous Transactions

An **autonomous transaction** in PL/SQL can commit independently. If a procedure or trigger uses that mechanism, rolling back to a savepoint in the calling transaction **does not undo changes already committed by the autonomous transaction**. This is a critical distinction when systems maintain independent audit/log tables.

## 21. SQLite: When Outermost RELEASE Can COMMIT

SQLite supports:

~~~sql
BEGIN;

SAVEPOINT p;
-- SQLite changes.
ROLLBACK TO SAVEPOINT p;
RELEASE SAVEPOINT p;

COMMIT;
~~~

When SAVEPOINT sits inside a transaction opened by BEGIN, releasing p **does not commit the outer transaction**.

However, SQLite has a special rule: **an outermost SAVEPOINT, when no BEGIN is active**, can **start a transaction automatically**:

~~~sql
-- SQLite, with no BEGIN before this block.
SAVEPOINT transaction_ngoai_cung;

INSERT INTO don_hang (id, trang_thai)
VALUES (2201, 'MOI');

RELEASE SAVEPOINT transaction_ngoai_cung;
~~~

In that case, releasing the outermost savepoint **can commit the transaction it started**.

Distinguish clearly:

| SQLite | Effect of RELEASE |
| --- | --- |
| SAVEPOINT p inside BEGIN ... COMMIT | Only removes marker p; the BEGIN transaction stays open |
| SAVEPOINT p outside BEGIN, acting as outermost transaction starter | Outermost RELEASE can end/commit the transaction |
| ROLLBACK TO p | Reverts to p, **does not end the transaction**, retains marker per SQLite rules |

SQLite has its own writer locking and error-handling behavior. Do not assume SQLite supports every nested DML CTE or row-level locking feature like PostgreSQL.

## 22. Syntax and Semantics Comparison Table

| Aspect | PostgreSQL | MySQL/InnoDB | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Create marker | `SAVEPOINT p` | `SAVEPOINT p` | `SAVE TRANSACTION p` | `SAVEPOINT p` | `SAVEPOINT p` |
| Revert to marker | `ROLLBACK TO SAVEPOINT p` | `ROLLBACK TO SAVEPOINT p` | `ROLLBACK TRANSACTION p` | `ROLLBACK TO SAVEPOINT p` | `ROLLBACK TO SAVEPOINT p` |
| Direct RELEASE SAVEPOINT? | Yes | Yes | **No** | **No** | Yes |
| Keeps transaction open on revert? | Yes | Yes | Yes if transaction still valid | Yes | Yes |
| Releasing inner marker commits parent? | No | No | N/A | N/A | No |
| SAVEPOINT outside BEGIN opens transaction? | Not in standard usage | Requires active transaction | Requires transaction | Transactions managed by DML | **Yes** |
| DDL usually causes implicit COMMIT? | Many DDLs transactional, with exceptions | Yes in many cases | Depends on command/settings | Yes in many cases | Many DDLs transactional, with exceptions |
| Post-SQL-error recovery rules? | Errors usually abort transaction; use ROLLBACK TO pre-error | Depends on error/engine | Check XACT_STATE | Per Oracle rules | Per error type/conflict mode |

Do not merely rename statements when switching DBMSs: examine **error rules, transaction states, DDL, locks, duplicate names, and driver support**.

## 23. Java/JDBC: Managing Savepoints via Connection

In Java, JDBC provides:

- `Connection.setAutoCommit(false)`;
- `Connection.setSavepoint(name)`;
- `Connection.rollback(savepoint)`;
- `Connection.releaseSavepoint(savepoint)`;
- `Connection.commit()` or `Connection.rollback()`.

Java example using PostgreSQL and temporary tables on the same connection:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Savepoint;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class XuLyGiaoDich {
    public static void xacNhan(DataSource ds, int donId)
            throws SQLException {
        try (Connection conn = ds.getConnection()) {
            boolean oldAutoCommit = conn.getAutoCommit();
            conn.setAutoCommit(false);

            try {
                // Mandatory part.
                try (PreparedStatement ps = conn.prepareStatement(
                        "UPDATE don_hang_sp " +
                        "SET trang_thai = 'DA_XAC_NHAN' " +
                        "WHERE id = ? AND trang_thai = 'MOI'")) {
                    ps.setInt(1, donId);
                    int count = ps.executeUpdate();
                    if (count != 1) {
                        throw new SQLException(
                                "Failed to confirm exactly one order");
                    }
                }

                // Gift wrapping allowed to be skipped on data error.
                Savepoint beforeOptional =
                        conn.setSavepoint("truoc_goi_qua");

                try {
                    try (PreparedStatement ps = conn.prepareStatement(
                            "INSERT INTO dich_vu_sp " +
                            "(id, don_hang_id, ma_dich_vu, phi) " +
                            "VALUES (?, ?, ?, ?)")) {
                        ps.setInt(1, 2301);
                        ps.setInt(2, donId);
                        ps.setString(3, "GOI_QUA");
                        ps.setBigDecimal(4,
                            new java.math.BigDecimal("30000"));
                        ps.executeUpdate();
                    }
                    conn.releaseSavepoint(beforeOptional);
                } catch (SQLException optionalError) {
                    // Only do this when business rules truly allow
                    // skipping the optional part and the error is recoverable.
                    conn.rollback(beforeOptional);
                    conn.releaseSavepoint(beforeOptional);
                }

                conn.commit();
            } catch (SQLException | RuntimeException mainError) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    mainError.addSuppressed(rollbackError);
                }
                throw mainError;
            } finally {
                conn.setAutoCommit(oldAutoCommit);
            }
        }
    }
}
~~~

This is a **conceptual JDBC pattern**, not drop-in production code for every DBMS. It assumes the driver supports named savepoints/release, gift wrapping may genuinely be omitted, the connection points to the right database, and temp tables exist in that session. In real applications, classify the `SQLException` before deciding to roll back only the optional part.

### 23.1. Do Not Swallow Every SQLException

A data constraint error on an optional step can be handled locally. However, lost connections, backend termination, aborted transactions, or severe system errors must **propagate to the transaction-handling layer**, never be silently ignored and reported as success.

### 23.2. Same Connection

A savepoint belongs to **one connection's transaction**. If connection A creates a savepoint, connection B **cannot** roll back to it. When using a connection pool, ORM, or transaction manager, let a single **transaction owner** coordinate the connection and commit boundary.

### 23.3. `releaseSavepoint` Depends on Driver/DBMS

JDBC defines the release API, yet SQL Server and Oracle lack a direct `RELEASE` SQL equivalent. Check driver behavior and support if your code targets multiple DBMSs.

### 23.4. Auto-Commit During Cleanup

Some drivers may commit an open transaction when switching from auto-commit `false` to `true`. Therefore, before restoring connection mode, ensure the **transaction has already been explicitly committed or rolled back**. Avoid letting cleanup exceptions mask the original error; with connection pools, also ensure connections never return to the pool in an ambiguous transaction state.

## 24. Frameworks/ORMs and Nested Transactions

A framework may expose **nested transaction** syntax implemented underneath via savepoints:

~~~text
Outer transaction:
  UPDATE order
  Nested scope:
    INSERT service
    If error: roll back nested scope
  COMMIT outer transaction
~~~

When the nested scope "commits," the framework may merely **release a savepoint**. That means data still rolls back if the outer transaction is aborted. **An API method named `commit` does not prove a durable commit** when it represents a nested scope.

### 24.1. PostgreSQL PL/pgSQL Uses EXCEPTION Blocks

In PL/pgSQL, **BEGIN ... EXCEPTION ... END** blocks use a subtransaction mechanism to undo changes inside the block when catching errors:

~~~sql
-- PostgreSQL pattern.
DO $$
BEGIN
    UPDATE don_hang_sp
    SET trang_thai = 'DA_XAC_NHAN'
    WHERE id = 101;

    BEGIN
        INSERT INTO dich_vu_sp
            (id, don_hang_id, ma_dich_vu, phi)
        VALUES (2401, 999, 'GOI_QUA', 30000);
    EXCEPTION WHEN foreign_key_violation THEN
        RAISE NOTICE 'Invalid optional service';
    END;
END
$$;
~~~

The invalid-FK INSERT inside the inner block is undone by the EXCEPTION mechanism, while the UPDATE outside the inner block can be kept if the main transaction succeeds.

**This is not manual SQL savepoint syntax inside PL/pgSQL.** In PostgreSQL, PL/pgSQL does not use `SAVEPOINT`/`ROLLBACK TO`/`RELEASE` statements directly the way clients send them; EXCEPTION blocks are the appropriate equivalent for local error handling.

To test DO without mutating sample data, invoke it inside a client-opened transaction and then ROLLBACK.

## 25. Isolation, Snapshots, and Data Visibility

A savepoint is not a **snapshot of the entire system state at a point in time**. It mainly tracks modifications made by the current transaction.

Example:

~~~text
Transaction A:
  BEGIN
  SAVEPOINT p
  SELECT ...

Transaction B:
  UPDATE a row
  COMMIT

Transaction A:
  ROLLBACK TO p
  SELECT ...
~~~

At **READ COMMITTED**, each statement in PostgreSQL can observe newly committed data from other transactions, so a SELECT after rolling back to the marker does not necessarily return the exact same rows read earlier.

At **REPEATABLE READ** and **SERIALIZABLE**, the isolation level's snapshot/conflict rules apply; SAVEPOINT does not turn a transaction into a time machine across all database states.

Distinguish three needs:

| Need | Relevant Tool |
| --- | --- |
| Undo part of the current transaction's own changes | SAVEPOINT and ROLLBACK TO |
| Control concurrency between transactions | Locks, isolation, versioning, constraints |
| Recover database after incidents or to a historical timestamp | Backups, point-in-time recovery, audit logs, system snapshots |

Never use SAVEPOINT as a substitute for backups.

## 26. Performance and Transaction Boundaries

SAVEPOINT does not make a transaction shorter. A long-running transaction with many savepoints can still:

- Hold locks and create lock waits;
- Add metadata and subtransaction overhead;
- Impede cleanup of old row versions in MVCC engines;
- Make rollbacks heavier and more expensive;
- Accumulate large amounts of uncommitted work;
- Increase risk when workflows call APIs or wait on user input.

### 26.1. One Million Rows: Savepoints or Batch Commits?

**Strategy A:** one long transaction creating a savepoint every 1,000 rows. If the outer transaction rolls back, **all uncommitted changes can be lost**.

**Strategy B:** process 1,000 rows per separate transaction, committing each batch. Committed batches **are not rolled back by another batch**, yet the overall job **no longer has all-or-nothing atomicity**.

| Goal | SAVEPOINT in One Transaction | Per-Batch COMMIT |
| --- | --- | --- |
| Undo an optional step | Ideal | Not a direct tool |
| Preserve atomicity of a large transaction | Possible, yet resource-heavy | No, if committing per batch |
| Durable progress between batches | Not until outer commit | Yes, after each commit |
| Reduce transaction duration | No | Yes |
| Local error retry | Yes, if marker set and error recoverable | Yes, by retrying the batch transaction |

Choose the tool based on **business and operational requirements**, not because a savepoint sounds like a "temporary commit."

## 27. Common Mistakes

| Mistake | Why It Is Wrong | Proper Practice |
| --- | --- | --- |
| "SAVEPOINT is a local commit." | Markers do not durably confirm data. | Only outermost transaction COMMIT confirms changes. |
| "RELEASE undoes changes after the marker." | Release removes the marker without reverting data. | Use ROLLBACK TO to revert. |
| "ROLLBACK TO ends the transaction." | It keeps the transaction open. | Use bare ROLLBACK to abort everything. |
| "ROLLBACK TO deletes the marker itself." | PostgreSQL retains the marker. | Call RELEASE when no longer needed. |
| "You can still roll back to a marker after RELEASE." | The marker is gone. | Create a new marker before protected work. |
| "You can still roll back to an old marker after COMMIT." | Savepoints expire when the transaction ends. | Roll back only inside an active transaction. |
| "Create a marker after a PostgreSQL error to rescue." | The error may already have aborted the transaction. | Place the marker **before** the risky step. |
| "Just run RELEASE after an error." | Release cannot rescue an aborted transaction. | ROLLBACK TO a valid pre-error marker. |
| "Rollback-to rescues every error." | The connection or transaction may be fatally broken. | Classify errors; full rollback/retry when needed. |
| "Keeping half a money transfer is fine." | Violates business atomic boundaries. | Place markers outside mandatory change groups. |
| "Sequences wind back on rollback." | PostgreSQL sequences do not roll back like row DML. | Accept gaps in IDs. |
| "Sent emails can be recalled via ROLLBACK TO." | Email sits outside the DB. | Outbox/idempotency or post-commit dispatch. |
| "All locks are released after rollback-to." | Pre-marker locks and DBMS exceptions remain. | Understand engine-specific lock semantics. |
| "DDL rolls back in all DBMSs." | MySQL/Oracle implicitly commit many DDLs. | Verify each DDL command type. |
| "SQL Server uses SAVEPOINT p." | SQL Server uses `SAVE TRANSACTION p`. | Write proper T-SQL syntax. |
| "SQL Server has RELEASE SAVEPOINT." | No direct equivalent exists. | Manage markers via transaction lifecycle. |
| "SQL Server XACT_STATE=-1 can still COMMIT after rollback-to." | The transaction is uncommittable. | Perform a full rollback. |
| "Outermost SQLite RELEASE never commits." | SAVEPOINT outside BEGIN can open a transaction. | Distinguish outermost vs. nested markers. |
| "Duplicate names behave identically everywhere." | PostgreSQL, MySQL, and Oracle differ in semantics. | Use unique names. |
| "Savepoints work across another connection." | Markers belong to the creating connection's transaction. | Keep operations on the same connection. |
| "Many savepoints substitute for multiple commits." | Savepoints are not durable; transaction stays long. | Design proper transaction/batch scopes. |

## 28. Hands-On Exercises with Solutions

Exercises use the PostgreSQL tables from Section 3 unless another dialect is specified. Statements ending in **ROLLBACK** restore the sample data. If you ran a COMMIT example earlier, the actual session state may differ from the initial state.

### Exercise 1. Rollback Scope

Given: BEGIN; change A; SAVEPOINT p; change B; ROLLBACK TO p. **Question:** Do A and B remain?

**Solution:** A remains in the transaction; B is undone; the transaction stays open. COMMIT would persist A, whereas full ROLLBACK cancels A too.

### Exercise 2. Keep Order Confirmation, Discard Service

**Requirement:** UPDATE order 102 and insert service 2802; roll back only the service.

~~~sql
BEGIN;
UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 102;

SAVEPOINT truoc_goi_qua;
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (2802, 102, 'GOI_QUA', 30000);

ROLLBACK TO SAVEPOINT truoc_goi_qua;
RELEASE SAVEPOINT truoc_goi_qua;

SELECT trang_thai FROM don_hang_sp WHERE id = 102;
SELECT id FROM dich_vu_sp WHERE id = 2802;
ROLLBACK;
~~~

**Solution:** Before the final ROLLBACK, order 102 is DA_XAC_NHAN and service 2802 is absent. The final ROLLBACK cancels the confirmation status as well.

### Exercise 3. RELEASE Is Not COMMIT

~~~sql
BEGIN;
SAVEPOINT p;
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (2803, 101, 'GOI_QUA', 30000);
RELEASE SAVEPOINT p;
ROLLBACK;
~~~

**Question:** after completion, does row 2803 exist?

**Answer:** No. RELEASE removes the marker, yet the full ROLLBACK still cancels the INSERT.

### Exercise 4. Using ROLLBACK TO Twice

**Requirement:** create one marker and test two gift-wrapping prices; roll both attempts back to the same marker.

~~~sql
BEGIN;
SAVEPOINT p;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (2804, 101, 'GOI_QUA', 30000);
ROLLBACK TO SAVEPOINT p;

INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (2805, 101, 'GOI_QUA', 20000);
ROLLBACK TO SAVEPOINT p;

RELEASE SAVEPOINT p;
ROLLBACK;
~~~

**Answer:** Both reverts to marker p are valid in PostgreSQL because ROLLBACK TO retains the marker itself.

### Exercise 5. Already RELEASEd Marker

**Question:** after SAVEPOINT p; RELEASE p; why is ROLLBACK TO p invalid?

**Answer:** Savepoint p was removed from the transaction. To have a separate rollback point, you must create a new savepoint before the relevant statements.

### Exercise 6. Three Savepoints

**Question:** SAVEPOINT a; SAVEPOINT b; SAVEPOINT c; ROLLBACK TO b; which markers remain?

**Answer:** In PostgreSQL, a and b remain, while c is discarded. Changes after b are undone.

### Exercise 7. Rolling Back to the First Marker

**Question:** A occurs before p1, B after p1, C after p2; what happens on ROLLBACK TO p1?

**Answer:** A remains; B and C are undone; p2 (newer than p1) is removed; p1 remains valid.

### Exercise 8. Foreign Key Error

**Question:** a marker was placed before an INSERT service referencing order 999, and PostgreSQL reports an FK violation. Can the transaction continue?

**Answer:** If the savepoint was created before the error and the transaction/connection remains valid, run ROLLBACK TO that marker to restore state and decide whether to continue or abort. Never create a marker after an error expecting to rescue the transaction.

### Exercise 9. Duplicate SAVEPOINT Names

**Question:** should you deliberately reuse the same name for every savepoint in a multi-DBMS application?

**Answer:** No. PostgreSQL shadows/reveals older markers; MySQL replaces older same-named markers; other engines have their own rules. Use descriptive, unique names within the transaction scope.

### Exercise 10. Sequence

**Question:** call nextval after a savepoint and then rollback-to. Is that ID guaranteed to be issued again next time?

**Answer:** No. PostgreSQL sequence allocation does not roll back like normal row data, so IDs may skip.

### Exercise 11. MySQL/InnoDB

**Requirement:** write a MySQL example creating, rolling back to, and releasing a savepoint.

~~~sql
START TRANSACTION;
SAVEPOINT p;
-- DML on an InnoDB table.
ROLLBACK TO SAVEPOINT p;
RELEASE SAVEPOINT p;
COMMIT;
~~~

**Answer:** Valid MySQL syntax; requires an active transaction and transactional storage engine. RELEASE does not commit the outermost transaction.

### Exercise 12. SQL Server

**Requirement:** create savepoint p and roll back to p in T-SQL.

~~~sql
BEGIN TRANSACTION;
SAVE TRANSACTION p;
-- Appropriate DML.
ROLLBACK TRANSACTION p;
COMMIT TRANSACTION;
~~~

**Answer:** SQL Server does not write `SAVEPOINT p` and has no `RELEASE SAVEPOINT` like PostgreSQL.

### Exercise 13. XACT_STATE = -1

**Question:** in SQL Server, the transaction is already uncommittable. Can ROLLBACK TRANSACTION p let you COMMIT the part before p?

**Answer:** No. When `XACT_STATE() = -1`, the transaction cannot commit and requires a full rollback.

### Exercise 14. Oracle

**Question:** does Oracle have `RELEASE SAVEPOINT p` syntax?

**Answer:** There is no direct equivalent syntax in Oracle SQL. Oracle uses `SAVEPOINT p` and `ROLLBACK TO SAVEPOINT p`; markers are released when the transaction ends.

### Exercise 15. SQLite Outside BEGIN

**Question:** why can releasing a savepoint commit in SQLite?

**Answer:** An outermost SAVEPOINT placed when no BEGIN is active can automatically **open a transaction**. Releasing that outermost marker can commit that transaction. When SAVEPOINT sits inside BEGIN, RELEASE does not commit the parent transaction.

### Exercise 16. Sent Email

**Scenario:** after SAVEPOINT p, update an order and send an email; ROLLBACK TO p. Is the email recalled?

**Answer:** No. SQL rollback does not control external mail servers. Use an outbox/idempotency or appropriate post-commit dispatch flow.

### Exercise 17. Money Transfer

**Scenario:** debit An, create savepoint, credit Binh yet credit fails, rollback-to and commit. What is wrong?

**Answer:** Risks committing **only the debit side**; violates transfer atomicity. Both mandatory updates must succeed together or roll back together.

### Exercise 18. Long Transaction

**Question:** one million rows are processed in a single transaction with a savepoint every 1,000 rows. Has each batch been durably committed?

**Answer:** Not yet. Only committing the outermost transaction confirms them. For durable per-batch progress, use separate transaction boundaries and commits, accepting that the whole job is no longer atomic.

### Exercise 19. Intentional COMMIT Example

~~~sql
BEGIN;
UPDATE don_hang_sp
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 103;

SAVEPOINT p;
INSERT INTO dich_vu_sp (id, don_hang_id, ma_dich_vu, phi)
VALUES (2819, 103, 'GOI_QUA', 25000);

ROLLBACK TO SAVEPOINT p;
RELEASE SAVEPOINT p;
COMMIT;
~~~

**Question:** what remains after commit?

**Answer:** Order 103 is confirmed; service 2819 does not exist. Because this exercise **uses COMMIT**, the practice data stays altered from its initial state.

### Exercise 20. Designing Optional-Step Error Handling

**Requirement:** describe a safe sequence when mandatory part A must succeed and optional part B may fail.

**Suggested solution:** BEGIN; execute A and check affected rows; SAVEPOINT before_B; attempt B; if successful, RELEASE where supported; if a permissible data error occurs, ROLLBACK TO before_B, clean up the marker, and record the outcome; on severe error, perform full ROLLBACK; verify end-of-transaction invariants; COMMIT when valid; emit external results only after a reliable committed state.

## 29. Quick Reference Table

| Goal | PostgreSQL | Meaning |
| --- | --- | --- |
| Open transaction | `BEGIN` | Explicit transaction |
| Set marker | `SAVEPOINT p` | Start a rollbackable region |
| Revert to marker | `ROLLBACK TO SAVEPOINT p` | Cancel work after p, keep transaction open |
| Retry from same marker | DML then ROLLBACK TO p again | In PostgreSQL marker p persists |
| Remove marker | `RELEASE SAVEPOINT p` | Does not commit data |
| Accept all remaining changes | `COMMIT` | Ends transaction |
| Cancel everything | `ROLLBACK` | Ends transaction |
| Rescue PostgreSQL transaction after local error | `ROLLBACK TO p` with p set before error | Only if transaction remains valid |
| Set marker in SQL Server | `SAVE TRANSACTION p` | T-SQL syntax |
| Revert to marker in Oracle | `ROLLBACK TO SAVEPOINT p` | Oracle has no direct RELEASE |
| Release outermost SQLite SAVEPOINT outside BEGIN | May commit | Important exception to remember |

## 30. Official Documentation

When implementing, always consult the documentation for your **exact DBMS, version, storage engine, and driver**:

- PostgreSQL: [SAVEPOINT](https://www.postgresql.org/docs/current/sql-savepoint.html), [ROLLBACK TO SAVEPOINT](https://www.postgresql.org/docs/current/sql-rollback-to.html), [RELEASE SAVEPOINT](https://www.postgresql.org/docs/current/sql-release-savepoint.html).
- MySQL: [SAVEPOINT, ROLLBACK TO SAVEPOINT and RELEASE SAVEPOINT](https://dev.mysql.com/doc/refman/8.4/en/savepoint.html), [Implicit Commit](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html).
- SQL Server: [SAVE TRANSACTION](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/save-transaction-transact-sql), [ROLLBACK TRANSACTION](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/rollback-transaction-transact-sql), [XACT_STATE](https://learn.microsoft.com/en-us/sql/t-sql/functions/xact-state-transact-sql).
- Oracle Database: [SAVEPOINT](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/SAVEPOINT.html), [ROLLBACK](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/ROLLBACK.html).
- SQLite: [SAVEPOINT](https://www.sqlite.org/lang_savepoint.html), [Transactions](https://www.sqlite.org/lang_transaction.html).
- Java JDBC: [Connection](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html), [Savepoint](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Savepoint.html).

## 31. Conclusion

**SAVEPOINT, ROLLBACK TO, and RELEASE SAVEPOINT** help divide an SQL transaction into individually revertible segments without breaking the atomic boundary of the outer transaction:

1. Place **SAVEPOINT before steps that might need to be canceled**, guided by business rules.
2. Use **ROLLBACK TO** to undo changes after the marker; in PostgreSQL, the savepoint persists and the transaction stays open.
3. Use **RELEASE** when a marker is no longer needed; surviving changes can still be discarded by a full ROLLBACK.
4. Only **COMMIT** confirms the transaction's remaining changes.
5. After an SQL error, continue from a savepoint only if **the marker existed before the error** and the DBMS/transaction still permits recovery.
6. SAVEPOINT does not revert external side effects, allocated sequences, changes in other transactions, or DDL implicit commits.
7. **SQL Server, Oracle, SQLite, and MySQL have genuine syntax and semantic differences**, notably around RELEASE, transaction states, and locking.
8. Never use savepoints to commit only half of a mandatory operation like a money transfer, nor use them as a substitute for backups or batched commits.

**Core principle:** a savepoint is an **internal rollback path inside an open transaction**, not a completed transaction. Only undo steps that business rules allow canceling individually, then verify and commit the parent transaction deliberately.
