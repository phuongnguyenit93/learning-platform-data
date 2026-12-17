# Dirty Reads, Non-Repeatable Reads, and Phantom Reads

Two staff members open a product's inventory screen at the same time. Staff member A sees 5 units remaining. Meanwhile, staff member B is updating the inventory without having committed yet. If A reads the number B is modifying and B then rolls back, A has relied on a value that **never became confirmed data**. This is the risk of a **dirty read**.

Another scenario: A reads an account balance of 500,000 VND, performs a calculation, and then reads the same account again within the same transaction. Between the two reads, B updated and committed the balance to 400,000 VND. A sees two different values for the same row: that is a **non-repeatable read**.

And if A counts pending orders and gets 2 orders, then B inserts a new order matching the filter condition and commits, and A re-runs the same query and gets 3 orders: the new row appearing in the query's result set is called a **phantom row**, and this phenomenon of the matching row set changing is a **phantom read**.

All three phenomena involve multiple transactions accessing the same data, yet they differ in nature. Understanding them clearly helps in choosing isolation levels, designing transactions, using locks, and handling conflicts properly.

This lesson belongs to the **Concurrent Access** chapter of **DATABASE_FUNDAMENTALS**. Learners will distinguish committed from uncommitted data, understand how snapshots/MVCC affect read results, reproduce all three phenomena using two SQL sessions, compare READ COMMITTED, REPEATABLE READ, and SERIALIZABLE in PostgreSQL, and recognize the limits of row locks. The examples use **PostgreSQL**; default behaviors and isolation details differ across DBMSs.

## 1. Concurrent Access and Data State

A DBMS typically serves many users or processes simultaneously. Transactions can interleave: one transaction reads data, another updates or deletes data, a third inserts new rows, and multiple transactions may want to update the same row or range of data at the same time.

If every operation were forced to run completely sequentially, the system might be safe, but concurrent serving capacity would drop. Modern DBMSs typically combine **locking**, **data versioning (MVCC)**, **snapshots**, and conflict-detection mechanisms to balance correctness with performance.

### 1.1. Transactions and Commit State

A transaction can generally be in the following states:

- **Active:** statements are currently executing.
- **Committed:** changes are confirmed.
- **Rolled back/aborted:** uncommitted changes are discarded according to the transaction boundary.
- **Waiting:** waiting for a lock, resource, or the outcome of another transaction.

Another transaction is not always permitted to see in-progress changes. This depends on the DBMS, isolation level, and access mechanism.

### 1.2. Two Working Sessions

To reproduce concurrent access, open **two independent connections** to the same database:

- **Session A:** the first transaction.
- **Session B:** the second transaction.

Each window has its own connection. When A runs `BEGIN`, A's transaction remains open while B can execute other statements. We will clearly note which statements to run in A and which in B.

```mermaid
sequenceDiagram
    participant A as Session A
    participant DB as PostgreSQL
    participant B as Session B
    A->>DB: BEGIN
    A->>DB: UPDATE data (not COMMITted yet)
    B->>DB: SELECT data
    DB-->>B: Result per snapshot/isolation
    B->>DB: COMMIT
    A->>DB: COMMIT or ROLLBACK
```

What B sees depends on **which data has been committed and which snapshot transaction B is allowed to use**.

## 2. Three Phenomena to Distinguish

| Phenomenon | Definition | What Changes Between Two Reads | Identifying Question |
| --- | --- | --- | --- |
| **Dirty read** | Reading another transaction's change before that change commits | An unconfirmed value | "Did I read data whose writer later rolled back?" |
| **Non-repeatable read** | Re-reading the same row in a transaction and seeing a different value because another transaction committed an update or delete | Content/state of an already-read row | "Does this same row still have the same value as the first time?" |
| **Phantom read** | Re-running a query with the same condition and seeing the matching row set change because another transaction committed an insert, delete, or update moving rows into/out of the condition | Membership or row count in the result set | "Did new rows appear or disappear within the filter range?" |

### 2.1. Dirty Read — Reading Unconfirmed Data

One transaction writes data without committing yet. Another transaction reads that new value. Then the writing transaction rolls back. The reading transaction used data that **was never confirmed**.

```text
Initial committed value: 500,000

Transaction A:
    updates to 400,000
    not COMMITted yet

Transaction B:
    reads 400,000 (if DBMS/isolation permits)

Transaction A:
    ROLLBACK

Final committed value: 500,000
```

If B made a decision based on 400,000, it read a temporary state that was later discarded. This is the risk of a dirty read.

### 2.2. Non-Repeatable Read — Inconsistent Re-Read

Transaction A reads a committed row. Transaction B updates the same row and commits. When A reads that same row again, A sees the new value.

```text
Initially account 1 has balance = 500,000

A reads account 1 -> 500,000
B updates balance = 400,000 and COMMITs
A re-reads account 1 -> 400,000
```

No uncommitted data was read. B committed legitimately. The issue is that within the same transaction A, a repeated read **does not repeat the same result**.

If B deletes the row instead of updating it, A's subsequent read may no longer find that row. That is also a form of non-repeatable change to a read row.

### 2.3. Phantom Read — Reading Phantom Rows

Transaction A runs a query with a condition—for example, all orders with pending status—and receives 2 rows. Transaction B inserts a new row with pending status and commits. A re-runs the same query and receives 3 rows.

