# Representing Execution Schedules with Read, Write, COMMIT, and ROLLBACK Operations

When multiple transactions run nearly simultaneously, the database must decide when to execute the read, write, commit, or rollback operations of each transaction. An **execution schedule** is a way of recording the order of those operations. It helps us analyze a concurrency scenario in concrete steps, rather than simply saying vaguely that “two transactions run at the same time.”

A transaction can be completely correct when executed alone, yet the result may differ if its operations interleave with another transaction. In the topic of *Database Transaction Concurrency*, the execution schedule model is the tool for identifying outcomes such as dirty read, lost update, non-repeatable read, and write skew; and at the same time explaining why commit, rollback, and transaction isolation levels matter.

This lesson uses a conceptual model based on **read/write** operations. In implementation, a database management system may execute a single SQL statement using multiple internal operations, multiple data versions, and different locking mechanisms. Therefore, symbolic schedules are a model for reasoning, not a complete log of every physical operation in the database engine.

## 1. Transactions and execution schedules

Suppose a system has two transactions:

- **T1** transfers 20 from account A to account B.
- **T2** reads the balances of A and B to generate a total balance report.

Initial state:

| Data item | Value |
|---|---:|
| A | 100 |
| B | 100 |
| A + B | 200 |

If only T1 runs, the post-commit balances are A = 80, B = 120, and the total is still 200. If T2 reads both balances before T1, the total is 200; if it reads both after T1, the total is still 200.

The problem appears when **T2 reads A at one point in time and reads B at another**, while T1 has transferred money between the two reads. For example, if T2 reads A = 100 before T1 commits, but reads B = 120 after T1 commits, the total T2 computes is **220**. Each individual value was a valid value at some point; the combined pair of values does not correspond to a consistent state of the transfer operation.

To see this clearly, we need to break transactions down into **primitive operations** and arrange them onto a schedule.

### Three concepts to keep distinct

| Concept | Description |
|---|---|
| **Transaction** | A logically related sequence of operations, terminated by commit or rollback |
| **Operation** | A single step in the sequence: read, write, confirm, or abort |
| **Schedule** | A specific interleaved ordering of operations belonging to one or more transactions, preserving the internal order of each transaction |

A schedule can contain very many operations, but it must always preserve the answers to two questions: **which transaction does this operation belong to**, and **does it occur before or after another operation**.

## 2. The R, W, C, and A notation

In concurrency control theory literature, the commonly used notation is:

| Symbol | Name | Meaning |
|---|---|---|
| `R1(A)` | Read | T1 reads data item A |
| `W1(A)` | Write | T1 writes a new value for A |
| `R2(B)` | Read | T2 reads data item B |
| `W2(B)` | Write | T2 writes a new value for B |
| `C1` | Commit | T1 is committed |
| `C2` | Commit | T2 is committed |
| `A1` | Abort | T1 is aborted and its uncommitted effects must be undone |
| `A2` | Abort | T2 is aborted and its uncommitted effects must be undone |

Some texts write `r1(x)`, `w1(x)`, `c1`, `a1`; or write `ROLLBACK(T1)` instead of `A1`. All these notations express the same idea. The subscripts **1, 2, 3, ...** are transaction identifiers, not chronological order. The letters **A, B, X, Y** are logical data items, not fixed table names.

In this lesson:

- `R1(A)=100` is used when we want to specify the value T1 sees.
- `W1(A:=80)` is used when we want to specify the value T1 writes.
- `C1` and `A1` represent the **outcome of the entire transaction**, not an additional read or write operation.
- The symbol `A1` for *abort* is distinct from the data item `A`; check the subscript and parentheses to avoid confusion.

Example:

~~~text
R1(A)  W1(A)  R2(B)  C1  W2(B)  C2
~~~

This can be read as: T1 reads A, T1 writes A, T2 reads B, T1 commits, T2 writes B, T2 commits.

### SQL operations do not always correspond to a single R or W

An SQL statement:

~~~sql
UPDATE accounts
SET balance = balance - 20
WHERE id = 1 AND balance >= 20;
~~~

