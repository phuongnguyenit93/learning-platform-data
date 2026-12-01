# Recognizing Dirty Reads, Non-Repeatable Reads, and Phantom Reads

A `SELECT` query can be completely valid syntactically yet return surprising results when **two transactions access data concurrently**. For instance, transaction A reads an account balance while transaction B modifies the balance and later cancels the change; or A reads an order list twice and B inserts a new order in between.

Three key anomalies to recognize in SQL are:

1. **Dirty read:** reading a change made by another transaction before that change **has been committed**.
2. **Non-repeatable read:** re-reading **the same row** within the same transaction and seeing a different value because another transaction **committed** an update.
3. **Phantom read:** re-running a query with the **same filter predicate** within the same transaction and seeing **the set of matching rows change**, for example when a new matching row appears after another transaction commits.

These phenomena depend not only on what the two `SELECT` statements say, but also on **when each statement runs, transaction boundaries, commit/rollback timing, and the isolation level** enforced by the DBMS.

This lesson belongs to **Database SQL → SQL Transactions → Recognizing Dirty Reads, Non-Repeatable Reads, and Phantom Reads**. We will analyze A/B execution schedules with concrete examples, practice in PostgreSQL and SQL Server, compare with MySQL/InnoDB, and choose isolation levels and query designs to fit business requirements.

> **Safety scope:** hands-on exercises use dedicated tables in a **test database**, never production data. Two-connection examples must be executed **interleaved in the exact order shown**, not pasted all at once into a single SQL window.

---

## 1. Reviewing Transactions, COMMIT, and ROLLBACK

A transaction is a unit of work comprising one or more SQL statements, with guarantees of **atomicity, consistency, isolation, and durability** (ACID) according to DBMS and storage engine capabilities.

Simple pattern:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
```

`COMMIT` confirms changes so they become part of the accepted transactional state. Replacing `COMMIT` with `ROLLBACK` undoes the transaction's changes per DBMS rules.

### Uncommitted vs. Committed State

Suppose the source row has `balance = 1000`:

```text
Time            Transaction B            State of Change
---------       ------------------------ -------------------
t0              --                       1000 committed
t1              BEGIN                    transaction starts
t2              UPDATE balance = 900     900 uncommitted
t3              ROLLBACK                 900 discarded
t4              --                       1000 remains the committed value
```

Can transaction A reading the balance at **t2** observe **900**? The answer depends on the isolation level and how the DBMS implements it.

### What Does "Within the Same Transaction" Mean?

Two `SELECT` statements form a true example of a **non-repeatable read** or **phantom read** only when both run **inside the same transaction A**, with transaction B intervening in between.

If the connection runs in autocommit mode and each `SELECT` is its own transaction, differing results simply reflect data changing **between two separate transactions**. Do not call that a non-repeatable read inside **one transaction** when no overarching transaction exists.

### Two Connections Are Needed for Two Independent Transactions

In tools like MySQL Workbench, DBeaver, `psql`, SSMS, or a Java application, use **two genuinely separate connections**:

```text
Connection A — reader                    Connection B — writer
-------------------                      -------------------
BEGIN                                    BEGIN
SELECT ...             ← old value
                                         UPDATE/INSERT ...
                                         COMMIT or ROLLBACK
SELECT ...             ← compare
COMMIT
```

**Two tabs sharing one connection are not necessarily two independent transactions.** If your tool reuses one connection across tabs, explicitly open two separate sessions.

---

## 2. Quick Comparison Table of the Three Phenomena

| Phenomenon | What Does B Do? | Did B Commit When A Sees the Difference? | What Does A Observe? |
| --- | --- | --- | --- |
| **Dirty read** | Modifies or inserts data | **Not yet** | A reads temporary data that B may later roll back |
| **Non-repeatable read** | Modifies a previously read row | **Yes** | A re-reads **the same row by key** and sees a different value |
| **Phantom read** | Inserts/deletes rows or alters predicate membership | **Yes** | A re-runs **the same filter** and sees a different count/set of matching rows |

Three classification questions:

1. **Did A read data B has not yet committed?** If yes, that is a dirty read.
2. **Did A re-read the exact same row by the same key and see its value change after B committed?** That is a classic non-repeatable read.
3. **Did A re-run the same set query and see matching rows appear or disappear?** That is a classic phantom read.

A changed result **alone does not identify the phenomenon**. You must also observe B's commit status, the keys read, and the filter predicate.

## 3. Dirty Read: A Sees B's Unconfirmed Data

### 3.1. Execution Schedule

Initially, account 1 has balance 1000.

| Step | Transaction A — reader | Transaction B — writer | Notes |
| ---: | --- | --- | --- |
| 1 | — | `BEGIN` | B begins |
| 2 | — | `UPDATE balance = 900 WHERE id=1` | B has not committed |
| 3 | `SELECT balance WHERE id=1` → **900** | — | A reads B's temporary change |
| 4 | — | `ROLLBACK` | B cancels update |
| 5 | `SELECT balance WHERE id=1` → **1000** | — | 900 never became a committed value |

Step **3** is the dirty read: A read 900 while transaction B could still discard it.

### 3.2. Why Are Dirty Reads Dangerous?

If application A relies on balance 900 to tell a customer they were debited or to reject a payment, and B rolls back, A acted on **an unconfirmed state**.

Other examples:

- Revenue report reads an uncommitted order, counting an order that gets rolled back.
- Email service sends "order completed" based on a status still being edited in another transaction.
- Credit-limit check reads a temporary unapproved figure.
- Aggregation job reads multiple partial changes from an unfinished transaction, producing totals inconsistent with any real final state.

Dirty reads are not merely "slightly stale reads." They mean **reading data that may never exist after commit/rollback**.

### 3.3. Distinguishing Dirty Reads from Reading Committed Data That Later Changes

If B **COMMITs** 900 before A reads, A seeing 900 is reading a confirmed state, **not a dirty read**.

Even if B later updates it back to 1000 in another transaction, A's initial read of 900 was not dirty merely because the value changed later. The distinguishing phrase is **uncommitted at the moment A reads**.

---

## 4. Hands-On Dirty Read in SQL Server

**Very important note:** PostgreSQL **does not allow dirty reads as in classic READ UNCOMMITTED**; in PostgreSQL, `READ UNCOMMITTED` behaves like `READ COMMITTED`. Therefore, the dirty-read lab uses **SQL Server** to clearly demonstrate an engine that permits `READ UNCOMMITTED`.

### 4.1. Setup in SQL Server Test Database

Run **once before opening both transactions**:

```sql
-- SQL Server, not PostgreSQL.
CREATE TABLE dbo.tx_dirty_lab_303 (
    account_id INT NOT NULL PRIMARY KEY,
    balance DECIMAL(12, 2) NOT NULL
);

INSERT INTO dbo.tx_dirty_lab_303 (account_id, balance)
VALUES (1, 1000.00);
```

Verify both Connection A and Connection B point to the test database containing this table.

### 4.2. B — Writer: Modify Without Committing

On **Connection B**:

```sql
BEGIN TRANSACTION;

UPDATE dbo.tx_dirty_lab_303
SET balance = 900.00
WHERE account_id = 1;

-- STOP HERE.
-- Keep transaction B open; DO NOT COMMIT.
```

### 4.3. A — Reader: Use READ UNCOMMITTED

On **Connection A**:

```sql
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

BEGIN TRANSACTION;

SELECT account_id, balance
FROM dbo.tx_dirty_lab_303
WHERE account_id = 1;

-- Under this schedule, A can observe 900.00
-- even though B has not committed.
```

SQL Server's `READ UNCOMMITTED` permits reading uncommitted modifications in cases like this example.

### 4.4. B Rolls Back; A Reads Again

Back on **Connection B**:

```sql
ROLLBACK TRANSACTION;
```

Then on **Connection A**:

```sql
SELECT account_id, balance
FROM dbo.tx_dirty_lab_303
WHERE account_id = 1;

