# Dependency Relationships Between Transactions on the Same Data

## 1. Why look at relationships between transactions?

Suppose a banking system has two transactions occurring nearly simultaneously:

- **T1:** withdraw 300,000 VND from account A.
- **T2:** transfer 200,000 VND from account A to account B.

Both need to access A's balance. If T1 and T2 run serially, each transaction can use the valid result of the preceding transaction. However, if both read the same old value, compute new balances separately, and write back, one update can overwrite and lose the other.

The problem is not merely “there are two concurrent transactions,” but **where they depend on each other, on which data, and in what order**.

In the transaction execution model, a **dependency** expresses an ordering or visibility constraint between operations belonging to different transactions. These relationships form the basis for analyzing:

- Is an interleaved execution schedule equivalent to serial execution?
- Which transaction read a value produced by which transaction?
- Which transaction overwrote another transaction's version?
- Is a decision made after reading old data still valid after another transaction writes new data?
- Which transaction must the isolation mechanism block, delay, abort, or retry?

Dependency analysis helps identify **lost update**, **dirty read**, **write skew**, constraint violations across row sets, and non-serializable execution schedules.

## 2. Concepts needed before building a graph

### 2.1. Transactions and operations

Denote **T1, T2, T3** as transactions. For a data object **X**, use the notation:

| Symbol | Meaning |
| --- | --- |
| `r1(X)` | T1 reads X. |
| `w1(X)` | T1 writes X. |
| `r2(X)` | T2 reads X. |
| `w2(X)` | T2 writes X. |
| `c1` | T1 commits. |
| `a1` | T1 aborts/rolls back. |

A transaction can consist of multiple operations and touch multiple objects. Example:

```text
T1: r1(A) -> w1(A) -> r1(B) -> w1(B) -> c1
T2: r2(A) -> w2(A) -> c2
```

Here both transactions share A, while only T1 accesses B.

A **data object** can be abstracted as a row, a logical key, a record, or a result set depending on the problem. In a real DBMS, conflict scope also depends on indexes, query predicates, range locks, predicate locks, and data constraints.

### 2.2. Execution schedule (schedule/history)

An **execution schedule** is the order of operations executed or observed by the system, preserving each transaction's internal order.

Example:

```text
T1: r1(X) -------- w1(X) -------- c1
T2: ------ r2(X) -------- w2(X) ----- c2

Interleaved schedule:
r1(X), r2(X), w1(X), w2(X), c1, c2
```

Two transactions can interleave and still complete accurately. What matters is whether their operations **conflict** and what dependency order they create.

### 2.3. Serial schedules and serializable schedules

- **Serial:** all of T1 finishes before T2 runs, or vice versa; no interleaved steps.
- **Interleaved:** steps of multiple transactions alternate.
- **Serializable:** the observable effect of the committed schedule is equivalent to some valid serial order under the serializability model under consideration.

A serializable schedule **does not need to execute completely serially**. It only needs its dependency relationships to be arrangeable into a consistent order. This is the foundation allowing a DBMS to maintain correctness while serving many concurrent requests.

## 3. When do two operations conflict?

In a *single-version* schedule model, two operations from **two different transactions** conflict when:

1. They access the **same data object**.
2. At least one operation is a **write**.

| Operation pair | Conflict? | Reason |
| --- | --- | --- |
| `r1(X)` and `r2(X)` | No | Two reads do not modify X. |
| `r1(X)` and `w2(X)` | Yes | T2's write can change the value T1 reads. |
| `w1(X)` and `r2(X)` | Yes | T2's read depends on when T1 writes X. |
| `w1(X)` and `w2(X)` | Yes | The order of the two writes determines the final value/version. |
| `w1(X)` and `w2(Y)`, X differs from Y | No in the simple model | Operations on independent data; still must check shared invariants or multi-row constraints. |

Do not equate “same table” with “same data”: two transactions updating two independent rows in the same table may not conflict directly. Conversely, two transactions updating two **different** rows can still affect the same business invariant, such as requiring at least one doctor on duty at all times.

## 4. Three primary types of dependencies

When discussing a transaction dependency graph, there are three key edge types: **write–read (WR)**, **write–write (WW)**, and **read–write (RW)**. The names indicate **the order of the operations involved**, not isolation levels.

