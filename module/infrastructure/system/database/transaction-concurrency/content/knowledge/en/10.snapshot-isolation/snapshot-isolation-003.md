# Anomalies Prevented and Scenarios Requiring Verification

**Snapshot Isolation** (SI) is an MVCC-based concurrency control approach. Each transaction reads data from a consistent snapshot of the database at a specific point in time. Versions committed by other transactions after that point generally do not appear in subsequent snapshot reads of the current transaction. A transaction still sees changes created by itself.

Snapshot Isolation prevents many common read anomalies, such as dirty reads, non-repeatable reads, and phantom reads as normally understood for snapshot reads. Reads are also free from skew across rows because each row is read from the same snapshot. Many SI implementations also detect write conflicts on the same row and abort one transaction to prevent lost updates.

However, **Snapshot Isolation is not synonymous with Serializable**. Two transactions can read the same snapshot and then write to different rows. If each transaction bases its write decision on the data it read, both may commit and break a business rule. This classic anomaly is called *write skew*.

Therefore, when using SI, you must understand two things clearly: the anomalies that snapshots prevent and the business invariants that still require locks, data constraints, or Serializable isolation to protect.

## 1. How Does Snapshot Isolation Work?

MVCC stores multiple versions of a row. Instead of forcing every reading transaction to wait for writing transactions to finish, the system can let the transaction read the version matching its snapshot.

In the common SI model:

1. When a transaction starts or performs its first snapshot read (depending on the DBMS), the system establishes the transaction's snapshot.
2. The transaction reads versions that were committed and visible at that snapshot.
3. The transaction sees valid changes created by itself after starting.
4. On write, the transaction creates a new version. Other transactions do not automatically see this uncommitted version.
5. On commit, the system checks for write conflicts. In an SI model with the *first-committer-wins* rule, if a concurrent transaction has already committed a change to the same object the current transaction wants to write, one transaction must be rejected or aborted.

For example, `T1` and `T2` both start when `balance = 1000`:

```text
Snapshot start time:
    T1 reads version V1: balance = 1000
    T2 reads version V1: balance = 1000

T1 writes version V2: balance = 900
T2 still reads V1 from its snapshot

T1 COMMIT
T2 wants to COMMIT a change on the same row
    -> SI system detects write conflict
    -> T2 may have to ABORT
```

Exact snapshot creation timing, conflict detection methods, and returned error types depend on the DBMS. The key rule of the model is that reads use a consistent snapshot, while write conflicts must be checked on update or commit.

## 2. Read Anomalies Prevented

### Dirty Read

A dirty read occurs when a transaction reads an uncommitted change created by another transaction. If the modifying transaction rolls back, the reading transaction has used a value that never became committed data.

Example:

```text
T1: UPDATE accounts SET balance = 900 WHERE id = 10
T1: not yet committed
T2: SELECT balance FROM accounts WHERE id = 10
T1: ROLLBACK
```

Under SI, `T2` reads the committed version matching its snapshot. It does not read `T1`'s uncommitted `balance = 900` version. Dirty reads are thus prevented.

This does not prevent `T1` from reading its own `900` change. That is *read-your-own-writes*, which is valid behavior within the current transaction scope.

### Non-Repeatable Read

A non-repeatable read occurs when the same transaction reads a row twice and gets two different values because another transaction updated and committed it between the two reads.

For example, initially `balance = 1000`:

```text
T1: BEGIN; create snapshot S
T1: SELECT balance -> 1000

T2: BEGIN
T2: UPDATE accounts SET balance = 1200 WHERE id = 10
T2: COMMIT

T1: SELECT balance -> still 1000 per snapshot S
T1: COMMIT
```

Both reads by `T1` use the same snapshot and thus both see version `1000`. The `1200` version committed by `T2` after `T1`'s snapshot was created does not replace the version `T1` is reading.

If `T1` updates that row itself, `T1`'s subsequent reads see its own change. Snapshot rules do not force a transaction to ignore its own write set.

### Phantom Read in Snapshot Reads

A phantom read is typically described by a conditional query returning a set of rows, and then the same query running again and receiving extra or missing rows because another transaction inserted, deleted, or updated a row so that it matches the condition.

Example:

```sql
-- T1 creates snapshot S
SELECT id, status
FROM orders
WHERE status = 'PENDING';
```

While `T1` is still running, `T2` inserts a `PENDING` order and commits. When `T1` reruns the query above, the snapshot read still does not see the row inserted by `T2` after snapshot `S`. Similarly, a row deleted by another transaction after `S` may still appear in `T1`'s snapshot results.

