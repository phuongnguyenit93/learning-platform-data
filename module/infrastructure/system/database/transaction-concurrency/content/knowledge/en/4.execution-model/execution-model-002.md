# Serial Execution and Interleaved Execution Across Multiple Transactions

When multiple users access a database, the database management system (DBMS) often has to handle multiple transactions over overlapping time intervals. The mere fact that transactions coexist does not tell us in what order their statements are arranged. The **transaction execution model** helps us describe that order, analyze outcomes, and determine which execution schedules are safe.

There are two fundamental ways to organize execution:

- **Serial execution:** completing all operations of one transaction before starting any operation of the next transaction.
- **Interleaved execution:** operations of multiple transactions are interleaved over time, while the order of operations within each individual transaction is preserved.

Interleaving helps the DBMS utilize I/O wait time, serve more requests, and improve responsiveness. However, when transactions read or write shared data, the interleaving order can change the result. The goal of **concurrency control** is to allow useful interleaved schedules while preserving isolation guarantees and committed data invariants.

## 1. Transactions and execution schedules

A **transaction** is a unit of work on data with a start point and ending in either `COMMIT` or `ROLLBACK`. In execution schedule theory, we typically simplify a transaction into basic operations:

| Symbol | Meaning |
|---|---|
| `R1(X)` | Transaction `T1` reads data item `X` |
| `W1(X)` | Transaction `T1` writes data item `X` |
| `R2(Y)` | Transaction `T2` reads data item `Y` |
| `W2(Y)` | Transaction `T2` writes data item `Y` |
| `C1` or `COMMIT1` | `T1` commits |
| `A1` or `ABORT1` | `T1` aborts/rolls back |

These symbols are a **logical model**, not SQL syntax. `R1(X)` may represent a `SELECT` statement, while `W1(X)` may represent an `UPDATE` statement. In a real DBMS, a single SQL statement can read or write multiple rows and perform many internal operations; the simplified model helps us reason about conflict relationships before examining implementation details.

For example, given two transactions:

```text
T1: R1(X) -> W1(X) -> C1
T2: R2(Y) -> W2(Y) -> C2
```

A **schedule** is the overall order in which the operations of the participating transactions are executed/observed in the model, while preserving the **internal order** of each transaction. For instance, `R1(X)` must precede `W1(X)` if that is `T1`'s program order.

The schedule:

```text
R1(X) -> R2(Y) -> W2(Y) -> W1(X) -> C2 -> C1
```

is a valid interleaved schedule of the two operation sequences above, because the individual order of both `T1` and `T2` is preserved. Conversely, moving `W1(X)` before `R1(X)` alters `T1`'s program and is not a valid schedule for the definition above.

In academic literature, we also encounter **history**, which emphasizes the operations that actually occurred and the results observed by transactions/clients. When examining correctness, we must consider reads, writes, commits, aborts, and sometimes the values read—not just the order in which transactions started.

## 2. Serial execution: one transaction finishes before the next begins

Suppose `T1` updates account A, and `T2` updates account B. There are two serial orders:

```text
Serial schedule S1:
Time       ---------------------------------------->
T1:        R1(A) -- W1(A) -- C1
T2:                              R2(B) -- W2(B) -- C2

Serial schedule S2:
Time       ---------------------------------------->
T2:        R2(B) -- W2(B) -- C2
T1:                              R1(A) -- W1(A) -- C1
```

In each schedule, **no operation of the second transaction appears between two operations of the first transaction**. When `T1` runs before `T2`, `T2` operates on the state formed after `T1` finishes, according to the relevant read/write rules.

### Why are serial schedules easy to reason about?

If each transaction, when run alone on a valid state, maintains all invariants, then running them one after another in a serial order makes correctness straightforward to prove: the output of the preceding transaction becomes valid input for the following transaction.

For example, `T1` transfers 100 from A to B and `T2` transfers 50 from B to A. When executed serially, every step of one transaction is processed completely before the other begins; intermediate observations of one transaction do not cut across the update process of the other.

However, **serial does not mean every transaction will succeed**. A transaction may still be rejected due to insufficient balance, a `UNIQUE` constraint violation, or an application error. Serial execution only describes the processing order between transactions; it does not automatically fix business-logic bugs inside a transaction itself.