### 4.1. Write–read (WR): a later transaction reads the write result of an earlier transaction

**T1 → T2** under WR occurs when T2 reads a data version written by T1.

```text
T1: w1(X = 120) ----------- c1
T2: ---------------------------- r2(X) [reads 120] --- c2

WR: T1 -> T2
```

T2 depends on the result produced by T1. If T1 committed before T2 read, this is normally a standard dependency: a later user sees the updated record.

However, if T2 reads T1's data **while T1 has not yet committed**, that is a **dirty read**:

```text
T1: w1(X = 120) ---------------- a1
T2: --------------- r2(X = 120) ----- c2
```

If T1 rolls back, T2 has used a value that was never finalized. Depending on commit order, this schedule can also be *non-recoverable*, because T2 committed based on the result of an aborted transaction.

**Note:** `w1(X)` appearing before `r2(X)` does not automatically mean T2 reads T1's version. In an MVCC system, T2 might read an older snapshot. To determine a true WR dependency, you must know **which version T2 reads**.

### 4.2. Write–write (WW): two transactions write the same object

**T1 → T2** under WW occurs when the version T2 writes comes after the version T1 writes in the version order of the same data item.

```text
T1: w1(X = 110) --- c1
T2: ----------------- w2(X = 130) --- c2

WW: T1 -> T2
```

Because both write X, update order matters. If the two writes were performed in reverse order, the outcome could differ.

For example, both statements write a value precomputed in the application:

```sql
-- T1, after previously reading 100:
UPDATE counters SET value = 110 WHERE id = 1;

-- T2, also previously read 100:
UPDATE counters SET value = 120 WHERE id = 1;
```

If T2 writes last, X equals 120; T1's addition of 10 was not retained. However, **a single WW edge alone is not enough to conclude a lost update occurred**. You must inspect prior reads and the entire schedule.

DBMSs normally coordinate write conflicts via locks or conflict detection. MVCC does not mean two transactions can simultaneously commit arbitrary writes to the same record without conflict handling.

### 4.3. Read–write (RW): a transaction read a version replaced by another transaction

**T1 → T2** under RW, also called an **anti-dependency**, occurs when T1 reads an older version of X and T2 creates a newer version of X in the relevant version order.

```text
Initial committed value: X = 100

T1: r1(X = 100) ----------------------- c1
T2: --------------- w2(X = 150) -- c2

RW: T1 -> T2
```

Meaning: for T1 to have read the old X while T2 produces the new X, T1's observation places it before T2 in an equivalent serial order. RW indicates a potential **decision based on stale data**.

For example, T1 reads available seat count to decide whether to accept a booking; T2 sells the seat and commits before T1 saves its decision. If T1 still relies on its stale read result, the original condition may no longer hold.

In a single-version schedule, we typically recognize RW from `r1(X)` occurring before `w2(X)`. In MVCC, an anti-dependency can exist based on **the version T1 read**, even when wall-clock timing of operations alone is insufficient to infer ordering. Therefore, you must distinguish operation timestamps from version relationships.

### 4.4. Quick-reference table for the three edge types

| Type | Form | Interpretation | Business example |
| --- | --- | --- | --- |
| **WR** | `w1(X) -> r2(X)` | T2 reads a value T1 created | Reading balance after a prior transaction deposits money |
| **WW** | `w1(X) -> w2(X)` | Two transactions write X in some order | Two requests updating the same profile |
| **RW** | `r1(X) -> w2(X)` | T1 relies on a version prior to T2's change to X | T1 confirms stock is available, T2 sells out the stock |

These are **directed edges**, not symmetric pairs. Reversing the arrow can completely change conclusions about serial ordering.

## 5. An example containing all three dependencies

Initially X = 100; T1 and T2 each want to add 10 to X.

```text
Time ->
T1: r1(X=100) -------- w1(X=110) -------- c1
T2: -------- r2(X=100) -------- w2(X=110) ------- c2
```

If both read 100, compute 110, and write 110, the final result is **110** instead of **120**.

Relationships in the single-version schedule:

1. `r1(X)` before `w2(X)` creates edge **RW: T1 → T2**.
2. `r2(X)` before `w1(X)` creates edge **RW: T2 → T1**.
3. `w1(X)` before `w2(X)` creates edge **WW: T1 → T2**.