both needs to **inspect the current value** of the account and **write the new value** if the condition holds. In the simple model, this can be expressed as `R1(A)` followed by `W1(A)`; in a real engine, read-for-update operations may involve row locks or re-evaluating the condition after waiting on another transaction.

Similarly, a `SELECT SUM(...)` may read multiple rows; an `INSERT` may read an index to check constraints; a `DELETE` statement may affect multiple data items. Schedule notation helps **distill** the points that matter for concurrent contention.

## 3. Rules for forming a valid schedule

Suppose a program defines T1 as follows:

~~~text
T1:
  R1(A)
  W1(A)
  R1(B)
  W1(B)
  C1
~~~

T2 is defined as:

~~~text
T2:
  R2(A)
  R2(B)
  C2
~~~

A schedule is formed by **interleaving** the operations of T1 and T2 while **preserving the order of operations within each transaction**. For example, `R1(A)` must precede `W1(A)`, and `W1(A)` must precede `R1(B)`, because that is T1's program order.

We can number positions in the schedule:

~~~text
S = [
  R1(A), W1(A),
  R2(A),
  R1(B), W1(B), C1,
  R2(B), C2
]
~~~

In S, the operation `R2(A)` sits between T1's write to A and write to B; yet the schedule still preserves each transaction's internal order.

If a transaction is aborted, the schedule ends that transaction with `A1` instead of `C1`. A single transaction cannot have both commit and abort outcomes in the same execution.

**Note:** A schedule that preserves program order can still be an unsafe schedule or one disallowed by a specific DBMS or isolation level. Being “notationally valid” does not automatically guarantee being “accepted by the database.”

## 4. Serial schedules and interleaved schedules

### 4.1. Serial schedule

A **serial** schedule completes all operations of one transaction before moving on to the next transaction.

For example, T1 runs to completion followed by T2:

~~~text
Time →
T1: R1(A)  W1(A:=80)  R1(B)  W1(B:=120)  C1
T2:                                           R2(A)=80  R2(B)=120  C2
~~~

Or T2 runs to completion followed by T1:

~~~text
Time →
T2: R2(A)=100  R2(B)=100  C2
T1:                             R1(A)  W1(A:=80)  R1(B)  W1(B:=120)  C1
~~~

In both of these serial schedules, T2 sees a complete state and reports a total of 200.

Serial schedules are easy to reason about, but forcing every transaction to queue strictly one after another can reduce resource utilization and throughput. Databases usually allow transactions to **interleave** to utilize multiple connections, CPUs, and I/O.

### 4.2. Interleaved schedule

An interleaved schedule can be represented with a timeline table:

| Step | T1: transfer | T2: report |
|---:|---|---|
| 1 | | `R2(A)=100` |
| 2 | `R1(A)=100` | |
| 3 | `W1(A:=80)` | |
| 4 | `R1(B)=100` | |
| 5 | `W1(B:=120)` | |
| 6 | `C1` | |
| 7 | | `R2(B)=120` |
| 8 | | `C2` |

In compact form:

~~~text
S = R2(A)  R1(A)  W1(A)  R1(B)  W1(B)  C1  R2(B)  C2
~~~

T2 reads A = 100 before T1 commits and reads B = 120 after T1 commits, so it computes a total of 220. This is an example of **read skew** across multiple reads. T2 does not read uncommitted values, because the first read occurs before T1's updates and the second read occurs after commit. In PostgreSQL under `READ COMMITTED`, two separate `SELECT` statements within the same transaction can observe two different snapshots, making this kind of schedule possible.

Important observation: **interleaving is not a bug in itself**. Whether there is an error depends on conflicting operations, business invariants, isolation levels, and the outcomes a transaction is permitted to observe.

## 5. Representing values over time

A schedule that only writes `R1(A), W1(A)` is sometimes insufficient to explain the data being read. When analyzing, you can annotate values alongside operations and include a state table.

Suppose A starts at 100, T1 subtracts 20, and T2 is read-only:

~~~text
Initial: A = 100

T1: R1(A)=100
T1: W1(A:=80)
T1: C1
T2: R2(A)=80
T2: C2

Final: A = 80
~~~

