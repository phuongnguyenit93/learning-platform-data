# Recoverable Schedules and the Risk of Cascading Aborts

## 1. Context: interleaved transactions and mutual dependencies

When multiple transactions access the same database, the DBMS commonly interleaves their operations to increase resource utilization and reduce waiting time. One transaction may read data while another is modifying that data. This interleaved order is called an **execution schedule** (*schedule* or *history*).

Not every execution schedule is safe when failures occur. A particularly dangerous issue is when one transaction **reads the uncommitted result** of another transaction, uses that result for computation, and then writes further data or even commits. If the first transaction aborts, decisions built on its data can become invalid.

For example, order transaction T1 is preparing to reduce inventory from 10 to 7 without having committed yet. Transaction T2 reads inventory as 7 and calculates a restocking plan. Afterward T1 rolls back, and inventory returns to 10. The result T2 computed from 7 no longer has a valid basis in the committed state.

From the question “**What happens if the transaction that produced the data rolls back?**”, concurrency control theory distinguishes three important levels:

- **Recoverable schedule:** a transaction that read another transaction's result may not commit before the data-providing transaction commits.
- **Cascadeless schedule / ACA (Avoids Cascading Aborts):** a transaction only reads another transaction's result after that result has been committed.
- **Strict schedule:** a transaction neither reads nor overwrites data that another transaction has written but not yet committed or aborted.

These three concepts belong to the **transaction execution model**, explaining safe rollback capability and recovery cost. They do not mean the same thing as *serializability*, *durability*, or crash recovery after a server failure.

### 1.1. When can a transaction fail?

A transaction can be aborted because:

- The application detects that a business condition is no longer valid.
- The database detects a constraint violation such as `UNIQUE` or `CHECK`.
- A deadlock causes one transaction to be chosen as the victim.
- A conflict under a strong isolation level causes a serialization failure.
- The application explicitly calls `ROLLBACK`.
- Infrastructure failures force the system to abort uncommitted transactions.

Precisely because failures can happen at many points, an execution schedule must also be evaluated in the case where **the data-producing transaction aborts before it can commit**.

## 2. Notation for an execution schedule

To describe schedules precisely, use the following notation:

| Symbol | Meaning |
|---|---|
| `T1`, `T2`, `T3` | Distinct transactions |
| `r1(X)` | T1 reads data item X |
| `w1(X)` | T1 writes data item X |
| `c1` | T1 commits successfully |
| `a1` | T1 aborts or rolls back completely |
| `r2(X) <- w1(X)` | T2 reads the version of X written by T1 (*reads-from dependency*) |

A schedule can be written left to right:

~~~text
S = w1(X)  r2(X)  c1  c2
    ------> time ------->
~~~

In this schedule, T1 writes X, T2 reads the value of X written by T1, T1 commits, and only then does T2 commit.

Each transaction has its own internal operation order. When combining transactions into a schedule, the system can interleave operations across transactions but must preserve the order defined within each transaction.

### 2.1. “Reads-from” is the most important relationship

Suppose the initial value of X is 100:

~~~text
T1: w1(X = 120) -------- c1
T2:          r2(X = 120) -------- c2
~~~

If T2 actually reads the value 120 produced by T1, we have the relationship:

~~~text
T1 --provides version of X--> T2
~~~

T2 has a **data dependency** on T1. If T1 rolls back, the value 120 does not exist in valid commit history; therefore, decisions T2 made from 120 must be re-evaluated.

Distinguish this from the case where T2 reads an **older committed version** of X in an MVCC system even though T1 has a newer uncommitted version. In that case, T2 has no *reads-from* dependency on T1's uncommitted change merely because both transactions accessed row X.

A read within the same transaction of data that the same transaction just wrote also creates no rollback dependency between two different transactions.

### 2.2. Dirty read is the condition that can create dangerous dependencies

A **dirty read** occurs when T2 reads a version written by T1 while T1 has not yet committed.

~~~text
Previously committed value: X = 100

T1: BEGIN -- w1(X = 120) ------------------- ?
T2:                  r2(X = 120) -- continues processing
~~~

The question mark represents T1's unknown ending. If T1 commits, the value 120 eventually becomes valid. If T1 aborts, T2 has used data that never became a committed state.

However, **a dirty read alone does not automatically make a schedule non-recoverable**. Recoverability also depends on **the commit order** of T2 relative to T1.

## 3. Recoverable schedule

### 3.1. Definition

A schedule is **recoverable** if for every pair of distinct transactions Ti and Tj, whenever Tj reads a value written by Ti, Tj may only commit **after Ti has committed**.

Written concisely:

\[
T_j\ \text{reads-from}\ T_i
\quad\land\quad
c_j\ \text{occurs}
\quad\Longrightarrow\quad
c_i < c_j
\]

Here `<` is the chronological ordering relation in the schedule, not a data value comparison.

If Ti aborts, Tj—having read Ti's uncommitted data—cannot validly commit under this condition. Tj must be aborted or reprocessed by an appropriate mechanism.

**Recoverable only requires a safe commit order for read dependencies. It can still allow Tj to read Ti's uncommitted data.** This explains why recoverable schedules do not yet avoid cascading aborts.

### 3.2. A recoverable schedule that still has a dirty read

Consider the schedule:

~~~text
S1 = w1(X)  r2(X)  c1  c2

Time -->
T1: [w1(X)] ---------------- [COMMIT]
T2:            [r2(X)] ---------------- [COMMIT]
~~~

