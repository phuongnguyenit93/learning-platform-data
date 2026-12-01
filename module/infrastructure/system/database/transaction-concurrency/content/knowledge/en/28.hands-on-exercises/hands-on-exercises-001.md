# Classifying Execution Schedules and Identifying Possible Anomalies

When multiple transactions run interleaved, the result depends not only on each transaction's SQL statements but also on the **order of read, write, commit, and rollback operations**. An execution schedule describes that order. Classifying a schedule helps determine whether transactions can read uncommitted data, overwrite each other's changes, see inconsistent sets of rows, violate multi-row invariants, or produce results that are not equivalent to any serial order.

A complete analysis requires examining several distinct dimensions:

- **Data anomalies:** dirty read, dirty write, lost update, non-repeatable read, phantom read, read skew, write skew, and related anomalies.
- **Recoverability:** whether the schedule is recoverable, cascadeless, or strict; if a source transaction rolls back, must dependent transactions also roll back?
- **Serializability:** is the schedule equivalent to a serial schedule? Does its conflict graph contain a cycle?
- **DBMS semantics:** do the isolation level and lock/MVCC mechanism of PostgreSQL, MySQL, SQL Server, or Oracle allow the schedule to happen, or will they block/abort a transaction?

These concepts are related but not synonymous. A schedule may have no dirty reads yet still exhibit write skew; a schedule may be strict yet not conflict-serializable; a schedule may be conflict-serializable yet non-recoverable if commits happen in the wrong order after reading uncommitted data.

## 1. Execution Schedule Notation

We use standard notation:

| Notation | Meaning |
|---|---|
| `r1(X)` | Transaction T1 reads data item X |
| `w1(X)` | Transaction T1 writes data item X |
| `c1` | T1 commits |
| `a1` | T1 aborts/rolls back |
| `r2(X)` | Transaction T2 reads X |
| `w2(X)` | Transaction T2 writes X |

Example:

```text
S = r1(X), w1(X), r2(X), c1, c2
```

The schedule above indicates that T1 reads X and writes X; then T2 reads X; finally T1 and T2 commit. The operations of the two transactions are interleaved, while the internal order of each transaction must still be preserved.

### 1.1. Serial and Interleaved Schedules

A **serial schedule** executes one transaction completely before starting the next transaction:

```text
T1: r1(X) -> w1(X) -> c1
T2:                         r2(X) -> w2(X) -> c2
```

An interleaved schedule interleaves operations of multiple transactions:

```text
T1: r1(X) -------- w1(X) ---------------- c1
T2:       r2(Y) -------- w2(Y) ---------------- c2
```

Interleaving by itself is not a bug. The goal of concurrency control is to allow transactions to run concurrently while still ensuring results equivalent to a valid serial schedule and maintaining recovery rules.

### 1.2. Reading from Which Transaction?

When analyzing a schedule, explicitly track where each read operation gets its value:

- The initial value before any transaction in the schedule writes to it.
- Which transaction wrote the value.
- Whether that value was committed at the time of the read.

For example, `w1(X=20), r2(X=20)` means T2 reads the value 20 just written by T1. If `c1` has not occurred before `r2(X)`, this is a dirty read. If T1 has already committed before the read operation, T2 reads a committed value.

## 2. Procedure for Classifying a Schedule

Do not glance at anomaly names and guess immediately. Analyze the schedule in a fixed sequence:

1. **Separate transactions:** list the operations of each T1, T2, T3 while preserving internal order.
2. **Track data sources:** identify whether each read gets the initial value or a value written by another transaction.
3. **Check commit/abort:** at the time of reading, is the source value committed? Does the reading transaction commit before the source writing transaction?
4. **Find write conflicts:** two operations from different transactions conflict if they access the same item and at least one operation is a write.
5. **Check repeatability and predicates:** if a transaction re-reads the same item or re-runs the same condition, does it see a different result?
6. **Check business invariants:** do transactions read multiple rows and then write different rows in a way that breaks an overall rule?
7. **Build the conflict graph:** add edges according to the order of conflicting operations; a cycle indicates the schedule is not conflict-serializable.
8. **Classify recoverability:** check dirty reads, commit ordering, and dirty writes to determine recoverable/cascadeless/strict.
9. **Compare with DBMS isolation levels:** determine whether the schedule is allowed, blocked by locks, or causes a transaction to abort.

A schedule can exhibit multiple properties at the same time. For example, a lost update usually also makes the schedule non-conflict-serializable; a dirty read can appear in a schedule that is still conflict-serializable but not strict.

## 3. Conflicts and Conflict Graphs

