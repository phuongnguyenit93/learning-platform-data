# The Role of Locks, Data Versioning, and Isolation Levels

When multiple transactions access data concurrently, a database management system (DBMS) must reconcile two potentially conflicting demands: allowing concurrent work to increase throughput while keeping results faithful to business rules. **Locks**, **data versioning (MVCC)**, and **isolation levels** are three closely related components with distinct responsibilities:

- **Locks** coordinate resource access and regulate operations that can conflict.
- **Data versioning** lets a transaction read a consistent data state while other transactions are modifying data.
- **Isolation levels** specify which concurrent outcomes and changes a transaction is permitted to observe; the DBMS uses locks, versioning, conflict detection, or a combination thereof to uphold that guarantee.

You cannot determine whether a workflow is concurrency-safe merely by checking whether a statement uses a lock or whether the database supports MVCC. What must be identified first is **the correctness invariant the business needs to protect**.

## 1. Why Must Concurrent Transactions Be Controlled?

A transaction groups multiple operations into a unit that can `COMMIT` or `ROLLBACK`. Within ACID, the **Isolation** property governs how transactions interact when their execution schedules interleave. For example, two requests buying the last item in stock may both read the same inventory count, even though each transaction looks valid in isolation.

Suppose `inventory(id = 1, quantity = 10)` and two transactions both want to issue one unit:

| Step | Transaction T1 | Transaction T2 |
|---|---|---|
| 1 | Read `quantity = 10` | |
| 2 | | Read `quantity = 10` |
| 3 | Compute and write `quantity = 9` | |
| 4 | | Compute and write `quantity = 9` |
| 5 | `COMMIT` | `COMMIT` |

If both changes are accepted this way, the final value is `9` instead of `8`. This is a **lost update**: one update inadvertently overwrote the effect of another. The DBMS may block or raise errors for certain conflicts depending on engine and isolation level, but applications must never assume every "read, compute, write" pattern is inherently safe.

Common anomalies include:

| Anomaly | Symptom | Potential consequence |
|---|---|---|
| **Dirty read** | T2 reads a value written by T1 before `COMMIT`; afterward T1 `ROLLBACK`s. | T2 makes decisions based on data that was never confirmed. |
| **Non-repeatable read** | T1 reads a row twice; in between, T2 modifies the row and `COMMIT`s, changing the value T1 sees. | The same check within one transaction returns two different results. |
| **Phantom read** | T1 re-runs a predicate query; T2 inserted/deleted matching rows and `COMMIT`ted, changing the result set. | The set of rows satisfying a condition shifts mid-processing. |
| **Lost update** | Two transactions compute new values from the same stale state, and one change overwrites the other. | Wrong quantities, balances, counters, or states. |
| **Write skew** | T1 and T2 both read a condition spanning multiple rows, then update **different rows**, breaking the shared condition. | "At least one person on call", aggregate caps, or multi-row constraints get violated. |

The first three anomalies are traditionally used to introduce SQL standard isolation levels. **Lost update** and **write skew** are especially critical at the business layer; memorizing only the first three is insufficient to evaluate a transactional workflow.

## 2. Locks: Coordinating Access and Resolving Conflicts

Locks help the DBMS manage multiple transactions operating on a resource such as a row, data page, table, index key, or index key range.

### 2.1. Shared Locks and Exclusive Locks

In the traditional read/write locking model, the two basic modes are:

- **Shared lock (S):** protects data being read; multiple transactions can hold S locks concurrently on the same resource.
- **Exclusive lock (X):** protects write operations; an X lock conflicts with both S and X locks held by other transactions on the same resource.

| Held lock | Request S | Request X |
|---|---|---|
| **S** | Compatible | Conflicts, typically waits |
| **X** | Conflicts, typically waits | Conflicts, typically waits |

This is a **conceptual** compatibility matrix for S/X. Real-world DBMSs also have intent locks, update locks, metadata locks, and engine-specific rules. In particular, in MVCC-based DBMSs, a plain `SELECT` can read a committed version **without holding an S lock that blocks writers**. Therefore, you must not infer from the table above that every read blocks every writer.