| Step | Operation | Latest committed A | Uncommitted written value | Notes |
|---:|---|---:|---:|---|
| 0 | Initialization | 100 | — | No transactions yet |
| 1 | `R1(A)=100` | 100 | — | T1 reads initial value |
| 2 | `W1(A:=80)` | 100 | 80 by T1 | Uncommitted |
| 3 | `C1` | 80 | — | T1 commits |
| 4 | `R2(A)=80` | 80 | — | T2 reads committed value |
| 5 | `C2` | 80 | — | T2 finishes |

This table distinguishes **the value a transaction is attempting to write** from **the committed value visible for observation**. A DBMS with MVCC can store multiple versions simultaneously, so the “latest committed value” is not guaranteed to be the value a specific transaction sees either: that transaction might be using an older snapshot.

Therefore, when multiple snapshots or multiple transactions are involved, the notation `R2(A)=...` should be accompanied by information on **which version T2 is reading**, or at least specify the assumed isolation level.

## 6. COMMIT as the boundary of confirmed results

Commit is not decorative syntax indicating that an `UPDATE` statement has finished running. It is the milestone where the database confirms the outcome of the **transaction**.

Example:

~~~text
Initial: A = 100

R1(A)=100
W1(A:=80)
R2(A)=?
C1
C2
~~~

The question mark does not have a single answer across all DBMSs:

- If T2 is allowed to perform a **dirty read**, it may see the uncommitted value 80.
- If T2 uses a snapshot committed before T1, it may see 100.
- If T2 requests a lock conflicting with T1, the operation may block until T1 finishes, and then read according to the semantics of the database and isolation level.
- If T2 starts after `C1` and reads fresh data under `READ COMMITTED`, it usually sees 80.

When modeling, you must **explicitly state the read assumption** rather than assuming that every `R2(A)` after `W1(A)` sees the new value.

Commit also affects **whether one transaction reads data from another transaction before or after the commit point**. This relationship is especially important in analyzing recoverability and cascading rollback.

## 7. ROLLBACK/ABORT changes the schedule outcome

Suppose T1 modifies A, encounters an error, and rolls back:

~~~text
Initial: A = 100

R1(A)=100
W1(A:=80)
A1
R2(A)=100
C2
~~~

After `A1`, T1's uncommitted change A:=80 is logically undone. T2 must not treat T1's value 80 as a committed change. In many DBMSs, rollback is implemented using undo logs, data versions, or recovery logs, rather than necessarily a client-visible reverse SQL statement.

The same sequence can be shown on a timeline:

~~~text
Time →
T1: R1(A) ─ W1(A:=80) ───── A1
T2:                             R2(A)=100 ─ C2
Committed A: 100 ─────────────────────────────── 100
~~~

In the outcome model, `A1` means the transaction **does not contribute committed changes**. However, operations that another transaction already performed *before* knowing T1 rolled back can still be affected if the engine allows reading uncommitted data. This is why it is necessary to analyze **both read operations and commit/abort order**, not just the final state.

### ROLLBACK does not erase history that already occurred

When writing a schedule:

~~~text
W1(A:=80)  R2(A)=80  A1
~~~

You must not delete `R2(A)` from the schedule as if it never happened. T2 **already read** the value produced by T1; if T2 used that value to write data or send a response, T1's rollback cannot automatically un-happen the past. We must continue tracking T2's outcome.

## 8. Dirty read and cascading rollback

A **dirty read** occurs when T2 reads a value written by T1 **before T1 commits**.

~~~text
Initial: A = 100

T1: W1(A:=80)
T2: R2(A)=80        ← reads T1's uncommitted data
T1: A1              ← T1 rolls back
T2: C2              ← T2 committed based on dirty value
~~~

If T2 actually uses the value 80, it may have produced a result that depends on a change that **is never committed**. This schedule also has a **recoverability** issue: T2 commits before the transaction it read from is confirmed.

Two types of schedules must be distinguished:

**Recoverable schedule:** if T2 reads a value written by T1, then T2 may only commit **after T1 has committed**.

~~~text
W1(A:=80)  R2(A)=80  C1  C2
~~~

