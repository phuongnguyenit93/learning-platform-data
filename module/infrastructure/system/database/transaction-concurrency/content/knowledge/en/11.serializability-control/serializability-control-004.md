# Serializable Snapshot Isolation (SSI) and Dangerous Dependency Structures

**Serializable Snapshot Isolation (SSI)** is a concurrency control technique that combines MVCC snapshots with tracking read/write relationships to ensure that committed transactions can be viewed as having executed in a valid serial order. PostgreSQL implements SSI for the **SERIALIZABLE** isolation level.

SSI preserves the benefit of reads not blocking writes from snapshot isolation in many cases. When dependency relationships that could form a cycle in the serialization graph are detected, the DBMS aborts a transaction to prevent non-serializable outcomes. Therefore, applications using SSI must accept that a transaction may fail at COMMIT and need to be re-executed from the beginning.

To understand SSI, three concepts must be grasped: the serialization graph, read-write antidependencies, and dangerous dependency structures.

## 1. Why Snapshot Isolation Is Still Not Enough

MVCC lets a transaction read versions consistent with its snapshot while other transactions continue writing. With snapshot isolation, transactions generally avoid dirty reads and have a stable view. The DBMS can also detect two transactions updating the same row concurrently and reject one of them.

However, merely detecting two transactions writing the same row is not enough to protect every business rule. Two transactions can read the same dataset and then update two different rows. Their write sets do not overlap, so both can still commit, even though the combined outcome violates a rule.

For example, a shift must always have at least one doctor on call. Initially, doctors A and B are both on call:

~~~text
Initial state:
Doctor A: on_call = TRUE
Doctor B: on_call = TRUE

Transaction T1                    Transaction T2
----------------                    ----------------
Read A and B: both on call          Read A and B: both on call
Take A off call                     Take B off call
UPDATE A = FALSE                    UPDATE B = FALSE
COMMIT                              COMMIT

Final state:
Doctor A: on_call = FALSE
Doctor B: on_call = FALSE
No one is on call
~~~

T1 writes row A, and T2 writes row B. If only write conflicts on the same row are checked, the database does not see two transactions modifying the same record. Yet each transaction's decision depended on data modified by the other.

This phenomenon is **write skew**. Snapshot isolation gives each transaction a consistent view, but does not by itself guarantee that all committed transactions are equivalent to a serial execution order.

SSI is designed to detect read/write dependencies that can produce this kind of anomaly.

## 2. Serialization Graph and Dependency Types

To test serializability, transactions can be represented as a directed graph. Each node is a transaction; each edge represents a dependency that constrains the logical order between two transactions.

Commonly referenced edge types include:

- **Read-write (rw) antidependency:** one transaction reads an older version or a result set, and another transaction subsequently writes a change that would alter that read result if the writing transaction were ordered before the reading transaction.
- **Write-read (wr) dependency:** a reading transaction observes a value written by another transaction.
- **Write-write (ww) dependency:** transactions write the same data item in version order.

In SSI, rw edges are especially important because they can form a serialization cycle even when transactions never write the same row.

### 2.1. Direction of an rw Edge

In this article, the notation:

\[
T_1 \xrightarrow{rw} T_2
\]

means that **T1 read a version or result set that T2's change rendered stale**. To preserve the outcome observed by T1, the equivalent serial order must place T1 before T2.

Example:

1. T1 reads balance = 100.
2. T2 updates balance = 80 and commits.
3. T1 continues using version 100 in its snapshot.

T1 read the state prior to T2's change. The graph has the edge:

\[
T_1 \xrightarrow{rw} T_2
\]

This edge does not mean T1 is waiting on T2. It is a logical dependency used to deduce serial order, not a blocking lock request.

### 2.2. Predicate-Level Dependencies

An rw dependency does not occur only when two transactions access the exact same row. It can also involve a query condition (predicate).

Suppose T1 runs:

~~~sql
SELECT *
FROM Orders
WHERE Status = 'OPEN';
~~~

At read time, T1 sees 5 open orders. While T1 is still running, T2 inserts a new order with Status = 'OPEN' and commits.

T1 does not see the new order in its snapshot. If T2 were ordered before T1 in the serial order, T1's query result would have to include that order. Therefore, the following relationship can form:

\[
T_1 \xrightarrow{rw} T_2
\]

This is why SSI must track the data regions or predicates read, including cases where a transaction reads a result set and another transaction later inserts or updates a row so that it belongs to that set.

## 3. Dangerous Dependency Structure (Dangerous Structure)

A **dangerous structure** in SSI is a sequence of two consecutive rw dependencies:

\[
T_{in} \xrightarrow{rw} T_{pivot} \xrightarrow{rw} T_{out}
\]

In this chain:

- T_in is the transaction at the start of the chain.
- T_pivot is the transaction in the middle, receiving one rw dependency and creating another rw dependency.
- T_out is the transaction at the end of the chain.

The middle transaction is called the **pivot transaction**. It plays a key role because its two sides together form a dependency chain capable of participating in a serialization cycle.

A dangerous structure is a necessary condition for a serialization anomaly under snapshot isolation, but **not every dangerous structure is an actual cycle**. For a cycle to exist, the graph must also have a dependency path leading back from T_out to T_in.

### 3.1. From Two Edges to a Cycle

Consider three transactions:

- T1 reads A and writes C.
- T2 writes A and reads B.
- T3 writes B and reads C.

Suppose operations occur on snapshots and writes are not visible in the reading transactions' snapshots:

~~~text
T1                              T2                              T3
--                              --                              --
Read A
                                Write A
                                Read B
                                                                Write B
                                                                Read C
Write C
~~~

The dependency relationships are:

1. T1 reads A before T2 writes A:

   \[
   T_1 \xrightarrow{rw} T_2
   \]

2. T2 reads B before T3 writes B:

   \[
   T_2 \xrightarrow{rw} T_3
   \]

3. T3 reads C before T1 writes C:

   \[
   T_3 \xrightarrow{rw} T_1
   \]

The graph becomes:

~~~text
       rw             rw
  T1 -------> T2 ---------> T3
   ^                         |
   |                         |
   +-------------------------+
                rw
~~~

There is a cycle T1 → T2 → T3 → T1. It is impossible to arrange the three transactions into a single serial order while preserving all observed reads and writes.

The chain T1 →rw T2 →rw T3 is a dangerous structure with T2 as the pivot; the edge T3 →rw T1 closes the cycle. If all transactions were allowed to commit in this situation, the database would accept a non-serializable outcome.

### 3.2. Two-Transaction Write Skew

The two-doctor on-call example at the beginning of the article can form a cycle with two transactions:

- T1 reads row B and then writes row A.
- T2 reads row A and then writes row B.

Because T1 read version B before T2's change:

\[
T_1 \xrightarrow{rw} T_2
\]

Because T2 read version A before T1's change:

\[
T_2 \xrightarrow{rw} T_1
\]

The graph has a two-edge cycle:

~~~text
       rw
  T1 -------> T2
   ^           |
   |           |
   +-----------+
       rw
~~~

This is a case where the start and end of a dangerous structure can be the same transaction: T1 →rw T2 →rw T1. SSI must detect dependency cycles of this form as well.

## 4. How Does SSI Detect Dangerous Structures?

PostgreSQL implements SSI on top of MVCC and tracks read/write relationships among overlapping SERIALIZABLE transactions.

Conceptually, the process consists of:

1. A SERIALIZABLE transaction acquires a snapshot and reads data.
2. The database records the data regions or predicates read by the transaction.
3. When another transaction writes to relevant data, the DBMS records an rw dependency.
4. Dependency edges are used to identify two-edge chains that can form a dangerous structure.
5. PostgreSQL applies additional conditions on transaction state and commit order to decide whether a transaction must be aborted.
6. If serializability cannot be guaranteed, a transaction is aborted and receives a serialization failure error.