COMMIT TRANSACTION;
```

A reads **1000.00** again. The **900.00** on the first read was a change B later discarded.

After practicing, reset Connection A's isolation level to an application-appropriate default, e.g.:

```sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
```

### 4.5. Why Can the Same Schedule Block Under READ COMMITTED?

In SQL Server using traditional **lock-based** READ COMMITTED, while B holds an exclusive write lock on the row, A normally must **wait for B to commit or roll back** before reading that row. If the database enables **READ_COMMITTED_SNAPSHOT**, A reads the **previously committed version** instead of blocking. Both mechanisms prevent A from reading B's uncommitted value.

Never claim every READ COMMITTED implementation blocks readers with the exact same lock type: it depends on the DBMS and snapshot/versioning settings.

### 4.6. NOLOCK Is Not a "Free Speed Boost"

SQL Server provides the `WITH (NOLOCK)` table hint, corresponding to reading without taking shared locks and permitting dirty reads:

```sql
-- SQL Server syntax illustration only; discouraged for financial reporting:
SELECT balance
FROM dbo.tx_dirty_lab_303 WITH (NOLOCK)
WHERE account_id = 1;
```

Beyond dirty reads, reading concurrently changing data can produce inconsistent scan results depending on the situation. `NOLOCK` does not mean zero locks of any kind, nor does it turn inaccurate numbers into valid ones.

**For money, audits, orders, and inventory, never choose NOLOCK just to avoid waiting at the expense of correctness.**

---

## 5. Non-Repeatable Read: Same Row, Two Values After COMMIT

A non-repeatable read occurs when transaction A reads **a specific row**, B commits a modification to that row, and A re-reads the same row getting a different value.

### 5.1. Execution Schedule

Initially, item 101 has price 100.

| Step | A — reader | B — writer |
| ---: | --- | --- |
| 1 | `BEGIN` | — |
| 2 | `SELECT price WHERE item_id=101` → **100** | — |
| 3 | — | `BEGIN` |
| 4 | — | `UPDATE price=130 WHERE item_id=101` |
| 5 | — | `COMMIT` |
| 6 | `SELECT price WHERE item_id=101` → **130** | — |
| 7 | `COMMIT` | — |

A's second read returns a different result inside **the same transaction A**.

### 5.2. Dirty Read and Non-Repeatable Read Are Not the Same

Here B **already committed** before A observed 130. Therefore this is **not** a dirty read.

Notably, transaction A lacks a **fixed view** of the same row's value across two `SELECT`s.

### 5.3. Re-Reading the Same Key, Not Just Any SELECT

A clear example:

```sql
SELECT price
FROM catalog
WHERE item_id = 101;
```

If the first run returns 100 and the second returns 130 (with B committing the change in between), identifying a non-repeatable read is straightforward.

If the query changes predicates—say, the second adds `WHERE price > 120`—you are no longer comparing two reads of the same condition. Keep **the key and business question identical** to diagnose the phenomenon.

---

## 6. Preparing the PostgreSQL Dataset to Practice the Next Two Phenomena

Examples of **non-repeatable read** and **phantom read** run cleanly on PostgreSQL under `READ COMMITTED`.

**Note on shared tables:** two independent connections need to see **the same table**. Therefore this lesson uses a **regular table in a test database**, not `CREATE TEMP TABLE`; PostgreSQL temp tables belong to a single session and cannot be shared across two connections.

In your test database, create the table:

```sql
CREATE TABLE tx_orders_lab_303 (
    order_id     INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL,
    amount       NUMERIC(12, 2) NOT NULL,
    status       TEXT NOT NULL
);

INSERT INTO tx_orders_lab_303 (
    order_id, customer_id, amount, status
)
VALUES
    (101, 1, 100.00, 'PAID'),
    (102, 1, 200.00, 'PAID'),
    (103, 1,  50.00, 'DRAFT'),
    (201, 2,  75.00, 'PAID');
```

Inspect the data:

```sql
SELECT order_id, customer_id, amount, status
FROM tx_orders_lab_303
ORDER BY order_id;
```

Initial table:

| order_id | customer_id | amount | status |
| ---: | ---: | ---: | --- |
| 101 | 1 | 100.00 | PAID |
| 102 | 1 | 200.00 | PAID |
| 103 | 1 | 50.00 | DRAFT |
| 201 | 2 | 75.00 | PAID |

Sample report query:

```sql
SELECT order_id, amount
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID'
ORDER BY order_id;
```

Initially, customer 1 has **two PAID orders**: 101 and 102; total PAID amount is **300.00**.

### Practice Rules

- Create the table **once**, then open **two connections A/B** to the same database.
- Do not open transactions A and B on the same connection.
- Do not run `BEGIN` and `COMMIT` of all steps in one continuous batch; interleave step by step as instructed.
- After each scenario, close both transactions before cleaning up data.
- If data changed from an earlier run, restore `order_id=101` to 100 and delete `order_id=104` **after all transactions have ended**.
- Never run `TRUNCATE` or alter the schema while lab transactions A/B remain open.

---

## 7. Hands-On Non-Repeatable Read in PostgreSQL READ COMMITTED

### Step 1: A Starts READ COMMITTED and Reads First

On **Connection A**:

```sql
BEGIN;

SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT amount
FROM tx_orders_lab_303
WHERE order_id = 101;

-- Result: 100.00
-- Keep transaction A open.
```

### Step 2: B Updates and COMMITs

On **Connection B**:

```sql
BEGIN;

UPDATE tx_orders_lab_303
SET amount = 130.00
WHERE order_id = 101;

COMMIT;
```

B has committed the new value 130.

### Step 3: A Re-Reads in the Same Transaction

Back on **Connection A**:

```sql
SELECT amount
FROM tx_orders_lab_303
WHERE order_id = 101;

-- Result: 130.00

COMMIT;
```

Result table for A's two reads:

| A's Read | B's Commit State | amount |
| --- | --- | ---: |
| Read 1 | Before B's change | 100.00 |
| Read 2 | After B commits | 130.00 |

This is a **non-repeatable read** on the same row `order_id=101`.

### Why Does READ COMMITTED Permit This?

In PostgreSQL, a normal `SELECT` in a `READ COMMITTED` transaction sees **a snapshot of committed data as of when that statement starts**. Two `SELECT`s inside the same transaction start at different times and receive two different snapshots.

`READ COMMITTED` protects against reading **uncommitted** changes, yet **does not promise** that re-reading the same row returns the same value.

### Cleaning Up After the Example

Once both A and B finish:

```sql
UPDATE tx_orders_lab_303
SET amount = 100.00
WHERE order_id = 101;
```

Run this cleanup **outside** the two demo transactions, with autocommit on or committing explicitly if required.

---

## 8. Hands-On Preventing Non-Repeatable Reads with PostgreSQL REPEATABLE READ

Repeat the scenario above, setting transaction A to `REPEATABLE READ`.

### Step 1: A Opens Transaction and Reads

**Connection A**:

```sql
BEGIN;

SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT amount
FROM tx_orders_lab_303
WHERE order_id = 101;

-- 100.00
-- Keep transaction A open.
```

In PostgreSQL, the `REPEATABLE READ` snapshot is established when the transaction executes its first eligible query—do not assume the snapshot is always captured at the `BEGIN` command itself.

### Step 2: B Updates and COMMITs

**Connection B**:

```sql
BEGIN;

UPDATE tx_orders_lab_303
SET amount = 130.00
WHERE order_id = 101;

COMMIT;
```

### Step 3: A Re-Reads

**Connection A**:

```sql
SELECT amount
FROM tx_orders_lab_303
WHERE order_id = 101;

-- PostgreSQL REPEATABLE READ, ordinary SELECT: 100.00

