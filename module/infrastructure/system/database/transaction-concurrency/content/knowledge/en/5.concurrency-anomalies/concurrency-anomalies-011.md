# How Reading a Stale Snapshot Differs from Reading Uncommitted Data

In an environment with multiple concurrently running transactions, a query may not see the latest value just written to a table. That is not necessarily a bug. The database may let the transaction read from a **snapshot** pinned at a point in time to keep read results consistent while other transactions continue writing.

This phenomenon differs from **reading uncommitted data (dirty read)**. A dirty read occurs when a transaction reads another transaction's change before that change is committed. If the writing transaction later rolls back, the reading transaction relied on data that never became a confirmed result.

- **Reading a stale snapshot:** reading a version of data that was committed as of the time the snapshot was established. The version may be older than the latest committed state, yet it is not uncommitted data.
- **Dirty read:** reading an uncommitted change made by another transaction. The value may vanish if the writing transaction rolls back.

Therefore, **"not the latest" does not mean "uncommitted."**

## 1. Two Different Scenarios

Suppose account A has a balance of 1,000. T1 updates the balance to 800 without committing yet. T2 is querying the balance.

### 1.1. Dirty Read

```text
T1                                  T2
──────────────────────────────      ──────────────────────────────
BEGIN
UPDATE balance = 800
                                    BEGIN
                                    SELECT balance → 800
                                    -- Reads T1's uncommitted value
ROLLBACK
                                    -- T2 already used value 800
```

T1 rolls back, so the official balance remains 1,000. Yet T2 already read and may have used the value 800. This is a dirty read because T2 observed an unconfirmed change.

### 1.2. Stale Snapshot

T1 updates to 800 and commits. However, the snapshot T2 established prior to the commit still describes the older state.

```text
T1                                  T2
──────────────────────────────      ──────────────────────────────
                                    BEGIN
                                    Snapshot S: A = 1000
UPDATE A = 800
COMMIT
                                    SELECT A under snapshot S
                                    → 1000
```

T2 reads 1,000 even though the latest committed value is 800. Yet 1,000 was a valid committed value at the time the snapshot was established. T2 did not read T1's uncommitted change.

## 2. What Is a Snapshot?

A snapshot (also called a read view or consistent view in some DBMSs) describes the set of data versions that a query or transaction is allowed to see under isolation rules.

With **MVCC (Multi-Version Concurrency Control)**, the DBMS maintains or reconstructs multiple logical versions of a row:

```text
Versions of row A:

v1: balance = 1000   (committed earlier)
v2: balance = 800    (written by T1, uncommitted)
v3: balance = 900    (another later change)

T2's snapshot can select v1.
A query at a different time can select a newer committed version.
```

This is a conceptual model. PostgreSQL stores tuple versions in the heap and uses transaction metadata plus a snapshot to determine visibility. InnoDB uses current data combined with undo information to reconstruct older versions when a consistent read requires them.

### 2.1. A Snapshot Is Not Necessarily a Physical Copy

Do not imagine the DBMS copying the entire table when a transaction starts. A snapshot is typically a **visibility rule** based on transaction states and data versions.

When a row is updated, the DBMS can retain old version information so transactions with appropriate snapshots can read it. Only when no snapshot needs that version anymore can cleanup mechanisms reclaim the old data.

### 2.2. Snapshots Do Not Lock Every Row

A consistent read in an MVCC system typically reads the appropriate version without taking a write lock on the row. Therefore, reading transactions can continue while other transactions update rows.

That does not mean every kind of read is non-locking. For example, `SELECT ... FOR UPDATE` is a locking read, whose purpose is locking rows to coordinate updates; it differs from a consistent snapshot read.

## 3. Dirty Read and Related Read Anomalies

| Phenomenon | Meaning | Necessarily Reads Uncommitted Data? |
|---|---|---|
| **Dirty read** | Reading another transaction's uncommitted change | Yes |
| **Non-repeatable read** | Reading the same row twice yields different values because another transaction committed in between | No |
| **Phantom read** | Same conditional query yields a changed row set because another transaction committed | No |
| **Stale snapshot** | Reading a committed version older than the current committed state | No |
| **Lost update** | An update is overwritten or lost due to concurrent interaction | Not necessarily |

Dirty read concerns **the commit state of the read version**. Non-repeatable read and phantom read concern changes between observations; each read may still see only committed data.

## 4. Non-Repeatable Read: Committed Data That Changes Between Two Reads

Initially account A = 1,000.

