# Locking, MVCC, and Versioned Data Views

## 1. Why do databases need concurrency control?

A database management system typically serves many transactions simultaneously. One transaction may read an account balance while another updates it; one transaction edits an order while another sums inventory. If interleaved operations are uncontrolled, outcomes can depend on execution order and violate business rules.

**Concurrency control** ensures transactions can overlap while data still obeys defined consistency rules. Two common mechanism families are:

- **Locking:** a transaction requests permission to access a resource. Other transactions must wait or be rejected if their request conflicts with held locks.
- **MVCC (Multi-Version Concurrency Control):** the database maintains multiple versions of a data row. Each transaction reads the version matching its snapshot while other transactions create new versions.

The two mechanisms are not mutually exclusive. Many DBMSs combine MVCC for consistent reads with locks for write operations, locking reads, DDL, or cases needing protection of a business condition.

Distinguish three concepts:

- **Transaction:** a unit of work with start, commit, or rollback boundaries.
- **Lock:** temporary access permission on data or a data range to prevent conflicting operations.
- **Snapshot/versioned view:** a consistent view of data versions a transaction is allowed to see at a logical point in time.

This lesson explains how locks and MVCC work together, transaction isolation levels, concurrency anomalies, and how to choose appropriate mechanisms.

## 2. Anomalies when multiple transactions run concurrently

### 2.1. Lost update

Two transactions read the same value and write results computed from the old value. One update can overwrite the other.

Suppose initial balance is 1,000:

| Step | Transaction T1 | Transaction T2 |
|---|---|---|
| 1 | Read 1,000 | |
| 2 | | Read 1,000 |
| 3 | Add 100, write 1,100 | |
| 4 | | Subtract 50, write 950 |
| 5 | Commit | Commit |

The final result is 950, whereas sequential execution yields 1,050. The +100 update was lost.

Lost updates can be avoided using atomic update statements like `UPDATE account SET balance = balance + 100`, locking the row before read-modify-write, or using optimistic concurrency control with a `version` column and matching condition.

### 2.2. Dirty read

A transaction reads data written by another transaction that has not yet committed. If the writing transaction later rolls back, the reading transaction has used data that never became committed state.

Example: T1 temporarily writes balance 500; T2 reads 500 and approves a payment; T1 rolls back, restoring balance to 900. T2 acted on an uncommitted value.

### 2.3. Non-repeatable read

A transaction reads the same row twice and gets different values because another transaction committed an update between the two reads.

T1 reads a product price as 100. T2 updates the price to 120 and commits. T1 reads again and sees 120. If business logic requires a stable view throughout the transaction, this is problematic.

### 2.4. Phantom read

A transaction re-runs a conditional query and sees additional or missing rows because another transaction inserted, deleted, or modified rows affecting condition matching.

For example, T1 counts orders with status `PENDING`. Meanwhile T2 inserts a new matching order. When T1 re-runs the query, the count rises even though old rows did not change.

Phantoms involve a **set of rows matching a predicate/range**, not merely a single previously read row.

### 2.5. Read skew and write skew

- **Read skew:** a transaction reads related pieces of data at different logical times and receives an inconsistent combination. For instance, reading account A before a transfer and account B after the transfer.
- **Write skew:** two transactions read the same snapshot satisfying a business rule, then update different rows. Each transaction sees no direct write conflict, yet their combined outcome breaks the rule.

Write skew is especially important under snapshot isolation: transactions can write to distinct rows and still break an invariant spanning multiple rows.

## 3. What is a lock?

### 3.1. Purpose of locks

Locks coordinate transactions when they access the same data or data range. If two requests are compatible, they can coexist. If they conflict, one transaction must wait, abort, or receive an error per DBMS policy.

Locks can be applied at multiple granularities:

- **Row lock:** locks a single row.
- **Page lock:** locks a page containing multiple rows.
- **Table lock:** locks an entire table.
- **Range/predicate lock:** protects a key range or set of rows defined by a condition.
- **Metadata/schema lock:** protects table structure or metadata during DDL execution.

