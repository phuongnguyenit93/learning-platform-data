# Minimal Schedules to Distinguish Easily Confused Anomalies

In a database with multiple concurrent transactions, a bug rarely appears because a single SQL statement has bad syntax. It appears because **the interleaved order of read, write, commit, and rollback operations** creates a state the business logic does not want. To analyze accurately, you need to represent a transaction schedule concisely enough to clearly see the bug-inducing relationship, while retaining enough information to distinguish anomalies with similar-sounding names.

This lesson uses minimal schedules as an analytical tool: start from an initial state, list the essential operations of each transaction, mark commit/abort points, and derive the conditions causing the anomaly to appear. The focus is distinguishing **dirty read, dirty write, lost update, non-repeatable read, phantom read, read skew, and write skew**. Examples use conceptual operation notation; they do not imply every DBMS permits executing that schedule.

## 1. What Does a Transaction Schedule Represent?

A **transaction schedule** (*schedule/history*) is the execution order of operations across a group of transactions. A schedule may interleave operations from multiple transactions, provided the internal order within each individual transaction is preserved.

Notation used in this article:

| Notation | Meaning |
| --- | --- |
| `R1(X)` | Transaction T1 reads data item X. |
| `W1(X)` | Transaction T1 writes data item X. |
| `C1` | Transaction T1 commits. |
| `A1` | Transaction T1 aborts/rolls back. |
| `R2(X)` / `W2(X)` | T2 reads/writes X. |
| `R1(X=10)` | T1 reads and receives value 10 for X. |
| `W1(X=20)` | T1 writes value 20 into X. |

Example:

~~~text
T1: R1(X), W1(X), C1
T2: R2(X), W2(X), C2

An interleaved schedule:
R1(X), R2(X), W1(X), C1, W2(X), C2
~~~

For a schedule to be sufficiently clear, distinguish:

- **Operation order:** which transaction reads/writes first.
- **Completion timing:** whether a transaction has already committed or is still open when another transaction acts.
- **Values read:** which version was read, old or new value.
- **Object scope:** a single row, a key, a predicate-matching row set, or multiple related objects.
- **Business condition:** which state must always hold, or which result must be equivalent to a serial execution order.

Simply writing `R1(X), W2(X)` without commit/abort information may not be enough to identify a dirty read or dirty write. The commit point of the involved transaction usually determines the classification.

## 2. Why Find a Minimal Schedule?

A minimal schedule is a schedule retaining **the fewest operations while still fully demonstrating the conditions causing the anomaly under analysis**. It helps isolate the root cause from unrelated details like multiple tables, multiple statements, or application processing.

For instance, to demonstrate a dirty read, you only need T1 writing X without committing, T2 reading X, and then T1 rolling back:

~~~text
W1(X), R2(X), A1
~~~

No extra tables, multiple rows, or other queries are needed to identify it. Conversely, to prove a lost update, you need to show two transactions reading the same old value, both producing updates, and one write erasing the other's result.

An overly trimmed schedule loses classification evidence. For instance, `W1(X), W2(X)` only shows two writes; missing T1's commit status makes it impossible to tell accurately whether the second write happened over an unconfirmed change.

## 3. Dirty Read — Reading an Uncommitted Value

A dirty read occurs when one transaction reads a value written by another transaction before that writing transaction commits. If the writing transaction later rolls back, the value used by the reading transaction never became confirmed data.

**Minimal schedule:**

~~~text
Initially: X = 10
W1(X = 20), R2(X = 20), A1
~~~

Interpretation:

1. T1 writes X as 20 without committing yet.
2. T2 reads X and receives 20.
3. T1 rolls back, and X returns to 10.
4. The result T2 observed was a discarded change.

The identifying condition is **reading before the writer's commit**, followed by the writer aborting or rolling back. If T1 commits before T2 reads, T2 reads a confirmed value and that schedule is not a dirty read.