Two operations belonging to two different transactions **conflict** when they access the same data item and at least one operation is a write.

| Operation pair | Conflict? | Reason |
|---|---:|---|
| `r1(X)` and `r2(X)` | No | Both are reads |
| `r1(X)` and `w2(X)` | Yes | Read/write on the same X |
| `w1(X)` and `r2(X)` | Yes | Write/read on the same X |
| `w1(X)` and `w2(X)` | Yes | Write/write on the same X |
| `r1(X)` and `w2(Y)` | No | Two different items |

The order of conflicting operations cannot be swapped arbitrarily while preserving conflict equivalence. Based on that ordering, we construct a **precedence graph** (also called a serialization graph):

- Each transaction is a node.
- If an operation of Ti on X occurs before a conflicting operation of Tj on X, add an edge `Ti -> Tj`.
- If a pair of transactions has multiple conflicts in the same direction, only one edge in that direction is needed.
- If there are edges in both directions, the graph has a cycle.

**Rule:** a schedule is conflict-serializable if and only if its precedence graph has no cycles. If the graph is acyclic, a topological ordering gives an equivalent serial order.

### 3.1. Example of an Acyclic Graph

```text
S = r1(X), w1(X), r2(X), w2(X), c1, c2
```

All conflicts on X have T1's operation preceding T2's operation:

- `w1(X)` before `r2(X)` creates the edge `T1 -> T2`.
- `w1(X)` before `w2(X)` creates the same edge `T1 -> T2`.

Graph:

```text
T1 -----> T2
```

There is no cycle. The schedule is conflict-serializable and equivalent to the serial order T1 followed by T2.

### 3.2. Example of a Cyclic Graph

```text
S = r1(X), r2(X), w1(X), w2(X), c1, c2
```

- `r1(X)` before `w2(X)` creates the edge `T1 -> T2`.
- `r2(X)` before `w1(X)` creates the edge `T2 -> T1`.

Graph:

```text
T1 -----> T2
 ^         |
 |_________|
```

There is a cycle `T1 -> T2 -> T1`, so the schedule is not conflict-serializable. This is the pattern that can produce a lost update if both transactions compute new values based on the read value.

## 4. Dirty Read: Reading Uncommitted Data

A dirty read occurs when T2 reads a value that T1 has written but not yet committed. If T1 rolls back, the value T2 read never became committed data.

```text
Initial X = 10

T1: w1(X = 20) ---------------- a1
T2:            r2(X = 20) -------- c2
```

T2 reads the value 20 from T1 before T1 commits. Then T2 commits, but T1 aborts. T2 has committed a decision based on aborted data.

### 4.1. Consequences

- T2 may write results that depend on the value 20 even though the database reverts to 10.
- If T2 already created an order, charged a fee, or sent a notification, T1's database rollback does not automatically undo T2's side effects.
- If multiple transactions continue reading uncommitted values, a single rollback can force multiple dependent transactions to roll back as well (cascading abort).

### 4.2. How to Identify

Look for a pair `w1(X)` followed by `r2(X)` occurring before `c1`. If T1 has not committed at the time T2 reads, there is a dirty read. Simply seeing `r2(X)` after `c1` is not a dirty read.

`READ UNCOMMITTED` can allow dirty reads in DBMSs that implement those semantics literally. PostgreSQL accepts the `READ UNCOMMITTED` syntax but executes it as `READ COMMITTED`, so it does not exhibit dirty reads in this sense. Other engines may behave differently.

## 5. Dirty Write: Overwriting Uncommitted Data

A dirty write occurs when T2 writes to the same item X while a previous write by T1 has not yet committed or aborted.

```text
T1: w1(X = 20) ---------------- a1
T2:             w2(X = 30) -------- c2
```

T2 writes X while the version created by T1 still has no commit outcome. If T1 rolls back, the system must handle a write history layered on top of an incomplete version; recovery can become inconsistent without proper coordination mechanisms.

A strict schedule forbids dirty writes: after Ti writes X, no other transaction may read or write X until Ti commits or aborts. Typical transactional DBMSs use locks or MVCC/locking mechanisms to prevent these dangerous dirty writes.

Dirty write differs from dirty read:

- Dirty read: another transaction **reads** an uncommitted value.
- Dirty write: another transaction **writes** to an item that currently has an uncommitted write.

A schedule with no dirty reads can still have dirty writes; write operations must be checked separately.

## 6. Lost Update: One Transaction's Update Is Overwritten

A lost update occurs when two transactions both read an old value, compute new values independently, and then write them back. The later write can wipe out the change from the earlier write.