T2 reads T1's uncommitted data. However, T1 commits before T2, so by the time T2 commits, the data-providing transaction has already been confirmed. This is a **recoverable schedule**.

This safety is still fragile when an error occurs:

~~~text
S1' = w1(X)  r2(X)  a1  a2
~~~

After T1 aborts, T2 is forced to abort because it used a value that is no longer valid. The schedule is able to maintain safe commit ordering because T2 has not committed, yet it creates **cascading rollback** and wastes the work T2 already performed.

### 3.3. Non-recoverable schedule

~~~text
S2 = w1(X)  r2(X)  c2  a1
~~~

| Order | Event | Consequence |
|---:|---|---|
| 1 | T1 writes X without committing | X is a temporary version |
| 2 | T2 reads X from T1 | T2 depends on T1 |
| 3 | T2 commits | T2 confirms its result based on temporary X |
| 4 | T1 aborts | The value of X that T2 used is invalidated |

Because T2 already committed, **T2's ROLLBACK normally cannot undo** committed work the way it would for an open transaction. The system may need compensating business actions, data repair, or reconciliation outside the original transaction. There is no safe commit order matching T2 reading from T1.

Even if T1 eventually commits as well, the schedule `w1(X) r2(X) c2 c1` is still classified as **non-recoverable** by definition because T2 committed before T1. Evaluation is based on **whether the system can handle T1 failing**, not merely inspecting the final outcome of a lucky run.

### 3.4. Recoverable does not mean “recoverable after a server crash”

In schedule theory, *recoverable* is a property of **commit ordering for dependent-read transactions**. It differs from:

- **Crash recovery:** using transaction logs, checkpoints, and redo/undo to restore state after a process or server stops unexpectedly.
- **Durability:** committed data persists according to DBMS and storage configuration guarantees.
- **Backup/restore:** restoring data from backups.
- **Compensating transaction:** creating a new business action to offset a committed change, rather than rolling back a finished transaction intact.

A database with a solid WAL still cannot automatically turn a schedule that allows T2 to commit based on T1's uncommitted data into a recoverable schedule. That is the responsibility of design and concurrency control mechanisms.

## 4. How do cascading aborts form?

### 4.1. From one failed transaction to many affected transactions

Suppose T1 updates X; T2 reads X and writes Y; T3 reads Y and writes Z:

~~~text
S3 = w1(X)  r2(X)  w2(Y)  r3(Y)  w3(Z)  a1  a2  a3

      X                Y                 Z
     T1  -----------> T2  ------------> T3
      |                |                 |
      +-- aborts ----- +-- must abort -- +-- must abort
~~~

T2 has not committed, yet its output Y depends on X created by T1. When T1 aborts:

1. T1's change to X is no longer valid.
2. T2 relied on uncommitted X to produce Y, so T2 must abort or recompute in a new transaction.
3. T3 read uncommitted Y from T2, so T3 must also abort or redo its work.
4. The work of T2 and T3 is wasted even though their own statements encountered no data errors.

This is a **cascading abort**, also called *cascading rollback*: one rollback decision triggers the abort of many dependent transactions.

A chain does not have to be a single branch. If multiple transactions read uncommitted data from T1, each transaction can spawn further dependencies:

~~~text
                     T2 ----> T4
                   /   \
T1 (aborts) ------      T5
                   \
                     T3 ----> T6 ----> T7
~~~

One abort in T1 can impact an entire tree of directly or indirectly dependent uncommitted transactions.

### 4.2. Business illustration

An ordering system has these transactions:

- **T1:** adjusts available warehouse stock without committing yet.
- **T2:** reads the adjusted stock from T1 to compute a packing plan.
- **T3:** reads the packing plan written by T2 to schedule delivery.

Suppose T1 rolls back due to an inventory rule violation. If T2 and T3 read uncommitted data, they are relying on information the database subsequently invalidates. Dependent work must be canceled or redone; if they already emitted events or called external services, a database rollback cannot automatically retract those side effects.

This scenario shows the problem is not just correctness. **Wasted execution cost and latency increase** when many transactions must reprocess due to a single root failure.

### 4.3. Risk grows as dependency depth and breadth increase

We can represent the relationship as a graph:

- Each **node** is a transaction.
- Edge `Ti → Tj` means Tj read a value written by Ti.
- If Ti aborts, uncommitted transactions in the subgraph reachable from Ti may also have to abort.

In an idealized model, if the graph fans out widely and spans many layers, a single failure can waste a huge amount of work. The higher the dependency count, the greater the potential waste.

Do not confuse this read-dependency graph with the full *conflict graph* used to check serializability; the conflict graph also includes other read–write and write–write relationships.

### 4.4. Recoverable schedules can still suffer cascading aborts

The schedule `w1(X) r2(X) w2(Y) r3(Y) a1 a2 a3` **contains no dependent transaction committing before its data source**. Hence it does not violate the commit condition of recoverability; however, it clearly fails to avoid cascading aborts.

This is why real systems usually desire stronger protection than **recoverable**, specifically **cascadeless**.

## 5. Cascadeless schedule

### 5.1. Definition

A schedule is called **cascadeless** or **ACA – Avoids Cascading Aborts** if a transaction only reads a value written by another transaction **after the writing transaction has committed**.

For every case where Tj reads a value written by Ti:

\[
T_j\ \text{reads-from}\ T_i
\quad\Longrightarrow\quad
c_i < r_j(X)
\]

