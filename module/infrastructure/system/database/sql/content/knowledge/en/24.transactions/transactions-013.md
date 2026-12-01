# Practicing Money Transfers with Invariant Checks and Rollback in SQL

A money transfer transaction might seem to require only two `UPDATE` statements:

~~~sql
UPDATE tai_khoan SET so_du = so_du - 250 WHERE id = 1;
UPDATE tai_khoan SET so_du = so_du + 250 WHERE id = 2;
~~~

However, simply having two statements execute without error **does not mean the transfer succeeded correctly**. What happens if the sender lacks sufficient funds, the recipient does not exist, an UPDATE affects 0 rows, or the connection drops right after debiting the sender? What happens if both statements succeed, yet the debited amount differs from the credited amount?

This lesson practices a concrete workflow: **transferring 250 units from An to Binh**, recording the transfer order and two movement entries, verifying **data invariants**, and then **COMMITting when all conditions pass** or **ROLLBACKing on any failure**.

Key topics covered:

- Setting up tables, sample data, and constraints in PostgreSQL.
- Writing a `BEGIN ... COMMIT/ROLLBACK` transaction.
- Checking the sender's balance, recipient account, and actual updated row counts.
- Proving **constant total balance** and **debits equal credits** within the operation scope.
- Distinguishing **SQL errors** from **silent business failures that raise no error**, especially 0-row UPDATEs.
- Automatically rejecting invalid states and triggering rollback with `RAISE EXCEPTION` in PL/pgSQL.
- Running simulated scenarios: valid transfer, insufficient balance, nonexistent recipient, blocked account, duplicate request code, and mid-transaction failure.
- Handling concurrency, row locking, transaction retries, savepoints, and JDBC transactions in a Java application.

This lesson belongs to the **SQL Transactions** chapter of the **Database SQL** module. The hands-on SQL scripts use **PostgreSQL** and **temporary tables**, suitable for running in a study database. This model teaches atomicity and invariants; it is **not a complete production banking architecture** with double-entry general ledgers, multi-currency support, accounting regulations, or external payment rails.

## 1. Objectives and Success Criteria

After completing this lesson, you will be able to:

1. Express transfer preconditions and postconditions as **verifiable invariants**.
2. Create three related tables: accounts, transfer orders, and ledger entries.
3. Inspect state **before**, **during**, and **after** a transaction.
4. Use `UPDATE ... WHERE so_du >= so_tien RETURNING` to prevent unauthorized negative balances.
5. Verify **exact single-row counts** on every UPDATE; never equate “no exception” with success.
6. Handle `CHECK`, `FOREIGN KEY`, and `UNIQUE` constraint errors with rollback.
7. Write a PL/pgSQL block that validates every step and raises `RAISE EXCEPTION` if an invariant fails.
8. Use `SAVEPOINT` and understand the limits of partial rollback.
9. Avoid anomalies when two transfer transactions execute concurrently.
10. Write JDBC code that reuses a single `Connection` and calls `commit()` only after all checks pass.
11. Explain the differences among **atomicity**, **isolation**, **idempotency**, and external side effects.
12. Practice scenarios with worked solutions to verify understanding.

## 2. What Are the Invariants of a Money Transfer?

An **invariant** is a condition that must remain true across valid system states, or must hold at the defined business boundary.

Consider two accounts:

| Account | Balance Before | Change | Balance After |
|---|---:|---:|---:|
| An (sender) | 1000 | -250 | 750 |
| Binh (receiver) | 400 | +250 | 650 |
| **Total** | **1400** | **0** | **1400** |

The invariants can be stated as:

**Invariant A — no money is created or destroyed in an internal transfer:**

\[
S_{\mathrm{An,before}} + S_{\mathrm{Binh,before}}
=
S_{\mathrm{An,after}} + S_{\mathrm{Binh,after}}
\]

That is:

\[
1000 + 400 = 750 + 650 = 1400
\]

**Invariant B — debits and credits must balance:**

\[
\text{DEBIT} = \text{CREDIT} = 250
\]

Here, the entry amount column stores **positive** values and the entry type column specifies debit/credit direction. In a signed-amount model, the algebraic sum must equal 0:

\[
(-250) + 250 = 0
\]

**Invariant C — valid accounts and sufficient funds:**

- Both accounts exist.
- Sender and receiver accounts are **distinct**.
- Both accounts are in the **ACTIVE** state.
- Transfer amount is **strictly greater than 0**.
- Sender has sufficient balance to cover the debit.
- Resulting balances are **non-negative**.

**Invariant D — complete recording of one business operation:**

- Exactly one transfer order record exists for the request code.
- One **DEBIT** entry exists for the sender account.
- One **CREDIT** entry exists for the receiver account.
- Both entries share the same transfer code and the same amount.
- The order record, balance updates, and entries must **all exist after COMMIT**, or **none exist after ROLLBACK**.

**Invariant E — no duplicate processing of a request:**

A `ma_chuyen` that has already completed a transfer must never accidentally move money a second time if the client retries.

### 2.1. Which Invariants Can the Database Enforce Automatically?

| Condition | Enforced in Schema? | Transaction Logic Still Needed? |
|---|---|---|
| Unique ID per account | PRIMARY KEY | Does not replace authorization checks |
| Non-negative balance | CHECK | Must still check UPDATE had sufficient funds |
| Positive transfer amount | CHECK | Must still validate incoming request |
| Sender/receiver IDs exist | FOREIGN KEY | Must still check ACTIVE status |
| Sender ID differs from receiver ID | CHECK | External validation still needed for special rules |
| No duplicate transfer code | PRIMARY KEY/UNIQUE | Still need retry/idempotency design |
| Exactly one debit UPDATE and one credit UPDATE | Cannot be inferred from simple FKs | **Yes**, verify row counts |
| Both entries exist and balance | UNIQUE/CHECK help partially | **Yes**, completion checks |
| Constant total balance | Not proven by per-row CHECK constraints | **Yes**, verify amounts/effects |

**Atomicity** guarantees that changes within the same transaction are confirmed together or discarded together. However, atomicity **does not automatically verify business invariants**. If the sender UPDATE matches 0 rows and the receiver UPDATE matches 1 row, COMMIT will still succeed unless the application detects the mismatch.

## 3. Distinguishing a Transaction from a Group of SQL Statements

In PostgreSQL:

~~~sql
BEGIN;

-- Statements belonging to one business operation go here.

COMMIT;
~~~

or:

~~~sql
BEGIN;

-- Statements to be undone.

ROLLBACK;
~~~

- `BEGIN` opens an explicit transaction.
- `COMMIT` confirms all changes made in the transaction.
- `ROLLBACK` discards uncommitted changes from the transaction.
- Individual statements may succeed or fail independently, yet the transaction defines the **shared commit/rollback boundary**.

If autocommit is enabled and the application runs two UPDATEs as separate statements, they belong to **two different transactions**. A committed debit followed by a failed credit leaves an imbalance. To make **both steps part of one atomic operation**, wrap them in a single transaction.

### 3.1. Atomic Does Not Automatically Mean Correct Amounts

Deliberately buggy example:

~~~sql
BEGIN;

UPDATE tai_khoan
SET so_du = so_du - 250
WHERE id = 1;

UPDATE tai_khoan
SET so_du = so_du + 200
WHERE id = 2;

COMMIT;
~~~

If both statements are valid, both changes commit together — atomicity is preserved — yet total balance shrinks by 50. Hence you must check the **exact debited and credited amounts**, not merely whether `BEGIN`/`COMMIT` was used.

### 3.2. A Statement Matching 0 Rows Is Still a Valid SQL Statement

~~~sql
UPDATE tai_khoan
SET so_du = so_du - 250
WHERE id = 999;
~~~

If ID 999 does not exist, the UPDATE simply returns **0 rows** without throwing a SQL error. The transaction cannot guess that “missing sender account” is a business failure; the application must detect it and roll back.

## 4. Creating the PostgreSQL Practice Dataset

Use a test database and **keep the same connection session** throughout the lesson. The tables are `TEMP TABLE`s, invisible to other connections and dropped when the session ends. Do not run error-inducing examples against real accounts or production data.

### 4.1. Accounts Table

~~~sql
CREATE TEMP TABLE ct308_tai_khoan (
    id INTEGER PRIMARY KEY,
    chu_so_huu TEXT NOT NULL,
    so_du NUMERIC(14,2) NOT NULL CHECK (so_du >= 0),
    trang_thai TEXT NOT NULL
        CHECK (trang_thai IN ('ACTIVE', 'BLOCKED'))
);

INSERT INTO ct308_tai_khoan
    (id, chu_so_huu, so_du, trang_thai)
VALUES
    (1, 'An',   1000.00, 'ACTIVE'),
    (2, 'Binh',  400.00, 'ACTIVE'),
    (3, 'Chi',   150.00, 'BLOCKED');
~~~

Initial state:

| id | owner | balance | status |
|---:|---|---:|---|
| 1 | An | 1000.00 | ACTIVE |
| 2 | Binh | 400.00 | ACTIVE |
| 3 | Chi | 150.00 | BLOCKED |

**Sum across all three accounts** = 1000 + 400 + 150 = **1550**.

In the successful transfer example, only An and Binh change; Chi stays at 150. The system-wide total invariant is also 1550, though checking the **pair total of sender and receiver** is easier to control when other independent transactions run concurrently.

### 4.2. Transfer Orders Table

~~~sql
CREATE TEMP TABLE ct308_lenh_chuyen (
    ma_chuyen TEXT PRIMARY KEY,
    tai_khoan_gui INTEGER NOT NULL
        REFERENCES ct308_tai_khoan(id),
    tai_khoan_nhan INTEGER NOT NULL
        REFERENCES ct308_tai_khoan(id),
    so_tien NUMERIC(14,2) NOT NULL CHECK (so_tien > 0),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (tai_khoan_gui <> tai_khoan_nhan)
);
~~~

`ma_chuyen` is a unique **business request code**. It is not generated by a sequence; the application must supply a stable token for **the same logical request** to support retry detection.