```text
T1                                  T2 (READ COMMITTED)
──────────────────────────────      ───────────────────────────────
BEGIN
                                    BEGIN
                                    SELECT balance → 1000
UPDATE A = 800
COMMIT
                                    SELECT balance → 800
                                    COMMIT
```

T2 reads two different values. The first is the committed 1,000; the second is the also-committed 800. T2 did not read unconfirmed data. This is a non-repeatable read.

In PostgreSQL `READ COMMITTED`, each statement obtains a fresh snapshot, so this example can occur. Under PostgreSQL `REPEATABLE READ`, consistent reads within the transaction maintain a more stable snapshot view.

## 5. Isolation Levels Determine What Transactions Can Observe

Isolation levels specify which changes concurrent transactions are allowed to see. However, the same isolation name does not guarantee every DBMS implements every detail identically.

| Isolation Level | Dirty Read | Snapshot / Stale Read | Repeated Reads |
|---|---|---|---|
| **READ UNCOMMITTED** | Allowed by standard model; some DBMSs do not actually provide dirty reads | Possible | No stability guarantee |
| **READ COMMITTED** | Does not read uncommitted changes under standard model | May read older commits depending on statement snapshot timing | Statements may see intervening new commits |
| **REPEATABLE READ** | Does not read dirty data | May intentionally retain an older snapshot within the transaction | Consistent reads are usually more stable; phantoms / write conflicts depend on DBMS |
| **SERIALIZABLE** | Disallows dirty reads | May use snapshots/checks to achieve serial equivalence | Must be equivalent to a valid serial schedule or transaction is rejected |

### 5.1. READ UNCOMMITTED

Under the SQL model, this level permits dirty reads. Applications must accept the possibility of seeing another transaction's uncommitted values, including values that may be rolled back.

However, not every DBMS actually reads dirty data when configured at this level:

- PostgreSQL accepts the `READ UNCOMMITTED` syntax but handles it as `READ COMMITTED`.
- MySQL/InnoDB can perform dirty reads at this isolation level.

Therefore, check the documentation of the DBMS in use.

### 5.2. READ COMMITTED

This is a common default level, including in PostgreSQL. Each statement typically reads data committed as of that statement's snapshot. Two `SELECT`s in one transaction may see two different sets of versions if another transaction commits in between.

```sql
BEGIN;

SELECT balance FROM accounts WHERE id = 1;
-- May see 1000.

-- Another transaction commits balance 800.

SELECT balance FROM accounts WHERE id = 1;
-- PostgreSQL READ COMMITTED may see 800.

COMMIT;
```

There is no dirty read, yet the two `SELECT` statements do not necessarily use the same snapshot.

### 5.3. REPEATABLE READ

This level maintains consistency of repeated reads per DBMS rules. With PostgreSQL, consistent reads within a transaction usually use a stable snapshot; T2 can continue seeing 1,000 even though T1 committed 800 after the snapshot timestamp.

InnoDB also provides consistent reads with a read view, normally using a snapshot established at the first consistent read in a `REPEATABLE READ` transaction. However, locking reads like `SELECT ... FOR UPDATE` have their own rules.

Key point: **steadily reading the same older version** differs from reading an uncommitted change.

### 5.4. SERIALIZABLE

Serializable guarantees outcomes equivalent to a valid serial order of transactions. The DBMS can run transactions concurrently and check for conflicts; if equivalence cannot be guaranteed, a transaction may be aborted with a serialization error. The application should retry the entire transaction when appropriate.

## 6. Two-Session PostgreSQL Practice

Example using PostgreSQL with two independent sessions.

### 6.1. Preparation

```sql
DROP TABLE IF EXISTS account_demo;

CREATE TABLE account_demo (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(12, 2) NOT NULL
);

INSERT INTO account_demo(id, balance)
VALUES (1, 1000.00);
```

### 6.2. Trying to Read an Uncommitted Change

**Session 1 (T1):**

```sql
BEGIN;
UPDATE account_demo
SET balance = 800.00
WHERE id = 1;

-- Not committed yet.
```

**Session 2 (T2):**

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;

SELECT balance
FROM account_demo
WHERE id = 1;

-- PostgreSQL still returns 1000.00, not 800.00.
COMMIT;
```

T2 does not see T1's uncommitted change. PostgreSQL implements `READ UNCOMMITTED` as `READ COMMITTED`.

Return to T1:

```sql
ROLLBACK;
```

The final value remains 1,000. This schedule does not produce a dirty read.

### 6.3. Testing a Stale Snapshot under REPEATABLE READ

Run again across two sessions.

**Session 1 (T1):**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM account_demo
WHERE id = 1;
-- 1000.00; T1's snapshot is established.
```

