# Isolation Levels and Anomalies Under Concurrent Transactions

A database typically serves many users and processes at the same time. Two transactions may read the same row, update related rows, or evaluate the same business condition. Without proper DBMS coordination, a transaction might observe incomplete data, overwrite another transaction's changes, or produce a state that violates business rules.

The **isolation level** defines which concurrent changes a transaction may observe and which anomalies the DBMS must prevent. Common levels include Read Uncommitted, Read Committed, Repeatable Read, and Serializable. Alongside the three classic phenomena—dirty read, non-repeatable read, and phantom read—systems can also encounter lost updates, read skew, and write skew.

This lesson belongs to the **Data Management** chapter in the computer science system foundations track. You will read interleaved transaction schedules, identify anomalies, distinguish locks from MVCC, understand the guarantee scope of each isolation level, and choose ways to protect invariants using transactions, locks, constraints, or version checks.

## 1. Why is transaction isolation needed?

A transaction groups multiple data operations into one logical unit. For example, transferring 100,000 VND from account A to B involves two operations:

1. Deduct 100,000 VND from A.
2. Add 100,000 VND to B.

If only one operation succeeds, the total balance becomes wrong. Transactions ensure both changes commit or roll back together. However, when multiple transactions run concurrently, the DBMS must also control how they read and write each other's data.

~~~mermaid
flowchart LR
    T1["Transaction A: debit funds"] --> DB["Database"]
    T2["Transaction B: read balance"] --> DB
    T3["Transaction C: credit funds"] --> DB
    DB --> RESULT["Observable state"]
~~~

If the system ran transactions strictly sequentially, outcomes would be easy to reason about, but resource utilization would be poor. Concurrency control allows operations to overlap while protecting the consistency rules required by the isolation level.

## 2. Transactions, commits, and execution schedules

A transaction may contain multiple SQL statements. For example:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 'B';

COMMIT;
~~~

`COMMIT` makes a transaction's changes confirmed according to the DBMS mechanism. `ROLLBACK` discards the transaction's uncommitted changes.

When multiple transactions run concurrently, their operations form an **execution schedule**. A schedule can interleave:

~~~text
T1: READ(A) -------- WRITE(A) -------- COMMIT
T2:       READ(A) -------- WRITE(B) -------- COMMIT
~~~

Not every interleaving is safe. The DBMS must decide which version each transaction reads, which operations must wait, or which transactions must be aborted to uphold the isolation level.

## 3. The three classic phenomena

SQL describes isolation levels through phenomena a transaction may encounter. The three phenomena typically learned first are dirty reads, non-repeatable reads, and phantom reads.

### Dirty read — reading uncommitted data

A dirty read occurs when a transaction reads a change made by another transaction before that change is committed.

Example where A's initial balance is 500:

~~~text
T1: BEGIN
T1: UPDATE accounts SET balance = 0 WHERE id = 'A'

T2: BEGIN
T2: SELECT balance FROM accounts WHERE id = 'A'  -> 0

T1: ROLLBACK
T2: continues computing based on balance 0
~~~

T2 read the value 0, yet T1 rolled back so that value never became committed data. T2 may make decisions based on an aborted change.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant DB as Database
    participant T2 as Transaction 2
    T1->>DB: UPDATE A = 0 (uncommitted)
    T2->>DB: SELECT A
    DB-->>T2: 0 (dirty value)
    T1->>DB: ROLLBACK
    Note over T2: Read discarded data
~~~

Read Uncommitted may permit dirty reads under the standard definition. Many real-world DBMSs do not actually expose dirty reads even when a client picks this level; for example, PostgreSQL treats Read Uncommitted as Read Committed.

### Non-repeatable read — re-reading the same row yields a different value

A non-repeatable read occurs when a transaction reads the same row twice and between the two reads another transaction updates and commits that row.

~~~text
T1: BEGIN
T1: SELECT status FROM orders WHERE id = 42  -> 'PENDING'

T2: BEGIN
T2: UPDATE orders SET status = 'PAID' WHERE id = 42
T2: COMMIT

