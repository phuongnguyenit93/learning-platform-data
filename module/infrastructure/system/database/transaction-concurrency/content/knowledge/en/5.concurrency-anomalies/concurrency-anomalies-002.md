# Dirty Write: Overwriting Unconfirmed Changes

In an environment with multiple concurrent transactions, multiple transactions may attempt to modify the same data row simultaneously. A serious problem arises when one transaction overwrites a value that another transaction just wrote but has **not yet committed or rolled back**. This phenomenon is called a **dirty write**.

A dirty write makes the outcome of one transaction dependent on the unconfirmed state of another transaction. If the earlier writing transaction rolls back, the DBMS must handle the sequence of changes so that it does not mistakenly erase valid data from the remaining transaction. For this reason, mainstream relational database management systems coordinate competing writers using locks or equivalent mechanisms, preventing one transaction from overwriting another transaction's uncommitted changes.

## 1. Definition and Transaction Schedule

A dirty write occurs when transaction T2 writes to the same data item X after T1 has written X, but before T1 finishes with a commit or rollback. The focus is on the **confirmation state of the previous write**, not merely the fact that two transactions update the same row.

Suppose an account's initial balance is 1,000:

~~~text
Time          T1                              T2
----------------------------------------------------------------
1             BEGIN
2             UPDATE balance = 1100
              (not yet COMMITted)