### Limitations of enforcing serial execution

A DBMS may need to wait on disk reads, log writes, network transfers, computation, or client round-trips. If the system only runs one transaction at a time globally, other resources sit idle while the current transaction waits on I/O.

For example, `T1` may be waiting to read a data page from disk while `T2` only needs to operate on another page already in memory. Allowing `T2` to proceed while `T1` waits can increase throughput and reduce response time. This is a major motivation for interleaved execution.

In real systems, “serial” should not be misunderstood as meaning the DBMS only has one CPU thread; a serial schedule is **a logical ordering relationship between transactions**.

## 3. Interleaved execution: steps of multiple transactions alternate

An interleaved schedule can be visualized as:

```text
Time       ------------------------------------------------->

T1:        R1(X) ------ W1(X) ----------------- C1
T2:                R2(Y) ------ W2(Y) ---------------- C2

Order:     R1(X), R2(Y), W1(X), W2(Y), C1, C2
```

Both transactions make progress concurrently, while their internal orders remain intact:

- `T1` reads `X`, then writes `X`, then commits.
- `T2` reads `Y`, then writes `Y`, then commits.

If `X` and `Y` are completely independent data items, this interleaved schedule typically creates no read/write conflicts between the two transactions. The system can process them flexibly while still achieving an effect equivalent to a serial schedule.

### Interleaving differs from physical parallelism

**Interleaving** describes the logical order of operations, not how many CPU cores they run on:

```text
Single processor, interleaved:
  CPU:  [T1] [T2] [T1] [T2] [T1] [T2]

Two processors, physically parallel execution:
  CPU1: [T1] [T1] [T1] [T1]
  CPU2: [T2] [T2] [T2] [T2]
```

Both execution patterns can be **concurrent** because the execution intervals of the transactions overlap. The first case is not physically parallel on the CPU; the second case is. For truly overlapping operations, schedule analysis typically uses their logical effective order—for instance, the order determined by locking/MVCC and commit mechanisms. You cannot deduce isolation levels solely from a CPU timeline diagram.

## 4. Key example: an interleaved schedule can produce an incorrect read

Suppose there are two accounts in the same DB:

```text
A = 1,000
B =   500
Total A + B = 1,500
```

Two transactions:

- **T1:** transfers 100 from A to B, writing `A = 900`, writing `B = 600`, then committing.
- **T2:** reports the total balance by reading A, reading B, summing them, then committing.

If run serially as `T2 -> T1`, `T2`'s report is `1,500` (before transfer). If run serially as `T1 -> T2`, the report is still `1,500` (after transfer). Both serial schedules are correct.

However, the following interleaved schedule can occur if the isolation level allows each read to see a different commit point:

| Order | Transaction T1 — transfer | Transaction T2 — report | Values held by T2 |
|---:|---|---|---|
| 1 | | `R2(A)`, reads `1,000` | `a = 1,000` |
| 2 | `W1(A)`, updates to `900` | | |
| 3 | `W1(B)`, updates to `600` | | |
| 4 | `C1` | | |
| 5 | | `R2(B)`, reads `600` | `b = 600` |
| 6 | | Computes `a + b` then `C2` | **1,600** |

Operation schedule:

```text
R2(A) -> W1(A) -> W1(B) -> C1 -> R2(B) -> C2
```

Even though `T1` transferred the money correctly and committed completely, **T2 combines the old balance of A with the new balance of B**, reporting `1,600`. This is an example of an inconsistent observation across multiple reads within a transaction.

In PostgreSQL, if `T2` uses **two separate `SELECT` statements** at `READ COMMITTED`, each statement can take a fresh snapshot and a similar situation can occur. You should not infer that a single `SELECT SUM(...)` statement in PostgreSQL mixes two snapshots within the same statement: the example here intentionally uses **two separate read queries**.

SQL example for `T2`:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance FROM accounts WHERE id = 'A'; -- 1000
-- T1 updates both A and B, then COMMITs between these two SELECTs.
SELECT balance FROM accounts WHERE id = 'B'; -- 600