Not every DBMS implements all lock types identically. Naming and lock scope depend on the engine.

### 3.2. Shared locks and exclusive locks

Two basic conceptual modes:

- **Shared lock (S):** allows multiple transactions to read concurrently under a locking protocol.
- **Exclusive lock (X):** reserves exclusive write access; typically conflicts with both S and other X locks on the same resource.

Simple compatibility matrix:

| Held lock | S requested | X requested |
|---|---:|---:|
| None | Granted | Granted |
| S | Granted | Wait/conflict |
| X | Wait/conflict | Wait/conflict |

Some DBMSs add update locks, key-share locks, or other modes. The table above shows the basic S/X model.

### 3.3. Intention locks

When a DBMS supports multi-granularity locking, a transaction may lock a few rows while the system still needs to know finer-grained locks exist beneath a table. **Intention locks** signal intent to acquire locks at a lower level.

Commonly described modes include:

- **IS (Intention Shared):** intent to acquire read locks at a lower level.
- **IX (Intention Exclusive):** intent to acquire write locks at a lower level.
- **SIX (Shared with Intention Exclusive):** read lock at the current level plus intent to acquire write locks at a lower level.

Intention locks let the DBMS check conflicts between table-level and row-level locks without scanning every row.

### 3.4. Read and write locks in practice

A normal read query may not need to hold shared locks long if the engine uses MVCC. By contrast, `SELECT ... FOR UPDATE` usually requests row locks to protect a read-modify-write sequence.

An `UPDATE` statement typically acquires appropriate locks on modified rows. If another transaction holds a conflicting lock, the statement may wait. Wait durations, timeouts, and deadlock errors are handled according to DBMS configuration.

## 4. Lock scope and granularity

### 4.1. Fine-grained and coarse-grained locks

**Fine-grained locking** locks small scopes such as individual rows. Multiple transactions can operate on distinct rows concurrently.

**Coarse-grained locking** locks large scopes such as pages or tables. This reduces the overhead of managing thousands of small locks, but causes unrelated transactions to wait on each other.

| Granularity | Advantage | Trade-off |
|---|---|---|
| Row | High concurrency when transactions touch different rows | Manages many lock entries, higher overhead |
| Page | Balances lock count and conflict scope | Unrelated rows on the same page can block each other |
| Table | Simple to manage, suits broad operations | Sharp drop in concurrency |
| Predicate/range | Protects query conditions or key ranges | May lock rows/gaps not directly modified |

### 4.2. Lock escalation

Some DBMSs promote many small locks into a larger lock when lock counts rise or lock manager memory comes under pressure. This process is called **lock escalation**.

For example, thousands of row locks may be replaced by a table lock. This cuts management overhead but can block other transactions more broadly.

Lock escalation depends on the engine and configuration; do not assume every database performs it automatically.

### 4.3. Predicate locks, gap locks, and next-key locks

A range query needs to protect the set of matching rows, including rows that do not yet exist. Implementations vary:

- **Predicate lock:** logically locks a predicate or result range.
- **Gap lock:** locks the gap between index keys to prevent inserts into that range.
- **Next-key lock:** combines a record lock with the gap preceding that record in some engines.

These mechanisms help prevent phantoms or range conflicts, though they can cause nearby inserts/updates to wait. Exact behavior depends on isolation level, indexes, and engine.

## 5. Two-Phase Locking (2PL)

### 5.1. Two phases

Two-Phase Locking is a concurrency control protocol in which a transaction has two phases:

1. **Growing phase:** the transaction acquires locks and does not release any held locks.
2. **Shrinking phase:** the transaction releases locks and acquires no new locks.

This rule guarantees conflict serializability in models applying 2PL.

### 5.2. Strict 2PL