3                                             BEGIN
4                                             UPDATE balance = 900
                                              (overwrites T1's change)
5             ROLLBACK
6                                             COMMIT
~~~

At time 4, T2 writes to data created by T1 that has not yet been confirmed. This is a dirty write in this hypothetical schedule. Common relational DBMSs block or delay the write operation at that moment.

In transaction schedule notation, the critical part can be represented as follows:

~~~text
W1(X) ... W2(X) ... C2 ... A1
~~~

- W1(X): T1 writes item X.
- W2(X): T2 writes X after T1's uncommitted write.
- C2: T2 commits.
- A1: T1 aborts or rolls back.

This order shows that T2 wrote before T1 finished. If T1 rolls back, the database faces a hard-to-handle dependency: restoring X to its pre-T1 state could erase T2's result; keeping T2's result could leave it still based on an unconfirmed change.

## 2. Why Are Dirty Writes Dangerous?

### Rollback Can Corrupt Other Changes

Suppose X is initially 10, T1 writes X = 20, and then T2 writes X = 30 before T1 commits. If T1 rolls back and the database naively restores X to 10, T2's write of 30 is also erased. If the database keeps X at 30, T2 may still have been based on an unconfirmed state. Handling this properly requires tracking dependencies and ownership of every change.

~~~text
Initial X = 10
T1: W(X = 20)       -- uncommitted
T2: W(X = 30)       -- overwrites T1's change
T1: ROLLBACK
~~~

### One Transaction Depends on an Unconfirmed State

T2 may compute its result from the value T1 just wrote. If T1 rolls back, T2's basis disappears. T2 may have to roll back or re-run. This relationship creates a schedule dependent on unconfirmed data and weakens isolation.

### Recovery Becomes Complex

Recovery must know which changes belong to which transaction, which transactions committed, which aborted, and in what order to undo or redo. Preventing dirty writes reduces this kind of dependency: a writer only proceeds after the previous writer has finished and its state is clear.

## 3. Distinguishing Dirty Write, Dirty Read, and Lost Update

These three concepts are easily confused because all involve contention, yet they describe different read/write relationships.

| Phenomenon | Relationship That Occurs | Description |
| --- | --- | --- |
| **Dirty read** | T2 reads data written by T1 that is not yet committed | T1 rolling back means the value T2 read was never confirmed. |
| **Dirty write** | T2 overwrites data written by T1 that is not yet committed | T2 modifies the same item while T1's write is still in progress. |
| **Lost update** | A subsequent valid write loses the result of another update | T2 may write based on a stale read after T1 has already committed. |

### Dirty read

~~~text
Initial X = 10
T1: UPDATE X = 20       -- uncommitted
T2: SELECT X            -- reads 20
T1: ROLLBACK            -- X returns to 10
T2: continues computing from value 20
~~~

T2 only reads the uncommitted value; it does not need to write X for a dirty read to occur.

### Lost update

~~~text
Initial X = 10
T1: SELECT X -> 10
T2: SELECT X -> 10
T1: UPDATE X = 11
T1: COMMIT
T2: UPDATE X = 12
T2: COMMIT
~~~

If T2's business logic is to add 2, the desired result when both updates apply might be 13. Writing the pre-computed value 12 loses T1's increment. However, T2 writes after T1 has committed, so this is not a dirty write.

### Dirty write

~~~text
Initial X = 10
T1: UPDATE X = 20       -- uncommitted
T2: UPDATE X = 30       -- overwrites T1's uncommitted change
T1: ROLLBACK
~~~

The distinguishing point is that T1 has not yet finished when T2 writes. Ask: did the second transaction read an uncommitted value, write over an uncommitted value, or write after commit based on stale data? These three cases point to dirty read, dirty write, and lost update.

## 4. Transaction Schedules and How to Identify Them

A dirty write involves two write operations on the same item X, where the earlier writing transaction has not yet committed at the moment the later writing transaction performs its operation.

~~~mermaid
sequenceDiagram
    participant DB as Database
    participant T1 as Transaction T1
    participant T2 as Transaction T2
    T1->>DB: BEGIN
    T1->>DB: W1(X): X = 20
    Note over DB: T1's change is uncommitted
    T2->>DB: BEGIN
    T2->>DB: W2(X): X = 30
    Note over DB: If allowed, this is a dirty write
    T1->>DB: ROLLBACK
    T2->>DB: COMMIT
~~~

In a system with safe write coordination, at the moment T2 requests to write X, the database sees that X is being modified by T1. T2 must wait, or be terminated according to the engine's timeout/deadlock/conflict policy.

~~~mermaid
sequenceDiagram
    participant DB as Database
    participant T1 as Transaction T1
    participant T2 as Transaction T2
    T1->>DB: UPDATE X = 20
    DB-->>T1: Acquire write lock on X
    T2->>DB: UPDATE X = 30
    DB-->>T2: Wait for T1's lock
    T1->>DB: ROLLBACK
    DB-->>T2: Lock is released
    T2->>DB: Write on current state
    T2->>DB: COMMIT
~~~

The second schedule illustrates the principle: do not allow two transactions to overwrite each other while one write is still unconfirmed. If T1 rolls back, T2 continues on the restored state; if T1 commits, T2 continues after the committed state.

## 5. Mechanisms to Prevent Dirty Writes

### Write Locks

When a transaction modifies a row, the DBMS typically places an appropriate exclusive write lock. Another transaction wanting to modify the same row must wait for the lock to be released or terminate with an error. Locks are managed by the database, so they coordinate multiple threads, processes, application servers, and tools connecting concurrently.

~~~text
T1: UPDATE account ... WHERE id = 1
    -> holds write lock on row id = 1
T2: UPDATE account ... WHERE id = 1
    -> waits for T1 to COMMIT or ROLLBACK
T1: ROLLBACK
    -> lock is released; T1's state is undone
T2: proceeds on current state
~~~

Locks are released when the transaction ends according to the DBMS mechanism. Whether T2 waits or is aborted also depends on timeouts, deadlock detection, and isolation.

### MVCC Does Not Eliminate Writer Coordination

MVCC (*Multi-Version Concurrency Control*) allows multiple versions of data to coexist so readers can see the version matching their snapshot. However, MVCC **does not mean every writer is allowed to overwrite another writer's uncommitted version**.

Distinguish four cases:

- **Reading an older committed version:** may be allowed by MVCC to reduce reader/writer contention.
- **Reading a newer uncommitted version:** is a dirty read; standard isolation levels prevent this behavior.
- **Writing over another writer's uncommitted change:** is a dirty write; the DBMS coordinates to prevent it.
- **Writing after the previous writer commits:** may be valid, but still requires handling lost updates or logical conflicts.

Knowing only that a database uses MVCC is not enough to infer locking details. You need to understand how the engine handles update conflicts, row locks, and serialization.

## 6. SQL Example: Two Sessions Updating the Same Account

Suppose there is an accounts table:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance BIGINT NOT NULL
);

INSERT INTO accounts (id, balance) VALUES (1, 1000);
~~~

Session A begins and does not commit yet:

~~~sql
-- Session A
BEGIN;
UPDATE accounts
SET balance = 1100
WHERE id = 1;
-- Keep transaction open, not yet COMMITted.
~~~

While A is still open, Session B runs:

~~~sql
-- Session B
BEGIN;
UPDATE accounts
SET balance = 900
WHERE id = 1;
-- PostgreSQL and engines using row-level write locking
-- coordinate so that B waits instead of overwriting A's uncommitted change.
~~~

If A rolls back:

~~~sql
-- Session A
ROLLBACK;
~~~

B can proceed on the post-rollback state. If A commits, B proceeds after the committed state; the update predicate may be re-evaluated according to the engine's and isolation level's semantics. Observe the actual result rather than assuming all DBMSs return the exact same outcome.