SSI does not need to wait until all transactions commit to build the entire graph. PostgreSQL tracks dependencies while transactions run and retains necessary information for the window during which conflicts can arise.

### 4.1. Not Every Dangerous Structure Produces an Anomaly

Two consecutive rw edges are a warning sign, but they can exist without forming a cycle. For example, T1 →rw T2 →rw T3 might have no dependency path returning to T1.

If the system aborted every transaction merely upon seeing two rw edges, it would reject many schedules that are still serializable. PostgreSQL uses additional conditions—where commit order and completed transactions play an important role—to reduce unnecessary aborts.

Even so, SSI can make conservative decisions. A transaction may occasionally receive a serialization failure even though the actual execution schedule could ultimately have been serialized. This is a deliberate trade-off: aborting a transaction and letting the application retry is safer than accepting an outcome that risks violating SERIALIZABLE.

## 5. SIREAD Predicate Locks: Tracking Reads Without Blocking Writes

PostgreSQL uses **predicate locking** to record data read by SERIALIZABLE transactions. In the SSI implementation, these markers are commonly called **SIREAD locks**.

SIREAD has several important characteristics:

- Records the tuple, page, relation, or data range that a transaction read.
- Helps detect when another transaction writes into a data region that was read.
- Is not a regular shared lock used to block writers.
- Does not force a writing transaction to wait for a reading transaction to finish.
- Serves as dependency-detection metadata, not a mechanism that directly blocks data modifications.

Example:

~~~text
T1 (SERIALIZABLE)                 T2
------------------                 --
Read Orders WHERE Status='OPEN'
Database records SIREAD
                                   INSERT Order(Status='OPEN')
                                   COMMIT
T1 continues using old snapshot
Database records rw dependency
~~~

T2 does not wait on SIREAD as it would when encountering an ordinary S lock. Instead, PostgreSQL records that T1's read result would become stale if T2 were ordered before T1. When dependencies combine into a dangerous structure, SSI can abort one transaction.

### 5.1. Predicate Locks Can Operate at Multiple Granularities

Depending on the query plan and the data read, PostgreSQL can record SIREAD at the tuple, page, or relation level. When protecting a broad predicate, the DBMS must track enough scope to detect rows inserted or updated to satisfy that condition.

If the number of read markers grows high, PostgreSQL may coalesce fine-grained lock info into a coarser granularity to bound memory usage. Coarser tracking scope can cause the system to identify extra conservative dependencies, increasing the chance of serialization failures beyond strictly necessary conflicts.

Appropriate indexes can help a query read a narrower range instead of scanning broadly, thereby reducing the tracked predicate scope. However, do not assume that simply adding an index eliminates SSI serialization failures. Examine the query plan, data, and actual errors.

### 5.2. Observing SIREAD in PostgreSQL

Some currently held SIREAD information can be viewed via pg_locks:

~~~sql
SELECT
    pid,
    locktype,
    relation::regclass AS relation,
    page,
    tuple,
    mode,
    granted
FROM pg_locks
WHERE mode = 'SIReadLock';
~~~

The output helps identify which process is holding read markers and the associated resource scope. This is diagnostic information, not a complete map of the serialization graph. A single row in pg_locks does not by itself show which transaction will be aborted or what dangerous structure has formed.

Combine this with:

- Application logs recording SQLSTATE and serialization error messages.
- pg_stat_activity to view running transactions, transaction age, and current statements.
- Execution plans to understand the data range read by queries.
- Business code and the ordering of read/write operations inside transactions.

## 6. Example of Write Skew Detected by PostgreSQL SERIALIZABLE

Suppose a doctor_on_call table stores on-call status per shift:

~~~sql
CREATE TABLE doctor_on_call (
    shift_id  integer NOT NULL,
    doctor_id integer NOT NULL,
    on_call   boolean NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);

INSERT INTO doctor_on_call (shift_id, doctor_id, on_call)
VALUES
    (10, 1, TRUE),
    (10, 2, TRUE);
~~~

Business rule: each shift must have at least one doctor on call.

Two sessions both begin transactions at the SERIALIZABLE isolation level.

### Session A

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10
  AND on_call = TRUE;

-- Application sees 2 doctors on call.

UPDATE doctor_on_call
SET on_call = FALSE
WHERE shift_id = 10
  AND doctor_id = 1;

COMMIT;
~~~

### Session B Running Concurrently

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10
  AND on_call = TRUE;

-- B's snapshot may also see 2 doctors on call.

UPDATE doctor_on_call
SET on_call = FALSE
WHERE shift_id = 10
  AND doctor_id = 2;

COMMIT;
~~~

If the two transactions overlap and both read the initial state, each transaction can create an rw dependency toward the other:

- A read doctor 2's row; B modified doctor 2's row.
- B read doctor 1's row; A modified doctor 1's row.

If both were allowed to commit, the shift would have no doctors left. PostgreSQL SSI recognizes the dependency chain creating a write skew risk and aborts one transaction. The application receives a serialization failure error instead of both changes being accepted.

The actual runtime schedule determines which transaction is aborted and when the error surfaces. Do not rely on the statement submission order from two clients to assert that session A or B will always be the one that fails.

**Note:** the example illustrates SSI logic. To verify it, run two concurrent sessions with overlapping open transactions; running each session sequentially will not create the same dependency scenario.

## 7. Handling Serialization Failures in Applications

PostgreSQL reports a serialization failure with SQLSTATE **40001**. A common message is:

~~~text
ERROR: could not serialize access due to read/write dependencies among transactions
SQLSTATE: 40001
~~~

Upon encountering this error, the application must roll back the transaction and consider re-executing **the entire transaction**.

Correct procedure:

1. Start a new SERIALIZABLE transaction.
2. Re-read all required data on a fresh snapshot.
3. Recompute business decisions.
4. Perform the write operations.
5. Commit.
6. If serialization errors persist, retry according to a bounded policy.

Do not re-run only the final UPDATE statement. Earlier computed values may have been based on a stale snapshot; reusing old values and writing again can reproduce the very anomaly SSI just prevented.

### 7.1. Application-Layer Retry Pattern

Pseudocode:

~~~text
for attempt = 1..MAX_RETRIES:
    begin SERIALIZABLE transaction

    try:
        read required data
        validate business rules
        calculate changes
        write changes
        commit
        return success

    catch error:
        rollback transaction

        if SQLSTATE == 40001 and attempt < MAX_RETRIES:
            wait with bounded backoff and jitter
            continue

        raise error
~~~

Implementation principles:

- Retry the entire business unit contained within the transaction.
- Limit retry attempts to avoid infinite loops.
- Include backoff and jitter so multiple failing transactions do not immediately collide again.
- Retry only recognized transient errors, not business validation errors or invalid input.
- Each retry must re-read data and recompute.
- Do not trigger external side effects outside the database before commit unless those side effects have idempotency mechanisms.

For example, if a transaction sends an email or calls a payment gateway and then encounters error 40001, retrying the entire transaction may send the email or charge twice. Use an outbox, idempotency key, or an appropriate coordination mechanism to protect side effects.

Serialization failures are a normal part of the SSI model under concurrent load. Applications using SERIALIZABLE must treat this as an expected outcome and design for it from the start.

## 8. Read-Only Transactions and Safe Snapshots

Some transactions only read reports without updating data. PostgreSQL supports the mode:

~~~sql
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE
    READ ONLY
    DEFERRABLE;

SELECT ...
FROM ...;

COMMIT;
~~~