Because reads use the same snapshot, SI prevents phantom reads in the sense that repeated snapshot read results do not change due to external commits. However, **do not infer that SI locks value ranges or protects all rules based on a set of rows**. Another transaction can still write to different rows or insert data the current transaction has not seen yet. Decisions based on that row set can lead to write skew.

### Read Skew and Inconsistent Analysis

Read skew occurs when a transaction reads interrelated pieces of data at different points in time, thereby seeing a combined state that never consistently existed.

Suppose an account transfers `100` from `A` to `B`:

```text
Before transfer: A = 500, B = 300
After transfer:  A = 400, B = 400
```

If a transaction reads `A = 500`, then the transfer transaction commits, and then it reads `B = 400`, the reading transaction may compute a sum of `900`, even though the true sum both before and after the transfer is `800`. It combined the pre-update version of `A` with the post-update version of `B`.

Under SI, both snapshot reads of the transaction use the same point in time:

```text
T1: snapshot S
T1: reads A = 500
T2: transfers funds, commits (A = 400, B = 400)
T1: reads B = 300 per snapshot S
```

`T1` sees the consistent old state (`A = 500`, `B = 300`) instead of mixing two points in time. If `T1` itself updates one of the two rows, `T1`'s change is additionally visible in its snapshot under read-your-own-writes rules.

## 3. Lost Update and Write Conflicts on the Same Data

A lost update occurs when two transactions both read an old value, compute new values, and overwrite each other, causing one change to be lost.

Suppose `balance = 100`:

```text
T1 reads 100 and computes 110 (add 10)
T2 reads 100 and computes 80  (subtract 20)

T1 writes 110
T2 writes 80
```

If both writes are accepted in a last-writer-wins style, `T1`'s `+10` change is lost. In the common SI model with write conflict detection, two transactions writing to the same row conflict. The system allows only one transaction to commit; the other receives a conflict or serialization error and must be handled.

This is why many references state that SI prevents lost updates. However, you must verify the actual DBMS behavior and how the application updates data:

- Does the system detect two transactions writing to the same row based on snapshots?
- Is the conflict detected immediately at `UPDATE`, when waiting on a lock, or at commit time?
- What error does the losing transaction receive? Does the application roll back and retry the entire transaction?
- Does the application use an atomic update statement like `SET balance = balance + 10`, or does it read the value into the application and write back a number computed from stale data?
- Are there write paths using a different mechanism, non-transactional tables, or writes that do not participate in the same version control mechanism?

An atomic update statement avoids the application-side read-modify-write pattern, yet you still need to understand the database's locks, update predicates, and conflict rules. Do not conclude safety merely because the application used a single `UPDATE` statement.

## 4. The Anomaly SI Does Not Prevent: Write Skew

Write skew is the most important anomaly to remember when using Snapshot Isolation. It occurs when two transactions:

1. Both read related data from compatible snapshots.
2. Base their update decisions on the read results.
3. Write to different rows so they do not trigger a direct write conflict.
4. Both commit, yet the final state violates a business invariant.

### Example: At Least One Doctor Must Always Be On Call

Suppose two doctors are currently on call:

| doctor_id | name | on_call |
|---:|---|---|
| 1 | An | true |
| 2 | Binh | true |

The business rule is **at least one doctor must always be on call**. Two transactions start nearly concurrently and both read a snapshot showing two doctors on call.

**Transaction T1:**

```sql
BEGIN;

SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;
-- Snapshot result: 2

UPDATE doctors
SET on_call = FALSE
WHERE doctor_id = 1;

COMMIT;
```

**Transaction T2, with a snapshot created before T1 commits:**

```sql
BEGIN;

SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;
-- Snapshot result: 2

UPDATE doctors
SET on_call = FALSE
WHERE doctor_id = 2;

COMMIT;
```

The two transactions write different rows. Because there is no write conflict on the same row, SI may let both commit. Final state:

| doctor_id | name | on_call |
|---:|---|---|
| 1 | An | false |
| 2 | Binh | false |

No doctors remain on call, violating the business rule. Each transaction individually saw another doctor still on call in its snapshot; combining both changes breaks the rule.

### Why Does Write Conflict Checking Miss It?

You can visualize the dependencies between the two transactions as follows:

```text
T1 reads doctor 2's status
T1 writes doctor 1's status

T2 reads doctor 1's status
T2 writes doctor 2's status
```

T1 depends on data that T2 can modify; T2 likewise depends on data that T1 can modify. These are read-write dependencies (*read-write antidependencies*). Since the two transactions do not write to the same row, write-write conflict checking alone is insufficient to detect a serialization dependency cycle.