Suppose X is initially 100. T1 subtracts 10; T2 subtracts 20:

```text
T1: r1(X = 100) -------- w1(X = 90) -------- c1
T2:       r2(X = 100) ---------------- w2(X = 80) -- c2
```

T2 computes `100 - 20 = 80` from stale data and writes 80 after T1 has written 90. The final result is 80, whereas if both subtractions were applied, it should be 70.

### 6.1. Conflict Graph Analysis

- `r1(X)` before `w2(X)` creates `T1 -> T2`.
- `r2(X)` before `w1(X)` creates `T2 -> T1`.

The graph has a cycle, so the schedule is not conflict-serializable.

### 6.2. How to Prevent

- Use atomic updates such as `SET balance = balance - :amount` so the database applies the operation to the current value.
- Use `SELECT ... FOR UPDATE` or an equivalent locking read before reading data for calculation.
- Use optimistic versioning: `UPDATE ... WHERE version = :old_version`; if no rows are updated, re-read and recalculate.
- For multi-row invariants, use sufficiently strong isolation/locking covering the entire participating dataset.

Do not assume that all `READ COMMITTED` implementations allow lost updates or that all `REPEATABLE READ` implementations prevent them. Some engines detect write conflicts and abort a transaction; some schedules that write absolute values from an old snapshot can still cause lost updates. You must examine the specific DBMS, SQL statement, and isolation level.

## 7. Non-Repeatable Read: The Same Row Returns Different Results

A non-repeatable read occurs when a transaction reads the same item twice, but the second read sees a different value because another transaction updated and committed in between.

```text
T1: r1(X = 10) ---------------------- r1(X = 20) -- c1
T2:       w2(X = 20) -- c2
```

T1 reads X as 10, T2 changes X to 20 and commits, and then T1 reads X again and sees 20. T1 no longer gets the same result for two reads of the same item.

The conflict graph has:

- `r1(X)` before `w2(X)`: `T1 -> T2`.
- `w2(X)` before the second `r1(X)`: `T2 -> T1`.

There is a cycle. This schedule is not conflict-serializable.

`READ COMMITTED` typically allows non-repeatable reads because each statement can use a fresh snapshot. `REPEATABLE READ` or a transaction-level snapshot typically prevents a transaction from seeing changing values of the same row during the transaction; details depend on the DBMS.

## 8. Phantom Read: The Set of Rows Matching a Predicate Changes

A phantom read occurs when a transaction re-runs a query with the same condition and receives a different set of rows because another transaction inserted, deleted, or updated rows so that they start or stop matching the condition.

Suppose T1 counts orders with `amount >= 100`:

```text
T1: SELECT ... WHERE amount >= 100  -> 3 rows
T2: INSERT order(amount = 150); COMMIT
T1: SELECT ... WHERE amount >= 100  -> 4 rows
```

T1 does not necessarily re-read an already existing row; it sees an additional new row matching the predicate. Therefore, a phantom differs from a non-repeatable read at the result-set/predicate level.

Abstract notation:

```text
r1(P)       -- read the set of rows satisfying predicate P
T2: w2(new row satisfying P), c2
r1(P)       -- re-run P and see an additional row
```

Classic ANSI `REPEATABLE READ` does not necessarily prevent phantoms. `SERIALIZABLE` must protect predicates/ranges so that the resulting schedule is equivalent to a serial one. The implementation may use key-range locks, predicate locks, or serialization anomaly detection depending on the DBMS.

## 9. Read Skew / Inconsistent Analysis: Reading a Non-Existent Combined State

Read skew occurs when a transaction reads related pieces of data at different points in time, causing the combined values to form a state that never existed as a consistent snapshot.

For example, A and B initially have 100 each. T2 transfers 10 from A to B. The total balance must always be 200:

```text
T1: r1(A = 100) -------------------------------- r1(B = 110)
T2:       r2(A = 100), w2(A = 90), w2(B = 110), c2
```

T1 reads A before T2 commits and sees 100. Then T2 commits. T1 reads B after the commit and sees 110. T1 sums them to 210, even though the correct total balance before and after the transfer is 200.

Conditions for it to occur:

- T1 reads multiple related items across statements that use different snapshots.
- T2 updates those items as part of one business operation and commits between T1's reads.
- T1 does not have a stable snapshot spanning all of its reads.

`READ COMMITTED` can allow this schedule because each statement sees its own snapshot. A transaction-level snapshot such as PostgreSQL `REPEATABLE READ` or SQL Server `SNAPSHOT` typically prevents T1 from mixing pre-commit and post-commit values in this example.