T1: SELECT status FROM orders WHERE id = 42  -> 'PAID'
T1: COMMIT
~~~

T1 does not receive the same value across the two reads. If T1 computes logic assuming `PENDING` on the first read and `PAID` on the second, behavior can become unpredictable.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant DB as Database
    participant T2 as Transaction 2
    T1->>DB: SELECT order 42
    DB-->>T1: PENDING
    T2->>DB: UPDATE order 42 = PAID
    T2->>DB: COMMIT
    T1->>DB: SELECT order 42 again
    DB-->>T1: PAID
~~~

Read Committed typically prevents dirty reads while permitting non-repeatable reads: each `SELECT` statement can observe a newer snapshot as other transactions commit.

### Phantom read — the set of rows matching a predicate changes

A phantom read occurs when a transaction re-runs a predicate query and gets a different set of rows because another transaction inserted, deleted, or modified rows in a way that changed predicate membership.

~~~text
T1: BEGIN
T1: SELECT COUNT(*) FROM tickets WHERE status = 'OPEN'  -> 5

T2: BEGIN
T2: INSERT INTO tickets(id, status) VALUES (99, 'OPEN')
T2: COMMIT

T1: SELECT COUNT(*) FROM tickets WHERE status = 'OPEN'  -> 6
T1: COMMIT
~~~

Here, the newly inserted row with id 99 is a "phantom" for the condition `status = 'OPEN'`. A phantom is not solely a newly inserted row; an existing row updated to start or stop matching the predicate can also change the result set.

~~~mermaid
flowchart TD
    Q1["T1 queries status = OPEN"] --> FIVE["Result set: 5 rows"]
    T2["T2 inserts an OPEN row and commits"] --> DB["Database"]
    DB --> Q2["T1 re-runs same predicate"]
    Q2 --> SIX["Result set: 6 rows"]
~~~

Phantom reads concern changes to the **set of rows matching a predicate**, unlike non-repeatable reads which focus on the same previously read row.

## 4. Lost update — one transaction's update is overwritten

A lost update occurs when two transactions read an old value, compute independently, and write results back; one write can overwrite the other's result.

Suppose initial inventory is 10. Two transactions both want to deduct one unit:

~~~text
T1: SELECT quantity -> 10
T2: SELECT quantity -> 10
T1: UPDATE inventory SET quantity = 9
T1: COMMIT
T2: UPDATE inventory SET quantity = 9
T2: COMMIT
~~~

The final value is 9, whereas two orders each took one unit so the expected result is 8. T2's update wrote a value computed from a stale read and lost T1's effect.

One way to avoid this bug is an atomic update inside the database:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 7
  AND quantity > 0;
~~~

The database coordinates updates on the same row. The application must inspect the affected row count: if 0, the product may not exist or stock is insufficient. This avoids the pattern of reading and writing back a stale absolute value.

Another option is optimistic concurrency control with a `version` column:

~~~sql
UPDATE inventory
SET quantity = 9,
    version = version + 1
WHERE product_id = 7
  AND version = 12;
~~~

If zero rows are updated, `version` has changed; the application re-reads and decides whether to retry or report a conflict. The isolation level and how the DB handles concurrent updates still depend on the specific DBMS.

## 5. Read skew — reading an inconsistent state

Read skew occurs when a transaction reads related data at different times and combines them into a state that never existed simultaneously.

For example, accounts A and B total 1,000. T1 transfers 100 from A to B:

~~~text
Initially: A = 500, B = 500

T2: reads A -> 500
T1: debits A 100, credits B 100, COMMIT
T2: reads B -> 600

T2 computes total = 500 + 600 = 1100
~~~

T2 read A before the transfer and B after the transfer. The sum 1,100 is not a consistent state of the two accounts in any single snapshot.

Read skew can appear under Read Committed because each statement may observe a different snapshot. A consistent transaction-wide snapshot avoids this inconsistency for reads within the same snapshot.

## 6. Write skew — two transactions preserve an old invariant and update different rows