In **Strict 2PL**, write locks (and in rigorous 2PL, all locks) are held until the transaction commits or rolls back. Holding locks longer lowers concurrency but simplifies handling uncommitted data and prevents cascading aborts.

Many relational DBMSs use locking protocol variants suited to their engines. Do not assume every query follows pure textbook 2PL; MVCC and other mechanisms often participate alongside locks.

### 5.3. Explicit row locking example

The following statements illustrate reading a row for update within the same transaction:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 42
FOR UPDATE;

UPDATE account
SET balance = balance - 100
WHERE account_id = 42;

COMMIT;
~~~

`FOR UPDATE` generally locks matching rows so other transactions cannot modify them in conflicting ways before the transaction finishes. Exact syntax and semantics vary across DBMSs.

Do not hold transactions open while waiting for user input or executing slow network calls. Long lock hold times increase lock waits and deadlock risks.

## 6. Deadlocks and handling

### 6.1. What is a deadlock?

A deadlock occurs when transactions wait on each other in a cycle, preventing any of them from proceeding without intervention.

Example:

| Time | T1 | T2 |
|---|---|---|
| 1 | Locks row A | |
| 2 | | Locks row B |
| 3 | Requests lock on B, waits for T2 | |
| 4 | | Requests lock on A, waits for T1 |

T1 holds A and waits for B; T2 holds B and waits for A. Both transactions form a wait cycle.

### 6.2. Wait-for graph

A DBMS can represent wait relationships using a **wait-for graph**:

- Each node is a transaction.
- An edge T1 → T2 means T1 is waiting for a resource held by T2.
- A cycle in the graph indicates a deadlock under that locking model.

Example:

    T1 ---- waits for ----> T2
     ^                       |
     |                       |
     +------ waits for ------+

When a deadlock is detected, the database typically picks a victim transaction, rolls it back to release locks, and lets the remaining transaction proceed. Victim selection depends on the engine and rollback cost.

### 6.3. Preventing deadlocks

Ways to reduce risk:

- Acquire locks in the same global order everywhere, such as always locking lower account IDs first.
- Keep transactions short.
- Lock only the rows needed.
- Create appropriate indexes so queries do not scan and lock unexpectedly large ranges.
- Avoid waiting on external I/O while holding locks.
- Use lock wait timeouts per policy.
- Design bounded retries for deadlock or serialization failures.

You cannot rely solely on "having a deadlock detector." Applications still must handle rolled-back transactions and rerun the entire unit of work when safe to retry.

### 6.4. Retrying properly

If the database returns a deadlock error, the victim transaction has already been rolled back or cannot continue. The application should:

1. Recognize retryable error codes.
2. Roll back and release application-side resources.
3. Wait a short randomized duration (backoff).
4. Open a new transaction and rerun the entire operation.
5. Limit the number of retries.
6. Ensure external side effects are idempotent or executed after commit.

Do not rerun only the final SQL statement if earlier steps of the transaction were rolled back.

## 7. MVCC: multiple versions of the same row

### 7.1. Core idea

**Multi-Version Concurrency Control (MVCC)** allows the database to retain multiple versions of a row rather than overwriting the old version immediately in a way that blocks all readers behind writers.

When a transaction updates a row, the engine creates or maintains a new version. Reading transactions select the version appropriate for their snapshot and visibility rules.

For example, a row might have versions:

| Version | Value | Valid from | Valid until |
|---|---|---|---|
| V1 | `balance = 1000` | Before T1 | When T1 commits new version |
| V2 | `balance = 900` | When T1 commits | When T2 commits new version |
| V3 | `balance = 950` | When T2 commits | Current |

A transaction with an older snapshot can continue reading V1, while transactions starting later read V2 or V3 depending on commit status and visibility.

This table illustrates the version-interval concept. Real engines may store transaction IDs, commit sequence numbers, undo records, or other metadata instead of two explicit timestamps.

### 7.2. Snapshots and visibility rules