COMMIT;
```

Even though B committed 130, A still observes **100** through its transaction snapshot. A subsequent new transaction can see 130.

### Meaning: Consistent Snapshot, Not Permanent Row Locks

A does not have to block B from updating just to keep reading the old version. PostgreSQL uses row versioning (*MVCC*) to give each transaction its appropriate view.

However, if A later **attempts to update the very row B modified after A's snapshot**, PostgreSQL `REPEATABLE READ` aborts one transaction with a concurrent update/serialization error per its rules. Never assume "because I read the old version, I am allowed to overwrite without conflict."

Clean up after transactions finish:

```sql
UPDATE tx_orders_lab_303
SET amount = 100.00
WHERE order_id = 101;
```

---

## 9. Phantom Read: The Set of Qualifying Rows Changes

A phantom read does not require an existing row changing its amount. It commonly happens when B **INSERTs** a new row matching A's predicate and A re-runs **the same set query**.

### 9.1. Execution Schedule

Initially, customer 1 has two `PAID` orders: 101 and 102.

| Step | A — reader | B — writer |
| ---: | --- | --- |
| 1 | `BEGIN` | — |
| 2 | `SELECT order_id WHERE customer_id=1 AND status='PAID'` → **101,102** | — |
| 3 | — | `BEGIN` |
| 4 | — | `INSERT order_id=104, customer_id=1, status='PAID'` |
| 5 | — | `COMMIT` |
| 6 | Re-run **same SELECT** → **101,102,104** | — |
| 7 | `COMMIT` | — |

Row 104 **appears as a new row in the result set** on the second read: that is a phantom.

### 9.2. Why Is It Called a "Phantom"?

The term *phantom* refers to a row **appearing or vanishing when repeating a conditional query**. It does not mean the record is fake, uncommitted, or absent from disk.

In this example, order 104 is a **validly committed row from B**. The anomaly is that **the result set seen by A is unstable within the same transaction**.

### 9.3. Phantoms Can Result from Multiple Operations

A query set defined by:

```sql
WHERE customer_id = 1 AND status = 'PAID'
```

can change when B commits:

- **INSERT** a new order with `status='PAID'` → row appears.
- **DELETE** an existing `PAID` order → row disappears.
- **UPDATE status='DRAFT' → 'PAID'** on an existing order → previously excluded row enters the set.
- **UPDATE status='PAID' → 'CANCELLED'** → row leaves the set.

Thus phantoms do not come exclusively from `INSERT`; the essence is that **membership in the set matching the predicate changes**.

---

## 10. Hands-On Phantom Read in PostgreSQL READ COMMITTED

Ensure `order_id=104` does not exist yet. If left over from an earlier run, after closing old transactions:

```sql
DELETE FROM tx_orders_lab_303
WHERE order_id = 104;
```

### Step 1: A Reads the Set and Total

**Connection A**:

```sql
BEGIN;

SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT order_id, amount
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID'
ORDER BY order_id;

SELECT COUNT(*) AS paid_order_count,
       SUM(amount) AS paid_total
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID';

-- List: 101,102
-- COUNT = 2, SUM = 300.00
-- Keep transaction A open.
```

### Step 2: B Inserts a Matching Row and COMMITs

**Connection B**:

```sql
BEGIN;

INSERT INTO tx_orders_lab_303 (
    order_id, customer_id, amount, status
)
VALUES (104, 1, 40.00, 'PAID');

COMMIT;
```

### Step 3: A Repeats the Exact Same Condition

**Connection A**:

```sql
SELECT order_id, amount
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID'
ORDER BY order_id;

SELECT COUNT(*) AS paid_order_count,
       SUM(amount) AS paid_total
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID';

-- List: 101,102,104
-- COUNT = 3, SUM = 340.00

COMMIT;
```

Interpreting the results:

| A's Read | order_id in Result | COUNT | SUM |
| --- | --- | ---: | ---: |
| Before B commits | 101, 102 | 2 | 300.00 |
| After B commits | 101, 102, 104 | 3 | 340.00 |

**Specifically the appearance of ID 104** makes this an unmistakable phantom example, not merely a changed total.

Clean up after A/B finish:

```sql
DELETE FROM tx_orders_lab_303
WHERE order_id = 104;
```

### Why Is Comparing Only SUM Not Enough?

Suppose B **only updated order 101's amount from 100 to 140**. Then:

- The total rises from 300 to 340.
- Yet the row list remains 101 and 102.

A changed `SUM` **does not prove a phantom occurred**; it could be a non-repeatable read of a column in an existing row. To tell them apart, inspect both **the `order_id` key set** and the measured column.

---

## 11. Hands-On Preventing Phantoms in PostgreSQL REPEATABLE READ

Set A to `REPEATABLE READ` and keep B's insertion schedule.

### A: Initial Snapshot

```sql
BEGIN;

SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT order_id
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID'
ORDER BY order_id;

-- 101,102
-- Keep A open.
```

### B: Insert New Order and COMMIT

```sql
BEGIN;

INSERT INTO tx_orders_lab_303 (
    order_id, customer_id, amount, status
)
VALUES (104, 1, 40.00, 'PAID');

COMMIT;
```

### A: Read Again

```sql
SELECT order_id
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID'
ORDER BY order_id;

-- PostgreSQL REPEATABLE READ: still 101,102

COMMIT;
```

After A finishes and starts **another transaction**, committed order 104 appears.

Clean up:

```sql
DELETE FROM tx_orders_lab_303
WHERE order_id = 104;
```

### An Important Difference Between the Standard and PostgreSQL

Under the **classic SQL standard isolation table**, `REPEATABLE READ` must prevent dirty reads and non-repeatable reads, while **phantom reads may still be allowed**.

However, PostgreSQL implements `REPEATABLE READ` using one consistent transaction snapshot and **also prevents phantoms for ordinary SELECTs**. Therefore, never state "REPEATABLE READ definitely allows phantoms" when describing PostgreSQL.

Real-world protection can be **stronger than the minimum in the standard table**.

---

## 12. Distinguishing by Row Key and Predicate

The three anomalies are easy to confuse if you merely say "reading twice gave different answers."

### 12.1. Same Row, Column Changed

```sql
SELECT amount
FROM tx_orders_lab_303
WHERE order_id = 101;
```

First read is 100; B commits `UPDATE amount=130`; second read is 130. Classic **non-repeatable read**.

### 12.2. New Row Matching Predicate

```sql
SELECT order_id
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID';
```

First read has 101,102; B commits `INSERT 104`; second read has 101,102,104. Classic **phantom read**.

### 12.3. Existing Row Changes Status and Enters the Set

Suppose order 103 already exists with `status='DRAFT'`, so it is outside the `PAID` set. B commits:

```sql
UPDATE tx_orders_lab_303
SET status = 'PAID'
WHERE order_id = 103;
```

A re-runs `status='PAID'` and now sees order 103. This can be described as a **phantom via set-membership change**, even though B ran UPDATE rather than INSERT.

### 12.4. Both Phenomena Can Happen Together

B could both update order 101's amount and insert order 104, then commit. A's second read sees:

- order 101's `amount` changed: non-repeatable read.
- order 104 appeared: phantom read.

Do not force a multi-change schedule into **only one** category. Point out each specific observation.

### 12.5. How Is a Deleted Row Classified?

If A reads by **a specific key**, B deletes and commits, and A's next read finds nothing, that is a change to the previously read record; some references group it under a broad non-repeatable read definition.

If A reads **a set of rows by predicate** and a member disappears, we observe a **predicate result-set change**, commonly used to illustrate phantoms.

What matters in practice is accurately describing **the execution schedule and observation criteria**, not arguing labels over a vague single-line example.

---

## 13. Classic Isolation Level Matrix

The SQL standard introduces four isolation levels:

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read |
| --- | --- | --- | --- |
| **READ UNCOMMITTED** | Possible | Possible | Possible |
| **READ COMMITTED** | Not allowed | Possible | Possible |
| **REPEATABLE READ** | Not allowed | Not allowed | Possible per classic model |
| **SERIALIZABLE** | Not allowed | Not allowed | Not allowed |

**How to read the table:** "Possible" means the level **makes no guarantee to prevent** that anomaly under the model—not that the anomaly occurs every time. "Not allowed" means the level is expected to prevent that anomaly.

The table above is the **classic** teaching model. Real DBMSs use MVCC, statement snapshots, transaction snapshots, range locks, or conflict checks that provide stronger behavior than the minimum.

### READ UNCOMMITTED

Lowest isolation level in the classic table. Can read uncommitted data on DBMSs supporting dirty reads. Unsuitable for metrics requiring accuracy over finalized transactions.

### READ COMMITTED

Reads only committed data per DBMS semantics. Data can still change between **two SELECTs in one transaction** because statements can observe different commits.

### REPEATABLE READ

Targets stability when re-reading previously read data. However, handling of **predicates/ranges and new rows** varies by product: one system uses row locks and still permits phantoms, while another uses transaction snapshots and avoids phantoms in consistent reads.

### SERIALIZABLE

Targets outcomes **equivalent to some serial execution order** of transactions, even if they overlap physically. It is the strongest of the four standard levels, yet can incur **lock waits, deadlocks, or serialization failures** requiring application handling and retries.

**Do not think SERIALIZABLE means transactions always execute strictly one after another.** A DBMS can run them concurrently and abort schedules that cannot be serialized.

---

## 14. PostgreSQL: How Isolation Levels Work in Practice

In PostgreSQL, remember these practical rules:

| Declared Level | Notable Behavior of Ordinary SELECTs |
| --- | --- |
| `READ UNCOMMITTED` | Treated by PostgreSQL as `READ COMMITTED`; **no dirty reads** |
| `READ COMMITTED` | Each read sees a snapshot of committed data; non-repeatable/phantom reads can occur between statements |
| `REPEATABLE READ` | Stable transaction snapshot; prevents non-repeatable/phantom reads for consistent reads; other serialization anomalies can still occur |
| `SERIALIZABLE` | Enforces serializability checks; can abort transactions with serialization failure requiring app retry |

### Why Does `READ UNCOMMITTED` Not Allow Dirty Reads in PostgreSQL?

PostgreSQL uses MVCC and currently has no mode allowing transactions to read uncommitted data in the classic dirty-read sense. Thus:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT ...
```