~~~mermaid
sequenceDiagram
    participant T1
    participant DB as Database
    participant T2
    T1->>DB: W1(X = 20)
    Note over DB: T1 has not committed
    T2->>DB: R2(X) -> 20
    T1->>DB: A1 / ROLLBACK
    Note over DB: X returns to 10; T2 read a discarded value
~~~

Dirty reads can trigger cascading decisions. T2 may compute totals, check conditions, or write other data based on the value 20. Even though X rolls back to 10, T2's subsequent actions are not automatically reversed.

## 4. Dirty Write — Writing Over an Uncommitted Change

A dirty write occurs when T2 writes to X while T1's prior change on X has still neither committed nor rolled back.

**Minimal schedule:**

~~~text
Initially: X = 10
W1(X = 20), W2(X = 30), A1
~~~

Here T2 writes 30 to an item that T1 just wrote 20 to without finishing its transaction. When T1 rolls back, the database must ensure undoing T1 does not accidentally destroy an independent change by T2.

The identifying condition is **writing after an unconfirmed write on the same item**. Dirty write differs from dirty read in T2's operation: dirty read uses `R`, while dirty write uses `W`.

Mainstream relational DBMSs prevent dirty writes using write locks or equivalent coordination mechanisms. Therefore, when running this example on PostgreSQL or InnoDB, T2's write operation will typically wait for T1 to finish or receive an error depending on the situation; the dirty write schedule serves to illustrate the theoretical anomaly.

## 5. Lost Update — An Update Gets Overwritten

A lost update occurs when two transactions both rely on a read value, and then one transaction's update result is overwritten by the other's write. Unlike a dirty write, the later write can take place **after the earlier transaction has already committed**.

Suppose X is initially 10. T1 adds 1; T2 adds 2. Both read the value 10 and compute absolute results.

**Minimal schedule:**

~~~text
Initially: X = 10
R1(X = 10), R2(X = 10),
W1(X = 11), C1,
W2(X = 12), C2
~~~

The final state is 12. Yet if both increments were applied sequentially, the result should be 13. T2 wrote the value 12 computed from the stale read, thereby losing T1's increment.

Identifying conditions:

1. Two transactions read the same value/version before updating.
2. Each transaction computes a write value based on that read.
3. The later write overwrites the earlier write's result.
4. The earlier transaction already committed before the later write completed in the illustrative schedule above.

Lost updates frequently happen when an application follows the pattern of `SELECT`, computing in memory, and then `UPDATE` writing an absolute value without checking a version.

### Relative Updates Can Change the Outcome

If instead of writing `X = 12`, T2 executes the atomic statement `UPDATE counters SET value = value + 2`, the database can apply the increment on top of the current value after writer coordination. The outcome can then be 13. Therefore, distinguish **writing an absolute value computed from a stale snapshot** from **a relative update executed inside the database**.

~~~sql
-- Pattern prone to lost update if :new_value is computed from a stale read:
UPDATE counters SET value = :new_value WHERE id = 1;

-- In-database relative increment pattern:
UPDATE counters SET value = value + 2 WHERE id = 1;

-- Optimistic locking pattern:
UPDATE counters
SET value = :new_value, version = version + 1
WHERE id = 1 AND version = :version_read;
~~~

In the optimistic locking pattern, if the statement updates 0 rows, the application knows the data changed or the expected version no longer matches and must handle the conflict.

## 6. Non-Repeatable Read — Re-Reading the Same Row and Seeing a Different Value

A non-repeatable read occurs when T1 reads the same row twice, but between the two reads, T2 updates that row and commits. The same row-identifying condition returns different values within the same transaction T1.

**Minimal schedule:**

~~~text
Initially: X = 10
R1(X = 10), W2(X = 20), C2, R1(X = 20), C1
~~~

T1 reads X as 10. T2 updates X to 20 and commits. When T1 reads the same row again, T1 sees 20. This is not a dirty read because T2 committed before the second read.