Write skew is a subtle anomaly common under **snapshot isolation**. Two transactions read the same snapshot, both conclude an invariant still holds, and then write to different rows. Because they do not overwrite the same row, a direct write-write conflict may not occur; yet the combined result violates the invariant.

Example: a group has two on-call doctors. The business rule requires at least one doctor always on call. Initial `on_call` table:

| doctor_id | on_call |
|---|---|
| A | true |
| B | true |

Two concurrent transactions:

~~~text
T1: reads count of on-call doctors -> 2
T2: reads count of on-call doctors -> 2

T1: sets doctor A on_call = false
T2: sets doctor B on_call = false

T1: COMMIT
T2: COMMIT
~~~

Each transaction sees the other doctor still on call and concludes it can take itself off call. Yet committing both leaves nobody on call.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant DB as Database
    participant T2 as Transaction 2
    T1->>DB: Read A=true, B=true
    T2->>DB: Read A=true, B=true
    T1->>DB: UPDATE A=false
    T2->>DB: UPDATE B=false
    T1->>DB: COMMIT
    T2->>DB: COMMIT
    Note over DB: A=false and B=false — invariant violated
~~~

Snapshot isolation keeps reads within each transaction consistent, but does not guarantee every schedule is equivalent to a serial order. Write skew is why Repeatable Read or snapshot isolation in every DBMS should not be treated as equivalent to Serializable.

Write skew can be prevented using Serializable, locking a guard row representing the invariant, using suitable constraints, or redesigning data so conflicting transactions contend on the same locked resource.

## 7. Serialization anomaly

An execution schedule is **serializable** if its result is equivalent to a schedule in which the transactions executed one after another in some order, even though physical operations interleaved.

A serialization anomaly is the outcome of a concurrent schedule that is not equivalent to any valid serial execution order. Write skew is one example. Lost updates and certain other read/write anomalies can also produce outcomes unexplainable by any serial order, depending on the schedule and isolation level.

Serializable is the strongest standard SQL isolation level. A DBMS can achieve it via locking, conflict detection, or combined techniques. A transaction may be rejected/rolled back when the DBMS detects a non-serializable risk; applications need a retry policy for the whole transaction.

## 8. SQL isolation level comparison table

SQL defines four standard isolation levels via read phenomena. The table below summarizes what is permitted under the standard definition:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| Read Uncommitted | Possible | Possible | Possible |
| Read Committed | No | Possible | Possible |
| Repeatable Read | No | No | Possible per standard definition |
| Serializable | No | No | No |

The three classic phenomena do not capture every transaction anomaly. For instance, write skew and several serialization anomalies are not fully expressed by this table alone. Always check your DBMS documentation and understand the actual execution mechanism.

~~~mermaid
flowchart TD
    RU["Read Uncommitted"] --> RC["Read Committed"]
    RC --> RR["Repeatable Read"]
    RR --> SER["Serializable"]
    RU -.-> P1["Allows dirty / non-repeatable / phantom"]
    RC -.-> P2["Prevents dirty reads"]
    RR -.-> P3["Prevents dirty & non-repeatable per standard"]
    SER -.-> P4["Outcome equivalent to serial schedule"]
~~~

Higher isolation levels generally forbid more execution schedules, though that does not imply every DBMS uses the same algorithm or has identical performance.

## 9. Read Uncommitted

Read Uncommitted is the lowest of the four SQL isolation levels. By definition, a transaction can read uncommitted changes made by another transaction.

Potential advantages:

- Can reduce some read-lock waiting in locking-based systems.
- May fit certain approximate queries tolerant of unstable data.

Risks:

- Dirty reads.
- Non-repeatable reads.
- Phantom reads.
- Results can rely on data later rolled back.

In many MVCC DBMSs, Read Uncommitted is mapped to Read Committed because the engine does not expose dirty reads. Do not assume an isolation level name always behaves identically across all DBMSs.

## 10. Read Committed

Read Committed guarantees that a statement only reads data committed as of the snapshot or read point defined by the DBMS mechanism. It prevents dirty reads.

However, if a transaction runs multiple `SELECT` statements, each statement can observe newer commits. Thus:

- The same row may change between two reads.
- A predicate query may return a different set of rows on a subsequent run.
- Different reads can combine into read skew.

Read Committed is often the default in many relational DBMSs. It balances per-statement consistency with concurrency, though it does not protect all multi-statement invariants.

## 11. Repeatable Read and snapshot isolation

Repeatable Read aims to prevent changes that cause a transaction re-reading the same row to see a different value under SQL definitions. Many DBMSs implement this level using snapshot isolation or a close equivalent.

With snapshot isolation, a transaction usually reads a consistent snapshot fixed at transaction start or an appropriate point per the DBMS. This avoids dirty reads, non-repeatable reads, and many cases of read skew.

Yet snapshot isolation does not automatically prevent write skew. Two transactions can read the old snapshot and update different rows without direct write conflicts. If an invariant spans multiple rows, locking or Serializable is needed.

The standard SQL name Repeatable Read and a specific DBMS's Repeatable Read behavior do not always match identically. For instance, PostgreSQL prevents phantom reads at Repeatable Read via snapshots, yet serialization anomalies like write skew remain possible. MySQL InnoDB has its own combination of consistent reads, locking reads, and next-key locks. Always verify the documentation for your DBMS.

## 12. Serializable

Serializable requires concurrent transaction results to match some serial execution schedule. It protects more complex invariants, including cases of write skew that snapshot isolation permits.

Two common implementation approaches:

- **Lock-based serializability:** holds read/write locks by rule, typically strict two-phase locking, to prevent conflicting non-serializable schedules.
- **Optimistic/conflict-detection serializability:** allows reads/writes to overlap, tracks dependencies, and detects when transactions could form a conflict cycle; aborts one transaction to preserve serializability.

PostgreSQL uses Serializable Snapshot Isolation (SSI) to track certain read/write dependencies and may abort a transaction with a serialization error. This is an example of Serializable without necessarily locking every read in the traditional manner.

Applications using Serializable must be ready to retry transactions aborted by serialization failures. Retries must re-run the entire transaction logic from the start, with appropriate inputs and idempotency.

## 13. Read locks and write locks

One way to coordinate concurrency is via locks:

- **Shared/read lock:** multiple transactions may hold read locks simultaneously if no conflicting write lock exists.
- **Exclusive/write lock:** typically blocks other transactions from conflicting reads/writes, depending on the DBMS and lock mode.

Locks prevent conflicting operations from occurring concurrently. For example, if one transaction holds a write lock on an account row, another transaction trying to update that same row must wait or handle timeout/deadlock policies.

Locks have different scopes:

- Row-level lock: locks one or more rows.
- Table-level lock: locks at the table level.
- Predicate/range lock: protects a query condition or key range, preventing phantoms in supporting engines.

Not every `SELECT` locks rows. Many DBMSs allow normal reads without blocking writers via MVCC. A statement like `SELECT ... FOR UPDATE` requests row locks to protect a read-modify-write sequence.

## 14. Two-phase locking and deadlocks

In **two-phase locking (2PL)**, a transaction has a growing phase to acquire locks and a shrinking phase to release them; once it begins releasing locks, it acquires no new locks in classical 2PL. Strict 2PL holds exclusive (write) locks until commit/rollback; the rigorous 2PL variant holds both read and write locks until transaction end. These rules prevent unsafe read/write schedules and support recovery.

Locks can cause deadlocks. For example:

~~~mermaid
flowchart TD
    T1["T1 holds lock on row A"] --> WAITB["T1 waits for lock on row B"]
    T2["T2 holds lock on row B"] --> WAITA["T2 waits for lock on row A"]
    WAITB --> DEAD["Wait cycle: deadlock"]
    WAITA --> DEAD
    DEAD --> ABORT["DB detects and aborts one transaction"]
~~~

To reduce deadlocks:

- Access multiple rows in the same consistent order across all transactions.
- Keep transactions short, without waiting for users or network calls while holding locks.
- Lock only the required scope.
- Handle deadlock errors by retrying the full transaction when appropriate.