The FOREIGN KEY constraints guarantee referenced account IDs exist at write time according to constraint semantics, but do not verify `ACTIVE` status.

### 4.3. Movement Entries Table

~~~sql
CREATE TEMP TABLE ct308_but_toan (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_chuyen TEXT NOT NULL
        REFERENCES ct308_lenh_chuyen(ma_chuyen),
    tai_khoan_id INTEGER NOT NULL
        REFERENCES ct308_tai_khoan(id),
    loai TEXT NOT NULL CHECK (loai IN ('DEBIT', 'CREDIT')),
    so_tien NUMERIC(14,2) NOT NULL CHECK (so_tien > 0),
    ghi_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (ma_chuyen, loai)
);
~~~

For each transfer code, at most **one** DEBIT and **one** CREDIT are permitted. This is a simplified movement-log model:

~~~text
ct308_lenh_chuyen
    ma_chuyen (PK)
         │
         └── ct308_but_toan
                 (DEBIT)
                 (CREDIT)

ct308_tai_khoan
    id (PK)
         │
         ├── sender order
         ├── receiver order
         └── ledger entry
~~~

The UNIQUE `(ma_chuyen, loai)` constraint **does not force both rows to exist**. It only prevents two rows of the same type. Enforcing “must have one DEBIT and one CREDIT” still requires transaction logic.

### 4.4. Inspecting the Initial State

~~~sql
SELECT
    id,
    chu_so_huu,
    so_du,
    trang_thai
FROM ct308_tai_khoan
ORDER BY id;

SELECT
    COUNT(*) AS so_lenh_chuyen
FROM ct308_lenh_chuyen;

SELECT
    COUNT(*) AS so_but_toan
FROM ct308_but_toan;

SELECT
    SUM(so_du) AS tong_so_du
FROM ct308_tai_khoan;
~~~

Expected results:

- 3 accounts: An 1000, Binh 400, Chi 150.
- Transfer orders: 0 rows.
- Ledger entries: 0 rows.
- Total balance: 1550.

**Lab convention:** data-modifying examples normally end with `ROLLBACK`. If you substitute `COMMIT`, data persists and fixed `ma_chuyen` values later in the lesson may collide on re-run. If so, start a fresh session with reset TEMP tables.

## 5. Previewing the Operation Before Writing

Goal: transfer `250.00` from account ID 1 to ID 2.

### 5.1. SELECT Checking Both Accounts

~~~sql
SELECT
    id,
    chu_so_huu,
    so_du,
    trang_thai
FROM ct308_tai_khoan
WHERE id IN (1, 2)
ORDER BY id;
~~~

Returns exactly two rows, An and Binh, both ACTIVE.

### 5.2. SELECT Simulating Post-Transfer Balances

~~~sql
SELECT
    id,
    chu_so_huu,
    so_du AS so_du_truoc,
    CASE
        WHEN id = 1 THEN so_du - 250.00
        WHEN id = 2 THEN so_du + 250.00
        ELSE so_du
    END AS so_du_du_kien
FROM ct308_tai_khoan
WHERE id IN (1, 2)
ORDER BY id;
~~~

| ID | Balance Before | Expected Balance After |
|---:|---:|---:|
| 1 | 1000 | 750 |
| 2 | 400 | 650 |

This `SELECT` **only computes projected values**; it modifies nothing in the tables.

### 5.3. Checking the Expected Pair Sum with a Query

~~~sql
SELECT
    SUM(so_du) AS tong_truoc,
    SUM(
        CASE
            WHEN id = 1 THEN so_du - 250.00
            WHEN id = 2 THEN so_du + 250.00
        END
    ) AS tong_du_kien
FROM ct308_tai_khoan
WHERE id IN (1, 2);
~~~

Result: both sums equal **1400**.

However, matching totals alone do not prove all conditions. If only one account existed, the sum expression might mask the problem in unexpected ways. Always **verify both accounts, their IDs, and their statuses**, not merely one sum.

### 5.4. Checking Sufficient Balance Before Debiting

~~~sql
SELECT
    id,
    so_du,
    (so_du >= 250.00) AS du_tien,
    (trang_thai = 'ACTIVE') AS duoc_phep
FROM ct308_tai_khoan
WHERE id = 1;
~~~

Result: `du_tien = true` and `duoc_phep = true` on the initial data.

Pre-check SELECTs are helpful for UI validation, but you must never rely on them exclusively because balances can change before UPDATE runs. The predicate **`so_du >= 250.00` must be enforced inside the debit UPDATE itself** or under appropriate locking.

## 6. Successful Transfer Inside One Transaction

This baseline scenario walks through every step inside the boundary.

### 6.1. Open the Transaction and Insert the Transfer Order

~~~sql
BEGIN;