## 10. Write Skew: Writing Different Rows Yet Breaking a Shared Invariant

Write skew occurs when two transactions read a shared dataset to check a rule, and then write to different rows. Because they do not write to the same row, there is no direct write-write conflict; both can commit, yet the overall state violates the invariant.

Consider an on-call shift rule: at least one of doctors A or B must always be on call. Initially both are on call (`on_call = true`). T1 wants to take A off call, and T2 wants to take B off call.

```text
T1: r1(A = on), r1(B = on) -------- w1(A = off) -- c1
T2:       r2(A = on), r2(B = on) -------- w2(B = off) -- c2
```

Both T1 and T2 see that the other doctor is still on call, so each transaction concludes it can take its own doctor off call. T1 writes only A; T2 writes only B. After both commit, both A and B are off, violating the rule that at least one doctor must be on call.

### 10.1. Conflict Graph

- `r1(B)` before `w2(B)`: edge `T1 -> T2`.
- `r2(A)` before `w1(A)`: edge `T2 -> T1`.

The graph has a cycle. This is a serialization anomaly even though the two transactions write to two different rows.

### 10.2. Why Can Snapshot Isolation Still Allow Write Skew?

Snapshot isolation typically detects when two transactions write to the same row and aborts one due to a write-write conflict. In this example, T1 writes A and T2 writes B; because they are different rows, there is no direct write conflict. Each transaction reads the same old snapshot and can commit.

To protect the invariant, you can:

- Use `SERIALIZABLE` and retry transactions that fail with a serialization failure.
- Lock a guard row representing the on-call rule before reading/writing.
- Model the rule as a constraint or atomic update if the DBMS/schema permits.
- Use a summary/counter row updated conditionally to turn the invariant into a conflict on the same resource.

Do not lock only the row each transaction intends to write if the rule depends on multiple rows; you must lock a resource representing the entire invariant.

## 11. Recoverable, Cascadeless, and Strict Schedules

Serializability answers the question "is the result equivalent to a serial order?". Recoverability answers the question "if a transaction reads data written by another transaction, does the commit order ensure that the dependent transaction does not commit before its source?". These are two separate axes of analysis.

### 11.1. Recoverable Schedule

A recoverable schedule guarantees: if Tj reads a value written by Ti, Ti must commit before Tj commits. If Ti aborts, Tj has not yet committed a result that depends on Ti.

Example:

```text
T1: w1(X = 20) -------- c1
T2:       r2(X = 20) -------- c2
```

T2 reads an uncommitted value from T1, so there is a dirty read. However, T1 commits before T2; the schedule is still recoverable. If T1 aborts instead of committing, T2 has not committed yet and can roll back as well.

### 11.2. Non-Recoverable Schedule

```text
T1: w1(X = 20) ---------------- a1
T2:       r2(X = 20) -- c2
```

T2 commits before T1 finishes. If T1 aborts, T2 has already committed a result based on aborted data. The schedule is non-recoverable.

### 11.3. Cascadeless Schedule

A cascadeless schedule requires that a transaction only reads a value written by another transaction after the writing transaction has committed. Therefore, there are no dirty reads and no cascading rollbacks caused by reading uncommitted data.

```text
T1: w1(X = 20) -- c1
T2:                    r2(X = 20) -- c2
```

A cascadeless schedule is always recoverable. The converse is not true: a recoverable schedule may still allow dirty reads as long as the reading transaction only commits after the source transaction.

### 11.4. Strict Schedule

A strict schedule requires that if Ti has written X, no other transaction may read or write X until Ti commits or aborts. Strictness prevents both dirty reads and dirty writes.

```text
T1: w1(X = 20) -------- c1
T2:                          r2(X = 20), w2(X = 30) -- c2
```

T2 only reads/writes X after T1 commits. The schedule is strict, cascadeless, and recoverable.

Inclusion hierarchy:

```text
Strict  =>  Cascadeless  =>  Recoverable
```

The reverse implications do not hold. A recoverable schedule can contain a dirty read; a cascadeless schedule can still allow a dirty write if strictness is not enforced.

## 12. Strict Does Not Mean Conflict-Serializable

This is a common point of confusion during classification. Strictness controls reading/writing uncommitted items; conflict serializability checks dependency cycles between transactions. A schedule can be strict yet still not conflict-serializable.

Revisit write skew with two items A and B:

```text
S = r1(A), r1(B), r2(A), r2(B), w1(A), w2(B), c1, c2
```

After `w1(A)`, T2 does not read or write A. After `w2(B)`, T1 does not read or write B. No transaction reads or writes an item written by another transaction before the writer commits; therefore, the schedule is strict by the item-level definition.