```text
A queries WHERE status = 'pending' -> 2 rows
B INSERTs a row with status = 'pending'; COMMITs
A re-runs the same condition -> 3 rows
```

The new row is a "phantom" because it appears in the result set of a repeated query. The phenomenon can also occur when an existing row is updated from a non-matching state to a matching state, or deleted/moved out of the condition.

### 2.4. How Do Non-Repeatable Read and Phantom Read Differ?

- **Non-repeatable read:** focuses on **a specific row already read**; re-reading that row shows a different value or that the row is gone.
- **Phantom read:** focuses on **the set of rows satisfying a condition**; re-running the query shows matching rows added/removed.

| Read | Non-Repeatable Read | Phantom Read |
| --- | --- | --- |
| First query | account_id=1 returns balance 500,000 | status=pending returns two orders 101, 102 |
| Transaction B commits | Modifies account 1 balance to 400,000 | Inserts order 103 with status pending |
| Repeated query | account_id=1 returns 400,000 | status=pending returns 101, 102, 103 |
| What changed | Value of the same row | Membership of the row set matching the condition |

This distinction is an intuitive teaching explanation; some sources classifying phenomena via formal definitions may describe result sets and predicates in greater detail.

## 3. Creating PostgreSQL Practice Data

We create two independent tables for illustration:

- `demo_accounts`: for dirty read and non-repeatable read.
- `demo_orders`: for phantom read.

The SQL assumes an empty practice schema without tables of the same names.

### 3.1. Creating the Accounts Table

```sql
CREATE TABLE demo_accounts (
    account_id   BIGINT PRIMARY KEY,
    owner_name   TEXT NOT NULL,
    balance_vnd  NUMERIC(18, 2) NOT NULL
                 CHECK (balance_vnd >= 0)
);

INSERT INTO demo_accounts (
    account_id, owner_name, balance_vnd
) VALUES
    (1, 'An',   500000.00),
    (2, 'Binh', 200000.00);
```

Verify:

```sql
SELECT account_id, owner_name, balance_vnd
FROM demo_accounts
ORDER BY account_id;
```

| account_id | owner_name | balance_vnd |
| ---: | --- | ---: |
| 1 | An | 500000.00 |
| 2 | Binh | 200000.00 |

### 3.2. Creating the Orders Table

```sql
CREATE TABLE demo_orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('pending', 'paid', 'cancelled')),
    amount_vnd  NUMERIC(14, 2) NOT NULL
                CHECK (amount_vnd >= 0),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO demo_orders (
    order_id, customer_id, status, amount_vnd
) VALUES
    (101, 1, 'pending',   150000),
    (102, 2, 'pending',   200000),
    (103, 1, 'paid',      300000),
    (104, 3, 'cancelled',  50000);
```

Initial data contains two pending orders with amounts of 100,000 VND or more: orders 101 and 102.

```sql
SELECT order_id, customer_id, status, amount_vnd
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000
ORDER BY order_id;
```

Result:

| order_id | customer_id | status | amount_vnd |
| ---: | ---: | --- | ---: |
| 101 | 1 | pending | 150000 |
| 102 | 2 | pending | 200000 |

## 4. Dirty Read: Reading Uncommitted Changes

A dirty read only happens when the DBMS/isolation level permits one transaction to read another transaction's uncommitted changes. Not every DBMS permits this; PostgreSQL **does not allow dirty reads** even when READ UNCOMMITTED is requested.

### 4.1. Conceptual Scenario on a System Allowing Dirty Reads

Suppose account 1 has a balance of 500,000.

```text
Session A:
    BEGIN
    UPDATE demo_accounts SET balance_vnd = 400000
    WHERE account_id = 1
    -- Not committed yet

Session B:
    SELECT balance_vnd
    FROM demo_accounts
    WHERE account_id = 1
    -- On a DBMS/isolation permitting dirty reads,
    -- B might see 400000

Session A:
    ROLLBACK

Final value: 500000
```

B read 400,000 even though that value was rolled back. If B uses this number to approve a payment, it can make a wrong decision.

### 4.2. Testing on PostgreSQL: Dirty Read Is Prevented

Open two PostgreSQL sessions.

**Session A:**

```sql
BEGIN;

UPDATE demo_accounts
SET balance_vnd = 400000
WHERE account_id = 1;

-- Pause here, do not COMMIT or ROLLBACK yet.
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;

SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;

COMMIT;
```

On PostgreSQL, Session B reads **500000.00**, the previously committed value. B does not see A's uncommitted 400000. PostgreSQL treats READ UNCOMMITTED as READ COMMITTED, so dirty reads do not occur.

**Return to Session A:**

```sql
ROLLBACK;
```

The final value remains 500000.00.

### 4.3. Why Doesn't PostgreSQL Allow Dirty Reads?

PostgreSQL uses **MVCC (Multi-Version Concurrency Control)**. Instead of forcing every read to wait for every write, the DBMS maintains row versions and uses snapshots to decide which versions are visible.

When A updates without committing:

- The new version is not yet confirmed.
- B under READ COMMITTED does not read that uncommitted version.
- B reads the committed version matching the statement's snapshot.
- If A rolls back, the uncommitted version never becomes the final state.

This is one reason PostgreSQL can allow concurrent reads and writes while still preventing dirty reads.

### 4.4. What Can Dirty Reads Lead To?

- A report reads a temporary balance and uses it as the basis for processing.
- A transaction reads an order status that is about to be rolled back and emits an event.
- A workflow sees inventory temporarily decrease and rejects a valid order.
- Two transactions make decisions depending on unconfirmed data.