The graph is bidirectional:

```text
        RW (T1 reads before T2 writes)
   +----------------------------+
   |                            v
  T1 --------------------------> T2
   ^              WW             |
   |                             |
   +-----------------------------+
          RW (T2 reads before T1 writes)
```

The two RW edges created **the cycle T1 → T2 → T1**. You cannot choose a serial order that places T1 before T2 while simultaneously placing T2 before T1. This signals a non-conflict-serializable schedule and is the formal view of **lost update** in this example.

If replaced with an atomic SQL increment:

```sql
UPDATE counters
SET value = value + 10
WHERE id = 1;
```

then the two contending writes on the same row are coordinated by the DBMS within the transactional engine context; both increments can be applied to yield 120, or one transaction must retry depending on the isolation level. At that point, application logic no longer uses the same stale value to overwrite.

## 6. Dependency graphs and serialization order

### 6.1. How to construct the graph

A **dependency graph** consists of:

- **Vertices:** each transaction T1, T2, T3...
- **Directed edge T1 → T2:** a conflict/version relationship exists requiring T1 to precede T2 in an equivalent serial order.

In the single-version model, the *precedence graph* (or *serialization graph* in introductory courses) is built from conflicting operation pairs on the same data. If T1's operation appears before T2's corresponding conflicting operation, add edge T1 → T2.

Example:

```text
T1: w1(A) ------- w1(B) ---------------- c1
T2: ------- r2(A) --------- w2(C) ------- c2
T3: ---------------- r3(B) -------- w3(C) ---- c3
```

Key edges:

- **T1 → T2** because T2 reads A after T1 writes A.
- **T1 → T3** because T3 reads B after T1 writes B.
- **T2 → T3** if T2 writes C before T3 writes C.

The graph is:

```text
T1 ----> T2 ----> T3
  \-------------->/
```

The graph **has no cycles**. An equivalent serial order is **T1, T2, T3**, even though the steps actually interleaved.

Conversely, if an edge **T3 → T1** appears, we have a cycle T1 → T2 → T3 → T1. No serial order satisfies every edge in that model.

### 6.2. The conflict-serializability criterion

For a single-version schedule modeled via read/write conflicts on identified objects:

> **A schedule is conflict-serializable if and only if its precedence graph has no cycles.**

Therefore, cycle checking is the standard way to prove whether a schedule is conflict-equivalent to a serial schedule.

This criterion applies within the **conflict-serializability model**. A non-conflict-serializable schedule can sometimes still be *view-serializable*; in an MVCC system, schedules must be analyzed using **actual versions**, read-from, and version order. You must not take SQL statement timestamps and mechanically apply single-version rules to every MVCC engine.

### 6.3. Reading cycles properly

A cycle indicates that transactions are constrained to precede one another in dependency relationships that cannot all be satisfied together. It does not necessarily mean **one transaction must wait on another transaction for a lock**.

Specifically:

- **Cycle in a dependency graph:** indicates the schedule is not serializable under the model being examined.
- **Deadlock in a wait-for graph:** transactions are waiting on each other's resources in a cycle and cannot progress without breaking the cycle.

Both graphs relate to concurrency, but their vertices and edges have different meanings. **Serializability** can be enforced via conflict detection and transaction abort, not solely by lock waiting.

## 7. Anomalies viewed through dependency relationships

### 7.1. Dirty read: depending on unconfirmed data

```text
T1: w1(price=90) --------------------- a1
T2: ---------------- r2(price=90) -------- c2
```

T2 has **WR T1 → T2**, but T1's source version has not committed and eventually rolls back. If T2 committed, its result may depend on invalid data.

Normally, `READ COMMITTED` and stronger levels in relational DBMSs prevent dirty reads. However, isolation level names and engine implementations must be understood per system.

### 7.2. Non-repeatable read: the same transaction sees different versions

```text
T1: r1(X=10) ----------------------- r1(X=15) --- c1
T2: ----------- w2(X=15) --- c2
```

T1 reads X twice and observes two values. In the single-version schedule model, there is RW **T1 → T2** from the first read and WR **T2 → T1** from the second read; this bidirectional pair forms a cycle.