This schedule is *recoverable* because `C1` precedes `C2`. However, T2 still read uncommitted data. If T1 rolls back before `C1`, T2 may also have to roll back. That is **cascading abort**: aborting one transaction forces the abort of transactions that consumed its uncommitted data.

**Cascadeless schedule (avoids cascading rollback):** T2 only reads a value written by T1 **after T1 commits**.

~~~text
W1(A:=80)  C1  R2(A)=80  C2
~~~

Thus, if T1 rolls back, T2 has never consumed that unconfirmed value. This is an intuitive way to see why isolation levels that forbid reading uncommitted data prevent this class of anomalies.

**Implementation note:** PostgreSQL does not allow dirty reads, even when `READ UNCOMMITTED` is requested (actual behavior is equivalent to `READ COMMITTED` in this respect). Dirty read schedules are **theoretical models** and may correspond to other mechanisms/engines, not PostgreSQL's default behavior.

## 9. Dirty write and the strict schedule requirement

A **dirty write** occurs when T2 overwrites a data item that T1 has written while T1 has not yet committed or rolled back.

~~~text
Initial: A = 100

W1(A:=80)
W2(A:=70)     ← T2 overwrites before T1 finishes
A1
C2
~~~

One problem is that undoing T1 must determine which state to restore without destroying T2's valid result. Many transactional databases prevent dirty writes using write locks or equivalent concurrency mechanisms.

The **strict schedule** concept provides a stronger condition: if T1 has written data item X, no other transaction **may read or write X until T1 commits or aborts**.

~~~text
NON-strict schedule:
  W1(A:=80)  R2(A)=80  C1  C2

Strict schedule:
  W1(A:=80)  C1  R2(A)=80  C2
~~~

In a strict schedule, after T1 writes A, all other transactions must wait for T1's outcome before reading or writing A under this model.

The relationship between these three properties is commonly summarized as:

~~~text
Strict
  ⇒ Cascadeless
  ⇒ Recoverable
~~~

The converse is **not necessarily true**:

- A recoverable schedule can still read uncommitted data and cause cascading aborts.
- A cascadeless schedule without dirty reads can still be non-strict if it allows dirty writes.
- A strict schedule makes recovery simpler, but strictness alone **does not guarantee serializability** and does not automatically enforce all business invariants.

## 10. Non-repeatable read in schedule form

A **non-repeatable read** occurs when the same transaction reads a data item twice and receives two different values because another transaction updated and committed in between.

~~~text
Initial: A = 100

R1(A)=100
W2(A:=90)
C2
R1(A)=90
C1
~~~

Here, T1 does not have the same snapshot across both reads. There is no dirty read: the second read observes T2's **committed** data. With PostgreSQL `READ COMMITTED`, two ordinary `SELECT` statements within the same T1 can see two different snapshots.

An explanatory table:

| Step | Transaction | Result |
|---:|---|---|
| 1 | T1: `R1(A)` | 100 |
| 2 | T2: `W2(A:=90)` | Prepares new value |
| 3 | T2: `C2` | Value 90 committed |
| 4 | T1: `R1(A)` | 90 |
| 5 | T1: `C1` | Finishes |

At PostgreSQL `REPEATABLE READ`, T1's ordinary reads use a consistent transaction snapshot (aside from differences related to changes made by T1 itself), so this differing-read pattern is prevented for updates from T2.

Remember that **non-repeatable read differs from dirty read**: the change observed on the second read is a committed change, not temporary uncommitted data.

## 11. Lost update: two transactions modifying based on an old value

**Lost update** is a classic scenario requiring both R and W to represent. Suppose A = 100, T1 wants to subtract 10, and T2 wants to subtract 20.

When run serially, the expected result is:

~~~text
T1 then T2: 100 - 10 - 20 = 70
T2 then T1: 100 - 20 - 10 = 70
~~~

If each transaction computes based on the old read value:

| Step | T1 | T2 |
|---:|---|---|
| 1 | `R1(A)=100` | |
| 2 | | `R2(A)=100` |
| 3 | `W1(A:=90)` | |
| 4 | `C1` | |
| 5 | | `W2(A:=80)` |
| 6 | | `C2` |

Schedule:

~~~text
R1(A)=100  R2(A)=100  W1(A:=90)  C1  W2(A:=80)  C2
~~~