Dirty reads are especially dangerous when the read value is used to cause **a change that cannot be automatically undone** elsewhere, such as sending notifications, calling APIs, or issuing documents.

## 5. Non-Repeatable Read: Same Row, Changed Value

In PostgreSQL READ COMMITTED, each statement typically takes a snapshot when the statement begins. Consequently, two SELECTs in the same transaction can observe two different committed states.

### 5.1. Reproducing with Two Sessions

Ensure account 1's balance is 500,000 (e.g., the previous dirty-read example rolled back).

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT account_id, balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- First result: 500000.00
-- Keep the transaction open.
```

**Session B:**

```sql
BEGIN;

UPDATE demo_accounts
SET balance_vnd = 400000
WHERE account_id = 1;

COMMIT;
```

**Return to Session A:**

```sql
SELECT account_id, balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- Second result: 400000.00

COMMIT;
```

A read the same row account_id = 1 twice and received two different balances. This is a non-repeatable read.

### 5.2. What Changed?

- A did not read uncommitted data.
- B committed its update before A's second read.
- Each SELECT under READ COMMITTED gets its own snapshot.
- Therefore, the second result reflects the newly committed version.

**A non-repeatable read is not a PostgreSQL bug.** It is permitted behavior at the READ COMMITTED isolation level. The application must choose an isolation level suited to its requirements.

### 5.3. The Same Query Can Return Different Values Within One Transaction

Business example: a staff member reads a balance to display it, then reads it again to compute a limit. If the value changes between the two statements, the two steps may rely on two different states.

Not every case needs to prevent non-repeatable reads. For a dashboard needing the latest state, READ COMMITTED is often appropriate. But a multi-step calculation requiring the same snapshot may need higher isolation or explicit locking.

## 6. Phantom Read: Same Condition, Changed Row Set

Phantom read involves **the set of rows matching a predicate** (query condition), not just the value of a single specific row.

### 6.1. Reproducing Phantom Read Under READ COMMITTED

Open two sessions. First ensure `demo_orders` contains the initial data from section 3.

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT order_id, customer_id, amount_vnd
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000
ORDER BY order_id;

-- First result: orders 101 and 102 (2 rows).
-- Keep the transaction open.
```

**Session B:**

```sql
BEGIN;

INSERT INTO demo_orders (
    order_id, customer_id, status, amount_vnd
) VALUES (
    105, 2, 'pending', 180000
);

COMMIT;
```

**Return to Session A:**

```sql
SELECT order_id, customer_id, amount_vnd
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000
ORDER BY order_id;

-- Second result: orders 101, 102, and 105 (3 rows).

COMMIT;
```

Order 105 is a **phantom row**: it was added after the first read, committed, and satisfies the same filter condition.

### 6.2. Phantoms Are Not Only Caused by INSERT

A row can enter or leave the result set due to:

- INSERT: adding a new row that satisfies the predicate.
- DELETE: removing a row that satisfied the predicate.
- UPDATE: changing a predicate column so the row moves from non-matching to matching or vice versa.

For example, A queries pending status. B updates an order from draft to pending and commits. When A re-queries, that order appears even though no INSERT occurred.

### 6.3. Why Do Phantoms Matter?

Suppose the system checks how many rooms are available using:

```sql
SELECT COUNT(*)
FROM reservations
WHERE room_id = 10
  AND booking_date = DATE '2026-12-20';
```

A sees no reservation yet. Before A creates a reservation, B also inserts a matching reservation. If the application relies solely on the read result without proper constraints/locks/isolation, both may think the room is available.

This is a **predicate over a set of rows** problem that cannot always be solved merely by locking existing rows found, because initially there may be no rows to lock.

## 7. Comparing the Three Phenomena from One Perspective

| Criterion | Dirty Read | Non-Repeatable Read | Phantom Read |
| --- | --- | --- | --- |
| Has the other transaction committed? | **No** | **Yes** | **Yes** |
| What changes | Unconfirmed value | Value/state of a row already read | Set of rows matching a condition |
| Can it be caused by UPDATE? | Yes, reading uncommitted version | Yes, re-reading row after commit | Yes, row updated into/out of predicate |
| Can it be caused by INSERT? | Yes, if reading uncommitted new row | Not a typical case | Yes, new row matches predicate |
| Can it be caused by DELETE? | Yes, if reading uncommitted delete where DBMS allows | Yes, previously read row deleted and committed | Yes, row removed from predicate set |
| Example | Reading 400,000 before writer rolls back | Same account reads 500,000 then 400,000 | Counting 2 pending orders then 3 pending orders |
| Key question | "Did it read uncommitted data?" | "Is the same row still identical to before?" | "Did the condition's result set change?" |

**Remember:** dirty reads involve uncommitted state; the other two involve committed changes that snapshots/isolation allow the reading transaction to observe differently.

## 8. Isolation Levels and Possible Phenomena

SQL defines minimum isolation levels in terms of read phenomena. However, a DBMS can implement stronger guarantees than the minimum. Therefore, separate **the conceptual SQL matrix** from **PostgreSQL's concrete behavior**.

### 8.1. Conceptual SQL Matrix

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read |
| --- | --- | --- | --- |
| READ UNCOMMITTED | Possible | Possible | Possible |
| READ COMMITTED | No | Possible | Possible |
| REPEATABLE READ | No | No | Allowed by SQL standard |
| SERIALIZABLE | No | No | No |