A **snapshot/read view** determines which transactions or versions are considered committed and visible at the snapshot's logical point in time.

Visibility rules typically evaluate:

- Which transaction created the version.
- Whether the creating transaction has committed.
- When the reading transaction began its snapshot.
- Whether the version was superseded before or after the snapshot.
- Changes made by the reading transaction itself.

A transaction usually sees its own changes per engine rules, while not seeing uncommitted changes of other transactions in isolation modes that exclude dirty reads.

A snapshot is not simply a physical copy of the entire database. It is a logical view constructed from version metadata and transaction states.

### 7.3. MVCC reduces blocking between readers and writers

In many MVCC engines, a consistent read can read an older version while a writer creates a new version. Readers do not need to wait for writers to commit just to read a value consistent with their snapshot.

This improves concurrency for read-heavy workloads. However:

- Two writers modifying the same row can still conflict.
- Locking reads like `SELECT ... FOR UPDATE` may still wait.
- DDL and metadata operations may require locks.
- Transactions can still hit serialization failures or deadlocks.
- MVCC does not automatically enforce business invariants spanning multiple rows.

MVCC reduces certain types of blocking; it does not turn a database into a lock-free system.

## 8. Storing and reclaiming old versions

### 8.1. Version chains and undo logs

Engines store version history in different ways:

- **Tuple versioning:** creates new tuple/row versions and retains old versions while active snapshots need them.
- **Undo logs:** stores enough information to reconstruct prior row versions before updates.
- **Hybrid:** uses the current record plus undo history to serve consistent reads.

Conceptual example:

    Current row: balance = 950
          |
          v
    Previous version: balance = 900
          |
          v
    Older version: balance = 1000

A reader with an older snapshot can follow the version history to obtain the matching value. This is a logical diagram; exact storage layout depends on the engine.

### 8.2. Garbage collection and vacuuming

Old versions can only be removed once no transaction or snapshot needs to see them. The engine must determine when it is safe to reclaim version history.

In various systems, this process is called vacuum, purge, or garbage collection. Retaining too many old versions can cause:

- Table/index bloat or growing undo history.
- Increased disk space and I/O consumption.
- Higher scan costs.
- Slower cleanup passes.
- Increased latency for backups, replication, or recovery depending on the engine.

### 8.3. Long-running transactions

A transaction kept open too long can pin an old snapshot. Even if the application is not actively querying data, the old snapshot can prevent the engine from reclaiming versions that the transaction might still need.

Common causes:

- Opening a transaction before calling an external API and waiting a long time.
- A multi-hour report using a single consistent snapshot.
- A connection pool holding a transaction in an `idle-in-transaction` state.
- A consumer forgetting to commit or roll back after error handling.

Monitor transaction age, idle-in-transaction sessions, version/undo history size, and cleanup activity. Close transactions immediately once the unit of work finishes.

## 9. Snapshot isolation and transaction isolation levels

### 9.1. Isolation levels

An isolation level describes how strongly a transaction is isolated from concurrent changes by other transactions. SQL defines standard levels:

- Read Uncommitted.
- Read Committed.
- Repeatable Read.
- Serializable.

An isolation level name does not guarantee identical implementations or exact behaviors across all engines. Read your DBMS documentation and test critical anomalies under realistic workloads.

### 9.2. Read Uncommitted

Read Uncommitted permits reading uncommitted data in the SQL model. It is the weakest level and can allow dirty reads.

Some MVCC engines do not actually allow dirty reads even when this level is requested; they may behave identically to Read Committed. Do not rely on isolation level names without checking engine semantics.

### 9.3. Read Committed

Read Committed ensures a transaction only reads committed data. In many systems, each statement gets its own snapshot at statement start.

Because snapshots advance between statements, the same transaction can re-read a row and see a newly committed value, meaning non-repeatable reads can still occur. Range queries can also see new rows in subsequent statements.

### 9.4. Repeatable Read