With SERIALIZABLE READ ONLY DEFERRABLE, the transaction may wait before acquiring its snapshot until PostgreSQL determines a **safe snapshot**. Once it has a safe snapshot, the read-only transaction can execute without risk of being aborted due to serialization failure.

The trade-off is that transaction startup latency may be longer. This mode is useful for long reports or read-only analytical jobs, where waiting slightly before starting is more acceptable than being aborted midway.

Do not enable DEFERRABLE for transactions that write. This option is meant for READ ONLY transactions at the SERIALIZABLE isolation level.

## 9. How Does SSI Differ from Strict Two-Phase Locking?

Another way to guarantee serializability is Strict Two-Phase Locking (Strict 2PL). Both approaches can ensure a valid serial order, but their transaction coordination differs.

| Aspect | Strict 2PL | SSI |
|---|---|---|
| Coordination method | Uses locks to prevent conflicting access schedules | Uses snapshots and tracks read/write dependencies |
| Readers and writers | Can block each other when requesting incompatible locks | SIREAD does not block writers; many reads can proceed on snapshots |
| Conflict handling | Transactions may have to wait for locks | Transactions may be aborted when non-serializable risk arises |
| Primary overhead | Wait time, deadlocks, and lock management | Predicate/dependency tracking, serialization failures, and retries |
| Best suited for | Workloads needing lock-based coordination that tolerate blocking | Read-heavy workloads wanting reduced blocking that can handle retries |

SSI does not mean the database uses no locks. PostgreSQL still uses locks for other purposes, including data updates, DDL, and explicit locking operations. The difference here is how SERIALIZABLE detects rw dependencies to guarantee serializability without blocking every read using shared locks.

## 10. Conditions Required to Obtain the SERIALIZABLE Guarantee

To protect a business invariant, consider all transactions that can affect that invariant.

If one update path uses SERIALIZABLE while another path updates the same data at a weaker isolation level without additional constraints or coordination, do not assume the entire workload is protected like a uniform group of SERIALIZABLE transactions.

Operations tied to the same rule need a consistent strategy:

- Use SERIALIZABLE for all transactions participating in the invariant to be protected; or
- Protect the invariant using constraints, explicit locks, guard rows, or atomic updates that every write path obeys.

For example, if the rule is that each shift has at least one person on call, every API, batch job, and admin task that can change on_call must go through that protection mechanism. An API using SERIALIZABLE cannot compensate for another batch job writing data arbitrarily outside the rule.

## 11. When Should Serialization Failures Be Investigated?

Seeing error 40001 does not automatically mean the database design is wrong. SSI can abort transactions to protect serializability; what needs investigation is the frequency and cause of aborts.

Signals to monitor:

- Serialization failure rate relative to total transactions.
- Transactions or queries that frequently appear in 40001 errors.
- Transaction open duration and degree of overlap between transactions.
- Queries scanning wide ranges or lacking appropriate indexes.
- Invariants checked via multiple SELECT statements before updating different rows.
- Retry counts and retry success rates.
- Wait time before commit and reprocessing time on retry.

Active SIREAD locks can be inspected via pg_locks, but do not rely solely on SIReadLock counts to diagnose the root cause. The serialization graph is a logical relationship across multiple transactions; a point-in-time snapshot of pg_locks does not display the full dependency history.

### Common Causes and Investigation Paths

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Many transactions check a condition then modify different rows | Write skew on a multi-row invariant | Review reads, write sets, and dangerous structures |
| Read query scans the entire table | Predicate tracked at a broad scope | Inspect execution plans and appropriate indexes |
| Long-lived transactions | Many transactions overlap, holding dependency metadata longer | Shorten transactions and move non-database work out of transactions |
| Retries repeatedly fail | Many requests contend and retry simultaneously | Use backoff/jitter, cap retries, or serialize by business group |
| Errors appear after adding a new write path | New path modifies data inside predicates read by other transactions | Check all writers and their isolation levels |