Here the condition is placed at **read time**, stronger than the recoverable condition placed at the dependent transaction's commit time.

No transaction is permitted to take another transaction's **uncommitted value** as input. Therefore, when Ti aborts, other transactions are never forced to roll back merely because they read an uncommitted version of Ti.

### 5.2. Comparing two similar schedules

**Schedule A – recoverable but not cascadeless:**

~~~text
w1(X)   r2(X)   c1   c2
        ^
        T2 reads X before T1 commits
~~~

**Schedule B – cascadeless:**

~~~text
w1(X)   c1   r2(X)   c2
               ^
               T2 reads only after T1 has committed
~~~

Both A and B have commit order T1 before T2. Yet only B avoids reading uncommitted data.

### 5.3. Why does cascadeless imply recoverable?

If T2 only reads T1's result **after `c1`**, and T2 commits after its own read, then `c1` clearly occurs before `c2`. Therefore:

\[
\text{Cascadeless} \Longrightarrow \text{Recoverable}
\]

The converse is **not true**: schedule `w1(X) r2(X) c1 c2` is a counterexample that is recoverable yet not cascadeless.

### 5.4. How are dirty reads avoided?

Two common mechanisms:

**Method 1 – reads wait until the writer commits/aborts**

~~~text
T1: w1(X) ----------------- c1
T2:       r2(X) requested
          [waits for T1] --- r2(X) --> c2
~~~

An appropriate locking mechanism can prevent T2 from reading a version being written by T1 before commit.

**Method 2 – read the previously committed version (MVCC)**

~~~text
Committed version X=100
T1 creates version X=120 but has not committed yet
T2 reads X=100 from a valid snapshot
T1 commits or aborts afterward
~~~

In this case, T2 does not have to wait on T1 to read the older committed version, yet it also **does not read the uncommitted version** created by T1. Visibility depends on each engine's isolation level and snapshot rules.

Both methods aim to avoid dirty-read dependencies. However, avoiding dirty reads does not guarantee all concurrent business rules; lost updates, write skew, and multi-row invariants are separate problems.

## 6. Strict schedule

### 6.1. Definition

A schedule is called **strict** if after Ti writes X, no other transaction may **read or write X** until Ti **commits or aborts**.

~~~text
w1(X) -------- c1/a1 -------- r2(X) or w2(X)
       ^ forbid other transactions from reading/writing X here ^
~~~

In other words, a **value written by an unfinished transaction** must be protected from both:

1. **Dirty read:** reading Ti's uncommitted value.
2. **Dirty write:** overwriting data that Ti wrote while Ti has not finished.

A strict schedule adds protection for **write–write** operations on top of cascadeless.

### 6.2. Why must dirty writes be prevented?

Suppose initially `X = 10`:

~~~text
T1: w1(X = 20) ---------------- a1
T2:            w2(X = 30) ---------------- c2
~~~

T2 writes X=30 while T1's change X=20 is still uncommitted. If T1 rolls back, the recovery manager must ensure **T1's undo does not accidentally erase T2's valid update**. Layering multiple unfinished writes onto the same data item complicates recovery logic and risks subtle bugs if mishandled.

A strict schedule avoids that situation:

~~~text
T1: w1(X = 20) ---- a1
T2:              [waits] ---- w2(X = 30) ---- c2
~~~

Only after T1 aborts is T2 allowed to write X; T2 starts from a state the database has validly restored.

Mainstream transactional DBMSs normally do not let two transactions arbitrarily overwrite the same uncommitted record without lock or conflict coordination.

### 6.3. Strict implies cascadeless

If no other transaction may read X while the transaction writing X is still unfinished, then a transaction cannot read that transaction's **uncommitted value**. If the writing transaction aborts, the uncommitted version is discarded; if it commits, the version is confirmed before any other transaction reads it.

Therefore, under the standard transactional read/write schedule model:

\[
\text{Strict} \Longrightarrow \text{Cascadeless}
\Longrightarrow \text{Recoverable}
\]

Neither converse holds.

### 6.4. Cascadeless does not guarantee strict

Schedule:

~~~text
S4 = w1(X)  w2(X)  c1  c2
~~~

No transaction reads uncommitted data, so the schedule satisfies the **cascadeless** condition based on read relationships. Yet T2 overwrites X while T1 is still unfinished, so it is **not strict**.

This schedule is a theoretical example to distinguish definitions. Many real DBMSs block or resolve write–write conflicts rather than allowing such a raw schedule directly.

### 6.5. Strict does not force all transactions to run serially

Example:

~~~text
T1: w1(X) ----------------- c1
T2:     w2(Y) ---- c2
~~~

T1 writes X and T2 writes Y—different data items. The two transactions can interleave and T2 can commit before T1 while the schedule remains strict, because T2 neither reads nor writes T1's uncommitted version of X.

Strict means **protecting conflicts on unfinished data**, not forcing the system to run only one transaction at a time.

## 7. Relationship among the three schedule classes

~~~text
+----------------------------------------------------------+
|                 RECOVERABLE SCHEDULES                    |
|   Allows uncommitted reads, but must obey the commit     |
|   order of read-from dependencies.                       |
|                                                          |
|    +----------------------------------------------+      |
|    |               CASCADELESS / ACA              |      |
|    |  Does not read another transaction's         |      |
|    |  uncommitted data.                           |      |
|    |                                              |      |
|    |      +-------------------------------+       |      |
|    |      |            STRICT             |       |      |
|    |      |  Neither reads nor overwrites |       |      |
|    |      |  unfinished writes.           |       |      |
|    |      +-------------------------------+       |      |
|    +----------------------------------------------+      |
+----------------------------------------------------------+
~~~