INSERT INTO ct308_lenh_chuyen
    (ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('LAB-SUCCESS-01', 1, 2, 250.00)
RETURNING ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien;
~~~

Result: one uncommitted transfer order.

### 6.2. Debit Sender with a Conditional UPDATE

~~~sql
UPDATE ct308_tai_khoan
SET so_du = so_du - 250.00
WHERE id = 1
  AND trang_thai = 'ACTIVE'
  AND so_du >= 250.00
RETURNING id, chu_so_huu, so_du;
~~~

Returns exactly **one row**: ID 1 with new balance **750.00**.

Four key points:

- `id = 1` targets only the sender.
- `trang_thai = 'ACTIVE'` forbids debiting a blocked account.
- `so_du >= 250` prevents overdrawing.
- `RETURNING` proves which row was actually updated and returns its new value.

**Business rule:** if `RETURNING` yields anything other than 1 row, stop and roll back; never continue to credit the receiver merely because SQL raised no error.

### 6.3. Credit the Receiver

~~~sql
UPDATE ct308_tai_khoan
SET so_du = so_du + 250.00
WHERE id = 2
  AND trang_thai = 'ACTIVE'
RETURNING id, chu_so_huu, so_du;
~~~

Returns exactly one row: ID 2 with balance **650.00**.

If 0 rows return because the receiver does not exist or is BLOCKED, the workflow must roll back the earlier debit too.

### 6.4. Insert Both Ledger Entries

~~~sql
INSERT INTO ct308_but_toan
    (ma_chuyen, tai_khoan_id, loai, so_tien)
VALUES
    ('LAB-SUCCESS-01', 1, 'DEBIT',  250.00),
    ('LAB-SUCCESS-01', 2, 'CREDIT', 250.00)
RETURNING ma_chuyen, tai_khoan_id, loai, so_tien;
~~~

Returns exactly two rows:

| ma_chuyen | tai_khoan_id | loai | so_tien |
|---|---:|---|---:|
| LAB-SUCCESS-01 | 1 | DEBIT | 250 |
| LAB-SUCCESS-01 | 2 | CREDIT | 250 |

### 6.5. Inspect State Inside the Transaction

~~~sql
SELECT id, chu_so_huu, so_du
FROM ct308_tai_khoan
ORDER BY id;

SELECT
    ma_chuyen,
    loai,
    tai_khoan_id,
    so_tien
FROM ct308_but_toan
WHERE ma_chuyen = 'LAB-SUCCESS-01'
ORDER BY loai;
~~~

Balances visible within the current connection:

| Account | Balance |
|---|---:|
| An | 750 |
| Binh | 650 |
| Chi | 150 |

The total remains **1550**.

### 6.6. Roll Back the Practice Run

~~~sql
ROLLBACK;
~~~

Verify after rollback:

~~~sql
SELECT id, so_du
FROM ct308_tai_khoan
ORDER BY id;

SELECT COUNT(*) AS so_lenh
FROM ct308_lenh_chuyen
WHERE ma_chuyen = 'LAB-SUCCESS-01';

SELECT COUNT(*) AS so_but_toan
FROM ct308_but_toan
WHERE ma_chuyen = 'LAB-SUCCESS-01';
~~~

Expected: An/Binh return to **1000/400**; zero transfer orders or entries remain for `LAB-SUCCESS-01`.

### 6.7. What If You Want to Persist Changes with COMMIT?

In a fresh practice session, you can replace `ROLLBACK` with `COMMIT` **after running all checks**. Upon a successful COMMIT:

- An has 750.
- Binh has 650.
- Chi remains 150.
- One transfer order and two entries exist under that code.

Running `ROLLBACK` **after** a COMMIT in a new transaction cannot undo what was already committed. That is why the guide defaults to ROLLBACK so exercises are repeatable.

## 7. How Should Total Balance Be Verified?

For the fee-free internal transfer in this example:

\[
T_{\text{before}} = T_{\text{after}}
\]

Before: `1000 + 400 + 150 = 1550`. Inside the successful transaction: `750 + 650 + 150 = 1550`.

### 7.1. Querying the System-Wide Sum

~~~sql
SELECT
    COUNT(*) AS so_tai_khoan,
    SUM(so_du) AS tong_so_du
FROM ct308_tai_khoan;
~~~

After both successful UPDATEs and before rollback, the result is 3 accounts totaling **1550**.

### 7.2. Querying the Sender–Receiver Pair Sum

~~~sql
SELECT
    SUM(so_du) AS tong_cap_tai_khoan
FROM ct308_tai_khoan
WHERE id IN (1, 2);
~~~

Both before and during the transfer, the result is **1400**. Focusing on the two affected accounts avoids noise from unrelated accounts.

### 7.3. Equal Totals Alone Are Insufficient

Suppose you accidentally debit An by 250 and credit Chi by 250 instead of Binh. The overall total remains 1550, yet the transfer **credited the wrong recipient**.

Therefore, invariant checks must span multiple layers:

- Sender–receiver pair sum is conserved.
- **Exact sender ID and receiver ID match**.
- Each side changes by the right sign and amount.
- Entries carry matching type, code, amount, and account IDs.
- Each UPDATE affects exactly one row.

Constant total balance is a useful necessary condition, **not a sufficient condition** for transfer correctness.

### 7.4. Checking Totals Under Concurrent Transactions

In a real system under `READ COMMITTED`, global `SUM` queries run before and after a few statements can observe commits from other transactions. Consequently, comparing two separate full-table `SUM` queries is **not standalone proof** that your transaction balanced.

When a transaction locks its target account pair, you can verify the pair sum under appropriate locking and rely on exact UPDATE results. Production ledgers also use dedicated reconciliation processes rather than treating an ad-hoc table-wide sum as the sole safeguard.

## 8. Verifying Debits and Credits with Aggregation Queries

For entries written inside the transaction:

~~~sql
SELECT
    ma_chuyen,
    COUNT(*) AS so_but_toan,
    COUNT(*) FILTER (
        WHERE loai = 'DEBIT'
    ) AS so_debit,
    COUNT(*) FILTER (
        WHERE loai = 'CREDIT'
    ) AS so_credit,
    SUM(so_tien) FILTER (
        WHERE loai = 'DEBIT'
    ) AS tong_debit,
    SUM(so_tien) FILTER (
        WHERE loai = 'CREDIT'
    ) AS tong_credit
FROM ct308_but_toan
WHERE ma_chuyen = 'LAB-SUCCESS-01'
GROUP BY ma_chuyen;
~~~

With inserted uncommitted data:

| Entries | DEBIT Count | CREDIT Count | Total DEBIT | Total CREDIT |
|---:|---:|---:|---:|---:|
| 2 | 1 | 1 | 250 | 250 |

### 8.1. Balanced Entries Invariant

~~~sql
SELECT
    ma_chuyen,
    SUM(
        CASE
            WHEN loai = 'CREDIT' THEN so_tien
            WHEN loai = 'DEBIT' THEN -so_tien
            ELSE 0
        END
    ) AS chenhlech
FROM ct308_but_toan
WHERE ma_chuyen = 'LAB-SUCCESS-01'
GROUP BY ma_chuyen;
~~~

Valid result: `chenhlech = 0`.

However, **zero net difference does not guarantee two valid entries**: an empty set returns no `GROUP BY` row, and two entries pointing to wrong accounts can still net to zero. You must check row count, entry types, account IDs, and match against the order amount.

### 8.2. Reconciling Entries Against the Transfer Order

~~~sql
SELECT
    lc.ma_chuyen,
    lc.tai_khoan_gui,
    lc.tai_khoan_nhan,
    lc.so_tien AS so_tien_lenh,
    COUNT(bt.id) AS so_but_toan,
    COUNT(bt.id) FILTER (
        WHERE bt.loai = 'DEBIT'
          AND bt.tai_khoan_id = lc.tai_khoan_gui
          AND bt.so_tien = lc.so_tien
    ) AS debit_dung,
    COUNT(bt.id) FILTER (
        WHERE bt.loai = 'CREDIT'
          AND bt.tai_khoan_id = lc.tai_khoan_nhan
          AND bt.so_tien = lc.so_tien
    ) AS credit_dung
FROM ct308_lenh_chuyen AS lc
LEFT JOIN ct308_but_toan AS bt
    ON bt.ma_chuyen = lc.ma_chuyen
WHERE lc.ma_chuyen = 'LAB-SUCCESS-01'
GROUP BY
    lc.ma_chuyen,
    lc.tai_khoan_gui,
    lc.tai_khoan_nhan,
    lc.so_tien;
~~~

A valid order in this schema must have:

- `so_but_toan = 2`.
- `debit_dung = 1`.
- `credit_dung = 1`.

This illustrates reconciliation logic. Real-world systems also track processing statuses, fees, currencies, immutable history, and stricter audit requirements.

## 9. Major Risk: A 0-Row UPDATE Raises No Error

Suppose An has 1000, yet the user requests transferring **2000**.

### 9.1. Conditional UPDATE Returning 0 Rows

~~~sql
BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du - 2000.00
WHERE id = 1
  AND trang_thai = 'ACTIVE'
  AND so_du >= 2000.00
RETURNING id, so_du;

ROLLBACK;
~~~

No row returns in `RETURNING` because the sufficient-funds predicate fails. This is a **valid SQL statement**, not an automatic exception.

### 9.2. A Dangerous Bug When Ignoring Row Counts

~~~sql
-- NEVER COMMIT this pattern in real business code!
BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du - 2000
WHERE id = 1 AND so_du >= 2000;
-- 0 rows

UPDATE ct308_tai_khoan
SET so_du = so_du + 2000
WHERE id = 2;
-- 1 row

-- Safe lab practice: ROLLBACK, never COMMIT.
ROLLBACK;
~~~

If this broken sequence commits, Binh gains 2000 while An loses nothing. The database **did not violate atomicity**: it committed the exact mutations issued in the transaction, yet the business state is corrupted.

### 9.3. Required Conditions Before COMMIT

In this example, at minimum all of these must hold:

~~~text
Order INSERT rows = 1
Sender UPDATE rows = 1
Receiver UPDATE rows = 1
Entry INSERT rows = 2
DEBIT matches sender account and amount
CREDIT matches receiver account and amount
Sender–receiver pair sum is conserved
No constraint errors or business violations
→ only then COMMIT
~~~

**If even one condition fails, ROLLBACK.** Never rely solely on whether a SQL client prints “success.”

## 10. Letting SQL Fail Loudly: ROW_COUNT Checks and RAISE EXCEPTION

In multi-statement applications, you typically check affected counts in JDBC or a transaction manager. To test the logic **directly inside PostgreSQL**, you can use a **PL/pgSQL `DO` block** to check row counts and raise an error on failure.

A `DO` block does not open a separate transaction if executed inside `BEGIN ...`. Statements inside `DO` run within the current transaction. When an unhandled `RAISE EXCEPTION` fails the statement, PostgreSQL marks the current transaction aborted and requires `ROLLBACK`.

### 10.1. Safe Transfer Validation Block

The complete example below uses code `LAB-CHECKED-01` to transfer 250 from An to Binh. It locks the account pair in ascending ID order, captures the initial pair balance, inserts the transfer order, runs two conditional UPDATEs, inserts both entries, and raises an exception if any invariant fails.

~~~sql
BEGIN;

DO $$
DECLARE
    v_ma TEXT := 'LAB-CHECKED-01';
    v_gui INTEGER := 1;
    v_nhan INTEGER := 2;
    v_tien NUMERIC(14,2) := 250.00;

    v_so_hang INTEGER;
    v_tong_truoc NUMERIC(14,2);
    v_tong_sau NUMERIC(14,2);
BEGIN
    -- Validate inputs before writing.
    IF v_tien <= 0 THEN
        RAISE EXCEPTION 'Amount must be positive';
    END IF;

    IF v_gui = v_nhan THEN
        RAISE EXCEPTION 'Cannot transfer to the same account';
    END IF;

    -- Lock existing accounts in deterministic ID order.
    -- The UPDATE statements below must still verify exact 1-row counts.
    PERFORM id
    FROM ct308_tai_khoan
    WHERE id IN (v_gui, v_nhan)
    ORDER BY id
    FOR UPDATE;

    -- Pair sum before mutation, after acquiring locks.
    SELECT SUM(so_du)
    INTO v_tong_truoc
    FROM ct308_tai_khoan
    WHERE id IN (v_gui, v_nhan);

    -- PRIMARY KEY transfer code: duplicates trigger an error.
    INSERT INTO ct308_lenh_chuyen
        (ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien)
    VALUES
        (v_ma, v_gui, v_nhan, v_tien);

    -- Debit sender only when ACTIVE and balance is sufficient.
    UPDATE ct308_tai_khoan
    SET so_du = so_du - v_tien
    WHERE id = v_gui
      AND trang_thai = 'ACTIVE'
      AND so_du >= v_tien;

    GET DIAGNOSTICS v_so_hang = ROW_COUNT;

    IF v_so_hang <> 1 THEN
        RAISE EXCEPTION
            'Failed to debit exactly one sender account';
    END IF;

    -- Credit receiver only when ACTIVE.
    UPDATE ct308_tai_khoan
    SET so_du = so_du + v_tien
    WHERE id = v_nhan
      AND trang_thai = 'ACTIVE';

    GET DIAGNOSTICS v_so_hang = ROW_COUNT;

    IF v_so_hang <> 1 THEN
        RAISE EXCEPTION
            'Failed to credit exactly one receiver account';
    END IF;

    -- Insert 2 movement rows with matching code and amount.
    INSERT INTO ct308_but_toan
        (ma_chuyen, tai_khoan_id, loai, so_tien)
    VALUES
        (v_ma, v_gui,  'DEBIT',  v_tien),
        (v_ma, v_nhan, 'CREDIT', v_tien);

    GET DIAGNOSTICS v_so_hang = ROW_COUNT;

    IF v_so_hang <> 2 THEN
        RAISE EXCEPTION 'Failed to insert both ledger entries';
    END IF;

    -- Verify pair total conservation invariant.
    SELECT SUM(so_du)
    INTO v_tong_sau
    FROM ct308_tai_khoan
    WHERE id IN (v_gui, v_nhan);

    IF v_tong_truoc IS DISTINCT FROM v_tong_sau THEN
        RAISE EXCEPTION
            'Total balance invariant violated: % <> %',
            v_tong_truoc,
            v_tong_sau;
    END IF;

    RAISE NOTICE
        'Executed inside transaction: %, pair total = %',
        v_ma,
        v_tong_sau;
END
$$;

-- Inspect uncommitted changes on the same connection.
SELECT id, chu_so_huu, so_du
FROM ct308_tai_khoan
ORDER BY id;

SELECT ma_chuyen, tai_khoan_id, loai, so_tien
FROM ct308_but_toan
WHERE ma_chuyen = 'LAB-CHECKED-01'
ORDER BY loai;

-- Do not persist practice changes:
ROLLBACK;
~~~

### 10.2. Expected Successful Output

After the `DO` block and before `ROLLBACK`:

- An: 750.
- Binh: 650.
- Chi: 150.
- An–Binh pair sum: 1400, unchanged from before.
- Transfer order `LAB-CHECKED-01`: 1 row.
- Two entries: DEBIT 250 on An and CREDIT 250 on Binh.

After `ROLLBACK`: balances and row counts revert to initial data. Identity values already allocated for ledger entries are typically not returned to the sequence.

### 10.3. Why Must GET DIAGNOSTICS Immediately Follow UPDATE?

`ROW_COUNT` in PL/pgSQL stores the number of rows processed by the **most recently executed relevant SQL statement**. If you run another `SELECT`/`UPDATE`/`INSERT` before reading `ROW_COUNT`, you overwrite the count you meant to check.

Correct:

~~~sql
UPDATE ...;
GET DIAGNOSTICS v_so_hang = ROW_COUNT;
IF v_so_hang <> 1 THEN
    RAISE EXCEPTION 'Unexpected row count';
END IF;
~~~

The snippet above is a **shortened pattern**, not a standalone runnable statement. In a full `DO` block, `UPDATE` must specify a real table, `SET`, and `WHERE`.

### 10.4. Why Use IS DISTINCT FROM?

Compare the two expressions:

~~~sql
v_tong_truoc <> v_tong_sau
~~~

and:

~~~sql
v_tong_truoc IS DISTINCT FROM v_tong_sau
~~~

They behave differently if either value is `NULL`. `IS DISTINCT FROM` in PostgreSQL always evaluates to a non-null boolean even with `NULL`s. Using it for invariant checks prevents silently passing when a sum unexpectedly turns out `NULL`.

### 10.5. What Purpose Does Locking Serve?

`FOR UPDATE` acquires row locks on the selected rows for the transaction, preventing concurrent transactions from modifying them while locks are held. `ORDER BY id` establishes a consistent lock order to reduce deadlock risk when multiple transfers happen between two accounts.

However, locking existing rows does not by itself make every distributed or concurrent scenario safe. Conditional UPDATEs, row counts, locks, and retry policies **complement one another**.

### 10.6. Why Not Write COMMIT Inside DO?

The `DO` block runs inside the transaction opened by the outer `BEGIN`. This lesson avoids `COMMIT`/`ROLLBACK` inside `DO` because transaction termination belongs at the designed boundary; PostgreSQL restricts transaction control inside `DO` blocks executed within an active transaction block.

Once `DO` succeeds, the caller or operator **retains the choice** to `COMMIT` or `ROLLBACK`. Practice examples default to `ROLLBACK`.

## 11. Failure Test: Insufficient Funds and Full Rollback

Suppose we attempt to transfer **2000** from An to Binh when An only holds 1000.

### 11.1. Substituting Parameters in the DO Block

In Section 10's `DO` block, replace the declarations with:

~~~sql
v_ma TEXT := 'LAB-INSUFFICIENT-01';
v_gui INTEGER := 1;
v_nhan INTEGER := 2;
v_tien NUMERIC(14,2) := 2000.00;
~~~

These lines replace the declarations **in the `DECLARE` section** rather than running standalone. Keep the rest of the checks intact.

Execution trace:

1. Lock An and Binh.
2. Insert transfer order inside the transaction.
3. Sender UPDATE runs with `so_du >= 2000`.
4. Zero rows match.
5. `ROW_COUNT = 0`.
6. `RAISE EXCEPTION 'Failed to debit...'`.
7. PostgreSQL marks the transaction aborted; `ROLLBACK` is required.
8. After `ROLLBACK`, the transfer order does not exist either.

### 11.2. Do Not Rely Only on a Pre-Check SELECT

~~~sql
SELECT so_du FROM ct308_tai_khoan WHERE id = 1;
~~~

Reading 1000 lets you flag insufficient funds upfront, yet that `SELECT` result can go stale if another transaction commits in between. Placing `WHERE so_du >= v_tien` **directly on the UPDATE** enforces the rule at write time, not just in a preview screen.

### 11.3. Transaction State After an Error

If a `DO` block executes `RAISE EXCEPTION` inside a PostgreSQL transaction, subsequent commands will fail with:

~~~text
current transaction is aborted,
commands ignored until end of transaction block
~~~

Send:

~~~sql
ROLLBACK;
~~~

on the same connection. If your SQL client stops scripts automatically on error, execute a separate `ROLLBACK` rather than assuming the script reached the final `ROLLBACK`.

### 11.4. Verify State After Rollback

~~~sql
SELECT id, so_du
FROM ct308_tai_khoan
ORDER BY id;

SELECT COUNT(*)
FROM ct308_lenh_chuyen
WHERE ma_chuyen = 'LAB-INSUFFICIENT-01';
~~~

Expected result: An remains 1000, Binh 400, and zero new transfer orders exist.

## 12. Failure Test: Nonexistent Recipient

Scenario: transfer 50 from An to account ID 999, which does not exist in the table.

### 12.1. Foreign Key Rejects the Order Row

~~~sql
BEGIN;

INSERT INTO ct308_lenh_chuyen
    (ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('LAB-NO-RECEIVER-01', 1, 999, 50.00);

-- Foreign key on tai_khoan_nhan rejects ID 999 because it does not exist.
-- After the error, close the transaction:
ROLLBACK;
~~~

PostgreSQL raises a `FOREIGN KEY` violation (typically SQLSTATE `23503`). No transfer order is persisted. Any earlier UPDATEs in the same transaction are also undone by `ROLLBACK`.

### 12.2. Without an FK, Row Counts Matter Even More

Suppose the orders table had no FK and the application executed:

~~~sql
UPDATE ct308_tai_khoan
SET so_du = so_du + 50
WHERE id = 999
RETURNING id;
~~~

This query quietly returns 0 rows. If code fails to check row count, it could commit debiting An without crediting anyone.

**Defense in depth:**

- Foreign keys catch missing account IDs on referencing tables.
- Conditional UPDATEs with `RETURNING` verify the target row actually changed.
- Transaction logic aborts/rolls back on unexpected row counts.
- Authorization checks confirm the caller has permission to transfer from/to those accounts.

A foreign key does not check permissions; an ID existing does not imply the user is authorized to touch it.

## 13. Failure Test: Blocked Account

Chi's account (ID 3) has `trang_thai = 'BLOCKED'` and balance 150.

### 13.1. Pre-Check

~~~sql
SELECT
    id,
    chu_so_huu,
    so_du,
    trang_thai
FROM ct308_tai_khoan
WHERE id = 3;
~~~

Result: Chi, 150, BLOCKED.

### 13.2. Cannot Debit a BLOCKED Account

~~~sql
BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du - 50
WHERE id = 3
  AND trang_thai = 'ACTIVE'
  AND so_du >= 50
RETURNING id, so_du;

ROLLBACK;
~~~

`RETURNING` yields 0 rows. The workflow must not continue to credit the receiver.

### 13.3. A Blocked Receiver Must Also Be Caught

If transferring from An to Chi, the sender UPDATE succeeds, yet the receiver UPDATE:

~~~sql
UPDATE ct308_tai_khoan
SET so_du = so_du + 50
WHERE id = 3
  AND trang_thai = 'ACTIVE'
RETURNING id;
~~~

returns 0 rows. In a properly checked transaction, the application must roll back the earlier debit from An.

Status rules on the receiving side can vary by domain (some institutions allow credits into temporarily frozen accounts). This lesson assumes **both accounts must be ACTIVE**; keep that rule consistent between pre-checks and UPDATE predicates.

## 14. Failure Test: Error After Debiting

A transaction may succeed in debiting the sender and then fail when writing ledger entries.

### 14.1. Intentionally Triggering a CHECK Failure to Observe Atomicity

~~~sql
BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du - 100
WHERE id = 1
  AND so_du >= 100
RETURNING id, so_du;
-- An: 1000 → 900 inside the transaction.

INSERT INTO ct308_lenh_chuyen
    (ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('LAB-FAIL-MIDDLE-01', 1, 2, 100);

-- Negative entry amount violates CHECK (so_tien > 0).
INSERT INTO ct308_but_toan
    (ma_chuyen, tai_khoan_id, loai, so_tien)
VALUES ('LAB-FAIL-MIDDLE-01', 1, 'DEBIT', -100);

ROLLBACK;
~~~

The final `INSERT` violates the `CHECK` constraint. PostgreSQL marks the transaction aborted; `ROLLBACK` undoes both the initial `UPDATE` and the transfer order `INSERT`.

### 14.2. Why Not Continue Crediting Binh After the Error?

Once a transaction enters the aborted state, PostgreSQL ignores further statements until you roll back or recover to a valid savepoint. More fundamentally, the transfer **has already failed** because a valid audit entry could not be recorded, so all partial changes must be discarded.

### 14.3. Re-Checking State

~~~sql
SELECT id, so_du
FROM ct308_tai_khoan
ORDER BY id;

SELECT COUNT(*)
FROM ct308_lenh_chuyen
WHERE ma_chuyen = 'LAB-FAIL-MIDDLE-01';
~~~

After rollback: An 1000, Binh 400, zero orders with the failed test code.

## 15. Failure Test: Duplicate Transfer Code and Idempotency

To keep an application from transferring money twice when a user double-clicks or a network retries, every request should carry an explicitly managed **idempotency code**.

### 15.1. UNIQUE Protects a Code from Duplication

`ct308_lenh_chuyen.ma_chuyen` is a `PRIMARY KEY`. Once a transaction commits `PAY-REQ-001`, a subsequent `INSERT` with the same code raises a `UNIQUE` violation rather than creating a second order record.

Timeline illustration:

~~~text
First attempt:
  BEGIN
  INSERT order PAY-REQ-001
  UPDATE balances / INSERT entries
  COMMIT

Duplicate submission:
  BEGIN
  INSERT order PAY-REQ-001
  → PRIMARY KEY conflict
  ROLLBACK / existing-request lookup branch
~~~

### 15.2. ON CONFLICT DO NOTHING Is Not Automatically a “Safe Retry”

~~~sql
INSERT INTO ct308_lenh_chuyen
    (ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('PAY-REQ-001', 1, 2, 250)
ON CONFLICT (ma_chuyen) DO NOTHING
RETURNING ma_chuyen;
~~~

If the code already exists, `RETURNING` produces **0 rows**. You must never ignore that and proceed to run the two balance `UPDATE`s anyway, or you will **transfer money a second time** despite skipping the `INSERT`.

Operational rules:

- Exactly one newly inserted row → proceed with transfer steps inside the transaction.
- Zero rows due to conflict → do not execute the transfer again; branch to **inspect the prior request**.
- Same code reused with different accounts/amount → return a business conflict error; do not treat it as a valid retry.

### 15.3. An Order Code Guarantees Nothing If the Flow Splits Transactions

If the transfer order commits in one transaction while the two `UPDATE`s run in separate transactions, the code can exist in the database even though money never moved. Therefore, **the request code, balance changes, and ledger entries must all live in the same transaction**.

Idempotency is part of **retry safety design**; it never replaces atomicity.

### 15.4. When the COMMIT Response Is Lost

~~~text
Application sends COMMIT
Database may have committed
Network drops before client receives reply
Application does not know whether it succeeded or failed
~~~

Never assume “timeout means rollback” and retry with a brand-new code. Always retain the **same idempotency key** and run an outcome-verification query. That lookup endpoint must also enforce authorization so users cannot inspect another person's transfer merely by guessing a key.

## 16. Concurrent Transfers: Two Transactions Debiting the Same Account

Suppose An has 1000 and two requests arrive simultaneously:

- Transaction A transfers 700 from An to Binh.
- Transaction B transfers 500 from An to Chi (assuming Chi is allowed to receive in this contention example).

The combined request is 1200, exceeding An's balance.

### 16.1. Wrong Approach: Read Balance Then Write Precomputed Result

~~~text
A: SELECT so_du → 1000
B: SELECT so_du → 1000
A: computes 1000 - 700 = 300
B: computes 1000 - 500 = 500
A: UPDATE SET so_du = 300
B: UPDATE SET so_du = 500
~~~

Without concurrency control, the application suffers a **lost update** based on stale reads or commits both transfers while leaving a corrupted balance.

### 16.2. Better Approach: Conditional Relative UPDATE

~~~sql
UPDATE ct308_tai_khoan
SET so_du = so_du - 700
WHERE id = 1
  AND trang_thai = 'ACTIVE'
  AND so_du >= 700
RETURNING id, so_du;
~~~

and the competing transaction:

~~~sql
UPDATE ct308_tai_khoan
SET so_du = so_du - 500
WHERE id = 1
  AND trang_thai = 'ACTIVE'
  AND so_du >= 500
RETURNING id, so_du;
~~~

In PostgreSQL under standard isolation levels, concurrent UPDATEs on the same row serialize via row locks and re-evaluate conditions per isolation rules. If A debits 700 and commits first, B no longer has 500 remaining: B's UPDATE waits and then returns **0 rows**, forcing the application to `ROLLBACK` all of transfer B. Conversely, if B commits first, A is rejected.

**Never assume both transfers will succeed just because both initial SELECTs read 1000.**

### 16.3. Two Connections Cannot Share a TEMP TABLE

`ct308_tai_khoan` in this lesson is a `TEMP TABLE`, visible only to the session that created it. Connection B **cannot see** it. To run live two-connection contention experiments, create **regular** tables in an authorized sandbox schema, seed shared test rows, and clean up afterward.

Never run experiments on real accounts or production databases.

### 16.4. Lock Ordering to Reduce Deadlocks

Bidirectional transfers (An↔Binh) running concurrently can lock rows in opposite orders and deadlock. One technique is **locking both accounts in ascending ID order** before applying mutations:

~~~sql
BEGIN;

SELECT id, so_du, trang_thai
FROM ct308_tai_khoan
WHERE id IN (1, 2)
ORDER BY id
FOR UPDATE;

-- Check that 2 rows returned, then execute the UPDATEs.

ROLLBACK;
~~~

Consistent lock ordering reduces deadlocks, though it does not eliminate all risk because triggers, FKs, and other tables can also acquire locks.

### 16.5. Isolation Levels and Retries

Under `READ COMMITTED`, successive statements inside one transaction can see newly committed snapshots from other transactions. Under PostgreSQL `REPEATABLE READ` or `SERIALIZABLE`, concurrent transactions can trigger serialization errors requiring retry.

Common SQLSTATE codes:

| SQLSTATE | Meaning |
|---|---|
| `40001` | serialization_failure |
| `40P01` | deadlock_detected |

When a conflict aborts a transaction, **retry the entire unit of work in a new transaction** rather than re-running just the last statement inside an aborted transaction. Retries also require idempotency keys in case an earlier `COMMIT` outcome was ambiguous.

## 17. SAVEPOINT: Can Partial Rollback Be Used in a Transfer?

A `SAVEPOINT` marks a point inside a transaction so changes after it can be rolled back selectively.

### 17.1. Mechanism Example

~~~sql
BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du + 10
WHERE id = 1;
-- An: 1000 → 1010.

SAVEPOINT sau_buoc_mot;

UPDATE ct308_tai_khoan
SET so_du = so_du + 50
WHERE id = 1;
-- An: 1010 → 1060.

ROLLBACK TO SAVEPOINT sau_buoc_mot;
-- An reverts to 1010 inside the transaction.

SELECT id, so_du
FROM ct308_tai_khoan
WHERE id = 1;

ROLLBACK;
-- An returns to 1000.
~~~

### 17.2. Why Never Commit Half a Transfer?

Do not use a savepoint like this:

~~~text
BEGIN
  Debit An 250
  SAVEPOINT
  Credit Binh fails
  ROLLBACK TO SAVEPOINT
  COMMIT only An's debit
~~~

Because business semantics require **debit and credit to form one atomic unit**. Savepoints only make sense for optional sub-steps that **can be discarded independently without breaking business invariants**. If crediting fails, roll back the **entire transfer** rather than keeping the debit.

### 17.3. RELEASE SAVEPOINT Is Not COMMIT

~~~sql
BEGIN;
SAVEPOINT sp1;
UPDATE ct308_tai_khoan
SET so_du = so_du + 10
WHERE id = 3;
RELEASE SAVEPOINT sp1;
ROLLBACK;
~~~

The `+10` change is still undone by the outer `ROLLBACK`. `RELEASE SAVEPOINT` only destroys the rollback marker; it does not permanently commit changes.

### 17.4. Handling SQL Errors with Savepoints

In PostgreSQL, when a statement fails inside a transaction, the transaction usually enters an aborted state. If a savepoint existed before the failing statement, `ROLLBACK TO SAVEPOINT` can return the transaction to a usable state. Yet for a **failed transfer**, keeping partial prior steps via savepoint violates business integrity; full transaction rollback is standard.

## 18. Checking Invariants with a Reconciliation Query

After transfers have committed, reconciliation queries should be able to audit consistency. The SQL below flags orders with an **incorrect entry count** or **mismatched entry accounts/amounts**.

~~~sql
SELECT
    lc.ma_chuyen,
    lc.tai_khoan_gui,
    lc.tai_khoan_nhan,
    lc.so_tien,

    COUNT(bt.id) AS so_but_toan,

    COUNT(bt.id) FILTER (
        WHERE bt.loai = 'DEBIT'
          AND bt.tai_khoan_id = lc.tai_khoan_gui
          AND bt.so_tien = lc.so_tien
    ) AS debit_hop_le,

    COUNT(bt.id) FILTER (
        WHERE bt.loai = 'CREDIT'
          AND bt.tai_khoan_id = lc.tai_khoan_nhan
          AND bt.so_tien = lc.so_tien
    ) AS credit_hop_le

FROM ct308_lenh_chuyen AS lc
LEFT JOIN ct308_but_toan AS bt
    ON bt.ma_chuyen = lc.ma_chuyen

GROUP BY
    lc.ma_chuyen,
    lc.tai_khoan_gui,
    lc.tai_khoan_nhan,
    lc.so_tien

HAVING
    COUNT(bt.id) <> 2
    OR COUNT(bt.id) FILTER (
        WHERE bt.loai = 'DEBIT'
          AND bt.tai_khoan_id = lc.tai_khoan_gui
          AND bt.so_tien = lc.so_tien
    ) <> 1
    OR COUNT(bt.id) FILTER (
        WHERE bt.loai = 'CREDIT'
          AND bt.tai_khoan_id = lc.tai_khoan_nhan
          AND bt.so_tien = lc.so_tien
    ) <> 1

ORDER BY lc.ma_chuyen;
~~~

If all stored orders follow the expected two-entry model, this query returns **0 rows**. Any returned row is an **anomaly candidate** requiring investigation.

### 18.1. Why Reconciliation Does Not Replace Transactions

If an operation commits a stray debit without its matching credit, a reconciliation report can detect it **after the fact**, but it cannot retroactively undo committed mutations. Pre-commit transaction validation is proactive protection; reconciliation is detective post-verification.

### 18.2. Why This Query Does Not Prove Full Financial Integrity

This model only has three teaching tables. Real financial systems must verify ledger-derived balances, currencies, value dates, fees, reversal entries, stronger invariants, immutable audit logs, and external settlement rails. Never treat this single query as a complete financial audit suite.

## 19. JDBC: Money Transfer and Rollback on Failed Checks

In Java, transactions can be coordinated through a JDBC `Connection`:

- `setAutoCommit(false)` switches to explicit commit control.
- Every statement uses **that exact Connection**.
- `executeUpdate()` returns the affected row count.
- Throw an exception if expectations are not met.
- Call `commit()` only after every step succeeds.
- Call `rollback()` on failure.

The code below targets **PostgreSQL JDBC**, Java 17+, assuming `ct308_*` tables already exist in the **same Connection session**. Production systems also require authorization, currencies, structured logging, error mapping, retries, and connection pool policies.

### 19.1. Complete Service Example

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferService {

    private TransferService() {}

    public static void transfer(
            Connection conn,
            String code,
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
                "Sender and receiver accounts must differ"
            );
        }

        boolean oldAutoCommit = conn.getAutoCommit();

        if (!oldAutoCommit) {
            throw new IllegalStateException(
                "Connection is already managed by another transaction"
            );
        }

        conn.setAutoCommit(false);

        try {
            insertTransfer(
                conn, code, senderId, receiverId, amount
            );

            int debit = debitSender(
                conn, senderId, amount
            );
            if (debit != 1) {
                throw new SQLException(
                    "Failed to debit exactly one sender account"
                );
            }

            int credit = creditReceiver(
                conn, receiverId, amount
            );
            if (credit != 1) {
                throw new SQLException(
                    "Failed to credit exactly one receiver account"
                );
            }

            insertEntry(
                conn, code, senderId, "DEBIT", amount
            );
            insertEntry(
                conn, code, receiverId, "CREDIT", amount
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
            INSERT INTO ct308_lenh_chuyen
                (ma_chuyen, tai_khoan_gui,
                 tai_khoan_nhan, so_tien)
            VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement ps =
                     conn.prepareStatement(sql)) {
            ps.setString(1, code);
            ps.setInt(2, senderId);
            ps.setInt(3, receiverId);
            ps.setBigDecimal(4, amount);

            requireOne(
                ps.executeUpdate(),
                "INSERT transfer order"
            );
        }
    }

    private static int debitSender(
            Connection conn,
            int senderId,
            BigDecimal amount
    ) throws SQLException {

        String sql = """
            UPDATE ct308_tai_khoan
            SET so_du = so_du - ?
            WHERE id = ?
              AND trang_thai = 'ACTIVE'
              AND so_du >= ?
            """;

        try (PreparedStatement ps =
                     conn.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setInt(2, senderId);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    private static int creditReceiver(
            Connection conn,
            int receiverId,
            BigDecimal amount
    ) throws SQLException {

        String sql = """
            UPDATE ct308_tai_khoan
            SET so_du = so_du + ?
            WHERE id = ?
              AND trang_thai = 'ACTIVE'
            """;

        try (PreparedStatement ps =
                     conn.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setInt(2, receiverId);
            return ps.executeUpdate();
        }
    }

    private static void insertEntry(
            Connection conn,
            String code,
            int accountId,
            String kind,
            BigDecimal amount
    ) throws SQLException {

        String sql = """
            INSERT INTO ct308_but_toan
                (ma_chuyen, tai_khoan_id, loai, so_tien)
            VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement ps =
                     conn.prepareStatement(sql)) {
            ps.setString(1, code);
            ps.setInt(2, accountId);
            ps.setString(3, kind);
            ps.setBigDecimal(4, amount);

            requireOne(
                ps.executeUpdate(),
                "INSERT entry " + kind
            );
        }
    }

    private static void requireOne(
            int count,
            String operation
    ) throws SQLException {
        if (count != 1) {
            throw new SQLException(
                operation + ": expected 1 row, got " + count
            );
        }
    }
}
~~~

### 19.2. Transaction Control Flow in Code

~~~text
setAutoCommit(false)
          │
          ▼
INSERT order → must be 1
          │
          ▼
UPDATE debit → must be 1
          │
          ▼
UPDATE credit → must be 1
          │
          ▼
INSERT DEBIT → must be 1
          │
          ▼
INSERT CREDIT → must be 1
          │
    ┌─────┴──────┐
    ▼            ▼
All pass     Error / count mismatch
    │            │
  commit()     rollback()
~~~

If `debitSender` returns 0, the method throws an exception **before crediting Binh**. If `creditReceiver` returns 0, `rollback()` undoes both the transfer order `INSERT` and An's debit. If `INSERT CREDIT` fails, `rollback()` cancels all prior steps in the same transaction.

### 19.3. Why Use BigDecimal?

`so_du` uses PostgreSQL `NUMERIC(14,2)`. In Java, `BigDecimal` is strongly preferable over binary floating-point `double` for exact decimal monetary arithmetic.

Real systems also enforce value ranges, scale, rounding modes, and currency units explicitly. `BigDecimal` alone does not define rounding rules or currency.

### 19.4. Why Use PreparedStatement?

The `?` placeholders pass values through strongly typed APIs (`setBigDecimal`, `setInt`, `setString`). Never concatenate user inputs directly into SQL strings, which risks SQL injection and formatting bugs.

### 19.5. Limitations of This Code Sample

While the snippet enforces schema constraints and row counts, it is not a full banking application. Specifically:

- It does not re-query before/after **pair balance totals** like the PL/pgSQL `DO` block, even though debit and credit share `amount` and row counts are checked.
- It implements no deadlock/serialization retry loop.
- It does not handle ambiguous post-COMMIT network drops.
- It performs no account authorization checks.
- It lacks multi-currency handling, transfer limits, effective dates, and fraud checks.
- It lacks an immutable production ledger and reconciliation pipeline.

Add those layers according to system architecture and business risk.

### 19.6. Connection Managed by an Outer Transaction

The sample requires `getAutoCommit() == true` before taking manual transaction ownership. If a framework or caller already manages the `Connection`'s transaction, manually calling `commit`/`rollback` or toggling auto-commit breaks the outer transaction boundary.

In Spring, place `@Transactional` on the application service and let repositories join Spring's managed transaction rather than mixing manual JDBC commits ad hoc.

### 19.7. Restoring Connection State After Errors

`finally` calls `setAutoCommit(oldAutoCommit)`. That call itself can fail if the underlying connection died. Production code relies on a connection pool to discard broken connections and manage exception cleanup cleanly.

## 20. Java/Spring: Transaction Boundaries at the Service Layer

Conceptual example:

~~~java
@Service
public class TransferApplicationService {

    private final AccountRepository accounts;
    private final TransferRepository transfers;
    private final EntryRepository entries;

    public TransferApplicationService(
            AccountRepository accounts,
            TransferRepository transfers,
            EntryRepository entries
    ) {
        this.accounts = accounts;
        this.transfers = transfers;
        this.entries = entries;
    }

    @Transactional
    public void transfer(TransferRequest request) {
        transfers.insertRequest(request);

        int debit = accounts.debitIfEnough(
            request.senderId(), request.amount()
        );
        if (debit != 1) {
            throw new IllegalStateException(
                "Insufficient balance or invalid sender account"
            );
        }

        int credit = accounts.creditIfActive(
            request.receiverId(), request.amount()
        );
        if (credit != 1) {
            throw new IllegalStateException(
                "Invalid receiver account"
            );
        }

        entries.insertDebit(request);
        entries.insertCredit(request);
    }
}
~~~

This is an architectural sketch, not a standalone Java file: `AccountRepository`, `TransferRequest`, imports, and framework configuration must be defined in a real project.

Key points:

- `@Transactional` wraps the **entire business use case**.
- All repositories must share the same transaction manager and datasource.
- Business failures must trigger **rollback**, never swallowing exceptions and returning normally.
- Under default Spring settings, unchecked exceptions trigger rollback; checked exceptions may require `rollbackFor` or explicit policies.
- In proxy-based Spring setups, internal calls from one method to another `@Transactional` method on the same bean (*self-invocation*) bypass the proxy and fail to create the expected boundary.
- If a step uses a separate non-enrolled datasource, it will **not** automatically roll back with the other tables.

### 20.1. Dangerous Anti-Pattern: Repositories Committing Individually

~~~text
transfer():
  accountRepository.debit()       → transaction A, COMMIT
  accountRepository.credit()      → transaction B, fails/ROLLBACK
  ledgerRepository.insertEntry()  → transaction C, never runs
~~~

Each repository may issue valid SQL, yet the **business boundary is broken**. You need one transaction encompassing all coordinated writes, not independent repository commits.

### 20.2. Swallowing Exceptions Inside @Transactional

~~~java
@Transactional
public void transfer(...) {
    try {
        accounts.debit(...);
        accounts.credit(...);
    } catch (Exception ex) {
        // Logging only and returning normally: dangerous!
    }
}
~~~

If the method returns cleanly, the transaction manager may COMMIT whichever partial steps ran, depending on configuration and transaction state. Never swallow failures on an atomic money transfer; rethrow or mark rollback-only according to framework rules.

## 21. Edge Cases Requiring Explicit Handling

| Scenario | Observed SQL Behavior | Correct Business Outcome |
|---|---|---|
| Transfer 250 An → Binh, both ACTIVE, sufficient balance | Both UPDATEs match 1 row each | Allow COMMIT after entries balance |
| Transfer 2000 from An | Sender UPDATE matches 0 rows | Full ROLLBACK |
| Nonexistent sender ID | FK failure or 0-row UPDATE | ROLLBACK and report invalid ID |
| Nonexistent receiver ID | FK failure or 0-row receiver UPDATE | ROLLBACK |
| Blocked sender | Sender UPDATE matches 0 rows | ROLLBACK |
| Blocked receiver | Receiver UPDATE matches 0 rows | ROLLBACK, undoing debit as well |
| Same sender and receiver ID | CHECK failure or domain validation error | Reject, no transfer |
| Zero/negative amount | CHECK failure or validation error | Reject |
| Debit entry fails CHECK | Statement fails, transaction aborted | Full ROLLBACK |
| Duplicate transfer code | PRIMARY KEY/UNIQUE conflict | Do not blindly re-run; verify retry |
| Concurrent debit on same account | Lock wait, 0-row UPDATE, or serialization failure | Coordinate concurrency, rollback/retry safely |
| Connection lost before COMMIT | Uncommitted transaction rolls back | Re-verify; do not guess |
| Response lost after COMMIT sent | Unknown whether DB committed | Reconcile via idempotency key; never mint a new key blindly |
| Email sent mid-transaction before ROLLBACK | External email may already be delivered | Use outbox / post-commit coordination |

**Rule of thumb:** never equate “SQL succeeded,” “no exception thrown,” “committed,” and “business logic is valid.”

## 22. Balance Totals and Entries: Two Independent Checks

An important goal of hands-on practice is combining complementary invariants.

### 22.1. Checking Total Balance

~~~sql
SELECT SUM(so_du) AS tong_toan_he
FROM ct308_tai_khoan;
~~~

In our baseline dataset, total balance before and after a successful transfer is **1550**.

### 22.2. Checking Entries for a Transfer Code

~~~sql
SELECT
    ma_chuyen,
    COUNT(*) AS so_dong,
    SUM(
        CASE WHEN loai = 'CREDIT' THEN so_tien
             WHEN loai = 'DEBIT' THEN -so_tien
        END
    ) AS tong_dai_so
FROM ct308_but_toan
WHERE ma_chuyen = 'LAB-SUCCESS-01'
GROUP BY ma_chuyen;
~~~

Expected result: two rows with an algebraic sum of **0**.

### 22.3. When Are Both Checks Still Not Enough?

- Total balance matches, yet money went to the wrong recipient.
- Entries sum to zero, yet they reference the wrong two accounts.
- Order specifies 250 while both DEBIT and CREDIT record 200: entries still net to 0.
- Entries exist for a transfer, yet account balances were never updated.

Hence you must reconcile entries **against the transfer order**, confirming exact account IDs and exact amounts, rather than checking sums alone.

### 22.4. At Which Boundary Should Checks Run?

For money transfers, invariant checks must run **before COMMIT** against the mutated state inside the transaction. Post-hoc reconciliation reports remain valuable for catching bugs in other workflows or legacy data, yet they cannot replace write-time checks.

## 23. PostgreSQL vs. Other Relational DBMSs

Atomicity and invariant principles apply across SQL engines, though transaction syntax and statement behaviors differ.

| DBMS | Transaction Syntax | Affected Row Count | Notes |
|---|---|---|---|
| **PostgreSQL** | `BEGIN/COMMIT/ROLLBACK` | `RETURNING`; `GET DIAGNOSTICS ROW_COUNT` in PL/pgSQL | Statement errors normally abort the transaction; SAVEPOINT; MVCC |
| **MySQL InnoDB** | `START TRANSACTION/COMMIT/ROLLBACK` | `ROW_COUNT()`, driver affected-rows count | Ensure transactional storage engine; many DDL commands implicitly commit |
| **MariaDB** | `START TRANSACTION` | `ROW_COUNT()` and driver API; `RETURNING` varies by command/version | Support depends on storage engine and version |
| **SQL Server** | `BEGIN TRANSACTION` | `@@ROWCOUNT`, `OUTPUT INSERTED...` | `TRY...CATCH`, `XACT_STATE()`, `SET XACT_ABORT` shape error handling |
| **Oracle** | Implicit DML transaction, `COMMIT/ROLLBACK` | `SQL%ROWCOUNT` in PL/SQL | PL/SQL `BEGIN...END` is a block, not a transaction starter; DDL usually commits implicitly |
| **SQLite** | `BEGIN`, `COMMIT`, `ROLLBACK` | `RETURNING`, `changes()` | Locking model differs from client–server RDBMSs; handle `SQLITE_BUSY` |

### 23.1. SQL Server: Checking Affected Rows

T-SQL snippet showing post-UPDATE verification:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.TaiKhoan
SET SoDu = SoDu - @amount
WHERE Id = @senderId
  AND TrangThai = 'ACTIVE'
  AND SoDu >= @amount;

IF @@ROWCOUNT <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Debit failed', 1;
END;

-- Continue updating the receiver and checking @@ROWCOUNT,
-- inserting ledger entries, and calling COMMIT only if all pass.
~~~

This is an **illustrative T-SQL snippet** assuming `@amount` and `@senderId` are already declared. Note that `@@ROWCOUNT` must be read immediately after the DML statement. Do not copy `THROW` syntax verbatim into PostgreSQL.

### 23.2. MySQL/InnoDB

~~~sql
START TRANSACTION;

UPDATE tai_khoan
SET so_du = so_du - 250
WHERE id = 1
  AND trang_thai = 'ACTIVE'
  AND so_du >= 250;

SELECT ROW_COUNT() AS so_hang_ghi_no;

-- Proceed only if exactly 1 row was updated.
-- Then run credit UPDATE, verify, INSERT ledger rows.
-- COMMIT if all conditions pass; otherwise ROLLBACK.
~~~

`ROW_COUNT()` follows MySQL's affected-rows semantics. Verify your driver/DBMS behavior, particularly when an UPDATE assigns identical values (matched vs. changed rows). For non-zero debits, exactly one modified row is expected.

### 23.3. Oracle PL/SQL

In PL/SQL, inspect `SQL%ROWCOUNT` right after an `UPDATE`; if it is not 1, invoke `RAISE_APPLICATION_ERROR` to signal failure and roll back at the chosen transaction boundary. Do not confuse PL/SQL `BEGIN ... END` blocks with `BEGIN TRANSACTION` in PostgreSQL or SQL Server.

### 23.4. ROLLBACK Behavior and Non-Uniform DDL

PostgreSQL supports transactional DDL for most commands, whereas MySQL and Oracle implicitly commit on many DDL statements. Non-transactional storage engines also lack InnoDB-like `ROLLBACK` semantics. Keep money transfers on **transactional tables** and never mix DDL into transfer transactions while assuming every DBMS rolls back identically.

### 23.5. SQLSTATE and Error Handling

On PostgreSQL, you may encounter:

| SQLSTATE | Meaning |
|---|---|
| `23503` | FOREIGN KEY violation |
| `23505` | UNIQUE violation |
| `23514` | CHECK violation |
| `40001` | serialization_failure |
| `40P01` | deadlock_detected |
| `25P02` | transaction is aborted; requires rollback |
| `P0001` | default PL/pgSQL `RAISE EXCEPTION` error |

Applications should separate **user-facing business errors** (insufficient balance, blocked account, duplicate code) from **system errors for logging/retries** (deadlocks, connection drops, DB faults), while avoiding leaking sensitive details about other users' accounts.

## 24. Practice Exercises with Solutions

All exercises use the `ct308_*` TEMP schema from Section 4. For DML exercises, wrap changes in transactions ending with `ROLLBACK` so balances return to An 1000, Binh 400, Chi 150. If previous runs committed changes, recreate fresh seed data in your session.

### Exercise 1. Determine Initial Total Balance

**Prompt:** list all accounts and the total balance.

~~~sql
SELECT id, chu_so_huu, so_du, trang_thai
FROM ct308_tai_khoan
ORDER BY id;

SELECT SUM(so_du) AS tong
FROM ct308_tai_khoan;
~~~

**Answer:** An 1000 ACTIVE, Binh 400 ACTIVE, Chi 150 BLOCKED; total **1550**.

### Exercise 2. Compute Balances After Transferring 250

**Question:** transfer 250 from An to Binh; what are the new balances and pair sum?

**Answer:** An 750, Binh 650, pair sum remains **1400**. System-wide total across all three accounts remains **1550** because Chi is unchanged.

### Exercise 3. Simulate with SELECT Without Mutating Data

~~~sql
SELECT
    id,
    so_du AS truoc,
    CASE
        WHEN id = 1 THEN so_du - 250
        WHEN id = 2 THEN so_du + 250
    END AS du_kien
FROM ct308_tai_khoan
WHERE id IN (1, 2)
ORDER BY id;
~~~

**Answer:** ID 1 projected at 750, ID 2 projected at 650. This is purely a `SELECT`; nothing in the database changed.

### Exercise 4. Conditional Debit UPDATE

~~~sql
BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du - 250
WHERE id = 1
  AND trang_thai = 'ACTIVE'
  AND so_du >= 250
RETURNING id, so_du;

ROLLBACK;
~~~

**Answer:** inside the transaction, row ID 1 returns 750; after `ROLLBACK`, An returns to 1000.

### Exercise 5. Detecting Insufficient Funds

~~~sql
BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du - 2000
WHERE id = 1
  AND so_du >= 2000
RETURNING id;

ROLLBACK;
~~~

**Answer:** `RETURNING` produces **0 rows**. Any transfer workflow requiring a successful debit must stop and roll back rather than crediting the receiver.

### Exercise 6. Error When Ignoring a 0-Row UPDATE

**Scenario:** debiting An by 2000 matches 0 rows, crediting Binh by 2000 matches 1 row, and then `COMMIT` runs.

**Answer:** Binh's balance jumps from 400 to 2400 while An stays at 1000. The total-balance invariant is broken. This is a business bug **even though the transaction was atomic** over the mutations executed. Always check row counts after each step.

### Exercise 7. Inserting Two Properly Typed Entries

~~~sql
BEGIN;

INSERT INTO ct308_lenh_chuyen
    (ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('BT-308-07', 1, 2, 50);

INSERT INTO ct308_but_toan
    (ma_chuyen, tai_khoan_id, loai, so_tien)
VALUES
    ('BT-308-07', 1, 'DEBIT', 50),
    ('BT-308-07', 2, 'CREDIT', 50);

SELECT
    ma_chuyen,
    COUNT(*) AS dem,
    SUM(
        CASE WHEN loai = 'CREDIT' THEN so_tien
             ELSE -so_tien END
    ) AS chenhlech
FROM ct308_but_toan
WHERE ma_chuyen = 'BT-308-07'
GROUP BY ma_chuyen;

ROLLBACK;
~~~

**Answer:** two entries, net difference **0**. However, this exercise only illustrates inserting entries; it **did not update account balances**, so you must not `COMMIT` this alone as a complete transfer.

### Exercise 8. FOREIGN KEY Violation

**Prompt:** try inserting a transfer order for nonexistent receiver ID 999.

~~~sql
BEGIN;

INSERT INTO ct308_lenh_chuyen
    (ma_chuyen, tai_khoan_gui, tai_khoan_nhan, so_tien)
VALUES ('BT-308-08', 1, 999, 50);

ROLLBACK;
~~~

**Answer:** rejected by the receiver FK constraint. `ROLLBACK` ends the aborted transaction, saving no new order.

### Exercise 9. CHECK Constraint Violation

**Prompt:** what happens if you insert an entry with `so_tien = -20`?

**Answer:** `CHECK (so_tien > 0)` rejects the row. Once an error occurs inside a PostgreSQL transaction, roll back the transaction or restore an appropriate savepoint. In a real transfer, roll back the entire operation.

### Exercise 10. Blocked Account

~~~sql
SELECT id, trang_thai
FROM ct308_tai_khoan
WHERE id = 3;

BEGIN;

UPDATE ct308_tai_khoan
SET so_du = so_du - 50
WHERE id = 3
  AND trang_thai = 'ACTIVE'
  AND so_du >= 50
RETURNING id;

ROLLBACK;
~~~

**Answer:** Chi is BLOCKED, so `UPDATE` returns 0 rows. Do not proceed with transferring out of Chi under the lesson's rules.

### Exercise 11. Verifying Debit–Credit Amounts

**Prompt:** a 250 transfer order has two entries: DEBIT 250, CREDIT 200. What is the algebraic sum of the entries?

\[
-250 + 200 = -50
\]

**Answer:** `-50`, not 0. The entry-balance invariant is broken; the transaction must roll back. Even if DEBIT were 200 and CREDIT 200 (netting to 0), they would still **disagree with the order amount 250**, so reconciling against the order record is essential.

### Exercise 12. Why Can Total Balance Still Be Conserved Yet Business Logic Fails?

**Prompt:** An is debited 250 and Chi is credited 250 instead of Binh.

**Answer:** system-wide balance remains 1550, yet the wrong person received the money. You must verify recipient IDs and match entries against `tai_khoan_nhan` on the order, not merely check the total sum.

### Exercise 13. SAVEPOINT and ROLLBACK

~~~sql
BEGIN;
UPDATE ct308_tai_khoan
SET so_du = so_du + 20
WHERE id = 1;

SAVEPOINT moc;

UPDATE ct308_tai_khoan
SET so_du = so_du + 30
WHERE id = 1;

ROLLBACK TO SAVEPOINT moc;

SELECT so_du
FROM ct308_tai_khoan
WHERE id = 1;

ROLLBACK;
~~~

**Answer:** the `SELECT` inside the transaction observes 1020. After the outer `ROLLBACK`, An reverts to 1000. Even `RELEASE SAVEPOINT` would not independently commit the retained update.

### Exercise 14. Concurrent Transfers Exceeding Balance

**Prompt:** An has 1000; A tries to transfer 700 and B tries to transfer 500 concurrently. With relative conditional UPDATEs checking `so_du >= amount`, can both commit?

**Answer:** no, assuming both really debit An's account with no concurrent deposits. After one commits, An has 300 or 500 left, insufficient for the other. The second must hit a 0-row UPDATE or concurrency error and roll back/retry per policy.

### Exercise 15. Duplicate Idempotency Key

**Prompt:** a transfer code has already committed. A retry using `ON CONFLICT DO NOTHING RETURNING ma_chuyen` yields 0 rows. Should the code proceed with the two balance UPDATEs?

**Answer:** no. Verify whether it is a retry of the original request and return the prior result or conflict branch accordingly. Continuing to debit/credit would transfer funds twice.

### Exercise 16. Connection Dropped After COMMIT

**Prompt:** the server may have committed a transfer, yet the client never received the reply. Should the client unconditionally retry with a new code?

**Answer:** no. Commit outcome is unknown from the client's perspective. Query using the stable request key and idempotency mechanism before deciding; never blindly invent a new key and transfer again.

### Exercise 17. Single JDBC Connection

**Prompt:** the debit method uses Connection A and the credit method uses Connection B, each committing separately. Is the transfer atomic?

**Answer:** no. Two Connections run independent transactions. Use the same Connection/transaction manager, or a distributed/compensating architecture if separate resource managers are involved.

### Exercise 18. Rollback vs. Savepoint Choice

**Prompt:** An was debited, and crediting Binh failed. Can we roll back just the credit step, keep the debit, and commit?

**Answer:** not for a balanced money transfer. You must roll back **all** changes of the transfer. Savepoints are only suitable if the retained partial state still upholds business invariants.

### Exercise 19. Finding Orders with Mismatched Entries

**Prompt:** among stored orders, find any missing two entries or having mismatched account IDs/amounts.

**Suggested Answer:** use a `LEFT JOIN` from transfer orders to entries, `GROUP BY ma_chuyen`, `COUNT(bt.id)`, and filtered `COUNT` expressions verifying matching `DEBIT`/`CREDIT` account IDs and amounts as shown in Section 18. If all transfers are consistent, the result set is empty.

### Exercise 20. Designing the Complete Transaction Flow

**Prompt:** write out in words the steps to handle both successful and failed transfer requests.

**Answer:**

1. Validate the request, permissions, sender/receiver accounts, and request code.
2. Start a transaction.
3. Lock/check required rows and detect duplicate codes.
4. `INSERT` the transfer order.
5. Conditional debit `UPDATE` checking sufficient funds; assert exactly 1 row affected.
6. Credit `UPDATE`; assert exactly 1 row affected.
7. `INSERT` both ledger entries; assert all rows written.
8. Verify IDs, amounts, and balancing invariants.
9. `COMMIT` if every condition holds; otherwise `ROLLBACK`.
10. On an ambiguous `COMMIT` response drop, reconcile via idempotency key rather than blindly re-sending.

## 25. Common Practice Pitfalls

| Pitfall | Why It Is Dangerous | Remedy |
|---|---|---|
| Two UPDATEs in separate autocommit statements | Only one side may commit | Wrap in a single transaction |
| Sender UPDATE without sufficient-balance check | Can violate CHECK or go negative | Add sufficient-balance WHERE clause, check row count |
| Proceeding after a 0-row UPDATE | Can credit recipient out of thin air | Treat as business failure → rollback |
| Checking only total balance | Can send money to the wrong recipient | Check exact IDs and amounts on both sides |
| Checking only DEBIT–CREDIT = 0 | Equal wrong amounts still net to 0 | Reconcile against the transfer order |
| Writing entries outside the transaction | Balances and ledger can diverge | Keep inside the same transaction boundary |
| Re-running UPDATE after duplicate-key conflict | Can double-transfer funds | Use idempotency status check |
| Using `MAX(id)` to fetch inserted order ID | Can grab another transaction's ID | Use `RETURNING` / generated keys |
| Using two separate Connections | Not in the same transaction | Share one Connection / transaction manager |
| Catching and swallowing exceptions in Spring | Partial work can commit | Propagate exceptions or mark rollback-only |
| Issuing more queries after a PostgreSQL error | Transaction is aborted | `ROLLBACK` or restore an appropriate savepoint |
| Checking invariants after COMMIT | Too late to roll back that transaction | Verify invariants before COMMIT |
| Holding locks across slow external API calls | Causes lock waits and deadlocks | Keep transactions short |
| Assuming timeout implies rollback | Server may have committed | Reconcile using idempotency key |
| Resetting sequences to fill gaps | Risks duplicate ID collisions | Accept sequence gaps |
| Inspecting TEMP tables from another connection | TEMP tables are session-private | Use the same connection, or regular sandbox tables for concurrency labs |
| Relying on FKs instead of authorization | FKs only check referential existence | Enforce account ownership/permissions |
| Treating global SUM as proof under concurrency | Other snapshots/transactions move totals | Lock and verify the target pair and order entries |

## 26. Pre-COMMIT Checklist for a Money Transfer

Use this checklist as a verification protocol:

1. **Is the request code unique and stable across retries?**
2. **Are sender and receiver two distinct accounts?**
3. **Do both account IDs exist and fall within authorized scope?**
4. **Are both accounts in a business-permitted state?**
5. **Is the amount positive with valid currency and precision?**
6. **Are all mutations enclosed in a single transaction?**
7. **Are appropriate locks/checks in place for concurrency hazards?**
8. **Does the debit UPDATE enforce sufficient funds at write time?**
9. **Did the debit UPDATE affect exactly 1 row?**
10. **Did the credit UPDATE affect exactly 1 row?**
11. **Do debited and credited amounts match the request?**
12. **Were the exact sender and receiver IDs from the order updated?**
13. **Are there exactly one DEBIT and one CREDIT entry?**
14. **Do both entries share the order code and match the order amount?**
15. **Is the sender–receiver pair balance sum conserved?**
16. **Did all FK/CHECK/UNIQUE constraints succeed?**
17. **If any statement returns 0 rows, is there an explicit rollback path?**
18. **If any statement errors, does the transaction roll back instead of continuing?**
19. **If COMMIT fails or drops its reply, can outcome be verified by code?**
20. **Are non-DB side effects handled outside the retryable transaction?**
21. **Are audit/outbox rows written within the same transaction if needed?**
22. **Does COMMIT run only after all checks pass, with rollback otherwise?**

## 27. Summary

Practicing money transfers highlights **three distinct layers of protection**:

1. **Transaction boundary:** group the debit, credit, transfer order, and ledger entries into **one atomic unit**.
2. **Data invariants:** non-negative balances; exact accounts; debits = credits = requested amount; conserved internal balance sum; exact affected row counts.
3. **Failure handling:** if any check fails, an UPDATE hits 0 rows, a constraint errors, or concurrency conflicts arise, **never COMMIT the remainder**; `ROLLBACK` everything and apply proper retry/idempotency handling.

In PostgreSQL, `BEGIN`/`COMMIT`/`ROLLBACK` establish the boundary; `UPDATE ... WHERE so_du >= ... RETURNING` verifies mutations; PL/pgSQL `GET DIAGNOSTICS ROW_COUNT` and `RAISE EXCEPTION` turn silent business failures into explicit aborts; and JDBC/Spring place boundaries and coordination at the service layer.

**Core takeaway:** a transaction can be atomic yet remain business-incorrect if row counts and invariants are not checked. Only by combining **proper boundaries → proper conditions → proper entries → pre-COMMIT checks → rollback on failure** does a money transfer gain a trustworthy foundation for production systems.