in PostgreSQL still never reads uncommitted UPDATEs from another session.

If B updates 100 to 130 without committing, A's ordinary `SELECT` under PostgreSQL `READ UNCOMMITTED` sees **the eligible committed version**, not uncommitted 130.

### What Limit Does PostgreSQL `REPEATABLE READ` Still Have?

It maintains a consistent snapshot, yet **snapshot isolation is not automatically serializable**.

Suppose doctors A and B are both on call. Rule: at least one doctor must stay on call. Two concurrent transactions:

1. Both read a snapshot seeing **2** doctors on call.
2. Transaction T1 takes A off call.
3. Transaction T2 takes B off call.
4. Each modifies **a different row**, and both can commit under snapshot isolation.
5. Final state has **0** doctors on call, violating the "at least one" rule.

This is **write skew / a serialization anomaly**, distinct from the three simpler read anomalies in this lesson. It proves **preventing dirty/non-repeatable/phantom reads is not enough to prove all multi-row business workflows are safe**.

PostgreSQL `SERIALIZABLE` detects non-serializable schedules and aborts one transaction. Applications must implement a whole-transaction retry strategy for that error.

---

## 15. MySQL/InnoDB: Consistent Reads vs. Locking/Current Reads

In MySQL **InnoDB**, defaults typically use `REPEATABLE READ` and MVCC. Yet in InnoDB you must distinguish:

- **Consistent nonlocking read:** ordinary `SELECT` reading from an appropriate version/snapshot.
- **Locking/current read:** `SELECT ... FOR UPDATE`, `SELECT ... FOR SHARE`, and updates/locks operating on current state.

### 15.1. Consistent Read Under READ COMMITTED

In InnoDB `READ COMMITTED`, ordinary `SELECT`s take a fresh snapshot per statement. Thus A reads 100 → B commits 130 → A reads 130 is a classic non-repeatable read.

### 15.2. Consistent Read Under REPEATABLE READ

In InnoDB `REPEATABLE READ`, once the read view is established for consistent reads, subsequent `SELECT`s in the same transaction retain that view. In the sample table, A keeps seeing 100 even after B commits 130.

Similarly, if B inserts a new row after A's snapshot, A's consistent reads do not see the new row, so phantoms do not appear when repeating simple `SELECT`s.

### 15.3. Yet UPDATE and SELECT FOR UPDATE Do Not Simply Use the Old Snapshot

Never infer: "MySQL REPEATABLE READ means every statement always sees one identical snapshot."

In InnoDB, locking/current reads and writes resolve, lock, and view data differently from consistent nonlocking reads. One transaction can see different results between:

```sql
SELECT * FROM inventory WHERE sku = 'A';
```

and:

```sql
SELECT * FROM inventory WHERE sku = 'A' FOR UPDATE;
```

depending on timing and lock state. For range predicates, InnoDB uses **next-key/gap locking** under applicable conditions and isolation levels to protect range locks.

### 15.4. Do Not Equate Gap Locks with Every Phantom Prevention Mechanism

Gap/next-key locking depends on indexes, predicates, isolation levels, and read types. An ordinary snapshot `SELECT` does not lock every gap where a new row could be inserted. Phantom prevention for **consistent reads** and range locking for **locking reads** are two distinct ideas.

When documenting MySQL lab exercises, note explicitly:

- Storage engine **InnoDB**.
- **Session** isolation level.
- Whether `SELECT` is nonlocking or `FOR UPDATE`.
- When the read view was created.
- Which transaction holds locks and whether a statement is **waiting**.

### 15.5. Setting Isolation in MySQL

You can set session isolation before starting a transaction:

```sql
-- MySQL, run on practice connection.
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;

START TRANSACTION;

-- SELECT here.

COMMIT;
```

Switch to `REPEATABLE READ` to explore consistent snapshots. To observe dirty reads on an engine that permits them, MySQL/InnoDB supports `READ UNCOMMITTED`—never test reading uncommitted changes on real business data.

---

## 16. SQL Server: Locking READ COMMITTED and RCSI

In SQL Server, **READ COMMITTED** can rely on **locking** or **row versioning**, depending on database configuration.

### 16.1. Lock-Based READ COMMITTED

A reader may block waiting on a writer holding an uncommitted exclusive lock. When the writer commits, the read proceeds and reads the committed value. This prevents dirty reads yet does not maintain a single transaction-wide snapshot across all `SELECT`s.

### 16.2. `READ_COMMITTED_SNAPSHOT` (RCSI)

When a database enables `READ_COMMITTED_SNAPSHOT`, READ COMMITTED reads use row versioning with **statement-level snapshots**. Readers no longer block on writers merely to read an earlier committed version.

However, **statement-level snapshots** differ from **transaction-level snapshots**:

- `SELECT` 1 starts before B commits → sees the old value.
- `SELECT` 2 starts after B commits → sees the new value.

Thus, RCSI **does not prevent non-repeatable reads or phantoms between two statements** inside the same transaction.

### 16.3. SNAPSHOT Isolation

SQL Server provides a separate `SNAPSHOT` isolation level when enabled in database settings. It gives versioned reads a consistent transaction-level view and detects write conflicts. Do not conflate it with `READ COMMITTED` merely because both can use row versioning.

### 16.4. Lock-Based REPEATABLE READ and SERIALIZABLE

Under standard SQL Server locking behavior:

- `REPEATABLE READ` holds shared locks on read rows so other transactions cannot modify them while the transaction remains open. However, **new matching rows** can still be inserted without range protection.
- `SERIALIZABLE` uses **key-range locking** and related mechanisms to protect query serializability.

Exact mechanics depend on query plans, indexes, and settings. Never assume PostgreSQL `SELECT FOR UPDATE` and an SQL Server table hint are exact "syntax equivalents."

---

## 17. Oracle and SQLite: Differences Worth Remembering

### Oracle Database

Oracle implements multi-version read consistency. At `READ COMMITTED`, each ordinary query has statement-level read consistency; therefore two `SELECT`s inside one transaction can see different results.

Oracle also supports `SERIALIZABLE` with its own snapshot/conflict rules. Never apply SQL Server's lock matrix directly to Oracle without checking transaction behavior and potential errors.

In Oracle, distinguish:

- **Statement-level read consistency**: stable within a single query.
- **Transaction-level consistency**: stable view across multiple statements under appropriate modes/settings.
- **True serializability**: not proven solely because repeated `SELECT`s return the same rows.

### SQLite

SQLite uses different transaction, journaling/WAL, and read/write locking mechanics from traditional client-server RDBMSs. By default, independent connections do not see each other's uncommitted changes.

A special exception involves **shared-cache mode** combined with `PRAGMA read_uncommitted`, yet that is **not the default** and does not mean SQLite normally allows dirty reads across two connections.

In SQLite, a reader holding a WAL snapshot or encountering locks / `SQLITE_BUSY_SNAPSHOT` when upgrading from read to write should never be explained by copying SQL Server lock schedules verbatim.

**Universal lesson:** the same isolation label does not guarantee identical execution. Always verify **DBMS, storage engine, version, settings, and query type** when diagnosing.