Yet the graph has:

- `r1(B)` before `w2(B)`: `T1 -> T2`.
- `r2(A)` before `w1(A)`: `T2 -> T1`.

There is a cycle, so the schedule is not conflict-serializable. This explains why merely preventing dirty reads and dirty writes is still insufficient to protect all multi-row invariants.

## 13. Conflict-Serializable and View-Serializable

Conflict-serializable is a subset of view-serializable. View equivalence considers:

- Which transaction reads the initial value.
- Which transaction wrote the value read by each read operation.
- Which transaction is the final writer of each item.

Some schedules with blind writes can be view-serializable without being conflict-serializable. For example:

```text
S = w1(X), w2(X), w1(X), c2, c1
```

There are no read operations. The final writer of X is T1. The schedule is view-equivalent to the serial order T2 followed by T1 because T1 writes X last. However, the conflict graph has `T1 -> T2` from the first `w1(X)` before `w2(X)`, and `T2 -> T1` from `w2(X)` before the final `w1(X)`. The graph has a cycle, so it is not conflict-serializable.

In practice, conflict serializability is widely used because it has a simple graph-checking algorithm. View serializability is more general but harder to test. Do not confuse "the graph has a cycle" with "not view-serializable"; the direct conclusion is that it is not conflict-serializable.

## 14. Sample Schedule Classifications

The following examples use an initial value of X = 10 unless otherwise noted. The goal is to practice reading schedules, not to assume every DBMS permits every interleaving.

### Schedule A

```text
S_A = r1(X), w1(X), c1, r2(X), w2(X), c2
```

Analysis:

- T2 reads X only after T1 commits.
- No dirty reads or dirty writes.
- All conflicts run from T1 before T2; the graph has no cycles.
- Transactions run sequentially; this is a serial schedule.

Conclusion: serial, conflict-serializable, strict, cascadeless, and recoverable.

### Schedule B

```text
S_B = w1(X = 20), r2(X = 20), c1, c2
```

Analysis:

- T2 reads the value written by T1 before T1 commits: dirty read.
- T1 commits before T2, so the schedule is recoverable.
- Not cascadeless because there is a dirty read; not strict because T2 reads X while T1 has not committed.
- The conflict graph has only `T1 -> T2`, so it is conflict-serializable.

Conclusion: dirty read; recoverable, but not cascadeless and not strict; conflict-serializable.

### Schedule C

```text
S_C = w1(X = 20), r2(X = 20), c2, a1
```

Analysis:

- T2 reads an uncommitted value from T1: dirty read.
- T2 commits before T1; then T1 aborts.
- T2 has committed a result that depends on rolled-back data.
- The graph has edge `T1 -> T2` with no cycle, but that does not make the schedule recoverable.

Conclusion: dirty read, non-recoverable, not cascadeless, not strict; still conflict-serializable according to the conflict test.

### Schedule D

```text
S_D = r1(X = 10), r2(X = 10), w1(X = 5), c1, w2(X = 7), c2
```

Analysis:

- Both read the same old value 10.
- T1 writes 5 and commits; then T2 writes 7 based on a calculation from 10.
- T2 overwrites T1's result; if both transformations should apply, the correct result differs from 7.
- There are edges `T1 -> T2` and `T2 -> T1`.

Conclusion: lost update and not conflict-serializable. The schedule is still strict, cascadeless, and recoverable because T2 writes only after T1 commits. There are no dirty reads or dirty writes; the absence of dirty reads/writes does not eliminate lost updates.

### Schedule E

```text
S_E = r1(X = 10), w2(X = 20), c2, r1(X = 20), c1
```

Analysis:

- T1 reads X twice and sees 10 then 20.
- T2 updates and commits between the two reads.
- There is `T1 -> T2` from the first read and `T2 -> T1` from the second read.

Conclusion: non-repeatable read and not conflict-serializable.

### Schedule F

```text
S_F = r1(P), w2(new_row_matching_P), c2, r1(P), c1
```

Analysis:

- T1 runs the same predicate P twice.
- T2 inserts a row matching P and commits in between.
- T1's second read sees an additional phantom row.

Conclusion: phantom read. Requires predicate/range protection or appropriate serializable semantics to prevent.

### Schedule G

```text
S_G = r1(A), r1(B), r2(A), r2(B), w1(A), w2(B), c1, c2
```

Assume A and B are initially both `on_call = true`; each transaction turns one row off after seeing both on call.

Analysis:

- T1 and T2 read the same snapshot where both A and B are on call.
- T1 writes only A; T2 writes only B.
- No dirty reads/writes on the same item.
- The graph has `T1 -> T2` and `T2 -> T1`.

Conclusion: write skew; the schedule is strict but not conflict-serializable. Snapshot isolation may allow it if there is no write-write conflict on the same row.

### Schedule H

```text
S_H = r1(A), r2(A), w1(A), w2(A), c1, c2
```

Analysis:

- T2 reads A before T1 writes, so this is not a dirty read.
- Both transactions write to the same A; conflicting operations create bidirectional dependencies.
- T2's later write from a stale read value can lose T1's update; because `w2(A)` occurs before `c1`, the schedule also has a dirty write.

Conclusion: lost update/stale overwrite and dirty write; not conflict-serializable. There is no dirty read in the given schedule.

### Schedule I

```text
S_I = w1(X = 20), w2(X = 30), a1, c2
```

Analysis:

- T2 writes X before T1's write has committed/aborted: dirty write.
- The schedule violates strictness.
- A strict engine does not allow T2 to overwrite X in this order; T2 must wait for T1 to finish or the schedule is coordinated differently.

Conclusion: dirty write, not strict. No read operation is required to detect a dirty write.

### Schedule J

```text
S_J = w1(X = 20), r2(X = 20), c1, r2(X = 20), c2
```

Analysis:

- T2's first read occurs before T1 commits: dirty read.
- T1 commits before T2: the schedule is recoverable.
- T2 re-reads the same value after commit; there is not necessarily a non-repeatable read because both reads observe 20.
- Not cascadeless/strict because the first read is a dirty read.

Conclusion: dirty read but recoverable; not cascadeless, not strict. The conflict graph has only `T1 -> T2`, so it is conflict-serializable.

## 15. Anomaly Summary Table

| Anomaly | Sign in the schedule | Risk |
|---|---|---|
| Dirty read | `rj(X)` reads a value written by `wi(X)` before `ci` | Reading data that may roll back |
| Dirty write | `wj(X)` occurs before `Ti` commits/aborts after `wi(X)` | Overwriting an incomplete version, complex recovery |
| Lost update | Two transactions read the same stale value and write results derived from it | One change is lost |
| Non-repeatable read | The same transaction re-reads the same X and sees a different value after the writer commits | A transaction lacks a stable view of an item |
| Phantom read | The same predicate returns a different set of rows after another transaction commits | Set-based query results change |
| Read skew | Reading related items from snapshots at different points in time | Combining data produces an inconsistent state |
| Write skew | Both read an invariant, then write different rows causing the invariant to break | Multi-row rule violated despite no write-write conflict |
| Cascading abort | A transaction reads uncommitted data; source abort forces dependent transactions to abort | Cascading rollbacks and higher recovery cost |
| Non-recoverable commit | A transaction reads uncommitted data and commits before the source transaction | Committed data depends on an aborted transaction |

A schedule can contain multiple anomalies. For example, a dirty read can lead to cascading aborts; a lost update usually creates a cycle in the conflict graph; write skew can occur without any dirty reads or dirty writes.

## 16. Recoverability Does Not Replace Serializability

Consider the schedule:

```text
S = w1(X), r2(X), c1, c2
```

The schedule is recoverable but has a dirty read. It is conflict-serializable in the order T1 then T2. However, the dirty read may force T2 to roll back if T1 aborts before committing. Thus, conflict-serializable does not automatically imply cascadeless or strict.

Conversely, the write skew schedule above is strict and recoverable yet not conflict-serializable. This shows:

- Recoverability protects the commit order of transactions with a reads-from relationship.
- Strictness prevents reading or writing an item currently being modified by an uncommitted write from another transaction.
- Serializability ensures the outcome is equivalent to some serial execution order.

A system needs all three classes of guarantees appropriate to its business requirements. Choosing an isolation level based solely on "no dirty reads observed" is not enough.

## 17. Mapping to DBMS Isolation Levels

Anomalies describe schedule behavior. Isolation levels and concurrency control determine whether the engine allows a schedule to occur, blocks an operation, or aborts a transaction.

| Isolation / mechanism | Dirty read | Non-repeatable read / phantom | Write skew / serialization anomaly |
|---|---|---|---|
| `READ UNCOMMITTED` under semantics allowing dirty reads | Can occur | Can occur | Can occur |
| `READ COMMITTED` | Usually prevented | Can occur | Can occur |
| `REPEATABLE READ` per classic SQL standard | Prevented | Non-repeatable read prevented; phantoms may remain | Does not necessarily prevent all write skew |
| Snapshot isolation | Prevented | Stable snapshot within transaction scope | Can allow write skew |
| `SERIALIZABLE` | Prevented | Prevents anomalies that make the schedule non-serializable | Prevents serialization anomalies; may abort/retry |