~~~sql
SELECT balance FROM accounts WHERE id = 1;
~~~

This example illustrates how dirty writes are prevented. Observing that B is blocked is a sign that write coordination is working, not proof that a dirty write occurred.

## 7. Relation to Isolation Levels

| Isolation Level per SQL Model | Dirty Read | Dirty Write in Common Relational DBMSs | Notes |
| --- | --- | --- | --- |
| **READ UNCOMMITTED** | May be allowed by the model; an engine may implement something stronger | Still prevented | Do not infer that dirty writes are accepted just because dirty reads are relaxed. |
| **READ COMMITTED** | No | Prevented | Statements typically read committed data according to engine semantics. |
| **REPEATABLE READ** | No | Prevented | Phantoms and write skew vary by DBMS. |
| **SERIALIZABLE** | No | Prevented | Aims for equivalence to a serial order; may abort transactions requiring retry. |

Dirty writes are not something an application can arbitrarily toggle on or off by lowering isolation. Engines still need to coordinate writers to protect transaction state and rollback capability.

PostgreSQL accepts the `READ UNCOMMITTED` syntax but executes it as `READ COMMITTED`; therefore, dirty reads do not occur at that level. PostgreSQL also coordinates concurrent writes on the same row, so dirty writes are prevented across standard isolation levels.

Do not extrapolate PostgreSQL behavior to MySQL/InnoDB, SQL Server, or Oracle solely from the isolation level name. Each engine has its own locking, MVCC, and error-reporting model.

## 8. Dirty Write, Rollback, and Recovery

A foundational reason to prevent dirty writes is to keep one transaction's rollback from destroying another transaction's result.

~~~text
T1 writes X = 20
T2 wants to write X = 30
T1 rolls back
T2 proceeds on the restored state
~~~

When T2 is only allowed to write after T1 rolls back, the database can restore X to its pre-T1 value and then let T2 execute. If T1 commits, T2 executes after the newly confirmed state. The later transaction does not have to rely on an unacknowledged change.

WAL/redo logs, undo logs, and recovery support crash recovery, but they **do not replace concurrency control**. Logs record recovery information; locks and transaction management determine which writer is allowed to modify data and when.

If an engine allowed uncommitted overwrites, recovery would have to track the value before T1, T1's change, T2's change, dependency relationships, and commit/abort statuses. That is a much more complex history. Preventing dirty writes greatly reduces this type of dependency.

Crucially, recovery does not automatically fix an incorrect business decision that was already committed. If a transaction validated a wrong balance, the log will help recover that exact committed state. Invariants and concurrency coordination must be designed directly into the write path.

## 9. What Should Applications Do When Writers Compete?

Do not use in-memory locks within a single Java process as the sole barrier. A local lock only coordinates threads inside that process; it does not protect against other instances, batch jobs, or other applications connecting to the database.

### Conditional Updates

For example, when deducting inventory, combine the check and update into a single statement:

~~~sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE sku = :sku
  AND quantity >= :requested
RETURNING quantity;
~~~

The application checks the number of returned rows. One row means the update succeeded; zero rows means either the condition was not met or the SKU was not found. `CHECK (quantity >= 0)` can be added as a data safeguard layer. This mechanism does not allow a writer to overwrite uncommitted changes; the database still coordinates locks.

### Optimistic Concurrency Control

With a version column:

~~~sql
UPDATE documents
SET content = :new_content,
    version = version + 1
WHERE id = :id
  AND version = :version_read;
~~~

If two clients both read version 5, only one update can succeed with the condition `version = 5`. The other updates 0 rows and must report a conflict, re-read, or merge changes. Version checks primarily detect updates based on a stale read; they are not a mechanism that allows dirty writes.

### Lock in a Consistent Order

When updating multiple rows, two transactions may acquire locks in opposite orders and cause a deadlock. Standardizing the lock order, such as ascending by ID, helps reduce this risk. Even so, the application must still handle deadlocks because many other lock paths and resources exist.

### Bounded Retries

If a write is blocked for too long, or a timeout or deadlock causes a transaction to fail, the application must roll back and decide whether to retry or report an error. Retries need a bounded count, appropriate backoff, and idempotency for side effects. Do not retry infinitely, and do not assume every write failure can be safely re-run.

## 10. Common Misconceptions