This presents the minimum protection levels according to the standard. Do not treat this table as an exact prediction for every DBMS, because a system may prevent more phenomena than the minimum.

### 8.2. PostgreSQL Behavior

| PostgreSQL Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read | Notes |
| --- | --- | --- | --- | --- |
| READ UNCOMMITTED | Does not occur | Possible | Possible | Handled identically to READ COMMITTED |
| READ COMMITTED | Does not occur | Possible | Possible | Default; per-statement snapshot |
| REPEATABLE READ | Does not occur | Does not occur | Does not occur per standard phenomenon definition | Stable snapshot within transaction; serialization anomalies still possible |
| SERIALIZABLE | Does not occur | Does not occur | Does not occur | Guarantees equivalence to some serial order; may abort transactions to protect it |

PostgreSQL REPEATABLE READ is stronger than the minimum SQL standard requirement regarding phantom reads. However, **never conclude that REPEATABLE READ eliminates all anomalies**. Snapshot isolation can still permit write skew or certain serialization anomalies when transactions read the same condition yet write different rows.

### 8.3. Checking Current Isolation Level in PostgreSQL

```sql
SHOW transaction_isolation;
```

Typical output:

```text
read committed
```

To set the isolation level for a transaction:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

-- Statements in the transaction

COMMIT;
```

Or:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Statements in the transaction

COMMIT;
```

In PostgreSQL, setting the isolation level must occur before the transaction's data statements. Syntax and when isolation changes are allowed can differ across DBMSs.

## 9. READ COMMITTED: A Separate Snapshot per Statement

READ COMMITTED is PostgreSQL's default level. A read statement sees changes committed before that statement starts, per that statement's snapshot.

This means:

- No dirty data is read.
- Two SELECT statements in the same transaction can see two different snapshots.
- A row can change between two reads (non-repeatable read).
- A predicate query can see rows added/removed (phantom read).

### 9.1. Timeline Model

```text
A: BEGIN READ COMMITTED
A: SELECT balance -> 500000

B: UPDATE balance = 400000
B: COMMIT

A: SELECT balance -> 400000
A: COMMIT
```

Each statement in A can see the latest committed state as of when the statement starts.

### 9.2. When Is READ COMMITTED Appropriate?

- Listing/display pages needing frequently updated data.
- Independent queries not requiring the same snapshot across multiple statements.
- A write operation that can be protected by atomic conditions, locks, or constraints.
- The application understands and accepts that re-reading may show new values.

### 9.3. When to Be Careful?

If business logic does:

1. Read total inventory across a group of products.
2. Calculate allocatable quantity.
3. Re-read or write related rows.
4. Make decisions based on the initial total.

Under READ COMMITTED, read statements can see different states. When an invariant spans multiple rows or a predicate set, design stronger protection rather than relying on a single read.

## 10. REPEATABLE READ: Keeping a Stable Snapshot Within a Transaction

In PostgreSQL, REPEATABLE READ uses a stable snapshot established when the transaction executes its first statement requiring a snapshot. Subsequent reads in the transaction continue seeing the state matching that snapshot, even if other transactions have committed new changes.

### 10.1. Testing Non-Repeatable Read Under REPEATABLE READ

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- Suppose result: 500000.00
```

**Session B:**

```sql
BEGIN;

UPDATE demo_accounts
SET balance_vnd = 400000
WHERE account_id = 1;

COMMIT;
```

**Session A reads again:**

```sql
SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- Still sees 500000.00 in A's snapshot.

COMMIT;
```

A still sees the row version from the transaction's snapshot. B committed 400,000, yet that change does not move A's current snapshot to the new state.

### 10.2. Testing Phantom Read Under REPEATABLE READ

Restore `demo_orders` to its initial state or use a fresh ID per run. Suppose A starts a transaction:

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000;

-- First result: 2
```

**Session B:**

```sql
BEGIN;

INSERT INTO demo_orders (
    order_id, customer_id, status, amount_vnd
) VALUES (
    106, 4, 'pending', 180000
);

COMMIT;
```

**Session A runs again:**

```sql
SELECT COUNT(*)
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000;

-- Still sees 2 in A's snapshot.

COMMIT;
```

In PostgreSQL, REPEATABLE READ prevents phantom reads as defined for this phenomenon by using a stable snapshot.

### 10.3. REPEATABLE READ Is Not Equivalent to SERIALIZABLE

A stable snapshot does not automatically protect every multi-row invariant. **Write skew** can happen: two transactions read the same dataset and then update two different rows, causing the combined outcome to violate a business rule.

On-call schedule example: at least one doctor must always be on call. Two doctors are both on call. A reads two doctors on call; B also reads two doctors on call. A turns off doctor 1's shift; B turns off doctor 2's shift. Because the two transactions write different rows, under snapshot isolation both can commit, leaving nobody on call.

This is not a dirty read, non-repeatable read, or phantom read; it is a distinct serialization anomaly. If the invariant requires serial-execution equivalence, consider SERIALIZABLE, appropriate constraints, or locking on a representative row.

## 11. SERIALIZABLE: Results Equivalent to a Serial Order

SERIALIZABLE is the strongest isolation level among standard SQL levels. Its goal is that the outcome of concurrent transactions must be equivalent to **some valid serial execution order**.