Identifying condition: **same transaction, same row/item, two reads, different values due to another transaction committing in between**.

~~~mermaid
sequenceDiagram
    participant T1
    participant DB as Database
    participant T2
    T1->>DB: R1(X) -> 10
    T2->>DB: W2(X = 20)
    T2->>DB: C2
    T1->>DB: R1(X) -> 20
~~~

In many DBMSs, `READ COMMITTED` permits non-repeatable reads because each statement can acquire a fresh snapshot. `REPEATABLE READ` or an appropriate snapshot transaction can prevent the same transaction from seeing two different versions of that row; exact behavior depends on the engine.

## 7. Phantom Read — The Set of Qualifying Rows Changes

A phantom read concerns **the result set** of a conditional query, rather than just the values of an already-known row.

Suppose T1 queries orders with status `OPEN`. Meanwhile, T2 inserts a new order matching the condition and commits.

**Minimal schedule:**

~~~text
T1: R1(P) -> {order 1, order 2}
T2: W2(order 3 with status = OPEN), C2
T1: R1(P) -> {order 1, order 2, order 3}
~~~

`P` represents the predicate `status = 'OPEN'`. T1 re-runs the same query and receives a new row. The new row is a "phantom" because it was absent from the first result set yet appeared in the subsequent one.

The identifying condition is **re-executing the same predicate query and seeing the qualifying row set change because another transaction committed**. An existing row does not have to be edited; a newly inserted row or an existing row updated to begin matching the predicate can also alter the result set.

### Distinguishing Non-Repeatable Read and Phantom

| Criterion | Non-Repeatable Read | Phantom Read |
| --- | --- | --- |
| Observed target | A previously read row | Set of rows matching a predicate |
| Re-read | Same row has different values | Predicate query has different count/members |
| Example | Order 1 changes status from OPEN to PAID | A new order with status OPEN appears |
| Minimal expression | `R1(X=10), W2(X=20), C2, R1(X=20)` | `R1(P={a,b}), I2(c matches P), C2, R1(P={a,b,c})` |

The boundary is not absolute across all literature: a row updated to enter/leave a predicate set can be described both as a value change and as a set-membership change. When classifying, clearly state the unit of observation the problem emphasizes.

## 8. Read Skew — Reading Related Data at Two Different Points in Time

Read skew (also called inconsistent analysis in some contexts) occurs when T1 reads interrelated items at different times, thereby combining values belonging to two different committed states.

For example, two accounts A and B have a total balance of 200. T2 transfers 30 from A to B, so the total must always be 200. T1 reads A before T2 commits and reads B after T2 commits.

**Minimal schedule:**

~~~text
Initially: A = 100, B = 100
R1(A = 100),
W2(A = 70), W2(B = 130), C2,
R1(B = 130), C1
~~~

T1 computes a sum of 230, even though both before and after the transfer transaction the committed sum was 200. T1 did not read uncommitted values: the read of B occurred after `C2`. The issue is that the two reads of the same report did not share a single snapshot.

Read skew is usually prevented with an appropriate transaction snapshot, such as PostgreSQL `REPEATABLE READ` for multiple read queries in the same transaction. Isolation selection must rely on DBMS semantics; a `READ ONLY` transaction under `READ COMMITTED` can still suffer from read skew because each statement gets a fresh snapshot.

## 9. Write Skew — Transactions Write Different Rows Yet Break a Shared Invariant

Write skew is a subtler anomaly than lost update. Two transactions read the same rule-satisfying state, and then each updates **a different row**. There is no overwrite on the same row, yet the combined result violates an aggregate invariant.

Suppose each on-call shift needs at least one doctor. Initially A and B are both on call. Each doctor may only go off call if someone else remains on call.

**Minimal schedule:**

~~~text
Initially: A.on_call = true, B.on_call = true