- **"READ UNCOMMITTED allows dirty writes."** That cannot be inferred. READ UNCOMMITTED refers to reading uncommitted data under the isolation model; mainstream relational engines still prevent writers from overwriting another writer's uncommitted changes.
- **"Dirty write and dirty read are the same."** A dirty read is reading uncommitted data; a dirty write is writing over uncommitted data.
- **"Two UPDATE statements on the same row are always a dirty write."** Incorrect. If the second transaction writes after the first commits or rolls back, those are sequential writes. Lost updates or business logic bugs may still occur, but it is not a dirty write.
- **"MVCC means no locks are needed."** Incorrect. MVCC reduces certain read/write conflicts, but writers modifying the same row still need to be coordinated.
- **"Having WAL makes dirty writes impossible."** WAL supports recovery and durability. Preventing overwrites of uncommitted changes belongs to concurrency control.
- **"Rolling back one transaction always restores the entire database to before that transaction started."** Rollback only undoes changes belonging to that transaction; it must not erase valid changes from other committed transactions.
- **"Application locks are enough."** Local locks do not coordinate across processes. The database is the shared synchronization point for durable data.

## 11. Reading Transaction Schedules to Identify Dirty Writes

When examining traces or transaction schedule exercises, follow this sequence:

1. Identify which transaction writes item X and its commit/abort time.
2. Find the subsequent write operation on the same X.
3. Check whether the earlier writing transaction committed or rolled back before the later write.
4. If the later write occurs while the earlier write is still unfinished, that is a sign of a dirty write in the schedule.
5. Next, check whether the later writing transaction commits before the earlier transaction aborts, and which changes a rollback would affect.
6. Cross-reference with the DBMS's locking/isolation mechanism to know whether the schedule is blocked, aborted, or permitted.

| Schedule | Conclusion |
| --- | --- |
| W1(X), C1, W2(X), C2 | No dirty write; T2 writes after T1 commits. |
| W1(X), W2(X), A1 | T2 writes while T1 is not finished: dirty write in the schedule model. |
| W1(X), R2(X), A1 | T2 reads an uncommitted value: dirty read. |
| R1(X), R2(X), W1(X), C1, W2(X), C2 | Possible lost update if W2 is based on the old value; not a dirty write. |
| W1(X), W2(X), C2, A1 | Dirty write; commit/abort order creates an unsafe recovery dependency. |

In the notation above, R is read, W is write, C is commit, and A is abort. Tracking exact commit/abort timestamps avoids jumping to wrong conclusions just because two statements update the same row.

## 12. Applied Scenarios

### Updating Account Balances

Two requests adjust the same account. Request A is updating the balance and has not committed yet. Request B runs an UPDATE on the same row. The database must coordinate so B does not directly overwrite A's unconfirmed result. If A rolls back, B operates on the restored balance; if A commits, B continues from the post-A state and applies the corresponding business rules.

### Editing the Same Document

One user edits a document and a transaction saves the uncommitted content. Another user submits an update. A dirty write would occur if the second write overwrote the unconfirmed version of the first. With locking, the second write waits; with optimistic versioning, one update may fail because the version has changed. The system can display the conflict so users can merge the content.

### Reservations and Undoing

Transaction T1 holds a seat and has not committed. Transaction T2 wants to change the status of the same seat to canceled or book it for another customer. T2 must not freely write over T1's unconfirmed state. The database coordinates the row write; business logic determines the valid order after the earlier transaction completes. If a temporary visible hold is needed, explicitly model a hold state and expiration time rather than relying on uncommitted changes.

### Concurrent Inventory Updates

Two orders both try to deduct inventory. Even when dirty writes are prevented, lost updates or overselling can still appear if logic merely reads the old value and writes a pre-computed value. Conditional updates combined with `CHECK (quantity >= 0)` protect invariants better. Preventing dirty writes is a necessary condition, not the complete concurrency solution.

## 13. Design and Conclusion

A dirty write is an anomaly in the **relationship between write operations**, not merely two transactions touching the same row. The core is a second transaction writing over a first transaction's data while that change is still unconfirmed.

- The database needs to coordinate competing writers using locks or an equivalent mechanism.
- `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` each have their own semantics; do not infer behavior solely from the isolation name.
- MVCC helps manage multiple versions for consistent reads, but does not allow ignoring conflicts between writers on the same data.
- WAL and recovery protect recoverability, while concurrency control decides which transaction is allowed to write and when.
- Applications must still handle lost updates, deadlocks, timeouts, retries, idempotency, and business invariants even when dirty writes are already prevented by the DBMS.

A useful question when analyzing a system is: **"At the moment this transaction writes X, has the previous transaction already committed or rolled back?"** If the answer is no, identify which database mechanism is preventing the write from overwriting an unconfirmed change. That is the essence of recognizing and understanding how to prevent dirty writes.