Repeatable Read generally aims to provide a stable view across repeated reads within a transaction. In MVCC engines, this typically relies on a transaction-level snapshot.

However, phantom and write skew semantics vary across DBMSs. Some engines use range/predicate locks; some provide snapshot isolation that still allows write skew. Distinguish SQL isolation level names from specific snapshot isolation models.

### 9.5. Serializable

Serializable aims for results equivalent to some serial ordering of transactions, as though each transaction ran one after another.

Engines can achieve this using locks, predicate locking, Serializable Snapshot Isolation (SSI), or other mechanisms. A transaction may be aborted with a serialization failure if the system cannot prove the schedule is safe.

Applications must implement full-transaction retry logic for recoverable serialization errors.

### 9.6. Anomaly summary table

The table below shows conceptual tendencies under the SQL standard; actual guarantees must be verified per engine:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| Read Uncommitted | Possible | Possible | Possible |
| Read Committed | No | Possible | Possible |
| Repeatable Read | No | No per standard goal | Possible per standard; engines may be stronger |
| Serializable | No | No | No per serializability goal |

This table does not list every anomaly such as lost update, read skew, or write skew. An engine may prevent an anomaly via its own mechanisms even when the minimal SQL model for an isolation level does not require it.

## 10. Snapshot isolation and write skew

### 10.1. Multi-row business rule example

Suppose an on-call room has two doctors, A and B. The rule is that at least one doctor must always be on call. Both transactions start from a snapshot where both A and B are on call.

- T1 reads A=on, B=on, then updates A=off.
- T2 reads A=on, B=on, then updates B=off.
- The two transactions write to two different rows.
- If the system only checks write conflicts per row, both can commit.

The result is A=off and B=off, violating the invariant "at least one on call."

### 10.2. Why does MVCC not automatically prevent write skew?

Snapshots give each transaction a consistent read view. However, two transactions can read the same condition and write to different rows. There is no direct write-write conflict on the same row for a simple engine check to flag.

This is the difference between **snapshot consistency** and **serializability**. A snapshot can be consistent while the overall execution schedule is not equivalent to any valid serial order.

### 10.3. How to handle it

Options include:

- Use Serializable isolation and handle serialization failures with retries.
- Lock a representative/guard row before checking the invariant.
- Use engine-appropriate range/predicate locks.
- Express the invariant as a constraint enforceable atomically by the database, if the data model permits.

Do not lock only the rows to be updated if the invariant depends on a broader set of data the transaction read.

## 11. Locking reads and consistent reads

### 11.1. Consistent reads

A consistent read queries data against a snapshot, typically without requiring write locks on read rows. Readers observe committed versions matching their read view.

Example:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 42;

-- Process data according to the snapshot used by the transaction.

COMMIT;
~~~

The snapshot is chosen according to isolation level and engine. Under Read Committed, two statements can use different snapshots; under transaction-level snapshots, statements share a single read view.

### 11.2. Locking reads

A locking read acquires locks on selected rows or ranges, typically used when the read result drives a subsequent update.

~~~sql
BEGIN;

SELECT inventory_count
FROM product
WHERE product_id = 7
FOR UPDATE;

UPDATE product
SET inventory_count = inventory_count - 1
WHERE product_id = 7
  AND inventory_count > 0;

COMMIT;
~~~

This example illustrates a read-modify-write sequence. The application still must verify the updated row count to know whether deducting stock succeeded. If a simpler atomic operation works, place the condition directly in a single `UPDATE` and inspect affected rows.

### 11.3. NOWAIT and SKIP LOCKED

Some engines support options:

- **NOWAIT:** if a row needing a lock is held by another transaction, return an error immediately instead of waiting.
- **SKIP LOCKED:** skip rows currently locked and continue fetching other rows.

For instance, `SKIP LOCKED` can be helpful when multiple workers pull jobs from a queue table. However, it does not guarantee strict FIFO order; a locked row may be skipped repeatedly. You still need retry handling, visibility timeouts, or stale-item monitoring.