---

## 18. A Single SELECT Is Usually Internally Consistent Even When Repeats Differ

A common misconception is: "READ COMMITTED allows data to change, so one long `SELECT` might see half old data and half new data arbitrarily."

Distinguish **intra-statement consistency** from **inter-statement consistency**.

In PostgreSQL READ COMMITTED, an ordinary `SELECT` uses a snapshot as of when that statement begins. It does not shift snapshots mid-scan merely because B commits while that `SELECT` is running.

Example:

```sql
SELECT order_id, amount
FROM tx_orders_lab_303
WHERE customer_id = 1;
```

is evaluated within that `SELECT`'s snapshot. If you run **another SELECT** after B commits, the new statement sees a newer snapshot.

Locking clauses, current reads, DML, and DBMS-specific exceptions have their own rules; never turn the statement above into a blanket promise for every product, query, or isolation level.

---

## 19. MVCC, Locks, and Snapshots: Mechanisms Behind the Outcomes

The three read phenomena are clearer when separating **what the user observes** from **how the DBMS prevents it**.

### MVCC — Multi-Version Concurrency Control

In MVCC, a row can have multiple logical versions in the system. Each transaction reads the version visible to its permitted snapshot.

Visualize:

```text
Transaction table / row versions

order 101:
  version V1: amount=100, committed at t0
  version V2: amount=130, B committed at t2

SELECT A under READ COMMITTED:
  starts at t1 → snapshot sees V1 → amount=100
  starts at t3 → snapshot sees V2 → amount=130

SELECT A under PostgreSQL REPEATABLE READ:
  snapshot fixed before t2
  reads at t1 and t3 → both see V1 → amount=100
```

MVCC lets readers continue reading older versions without blocking writers. Yet it does not automatically resolve all write conflicts or multi-row invariants.

### Row Locks and Range Locks

A locking mechanism can:

- Hold locks preventing modifications to read rows until the transaction ends.
- Lock index ranges restricting new rows from entering a predicate.
- Force competing transactions to **wait** or fail on contention.

Locking **existing rows** does not lock **all gaps where new rows could be inserted**. That is why lock-based `REPEATABLE READ` implementations can prevent non-repeatable reads while still permitting phantoms.

### A Snapshot Can Be Stable Without Being Serializable

A snapshot transaction can re-read identical data while two concurrent transactions make decisions from stale views, producing **write skew**. DBMS `SERIALIZABLE` modes must detect such dependency cycles appropriately rather than merely keeping reads stable.

---

## 20. A "Phantom" Is Not Always a Newly INSERTed Row

Consider the set of paid orders:

```sql
WHERE customer_id = 1
  AND status = 'PAID'
```

Initially:

```text
101 PAID
102 PAID
103 DRAFT
```

If B updates 103 to PAID:

```sql
UPDATE tx_orders_lab_303
SET status = 'PAID'
WHERE order_id = 103;
```

after B commits, A re-reads the set and now sees 103. From the predicate's perspective, this is a **new row entering the result set**.

If B changes 101 from PAID to CANCELLED, A sees 101 vanish from the set. If A reads row 101 directly by key, it sees the `status` column changed.

### Distinguishing "Which Row" vs. "Which Set"

| A's Query | What to Observe |
| --- | --- |
| `SELECT status FROM orders WHERE order_id=103` | `status` value of **one fixed identified row** |
| `SELECT order_id FROM orders WHERE status='PAID'` | **Set of keys** currently matching predicate |
| `SELECT COUNT(*) FROM orders WHERE status='PAID'` | Cardinality of **that key set** |
| `SELECT SUM(amount) FROM orders WHERE status='PAID'` | Aggregate value; can change for multiple reasons |

When testing anomalies, never rely solely on aggregates without checking **the key list** and **commit timeline**.

---

## 21. Behavior When a Transaction Modifies Its Own Data

Question: "If A runs an UPDATE between A's own two SELECTs and the second read differs, is that a non-repeatable read?"

In inter-transaction anomaly analysis, **no**. The definitions in this lesson concern **another transaction** causing a change observed by A within the same transaction.

Example:

```sql
BEGIN;

SELECT amount FROM tx_orders_lab_303 WHERE order_id = 101;

UPDATE tx_orders_lab_303
SET amount = amount + 5
WHERE order_id = 101;

SELECT amount FROM tx_orders_lab_303 WHERE order_id = 101;

ROLLBACK;
```

If A changes 100 to 105 itself, A seeing 105 is **reading its own writes** (*read your own writes*) per DBMS rules, not a non-repeatable read caused by B committing.

Similarly, if A inserts order 104 itself and queries again seeing 104, that is not a phantom caused by another transaction.

**In practice schedules, always mark clearly who wrote, who committed, and who read.**

---

## 22. Misleading Clues in Exercises

### 22.1. Two SELECTs in Two Separate Transactions

```sql
SELECT amount FROM orders WHERE id=1; -- auto transaction 1
SELECT amount FROM orders WHERE id=1; -- auto transaction 2
```

If the values differ, there is not enough evidence to call it a **non-repeatable read inside one transaction**. Check autocommit and `BEGIN/COMMIT` boundaries.

### 22.2. B Updated Without Committing

If A reads the new price **before commit** and the DBMS permits it, that is a dirty read—do not call it a non-repeatable read simply because the number changed.

### 22.3. A Blocked on a Lock Without Returning Yet

A `SELECT` currently **waiting** does not mean A experienced a dirty, non-repeatable, or phantom read. Anomalies are classified by **actual returned values or row sets**, not by waiting.

### 22.4. A Uses a Different ORDER BY

Running `ORDER BY amount DESC` first and `ORDER BY order_id` second changes **display order** while the row set stays identical. Different row ordering does not prove a phantom.

To compare row sets, use keys with a fixed `ORDER BY` or set comparison.

### 22.5. LIMIT/OFFSET Shifting Rows via Pagination

If A uses `LIMIT 10 OFFSET 10` and B inserts a row earlier in sort order, page 2's rows shift. Shifts across a **page window** do not automatically mean a new row matched the **business predicate**, because the pagination offset shifted too. Inspect full queries, keyset pagination, and appropriate snapshots.

### 22.6. Application Clocks Do Not Determine Commit Order

Two requests having different application timestamps do not prove which transaction the DBMS committed first. When analyzing anomalies, use the **actual execution/commit order observed in the DBMS**, not request arrival timestamps.

---

## 23. READ COMMITTED Does Not Give a Multi-Query Report One Shared Snapshot

Suppose a reporting service runs three queries:

```sql
SELECT COUNT(*) FROM orders WHERE status='PAID';
SELECT SUM(amount) FROM orders WHERE status='PAID';
SELECT COUNT(*) FROM orders WHERE status='DRAFT';
```

Under statement-snapshot `READ COMMITTED`, if B commits changes between these queries, results can reflect **different points in time**.

Example:

1. A counts `PAID = 10`.
2. B transitions one order `DRAFT → PAID` and commits.
3. A sums PAID over **11 orders**.
4. A counts DRAFT after the transition.

The report contradicts itself if the application expects all metrics to reflect **one logical point in time**.

### How to Think About Report Design

- If each query only needs committed data as of when it runs, `READ COMMITTED` may suffice.
- If multiple queries must read **one consistent snapshot**, use a transaction with an appropriate DBMS isolation/snapshot mode.
- If the report drives complex writes, a stable snapshot alone is insufficient; analyze conflicts and serializability.

Another option is combining metrics into **one SELECT statement** when semantics allow, e.g.:

```sql
SELECT
    COUNT(*) FILTER (WHERE status='PAID') AS paid_count,
    SUM(amount) FILTER (WHERE status='PAID') AS paid_total,
    COUNT(*) FILTER (WHERE status='DRAFT') AS draft_count
FROM tx_orders_lab_303;
```

This example uses PostgreSQL's `FILTER` syntax. Metrics are computed in **one statement**, sharing a single statement snapshot under the read conditions described rather than risking shifting snapshots across three statements.

**However**, one large SELECT does not automatically make subsequent write decisions safe; guarantees must match business rules and isolation.

---

## 24. Why `SELECT FOR UPDATE` Alone Does Not Solve All Phantoms

Common advice claims: "Just add `FOR UPDATE` to your query and all concurrency bugs disappear." That is an oversimplification.