In PostgreSQL, SERIALIZABLE is implemented via **Serializable Snapshot Isolation (SSI)**. The DBMS tracks dangerous read/write dependencies and may abort a transaction to avoid outcomes that cannot correspond to any serial order.

### 11.1. Not Every Transaction Runs Sequentially

SERIALIZABLE does not mean the DBMS forces only one transaction to run at a time. PostgreSQL still allows concurrent execution; when it detects a potentially dangerous conflict structure, it may return a serialization error so the application retries.

### 11.2. Applications Must Handle Serialization Failures

In PostgreSQL, serialization errors typically carry SQLSTATE 40001. The application needs to:

1. Catch the serialization error.
2. Roll back the aborted transaction.
3. Wait a short duration per a retry/backoff policy.
4. Re-run **the entire transaction** including reads and decisions from the start.
5. Cap retry attempts and log when the limit is exhausted.

Do not re-run only the final UPDATE statement, because conclusions from earlier reads may already be stale.

### 11.3. When to Consider SERIALIZABLE?

- Business rules depend on a set of rows or a predicate.
- Reading and then updating multiple rows could create write skew.
- The invariant cannot be easily expressed via constraints or atomic updates.
- The application supports full-transaction retries and you have measured performance impact.

Do not raise every transaction to SERIALIZABLE on intuition. Identify the invariants to protect, test under concurrent workloads, and monitor abort/retry rates.

## 12. Row Locks and Range/Predicate Locks

One way to protect data is locking. However, you must understand that **locking existing rows** differs from **locking all rows that might satisfy a condition in the future**.

### 12.1. Row Locking with FOR UPDATE

PostgreSQL:

```sql
BEGIN;

SELECT account_id, balance_vnd
FROM demo_accounts
WHERE account_id = 1
FOR UPDATE;

-- Read and decide to update while the row is locked.

UPDATE demo_accounts
SET balance_vnd = balance_vnd - 10000
WHERE account_id = 1
  AND balance_vnd >= 10000;

COMMIT;
```

FOR UPDATE locks the selected rows so other transactions attempting to update or take conflicting locks must wait. A plain SELECT in PostgreSQL can usually still read committed versions via MVCC; row locking does not mean blocking all read queries.

### 12.2. Locking Existing Rows Does Not Automatically Prevent Phantoms

Suppose A runs:

```sql
BEGIN;

SELECT order_id
FROM demo_orders
WHERE status = 'pending'
FOR UPDATE;
```

A locked the existing pending rows. However, if there are no matching rows in a range, there are no concrete rows to lock. Another transaction can insert a new row matching the condition, depending on isolation and DBMS mechanisms.

Therefore, **row lock is not synonymous with predicate lock**. Protecting a rule across an entire row set requires considering:

- SERIALIZABLE / the DBMS's predicate conflict mechanism.
- Locking a representative row or parent row respected by all write paths.
- UNIQUE/EXCLUDE constraints if the rule can be expressed as a constraint.
- Range/gap/next-key lock mechanisms on DBMSs that support them.
- An appropriate atomic update operation.

### 12.3. Predicate Locks in PostgreSQL SERIALIZABLE

PostgreSQL uses predicate locks (often called SIREAD locks in SSI implementation) to track data regions read under SERIALIZABLE. These locks primarily serve **read/write dependency detection**, not simply blocking other transactions from inserting rows.

If a conflict structure that could yield a non-serializable outcome is detected, PostgreSQL may abort a transaction. This differs from how some DBMSs use range locks/gap locks to block inserts upfront.

### 12.4. Constraints Can Protect Rules Better Than a Read

If business logic requires at most one booking per room per time slot, an appropriate unique constraint or exclusion constraint can enforce it directly. Do not merely read COUNT(*) = 0 and assume no other transaction also saw 0.

In PostgreSQL, a simple constraint example is:

```sql
CREATE TABLE room_bookings (
    booking_id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    booking_date DATE NOT NULL,
    slot_no INTEGER NOT NULL,
    customer_id BIGINT NOT NULL,
    UNIQUE (room_id, booking_date, slot_no)
);
```

UNIQUE guarantees no two rows share the same room/date/slot. If the rule involves **overlapping time intervals**, a more suitable design is needed, such as range types and exclusion constraints in PostgreSQL. Constraints protect data even when multiple requests try to book concurrently.

## 13. MVCC: Why Can Reads and Writes Happen Concurrently?

**MVCC (Multi-Version Concurrency Control)** is a mechanism managing multiple data versions so transactions read versions matching their snapshots while other transactions create new versions.

### 13.1. Versioning Idea

Suppose an account row has versions:

```text
Version 1: balance = 500,000 (committed)
Version 2: balance = 400,000 (being updated by transaction A)
```

While A has not committed, transaction B in PostgreSQL does not read version 2 as confirmed data. B reads the committed version matching its snapshot. Once A commits, statements under newer snapshots can see version 2. If A rolls back, the uncommitted version never becomes the final state.

### 13.2. What Is a Snapshot?

A snapshot is a view of which transactions/data versions are considered committed and visible at a logical point in time.

- In PostgreSQL READ COMMITTED, snapshots are typically created per statement.
- In REPEATABLE READ, a stable snapshot is used for reads throughout the transaction.
- In SERIALIZABLE, the snapshot is combined with dependency tracking to detect conflict structures.

A snapshot is not a full physical copy of the entire database. It is a rule set determining which versions are visible.

### 13.3. MVCC Does Not Mean Locks Are Unneeded