-- The application sums the two results to 1600.
COMMIT;
```

What went wrong is not that `T1` only committed “half a transaction.” Rather, the **interleaving between the two reads** caused `T2` to observe two different points in time.

## 5. When is an interleaved schedule equivalent to a serial schedule?

Not every interleaved schedule is problematic. The DBMS's goal is to allow schedules whose outcome is equivalent to running the transactions serially in some order.

The core concept is **serializability**.

A schedule is called *serializable* if it is equivalent to **some serial schedule** under the equivalence criterion being used. This expresses the correctness of concurrent execution without requiring transactions to literally run one after another in a queue.

There are multiple notions of equivalence; two common ones are:

- **Conflict equivalence:** preserves the order of every pair of conflicting operations between transactions.
- **View equivalence:** preserves which source each read obtains its value from and which writes are final for each data item, in the theoretical model.

**Conflict serializability** is the standard criterion for learning how to analyze schedules with graphs. **View serializability** can accept certain schedules that conflict serializability rejects, such as some schedules with *blind writes*. Therefore, when saying a “serializable schedule,” you need to know which theoretical criterion or specific isolation level is meant.

### 5.1. Conflicting operations

Two operations are considered conflicting in the simple read/write model when:

1. They belong to **two different transactions**.
2. They access the **same data item**.
3. **At least one operation is a write**.

| Operation pair on the same `X` | Conflicting? | Why? |
|---|---|---|
| `R1(X)` and `R2(X)` | No | Both only read; swapping order does not change stored values |
| `R1(X)` and `W2(X)` | Yes | Swapping order can change the value `T1` reads |
| `W1(X)` and `R2(X)` | Yes | Swapping order can change the value `T2` reads |
| `W1(X)` and `W2(X)` | Yes | Swapping order can change the final written value |
| `W1(X)` and `R2(Y)` with `X ≠ Y` | No | Different data items in the model |

For example, if `T1` writes `X` before `T2` reads `X`, we must preserve that order for two schedules to be *conflict equivalent*. However, `R1(X)` and `R2(Y)` can be swapped when no other constraints apply.

### 5.2. Example of an interleaved schedule that is still conflict-serializable

Consider:

```text
T1: R1(A), W1(A), R1(B), W1(B), C1
T2: R2(C), W2(C), R2(A), W2(A), C2
```

Both transactions operate on A; items B and C belong to only one transaction each. Consider an interleaved schedule:

```text
S_good:
R1(A) -> R2(C) -> W2(C) -> R1(B) -> W1(A)
      -> W1(B) -> C1 -> R2(A) -> W2(A) -> C2
```

`T2`'s operations on C interleaved before `T1` finished. However, for item A, all operations of `T1` touching A occur before `T2`'s operations touching A. There is no conflict in the opposite direction.

Therefore, this schedule has an effect equivalent to the serial order **`T1 -> T2`** with respect to read/write conflicts. This example shows that **interleaved execution does not necessarily break serializability**.

### 5.3. Example of an interleaved schedule that is not conflict-serializable

Suppose `X = 100`. Each transaction wants to increment `X` by 10, following an application pattern that reads the value and computes the new number:

```text
T1: R1(X=100) -> compute 110 -> W1(X=110) -> C1
T2: R2(X=100) -> compute 110 -> W2(X=110) -> C2
```

Interleaved schedule:

```text
R1(X) -> R2(X) -> W1(X) -> W2(X) -> C1 -> C2
```

The final result is `X = 110`, instead of `120` as when two independent increments run serially and neither update is lost. This is a **lost update** scenario caused by read–compute–write on a stale value. In a specific DBMS, locks, isolation levels, version checks, or conflict-detection mechanisms may block or fail this schedule.

This schedule is not conflict-serializable: `R1(X)` precedes `W2(X)` creating `T1 -> T2`, while `R2(X)` precedes `W1(X)` creating `T2 -> T1`. The two ordering requirements contradict each other.

## 6. Checking conflict serializability with a graph

A **precedence graph**, also called a **serialization graph** in the conflict model, represents ordering constraints between transactions:

1. Create a vertex for each transaction `Ti`.
2. For every pair of **conflicting** operations on the same data item, if `Ti`'s operation precedes `Tj`'s operation in the schedule, add a directed edge `Ti -> Tj`.
3. If the graph **has no cycles**, the schedule is *conflict-serializable*. Any topological order of the graph is an equivalent serial order.
4. If the graph **has a cycle**, the schedule is **not conflict-serializable**.

For example, schedule `S_good` above has the edge:

```text
T1 ───────> T2
     (on A)