Do not resolve serialization failures by downgrading all transactions to READ COMMITTED if those transactions are protecting a critical invariant. First identify which business rule requires protection and choose an appropriate coordination mechanism.

## 12. Reducing SSI Overhead While Preserving Correctness

Several adjustments can reduce read scope and conservative conflict frequency:

**Keep transactions short.** Do not hold SERIALIZABLE transactions open while waiting on user input, calling external services, or performing non-database work. Longer overlap windows increase opportunities for dependency relationships with other transactions.

**Optimize read queries.** Clear filter predicates and appropriate indexes can help the database read a narrower range. This both lowers query cost and can reduce the tracked predicate scope.

**Reduce unnecessary reads.** Do not re-read the same data multiple times if the result can be reused within the same transaction. However, preserve business semantics and do not remove reads needed to protect invariants.

**Partition work by business key.** If operations belong to independent shifts, accounts, or resource groups, processing can be organized per group. Ensure overlapping transactions are still coordinated properly.

**Place retries at the right boundary.** Retries must encompass reading, checking, and writing. Do not retry isolated statements using stale data.

**Measure before tuning predicate lock settings.** PostgreSQL has settings limiting memory allocated to predicate locks. Increasing limits can reduce coalescing of tracking info to coarser scopes, at the cost of more memory consumption. Do not change them merely upon seeing a few 40001 errors; inspect queries, transactions, and actual error rates first.

You cannot eliminate all serialization failures while keeping the SERIALIZABLE guarantee under workloads with real conflicts. The goal is to minimize unnecessary conflicts and make retries safe and fast.

## 13. Comparing Related Isolation Levels

In PostgreSQL, isolation levels behave differently:

| Isolation Level | Primary Read Behavior | Serializability Guarantee |
|---|---|---|
| READ COMMITTED | Fresh snapshot for each statement | Does not guarantee whole-transaction serializability |
| REPEATABLE READ | Stable snapshot across the transaction | Equivalent to snapshot isolation; write skew can still occur |
| SERIALIZABLE | Snapshot plus rw dependency tracking via SSI | Committed SERIALIZABLE transactions are guaranteed equivalent to a serial order |

REPEATABLE READ in PostgreSQL should not be assumed to be SERIALIZABLE merely because it maintains a stable snapshot. A fixed snapshot ensures read consistency, but does not automatically detect all dependency cycles between transactions.

SERIALIZABLE adds the SSI mechanism to detect dangerous structures. In return, applications must handle serialization failures.

## 14. Key Principles to Remember

- Snapshot isolation can experience write skew when transactions read related data but write to different rows.
- The serialization graph represents dependency relationships between transactions; a cycle in the graph indicates the schedule cannot be arranged into a valid serial order.
- An rw edge represents a transaction reading data or a predicate before another transaction's change.
- A dangerous structure has the form \(T_{in} \xrightarrow{rw} T_{pivot} \xrightarrow{rw} T_{out}\); the middle transaction is the pivot.
- A dangerous structure is a warning sign to examine, not necessarily a cycle on its own. SSI uses additional conditions to decide when to abort a transaction.
- PostgreSQL uses SIREAD predicate locks to track reads; they do not act like regular locks blocking writers.
- SERIALIZABLE can abort transactions with SQLSTATE 40001 to protect serializability.
- When retrying, roll back and re-execute the entire transaction on a fresh snapshot.
- SERIALIZABLE READ ONLY DEFERRABLE is suitable for certain long-running read jobs that can tolerate waiting for a safe snapshot at the start.
- All write paths capable of affecting the same invariant must follow a consistent protection strategy.

SSI lets the DBMS retain the benefits of snapshot reads in many concurrent situations while detecting dependency relationships that could break serializability. Understanding dangerous structures explains why a transaction that was never blocked can still be aborted at commit: the issue lies in the logical order between reads and writes, not solely in whether two transactions locked the same row.