If T1 is given a stable snapshot and reads version X=10 both times, the observation differs. That is why you must know the isolation level and snapshot behavior before predicting results.

### 7.3. Lost update: two transactions modify the same object using a stale value

```text
Initial: stock = 10
T1: reads 10; computes 10 - 3 = 7
T2: reads 10; computes 10 - 4 = 6
T1: writes 7; commits
T2: writes 6; commits
```

The final result is 6, whereas if both valid deductions were applied serially, inventory should be 3. Bidirectional RW edges appear because both transactions read the old version and then wrote.

Common preventions: conditional updates within a single SQL statement, `SELECT ... FOR UPDATE` depending on the DBMS, optimistic locking via a version column, or a stronger isolation level.

### 7.4. Write skew: RW edges between transactions writing **different rows**

Suppose a hospital requires **at least one of doctors A and B to be on duty at all times**. Initially both A and B are on duty:

```text
T1 reads: A=true, B=true     -> decides to take A off duty
T2 reads: A=true, B=true     -> decides to take B off duty

T1 writes A=false
T2 writes B=false

T1 commits
T2 commits

Result: A=false, B=false
```

Dependency edges:

- T1 read B=true before T2 wrote B=false: **RW T1 → T2**.
- T2 read A=true before T1 wrote A=false: **RW T2 → T1**.

There is no direct WW conflict, because T1 only writes A while T2 only writes B. Yet the graph has a cycle:

```text
  T1 ---- RW ----> T2
   ^               |
   |               |
   +----- RW ------+
```

This is a classic example of **write skew**: some snapshot isolation implementations allow both transactions to commit because they do not write the same row, even though the overall invariant is broken.

Fixes include using `SERIALIZABLE` with retries, locking a shared coordination resource, or redesigning how the invariant is stored so the DBMS enforces it via constraints or conditional writes. Simply adding `BEGIN` and `COMMIT` without changing conflict handling may not solve it.

### 7.5. Phantom: dependency on **a set of rows matching a predicate**

T1 runs:

```sql
SELECT COUNT(*)
FROM bookings
WHERE room_id = 7
  AND state = 'CONFIRMED';
```

Then T2 inserts a new booking with the same `room_id` and `state` and commits. When T1 recounts, the count may increase.

Logically, T1 read **the dataset satisfying the predicate**, while T2 created a new row belonging to that set. The dependency cannot be expressed solely using “the same pre-existing row ID.” Serializable implementations or predicate/range locks must account for result sets that can appear or disappear.

A system relying purely on row locks for currently visible rows may fail to protect a “no rows match this condition” check against new inserts, depending on the lock type and engine.

## 8. Dependencies in MVCC

**Multi-Version Concurrency Control (MVCC)** manages multiple logical versions of a record. Instead of reading a single storage location holding one value at all times, a transaction reads the version matching its snapshot.

Visualization:

```text
X^0 = 100   (committed version)
   |
   +-- T2 creates X^2 = 130 and commits
   |
   +-- T1 still reads X^0 = 100 because T1's snapshot is older
```

T2's write may have committed before T1 **in wall-clock time** read X. Yet if T1's snapshot does not include T2, T1 still sees the older version.

Therefore, when analyzing MVCC transactions, you must track:

1. **Which version** of X did the transaction read?
2. **Which transaction** created that version?
3. What is the **version order** of writes to X?
4. Which transaction read an older version and which transaction wrote a subsequent version?
5. Which transactions committed, aborted, or overlapped?

From this, WR, WW, and RW edges are formed according to version relationships.

### 8.1. Read-from is not the same as “write ran earlier”

Suppose:

```text
T0 committed X^0 = 100
T2 creates and commits X^2 = 200
T1, with an older snapshot, reads X^0 = 100
```

T1 does not have a WR dependency from T2 merely because T2 wrote X before T1 ran its `SELECT`. T1 reads from T0's version. The fact that T1 did not see X^2 creates an appropriate RW/anti-dependency between T1 and the updating transaction in the version model.

### 8.2. Is snapshot isolation the same as serializable?

No. **Snapshot isolation (SI)** typically lets each transaction read a consistent snapshot and checks concurrent write conflicts. This eliminates many anomalies, yet can allow write skew when two transactions read the same condition and write **two disjoint sets of rows**.

