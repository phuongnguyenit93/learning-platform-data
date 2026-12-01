# Cascadeless Schedules and Strict Schedules

In a database with multiple transactions executing concurrently, **the interleaved order of operations** determines whether one transaction sees another transaction's unconfirmed changes and what the system must do if a transaction fails. Two key concepts in the execution schedule model are:

- **Cascadeless schedule (avoids cascading aborts):** a transaction only reads a result written by another transaction after the writing transaction **COMMITs**.
- **Strict schedule:** after a transaction writes a data item, other transactions **may neither read nor overwrite that item** until the writing transaction **COMMITs or ROLLBACKs**.

Both make recovery safer, yet a strict schedule imposes a stronger condition. To see the difference clearly, we must distinguish **dirty read**, **dirty write**, and **commit dependencies**.

## 1. What is an execution schedule?

A **transaction** is a unit of work consisting of read and write operations and ending with either **COMMIT** or **ABORT/ROLLBACK**. When there are multiple transactions, the DBMS can interleave their operations instead of running one entire transaction to completion before starting the next.

An **execution schedule (schedule/history)** describes the order of those operations while preserving the internal order of each transaction.

We use the following notation:

| Symbol | Meaning |
| --- | --- |
| \`T1\`, \`T2\` | Transaction 1, Transaction 2 |
| \`r1(X)\` | T1 reads data item X |
| \`w1(X)\` | T1 writes data item X |
| \`c1\` | T1 COMMITs successfully |
| \`a1\` | T1 ABORTs/ROLLBACKs |
| \`r2(X) ← w1(X)\` | T2 reads the value/version of X produced by T1 |
| \`X\`, \`Y\` | Data items, such as a row or logical element under analysis |

In compact notation, the schedule:

~~~text
S = w1(X)  r2(X)  c1  c2
~~~

means: T1 writes X, T2 reads X, T1 commits, and finally T2 commits. **If r2(X) actually reads the value just produced by w1(X)**, T2 read uncommitted data at the time of its read. This schedule is problematic even though both transactions eventually commit.

Classic schedule theory usually considers **one logical version of each data item**. In a DBMS supporting **MVCC**, a `SELECT` statement may read an older committed version of X while another transaction's new version remains uncommitted. Therefore, when analyzing a real system, you must determine **which version T2 reads**, not merely note that two SQL statements mention X.

### Serial schedules and interleaved schedules

Serial schedule:

~~~text
T1: r1(X) → w1(X) → c1
T2:                    r2(X) → w2(X) → c2
~~~

Interleaved schedule:

~~~text
T1: r1(X) → w1(X) --------→ c1
T2:               r2(X) --------→ c2
~~~

An interleaved schedule is not necessarily wrong; it only needs to satisfy conditions appropriate to goals such as isolation, recovery, deadlock avoidance, and performance. A schedule can ensure recovery safety yet still have logic errors due to concurrency.

## 2. Reading unconfirmed data: dirty read

A **dirty read** occurs when T2 reads a value written by T1 **before T1 commits**, and that value may later be undone by T1 via rollback.

Example with initial balance X = 1,000:

~~~text
Time           T1                               T2
   1       w1(X = 900)
   2                                        r2(X) → 900
   3       a1 (ROLLBACK)
   4                                        T2 already used 900 in computation
~~~

If T2 calculated fees, generated a report, or updated Y based on 900, that result originated from a value **that never became committed data**.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction T1
    participant DB as Data item X
    participant T2 as Transaction T2
    T1->>DB: w1(X = 900), uncommitted
    DB-->>T2: r2(X) = 900, dirty read
    T1->>DB: ROLLBACK
    Note over T2: Value 900 has been discarded
~~~

Dirty reads create a **dependency on an unconfirmed transaction**. If T1 rolls back, T2 cannot continue treating computations based on 900 as valid.

### Cascading abort

Consider three transactions:

~~~text
S = w1(X)  r2(X)  w2(Y)  r3(Y)  a1  a2  a3
~~~

Interpretation:

1. T1 writes X without committing.
2. T2 reads X from T1 and uses it to produce Y; T2 also has not committed.
3. T3 reads Y from T2 and continues computing.
4. T1 rolls back, invalidating the value of X that T2 read.
5. T2 must roll back results depending on X.
6. T3 depended on Y produced by T2, so it must also roll back.

~~~mermaid
flowchart LR
    A["T1 writes X<br/>uncommitted"] -->|T2 reads X| B["T2 writes Y<br/>uncommitted"]
    B -->|T3 reads Y| C["T3 continues processing"]
    D["T1 ROLLBACK"] -.-> E["T2 must ROLLBACK"]
    E -.-> F["T3 must ROLLBACK"]
~~~

**Cascading abort** means aborting one transaction triggers the abort of other transactions because they consumed its uncommitted data. This increases recovery cost and widens the amount of lost work.

If T2 **already committed** before learning T1 had to roll back, the problem is even more severe: ordinary rollback mechanisms cannot simply “retract” a committed transaction as if it never happened. For that reason, we also need the concept of a **recoverable schedule**.

## 3. Recoverable schedule

A schedule is **recoverable** if, whenever T2 reads a value written by T1, **T2 may not commit before T1 commits**. In other words, a transaction depending on another transaction's result must wait for the source transaction to be confirmed before confirming itself.

Expressing the condition when T2 reads from T1:

~~~text
If r2(X) reads from w1(X), and both T1 and T2 commit:
    c1 must precede c2.
~~~

The following schedule is **recoverable**:

~~~text
S1 = w1(X)  r2(X)  c1  c2
                ↑
          T2 dirty-reads,
          but T2 waits for T1 to commit before committing.
~~~

This schedule still **allows dirty reads**. If T1 rolls back before committing, T2 is forced to abort its dependent work to preserve recoverability; rollbacks can cascade.

Conversely, the following schedule is **not recoverable**:

~~~text
S2 = w1(X)  r2(X)  c2  a1
                     ↑
            T2 commits based on data
            that T1 later rolls back.
~~~

T2 finalized its result based on T1's data while T1 was still unconfirmed. When T1 rolls back, ordinary rollback operations alone cannot undo the already committed transaction T2. This schedule is **non-recoverable**.

Key point: **recoverable does not mean avoiding cascading aborts**. It only ensures we never commit a transaction before the transaction from which it read data. Cascadeless schedules impose a stronger condition.

## 4. Cascadeless schedule (avoids reading unconfirmed data)

A **cascadeless** schedule, also called **avoids cascading aborts (ACA)**, is a schedule in which **every transaction may only read a value written by another transaction after the writing transaction has committed**.

Condition for two distinct transactions:

~~~text
If r2(X) reads the version of X created by w1(X):
    w1(X) → c1 → r2(X)
~~~

In other words, **the COMMIT of the transaction that produced a value must precede any read of that value**. A transaction is allowed to read values it wrote itself; this restriction targets reading from **another transaction**.

### Example of a cascadeless schedule

~~~text
S3 = w1(X)  r2(Y)  c1  r2(X)  c2
~~~

Suppose T1 only writes X, and Y is untouched by T1. T2 can read Y while T1 is active. However, T2 only reads **the X produced by T1 after c1**; hence there is no dirty read on X.

~~~text
Time ───────────────────────────────────────────────────>

T1:      w1(X) ───────────────── c1
T2:                r2(Y) ──────────── r2(X) ─── c2
                                    ▲
                         Only reads X after T1 COMMIT
~~~

If T1 rolls back instead of committing, T2 can proceed with other work **without using T1's uncommitted value**. T1's unconfirmed result never becomes input to T2.

### Why does cascadeless prevent cascading aborts?

In the cascading-abort example, the cause of propagation was edge \`T1 → T2\`: T2 read X before T1 committed. Under cascadeless, T2 can only read X after T1 has committed. If T1 rolls back, T2 was never allowed to read T1's uncommitted result. The chain of dirty dependencies never forms.

~~~text
Not cascadeless:
T1 writes uncommitted X → T2 reads X → T3 reads T2's result → T1 aborts
                                                       ↳ can cascade abort

Cascadeless:
T1 writes X → T1 commits → T2 reads X → T2 produces result → T3 reads after T2 commits
              ↑
     Confirmed before becoming source data.
~~~

This is why cascadeless schedules support easier recovery than merely recoverable schedules: transactions never have to abort **just because they read another transaction's uncommitted value**.

However, **cascadeless only controls read operations**. It does not inherently forbid another transaction from **overwriting** an uncommitted value.

## 5. Overwriting unconfirmed data: dirty write

A **dirty write** occurs when T2 writes to the same item X already written by T1 while T1 **has not yet committed or rolled back**. This differs from a dirty read: T2 may overwrite X without ever reading X.

Example:

~~~text
Initial X = 100

S4 = w1(X = 90)  w2(X = 80)  c1  c2
~~~

At the time of \`w2(X)\`, T1 has not yet finished. T2 writes onto X while X holds T1's unconfirmed change. This schedule:

- **Has no dirty read** between transactions, because no read from an uncommitted record appears.
- **Is cascadeless** by the read-condition definition (no dirty-read dependency exists).
- **Is not strict**, because \`w2(X)\` occurs before T1 finishes.

This is a counterexample to the claim “no dirty reads means no dirty writes either.”

### Why do dirty writes complicate recovery?

Suppose after T2 overwrites, T1 rolls back. When the system wants to undo T1's change, it must avoid destroying the change still belonging to T2. If T2 committed earlier or other operations depend on X, recovery becomes even more complex.

~~~text
w1(X = 90) → w2(X = 80) → a1 → ...
                ▲
      T2 writes while T1's change is not yet finalized.
~~~

In practice, a DBMS may use write locks, MVCC, conflict checking, and logs to prevent this dirty schedule or handle it safely. The goal here is to understand the **theoretical condition**: forbidding dirty reads alone is not enough to rule out dirty writes.

## 6. Strict schedule

A **strict** schedule is a schedule satisfying the following rule:

> Once T1 has written X, no other transaction may **read X or write X** until T1 **COMMITs or ABORTs**.

In the single-version model:

~~~text
T1:    w1(X) --------------------- c1 or a1
T2:          r2(X) or w2(X)       only allowed after this point
             ↑
         NOT allowed while T1 has not finished
~~~

The strict condition applies per **written data item**. It does not lock the entire database: if T1 only writes X, T2 can still access an independent item Y, subject to other DBMS constraints.

A strict schedule forbids both kinds of dependency on uncommitted changes:

1. **Dirty read:** T2 does not read T1's new write to X before c1/a1.
2. **Dirty write:** T2 does not overwrite X while T1's change has not been finalized.

### Strict example when T1 commits

~~~text
S5 = w1(X)  r2(Y)  c1  r2(X)  w2(X)  c2
~~~

T2 reads Y while T1 is still unfinished, yet X is only read and written by T2 **after T1 commits**. Strict schedules allow operations on unrelated data to interleave.

| Step | T1 | T2 | Valid under strict? |
| --- | --- | --- | --- |
| 1 | \`w1(X)\` | | Yes: T1 is modifying X |
| 2 | | \`r2(Y)\` | Yes: Y was not written by T1 |
| 3 | \`c1\` | | Yes: change to X is confirmed |
| 4 | | \`r2(X)\` | Yes: T1 has finished |
| 5 | | \`w2(X)\` | Yes: no uncommitted write to X from T1 remains |
| 6 | | \`c2\` | Yes: T2 finishes |

### Strict example when T1 rolls back

~~~text
S6 = w1(X)  r2(Y)  a1  r2(X)  w2(X)  c2
~~~

T2 must wait for T1 to abort its change to X before accessing X. After \`a1\`, T2 reads the restored version of X; it never receives T1's aborted value. This dramatically reduces cases needing coordinated cross-transaction undo.

### Example that is cascadeless but not strict

Recall:

~~~text
S4 = w1(X)  w2(X)  c1  c2
~~~

S4 is **cascadeless** because there is no dirty read, yet **violates strict** right at \`w2(X)\`: T1 already wrote X and has not finished. This is the decisive difference between the two schedule classes.

## 7. Relationship among recoverable, cascadeless, and strict

The three schedule classes form a containment hierarchy:

~~~mermaid
flowchart TD
    A["STRICT<br/>No dirty read, no dirty write"] --> B["CASCADELESS / ACA<br/>No dirty read"]
    B --> C["RECOVERABLE<br/>Do not commit before the transaction read from"]
~~~

That is:

~~~text
STRICT ⊂ CASCADELESS ⊂ RECOVERABLE
~~~

The \`⊂\` symbol here denotes strict subset inclusion: there exist recoverable schedules that are not cascadeless, and cascadeless schedules that are not strict.

**Why does strict imply cascadeless?** If T1 wrote X, strict forbids T2 from reading X until T1 commits or aborts. Whenever T2 reads a version created by T1, T1 must already have committed; the cascadeless condition is satisfied.

**Why does cascadeless imply recoverable?** If T2 only reads T1's X after T1 commits, then by the time T2 commits, c1 has naturally already occurred earlier. The recoverable condition is satisfied.

**Why does the converse not hold?** Recoverable allows T2 to read uncommitted data if T2 waits for T1 to commit before committing itself. Cascadeless allows T2 to overwrite uncommitted data as long as it does not violate the read condition.

| Schedule class | Dirty read | Dirty write | Cascading abort due to dirty read | Can T2 commit before T1 when T2 read from T1? |
| --- | --- | --- | --- | --- |
| **Recoverable** | Possible | Possible | Possible | **No** |
| **Cascadeless / ACA** | **No** | Possible | **No** | **No** |
| **Strict** | **No** | **No** | **No** | **No** |

Cells marked “Possible” indicate what **the class definition does not rule out**, not that a specific DBMS necessarily permits that operation.

### Four schedules for quick classification

| Schedule | Recoverable? | Cascadeless? | Strict? | Main reason |
| --- | --- | --- | --- | --- |
| \`w1(X) r2(X) c2 a1\` | No | No | No | T2 commits before T1, then T1 aborts |
| \`w1(X) r2(X) c1 c2\` | Yes | No | No | T2 reads X before c1 but waits for c1 to commit |
| \`w1(X) w2(X) c1 c2\` | Yes | Yes | No | No dirty read, but has a dirty write |
| \`w1(X) c1 r2(X) w2(X) c2\` | Yes | Yes | Yes | T2 reads/writes X after c1 |

From this table we can see: **cascadeless is a condition on read timing; strict is a condition on both read and write timing after an unconfirmed write**.

## 8. How does strict make UNDO and REDO easier to control?

When a transaction fails, the recovery mechanism must typically distinguish:

- Changes of **committed transactions** that must be preserved; depending on data page state, REDO may be needed.
- Changes of **uncommitted transactions** that must be undone or prevented from becoming confirmed results.

If another transaction overwrote an uncommitted value, undoing the initial change must take care not to wipe out the new value belonging to the other transaction.

### Situation with a dirty write

~~~text
X = 100

w1(X = 90)
w2(X = 80)   <-- T2 overwrites before T1 commits/aborts
a1           <-- must UNDO T1 while T2 is still tied to X
~~~

With a strict schedule, \`w2(X)\` **must wait** for T1 to finish, so this kind of overlapping uncommitted writes never forms.

~~~text
X = 100

w1(X = 90)
a1             <-- restores T1's state
w2(X = 80)     <-- T2 writes after T1 has finished
c2
~~~

The primary benefit of strictness is **preventing other transactions from directly using or overwriting unconfirmed write results**. Thus when T1 rolls back, the DBMS does not have to cascade-abort transactions that read T1's uncommitted value, nor resolve dirty-write conflicts in this schedule.

This **does not eliminate the need for WAL/redo/undo logs**. Strictness is a property of operation ordering; the system still needs durable recovery mechanisms for process crashes, power outages, or hardware failures. How a DBMS writes logs and reconstructs state depends on its actual architecture.

## 9. Is strict the same as serializable?

**No.** Strict and serializable answer two different questions:

- **Strict:** may another transaction touch a data item that T1 **has written and not yet finished**?
- **Serializable:** is the outcome of the interleaved schedule equivalent to some valid serial schedule under the serializability criterion being evaluated?

A schedule **can be strict yet not conflict-serializable**.

### Counterexample: a strict schedule with a dependency cycle

Suppose X and Y are two independent data items, both initially 0. Both transactions read both X and Y, and then each writes a different item:

~~~text
S7 =
    r1(X)
    r2(X)
    r1(Y)
    r2(Y)
    w1(X)
    w2(Y)
    c1
    c2
~~~

This schedule is **strict** because:

- After \`w1(X)\`, no other transaction reads or writes X before \`c1\`.
- After \`w2(Y)\`, no other transaction reads or writes Y before \`c2\`.
- All reads \`r1(X)\`, \`r2(X)\`, \`r1(Y)\`, \`r2(Y)\` occur **before** the other transaction's uncommitted writes, so there are no dirty reads.

However, examining the **precedence graph**:

- \`r2(X)\` precedes \`w1(X)\`, giving edge **T2 → T1**.
- \`r1(Y)\` precedes \`w2(Y)\`, giving edge **T1 → T2**.

~~~mermaid
flowchart LR
    A["T1"] -->|r1(Y) before w2(Y)| B["T2"]
    B -->|r2(X) before w1(X)| A
~~~

There is a cycle **T1 → T2 → T1**, so the schedule is **not conflict-serializable**.

This distinction is vital in problems like write skew: avoiding dirty reads and dirty writes is still not enough to protect every business constraint when two transactions rely on overlapping reads.

### Strict two-phase locking differs from a strict schedule

A common implementation technique is **strict two-phase locking (strict 2PL)**:

1. During the growing phase, the transaction acquires needed locks.
2. Once it begins releasing locks, it acquires no new locks per 2PL rules.
3. **Exclusive write locks (X-locks)** are held until COMMIT/ROLLBACK.

Strict 2PL both produces **strict** schedules and guarantees **conflict serializability** when operations are properly coordinated under the lock protocol. However, the name “strict 2PL” describes **a concurrency control protocol**; “strict schedule” describes **a property of a resulting schedule**. The two terms are not synonymous.

Holding exclusive locks until completion can force other transactions to wait longer, cause deadlocks, or reduce concurrency. The DBMS needs deadlock detection/resolution policies and sufficiently short transactions to keep costs down.

## 10. Connection to isolation levels, locking, and MVCC

Isolation levels such as **READ UNCOMMITTED, READ COMMITTED, REPEATABLE READ, SERIALIZABLE** are DBMS configuration choices governing visibility and conflicts. They do not map word-for-word to recoverable/cascadeless/strict schedule classes.

### READ COMMITTED typically prevents dirty reads

At `READ COMMITTED`, a transaction may not see uncommitted data from another transaction under dirty-read semantics. That aligns with the **cascadeless goal on read operations**, yet **is not enough to conclude the entire real schedule is strict** under the classic definition.

Many DBMSs also use write locks or conflict detection to prevent uncommitted overwrites; to evaluate actual strictness, you must examine the **write path** as well, not infer it from the isolation level name.

Some DBMSs have specific rules: for instance, PostgreSQL handles a `READ UNCOMMITTED` request with `READ COMMITTED` behavior. Thus, an SQL isolation level name alone does not prove dirty reads actually occur.

### Locking and access on the same data item

A lock-based mechanism can enforce a rule close to strict by holding an **exclusive lock** on X from write time until commit/rollback:

~~~text
T1:  X-lock(X) ─ w1(X) ───────────────── c1 ─ unlock(X)
T2:                 wants r2(X)/w2(X) ── waits ──> executes
~~~

In a single-version model, holding a write lock like this prevents other transactions from reading or writing X while it is being updated uncommitted. In an MVCC system, queries can usually read the previously committed version **without waiting** on the write lock held on the new version.

### MVCC: reading an older committed version

Suppose X has a committed version \`X@v1 = 100\`. T1 creates a new version \`X@v2 = 90\` without committing yet:

~~~text
Committed version:   X@v1 = 100
T1's version:        X@v2 = 90 (uncommitted)

T2 SELECT X  ───────────────> can read X@v1 = 100
                                instead of reading X@v2 = 90
~~~

T2 reads X while T1 is writing X, yet it is **not a dirty read** because T2 does not read T1's uncommitted version. When interpreting schedules under MVCC, the **read-from** relation across **versions** determines which transaction T2 depends on.

Therefore, do not conclude “whenever SELECT does not wait for UPDATE, the DBMS allows dirty reads.” Nor should you mechanically apply single-version strictness diagrams to individual SQL statements in an MVCC system while ignoring which version T2 actually read.

MVCC DBMSs normally combine version visibility with locks or conflict checks on the write path. Actual recovery properties must be evaluated on **versions, commit order, and write conflicts** permitted by the DBMS.

## 11. How to classify a schedule on paper

When tackling an execution-schedule classification exercise, proceed in this order:

1. **Label each transaction's operations:** \`r_i(X)\`, \`w_i(X)\`, \`c_i\`, \`a_i\`.
2. **Identify read-from:** for each read by Tj, which version does it take—one written by Ti or a previously committed state?
3. **Check recoverable:** if Tj reads from Ti, does Tj commit **after** Ti? If Tj commits before Ti or Ti rolls back after Tj commits, the schedule is non-recoverable.
4. **Check cascadeless:** does any read fetch a value written by another transaction **before the writer's commit**? If yes, the schedule is not cascadeless.
5. **Check strict:** after each \`w_i(X)\` and before \`c_i\` or \`a_i\`, is there any \`r_j(X)\` or \`w_j(X)\` with \`j ≠ i\`? If yes, the schedule is not strict.
6. **If the prompt asks about serializability:** also build the conflict graph or use an appropriate method; never infer serializability from strictness.

### Comprehensive example

Consider the schedule:

~~~text
S8 = r1(A)  w1(B)  r2(A)  w2(C)  c2  c1  r3(B)  c3
~~~

- T1 writes **B** before \`c1\`.
- T2 reads **A** and writes **C**, neither reading nor writing B.
- T3 reads B **after** T1 has committed.
- No read-from of an uncommitted value appears between transactions.
- No other transaction accesses B while T1 has written B and not yet finished; likewise for T2's C.

**S8 is strict**, and therefore also cascadeless and recoverable. T2 is allowed to commit before T1 even though the two transactions interleaved, because **T2 did not read data written by T1**; strictness does not require all transactions to commit in start order.

Try altering just one operation:

~~~text
S9 = r1(A)  w1(B)  r2(B)  w2(C)  c1  c2
                        ▲
                 T2 reads B before c1
~~~

**S9 is recoverable** because \`c1\` precedes \`c2\`, yet **neither cascadeless nor strict** because \`r2(B)\` reads from the uncommitted write \`w1(B)\`.

Another variation:

~~~text
S10 = r1(A)  w1(B)  w2(B)  c1  c2
                         ▲
                 T2 writes B before c1
~~~

**S10 is cascadeless** because there is no dirty read, yet **not strict** because of the dirty write.

### Self-check exercises

**Exercise 1.** Classify the schedule:

~~~text
w1(X)  r2(Y)  c1  r2(X)  c2
~~~

**Answer:** Strict; T2's operations on X appear after \`c1\`, while reading Y is unrelated to uncommitted X.

**Exercise 2.** Classify the schedule:

~~~text
w1(X)  r2(X)  a1  a2
~~~

**Answer:** Neither cascadeless nor strict because T2 read T1's uncommitted X. T2 rolls back after T1, illustrating a cascading abort. There is no out-of-order commit, so the recoverable condition is not violated in this schedule ending in two aborts.

**Exercise 3.** Classify the schedule:

~~~text
w1(X)  w2(Y)  c2  c1
~~~

**Answer:** Strict, assuming X and Y are independent and no other operations exist. T2 writes Y while T1 has not committed X, without accessing uncommitted X.

**Exercise 4.** T1 wrote X, and T2 reads the **previously committed** version of X in an MVCC system. Is this a dirty read?

**Answer:** No. A dirty read requires T2 to read T1's uncommitted data. When modeling schedules in single-version notation, adjust the representation to reflect the version T2 actually read.

**Exercise 5.** A schedule is strict. Can we conclude it is conflict-serializable?

**Answer:** No. Strictness does not prevent all dependency cycles caused by reads preceding writes; serializability must be checked separately.

## 12. Practical meaning for concurrent applications

When a Java/Spring application interacts with a database, the goal is not to manually schedule individual \`r_i(X)\` and \`w_i(X)\` steps; the DBMS already provides transactions, locks, MVCC, and recovery. However, the schedule model helps ask the right questions when investigating bugs:

- Is a `SELECT` seeing a **committed** value or another transaction's uncommitted new version?
- Can an `UPDATE` overwrite while another transaction still holds an unconfirmed change on the same row?
- When one transaction rolls back, do other transactions have to abort because they consumed its data?
- Does the system maintain recoverability while still suffering **lost updates, write skew, or non-repeatable reads**?
- Which properties do the isolation level, locks, MVCC, and retry policy actually guarantee?

Consider an order placement scenario where two transactions both decrement inventory: avoiding dirty reads and dirty writes is a baseline safety condition, yet you still need to check how quantities are updated, non-negative constraints, isolation levels, and retry strategies on conflict. A strict schedule can still produce business-incorrect results if the application overlooks dependencies formed by earlier reads and later writes.

**Distinction to remember:** a **recoverable** schedule controls **COMMIT order when read dependencies exist**; a **cascadeless** schedule forbids **reading uncommitted data from another transaction**; a **strict** schedule forbids **both reading and writing an item written by another unfinished transaction**. The containment \`strict ⇒ cascadeless ⇒ recoverable\` identifies levels of recovery safety, while **serializability** is a separate criterion that must be evaluated independently.