In PostgreSQL:

```sql
BEGIN;

SELECT *
FROM tx_orders_lab_303
WHERE customer_id = 1
  AND status = 'PAID'
FOR UPDATE;

-- ...
COMMIT;
```

`FOR UPDATE` locks **the rows actually selected**, preventing other transactions from modifying or deleting those specific rows while locked.

Yet under `READ COMMITTED`, locking **existing rows** does not protect the entire **predicate** from another transaction inserting a **new matching row**. Hence `SELECT ... FOR UPDATE` on a few rows is not a general phantom-prevention tool in PostgreSQL.

Other DBMSs use range/gap locks and different isolation rules. Never lift a locking solution from MySQL or SQL Server into PostgreSQL assuming identical behavior.

### When Are Locks Needed?

Locks are useful when business logic requires:

- Preventing two transactions from concurrently modifying the same row in conflicting ways.
- Reading a row and updating that exact row in a controlled way.
- Protecting an invariant with an appropriate locking protocol.

Yet protecting a condition involving **not-yet-existing rows** requires thinking about **predicate scopes, serialization, data constraints, and transaction strategy**, not just locking already-found rows.

---

## 25. Serializability and the Need for Transaction Retries

A **serializable** schedule produces outcomes equivalent to some **serial** execution order of those transactions, per DBMS guarantees.

Example with two transactions:

- T1 reads that one seat remains and reserves it.
- T2 also reads that one seat remains and reserves it.

If both commit under unprotected logic, the system double-books one seat. `SERIALIZABLE` isolation or proper constraints/conditional writes detect and prevent the invalid schedule.

### In PostgreSQL, Serialization Failures Can Occur

```text
SQLSTATE 40001 — serialization_failure
```

When hitting this error, applications normally must **retry the entire transaction**, not arbitrarily retry only the final SQL statement, because earlier reads and decisions came from an invalidated snapshot.

Mental model:

```text
Begin transaction
  → read relevant data
  → check business conditions
  → write changes
  → COMMIT
       ├── success → done
       └── serialization failure
              → ROLLBACK
              → bounded retry of ENTIRE transaction
```

### Care When Retrying

- Retry only errors matching an explicit policy; do not swallow data errors.
- Cap attempt counts and use backoff as needed.
- Ensure external side effects—such as sending emails or charging payments—do not duplicate.
- For balances/inventory, pair isolation with constraints and idempotency rules.
- Log and monitor serialization-failure rates to spot abnormal contention.

**SERIALIZABLE is not performance-free.** It trades stronger guarantees for potential waits or retries depending on DBMS and workload.

---

## 26. Choosing Isolation by Business Requirement

There is no single "best isolation level for every SQL query." Start from **what must stay stable**.

| Requirement | What to Protect | Approach |
| --- | --- | --- |
| Paginated product catalog display | Committed reads | `READ COMMITTED` usually suffices, per requirements |
| Balance read rejecting rollbackable values | Prevent dirty reads | Never use `READ UNCOMMITTED`/`NOLOCK` on engines that permit dirty reads |
| Multi-SELECT report needing one consistent view | Prevent non-repeatable/phantom reads across reads | Snapshot transaction, e.g. PostgreSQL `REPEATABLE READ` |
| Read set then ensure predicate unchanged before writing | Protect multi-row invariants | `SERIALIZABLE` or properly designed locks/constraints |
| Concurrent counter increments | Prevent lost updates and duplicate retry counts | Atomic updates + event dedup/idempotency; suitable isolation |
| Generate unique code | Prevent duplicates | `UNIQUE`/`PRIMARY KEY` as primary constraint |
| Read-only analytics without modifying tables | Consistent view at reasonable cost | Read-only snapshot transaction or engine analytical snapshot |

### Isolation Does Not Replace Unique Keys

If business rules forbid two users registering the same email, enforce `UNIQUE(email)` per policy. Relying solely on `SERIALIZABLE` without schema constraints adds complexity and risks missing alternate write paths.

### Isolation Does Not Replace Correct Update Predicates

The query:

```sql
UPDATE inventory
SET qty = 0
WHERE sku = 'A';
```

is still business-wrong even under `SERIALIZABLE` if the true requirement is **deducting sold quantity** rather than zeroing stock.

### Isolation Does Not Fix Out-of-Order Events

An older update event arriving late can overwrite newer state without versioning. That is a **data-rule and business-ordering problem**, beyond isolation level choice.

---

## 27. Writing A/B Schedules to Analyze Anomalies

Drawing a timeline is an effective study technique. Example:

```text
A: BEGIN READ COMMITTED
A: SELECT amount WHERE id=101          → 100

B: BEGIN
B: UPDATE id=101 SET amount=130
B: COMMIT

A: SELECT amount WHERE id=101          → 130
A: COMMIT
```

To classify accurately, record:

1. When did A open its transaction?
2. A's read 1: **which SELECT, which key, which predicate, what result?**
3. Which row(s) did B modify? `INSERT`, `UPDATE`, or `DELETE`?
4. Had B `COMMIT`ted or was B's transaction still open when A ran read 2?
5. Did A's read 2 use **the same predicate and the same transaction**?
6. Did **an existing row's value** change, or **membership of the row set**?
7. Does the DBMS/isolation level permit that observation?

### Result Recording Template

| Observation Field | Example Value |
| --- | --- |
| DBMS | PostgreSQL |
| A's isolation level | READ COMMITTED |
| First read | `SELECT amount WHERE order_id=101` |
| Initial value | 100 |
| B's action | UPDATE amount=130 |
| Did B commit? | Yes, before second read |
| Second read | Identical to first |
| Subsequent value | 130 |
| Phenomenon | Non-repeatable read |

A structured log separates **theoretical predictions** from **observed reality**.

---

## 28. Outcome Prediction Examples in PostgreSQL

Starting from initial `tx_orders_lab_303`, analyze these schedules.

### Scenario A: B Modifies Without Committing

```text
A: BEGIN READ COMMITTED
A: SELECT amount WHERE order_id=101    → 100
B: BEGIN
B: UPDATE order 101 amount=150         (uncommitted)
A: SELECT amount WHERE order_id=101    → ?
B: ROLLBACK
```

In PostgreSQL, A's ordinary `SELECT` **does not read** uncommitted 150. It continues seeing the eligible committed version **100**. Thus **no dirty read**.

### Scenario B: B Commits Between Two SELECTs

```text
A: BEGIN READ COMMITTED
A: SELECT amount WHERE order_id=101    → 100
B: BEGIN
B: UPDATE order 101 amount=150
B: COMMIT
A: SELECT amount WHERE order_id=101    → ?
```

A sees **150** on the second read: non-repeatable read.

### Scenario C: Transaction Snapshot

```text
A: BEGIN REPEATABLE READ
A: SELECT amount WHERE order_id=101    → 100
B: BEGIN
B: UPDATE order 101 amount=150
B: COMMIT
A: SELECT amount WHERE order_id=101    → ?
```

In PostgreSQL, A still sees **100** via consistent read on its transaction snapshot.

### Scenario D: Inserted Row Matching Predicate

```text
A: BEGIN READ COMMITTED
A: SELECT COUNT(*) FROM orders
   WHERE customer_id=1 AND status='PAID' → 2
B: INSERT order 104, customer=1, PAID
B: COMMIT
A: SELECT COUNT(*) ... same predicate  → ?
```

A sees **3**: phantom read.

### Scenario E: Same Schedule, Different Isolation Level

Switch A to PostgreSQL `REPEATABLE READ` and take the snapshot with SELECT before B commits. A's second count remains **2**. This is a practical differentiator between PostgreSQL `READ COMMITTED` and `REPEATABLE READ`.

---

## 29. Traps When Building Your Own Practice Labs

### 29.1. Using Temp Tables Across Two Connections

If you run `CREATE TEMP TABLE lab (...)` in session A, PostgreSQL session B **cannot see that table**. Two-session labs must use regular tables in a lab database or a shared data source accessible to both connections.

### 29.2. Forgetting to Commit in B

If B runs UPDATE without COMMIT, A in PostgreSQL READ COMMITTED cannot read the new value. If you expected 130 and saw 100, check whether B actually committed—do not conclude PostgreSQL switched itself to REPEATABLE READ.