**Session 2 (T2):**

```sql
BEGIN;

UPDATE account_demo
SET balance = 800.00
WHERE id = 1;

COMMIT;
```

**Return to Session 1 (T1):**

```sql
SELECT balance
FROM account_demo
WHERE id = 1;
-- Still sees 1000.00 in T1's snapshot.

COMMIT;
```

Then query in a new transaction:

```sql
SELECT balance
FROM account_demo
WHERE id = 1;
-- 800.00
```

T1 reads stale data because its snapshot was established before T2's commit. The value 1,000 was validly committed earlier; this is not a dirty read.

If T1 also tries to update the row that T2 modified and committed after T1's snapshot, PostgreSQL `REPEATABLE READ` may raise a serialization error rather than allowing the newer version to be overwritten. The application must roll back and retry the entire transaction if permitted by business logic.

## 7. InnoDB: Consistent Read Differs from Locking Read

MySQL/InnoDB provides a different MVCC implementation.

### 7.1. Consistent Read in REPEATABLE READ

At InnoDB's default `REPEATABLE READ` isolation, a non-locking consistent read normally reads from a read view. Multiple consistent reads in the transaction usually share that same view once the read view is established.

```sql
-- Session T1
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT balance FROM account_demo WHERE id = 1;
-- Suppose it sees 1000.
```

Meanwhile T2 updates to 800 and commits. T1 continuing with consistent reads can still see 1,000:

```sql
-- Session T1
SELECT balance FROM account_demo WHERE id = 1;
-- Reads version according to T1's read view.
COMMIT;
```

### 7.2. READ UNCOMMITTED in InnoDB

If T2 is configured as `READ UNCOMMITTED`, T2 can see data updated by T1 before commit. If T1 rolls back, T2 read a value that never became a confirmed state. This is a dirty read.

### 7.3. Locking Read Is Not the Same as Consistent Read

InnoDB distinguishes:

- **Consistent nonlocking read:** reads according to the read view/MVCC, normally without acquiring row locks for updating.
- **Locking read:** `SELECT ... FOR UPDATE` or `SELECT ... FOR SHARE` requests corresponding locks.
- **UPDATE/DELETE:** acquires required locks; under `REPEATABLE READ` there may be next-key/gap locks depending on access path and predicate.

Do not take the result of a consistent-read `SELECT` and assume a subsequent `SELECT FOR UPDATE` is forced to see the exact same version under the same rules.

## 8. Why Are Stale Snapshots Useful?

A stale snapshot is not always a shortcoming. It helps a transaction maintain a consistent view while other transactions are writing.

### 8.1. Multi-Query Reports

A report may need to read total order count, total revenue, and a list of product groups. If each query saw a different commit state, the numbers might not align to the same point in time.

A stable snapshot lets reads reference a single logical state. Depending on the DBMS/isolation, choose an appropriate transaction snapshot.

### 8.2. Pagination and Batch Processing

A job scanning data across multiple pages may want data not to shift between pages. A stable snapshot helps prevent records from appearing or disappearing mid-scan due to intervening commits.

However, long snapshot transactions carry costs: they can retain old versions longer, slowing vacuum/purge and increasing storage pressure. For long batches, consider keyset pagination, watermarks, staging, or dedicated snapshots instead of holding transactions open too long.

### 8.3. Consistency Differs from Freshness

A consistent report can return slightly older numbers where all read parts align to the same snapshot. A report fetching the freshest piece for each part may have components that do not reflect the same point in time.

Product requirements should clearly specify whether the priority is **freshness** (how recent data is), **consistency** (agreement across read parts), or a specific combination.

## 9. Operational Consequences of Old Snapshots

### 9.1. Long Transactions Hold Old Snapshots

In PostgreSQL, a transaction with an old snapshot can prevent vacuum from removing tuple versions that the snapshot still needs. In InnoDB, an old read view can retain undo history needed for consistent reads and keep purge from cleaning up certain versions.

Even a long-running read-only transaction can still create MVCC cleanup pressure.

### 9.2. Growing History and Storage

If many long-lived transactions/snapshots persist:

- PostgreSQL can accumulate dead tuples, increasing vacuum work.
- InnoDB can see growing history list length and more retained undo history.
- Long batches can cause cleanup to be delayed.

Monitor transaction age, vacuum/purge status, and workload rather than jumping to conclusions from a single old snapshot.