### 2.2. Lock Scope and Duration

- **Row lock:** coordinates changes on specific rows; suits workloads where transactions modify different rows.
- **Page/table lock:** covers a wider scope, which can increase the number of blocked transactions.
- **Key-range, gap, or predicate protection:** guards query conditions or key ranges against newly inserted matching rows (phantoms). Implementation varies by DBMS and isolation level.
- **Intent lock:** helps the DBMS coordinate locks across multiple granularities, such as row locks inside a table.

The same `WHERE` clause does not guarantee locking only a single row. Access paths, indexes, execution plans, and engine mechanics all influence the actual lock scope.

Under the **two-phase locking (2PL)** family of algorithms, a transaction follows a growing phase of acquiring locks before entering a shrinking phase of releasing them. The **strict 2PL** variant holds write locks until transaction end, preventing other transactions from acting on uncommitted changes. Not all DBMSs or isolation levels are implemented purely via 2PL; MVCC and conflict-detection mechanisms may also participate.

### 2.3. Explicit Locking When Reading Before Updating

Syntax example in PostgreSQL/MySQL:

```sql
BEGIN;

-- Read while locking the product row needed for the decision.
SELECT quantity
FROM inventory
WHERE id = 1
FOR UPDATE;

-- Perform business checks based on the newly read value.
UPDATE inventory
SET quantity = quantity - 1
WHERE id = 1 AND quantity > 0;

COMMIT;
```

`SELECT ... FOR UPDATE` requests a lock on selected rows so another transaction attempting a conflicting update or lock on that row must wait or fail per DBMS policy. Upon `COMMIT` or `ROLLBACK`, the corresponding transaction locks are released. Production code must check the **updated row count**: `0` can mean out-of-stock or product not found.

When you do not need to read first for complex logic, the following atomic operation is usually shorter and clearer:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE id = 1 AND quantity > 0;
-- Succeeds when affected rows = 1.
```

The subtraction and predicate are evaluated inside the DBMS update statement instead of computing from a stale copy in the application. Conflict resolution, lock waits, and retry behavior still depend on the isolation level and DBMS.

### 2.4. Trade-Offs: Waits, Deadlocks, and Lock Duration

Locks prevent many conflicts, but they also force other transactions to wait. For example:

1. T1 locks row A and requests row B.
2. T2 locks row B and requests row A.
3. T1 waits on T2 while T2 waits on T1: **deadlock**.

DBMSs typically detect deadlocks and abort one transaction to break the wait cycle. Applications must handle the error and may retry the **entire transaction** if the operation is safe to repeat. Keeping transactions short, accessing resources in a consistent order, and creating appropriate indexes reduce contention, though they do not eliminate deadlocks completely.

## 3. Data Versioning: Consistent Reads Alongside Concurrent Writes

**Multi-Version Concurrency Control (MVCC)** maintains metadata for multiple logical versions of a row. Instead of forcing every read query to wait on a transaction modifying a row, the DBMS can select the version matching the **snapshot** (point-in-time view of data state) that the transaction is allowed to see.

Suppose row A starts with value `100`:

```text
Time            T1 (read)                        T2 (write)
----------------------------------------------------------------
t0              Start snapshot, sees A = 100
t1                                               UPDATE A = 120
t2                                               COMMIT
t3              Read A per snapshot -> 100
```

The result at `t3` is `100` if T1 uses a **transaction-scoped fixed snapshot**, as in PostgreSQL `REPEATABLE READ`. Conversely, in PostgreSQL `READ COMMITTED`, each normal statement gets a fresh snapshot; the read at `t3` can see `120`. In other words, **MVCC is the version-management mechanism, while the isolation level determines the version-visibility rules**.

A simple way to visualize it:

```text
Row A:
  Version V1: value = 100  (visible to older snapshots)
  Version V2: value = 120  (written by T2 and COMMITted)