### 29.3. Autocommit Breaking A's Boundary

If A never opens a transaction, each SELECT runs in its own transaction. Seeing different values across two commands is not evidence of a non-repeatable read **inside one transaction**.

### 29.4. Setting Isolation Level After Reading

In PostgreSQL, `SET TRANSACTION ISOLATION LEVEL ...` must run **before the transaction's first eligible query or DML statement**. You cannot read first and change isolation afterward to reinterpret the earlier read under another snapshot.

### 29.5. Keeping Transactions Open Too Long

Long transactions hold old snapshots, impede dead-tuple vacuuming, retain locks, or heighten contention depending on DBMS. In production, never keep a transaction open just to keep a UI report screen "frozen."

### 29.6. Cleaning Up Before A Finishes

Running `DELETE` or `TRUNCATE` to reset tables while A's transaction is still open injects a third writer into the schedule and can confuse results or cause lock waits. End both A and B before resetting data.

### 29.7. Querying Different Databases

If A connects to test database 1 and B connects to test database 2, they do not share data to interfere. Verify database and schema on both connections.

### 29.8. Counting Any Row Change Without Checking the Predicate

Inserting a row with `status='DRAFT'` **does not create a phantom** for `WHERE status='PAID'`. The change must affect **the predicate A actually queried**.

---

## 30. Spotting Issues in Application Logs and Reports

In practice, you rarely have neat step-by-step A/B logs. Early clues may include:

- A report screen showing line details from time A alongside totals from time B.
- The same transaction reading configuration twice and seeing two different versions.
- A "how many slots left?" check followed by a repeat check showing added/removed bookings.
- A program acting on data whose source transaction later rolled back.
- A report summing individual accounts queried at slightly different times that fail to reconcile.

Yet going from symptoms to conclusions still requires evidence.

### Information to Gather

1. Transaction/connection ID or correlation ID.
2. Start and end timestamps of transaction A.
3. Exact SQL and filter predicates of the compared reads.
4. Session isolation level and DBMS configuration.
5. IDs of rows modified, created, or deleted by B.
6. B's commit/rollback timestamp.
7. Whether queries used locking reads, hints, views, or side-effecting functions.
8. Results of both reads: **column values**, **key sets**, **counts**.
9. Whether retries, automatic transactions, or connection-pool resets changed state.
10. Whether replication lag, app caches, or multiple data sources were involved.

**Not every shifting number comes from an isolation anomaly.** Reading from a lagging replica, stale cache, or mismatched environment can also cause discrepancies. Rule those out before changing isolation levels.

---

## 31. Handling Requirements for Multi-Read Stability

Depending on goals, pick one or more approaches:

### One Aggregate SQL Statement

When all metrics can be fetched in **one statement**, using a single statement snapshot (per DBMS) avoids reading different metrics at different timestamps.

### One Snapshot Transaction

For multi-query reports needing consistency, use an appropriate isolation level and snapshot mode—such as PostgreSQL `REPEATABLE READ READ ONLY` when suitable:

```sql
BEGIN;

SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SET TRANSACTION READ ONLY;

SELECT COUNT(*) FROM tx_orders_lab_303 WHERE status='PAID';

SELECT SUM(amount) FROM tx_orders_lab_303 WHERE status='PAID';

COMMIT;
```

Both SELECTs read from one consistent transaction snapshot. `READ ONLY` clearly expresses no-write intent for this transaction.

### Data Constraints and Atomic Writes

When two transactions contend over writing a single entity, `UNIQUE`, `CHECK`, conditional updates, and atomic write patterns can matter more than raising isolation alone.

### SERIALIZABLE for Complex Invariants

When multiple transactions decide based on **a changing set of rows**, serializability may be needed—paired with retry logic and concurrency testing.

### Optimistic Concurrency Control

When editing the same row, you can add a version column:

```sql
-- Illustrative version-checked update pattern:
UPDATE documents
SET content = 'new content',
    version = version + 1
WHERE document_id = 10
  AND version = 7;
```

If 0 rows are updated, the version already changed and the application handles the conflict. This is **optimistic concurrency control**, preventing silent overwrites, though it is not identical to preventing phantoms in every SELECT.

---

## 32. Quick Memory Aid: Three Visual Analogies

### Dirty Read — Reading a Paper Still Being Erased

```text
B writes "900" in pencil, hasn't handed it in.
A peeks and sees "900".
B erases it and keeps "1000".
→ A relied on unconfirmed data.
```

### Non-Repeatable Read — Re-Reading the Same Line, Seeing a New Version

```text
A reads line #101: amount=100.
B edits line #101 to 130 and submits.
A re-reads line #101: amount=130.
→ Same row, value did not repeat.
```

### Phantom Read — Re-Reading the Same List, an Extra Line Appears

```text
A asks: "Which orders are PAID?"
Attempt 1: 101, 102.

B adds order 104 PAID and submits.

A asks the exact same question.
Attempt 2: 101, 102, 104.
→ A new row appeared in the matching set.
```

Quick memory triggers:

- **Dirty** asks: "Did B COMMIT yet?"
- **Non-repeatable** asks: "Did the **same row** change value?"
- **Phantom** asks: "For the **same predicate**, did the **set of rows** change?"

---

## 33. Self-Practice Exercises

Exercises use transactions and PostgreSQL table `tx_orders_lab_303` unless SQL Server or MySQL is explicitly noted. Reason through the **A/B schedule**, not just the final state.

### Exercise 1. Identifying Uncommitted Data

B starts a transaction and changes account 1's `balance` from 1000 to 600 without committing. A reads 600. B runs ROLLBACK.

Name the phenomenon, the decisive diagnostic clue, and why a financial app must not act on what A read.

### Exercise 2. B Committed Before the Second Read

A reads order 101's `amount` as 100 in a transaction. B updates it to 130 and COMMITs. A re-reads the same order and gets 130.

What phenomenon is this? Why is it not called a dirty read?

### Exercise 3. Adding a New Order to the Set

Under READ COMMITTED, A gets customer 1's PAID order list as `101,102`. B inserts `104` PAID for customer 1 and COMMITs. A re-runs the same filter and gets `101,102,104`.

Classify the phenomenon and cite the evidence.

### Exercise 4. Total Changes Without Changing Row Count

A reads the sum of two PAID orders as 300. B updates only order 101's `amount` from 100 to 140 and COMMITs. A re-reads sum 340 while the `order_id` list remains `101,102`.

Is there enough evidence to call this a phantom? Explain.

### Exercise 5. Uncommitted Change in PostgreSQL

A uses PostgreSQL `READ UNCOMMITTED`; B UPDATEs order 101's `amount` to 130 without committing. A runs an ordinary `SELECT`.

Does A see uncommitted 130? Why or why not?

### Exercise 6. Snapshot in PostgreSQL REPEATABLE READ

A starts `REPEATABLE READ` and reads order 101 `amount=100`. B updates `amount=130` and COMMITs. A re-reads with an ordinary SELECT.

Does A get 100 or 130? What will a subsequent new transaction from A see?

### Exercise 7. Phantom in PostgreSQL REPEATABLE READ

A holds a snapshot where customer 1 has 2 PAID orders. B INSERTs one PAID order and COMMITs. A re-queries the same predicate in the transaction.

Does A see 2 or 3? Compare with the classic isolation table.

### Exercise 8. UPDATE Moving a Row Into a Predicate

Order 103 has status DRAFT. A searches for all PAID orders and initially does not see 103. B updates 103 to PAID and COMMITs. A re-reads and sees 103.

What set-level phenomenon is this, even though B ran no INSERT?

### Exercise 9. Transaction Modifying Its Own Data

Within one transaction, A updates order 101 from 100 to 105 and re-reads 105. Is this a non-repeatable read caused by another transaction?

### Exercise 10. READ COMMITTED and Autocommit

Two independent autocommitted SELECTs in two separate transactions read 100 and then 130 after B commits.

Do you have grounds to call this a non-repeatable read **inside one transaction**?

### Exercise 11. Draw an A/B Schedule for a Dirty Read

Arrange `B BEGIN`, `B UPDATE`, `A SELECT`, `B ROLLBACK` to create a dirty read. What isolation condition is needed on A in a supporting DBMS?

### Exercise 12. SQL Server READ COMMITTED with RCSI