This table is a conceptual guide, not an exact behavioral matrix for every DBMS. For example:

- PostgreSQL `READ UNCOMMITTED` behaves like `READ COMMITTED`; PostgreSQL `REPEATABLE READ` is based on snapshot isolation and prevents phantoms under its snapshot, yet can still exhibit write skew.
- MySQL InnoDB `REPEATABLE READ` uses consistent read snapshots and locking reads/range locks with different behavior; you must distinguish plain `SELECT` from `SELECT ... FOR UPDATE`.
- SQL Server `READ COMMITTED` can use locking or RCSI depending on database settings; `SNAPSHOT` has update conflict detection; `SERIALIZABLE` uses appropriate range protection.
- Oracle `READ COMMITTED` uses statement-level read consistency; `SERIALIZABLE`/read-only transactions have different snapshot semantics and may return serialization or snapshot-related errors depending on the situation.

Do not conclude that a schedule is guaranteed to happen solely from the name of an isolation level. Check the documentation for the engine version, type of read (consistent read vs. locking read), SQL statements, constraints, and actual configuration.

## 18. Building a Conflict Graph Step by Step

Consider the schedule:

```text
S = r1(A), w2(A), r2(B), w3(B), r3(C), w1(C), c1, c2, c3
```

Proceed as follows:

1. List transactions: T1, T2, T3.
2. For item A: `r1(A)` before `w2(A)`, so add `T1 -> T2`.
3. For item B: `r2(B)` before `w3(B)`, so add `T2 -> T3`.
4. For item C: `r3(C)` before `w1(C)`, so add `T3 -> T1`.
5. Graph:

```text
T1 -----> T2 -----> T3
 ^                    |
 |____________________|
```

There is a cycle `T1 -> T2 -> T3 -> T1`; the schedule is not conflict-serializable.

When solving exercises, do not create an edge just because two transactions have operations close together. They must access the same item and at least one operation must be a write. Do not create edges based on commit order; edges are formed from the order of conflicting operations in the schedule.

## 19. Distinguishing Conflicts from Business Dependencies

A basic conflict graph considers read/write operations on the same item. However, a business invariant may depend on multiple rows or a predicate. Write skew is an example: two transactions write different rows, yet their decisions depend on a shared dataset.

Therefore, when analyzing an application:

- Identify items at the actual data level: a row, a key, a predicate, or a resource guard.
- Determine whether the invariant involves multiple items.
- Check whether locking individual rows is sufficient to protect the invariant.
- If needed, turn the invariant into a controllable conflict: a guard row, unique/exclusion constraint, conditional aggregate update, or serializable transaction.

A conflict graph over simple read/write items helps detect many anomalies, but it does not replace understanding business rules and predicate scopes.

## 20. Practice Questions

For each schedule below, determine: anomalies (if any), recoverable/cascadeless/strict, conflict serializability, and the edges of the precedence graph.

### Exercise 1

```text
S1 = r1(X), w1(X), c1, r2(X), c2
```

### Exercise 2

```text
S2 = w1(X), r2(X), c2, c1
```

### Exercise 3

```text
S3 = r1(X), r2(X), w2(X), c2, r1(X), c1
```

### Exercise 4

```text
S4 = r1(A), r1(B), r2(A), r2(B), w1(A), w2(B), c1, c2
```

Assume the invariant is that `A + B` must remain constant.

### Exercise 5

```text
S5 = w1(X), w2(X), a1, c2
```

### Exercise 6

```text
S6 = r1(X), r2(X), w1(X), w2(X), c1, c2
```

## 21. Suggested Answers

### Exercise 1

- T2 reads after T1 commits.
- No dirty read/write, no lost update.
- Graph has edge `T1 -> T2`, no cycle.
- Serial, strict, cascadeless, recoverable, and conflict-serializable.

### Exercise 2

- T2 reads a value written by T1 while T1 has not committed: dirty read.
- T2 commits before T1, so non-recoverable.
- Not cascadeless, not strict.
- Graph has `T1 -> T2`, no cycle; the schedule is still conflict-serializable.
- If T1 aborts, T2 has already committed a result based on an aborted value.

### Exercise 3