No cycles.
Equivalent serial order: T1, T2.
```

The lost update schedule has two edges:

```text
   (R1 before W2)
T1 ───────────────> T2
 ^                  |
 |                  |
 +──────────────────+
   (R2 before W1)

Cycle T1 -> T2 -> T1.
```

For the total balance report example:

```text
R2(A) -> W1(A) -> W1(B) -> C1 -> R2(B) -> C2

R2(A) before W1(A) : T2 -> T1
W1(B) before R2(B) : T1 -> T2

T1 <----> T2  (has cycle)
```

The graph shows there is no serial order that both puts `T2` before `T1` (to preserve the read value of A) and puts `T1` before `T2` (to preserve the read value of B).

### Notes when constructing the graph

- Do not create an edge for two operations belonging to the **same transaction**: internal order is already fixed.
- Do not create an edge for two **read-only** operations on the same data.
- Do not infer an edge merely because `T1` started before `T2` or committed before `T2`; you must inspect conflicting operations.
- As a schedule involves more transactions and data items, the graph has more edges, but the cycle-detection rule stays the same.
- The analysis above is a theoretical model of read/write operations; mapping real SQL onto data items and conflicts can be more complex due to conditional queries, predicates, indexes, snapshots, and phantoms.

The conflict graph is an important learning tool; it does not mean applications must build graphs on every DB call. The DBMS implements concurrency control protocols to prevent or detect schedules that violate isolation guarantees.

## 7. Commit order and recoverability are a separate question

A schedule can be conflict-serializable yet still **read uncommitted data**. Therefore, in addition to serializability, we must examine recovery properties when transactions abort.

Suppose `T1` writes `X` and `T2` reads the new value before `T1` commits:

```text
W1(X) -> R2(X) -> C1 -> C2
```

On the conflict graph, there is only the edge `T1 -> T2`, so this schedule is conflict-serializable. However, at the time of `R2(X)`, `T1`'s value is **uncommitted**. If `T1` later aborts instead of committing, `T2` has already relied on aborted data.

Properties to distinguish:

| Schedule property | Requirement | Meaning |
|---|---|---|
| **Recoverable** | If `Tj` reads a value written by `Ti`, `Tj` may only commit after `Ti` has committed | Avoids a committed transaction depending on an aborted transaction |
| **Cascadeless** | Disallows reading values written by another transaction while that transaction has not yet committed | Avoids cascading aborts caused by dirty reads |
| **Strict** | Disallows other transactions from reading or overwriting a data item written by an unfinished transaction | Simplifies recovery and prevents dirty reads and dirty writes |

The standard relationship in this model is:

```text
Strict  =>  Cascadeless  =>  Recoverable
```

The converse is not necessarily true.

### Non-recoverable schedule

```text
W1(X) -> R2(X) -> C2 -> A1
```

`T2` already **committed** a result based on `T1`'s data, yet `T1` aborted. You cannot simply roll back `T2` like an uncommitted transaction. This is a **non-recoverable** schedule.

### Cascading abort

```text
W1(X) -> R2(X) -> A1 -> A2
```

`T2` read `T1`'s uncommitted data. When `T1` aborts, `T2` must also abort if it depended on that value. If multiple transactions read in a chain, aborts can cascade widely.

### Strict schedule

```text
W1(X) -> C1 -> R2(X) -> W2(X) -> C2
```

Here, `T2` only reads/writes `X` after the transaction that previously wrote `X` has finished with a commit. If `T1` aborts, `T2` can proceed based on the rolled-back state, depending on the actual order and outcome.

**Serializability** and **recoverability/strictness** are not the same concept. A schedule can be conflict-serializable yet inconvenient or unsafe for recovery if it allows reading uncommitted data.

## 8. Which mechanisms does a DBMS use to organize interleaved schedules?

To provide concurrency while protecting data, DBMSs use different mechanisms. Below are the main groups of ideas, tied directly to operation ordering.

### 8.1. Locking

A DBMS may use:

- **Shared/read lock:** allows compatible read operations depending on the lock model.
- **Exclusive/write lock:** protects data being written, restricting conflicting operations.
- **Row/table/predicate/range locks:** locks at varying scopes; details depend on the DBMS.

For example, when `T1` holds a write lock on `X`, `T2` wanting to write or read under an incompatible lock mode may have to wait:

```text
T1: LOCK X -> W1(X) ------------ C1 -> UNLOCK X
T2:               request LOCK X -> wait -> LOCK X -> W2(X) -> C2
```

**Two-Phase Locking (2PL)** is a family of protocols with a lock-acquisition phase and a lock-release phase; once lock release begins, no new locks may be acquired in standard 2PL. 2PL ensures conflict serializability under the protocol's assumptions. **Strict 2PL** holds write locks until commit/abort to prevent non-strict schedules.

Locks have a cost: a transaction holding locks too long can force many other transactions to wait. Two transactions holding different locks and waiting on each other's locks can cause a **deadlock**. DBMSs typically have mechanisms to detect or resolve deadlocks, such as aborting one transaction so the other can proceed.

### 8.2. MVCC and snapshots

**Multi-Version Concurrency Control (MVCC)** maintains multiple logical versions of data, allowing reads to see an appropriate snapshot without necessarily waiting on every write operation.

Instead of a single copy of `X` being overwritten immediately, the DBMS manages versions and visibility rules:

```text
Old version of X ------> New version of X
       ^                        ^
       |                        |
  snapshot S_old           snapshot S_new