T1: R1(A = true, B = true)
T2: R2(A = true, B = true)
T1: W1(A = false)
T2: W2(B = false)
C1, C2

Result: A = false, B = false
~~~

T1 updates row A; T2 updates row B. Because each transaction writes a different row, same-row write conflict control may fail to detect it. However, both relied on the condition "someone else remains on call" from the initial snapshot. After both commit, no doctor remains on call.

Identifying conditions:

1. Two transactions read a common dataset or the same aggregate invariant.
2. Each transaction decides its update based on that state.
3. They write different objects, so there is not necessarily a lost update on the same row.
4. The combined outcome violates a rule spanning multiple rows.

In PostgreSQL, `REPEATABLE READ` relies on snapshot isolation and can still allow write skew. `SERIALIZABLE` can detect dependency cycles and abort one transaction; the application must retry the entire transaction upon encountering a serialization failure. Another option is locking a shared representative row that every write path must obey.

## 10. Dirty Read/Write and "Re-Read" Anomalies Side by Side

The table below helps classify quickly based on the minimal operation causing the issue.

| Anomaly | Signature Operation | Key Timing Condition |
| --- | --- | --- |
| Dirty read | `R2(X)` | T2 reads after `W1(X)` but before `C1`; T1 later aborts/rolls back. |
| Dirty write | `W2(X)` | T2 writes after `W1(X)` but before T1 finishes. |
| Lost update | `R1(X)`, `R2(X)`, two writes | Two transactions rely on stale reads; later write erases earlier update. |
| Non-repeatable read | `R1(X) ... R1(X)` | T2 commits change to same row between T1's two reads. |
| Phantom read | `R1(P) ... R1(P)` | T2 commits changes altering the set of rows matching predicate P. |
| Read skew | Reading multiple related items | Reads belong to different snapshots and combine into an inconsistent state. |
| Write skew | Two transactions read shared condition then write different rows | Both commit yet outcome violates an aggregate invariant. |

Do not rely solely on the anomaly name. Determine **what T2 does with data T1 wrote, when commits occur, whether queries read one row or a set of rows, and whether transactions write the same or different objects**.

## 11. A Set of Minimal Schedules for Review

The following schedules are intentionally condensed. Each schedule keeps only the operations necessary to recognize an anomaly.

### A. Dirty Read

~~~text
W1(X = 1), R2(X = 1), A1
~~~

T2 reads a value written by T1 before commit; T1 rolls back.

### B. Dirty Write

~~~text
W1(X = 1), W2(X = 2), A1
~~~

T2 writes the same X before T1 finishes.

### C. Lost Update

~~~text
R1(X = 0), R2(X = 0),
W1(X = 1), C1,
W2(X = 2), C2
~~~

T2 writes a value computed from a stale read, losing T1's update.

### D. Non-Repeatable Read

~~~text
R1(X = 0), W2(X = 1), C2, R1(X = 1), C1
~~~

T1 reads the same row twice and receives two values.

### E. Phantom Read

~~~text
R1(P = {a}), I2(b matches P), C2, R1(P = {a,b}), C1
~~~

T2 inserts row b satisfying predicate P; T1's re-query sees a larger result set.

### F. Read Skew

~~~text
R1(A = 100), W2(A = 70), W2(B = 130), C2, R1(B = 130), C1
~~~

T1 combines old A with new B while the invariant requires A+B to equal 200.

### G. Write Skew

~~~text
R1(A = on, B = on), R2(A = on, B = on),
W1(A = off), W2(B = off), C1, C2
~~~

T1 and T2 write different rows, yet together they break the invariant that at least one doctor remains on call.

## 12. Which Schedules Are Allowed Under Which Isolation?

Isolation levels describe which kinds of concurrent interactions are observable and how closely schedule results must match equivalence. However, an isolation level name is not a uniform algorithm across all DBMSs.