| Property | Recoverable | Cascadeless | Strict |
|---|---|---|---|
| Dependent transaction must commit after data provider | Yes | Yes | Yes |
| Forbids reading uncommitted data from another transaction | Not required | Yes | Yes |
| Avoids cascading aborts caused by dirty reads | Not guaranteed | Yes | Yes |
| Forbids overwriting data written by an unfinished transaction | Not required | Not required | Yes |
| Simplifies undo management for overlapping writes | Not guaranteed | Not guaranteed | Yes |
| Automatically guarantees serializability | No | No | No |

**A strict schedule can still be non-serializable**, and a conflict-serializable schedule can still be non-recoverable. The two groups of properties must be evaluated separately.

## 8. How does recoverability differ from serializability?

### 8.1. Two completely different questions

**Serializability** asks:

> Is the effect of the schedule of completed transactions equivalent to some valid serial execution order?

**Recoverability** asks:

> If transaction Ti aborts, can there be a transaction Tj that already committed after previously using Ti's uncommitted result?

Serializability focuses on **the correctness of read/write ordering relative to a serial schedule**. Recoverability focuses on **commit order and read dependencies**, especially when rollbacks occur.

### 8.2. Serializable yet non-recoverable is possible

Consider the schedule:

~~~text
S5 = w1(X)  r2(X)  c2  c1
~~~

Looking at conflicting read/write operations, there is an edge T1 → T2 and no reverse edge, so the operation portion is **conflict-serializable**, equivalent to T1 then T2.

Yet T2 read T1's value of X and committed **before T1**, so S5 is **non-recoverable**. If T1 aborts instead of committing, T2 has committed based on invalid data.

This illustrates that checking the conflict graph alone is not enough to conclude safe commit ordering.

### 8.3. Strict yet non-serializable is possible

Suppose X starts at 10. Two transactions intend to increment X by **reading in the application and writing back the computed value**. Consider the schedule:

~~~text
S6 = r1(X=10)  r2(X=10)  w1(X=11)  c1  w2(X=11)  c2
~~~

- T1 and T2 both read X before either transaction writes X.
- After T1 writes X, T2 **only overwrites X after T1 has committed**. Neither transaction reads or writes another transaction's uncommitted data.
- Therefore, this schedule satisfies **strict**.
- Yet the schedule has conflicting edges forming a cycle: `r1(X)` before `w2(X)` creates T1 → T2; `r2(X)` before `w1(X)` creates T2 → T1.
- Due to the cycle, the schedule is **not conflict-serializable**. Both increments leave X=11, a business-level lost update bug.

Some DBMSs and isolation levels may detect or reject this specific concurrent update pattern; the schedule above is a theoretical illustration of the independence between these properties.

**Design conclusion:** you need both strong enough schedule properties to prevent dirty dependencies/cascading aborts, and conflict/invariant control to prevent wrong results from interleaving.

## 9. Analyzing an execution schedule step by step

### 9.1. Manual method

When encountering a schedule, follow these steps:

1. **List the transactions:** T1, T2, T3…; note commit/abort points.
2. **Track the data version read:** for each `rj(X)`, determine which transaction wrote the X it read. Do not infer solely from item name X if the schedule uses snapshots or multiple versions.
3. **Draw read-dependency edges:** Ti → Tj if Tj read a version from Ti.
4. **Check recoverable:** for every edge Ti → Tj, if Tj commits, did Ti commit earlier? If not, the schedule is non-recoverable.
5. **Check cascadeless:** for every edge Ti → Tj, did Ti commit **before the corresponding read**? If not, the schedule is not cascadeless.
6. **Check strict:** after each time Ti writes X, does another Tj read or write X before Ti commits/aborts? If so, the schedule is not strict.
7. **Analyze abort:** if Ti aborts, find uncommitted Tj that read Ti's version, then follow transitive dependencies to identify transactions at risk of cascading.
8. **Evaluate serializability separately if asked:** build the conflict graph and check for cycles.

Distinctions to keep in mind:

- **With no read dependencies**, recoverable/cascadeless checks can be trivially satisfied, even if write conflicts still exist.
- **Touching the same item X** is not enough to conclude T2 dirty-read T1; you must know which version T2 saw.
- **A transaction without a commit event** is not considered committed; it may still be running or about to abort.

### 9.2. Example A: recoverable yet not cascadeless

~~~text
S_A = w1(X)  r2(X)  w2(Y)  c1  c2
~~~

T2 reads X's version from T1 before `c1`, so the schedule is not cascadeless. However, `c1` precedes `c2`, so the schedule is recoverable.

If T1 aborts before `c1`, T2 must abort its change to Y and other dependent changes before committing. The schedule risks cascading aborts.

### 9.3. Example B: cascadeless yet not strict

~~~text
S_B = w1(X)  w2(X)  c1  c2
~~~

There is no dirty read, so no cascading abort from reads-from. Yet `w2(X)` occurs before T1 finishes, creating a dirty write. The schedule is not strict.

### 9.4. Example C: strict schedule

~~~text
S_C = w1(X)  w2(Y)  c2  r3(Y)  c1  r4(X)  c3  c4
~~~