```

In PostgreSQL at `READ COMMITTED`, two separate `SELECT` statements in the same transaction can use snapshots from two different points in time. In PostgreSQL at `REPEATABLE READ`, ordinary queries within the transaction use a more stable snapshot; exact behavior in other DBMSs may differ.

**MVCC does not automatically mean serializable.** A consistent snapshot per transaction can still allow anomalies such as *write skew* under certain isolation levels. To guarantee serializability, the DBMS may need additional conflict detection, locks, validation, or dedicated serializable mechanisms.

### 8.3. Optimistic concurrency control

In the **optimistic** approach, transactions can read and compute without holding conflicting locks throughout execution, and then **validate** before writing/committing whether the data they relied on has changed. When validation fails, the transaction must abort and retry appropriately.

At the application level, a **version check** pattern can be applied:

```sql
-- The application already read a row with version = 7.
UPDATE documents
SET content = 'new content',
    version = version + 1
WHERE id = 42 AND version = 7;
```

If the updated row count is 0, the version changed or the row no longer exists; the application must reload the data, inspect the conflict, and decide whether to retry or notify the user. Such a conditional `UPDATE` prevents **one form of lost update on the same row**, but does not automatically handle multi-row invariants and is not equivalent to a system-wide serializability proof.

### 8.4. Timestamp ordering

Some protocols use timestamps/transaction order to decide which operation can read or write which version. If an operation violates the intended order, the system may have to abort and restart the transaction. Details of timestamp ordering, MVCC, locking, and hybrid variants depend on the DBMS design.

All of the mechanisms above address the same question: **how to let multiple transactions make progress concurrently while preventing or detecting schedules incompatible with the chosen isolation guarantee?**

## 9. How isolation levels affect which schedules are allowed

An **isolation level** is a contract specifying how strongly a transaction is shielded from the effects of other transactions. It determines the class of execution schedules the DBMS may allow, while also impacting performance and wait/abort rates.

| Isolation level | High-level view | What to keep in mind when reasoning about schedules |
|---|---|---|
| `READ UNCOMMITTED` | Weakest isolation level in the SQL model | DBMS-dependent; PostgreSQL treats it like `READ COMMITTED` and disallows dirty reads |
| `READ COMMITTED` | Observes only committed data per DBMS rules | Two separate reads can see two different points in time |
| `REPEATABLE READ` | Stronger protection against changing results on re-reads | Semantics and remaining allowed anomalies vary by DBMS |
| `SERIALIZABLE` | Successful transactions must have an effect equivalent to a serial schedule | May block or force a transaction to abort/retry to maintain the guarantee |

Do not reason that “since a transaction is open, every read sees the same state.” You must know the isolation level and the DBMS's snapshot/locking behavior.

Furthermore, **Serializable does not require the DBMS to literally run each transaction from start to finish in a single-file queue**. The system can still interleave aggressively, then use appropriate mechanisms to ensure committed transactions have an effect equivalent to serial execution.

Different DBMSs implement serializable differently. For example, PostgreSQL can report a **serialization failure** with SQLSTATE `40001`, requiring the application to retry the **entire transaction** because earlier read/write decisions may no longer be valid.

## 10. Execution schedule in the last-item sale scenario

Suppose an `inventory` table has a product with `quantity = 1`. Two customers order this product simultaneously.

### 10.1. Read-then-write schedule based on a stale value

Each customer's application executes:

1. Read `quantity`.
2. If `quantity > 0`, confirm the order.
3. Write `quantity = read_quantity - 1`.

A dangerous interleaved schedule:

| Step | T1 — Customer A | T2 — Customer B |
|---:|---|---|
| 1 | Read `quantity = 1` | |
| 2 | | Read `quantity = 1` |
| 3 | Accept order A | |
| 4 | | Accept order B |
| 5 | Write `quantity = 0` | |
| 6 | | Write `quantity = 0` |
| 7 | Commit | Commit |

Inventory still shows 0, yet two orders were placed for a single item. Each transaction made its decision based on the same stale data; this is a consequence of the execution schedule and how the application checks the condition.

### 10.2. Putting the condition into an atomic update

In PostgreSQL, you can use:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0
RETURNING quantity;

-- Only create/confirm the order in the same transaction if UPDATE
-- returns exactly one row.
-- If no rows are returned: out of stock, do not confirm the order.

COMMIT;
```