| Isolation Level per SQL Model | Dirty Read | Non-Repeatable Read | Phantom | Notes |
| --- | --- | --- | --- | --- |
| `READ UNCOMMITTED` | Possible | Possible | Possible | Engine may enforce stronger than minimum; dirty writes are still typically prevented. |
| `READ COMMITTED` | No | Possible | Possible | Snapshots are normally determined per statement in PostgreSQL. |
| `REPEATABLE READ` | No | No by traditional definition | Depends on implementation/definition and engine | PostgreSQL uses snapshot isolation; write skew can still appear. |
| `SERIALIZABLE` | No | No | No per serializability goal | System may abort transactions to preserve serializability; retries needed. |

Dirty writes are generally unacceptable in mainstream relational DBMSs, even when configured at low read levels. A traditional isolation table may not list dirty writes as an allowed/disallowed phenomenon because preventing them is a foundational writer-coordination requirement of the engine.

PostgreSQL accepts `READ UNCOMMITTED` syntax but behaves as `READ COMMITTED`. Under PostgreSQL `REPEATABLE READ`, stable snapshots prevent non-repeatable reads and phantoms under typical observation, yet write skew can still occur; `SERIALIZABLE` adds checks to protect serial equivalence.

## 13. How to Analyze a New Schedule

When encountering a transaction schedule in exercises or production traces, follow these steps.

**Step 1 — Identify items and scope.** Are X and Y the same row? Is P a predicate querying across an entire dataset? Does the invariant span multiple rows?

**Step 2 — Rewrite by transaction.** Separate operations of T1, T2, ... while preserving the internal order within each transaction.

**Step 3 — Mark commit/abort points.** Do not classify dirty read/write when lacking information on whether the preceding transaction finished or not.

**Step 4 — Track values and versions.** Note which value and version each transaction reads; whether later writes rely on current values or stale reads.

**Step 5 — Look for repeated reads or writes.** Same row changing value suggests non-repeatable read; same predicate changing result set suggests phantom; reading multiple objects across snapshots suggests read skew.

**Step 6 — Check combined invariants.** If two transactions write different rows under the same business condition, consider write skew.

**Step 7 — Cross-check DBMS execution capability.** A theoretical illustrative schedule may be blocked or aborted by an engine. Distinguish "the schedule demonstrates the anomaly" from "the DBMS in use permits this schedule."

~~~mermaid
flowchart TD
    A[Read operation schedule] --> B{Does T2 read or write uncommitted T1 data?}
    B -- Read --> C[Dirty read]
    B -- Write --> D[Dirty write]
    B -- Neither --> E{Is the same row read again?}
    E -- Yes, value changed --> F[Non-repeatable read]
    E -- No --> G{Did predicate row set change?}
    G -- Yes --> H[Phantom read]
    G -- No --> I{Do two reads mix snapshots?}
    I -- Yes --> J[Read skew]
    I -- No --> K{Two txns read shared rule then write different rows?}
    K -- Yes --> L[Write skew]
    K -- No --> M{Later write uses stale read and overwrites update?}
    M -- Yes --> N[Lost update]
    M -- No --> O[Check other schedules and invariants]
~~~

The flowchart is an orientation tool. A complex schedule can contain **more than one anomaly**, so identify each operation relationship rather than forcing every schedule into a single label.

## 14. How to Prevent Common Anomalies

| Anomaly | Common Mitigations | Notes |
| --- | --- | --- |
| Dirty read | Read committed versions; suitable isolation | Mainstream relational DBMSs prevent dirty reads at `READ COMMITTED` and above. |
| Dirty write | Write locks / writer coordination | Prevent writers from overwriting another writer's uncommitted changes. |
| Lost update | Conditional updates, optimistic versions, row locks, suitable strong isolation | Check update results; retry or report conflict. |
| Non-repeatable read | Transaction snapshot or suitable isolation | Verify engine semantics. |
| Phantom read | Predicate/range locking or suitable serializable/snapshot semantics | Must protect the result set, not just already-read rows. |
| Read skew | Shared snapshot for related reads | `READ ONLY` alone is insufficient if each statement gets a fresh snapshot. |
| Write skew | Serializable or shared representative lock; suitable data model/constraints | Locks must be obeyed by every write path. |