T1 writes X and no other transaction reads/writes X before `c1`. T2 writes Y, and T3 only reads Y after `c2`. The schedule is strict and therefore also cascadeless and recoverable.

Notice T2 is allowed to commit before T1 because there is no data dependency from T1 to T2.

### 9.5. Example D: commit order cannot satisfy both dependencies

~~~text
S_D = w1(X)  r2(X)  w2(Y)  r1(Y)  ...
~~~

We have two edges:

~~~text
T1 --> T2   (T2 reads T1's X)
T2 --> T1   (T1 reads T2's Y)
~~~

If both transactions want to commit while remaining recoverable, we must have:

~~~text
c1 < c2    and    c2 < c1
~~~

Both conditions cannot hold simultaneously. Therefore, **there is no placement of both COMMITs** that makes this schedule recoverable; at least one transaction must abort or restart. This schedule illustrates how reading uncommitted data can create circular dependencies, though real DBMSs normally prevent these dangerous operations before they occur.

## 10. Connection to locking and Strict Two-Phase Locking

### 10.1. S and X locks

In a two-phase locking model, we consider:

- **S lock (shared lock):** typically protects reads; compatible S locks can coexist.
- **X lock (exclusive lock):** protects writes; conflicts with incompatible locks on the same data item.

A transaction writing X needs an X lock. If the system **holds the X lock until commit or abort**, other transactions cannot directly read or write X via conflicting lock operations until the writer finishes.

### 10.2. Strict 2PL produces strict schedules under the standard lock model

Basic **Two-Phase Locking (2PL)** has two phases:

1. **Growing phase:** the transaction acquires locks.
2. **Shrinking phase:** the transaction releases locks, acquiring no new locks once it starts releasing.

Basic 2PL guarantees **conflict serializability** in the standard model, but **is not automatically strict** if X locks are released early.

**Strict 2PL** adds the rule of **holding X locks until commit or abort**. When all accesses obey this locking rule, other transactions cannot dirty-read or dirty-write uncommitted writes, so the schedule is strict.

A variant called **rigorous 2PL** holds both S locks and X locks until the transaction ends.

~~~text
T1: acquires X-lock(X) -> w1(X) -------------- c1 -> releases X-lock(X)
T2:           requests X-lock(X) -> [waits] -----> acquires lock -> w2(X)
~~~

Strict 2PL trades lock-wait and deadlock risk for safety and simpler rollback. Databases often use more sophisticated locking strategies and may combine them with MVCC; do not assume every engine runs pure strict 2PL solely from external behavior.

### 10.3. Why doesn't 2PL solve every problem?

Strict 2PL under an appropriate model achieves serializability and strictness for operations participating in locking. In real systems, however:

- Predicate/range scopes and phantoms require dedicated mechanisms, not just locking existing rows.
- Read replicas, caches, and services outside the database do not automatically join the lock system.
- Lock wait times can spike sharply when a row becomes a hot spot.
- Deadlocks can still occur and require detection/rollback mechanisms.

## 11. Connection to MVCC and isolation levels

### 11.1. Avoiding uncommitted reads while keeping concurrent reads

In **Multi-Version Concurrency Control (MVCC)**, the database stores multiple versions of a row. One transaction can read a committed version matching its snapshot while another transaction is creating an uncommitted version.

~~~text
X=100: committed version

T1: updates X=120 (uncommitted)
T2: reads snapshot and sees X=100
T1: rolls back -> version X=120 discarded
T2: has no dependency on X=120
~~~

This shows a system can avoid dirty reads without forcing every read to wait for writers. However, **MVCC does not automatically guarantee serializability**: outcomes depend on the isolation level, write–write conflict control, and application invariant protection.

### 11.2. READ COMMITTED and READ UNCOMMITTED

The `READ COMMITTED` level, in engines providing standard semantics, prevents a transaction from reading uncommitted values from another transaction. As a result, it eliminates the direct cause of cascading aborts from dirty reads.

Conversely, `READ UNCOMMITTED` in the SQL standard model may permit dirty reads, yet **not every DBMS actually performs dirty reads at this level**.

Specific examples:

- **PostgreSQL:** setting `READ UNCOMMITTED` behaves like `READ COMMITTED`; ordinary queries do not see uncommitted write versions from other transactions.
- **MySQL InnoDB:** `READ UNCOMMITTED` can allow consistent reads to see uncommitted versions; it should not be used for business decisions requiring reliable data.
- **SQL Server:** offers `READ UNCOMMITTED` or `NOLOCK` modes for certain queries, yet reading uncommitted data and unstable read phenomena make it unsuitable when correctness depends on read results.

Exact behavior also depends on read statement type, isolation mode, engine, and configuration. Do not assume that picking an isolation level name produces identical execution schedules across all DBMSs.

### 11.3. REPEATABLE READ and SERIALIZABLE must not be confused with strictness

Isolation level names describe guarantees about data visibility and processing order, depending on the engine. By contrast, **strict schedule** is a formal condition on read/write operation order and when the writing transaction finishes.

In a real DBMS, implementations may combine snapshots for reads, locks for writes, and dangerous-dependency detection. Therefore, check **specific engine semantics and operation types** rather than assuming from an isolation level name where a schedule sits among recoverable, cascadeless, and strict.

Especially important: **no dirty reads** still does not mean **no lost updates, no write skew, and no business invariant violations**.

## 12. SQL demonstration across two sessions

The following examples help observe the behavior of a modern DBMS. They use **PostgreSQL** to illustrate preventing dirty reads. You cannot use PostgreSQL at `READ UNCOMMITTED` to demonstrate a dirty read because this engine treats that level like `READ COMMITTED`.

### 12.1. Setup

~~~sql
CREATE TABLE IF NOT EXISTS balances (
    account_id BIGINT PRIMARY KEY,
    amount INTEGER NOT NULL
);

INSERT INTO balances(account_id, amount)
VALUES (1, 100)
ON CONFLICT (account_id)
DO UPDATE SET amount = EXCLUDED.amount;
~~~

### 12.2. Session A updates without committing

~~~sql
-- SESSION A
BEGIN;
UPDATE balances
SET amount = 120
WHERE account_id = 1;

-- Not COMMITted yet. Keep this session open to observe from session B.
~~~

### 12.3. Session B reads while A has not committed

~~~sql
-- SESSION B, separate PostgreSQL connection
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT amount
FROM balances
WHERE account_id = 1;

-- Usually sees 100: the committed version prior to A's change.
COMMIT;
~~~

Session B does not use A's uncommitted version 120. If A rolls back, B does not need to roll back just because it read 100.

### 12.4. Session A aborts and re-checks

~~~sql
-- SESSION A
ROLLBACK;
~~~

~~~sql
-- SESSION B
SELECT amount
FROM balances
WHERE account_id = 1;
-- The value remains 100 if no other transaction modified the row.
~~~

If A commits instead of rolling back, a fresh `SELECT` from B under `READ COMMITTED` can see 120. That is reading a **committed** change, unlike a dirty read.

### 12.5. How to model cascading aborts when the DB prevents dirty reads

For theoretical study, you can build a **schedule simulator** in tests or trace operations using `w1/r2/a1/a2` notation. Never disable consistency protections on a production database just to reproduce a dirty-read schedule.

The goal of the experiment is to distinguish:

- B reads the **old committed value**: no dirty-read dependency.
- B **waits** for A to finish: if A commits, B reads the new value; if A aborts, B reads the valid post-rollback value.
- B reads A's **uncommitted version**: dirty dependency; if A aborts, B risks being forced to abort.

## 13. How does a DBMS recover when an abort occurs?

### 13.1. Undoing uncommitted transactions

A DBMS must guarantee that changes from an aborted transaction do not persist as committed data. Actual mechanisms may use undo logs, transaction logs, MVCC versioning, rollback segments, or other combinations depending on the engine.

In a strict schedule, no other transaction has directly read or overwritten that uncommitted value. Thus when Ti aborts, the database can clean up Ti's changes without unwinding a chain of transactions that read Ti's dirty version.

### 13.2. Why does strictness simplify recovery?

Suppose a system allowed the following operations on the same X:

~~~text
w1(X=20)
w2(X=30)
a1
c2
~~~

If undoing T1 restores X to its old value without awareness of T2's write, the system can accidentally lose T2's update. Complex log/undo logic might handle this case, whereas a strict schedule eliminates overlapping writes prior to completion altogether.

Similarly, if T2 read T1's X=20 and kept computing, aborting T1 creates a cascading dependency. With a strict schedule, T2 never receives that uncommitted X result.

### 13.3. Durable logging differs from keeping a schedule recoverable

Recovery algorithms such as **Write-Ahead Logging (WAL)** ensure required log records are written before corresponding data-page writes according to engine rules, enabling redo of committed data and undo of uncommitted data when needed.

A common textbook recovery model is **STEAL / NO-FORCE**:

- *STEAL:* the database may write a page containing uncommitted changes to disk, so recovery may require undo.
- *NO-FORCE:* transaction commit does not force every dirty page to disk immediately, so recovery may require redo after a crash.

Logging techniques address storage durability and crash recovery, whereas recoverable/cascadeless/strict describe **safe inter-transaction relationships within a schedule**. Both complement each other, yet neither replaces the other.

## 14. Operational and performance consequences of cascading aborts

### 14.1. Rework cost

Suppose the system executed:

- T1: 10 ms of processing, then aborts.
- T2: 30 ms of processing based on T1's dirty data.
- T3: 40 ms of processing based on T2's dirty result.

If both T2 and T3 must abort, total wasted work can be substantial and must be re-executed. In practice, this also consumes I/O, logging, held connections, CPU, and request queuing.

**Lowering isolation to read faster** may cut wait times in certain cases, yet increases the risk of acting on unreliable data and the cost of fixing mistakes afterward.

### 14.2. Wait for the writer or read a snapshot?

There are two general strategies to avoid dirty reads:

| Strategy | How dirty reads are avoided | Notable costs |
|---|---|---|
| Locking reads | Wait for the writing transaction to finish | Lock waits, deadlock risk, and tail latency |
| Reading committed versions (MVCC) | Read a valid snapshot instead of uncommitted versions | Multi-version management, vacuum/cleanup, choosing the right snapshot |

Protecting data does not necessarily mean blocking every reader with locks. MVCC allows many concurrent reads while still avoiding dirty reads under appropriate isolation modes.

### 14.3. Metrics to monitor

- Aborted transaction count, broken down by business errors, deadlocks, and serialization failures.
- Retry counts and the success rate of transactions after retries.
- Business operation p50/p95/p99 latency.
- Lock wait duration and number of waiting transactions.
- Long-running transactions, especially when holding write locks.
- Post-commit data invariants and count of records requiring compensation or reconciliation.
- Duplicate side-effect executions after failed requests or retries.

These metrics do not directly prove a specific schedule is recoverable or cascadeless; they help investigate the real-world impact of conflict handling and aborts.

## 15. Connection to Java, JDBC, and Spring Transaction

### 15.1. Maintaining clear transaction boundaries

A business flow in JDBC:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryAdjustment {

    public void adjust(String url, String user, String password,
                       long productId, int delta) throws SQLException {
        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE products SET stock = stock + ? WHERE id = ?")) {
                    update.setInt(1, delta);
                    update.setLong(2, productId);

                    int changed = update.executeUpdate();
                    if (changed != 1) {
                        throw new SQLException("Product not found");
                    }
                }

                // Other mandatory operations belong to the same transaction.
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This snippet primarily illustrates **explicit commit or rollback**. Inventory correctness also depends on business constraints and conditions (e.g., ensuring non-negative stock, validating delta, and coordinating with order creation). A single transaction with `setAutoCommit(false)` is not enough to automatically solve all concurrency bugs.

When two connections operate concurrently, how the database handles committed versions, write conflicts, and rollbacks determines whether another transaction can read uncommitted changes.

### 15.2. Spring @Transactional

In Spring, `@Transactional` places methods within the same transaction boundary when the transaction manager and propagation are configured properly:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository orders;
    private final InventoryRepository inventory;

    public OrderService(OrderRepository orders,
                        InventoryRepository inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void createOrder(long productId, int quantity, String requestKey) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        int affected = inventory.decreaseIfEnough(productId, quantity);
        if (affected != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        orders.insertOrder(requestKey, productId, quantity);
    }
}
~~~

A corresponding conditional SQL statement:

~~~sql
UPDATE products
SET stock = stock - :quantity
WHERE id = :product_id
  AND stock >= :quantity;
~~~

Stock deduction and order creation belong to the same transaction; if order creation fails and triggers a rollback, the stock deduction also rolls back. Other transactions must not make decisions based on the stock deduction while it remains uncommitted.

**Note:** Spring `@Transactional` does not automatically check every invariant, does not guard against duplicate requests by default, and rollback behavior depends on exception and transaction-manager rules. Production systems need database constraints and idempotency strategies.

### 15.3. Never send uncommitted results to external systems

Even when transactions within **a single database** follow a strict schedule, the application can still create a dangerous external dependency:

~~~text
T1: INSERT order (uncommitted)
T1: send HTTP event "order created" to service B
B:  processes event and writes its own data
T1: ROLLBACK
~~~

Service B processed data that T1's database never committed. This is not a read/write schedule on the same item in one DBMS, yet **the pattern of depending on unconfirmed data** is analogous.

Common solutions:

1. Write the business change and an **outbox** record inside the same local transaction.
2. Only after the transaction commits does a worker see and dispatch the outbox event.
3. Consumers use idempotency keys or deduplication to tolerate duplicate deliveries.
4. If the workflow spans multiple services, design appropriate orchestration/compensation, because no single `SAVEPOINT` or `ROLLBACK` automatically aborts all systems together.

Never assume calling an external API inside a `@Transactional` method guarantees that API call can roll back with the database.

## 16. How to test schedule properties

### 16.1. Testing on an abstract schedule

You can build an operation list and run a simple analyzer:

~~~text
INPUT:
  operation = {txn, kind: READ|WRITE|COMMIT|ABORT, item, versionSource?}
  operations are sorted chronologically

FOR each READ of Tj taking version from Ti != Tj:
  add dependency Ti -> Tj
  if Ti has not COMMITTED at the time of READ:
    schedule is not cascadeless

FOR each WRITE of Ti on X:
  check READ/WRITE operations of Tj != Ti
  before Ti COMMITs or ABORTs
  if there is a conflicting operation on X:
    schedule is not strict

FOR each dependency Ti -> Tj:
  if Tj COMMITs without Ti COMMITting before Tj:
    schedule is not recoverable
~~~

The description above is a **conceptual algorithm**, not a full MVCC simulator. With multiple versions, you must know the exact source version of each read; you must not blindly pick the most recent write by line order if snapshot semantics differ.

### 16.2. Testing against a real DB

Set up two independent sessions and synchronize timing using barriers or a test harness:

1. T1 begins a transaction and updates X without committing.
2. T2 reads X under the target isolation level.
3. Record whether T2 sees the old committed version, blocks, or sees the uncommitted version.
4. T1 rolls back.
5. Observe T2's state and post-rollback data.
6. Repeat with T1 committing to observe when the new version becomes visible.

If the engine prevents dirty reads, that is the **expected result**, not a failed test. Tests should verify the engine's guarantees rather than trying to force cascading aborts on production data.

To evaluate correctness thoroughly, add tests for concurrent updates, uniqueness constraints, predicate invariants, and retry logic. The absence of cascading aborts does not prove all business operations are safe.

### 16.3. Testing uncertain status after COMMIT

A client can lose its connection right after the database has committed. The client receives no response, yet the result may already exist. **Never assume timeout = rollback** and resend the request under a new key.

For orders or payments, use a stable `request_key`, a `UNIQUE` constraint, and query the outcome by that key when the commit result is unknown. This complements schedule recoverability, rather than being part of the formal recoverable definition.

## 17. Common misconceptions

### 17.1. “If T2 reads uncommitted data, the schedule is definitely non-recoverable”

**False.** Schedule `w1(X) r2(X) c1 c2` has a dirty read yet is still recoverable. The risk is that if T1 aborts, T2 must also abort, so the schedule is **not cascadeless**.

### 17.2. “As long as T1 commits eventually, everything is fine”

**False regarding recoverability.** If T2 reads from T1 and commits before T1 (`c2 < c1`), the schedule is non-recoverable even if T1 happens to commit in a particular run.

### 17.3. “Cascadeless means mass rollbacks can never happen”

**Not quite.** Cascadeless prevents cascading aborts **caused by reading uncommitted data**. Multiple transactions can still abort independently due to deadlocks, constraint violations, serialization conflicts, or infrastructure errors.

### 17.4. “Strict equals serializable”

**False.** Strict controls access to data items written by unfinished transactions. It does not automatically prevent every read-before-write schedule leading to lost updates or every cycle in the conflict graph. Serializability must be evaluated separately.

### 17.5. “READ COMMITTED lets the application drop all locks”

**False.** Preventing dirty reads solves only one class of risks. Inventory rules, transfers, and multi-row invariants may still require atomic SQL updates, locks, constraints, version checks, or stronger isolation levels.

### 17.6. “Recoverable means ability to restore from backups”

**False.** In schedule theory, recoverable refers to **the commit order of transactions with read-from dependencies**, not backups, WAL, or disaster recovery.

### 17.7. “If rollback can run, there is no problem”

**False.** In a recoverable yet non-cascadeless schedule, dependent transactions may have to abort and redo work. That may preserve correctness yet still wastes resources, increases latency, and complicates business workflows.

## 18. Self-practice exercises

### Exercise 1 — Classify the schedule

Given:

~~~text
S = w1(X)  r2(X)  c1  c2
~~~

- Is it recoverable?
- Is it cascadeless?
- Is it strict?

**Answer:** Recoverable because `c1` precedes `c2`. Not cascadeless because `r2(X)` occurs before `c1`. Not strict because T2 reads X while T1 is still unfinished.

### Exercise 2 — Identify non-recoverable

~~~text
S = w1(X)  r2(X)  c2  c1
~~~

**Answer:** Non-recoverable because T2 commits before T1 even though T2 read the version written by T1. If T1 aborts after `c2`, T2 committed based on an invalid value.

### Exercise 3 — Count transactions at risk of cascading

~~~text
S = w1(A)  r2(A)  w2(B)  r3(B)  w3(C)  r4(C)  a1
~~~

Which transactions must be considered for abort due to data dependencies?

**Answer:** T2 depends on T1; T3 depends on T2; T4 depends on T3. If all remain uncommitted and their operations genuinely rely on the versions read, T2, T3, and T4 are all at risk of having to abort or re-run. If any of them already committed out of order before its source, we also face a non-recoverable schedule.

### Exercise 4 — Cascadeless or strict?

~~~text
S = w1(X)  w2(X)  c1  c2
~~~

**Answer:** Cascadeless under the no-dirty-read condition because the schedule contains no reads. Yet not strict because T2 writes X while T1 has written X and has not finished.

### Exercise 5 — Is strict enough to increment a counter accurately?

Two transactions read X=10 and then each write X=11 in turn. Neither dirty-reads nor dirty-writes. Yet the final result only increments once.

**Answer:** Strict is not enough to prevent lost updates in this schedule. You can use `UPDATE counters SET value = value + 1 WHERE id = ...` under appropriate database write coordination, optimistic version checks, or an isolation level that prevents non-serializable schedules as required.

### Exercise 6 — Build a commit dependency graph

Given:

~~~text
w1(X) r2(X) w2(Y) r3(Y) c1 c2 c3
~~~

Draw the read-from graph and state the required commit order.

**Answer:** `T1 → T2 → T3`. To be recoverable, commit order must satisfy `c1 < c2 < c3`. However, the schedule is still **not cascadeless** if T2 read X and T3 read Y before their respective writers committed.

### Exercise 7 — Choosing a practical prevention strategy

An aggregate report needs to read order statuses while other transactions are creating and canceling orders. Should the report request reading uncommitted data to reduce waiting?

**Answer hint:** if the report influences business decisions or is delivered as official data, reading uncommitted data is unreliable. Prefer committed snapshots or an isolation level matching the required consistency. Also choose snapshot timing based on whether consistency is needed across a single query or across the entire transaction.

## 19. Principles to apply

When evaluating an execution schedule, do not start with “Are multiple transactions running concurrently?” Start with **who read whose version, whether that version had committed yet, and which transaction committed first**.

- **Recoverable** preserves valid commit ordering for transactions with read dependencies, yet still allows dirty reads and potential cascading aborts.
- **Cascadeless** prevents reading another transaction's uncommitted data, eliminating the direct cause of cascading aborts from dirty reads.
- **Strict** goes further: it prevents both reading and overwriting data written by an unfinished transaction, making undo simpler and more reliable.

The relationship to remember is:

\[
\boxed{\text{Strict} \subset \text{Cascadeless} \subset \text{Recoverable}}
\]

This is a subset inclusion over **sets of execution schedules**: strict is the strongest condition of the three. Real systems typically combine locking, MVCC, isolation levels, and commit/rollback mechanisms to avoid dirty dependencies. Yet avoiding cascading aborts must still go hand in hand with controlling lost updates, write skew, business constraints, retries, and side effects outside the database if the entire application is to be both correct and performant.