T1 with older snapshot -> V1
T3 started after T2 COMMIT -> V2
```

Real DBMSs use metadata such as transaction IDs or commit-sequence information to determine valid versions; they do not necessarily store full copies exactly in the structure sketched above. Old versions are cleaned up by dedicated mechanisms such as `VACUUM` in PostgreSQL or undo/purge in InnoDB.

**Key benefit:** in many cases, readers do not block writers and writers do not block plain read queries. However:

- **Two writes to the same row can still conflict**, forcing waits or aborting one transaction.
- `SELECT ... FOR UPDATE` still requests a lock, even in an MVCC DBMS.
- **A consistent snapshot does not automatically guarantee serializability**: two transactions modifying different rows can still violate a shared constraint (write skew).
- Transactions holding snapshots open too long can force the DBMS to retain many old versions, impacting storage, cleanup, and performance.

Distinguish internal DBMS MVCC from **application-level optimistic locking via a `version` column**: both mention "versions," yet one governs data visibility while the other detects edits built on stale values.

## 4. Isolation Levels: Defining What a Transaction May Observe

SQL defines four common isolation levels. The table below describes **anomalies allowed under the SQL standard's introductory framework**, not a guarantee that every DBMS exhibits all of them:

| Isolation level | Dirty read | Non-repeatable read | Phantom read | Basic meaning |
|---|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible | Weakest guarantee level in this group. |
| `READ COMMITTED` | Prevented | Possible | Possible | Reads only committed data; two reads may still differ. |
| `REPEATABLE READ` | Prevented | Prevented | Possible per standard | Preserves values of already-read rows within the same transaction. |
| `SERIALIZABLE` | Prevented | Prevented | Prevented | Result must be equivalent to a valid serial execution order of transactions. |

**Notes when applying:**

1. The table focuses only on the three classic anomalies named in SQL; it **does not fully describe lost updates, write skew, or all serialization anomalies**.
2. A DBMS can provide **stronger** guarantees than the minimum required by an isolation level. For example, PostgreSQL treats `READ UNCOMMITTED` identically to `READ COMMITTED`, and snapshot-based `REPEATABLE READ` also prevents observable phantoms in ordinary queries.
3. Even under the same `REPEATABLE READ` name, handling differs across PostgreSQL, MySQL InnoDB, and other DBMSs. `SNAPSHOT` is also a distinct isolation mode in some engines, not a universal fifth standard level across all DBMSs.
4. `SERIALIZABLE` guarantees equivalence to a serial schedule; this **does not require the DBMS to execute transactions strictly one after another from start to finish**. Engines may use range locks, dependency tracking, or transaction aborts when dangerous conflicts are detected.

### 4.1. READ COMMITTED: Committed Data, Yet Two Reads Can Differ

Suppose `inventory(id=1, quantity=10)` initially. Illustrated in PostgreSQL across two sessions:

**Session A, step 1:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT quantity FROM inventory WHERE id = 1;
-- 10
```

**Session B, executed after A's first read:**

```sql
BEGIN;
UPDATE inventory SET quantity = 8 WHERE id = 1;
COMMIT;
```

**Session A, step 2:**

```sql
SELECT quantity FROM inventory WHERE id = 1;
-- 8

COMMIT;
```

Session A never reads uncommitted data, yet it observes a change committed between two statements. This is a **non-repeatable read**, completely valid under `READ COMMITTED`. Under PostgreSQL `REPEATABLE READ`, A's two plain `SELECT` statements use the same snapshot and continue seeing `10`, assuming the snapshot was established on the first read.

### 4.2. REPEATABLE READ / Snapshot: Consistent Reads Do Not Imply All Rules Hold

Consider table `doctor(id, on_call)` with two doctors A and B both on call. Business rules require **at least one doctor on call at all times**. Two transactions run concurrently:

| T1 | T2 |
|---|---|
| Reads: 2 doctors on call. | |
| | Reads: 2 doctors on call. |
| Takes doctor A off call (`on_call = false`). | |
| | Takes doctor B off call (`on_call = false`). |
| `COMMIT` | `COMMIT` |

In a snapshot isolation model allowing this schedule, T1 and T2 modify **two different rows**, so there is no same-row write conflict. Both can `COMMIT`, leaving **zero doctors on call**. This is **write skew**.