No single isolation level is optimal for every business case. Stronger isolation can increase waits, contention, or serialization failures. Identify which invariants must hold, then select the exact protection mechanism.

## 15. Common Misconceptions

- **"Two transactions writing the same row is a dirty write."** It is only a dirty write when the later write occurs before the earlier writing transaction finishes. Sequential writes after commit are not dirty writes.
- **"T1 rolls back after T2 reads, so that is a dirty write."** If T2 read, that is a dirty read. Dirty writes require T2 writing over uncommitted data.
- **"Lost update is a dirty write."** Lost updates can occur after the first write has committed; T2 overwrites based on a stale read.
- **"Non-repeatable read and phantom read are the same."** One focuses on a single row's values; the other focuses on membership of the set of rows matching a predicate.
- **"Read skew is a dirty read."** Read skew can read solely committed versions that come from different snapshots.
- **"Write skew is a lost update."** Two write skew transactions can update two different rows, with neither write overwriting the other's row.
- **"REPEATABLE READ always prevents write skew."** Incorrect for PostgreSQL's snapshot isolation. Understand engine semantics or use `SERIALIZABLE` / an appropriate shared lock.
- **"A theoretical schedule diagram proves a DBMS will execute that schedule."** An actual DBMS may block statements, detect conflicts, or abort transactions.

## 16. Practice Scenarios

### Scenario A — Account Balance

Initially `balance = 500`. T1 reads 500. T2 adds 100 and commits. T1 writes 450 based on the 500 figure and commits. Identify the anomaly.

This is a **lost update** if T1's business logic was subtracting 50: T1 should have produced 550 after T2 added 100, yet writing 450 from the stale read lost T2's update. It is not a dirty write because T2 committed before T1's write.

### Scenario B — Order Changes Status

T1 reads order as `PENDING`. T2 changes it to `PAID` and commits. T1 reads the same order again and sees `PAID`.

This is a **non-repeatable read**: the same row was read twice inside one transaction, and its value changed because another transaction committed.

### Scenario C — Balance Report

T1 reads account A. T2 transfers money between A and B and commits. T1 reads account B and the sum of both balances no longer equals the initial total.

This is **read skew** if T1's two reads belonged to two different snapshots. A consistent snapshot is needed for the report.

### Scenario D — On-Call Shift Scheduling

T1 reads that both A and B are on call. T2 reads the same state. T1 takes A off call; T2 takes B off call. Both transactions commit.

This is **write skew** if the invariant requires at least one person on call. Both transactions wrote different rows yet broke the same aggregate condition.

### Scenario E — Two People Booking the Same Seat

T1 marks a seat as held without committing yet. T2 tries to write that seat's status for another customer.

A dirty write would occur if T2 actually overwrote T1's uncommitted change. Mainstream DBMSs coordinate competing writes; if T2 merely read T1's uncommitted state, that would instead be a dirty read.

## 17. Conclusion

Minimal schedules are a way to distill an anomaly down to the operations that actually determine the outcome. To distinguish accurately, focus on **the item being read/written, operation order, commit/abort timing, observed snapshot, and business invariants**.

Dirty read is reading uncommitted data; dirty write is writing over uncommitted changes; lost update is losing an update based on a stale read; non-repeatable read is the same row changing value on re-read; phantom is the predicate-matching row set changing; read skew is combining data from different snapshots; write skew is transactions writing different rows yet breaking a shared invariant.

A schedule can illustrate an anomaly even if an actual DBMS would block or abort it. Sound analysis therefore always has two parts: **determining what the schedule exhibits** and **determining which DBMS mechanism prevents or permits that schedule**.