### 9.3. Snapshots Can Make Business Decisions Stale

T1 reads product price 100. Later T2 commits price 120. T1 continues calculating an order using the old snapshot value of 100. If business rules require applying the price at final confirmation time, T1 must re-verify or use suitable locks/versions.

A stable snapshot guarantees a consistent view, **not that the view remains valid for decisions at commit time**.

## 10. Preventing Dirty Reads and Managing Snapshots

### 10.1. Choose Isolation Levels by Requirement

If you must not read uncommitted data, use the minimum isolation level guaranteeing that on your DBMS, usually `READ COMMITTED` or stronger. Check the specific implementation and anomalies the business logic needs to avoid.

### 10.2. Do Not Recklessly Use Dirty Reads for Performance

Dirty data can produce wrong figures or fluctuate upon rollbacks. With MVCC DBMSs, consistent reads already allow many read queries without blocking writers as in traditional locking models.

Consider reporting replicas, snapshots, or summary tables if offloading is needed.

### 10.3. Use Optimistic Locking When Updating Based on Read Data

```sql
UPDATE products
SET price = 120.00,
    version = version + 1
WHERE id = 10
  AND version = 7;
```

If 0 rows are updated, the data changed since the version the application read. The application must reload and resolve the conflict or notify the user. In JPA, the `@Version` annotation supports optimistic locking following a similar pattern.

### 10.4. Re-Check Conditions at Write Time

```sql
UPDATE accounts
SET balance = balance - 200.00
WHERE id = 1
  AND balance >= 200.00;
```

The condition is attached directly to the write operation instead of trusting an old `SELECT`. The application must check the row count and handle the transaction appropriately.

## 11. Comparing Scenarios

| Scenario | What T2 Reads | Version Status | Classification |
|---|---:|---|---|
| T1 updates 800 uncommitted; T2 reads 800 | 800 | Uncommitted | Dirty read |
| T1 updates 800 then rolls back; T2 had read 800 | 800 | Never confirmed | Dirty read |
| T1 commits 800; T2's snapshot was created before commit | 1000 | Committed version | Stale snapshot |
| T1 commits 800; T2 `READ COMMITTED` reads before then after | 1000 then 800 | Both committed | Non-repeatable read |
| T1 commits 800; new transaction reads afterward | 800 | New version at new snapshot | Current committed view |
| T1 uncommitted; PostgreSQL T2 `READ UNCOMMITTED` reads | Previously committed value | PostgreSQL disallows dirty reads | Behaves like `READ COMMITTED` |

## 12. Analysis Exercises

### Scenario A: Is There a Dirty Read?

T1 updates product price from 100 to 120 without committing yet. T2 reads price 100 from an earlier-established snapshot.

**Answer:** No. If 100 is a committed version permitted by the snapshot, T2 is reading a stale snapshot. T2 did not read the uncommitted change 120.

### Scenario B: T2 Reads 120 Then T1 Rolls Back

T1 updates 100 to 120 without committing. T2 reads 120. Later T1 rolls back.

**Answer:** This is a dirty read. T2 used an unconfirmed change that was subsequently discarded.

### Scenario C: Two SELECTs Return Different Values

T2 reads 100, T1 commits 120, T2 reads again and gets 120 under `READ COMMITTED`.

**Answer:** This is a non-repeatable read. Both values were committed at their respective times; it is not a dirty read.

### Scenario D: Multi-Query Report

A report reads total revenue, then reads order count. Another transaction commits a new order between the two queries.

**Answer:** Under an isolation level creating a new snapshot per statement, this can happen. If the report must be consistent at one point in time, a transaction/snapshot with suitable semantics is required.

### Scenario E: Very Old Snapshot

A job reads data in a transaction kept open for 45 minutes. Writers keep committing, yet vacuum/purge cleanup slows down.

**Answer:** A long-lived snapshot can hold onto old versions the DBMS is not yet permitted to reclaim. Shorten the transaction, split into batches, or design a dedicated snapshot/reporting mechanism.

## Conclusion

**A stale snapshot is an intentional view of committed versions; a dirty read is observing another transaction's uncommitted change.** A stale snapshot may not be the freshest, yet remains consistent according to the isolation level. A dirty read can lead to decisions based on data that will be rolled back.

When analyzing a read result, ask: when was the snapshot established, had the row version been committed yet, and which versions does the isolation level/DBMS permit the transaction to see? At the same time, distinguish dirty reads from non-repeatable reads, phantom reads, and write skew. This analytical approach leads to more accurate isolation choices, report design, and concurrency handling.