Write operations still need coordination to avoid overwrites and protect constraints. UPDATE, DELETE, SELECT FOR UPDATE, unique indexes, and DDL operations can still require locks.

MVCC enables concurrent reads/writes in many situations, but it does not eliminate deadlocks, serialization failures, lock waits, write skew under weaker isolation, contention on hot rows, or the cost of storing and cleaning up old versions.

## 14. Other Concurrency Phenomena to Recognize

The three phenomena in the title are foundational, but not the entirety of concurrency issues.

### 14.1. Lost Update

Two transactions both read an old value and then write new values computed from that same value. One change can be overwritten.

Inventory 10 example:

```text
T1 reads 10, wants to subtract 3, computes 7
T2 reads 10, wants to subtract 4, computes 6
T1 writes 7
T2 writes 6
Result is 6, instead of 3
```

Use relative updates with DBMS conditions, row locks, or suitable optimistic versioning to prevent this.

### 14.2. Write Skew

Two transactions read the same overall condition yet update different rows. Each transaction individually satisfies the condition on its own snapshot, yet combining the two changes violates the invariant.

Example: two doctors on call; each sees the other is still on call and turns off their own schedule. In the end no one is on call. Snapshot-isolation REPEATABLE READ can allow this; PostgreSQL SERIALIZABLE can detect it and abort one transaction.

### 14.3. Read Skew

A transaction reads multiple related rows at different times and observes a combination of states that never existed simultaneously. For example, reading account A's balance before a money transfer, then reading account B's balance after the transfer transaction commits. The sum of the two values may not reflect a consistent snapshot.

A stable snapshot is needed when business logic requires multiple reads to reflect a single logical point in time.

## 15. Choosing an Isolation Level by Business Requirements

There is no "best isolation level for every query." Choose according to **the invariants to protect**, **access patterns**, **contention level**, and **retry capability**.

| Need | Consideration |
| --- | --- |
| Listing page needing the latest state on every query | READ COMMITTED is usually appropriate |
| Report with multiple SELECTs needing the same snapshot | PostgreSQL REPEATABLE READ may be appropriate |
| Checking a predicate then updating multiple rows, needing serial equivalence | Consider SERIALIZABLE or appropriate constraints/locks |
| Decrementing one product's stock on a single row | Atomic conditional update may suffice |
| Preventing double booking of a room/time slot | UNIQUE/EXCLUDE or suitable locking mechanism |
| External systems needing post-commit events | Transactional outbox; local isolation does not cover external services |

### 15.1. Questions Before Raising Isolation

1. Is preventing dirty reads required? (Usually yes.)
2. Must the same row keep a stable value across multiple reads?
3. Must the set of rows matching a condition stay unchanged within the transaction?
4. Does the invariant involve multiple rows or a predicate?
5. Can it be protected via constraints, conditional updates, or locking a representative row?
6. Can the application retry the entire transaction if the DBMS aborts it due to conflict?
7. Are actual load and wait/abort rates acceptable?

### 15.2. What Costs Does Higher Isolation Bring?

- Can increase the number of transactions waiting or aborted.
- Requires full-transaction retries.
- Can increase CPU, conflict tracking, and processing overhead.
- Long read/write transactions increase pressure on snapshots and data cleanup.
- Serialization errors must be intentionally handled at the application layer.

In return, the application can rely on stronger guarantees instead of building complex manual locks/logic. Decisions should be based on measurements and concurrency testing.

## 16. Testing the Three Phenomena with Two Sessions

When testing, it is essential not to run all statements sequentially in one window. You must coordinate two sessions so transaction A stays open while B commits or rolls back.

### 16.1. Preparation Checklist

- [ ] Two independent connections to the same database.
- [ ] Sample data loaded and committed before starting.
- [ ] Isolation level explicitly set for each transaction.
- [ ] Keep Session A open at the exact instructed point.
- [ ] Run statements in Session B and commit/roll back per the scenario.
- [ ] Return to Session A and re-run the exact same query.
- [ ] Record each read's result.
- [ ] End any open transaction with COMMIT or ROLLBACK.

### 16.2. Suggested Test Order

| Test | Session A | Session B | Expected Result on PostgreSQL |
| --- | --- | --- | --- |
| Dirty read | Open transaction, uncommitted update | READ UNCOMMITTED then SELECT | B still sees committed version |
| Non-repeatable read | READ COMMITTED, read a row twice | Update row and commit in between | A sees new value on second read |
| Phantom read | READ COMMITTED, run predicate query twice | Insert matching row and commit | A sees extra row on second run |
| Repeatable snapshot | REPEATABLE READ, read twice | Update/insert and commit | A continues seeing initial snapshot |
| Serialization | Two transactions read predicate then write different rows | Run under SERIALIZABLE | One transaction may be aborted and need retry |

### 16.3. Avoid Stale Data Skewing Test Results

If you inserted order 105 in the phantom test, delete the test order after transactions finish, use a new order_id, or reset the table in a dedicated practice environment before the next run.

Do not run TRUNCATE or reset data on a real database just to repeat exercises. Examples in this lesson assume a sandbox environment.

## 17. Observing Transactions, Locks, and Conflicts in PostgreSQL

Beyond inspecting SQL outputs, you can observe active transaction states and lock waits.

### 17.1. Viewing Active Transactions

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

A long-open transaction can hold a snapshot or locks longer than expected. Not every long transaction is a bug, yet you should understand its reason and impact.