When two transactions contend on the same row, PostgreSQL handles the write conflict using locking and the corresponding update rules. After the first transaction finishes, the waiting transaction evaluates the condition against the appropriate state, or encounters an error to handle depending on the isolation level. **Both cannot succeed in deducting the last item** under this conditional update statement.

If order confirmation resides in another database or service, the local transaction only protects data within its own scope; distributed workflows still require dedicated design. The example here illustrates changing a **single-row contention schedule** via a properly conditioned write operation.

## 11. Balancing safety and concurrency

In practice, the choice is not limited to “run everything serially” versus “allow all operations to interleave freely.” A DBMS and application can achieve safety by **serializing only truly conflicting accesses**, while letting independent work interleave.

For example:

- Two transactions reading only independent data can proceed concurrently very efficiently.
- Two transactions updating **the same inventory row** must be arbitrated so they do not oversell.
- Multiple transactions accessing different rows can still run concurrently when no shared invariant creates a dependency.
- A transaction holding locks across a slow HTTP call can prolong wait times for every other transaction needing the same row.

Costs to monitor include transaction latency, lock wait time, deadlock rate, serialization failure rate, retry counts, and contention on “hot” rows. Adding more workers or connections will not necessarily raise throughput if transactions all queue for the same resource.

### Tips when designing transactions

1. **Identify invariants:** what must never be violated after commit?
2. **Identify shared data:** which rows, keys, predicates, or resources do multiple transactions touch together?
3. **Identify dangerous schedules:** could transactions read stale values, overwrite each other, observe half-completed work, or rely on snapshots from different points in time?
4. **Choose protection mechanisms:** constraints, conditional updates, locks, MVCC/snapshots, isolation levels, and appropriate retries.
5. **Keep transactions short enough:** avoid unnecessary computation or network waits while holding locks/resources.
6. **Handle abort/retry intentionally:** retry the entire relevant decision unit, cap retry attempts, and guard side effects with idempotency where needed.

For critical data, a schedule where the final data “looks reasonable” is not enough. You must demonstrate that invariants are protected across **every schedule the system can allow** under the chosen isolation level and mechanisms.

## 12. Practice exercises on reading execution schedules