The result is **80**, losing T1's subtraction of 10. Each transaction believes it subtracted money, but T2 wrote a value computed from a stale snapshot.

This schedule can arise from an application reading a value and then writing back the computed value:

~~~sql
-- T1 and T2 both read balance = 100 before writing.
SELECT balance FROM accounts WHERE id = 1;

-- T1 computes 100 - 10, writes 90.
UPDATE accounts SET balance = 90 WHERE id = 1;

-- T2 computes 100 - 20, writes 80.
UPDATE accounts SET balance = 80 WHERE id = 1;
~~~

These SQL statements illustrate **the read–compute–write pattern**. The exact lost update window depends on how the transaction/driver and isolation level execute. In PostgreSQL `READ COMMITTED`, an application pattern that reads and then writes a hardcoded value can overwrite updates when transactions run sequentially/concurrently.

If the business logic only needs to add/subtract relative to the current value, a relative write is usually safer:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE id = :account_id
  AND balance >= :amount
RETURNING balance;
~~~

In PostgreSQL `READ COMMITTED`, concurrent UPDATEs on the same row use row-locking mechanisms and re-evaluate the condition against the current row version after waiting. The application must still check the updated row count and place related business changes in an appropriate transaction.

If the computation must be based on previously read data, consider **optimistic locking** with a version column:

~~~sql
UPDATE accounts
SET balance = :new_balance,
    version = version + 1
WHERE id = :account_id
  AND version = :version_read;
~~~

When the result is 0 rows, the value read may be stale and the application needs to re-read or handle the conflict.

## 12. Write skew: writing to different rows can still be wrong

Not every dangerous schedule involves two transactions writing to the same row. Consider a hospital on-call shift with two doctors A and B currently on duty, and a rule that **at least one doctor must remain on duty**.

T1 wants to take A off duty, and T2 wants to take B off duty. Each transaction reads the status of both doctors and then updates only **its own row**:

~~~text
Initial: A_on_duty = true, B_on_duty = true

T1: R1(A)=true
T1: R1(B)=true

T2: R2(A)=true
T2: R2(B)=true

T1: W1(A:=false)
T2: W2(B:=false)

T1: C1
T2: C2
~~~

Both transactions read the same snapshot in which two doctors are still on duty; each transaction concludes “if I go off duty, one person still remains.” Yet the result after both commits is **nobody on duty**.

This schedule is an example of **write skew**. There is no `W1(A)` directly contending with `W2(A)`; T1 writes A, and T2 writes B. Looking only at *write–write* conflicts is insufficient to detect invariant violations spanning multiple rows.

In PostgreSQL, `REPEATABLE READ` uses snapshot isolation and can allow a write skew pattern like the one above. You can use `SERIALIZABLE` transactions with retry handling when aborted due to serialization failure, or lock a shared coordination row under a consistent protocol, or redesign the data so the invariant is enforced directly.

## 13. Conflicts between operations

Two operations are considered in **conflict** in the conflict-serializability model if they satisfy all three conditions:

1. They belong to **two different transactions**.
2. They access the **same data item**.
3. **At least one is a write operation**.

Classification table:

| Operation pair | Conflict? | Explanation |
|---|---|---|
| `R1(A)`, `R2(A)` | No | Both read A |
| `R1(A)`, `W2(A)` | Yes | T2 modifies what T1 read |
| `W1(A)`, `R2(A)` | Yes | T2 reads what T1 wrote |
| `W1(A)`, `W2(A)` | Yes | Two transactions both write A |
| `W1(A)`, `R2(B)` | No | Different data items |
| `R1(A)`, `W1(A)` | No under inter-transaction conflict definition | Both belong to T1; internal order is fixed |

**The order between conflicts matters greatly.** Example:

~~~text
S1: W1(A)  R2(A)
S2: R2(A)  W1(A)
~~~

The two schedules have the same set of operations but different conflict order, so T2 may observe different versions of A. Conversely, swapping two non-conflicting operations preserves the equivalence meaning of the schedule in this model.

When analyzing conflicts, `C1` and `A1` are not reads/writes on a data item, yet they **cannot be ignored** when analyzing uncommitted data, recoverability, locks, and final outcomes.