- T1 reads X the first time, T2 updates and commits, T1 re-reads and sees the new value: non-repeatable read.
- Graph has `T1 -> T2` from the first read and `T2 -> T1` from the later read.
- Has a cycle, so not conflict-serializable.
- No dirty read: T1's first read gets the initial value, and the later read occurs after T2 commits.
- The schedule is strict because T1 re-reads X only after T2 has committed; therefore it is also cascadeless and recoverable.

### Exercise 4

- T1 and T2 read the same snapshot and write two different items.
- No dirty read/write; the schedule is strict, cascadeless, and recoverable.
- Graph has `T1 -> T2` from `r1(B)` before `w2(B)` and `T2 -> T1` from `r2(A)` before `w1(A)`.
- Has a cycle; not conflict-serializable.
- If each transaction turns off one side of the invariant or transfers a corresponding amount, the final state can violate `A + B` or a multi-row rule. This is write skew.

### Exercise 5

- T2 writes X before T1 finishes: dirty write.
- Not strict.
- No read operations, so no dirty read; recovery semantics must be checked to handle the abort.
- Graph has only edge `T1 -> T2` because `w1(X)` occurs before `w2(X)`; no cycle, so conflict-serializable.
- No read operations, so the schedule is recoverable and cascadeless by the reads-from definition; it is still not strict due to the dirty write.

### Exercise 6

- Both transactions read X before writing.
- `w1(X)` before `w2(X)` and the reads before the writes create bidirectional dependencies.
- Can cause a lost update if T1/T2 write absolute values computed from the same stale value.
- Graph has cycle `T1 -> T2 -> T1`; not conflict-serializable.
- No dirty read in the schedule; dirty write depends on commit order: T2 writes X while T1 has not committed, so the schedule has a dirty write if T1 has not finished before `w2(X)`.

## 22. Checklist for Answering a Schedule Classification Problem

Present your answer using this template:

```text
1. Participating transactions: T1, T2, ...
2. Initial values and which transaction each read comes from.
3. Anomalies:
   - dirty read: yes/no
   - dirty write: yes/no
   - lost update: yes/no
   - non-repeatable read: yes/no
   - phantom: yes/no
   - read skew/write skew: yes/no
4. Recoverability:
   - recoverable: yes/no
   - cascadeless: yes/no
   - strict: yes/no
5. Conflict graph:
   - edges: ...
   - cycle: yes/no
   - conflict-serializable: yes/no
6. Does the final business invariant still hold?
7. Which isolation levels/DBMSs allow, block, or abort this schedule?
```

If the problem statement does not provide concrete values, state your assumptions clearly. For example, a lost update analysis needs to know whether each transaction writes an absolute value computed from a prior read or uses an atomic update. Write skew needs to know which rows the invariant depends on. Phantoms need to know the predicate and the re-executed query.

## 23. Common Misconceptions

**Interleaving means there is an anomaly.** Incorrect. An interleaved schedule can be serializable and strict.

**No dirty read means the schedule is safe.** Incorrect. Lost updates, read skew, and write skew can still occur.

**Recoverable means never reading uncommitted data.** Incorrect. A recoverable schedule can still have dirty reads; the condition is that the reading transaction commits only after the source writing transaction.

**Strict means serializable.** Incorrect. Write skew can be strict yet not conflict-serializable.

**A cycle in the graph means not view-serializable.** The direct valid conclusion is not conflict-serializable. View serializability is a broader concept.

**Two transactions writing two different rows cannot conflict.** There can still be read-write anti-dependencies and write skew if the write decision depends on data read by the other transaction.

**Commit order creates edges in the precedence graph.** No. Edges are created by the order of conflicting operations on the same item.

**Isolation levels with the same name behave identically across all DBMSs.** No. You must distinguish snapshot reads, locking reads, row versioning, and how the engine detects serialization anomalies.

**Every `UPDATE` on the same row creates a lost update.** No. `UPDATE SET x = x + 1` can be applied serially by the database to the current value; writing an absolute value from an old snapshot is the common risky pattern. The engine can also detect and abort conflicts.

## 24. Conclusion

Classifying execution schedules requires separating three questions: is data read/written at an unsafe time, is the commit order safe for recovery, and is the schedule equivalent to some serial order? Dirty read/write, lost update, non-repeatable read, phantom, read skew, and write skew describe different types of anomalies. Recoverable, cascadeless, and strict describe recovery safety levels; the conflict graph describes conflict serializability.

When working through a problem, trace the source of every read, check commit status at the time of each read/write, identify conflicting pairs, and build the graph. Finally, check business invariants and DBMS isolation semantics. This approach avoids hasty conclusions like "no dirty read means safe" or "strict means serializable", while accurately explaining why a schedule is allowed, blocked, or forces a transaction to retry.