A snapshot gives each transaction a consistent view, yet does not automatically synchronize decisions built on **multi-row aggregate conditions**. Protecting this rule can require `SERIALIZABLE` with retry handling on aborts, or designing an appropriate coordination row/shared lock for the decision, alongside database constraints where expressible.

### 4.3. SERIALIZABLE: Stronger Guarantees, Requires Conflict Error Handling

At `SERIALIZABLE`, the outcome of committed transactions must match some valid serial ordering. In the on-call doctor example, two transactions both deciding to go off call based on "two people remaining" cannot both succeed under a rule-violating schedule if data is properly accessed and checked within serializable transactions.

Depending on the DBMS, a transaction may **wait on locks** or receive a serialization error and be aborted to prevent an invalid schedule. PostgreSQL detects dependency patterns like write skew via Serializable Snapshot Isolation (SSI). The application must be able to re-run the entire transaction logic against fresh data; re-executing only `COMMIT` or a single `UPDATE` statement is usually insufficient.

Higher isolation does not replace defining business invariants: if the application **never checks** "someone must remain on call" inside the same transaction as the update, the DBMS cannot infer that rule on its own.

## 5. How Do Locks, MVCC, and Isolation Levels Work Together?

These three concepts answer three distinct questions:

| Question | Primary mechanism | Example |
|---|---|---|
| Who is allowed to update this row right now? | **Locks / write-conflict detection** | Two transactions updating the same row simultaneously may wait or one may fail. |
| When another transaction just modified data, which value does a reader see? | **Data versioning + snapshot rules** | A `READ COMMITTED` query can see newly committed rows on the next statement; a snapshot transaction keeps seeing the older version. |
| Which concurrent schedules are permitted across entire transactions? | **Isolation level** | `SERIALIZABLE` disallows schedules whose outcome cannot be explained by a valid serial order. |

For instance, in an MVCC-enabled DBMS, `SELECT` can typically read an older version without waiting on another transaction's `UPDATE`, while **two `UPDATE`s on the same row still must be coordinated**. If a query needs to decide "only I may process this order," the application may need `FOR UPDATE` or a conditional update. If the decision spans a **set of rows**, locking just one arbitrary row may be insufficient.

You can picture the execution flow:

```text
Application starts transaction
            |
            v
Select isolation level and execute SQL
            |
            +--> Read queries: DBMS picks valid version/snapshot
            |
            +--> Write queries: DBMS coordinates locks & conflict checks
            |
            +--> Multi-row rules: require suitable isolation / locks
            |                     and business constraints
            v
     COMMIT or ROLLBACK
            |
            +--> On deadlock / serialization failure:
                 handle error, optionally retry entire transaction
```

Avoid thinking **"MVCC = no locks"** or **"adding `FOR UPDATE` = all business rules safe."** Mechanisms for reading, writing, and protecting search predicates can differ even within the same transaction.

## 6. Optimistic Locking: Using a Version Column to Detect Stale Edits

When multiple users edit the same record, applications often use **optimistic concurrency control** with a `version` column:

```sql
-- Suppose table inventory(id, quantity, version)
-- Application previously read: id = 1, quantity = 10, version = 7.

UPDATE inventory
SET quantity = 9,
    version = version + 1
WHERE id = 1 AND version = 7;
```

If another transaction already updated and bumped `version` from `7` to `8`, the statement above affects `0` rows; the application detects that its read data was stale. It must then decide whether to notify the user of a conflict, re-read and retry, or take another business-appropriate action.

Distinctions to keep clear:

- **Internal MVCC:** the DBMS manages multiple row versions and decides which version a snapshot sees.
- **Application `version` column:** checked via `WHERE version = ...` to reject writes built on stale state.
- **Pessimistic lock (`FOR UPDATE`):** reserves exclusive access before completing read–modify logic.
- **Conditional atomic update:** lets the DBMS check and update in a single SQL statement, such as `SET quantity = quantity - 1 WHERE quantity > 0`.

Incrementing `version` on **a single row** does not inherently prevent write skew across **multiple rows**. The solution must match the scope of the constraint being protected.