### 17.2. Viewing Current Locks

```sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name,
    pid
FROM pg_locks
ORDER BY granted, pid, relation_name;
```

`pg_locks` shows lock types, lock modes, and whether granted or waiting. Combine it with `pg_stat_activity` and logs to identify which transaction is blocking which.

### 17.3. Not Every Lock Is a Row Lock

PostgreSQL has many lock types: relation/table locks, row locks, transaction ID locks, predicate/SIREAD locks in serializable mode, and other internal locks.

A normal SELECT still acquires an appropriate table lock without necessarily blocking row UPDATEs in the way beginners often assume. Distinguish **table locks**, **row locks**, **predicate locks**, and **snapshot visibility**.

## 18. Common Mistakes When Learning the Three Phenomena

| Misconception | Correct Understanding |
| --- | --- |
| Dirty read means reading the latest data | Dirty read means reading **uncommitted** data that may be rolled back |
| PostgreSQL READ UNCOMMITTED allows dirty reads | PostgreSQL treats it as READ COMMITTED |
| Non-repeatable read and phantom read are identical | One focuses on an already-read row; the other focuses on the row set matching a predicate |
| Phantoms happen only on INSERT | UPDATE/DELETE can also move rows into/out of the result set |
| REPEATABLE READ prevents phantoms in every DBMS | The SQL standard allows phantoms at this level; PostgreSQL implements it more strongly |
| PostgreSQL REPEATABLE READ is the same as SERIALIZABLE | A stable snapshot can still allow write skew / serialization anomalies |
| SELECT FOR UPDATE locks all future rows that might match | It locks selected rows; it does not lock empty predicate gaps by default |
| MVCC means there are no locks | Writes, constraints, and DDL still use locks; MVCC does not remove all conflicts |
| Long transactions are always safer | Long transactions hold resources and raise wait/deadlock risk |
| You only need to retry the failing SQL statement | Serialization failures typically require retrying **the entire transaction** |
| Returning 0 rows from UPDATE is an SQL error | It can be a valid statement updating 0 rows; the application must check |
| SERIALIZABLE forces every transaction to run physically sequentially | The DBMS can execute concurrently and abort transactions when needed to preserve serializability |
| Adding an index automatically prevents phantoms | Indexes speed up access; they do not guarantee predicates stay unchanged |
| Counting 2 rows first means the whole transaction must always see 2 | This depends on isolation level and snapshot |
| A phantom row is a row that does not exist in the table | It is a real committed row that appears during a repeated predicate query |

## 19. Practice Exercises with Answers

The exercises below use `demo_accounts` and `demo_orders` from section 3 on PostgreSQL. Each can be tested with two independent sessions. End any open transactions before resetting data.

### Exercise 1 — Identifying Dirty Read

A updates balance from 500,000 down to 400,000 without committing. B reads 400,000. Then A rolls back.

**Question:** What phenomenon did B encounter?

**Answer:** Dirty read. B read an uncommitted change, and that value was later rolled back.

### Exercise 2 — PostgreSQL READ UNCOMMITTED