Exact syntax and semantics depend on the DBMS.

## 12. Optimistic concurrency control

### 12.1. Idea

Optimistic concurrency control assumes conflicts are infrequent. Instead of holding locks while a user edits data, the application reads a version, computes updates, and writes only if the version has not changed.

A table can include a `version` column incremented on every update:

~~~sql
UPDATE document
SET body = 'New content',
    version = version + 1
WHERE document_id = 10
  AND version = 7;
~~~

If affected rows equal 1, the update succeeded against the expected version. If 0, the data changed or the record does not exist; the application must reload, merge, or report a conflict.

### 12.2. Comparing pessimistic and optimistic approaches

| Approach | Pessimistic locking | Optimistic concurrency |
|---|---|---|
| Assumption | Conflicts are likely; lock upfront | Conflicts are rare; check at write time |
| Mechanism | Acquire locks before read-modify-write | Use version/timestamp or compare-and-swap |
| On conflict | Other transactions wait or fail | An update fails and must be retried/resolved |
| Good fit | High-contention resources, short operations | Many reads, rare conflicting writes |
| Risks | Lock waits, deadlocks | Repeated retries/conflicts, overwrites if version check omitted |

Optimistic concurrency does not mean avoiding transactions or having zero locks in the database layer. The `UPDATE` statement still executes atomically and follows the engine's locking rules.

## 13. MVCC and locks cooperating within a transaction

An MVCC engine may use snapshots for ordinary reads while still using locks for:

- Two transactions updating the same row.
- `SELECT ... FOR UPDATE` or equivalent locking reads.
- Enforcing unique constraints or foreign keys.
- DDL operations and metadata changes.
- Predicate/range locking for stronger isolation.
- Coordinating internal storage engine structures.

A transaction can simultaneously read old versions via its snapshot and request locks to update the current version. When the current version was already modified by another transaction, the engine applies its specific rule: wait, re-read, error, or abort the transaction.

Therefore, when analyzing performance, measure both lock waits and version-history management overhead. Looking only at row lock counts does not capture the full cost of MVCC.

## 14. Practical scenario: transferring money between two accounts

Suppose we transfer 100 from account A to B. The rules are that total balance must be conserved and the source account must not go negative.

A transaction needs to:

1. Start a transaction.
2. Lock both rows in consistent ID order to reduce deadlock risk.
3. Check A's balance.
4. Check business conditions.
5. Debit 100 from A and credit 100 to B.
6. Commit both changes together.

Conceptual SQL example:

~~~sql
BEGIN;

SELECT account_id, balance
FROM account
WHERE account_id IN (10, 20)
ORDER BY account_id
FOR UPDATE;

-- Application checks the source account's balance.

UPDATE account
SET balance = balance - 100
WHERE account_id = 10
  AND balance >= 100;

-- Verify exactly one row was updated.

UPDATE account
SET balance = balance + 100
WHERE account_id = 20;

COMMIT;
~~~

This example assumes account 10 is source, account 20 is destination, and the application checks updated row counts. In production, handle missing destination accounts, mid-flow errors, deadlock retries, idempotency for transfer requests, and audit trails. If any step fails, roll back the entire transaction so a debit never occurs without its matching credit.

## 15. Observing locks and MVCC in operations

### 15.1. Locking metrics

Monitor:

- Number of transactions waiting for locks.
- Lock wait time and lock timeouts.
- Deadlock counts and victim transactions.
- Transaction age and lock hold duration.
- Top queries or code paths frequently causing contention.
- Locked row counts and contention levels by table/index.

Prolonged lock waits can result from transactions forgetting to commit, queries scanning wide ranges, missing indexes, or DDL operations. Locate the blocking transaction and the statement holding the lock.

### 15.2. MVCC metrics

Monitor per engine:

- Count of retained old versions/undo records.
- Age of the oldest snapshot or active transaction.
- Table/index bloat.
- Vacuum/purge/garbage collection rate.
- Transaction log size and cleanup pace.
- Serialization failure or transaction retry rate.

If version history grows continuously, check for long-running transactions, replica lag, or lagging cleanup. Never manually delete internal engine files to reclaim space.

### 15.3. Workflow for investigating a slow query

1. Determine whether the query is slow due to CPU/I/O or waiting on locks.
2. If waiting on locks, identify the blocker and lock-holding transaction.
3. Check whether a transaction stayed open too long or waited on non-DB work.
4. Inspect the execution plan and indexes to detect large range scans.
5. Check the isolation level and read type (consistent vs. locking).
6. If MVCC-related, check snapshot age and cleanup pressure.
7. Fix the transaction/query/index or retry policy, then re-measure.

## 16. Common misconceptions

**"MVCC means no locks."** No. MVCC reduces certain reader-writer conflicts, yet writers, locking reads, DDL, and constraints can still require locks.

**"Every transaction always sees data as of BEGIN."** Not necessarily. Read Committed usually takes a snapshot per statement; snapshot selection depends on isolation level and engine.

**"Repeatable Read is always equivalent to Serializable."** No. Snapshot isolation can still allow write skew or other anomalies; Serializable must ensure schedules equivalent to serial execution.

**"Regular SELECT always locks rows."** No. In MVCC engines, consistent reads usually use snapshots without holding write locks on read rows.

**"Table locks are always safer and faster."** Coarse locks can lower management overhead but reduce concurrency and increase wait times.

**"Deadlock detectors prevent transactions from failing."** Detectors usually pick a victim and roll back one transaction. Applications still must handle errors and retry properly.

**"A snapshot is a physical copy of the entire database."** No. A snapshot is a visibility rule over row versions and transaction states.

**"Adding a version column solves all conflicts."** No. Version columns detect competing updates on one record; multi-row invariants may still need transactions, locks, or Serializable.

**"Short transactions are purely a performance optimization."** Short transactions also reduce lock hold times, snapshot ages, and old-version retention overhead.

## 17. Principles for designing safe transactions

When designing a concurrent write flow:

1. Define business invariants that must hold even when multiple transactions run concurrently.
2. Choose an isolation level based on anomalies to prevent and engine semantics.
3. Use atomic update statements whenever possible.
4. If read-modify-write is required, use locking reads or optimistic version checks.
5. Acquire locks in a consistent order and keep transactions short.
6. Handle deadlocks, lock timeouts, and serialization failures with bounded retries.
7. Avoid calling external services while holding locks whenever possible.
8. Monitor transaction age, lock waits, and version cleanup.
9. Test with concurrent transactions, not just sequential tests.
10. Ensure external side effects are idempotent or triggered only after commit.

No single isolation level or locking primitive fits every business operation. Start from invariants, data models, and plausible conflict patterns, pick a sufficient mechanism, and verify under concurrent testing.

## 18. Connection to computer system foundations

Locking and MVCC connect directly to multiple system layers:

- **Memory and storage:** version history, undo logs, pages, indexes, and caches determine read/write cost.
- **Concurrency:** lock managers, wait-for graphs, schedulers, and transaction lifecycles coordinate concurrent transactions.
- **Operating system:** threads can block waiting on locks; context switches and I/O waits affect latency.
- **Data consistency:** ACID, isolation levels, snapshots, and serializability define observable outcomes.
- **Networking and distributed systems:** replication lag, transaction coordinators, and retries alter data visibility across nodes.
- **Reliability:** commit/rollback, write-ahead logs, recovery, and idempotency preserve state after errors.

When inspecting a query or debugging a slow transaction, ask: which version is the transaction reading, which locks does it hold or wait on, how long is its snapshot retained, and which invariant needs protection? These four questions distinguish contention, visibility, version cleanup, and business logic issues.