### Exercise 1: Which schedules are serial?

Given:

```text
T1: R1(A), W1(A), C1
T2: R2(B), W2(B), C2
```

Three schedules:

```text
S1: R1(A), W1(A), C1, R2(B), W2(B), C2
S2: R1(A), R2(B), W1(A), W2(B), C1, C2
S3: R2(B), W2(B), C2, R1(A), W1(A), C1
```

**Answer:** `S1` and `S3` are serial. `S2` is interleaved, yet has no conflicts between the two transactions because they access different data items, so it is still equivalent to a serial schedule in the model.

### Exercise 2: Using a precedence graph

Given:

```text
S: R1(X), W1(X), R2(X), W2(Y), R1(Y), C1, C2
```

Identify the edges in the graph.

**Answer:**

- `W1(X)` precedes `R2(X)` ⇒ edge `T1 -> T2`.
- `W2(Y)` precedes `R1(Y)` ⇒ edge `T2 -> T1`.
- The graph has a cycle `T1 -> T2 -> T1`, so the schedule is **not conflict-serializable**.

### Exercise 3: Is conflict-serializable enough for recoverability?

Given:

```text
S: W1(X), R2(X), C2, A1
```

**Answer:** There is only the conflict constraint `T1 -> T2`, so the graph is acyclic; the schedule is conflict-serializable under the operation model. However, `T2` commits after reading `T1`'s uncommitted value, and `T1` aborts later. The schedule is **not recoverable**. This is why we must also examine commit/abort points and rules preventing dirty reads.

### Exercise 4: Incorrect result even without overwriting updates?

T1 transfers money from A to B; T2 reads A before T1 commits and reads B after T1 commits. Neither transaction overwrites the other's value.

**Answer:** `T2` can still compute an incorrect total if the two reads use two different snapshots. The issue lies in the **interleaved schedule and isolation level**, without necessarily having a lost update or dirty write.

## 13. Common misconceptions

**“Interleaving means the schedule is unsafe.”** False. Many interleaved schedules are serializable—for example, when transactions access independent data or when the DBMS coordinates conflicts properly.

**“Two transactions calling BEGIN at the same time means they run in parallel.”** Insufficient to conclude. They may simply be interleaved, or one may be waiting on a lock. Parallelism describes physical execution, whereas a schedule describes operation ordering.

**“Committing in the order T1 then T2 means the schedule is equivalent to T1 before T2.”** Not always true. Conflicting read/write operations **prior to commit** determine the mandatory ordering relationships in the precedence graph.

**“If the final value is right, the schedule must be serializable.”** No. Two schedules can coincidentally yield the same value for one input dataset while still differing in read/write relationships or producing different results on other inputs. Serializability is a property of the schedule under an equivalence model, not proven by a single observed value.

**“Inside a transaction, you cannot read old data.”** False. Snapshots and isolation levels determine which data each statement sees; replication can also introduce lag independent of local DB isolation.

**“Serializable forces every transaction to run strictly single-file.”** No. An implementation can interleave operations and then use locking, validation, or conflict detection to guarantee that the outcome of successful transactions is equivalent to some serial order.

## 14. How to think when encountering a multi-transaction schedule

For any execution description, follow this sequence of questions:

1. **What does each transaction do and what is its internal order?** Write out the `R/W/C/A` operations along with the relevant data items.
2. **Is the overall schedule serial or interleaved?** Check whether operations of one transaction appear between operations of another.
3. **Are there conflicting operations?** Find pairs on the same data item belonging to different transactions with at least one write.
4. **Is there a conflict-equivalent serial schedule?** Build the precedence graph and check for cycles.
5. **Is the schedule safe when a transaction aborts?** Check for dirty reads, dependent commits, and recoverable/cascadeless/strict properties.
6. **What does the real DBMS guarantee?** Identify the isolation level, locking/MVCC behavior, constraints, and retry mechanisms.

Understanding the distinction between **serial order**, **interleaved schedules**, and **interleaved yet serializable schedules** explains how a DBMS can serve many concurrent users while preserving data correctness. What must be protected is not the total absence of interleaving, but **the ordering constraints and invariants when multiple transactions access data concurrently**.