A runs two SELECTs inside one READ COMMITTED transaction. B commits an UPDATE between them. The database has `READ_COMMITTED_SNAPSHOT` enabled.

Is A guaranteed to keep the first snapshot for the whole transaction? Why or why not?

### Exercise 13. InnoDB REPEATABLE READ and Locking Reads

A peer says: "MySQL InnoDB REPEATABLE READ uses snapshots, so ordinary SELECT, SELECT FOR UPDATE, and UPDATE always see the exact same version."

Is that claim accurate? List the key difference.

### Exercise 14. Does SELECT FOR UPDATE Prevent Phantoms?

In PostgreSQL READ COMMITTED, A locks existing PAID orders with `SELECT ... FOR UPDATE`. B wants to insert a new PAID order.

Can you guarantee that locking existing rows blocks all new rows matching the predicate?

### Exercise 15. Isolation Levels per Standard Table

Fill in "possible" or "not allowed" for dirty/non-repeatable/phantom across READ UNCOMMITTED, READ COMMITTED, REPEATABLE READ, and SERIALIZABLE. Then give at least one real PostgreSQL difference.

### Exercise 16. Report with Two SELECTs

A report needs `COUNT(*)` and `SUM(amount)` of PAID orders guaranteed to reflect **the exact same data state**.

Give at least two PostgreSQL designs; explain why multiple SELECTs under READ COMMITTED can drift in time.

### Exercise 17. Serialization Failure

A PostgreSQL `SERIALIZABLE` transaction raises `SQLSTATE 40001` when two concurrent transactions update a multi-row rule.

How should the application respond? Should it retry only the final UPDATE without re-running decision SELECTs?

### Exercise 18. Diagnosing from Logs

Logs show "first read price = 100, second read price = 130." List the minimum missing pieces of information before concluding a non-repeatable read: transactions, isolation, commit status, rows read, and other possible causes.

---

## 34. Solution Hints

### Exercise 1

**Dirty read.** A read 600 while B had **not COMMITted**, and B later executed ROLLBACK so 600 never became confirmed data. A financial app could act on discarded data.

### Exercise 2

**Non-repeatable read.** A re-read the exact same row 101 inside the same transaction and saw a different value after B COMMITted. Because B committed before the second read, it is not a dirty read.

### Exercise 3

**Phantom read.** The predicate's row set changed from `{101,102}` to `{101,102,104}`; row 104 appeared after a committed INSERT.

### Exercise 4

Insufficient grounds for phantom. The result keys stayed `101,102`; the total changed because row 101's `amount` column was updated and committed. This matches a **non-repeatable read** of a column on an existing row.

### Exercise 5

In PostgreSQL, `READ UNCOMMITTED` behaves like `READ COMMITTED`; A **does not** see uncommitted 130 in an ordinary SELECT. It continues seeing 100.

### Exercise 6

In PostgreSQL `REPEATABLE READ`, A sees **100** from its transaction snapshot. Once A finishes and starts a new transaction, it sees B's committed **130**.

### Exercise 7

A still sees **2** from PostgreSQL REPEATABLE READ's snapshot. The classic model permits phantoms under REPEATABLE READ, whereas PostgreSQL provides stronger behavior for ordinary consistent reads.

### Exercise 8

At the `WHERE status='PAID'` predicate level, order 103 became a **new member of the result set**. This can be described as a phantom from changed predicate membership, even though the row existed before and B used UPDATE.

### Exercise 9

Not a non-repeatable read from **another transaction**. A modified its own data and read back its own change.

### Exercise 10

No. Two SELECTs in two independent transactions do not satisfy "re-reading inside the same transaction." Check autocommit, BEGIN/COMMIT, and connections.

### Exercise 11

Schedule:

```text
B: BEGIN
B: UPDATE balance = 600       -- uncommitted
A: SELECT balance            -- reads 600
B: ROLLBACK
```

A needs a DBMS and isolation level permitting uncommitted reads, such as SQL Server `READ UNCOMMITTED`. PostgreSQL does not reproduce dirty reads merely by setting this level name.

### Exercise 12

No. SQL Server RCSI provides **statement-level** snapshots for READ COMMITTED, not a fixed transaction-wide snapshot like standalone `SNAPSHOT` isolation. The second SELECT can see B's new commit.

### Exercise 13

Inaccurate. In InnoDB, **consistent nonlocking reads** use a snapshot per isolation rules, whereas **locking/current reads** like `FOR UPDATE` and writes use different visibility and locking rules. Never assume every read sees the exact same version.

### Exercise 14

Cannot guarantee. Locking existing rows does not lock all gaps/predicates where new rows can be inserted, especially under PostgreSQL READ COMMITTED. Use transaction/predicate-level solutions as appropriate.

### Exercise 15

| Classic Isolation | Dirty | Non-Repeatable | Phantom |
| --- | --- | --- | --- |
| READ UNCOMMITTED | Possible | Possible | Possible |
| READ COMMITTED | Not allowed | Possible | Possible |
| REPEATABLE READ | Not allowed | Not allowed | Possible |
| SERIALIZABLE | Not allowed | Not allowed | Not allowed |

PostgreSQL does not permit dirty reads even when `READ UNCOMMITTED` is declared, and PostgreSQL `REPEATABLE READ` also prevents phantoms for ordinary SELECTs.

### Exercise 16

Two approaches:

1. Combine metrics into **one SELECT** with multiple aggregates so they share one statement snapshot.
2. Open a **`REPEATABLE READ READ ONLY`** transaction in PostgreSQL and run both SELECTs inside it.

`READ COMMITTED` uses a separate snapshot per statement and can observe different commits between two SELECTs.

### Exercise 17

On `SQLSTATE 40001`, **ROLLBACK** the failed transaction and **retry the whole transaction**, including reads, checks, and write decisions. Retrying only the final UPDATE could reuse decisions from an invalidated snapshot. Cap retries and protect external side effects from duplication.

### Exercise 18

Check:

- Did both SELECTs run in **the same transaction** on the same connection?
- What was the actual isolation level?
- Same `WHERE`, same `order_id`, same data source?
- Did transaction B `UPDATE` that row and **COMMIT** before the second read?
- Did either read hit a cache, replica, or different environment?
- Did A modify the data itself in between?

Two numbers 100 and 130 alone are not enough to label it a non-repeatable read.

---

## 35. Cleaning Up the Lab Environment

Run only after all A/B transactions are closed and no session still uses the test tables.

### PostgreSQL

If the table was created solely for this lesson and is no longer needed:

```sql
DROP TABLE tx_orders_lab_303;
```

### SQL Server

If `dbo.tx_dirty_lab_303` is the test object you created:

```sql
DROP TABLE dbo.tx_dirty_lab_303;
```

**Never run DROP on a table with a matching name belonging to another system or not created for this lab.** In shared environments, use a dedicated lab schema/database.

---

## 36. Summary: Identifying by Commit Status and Type of Change

When given a multi-transaction SQL schedule, do not jump straight to "which anomaly does this isolation level allow?" before establishing **what A actually observed**.

Analyze in order:

1. **Were both reads inside the same transaction A?** If not, it is not an intra-transaction non-repeatable/phantom read example.
2. **Had B committed when A read the changed value?** If not, and A saw the change, that is a dirty read.
3. **Did the key of the row A read stay the same?** If the same row changed value after B committed, that is a classic non-repeatable read.
4. **Did the set of keys matching the same predicate change?** If rows appeared or disappeared after commit, that is a classic phantom read.
5. **Does the DBMS follow the classic table literally?** PostgreSQL READ UNCOMMITTED behaves like READ COMMITTED, and REPEATABLE READ retains a snapshot preventing phantoms on ordinary SELECTs; SQL Server and MySQL/InnoDB use different locking/versioning mechanisms.
6. **What must the business logic protect?** One accurate read, multiple SELECTs sharing one snapshot, or a multi-row invariant needing serializability/constraints and retries?

**Remember the three core signatures: dirty read = *uncommitted* data; non-repeatable read = *same row* changed value after commit; phantom read = *matching row set* changed after commit.** Understanding these three observations—alongside your DBMS's snapshot and locking mechanics—lets you read transaction schedules, diagnose inconsistent reports, and pick the right isolation level rather than memorizing a theoretical table blindly.