SI does not guarantee that the serialization dependency graph is always acyclic. Thus, SI is stronger than some common read isolation levels yet still weaker than Serializable.

### How to Protect Business Invariants

Depending on data rules and the DBMS, choose one of the following approaches:

- **Use Serializable:** require the DBMS to guarantee outcomes equivalent to some serial order. A transaction may be aborted with a serialization error; the application must retry the entire transaction when appropriate.
- **Use a shared coordination row:** every transaction modifying the on-call schedule updates the same representative row, such as incrementing `version` on a `schedule_guard` row. Thus, transactions create a write conflict on the same row and SI can force one transaction to abort and retry with a fresh snapshot. If using `SELECT ... FOR UPDATE` to lock the coordination row, verify snapshot creation timing and post-lock-wait behavior: in some systems, a transaction still keeps its old snapshot after acquiring the lock, so merely locking and re-reading the count may not refresh the data it sees.
- **Use appropriate data constraints:** if the invariant can be expressed with `UNIQUE`, `CHECK`, foreign keys, or a constraint mechanism safely checked by the DBMS under concurrent transactions, let the database enforce it. Not every cross-row rule can be expressed with a simple `CHECK`.
- **Redesign the write model:** you can store a count or coordination state in a shared row so transactions contend on the same write point. This approach requires ensuring the aggregate data is always updated accurately and does not become a new source of inconsistency.

Merely adding a `SELECT COUNT(*)` before `UPDATE` does not protect the invariant, because both transactions can still read the same stale snapshot.

## 5. How Do Snapshot Isolation and Serializable Differ?

Both mechanisms can use MVCC, but their guarantees about outcomes differ.

| Property | Snapshot Isolation | Serializable |
|---|---|---|
| Reads consistent versions per snapshot | Yes | Possibly, depending on implementation |
| Dirty read | Prevented | Prevented |
| Non-repeatable read in snapshot reads | Prevented | Prevented |
| Phantom in repeated snapshot reads | Does not appear from external commits after snapshot | Handled according to serializability guarantees |
| Write conflict on the same row | Usually detected and one transaction aborted | Must be handled to preserve serial equivalence |
| Write skew on different rows | Can occur | Not allowed to commit if it violates serial equivalence |
| Outcome equivalent to a serial order | Not guaranteed | Guaranteed by the isolation level contract |

Serializable can be implemented using range locks, predicate locks, dependency tracking, or other techniques. Some systems detect anomalies at commit time, so the application must accept rejected transactions and retry. SI often provides good read concurrency, but the application must protect invariants vulnerable to write skew itself.

Do not infer semantics solely from the names `REPEATABLE READ`, `SNAPSHOT`, or `SERIALIZABLE` displayed by an ORM or database. Isolation level names can map differently across products. Check the documentation for the exact DBMS version, datasource configuration, and read statement types being used.

## 6. Scenarios to Verify in Real Systems

When applying SI to an application, verify the following cases rather than relying solely on the isolation level name.

### Snapshot Boundaries

- Is the snapshot created at `BEGIN`, at the first read statement, or per statement?
- Do two `SELECT` statements in the same transaction truly use the same snapshot?
- Does a long-running read transaction continue seeing old versions after another transaction commits?
- Could a transaction opened via a connection pool accidentally retain a snapshot or isolation level from a previous use?

These boundaries directly affect test outcomes for non-repeatable reads, phantoms, and read skew.

### Regular Reads and Locking Reads

Normal snapshot read statements may have different semantics from `SELECT ... FOR UPDATE`, `FOR SHARE`, locking reads, or latest-data read operations. Some DBMSs may wait on locks, read newer versions, or return an error if the row changed since the snapshot.

Test each read pattern the application actually uses separately. In particular, do not mix results from a snapshot query with a locking read query and assume both observed the same point in time.

### Same-Row Updates and Error Handling

Create two concurrent transactions updating the same row. Verify which transaction is blocked, which fails, whether the error is raised at the statement or at commit, and whether the application rolls back properly.

If retrying is needed, retry the entire transaction from the beginning to obtain a fresh snapshot. Re-running only the final `UPDATE` statement is usually insufficient, because earlier business decisions were made from a stale snapshot. Retries must be bounded, use appropriate backoff, and ensure external side effects are not executed redundantly by mistake.

### Cross-Row and Cross-Table Rules

List invariants whose write decisions depend on multiple rows or multiple tables, for example:

- At least one employee is always on duty.
- Total reserved seats never exceed capacity.
- Total allocated funds never exceed the budget.
- One person must not have two overlapping bookings.
- At most one active record exists within a group.

For each invariant, ask whether two transactions could read the same condition and write to different rows. If yes, design locks, constraints, or Serializable isolation to protect the rule.