**Serializable Snapshot Isolation (SSI)** is a family of techniques that tracks dangerous dependency structures—especially RW edges—to prevent non-serializable schedules. The DBMS may abort one transaction and require the application to retry. You must not infer SSI merely because an engine “uses MVCC” or has an isolation level named `REPEATABLE READ`.

## 9. Relationship between dependencies and recoverability

Not every dependency issue is a serializability issue. Beyond result ordering, the system must also handle whether source transactions **commit or roll back**.

### 9.1. Recoverable schedule

A schedule is **recoverable** if whenever T2 reads a value written by T1, T2 **does not commit before T1 commits**. If T1 eventually aborts, T2 must not have committed based on that result.

Example of a non-recoverable schedule:

```text
w1(X) -> r2(X) -> c2 -> a1
```

T2 committed based on a change aborted by T1. The DBMS cannot simply roll back T2 like an open transaction.

A recoverable schedule that still risks cascading rollback:

```text
w1(X) -> r2(X) -> a1 -> a2
```

T2 read T1's unconfirmed data. When T1 aborts, T2 must abort to avoid keeping an invalid value; if multiple transactions read in a chain, **cascading rollback** can occur.

### 9.2. Cascadeless and strict

- **Cascadeless:** a transaction only reads values written by another transaction **after the writing transaction has committed**. This avoids cascading rollbacks from dirty reads.
- **Strict:** disallows other transactions from reading **or overwriting** a value written by an unfinished transaction until that writer commits or aborts. This is a stronger condition on same-data conflicts in standard schedule theory.

The standard relationship can be summarized as:

```text
Strict  =>  Cascadeless  =>  Recoverable
```

A strict schedule does not automatically prove serializability; the two properties address different concerns. Likewise, a serializable schedule can still have recoverability problems if it allows reading from uncommitted transactions with a dangerous commit order.

### 9.3. Dirty write

A **dirty write** occurs when T2 overwrites data that T1 wrote but has not yet committed. If T1 later rolls back, restoring the proper version becomes complex and breaks the meaning of “which transaction owns which change.”

Transactional DBMSs normally prevent or strictly coordinate dirty writes. When studying dependencies, do not look only at dirty reads; **the order of writes before commit** also affects recovery safety.

## 10. Dependencies and locking mechanisms

When two transactions have the potential to create conflicting edges, the DBMS can use locks to force them into a safe order.

### 10.1. Shared and exclusive locks

In the classic locking model:

- **Shared lock (S):** allows multiple transactions to read the same data.
- **Exclusive lock (X):** protects write operations, typically conflicting with other S/X locks on the same object.

| Held | Request S | Request X |
| --- | --- | --- |
| S | Usually compatible | Usually must wait |
| X | Usually must wait | Usually must wait |

This is an intuitive table for the basic S/X lock model; real DBMSs include many additional lock types such as intention locks, update locks, index-range locks, and predicate locks, as well as lock-free reads via MVCC.

### 10.2. Two-phase locking (2PL)

**Two-phase locking** requires a transaction to have a growing phase (acquiring locks) and a shrinking phase (releasing locks), acquiring no new locks once it has begun releasing. Under the classic locking model with appropriate assumptions, **2PL guarantees conflict-serializability**, because the lock timeline establishes a consistent transaction order.

In **strict 2PL**, write locks are typically held until commit/abort, preventing other transactions from observing or overwriting unconfirmed data. Holding locks can cause lock waits and deadlocks; the DBMS must detect deadlocks or apply timeout/abort policies.

### 10.3. Locking reads before updating

An SQL pattern to lock a record before making a decision:

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = 101
FOR UPDATE;

-- If funds are sufficient, the application updates within the same transaction.

UPDATE accounts
SET balance = balance - 300000
WHERE id = 101;

COMMIT;
```

`FOR UPDATE` is supported by many DBMSs with differences in syntax and behavior. This pattern can make other transactions wait when contending on record 101. However, locking an existing record **does not automatically protect** invariants spanning multiple rows or rows that might be inserted in the future.

## 11. Dependencies and optimistic control

When conflicts are rare, you can let transactions read and attempt to write, and then **detect whether the version changed** instead of holding long locks up front.

Example profile table with a `version` column:

```sql
-- T1 already read version = 4 along with profile data.