A deadlock differs from a simple lock wait. A lock wait resolves once the lock-holding transaction commits; a deadlock is a wait cycle in which no transaction in the cycle can advance on its own.

## 15. MVCC — Multi-Version Concurrency Control

**MVCC** lets a database retain multiple versions of a row. Readers can read the version matching their snapshot while writers create new versions. As a result, reads and writes block each other far less than in purely traditional read/write locking models.

~~~mermaid
flowchart TD
    ROW["One logical row: account A"]
    ROW --> V1["Version 1: balance=500"]
    ROW --> V2["Version 2: balance=400"]
    T1["Transaction reading old snapshot"] --> V1
    T2["Transaction after commit"] --> V2
~~~

Old versions are reclaimed only when no active snapshot or transaction needs to see them and the DBMS determines cleanup is safe. In PostgreSQL, `VACUUM` reclaims unneeded tuple versions; other DBMSs have their own garbage collection/version cleanup mechanisms.

MVCC does not mean zero locks. Writers can still lock rows on update; DDL, constraints, explicit locks, and some queries may still wait on one another. MVCC primarily changes how versions are read and how readers and writers coordinate.

## 16. MVCC vs. locking: comparison

| Criterion | Lock-based | MVCC |
|---|---|---|
| Reading while writer active | May wait on locks depending on lock mode | Can read version matching snapshot |
| Writing the same row | Conflicting writers must generally serialize | Write conflicts still handled; a writer may wait or abort |
| Memory/storage | Track locks and wait states | Store multiple versions and clean up old versions |
| Key anomalies/issues | Deadlocks, lock contention | Snapshot anomalies, write skew, version bloat |
| Achieving Serializable | Locks and conflict control | Can use conflict detection such as SSI |

Many DBMSs combine both: MVCC for consistent reads, locks for updates and operations requiring exclusive protection.

## 17. Explicit locking: SELECT FOR UPDATE

When a transaction needs to read a row and then update it based on the current value, it can lock the row before deciding:

~~~sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 7
FOR UPDATE;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 7
  AND quantity > 0;

COMMIT;
~~~

`SELECT ... FOR UPDATE` requests locks on selected rows per DBMS semantics. Another transaction attempting to update or take a conflicting lock on the same row must wait. The application still must check the updated row count and handle out-of-stock cases.

Row locks do not automatically protect a broad predicate if new rows can be inserted to match the condition. For invariants like "at least one doctor on call," locking a guard row or using Serializable may be more suitable.

## 18. Optimistic concurrency control with versions

Another pattern adds a `version` or `updated_at` column. The application reads the value along with its version, then updates conditionally:

~~~sql
UPDATE documents
SET body = 'new content',
    version = version + 1
WHERE document_id = 10
  AND version = 4;
~~~

If another transaction already updated `version` to 5, the `UPDATE` matches zero rows. The application knows the data changed and can:

- Re-read and merge changes.
- Ask the user to resolve the conflict.
- Retry if the operation can be safely recomputed.
- Return a conflict error to the client.

Optimistic concurrency suits workloads where conflicts are rare and transactions are short. It does not replace constraints or protect multi-row invariants; the version scope must match the data needing consistency.

## 19. Constraints protect invariants

Some rules should be enforced directly in the database:

- `PRIMARY KEY` prevents duplicate primary keys.
- `UNIQUE` prevents duplicate values or value combinations.
- `FOREIGN KEY` enforces valid references.
- `CHECK` enforces per-row conditions.
- `NOT NULL` prevents missing values.

Example:

~~~sql
CREATE TABLE inventory (
    product_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
~~~

Constraints protect data even when multiple clients write concurrently. However, a standard `CHECK` only validates the row being written; it cannot directly express aggregate invariants spanning multiple rows. For example, "at least one doctor on call" requires a different design such as a locked status row, isolation-aware triggers, or Serializable.

Do not enforce invariants solely in application code via separate `SELECT` then `UPDATE` calls if other transactions can modify data between the two operations.

## 20. Choosing an isolation level by requirement

There is no single best isolation level for every query. Consider the consequences of data changing between reads, contention levels, latency, and retry capability.

| Requirement | Approach to consider |
|---|---|
| Approximate reports tolerating changes between statements | Read Committed may suffice |
| Consistent reads within one transaction | Repeatable Read/snapshot, depending on DBMS |
| Updating one row based on current value | Atomic `UPDATE` or `SELECT FOR UPDATE` |
| Preventing lost updates on a single record | Atomic update or optimistic version check |
| Protecting multi-row invariants, write skew | Serializable or locking a guard resource |
| Creating unique data without duplicates | `UNIQUE` constraint plus conflict handling |
| Reading multiple tables as one snapshot | Snapshot/Repeatable Read or Serializable as required |

Choose the lowest level that still reliably protects your invariants, but do not lower isolation merely to avoid retry errors without understanding the consequences. A Serializable transaction that aborts and retries safely is far better than a fast transaction that writes corrupt data.

## 21. Retrying on serialization failures or deadlocks

At Serializable, the DBMS may abort a transaction to prevent serialization anomalies. Deadlocks can also cause a transaction to be chosen as victim. These are generally retryable errors, but the application must retry the **entire transaction**, not just the last statement.

Pseudocode:

~~~text
for attempt in 1..MAX_RETRIES:
    begin transaction at required isolation
    try:
        read required rows
        validate business rules
        apply updates
        commit
        return success
    catch serialization_failure or deadlock:
        rollback if transaction is still open
        wait with bounded backoff and jitter
        continue
    catch other error:
        rollback
        return error

return retry_exhausted
~~~

Do not blindly retry every error. Constraint violations may be business errors; permission errors or invalid input usually will not resolve on retry. If a transaction calls external APIs or sends emails before committing, retrying may duplicate side effects; use idempotency keys or a transactional outbox.

## 22. Practice: observing Read Committed and Repeatable Read

This lab uses PostgreSQL syntax as an example. Open two terminals or `psql` sessions connected to the same database. Create the test table once:

~~~sql
DROP TABLE IF EXISTS isolation_demo;

CREATE TABLE isolation_demo (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL
);

INSERT INTO isolation_demo(id, value) VALUES (1, 10);
~~~

### Testing non-repeatable reads under Read Committed

In Session A:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT value FROM isolation_demo WHERE id = 1;
~~~

The result is `10`. While Session A's transaction remains open, run Session B:

~~~sql
BEGIN;
UPDATE isolation_demo SET value = 20 WHERE id = 1;
COMMIT;
~~~

Back in Session A:

~~~sql
SELECT value FROM isolation_demo WHERE id = 1;
COMMIT;
~~~

In PostgreSQL Read Committed, the second `SELECT` can see `20` because each statement receives a fresh snapshot. This is a non-repeatable read.

### Testing consistent snapshots under Repeatable Read

Reset the data:

~~~sql
UPDATE isolation_demo SET value = 10 WHERE id = 1;
~~~

Session A:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT value FROM isolation_demo WHERE id = 1;
~~~

Session B:

~~~sql
UPDATE isolation_demo SET value = 30 WHERE id = 1;
COMMIT;
~~~

Session A reads again:

~~~sql
SELECT value FROM isolation_demo WHERE id = 1;
COMMIT;
~~~

In PostgreSQL, Session A continues seeing the snapshot value `10`. Exact Repeatable Read behavior and conflicting write outcomes depend on the DBMS; do not generalize PostgreSQL results to every DBMS.

## 23. Practice: reproducing write skew

Create the doctors table:

~~~sql
DROP TABLE IF EXISTS doctors_on_call;

CREATE TABLE doctors_on_call (
    doctor_id TEXT PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO doctors_on_call VALUES
    ('A', TRUE),
    ('B', TRUE);
~~~

In PostgreSQL, open two sessions and start both at Repeatable Read:

Session A:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'A'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Session B, before Session A commits:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'B'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Then commit both sessions:

~~~sql
COMMIT;
~~~

Because the two transactions update different rows, PostgreSQL Repeatable Read allows both to commit; the result is zero doctors on call. This is write skew under snapshot isolation.

Restore data and try Serializable:

~~~sql
UPDATE doctors_on_call SET on_call = TRUE;
~~~

Repeat the schedule with `SERIALIZABLE`.

Session A:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'A'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Session B, before Session A commits:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'B'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Commit both sessions. PostgreSQL SSI lets one transaction commit and aborts the other with a serialization failure to prevent both doctors from going off call. The aborted transaction must roll back and retry from the beginning; on reading the new snapshot, it sees only one doctor on call, `COUNT(*) > 1` no longer holds, and the `UPDATE` modifies zero rows. The application must check the updated row count to recognize the invariant prevented the change. Do not assume Transaction A or B is always the one aborted.

## 24. Checklist for analyzing concurrent transactions

When investigating a data bug, answer:

1. Where do transaction boundaries begin and end?
2. What is the actual isolation level? Is it overridden by the session or driver?
3. Do the transactions read the same row, the same predicate, or multiple related rows?
4. Is there a read-modify-write based on a stale value?
5. Is there an aggregate invariant spanning multiple rows?
6. Does the DBMS use locking, MVCC, or a combination?
7. Are `SELECT FOR UPDATE`, range locks, or constraints protecting the invariant?
8. Are there deadlocks, serialization failures, lock timeouts, or retries?
9. Do retries duplicate side effects outside the database?
10. Do metrics and logs include transaction IDs, query timings, and error codes to reconstruct schedules?

When bugs only appear under high load, collect operation schedules and commit statuses rather than looking only at final values. Two transactions can yield the same final result in one run while a different schedule exposes an anomaly.

## 25. Common misconceptions

1. **Assuming transactions are automatically fully isolated:** transactions guarantee ACID within DBMS limits, but the isolation level defines which concurrent schedules are permitted.
2. **Assuming Read Committed keeps one snapshot for the entire transaction:** many DBMSs take a new snapshot per statement at this level.
3. **Equating Repeatable Read with Serializable:** snapshot isolation can still allow write skew.
4. **Assuming a phantom is only a newly inserted row:** any change altering the result set of a predicate can create a phantom.
5. **Assuming lost updates are fully described by the three ANSI phenomena:** lost update is a distinct anomaly requiring schedule analysis and checking how the DBMS handles writes.
6. **Assuming MVCC uses no locks:** MVCC still works alongside locks and conflict-detection mechanisms.
7. **Assuming regular SELECT always locks rows:** many DBMSs allow consistent reads without blocking writers.
8. **Assuming Serializable never aborts:** the DBMS can abort transactions to preserve serializability.
9. **Assuming retrying one UPDATE statement is enough:** when a transaction is aborted, you must rerun the entire logic on a new snapshot.
10. **Assuming single-row constraints protect multi-row invariants:** standard `CHECK` constraints do not enforce aggregate conditions across multiple rows.
11. **Assuming application-layer ACK/commit replaces database transactions:** you must clarify DB commit boundaries and external side effects.

## 26. Key takeaways

Isolation levels dictate how concurrent transactions can observe each other's changes. A dirty read observes uncommitted data; a non-repeatable read sees a row change upon re-reading; a phantom read sees a predicate's matching row set change. Lost updates discard one transaction's write; read skew combines values from different snapshots; write skew can violate invariants when transactions read the same snapshot and write to different rows.

Read Uncommitted, Read Committed, Repeatable Read, and Serializable provide increasing protection under SQL definitions, though actual behavior depends on the DBMS. Locking coordinates access with locks; MVCC lets readers see snapshot-appropriate versions; many DBMSs combine both techniques. Atomic `UPDATE`, `SELECT FOR UPDATE`, version columns, `UNIQUE`/`CHECK` constraints, and Serializable are distinct tools for protecting data.

**Start from business invariants and plausible concurrent schedules, then select the isolation level along with appropriate locking or constraint mechanisms.** When the DBMS returns a serialization failure or deadlock, retry the entire transaction safely and ensure external side effects are idempotent.