### Predicates, Inserts, and Unique Constraints

Test the scenario where two transactions both check that no row matching a condition exists yet and then both insert. Snapshots can prevent either from seeing the other's new row. If the rule requires uniqueness, a unique constraint or proper synchronization mechanism is needed. Application-level query checks before insert cannot replace a unique constraint under contention.

For range conditions, aggregates, `COUNT`, `SUM`, or `NOT EXISTS`, determine clearly whether the DBMS locks predicates/ranges or only reads a snapshot. Do not assume SI automatically locks all future rows that could match the condition.

### Transaction Lifetime and Old Versions

Long-running read transactions can hold onto old snapshots, forcing the DBMS to retain versions that those snapshots still need. Depending on the engine, this can increase dead tuples/versions, delay cleanup, or increase storage pressure.

Check transaction durations, leaked connections, long-open cursors, and multi-minute reporting jobs. Transactions should end as soon as the work needing the snapshot finishes; do not keep a transaction open while waiting on user input or calling external services.

### Transaction Boundaries and External Side Effects

Verify that the ORM, framework, and connection pool actually open a transaction wrapping the exact sequence of statements. Autocommit can turn each statement into a separate transaction, eliminating a shared snapshot across multiple reads.

Emails, HTTP requests, message publishing, or operations on other systems do not automatically belong to the database transaction. If a transaction aborts and retries, external side effects may have already happened. Design idempotency or a transactional outbox when business workflows require consistency between data and messages.

## 7. How to Verify Using Two Connection Sessions

A proper verification test must run concurrently across two independent connections. Running two transactions sequentially will not create the contention you need to observe.

### Verifying a Stable Snapshot

Prepare a test row `id = 1`, `value = 100`.

**Session A:**

```sql
BEGIN;

SELECT value FROM snapshot_demo WHERE id = 1;
-- 100; A's snapshot is established per engine semantics
```

**Session B:**

```sql
BEGIN;

UPDATE snapshot_demo
SET value = 200
WHERE id = 1;

COMMIT;
```

**Back to Session A:**

```sql
SELECT value FROM snapshot_demo WHERE id = 1;
-- With SI using a transaction-level snapshot: still 100

COMMIT;
```

Open a new transaction afterward and read again to confirm the committed `200` version is visible. If Session A returned `200`, check whether the snapshot is created on the first read, whether the isolation level is truly SI, and whether the read statement was a locking/current read.

### Verifying Write Skew

Create two on-call doctor rows as in the example in section 4. Use two sessions and a barrier in the test to ensure both transactions read `COUNT(*) = 2` before either session commits. Then have each session update a different row.

If both commit and no doctors remain on call, retest using Serializable or a shared locking mechanism. The expected result is that the system rejects at least one transaction or forces both decisions to execute serially so the invariant is not broken.

Do not rely on arbitrary `sleep` calls as sole proof of execution order. A reliable concurrency test should use latches, barriers, or equivalent synchronization primitives to control when the two transactions read and write.

### Verifying Retries

When a transaction fails due to conflict or serialization, record:

1. The error code and where the error occurred.
2. Whether the transaction rolled back completely.
3. Whether the retry starts a new transaction and obtains a fresh snapshot.
4. Whether all operations outside the database are protected against duplicate execution.
5. Whether retry attempts are bounded and the final error is surfaced to the caller.

## 8. Anomaly Summary Table

| Anomaly | How does SI handle it? | Key takeaway |
|---|---|---|
| Dirty read | Prevented | Reads only committed versions matching the snapshot and own changes. |
| Non-repeatable read | Prevented within snapshot | The same row is read from the same snapshot across reads. |
| Phantom read | Prevents new phantoms in snapshot reads | The snapshot result set is stable; that does not lock predicates to protect all cross-row rules. |
| Read skew / inconsistent analysis | Prevented | Rows are read according to a single consistent snapshot. |
| Lost update on the same row | Usually prevented via write conflict detection | Verify the conflict policy and how the application retries. |
| Write skew on different rows | Not prevented in general | Requires Serializable, shared locking, or suitable constraints. |
| Cross-row business invariant violation | Not automatically prevented | Every invariant must be identified and explicitly protected. |

When analyzing a system, do not merely ask "does the isolation level prevent dirty reads?". Identify which data is read from the snapshot, which rows transactions write to, and which cross-row conditions business decisions depend on. Snapshot Isolation provides a stable read view and usually handles same-row write conflicts, yet transactions can still concurrently commit changes to different rows and break a shared invariant. That is why you must verify write skew and choose Serializable, locks, or data constraints when business logic requires serializability.