UPDATE customer_profiles
SET display_name = :new_name,
    version = version + 1
WHERE customer_id = :id
  AND version = 4;
```

If the updated row count is 1, the expected version still matched at the time the write ran. If it is 0, the record may have been modified by someone else or no longer exists; the application must report a conflict, re-read, or retry according to business rules.

This mechanism detects **WW/lost update** on a single versioned object. However, if T1 and T2 read a shared constraint spanning **multiple different rows**, checking only the version of each written row can still miss **RW anti-dependencies** leading to write skew.

To protect global invariants, you may need data constraints, a single aggregate record to contend on the same resource, appropriate locks, or `SERIALIZABLE`.

## 12. From dependency graphs to business design

Consider a meeting room problem allowing at most 10 registrants for a session. Two transactions T1 and T2 run:

```text
T1: SELECT COUNT(*) -> 9; if < 10, INSERT member A.
T2: SELECT COUNT(*) -> 9; if < 10, INSERT member B.
```

If both read 9 and insert, the final count is 11, violating the cap. The two transactions insert **two different rows**, so locking only existing registration rows may be insufficient.

Dependency model of the problem:

- T1 reads the registration set, T2 inserts a new row into the set T1 just read ⇒ **RW T1 → T2** at the predicate level.
- T2 reads the registration set, T1 inserts a new row into the set T2 just read ⇒ **RW T2 → T1**.
- The cycle indicates the two decisions cannot both fit into a valid serial schedule when both conclude a spot is available.

Design directions:

**Approach A — Put the limit into a single conditionally updated row.**

```sql
BEGIN;

UPDATE sessions
SET registered_count = registered_count + 1
WHERE session_id = :session_id
  AND registered_count < capacity;

-- Proceed only if exactly 1 row was updated.
INSERT INTO registrations (session_id, user_id)
VALUES (:session_id, :user_id);