Repeat Exercise 1, but B runs:

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;
COMMIT;
```

**Question:** What value does PostgreSQL return while A has not committed?

**Answer:** 500,000—the committed version. PostgreSQL treats READ UNCOMMITTED as READ COMMITTED, so it does not permit dirty reads.

### Exercise 3 — Identifying Non-Repeatable Read

A reads account 1 balance as 500,000. B updates it to 400,000 and commits. A reads again and sees 400,000.

**Answer:** Non-repeatable read, because the same row was read twice within transaction A and its value changed after B committed.

### Exercise 4 — Identifying Phantom Read

A queries pending orders with amount at least 100,000 and gets 2 rows. B inserts a new order matching the condition and commits. A re-runs the query and gets 3 rows.

**Answer:** Phantom read, because the set of rows matching the predicate changed.

### Exercise 5 — Non-Repeatable or Phantom?

A reads row `order_id = 101`, and later sees the same row, but `amount_vnd` changed. What is this?

**Answer:** Non-repeatable read. The same row was re-read with a different value.

### Exercise 6 — A New Row Entering the Predicate

A queries `status=pending`. B updates an order from `draft` to `pending` and commits. A re-runs and sees that order.

**Answer:** Phantom read, because a row entered the predicate result set. An INSERT is not strictly required.

### Exercise 7 — Comparing READ COMMITTED and REPEATABLE READ

In PostgreSQL, A opens a transaction at READ COMMITTED and reads a row; B updates and commits; A reads again. Then repeat with REPEATABLE READ.

**Answer:** Under READ COMMITTED, A can see the new value on the second read. Under REPEATABLE READ, A continues seeing the version in its initial snapshot.

### Exercise 8 — Distinguishing SQL Standard and PostgreSQL

The SQL standard permits phantom reads at REPEATABLE READ, whereas PostgreSQL prevents them at that level.

**Question:** Do these two statements contradict each other?

**Answer:** No. The standard sets minimum guarantees; a DBMS may implement stronger ones. PostgreSQL uses a stable snapshot to prevent phantom reads under REPEATABLE READ.

### Exercise 9 — Does Row Locking Prevent All Phantoms?

A runs `SELECT ... FOR UPDATE` to lock existing pending orders. B inserts a new pending order.

**Answer:** You cannot assume row locks on existing rows prevent inserting a new row matching the predicate. Depending on design, you need an appropriate predicate/range mechanism, serializable isolation, or constraints/representative row locks.

### Exercise 10 — Why Does SERIALIZABLE Require Retries?

Two transactions both read state and then write different rows. PostgreSQL SERIALIZABLE aborts one transaction due to a serialization failure.

**Answer:** The DBMS cannot accept the outcome as any valid serial order, so it aborts one transaction. The application must retry the entire transaction, not just the last statement.

### Exercise 11 — Distinguishing Write Skew from Phantom

Two doctors are on call. Two transactions both read two doctors on call and each takes a different doctor off call. Eventually nobody is on call.

**Answer:** This is write skew / a serialization anomaly. It is not necessarily a phantom read or non-repeatable read; transactions can read a stable snapshot yet update different rows.

### Exercise 12 — Snapshot Read or Latest Read?

A report must read two account balances and compute their total from the same snapshot. While the report runs, a transaction transfers money between the two accounts and commits.

**Question:** What should you watch out for?

**Answer:** If the report's reads must reflect the same logical state, consider a REPEATABLE READ transaction in PostgreSQL. READ COMMITTED can give each statement a different snapshot.

### Exercise 13 — Writing a Phantom Query

Write a query counting pending orders worth at least 100,000 VND.

**Answer:**

```sql
SELECT COUNT(*)
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000;
```

If another transaction inserts/updates an order to satisfy the predicate and commits between two reads under READ COMMITTED, the count can change.

### Exercise 14 — Observing Locks

Run transaction A with `SELECT ... FOR UPDATE` on account 1. In session B, try updating the same account and observe wait state via `pg_stat_activity`/`pg_locks`.

**Suggested answer:** B's update statement may wait on A's lock. Once A commits/rolls back, B can proceed according to PostgreSQL rules. A regular SELECT in B can still read the committed version thanks to MVCC.

### Exercise 15 — Choosing an Isolation Level

Suggest an isolation level/mechanism for these scenarios:

1. A list page needing frequent updates.
2. A report with multiple SELECTs needing the same snapshot.
3. Checking a predicate then updating multiple rows with write-skew risk.
4. Unique booking for a room/time slot.

**Suggested answers:**

1. READ COMMITTED is usually appropriate.
2. REPEATABLE READ may fit on PostgreSQL.
3. Consider SERIALIZABLE, constraints, or a representative row lock; prepare retries.
4. Use UNIQUE/EXCLUDE or an appropriate locking mechanism to protect the rule directly.

## 20. Checklist When Designing Concurrent Access

Before deploying a transaction where multiple users read/write the same data, check:

- [ ] Are the rows and predicates the transaction reads clearly identified?
- [ ] Which uncommitted data is permitted to be read? Usually dirty reads should not be allowed.
- [ ] Must the same row keep an unchanging value across multiple reads?
- [ ] Must the set of rows matching a condition remain stable throughout the transaction?
- [ ] What isolation level is active, and does the DBMS default match assumptions?
- [ ] Have you verified concrete PostgreSQL/DBMS behavior rather than relying solely on isolation level names?
- [ ] Are there multi-row invariants susceptible to write skew?
- [ ] Can they be protected by CHECK, UNIQUE, EXCLUDE, representative row locks, or conditional updates?
- [ ] Does `SELECT FOR UPDATE` lock the right rows to modify, and do all write paths follow the same protocol?
- [ ] Are row locks being confused with predicate/range locks?
- [ ] Is the transaction short enough to avoid holding locks/snapshots too long?
- [ ] Are deadlocks, serialization failures, and full-transaction retries handled?
- [ ] Is idempotency present to avoid duplicate actions on client timeouts?
- [ ] Have two concurrent sessions been tested with controlled commit/rollback scenarios?
- [ ] Have `pg_stat_activity`, `pg_locks`, wait durations, and retry counts been observed as needed?

## 21. Summary

**Dirty reads**, **non-repeatable reads**, and **phantom reads** are three distinct phenomena when multiple transactions access data concurrently:

1. **Dirty read:** reading uncommitted changes that may roll back; PostgreSQL prevents this at all supported isolation levels.
2. **Non-repeatable read:** re-reading the same row and getting a changed value after another transaction commits; possible in PostgreSQL READ COMMITTED.
3. **Phantom read:** re-running the same predicate query and seeing the matching row set change after another transaction commits; possible in PostgreSQL READ COMMITTED.

Key principles to remember:

- READ COMMITTED in PostgreSQL uses per-statement snapshots; two reads in the same transaction can see different states.
- REPEATABLE READ uses a transaction-stable snapshot and prevents the three phenomena above under PostgreSQL behavior, yet write skew / serialization anomalies can still occur.
- SERIALIZABLE targets results equivalent to some serial order; the DBMS may abort a transaction and the application must retry the whole transaction.
- Row locks protect the locked rows; they do not by default lock all future rows matching a predicate.
- MVCC enables concurrent reads/writes, but does not eliminate all locks, conflicts, or business-rule validation requirements.
- Isolation levels must be chosen based on invariants to protect, contention levels, and retry capability—not simply a wish to be "safer."

The key design question is not merely **"can the transaction read new data?"**, but **"which version must it see, which set of rows must stay stable, and if two transactions both rely on a condition, how will the system protect that invariant?"**. Answering these clearly helps avoid decisions based on unconfirmed data, control repeated read outcomes, and design concurrent access properly for business requirements.