## 7. Choosing Mechanisms for Real-World Scenarios

| Need | Commonly suitable approach | What to verify |
|---|---|---|
| List/view queries allowed to see fresh data per statement | `READ COMMITTED`, paired with MVCC if supported | Two reads in the same transaction may differ. |
| Reading multiple tables for a report consistent at one snapshot | Snapshot transaction / DBMS-appropriate `REPEATABLE READ` | May retain old versions long; data may not be latest at finish. |
| Decrementing stock of one product | `UPDATE ... SET quantity = quantity - 1 WHERE quantity > 0` | Check affected rows and handle out-of-stock case. |
| Reading state then updating one row via business logic | `SELECT ... FOR UPDATE` or `version` check | Lock scope, failure handling, and transaction hold duration. |
| Protecting multi-row aggregate rules like minimum on-call staff | `SERIALIZABLE` with retries or well-defined shared locking | Condition check and update must occur in the **same** transaction. |
| Blocking duplicate data or invalid relationships | `UNIQUE`, `CHECK`, `FOREIGN KEY` where expressible | Pre-checking with `SELECT` before `INSERT` does not replace constraints. |

These choices are reasoning guidelines, not universal defaults across every DBMS. For example:

- **PostgreSQL:** `READ COMMITTED` uses per-statement snapshots; `REPEATABLE READ` uses a transaction-wide snapshot; `SERIALIZABLE` adds conflict detection that can raise serialization failures.
- **MySQL InnoDB:** supports MVCC for consistent reads and row/next-key/gap locks depending on SQL type, indexes, and isolation level. Plain `SELECT` and locking reads (`FOR UPDATE`) behave differently.
- **SQL Server:** `READ COMMITTED` can use traditional read locks or row versioning when `READ_COMMITTED_SNAPSHOT` is enabled; `SNAPSHOT` mode is a separate option.
- **Oracle Database:** uses version-based read consistency; supported isolation levels and exact handling differ from PostgreSQL and InnoDB.

Therefore, in real deployments, check the **DBMS, version, storage engine, default isolation settings, SQL statement types, and indexes** rather than relying solely on isolation level names.

## 8. Principles for Safe Implementation

1. **Define business invariants first.** "Non-negative quantity," "no overselling," and "always one doctor on call" demand different protections.
2. **Place related operations in the same transaction.** Checking a condition in one transaction and updating in another leaves a gap where data can change.
3. **Prefer atomic SQL and constraints when expressible.** They shrink the window between read and write; constraints also guard against other write paths.
4. **Lock only what is needed, for the shortest reasonable duration.** Avoid HTTP calls, waiting on user input, or slow tasks while holding transaction locks.
5. **Design concurrency error-handling paths.** Deadlocks, timeouts, optimistic lock conflicts, and serialization failures are normal outcomes under contention. Bounded retries must re-run the **entire transaction**, re-read data, and avoid repeating external side effects (emails, external charges) without idempotency.
6. **Verify behavior with two-session tests.** Run actual SQL at the real isolation level and inspect outcomes after `COMMIT`/`ROLLBACK`; do not rely solely on single-threaded reasoning.
7. **Monitor lock waits, deadlocks, and long transactions.** Latency spikes often stem from lock scope, access ordering, missing indexes, or long-lived snapshots rather than slow query computation.

## 9. Summary

**Locks** protect resources against conflicting operations; **MVCC** provides consistent data views so concurrent reads and writes can proceed smoothly; **isolation levels** specify the guarantees an entire transaction must uphold. These three mechanisms complement one another, and the chosen isolation level must stem from **business rules** combined with exact DBMS behavior.

A transaction with "consistent reads" can still make invalid decisions when multiple transactions modify different rows. Conversely, a single conditional atomic `UPDATE` is sometimes sufficient to protect a row without the highest isolation level. When designing concurrency control, ask: **are we protecting a single row's value, a condition spanning multiple rows, or serial equivalence across the entire transaction?** The answer determines when to use locks, versioning, constraints, and `SERIALIZABLE`.