## 14. Precedence graphs and conflict-serializability

One way to check whether a schedule is conflict-equivalent to a serial schedule is to construct a **precedence graph** (dependency/serialization graph).

Construction method:

1. Create a vertex for each transaction in the schedule under analysis.
2. For every conflicting operation pair between Ti and Tj, if Ti's operation occurs before Tj's operation, add a directed edge **Ti → Tj**.
3. If the graph **has no cycles**, the schedule is **conflict-serializable**. A topological sort of the graph gives an equivalent serial transaction order with respect to conflicts.
4. If the graph **has a cycle**, the schedule is not conflict-serializable.

### Example without a cycle

~~~text
S = R1(A)  W1(A)  C1  R2(A)  W2(A)  C2
~~~

On the same data item A, all conflicts go from T1 to T2. The graph has one edge:

~~~mermaid
flowchart LR
  T1["T1"] --> T2["T2"]
~~~

We can serialize as T1 followed by T2. This schedule is already serial, so the result is easy to see; the same principle applies to interleaved schedules with non-conflicting operations.

Example with independent operations:

~~~text
R1(A)  R2(B)  W1(A)  W2(B)  C1  C2
~~~

T1 only touches A, T2 only touches B. There are no conflict edges between them, so this interleaved schedule is equivalent to both serial orders under the read/write model.

### Example with a cycle

Returning to the write skew schedule:

~~~text
R1(A)  R1(B)  R2(A)  R2(B)  W1(A)  W2(B)  C1  C2
~~~

The conflicts create edges in both directions:

- `R1(B)` precedes `W2(B)`, giving **T1 → T2**.
- `R2(A)` precedes `W1(A)`, giving **T2 → T1**.

~~~mermaid
flowchart LR
  T1["T1"] --> T2["T2"]
  T2 --> T1
~~~

Because there is a cycle, the schedule is not conflict-serializable. If T1 runs completely before T2, T2 sees A is already off duty and cannot take B off duty under the rule. If T2 runs completely before T1, the symmetric situation holds. Both transactions committing in the interleaved schedule produces an outcome equivalent to neither valid serial order.

**Limitation to keep in mind:** Conflict-serializability is a criterion of the read/write model over specific data items. It is a strong sufficient condition, but not every non-conflict-serializable schedule is business-incorrect; view-serializability is broader. Furthermore, **predicate reads** such as “count all unsold seats” can depend on changing row sets or phantoms, so practical analysis must represent the predicate range being read, not just the rows already seen.

## 15. Complete schedules, incomplete schedules, and aborted transactions

An observed schedule may end at a point where transactions are still open:

~~~text
R1(A)  W1(A)  R2(B)
~~~

This is a schedule **prefix**, not a fully completed schedule. We cannot yet conclude whether T1 committed or will roll back; nor do we know what T2 will read or write next.

Two continuations can lead to different outcomes:

~~~text
S_commit:
R1(A)  W1(A)  R2(B)  C1  C2

S_abort:
R1(A)  W1(A)  R2(B)  A1  C2
~~~

In a schedule with an abort, when analyzing the final state, only effects from committed transactions are retained. However, when analyzing **recoverability**, you must still examine transactions that read from an aborted transaction and the dependencies created prior to the abort.

This explains why **the same initial read–write sequence is not enough to determine safety** if the commit/rollback tail is unknown.

### Commit order differs from start time

~~~text
R1(A)  R2(B)  W2(B)  C2  W1(A)  C1
~~~

T1 starts before T2, yet T2 commits before T1. An interleaved schedule does not require a transaction with a smaller ID or an earlier start time to commit first. Commit order can differ from start order, even though isolation mechanisms and conflicts may constrain valid outcomes.

## 16. From symbolic schedules to two real SQL sessions