COMMIT;
```

This turns predicate-limit contention into contention on a single `sessions` row. You must use a single transaction for incrementing the count and inserting the registration, keep the count consistent with registrations, and handle duplicate registrants with an appropriate `UNIQUE` constraint.

**Approach B — Serializable.** Run the check and insert inside a serializable transaction and retry the entire transaction when the DBMS reports a serialization error. In some cases, the application can surface a conflict instead of waiting indefinitely.

**Approach C — Lock a representative object.** Lock the `sessions` row before counting and inserting, ensuring all registration write paths obey that locking protocol—not just locking some existing registration rows.

The choice depends on traffic volume, how easily the invariant can be expressed, and the specific DBMS; no single approach solves every problem without verification.

## 13. Common misconceptions when reading dependencies

### “Two transactions editing two different rows are independent”

Not necessarily. They can rely on the same multi-row condition, forming an RW cycle such as write skew. You must examine **the entire dataset read**, not just the records written.

### “Having a dependency edge means there is a bug”

No. A correct serial schedule still has plenty of edges—for example, T1 updates a balance and then T2 reads T1's committed result. What matters is checking for **cycles, commit status, versions read, and invariants**.

### “Having a cycle means a deadlock is occurring”

No. A cycle in a dependency graph represents unsatisfiable ordering requirements; a deadlock represents a **resource wait cycle**. A non-serializable schedule can complete with no deadlock at all.

### “Just wrapping code in a transaction avoids lost updates”

No. Transactions provide atomicity and configured isolation guarantees. Under suitable isolation levels and access patterns, two transactions can still read an old value and overwrite each other. You need atomic relative updates, locks, version checks, or a stronger isolation level.

### “A snapshot is always the newest image”

No. A snapshot can be fixed per transaction or per statement depending on the DBMS and isolation level. A query can see an older committed version even though another transaction just committed a newer version.

### “A precedence graph from SQL statement order always describes MVCC accurately”

No. Under MVCC, **read-from** and **version order** determine the true dependencies; the wall-clock execution order of a `SELECT` and an `UPDATE` is not enough to conclude which version was read.

## 14. Practical workflow for analyzing conflicts

When investigating a concurrency data bug, you can follow these steps:

1. **State the business invariant:** e.g., inventory is non-negative, a seat has at most one valid booking, registrants do not exceed capacity.
2. **List competing transactions:** what rows/predicates each transaction reads and what it writes.
3. **Record the exact version read or value observed:** the same `SELECT` at different isolation levels can return different results.
4. **Mark WR, WW, and RW edges:** pay attention to both individual records and predicates over row sets.
5. **Draw the directed graph:** check for cycles in the model and verify commit/abort states.
6. **Check DBMS mechanisms:** do the isolation level, MVCC, locking, constraints, and serialization errors allow both transactions to commit?
7. **Choose the right protection:** conditional atomic updates, constraints, optimistic locking, shared locks, or serializable.
8. **Define failure paths:** if the DBMS aborts a transaction or the network drops at commit, can the application safely retry and distinguish duplicate requests?

The following table suggests which edges to watch in common problems:

| Problem | Relationships to inspect | Commonly useful mechanism |
| --- | --- | --- |
| Two users increment the same balance via read–compute–write | Bidirectional RW; WW | `SET balance = balance + ...`; version check; lock. |
| One transaction reads uncommitted data | WR from an uncommitted transaction | Prevent dirty reads via appropriate isolation. |
| Two employees edit the same record | WW, RW | Optimistic locking or row lock. |
| Two doctors take themselves off duty | RW on the read rows | Serializable, shared lock, or redesigned invariant model. |
| Two users book the same seat | WW on the seat or RW on available-seat predicate | Unique constraint, conditional write, transaction. |
| Two users register for the last spot | RW at set/predicate level; possibly WW if using a shared counter | Conditional counter, serializable, or representative lock. |

## 15. Practice exercises on analyzing schedules

### Exercise 1 — Acyclic schedule

Given the schedule:

```text
r1(A), w1(A), r2(A), w2(B), c1, c2
```

- `w1(A)` before `r2(A)` creates edge **WR T1 → T2**.
- Operations on B do not conflict with operations on A.
- There is no reverse edge T2 → T1, so the graph has no cycles.

In the single-version conflict-serializability model, the schedule is equivalent to the serial order **T1 then T2**. However, if `r2(A)` read T1's uncommitted value, recoverability must also be checked; the schedule above lists `c1` after `r2(A)`, so whether T2 performed a dirty read depends on the allowed read model.

### Exercise 2 — Bidirectional dependencies

Given the schedule:

```text
r1(A), r2(B), w1(B), w2(A), c1, c2
```

- `r1(A)` before `w2(A)`: **RW T1 → T2**.
- `r2(B)` before `w1(B)`: **RW T2 → T1**.

The graph has a cycle. You cannot order T1 before T2 while simultaneously ordering T2 before T1; the schedule is not conflict-serializable in the single-version model.

### Exercise 3 — Overwrite after commit

Given:

```text
w1(X), c1, r2(X), w2(X), c2
```

- T2 reads the version committed by T1: **WR T1 → T2**.
- T2 writes a new version of X after T1: **WW T1 → T2**.
- No reverse edge.

There are dependencies, yet no obvious flaw. This can be a valid schedule equivalent to **T1 → T2**.

### Exercise 4 — On-call room

T1 reads A/B and writes `A=false`. T2 reads A/B and writes `B=false`. Both commit even though A/B both started as `true`.

- Do the two transactions have a WW conflict on the same row? **No.**
- Is there a bidirectional RW relationship? **Yes**, because each transaction reads the row the other modifies.
- Is a mechanism that only prevents two transactions from writing the same row sufficient? **No**, because the invariant spans both A and B.

This exercise clearly separates **direct write conflicts** from **read–write dependencies in a business decision**.

## 16. Connecting the model to concurrency control

Dependency relationships answer the question: **“In what order did transactions observe and modify each other's data?”** The concurrency control subsystem uses relevant information to decide when to allow reads, when to lock or create versions, when to commit, and when to abort.

A system can run many transactions interleaved and remain correct, provided the dependencies of committed transactions satisfy the required isolation guarantee. Conversely, a sequence of SQL statements that “succeeds” at the statement level can still produce incorrect results if transactions read stale versions, wrote to different objects, and broke a shared invariant.

When designing or debugging concurrent applications, move from **invariants**, to **the dataset each transaction reads/writes**, then to **the WR/WW/RW graph**, and finally select the transaction mechanism suited to the DBMS in use.