Suppose we use **PostgreSQL** with the table:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(12, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts(id, balance)
VALUES (1, 100.00), (2, 100.00);
~~~

Open two independent connections, called **Session 1** (T1) and **Session 2** (T2). We want to observe a **read skew schedule across two SELECT statements** at READ COMMITTED.

| Order | Session 2: T2 (report) | Session 1: T1 (transfer) |
|---:|---|---|
| 1 | `BEGIN ISOLATION LEVEL READ COMMITTED;` | |
| 2 | `SELECT balance FROM accounts WHERE id = 1;` → 100 | |
| 3 | | `BEGIN;` |
| 4 | | `UPDATE accounts SET balance = balance - 20 WHERE id = 1;` |
| 5 | | `UPDATE accounts SET balance = balance + 20 WHERE id = 2;` |
| 6 | | `COMMIT;` |
| 7 | `SELECT balance FROM accounts WHERE id = 2;` → 120 | |
| 8 | `COMMIT;` | |

If T2 sums the two values it received, the result is 220. This is a consequence of **two SELECT statements having different snapshots** under PostgreSQL READ COMMITTED, even though T2 wrapped both SELECTs inside a single transaction.

Operation diagram:

~~~text
R2(A)=100
R1(A)=100
W1(A:=80)
R1(B)=100
W1(B:=120)
C1
R2(B)=120
C2
~~~

To read a consistent snapshot of both accounts, you can:

- Read both values in **a single SELECT statement** under the consistent snapshot mechanism applied to that statement.
- Use a transaction at **REPEATABLE READ**, which is suitable for multiple SELECTs, with PostgreSQL's specific semantics.
- When business logic requires guaranteeing equivalence to serial execution for complex read/write operations, consider **SERIALIZABLE** with retry handling.

Example of a single SELECT statement:

~~~sql
SELECT SUM(balance) AS total_balance
FROM accounts
WHERE id IN (1, 2);
~~~

In PostgreSQL READ COMMITTED, an ordinary SELECT statement reads data according to a snapshot taken at statement start. It will see a consistent committed state either before or after T1, rather than combining two separate snapshots across two queries. However, to treat the total balance as “always equal to 200,” the business logic must also ensure no other valid deposit/withdrawal transactions alter the sum.

### Rollback scenario across two sessions

If Session 1 executes:

~~~sql
BEGIN;

UPDATE accounts
SET balance = 80.00
WHERE id = 1;

ROLLBACK;
~~~

then a new SELECT statement in Session 2 under PostgreSQL READ COMMITTED will not see T1's uncommitted value of 80. After the rollback, the committed value of account 1 remains 100 in this isolated example.

Do not use a PostgreSQL example to “demonstrate dirty reads” using `SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED`, because PostgreSQL treats that level similarly to READ COMMITTED and does not perform dirty reads.

## 17. Execution schedules and the realities of MVCC, locks, and isolation

The R/W/C/A model helps represent logical ordering, but it is important to understand its hidden assumptions:

| Symbolic model | What may need to be added in a real database |
|---|---|
| `R1(A)` | Which version of A is read? Snapshot at statement start or transaction start? |
| `W1(A)` | Has T1 acquired a row lock, or must it wait for another transaction? |
| `R1(P)` where P is a set of rows matching a predicate | Can the row set suffer phantoms when another transaction INSERTs/DELETEs? |
| `C1` | Does commit succeed, or fail with serialization failure or connection error? |
| `A1` | How does the engine use MVCC/undo/logs to ensure rolled-back effects are never exposed? |
| `W1(A), W2(A)` | Does the database allow both operations in the proposed order, or does it lock/wait/abort one side? |

Several practical points:

**First, a symbolic schedule does not imply physical parallel execution.** Two transactions may interleave on a single CPU or run in parallel across multiple cores. What is analyzed is the **observable order of operations**, not necessarily the number of OS threads.

**Second, MVCC changes how reads work.** A transaction can see an older version of A even though another transaction created a newer version of A, depending on the snapshot; therefore, reads and writes occurring in physical order do not always mean “reading the latest write.”

**Third, isolation levels can block or fail a transaction.** A non-conflict-serializable schedule can serve as a theoretical counterexample; yet when executed under PostgreSQL SERIALIZABLE, the engine can reject a commit and force a retry rather than letting both transactions complete as shown in that schedule.

**Fourth, rollback covers only the transaction scope.** Sending an email, calling a payment API, or writing to an external system is not automatically undone when an SQL transaction aborts. If a model needs to represent a distributed system, it must add operations for each resource and the corresponding coordination rules.

## 18. How to read a schedule when solving exercises

When encountering a sequence such as:

~~~text
S = R1(X) R2(X) W1(X) C1 W2(X) C2
~~~

follow this sequence of steps:

1. **Separate operations by transaction.** T1 consists of `R1(X), W1(X), C1`; T2 consists of `R2(X), W2(X), C2`.
2. **Verify each transaction's internal order.** Check whether the schedule preserves the order required by each program.
3. **Fill in initial values and read/write values.** If T1 and T2 both read initial X and then compute a new value, a lost update may occur. Do not assume `R2(X)` reads uncommitted values without snapshot information.
4. **Mark all commit and abort points.** Only values from committed transactions belong to the confirmed outcome.
5. **Identify conflict pairs.** For the same X, compare R/W operations between T1 and T2 in order and determine dependency directions.
6. **Draw the precedence graph when needed.** Is there a cycle or not? Is the schedule conflict-serializable?
7. **Analyze recoverability.** Did anyone read uncommitted data? Did a dependent transaction commit too early? Is there potential for cascading rollback or dirty write?
8. **State database assumptions.** A schedule may be feasible in theory but blocked, made to wait, or aborted by real locks and isolation.
9. **Check against business invariants.** The database may not automatically verify “total money is always conserved,” “at least one doctor is always on duty,” or “sell at most N tickets.”

The questions “is there a dirty read?”, “is it recoverable?”, “is it serializable?”, and “is it business-correct?” **are not the same question**. A schedule can be recoverable yet not serializable; a serializable schedule can still run a transaction with buggy business logic.

## 19. Practice exercises

### Exercise 1: determine the committed outcome

Given X initially equal to 50:

~~~text
W1(X:=70)  A1  R2(X)  C2
~~~

Assuming T2 reads the committed value after T1 rolls back, determine what `R2(X)` returns. Why is `W1(X:=70)` still written in the schedule even though T1 does not commit?

**Hint:** ROLLBACK does not erase an operation that already occurred from the schedule; it removes the transaction's uncommitted effects from the confirmed state.

### Exercise 2: distinguish dirty read and non-repeatable read

X is initially 10. Compare the two schedules:

~~~text
S1 = W1(X:=20)  R2(X)=20  A1  A2
S2 = R2(X)=10  W1(X:=20)  C1  R2(X)=20  C2
~~~

Questions:

- Which schedule has a **dirty read**?
- Which schedule has a **non-repeatable read**?
- Which schedule reads T1's value before T1 commits?
- Why does the fact that T2 eventually aborts in S1 not erase the fact that T2 read uncommitted data?

### Exercise 3: check conflict-serializability

Given:

~~~text
S = R1(A)  R2(B)  W1(B)  W2(A)  C1  C2
~~~

Determine:

1. Which conflict creates the edge T1 → T2?
2. Which conflict creates the edge T2 → T1?
3. Does the graph have a cycle?
4. What is the conclusion on the conflict-serializability of the schedule?

**Hint:** `R1(A)` precedes `W2(A)`, while `R2(B)` precedes `W1(B)`. Each pair involves the same item and includes a write operation.

### Exercise 4: design a recoverable transfer schedule

T1 transfers 20 from A to B, and T2 reads A and B to report the total. Initially A = B = 100. Construct:

- A valid serial schedule in which T2 reads a total of 200.
- An interleaved schedule under PostgreSQL READ COMMITTED in which T2 can combine two different snapshots and compute 220.
- A schedule where T1 rolls back after writing A, yet T2 never reads T1's uncommitted data.
- A way to adjust T2's transaction to avoid read skew when multiple SELECT statements are needed in PostgreSQL.

**Key takeaway:** When representing an execution schedule, you must clearly record who reads, who writes, which operation comes first, and whether each transaction ends with commit or rollback. Only then can you reason about observed values, recovery after abort, conflicts between transactions, and equivalence to a serial order. You cannot draw complete conclusions solely from SQL order on paper without specifying snapshots, locks, isolation, and the business invariants the system must uphold.
