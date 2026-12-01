# Oracle: Read Consistency, Undo, and Isolation Options

Oracle Database uses Multi-Version Concurrency Control (MVCC) to let queries read consistent data while other transactions continue updating. This mechanism relies heavily on **undo data**: information about prior states of data. Oracle uses undo to roll back transactions, reconstruct data versions as of the time a query began, and support certain Flashback features.

A key distinction is that Oracle has two primary read-consistency scopes:

- **Statement-level read consistency:** each query statement sees data committed as of when the statement began. This is the default behavior of `READ COMMITTED`.
- **Transaction-level read consistency:** all queries within a transaction see the same snapshot determined when the transaction began. Oracle provides this behavior for `SERIALIZABLE` and `READ ONLY`.

Undo enables Oracle to construct consistent snapshots without locking every row a query reads. Consequently, readers and writers normally do not block each other; writes to the same row still coordinate via locks. When choosing an isolation level, balance snapshot consistency, concurrent update throughput, and business-invariant protection requirements.

## 1. What Does Oracle Use MVCC For?

Suppose `T1` runs a query reading the `accounts` table while `T2` updates an account's balance.

If Oracle forced `T1` to wait for all write transactions to finish, read queries would be blocked frequently. Instead, Oracle returns to `T1` the data version committed as of the query's snapshot point. If the current data block was modified after that point, Oracle uses undo to reconstruct the older version required.

```text
T1: starts SELECT ─────────────── reads snapshot at point S
                                  │
T2:                UPDATE account │ COMMIT
                                  │
Oracle: uses undo to reconstruct pre-change value for T1
                                  │
T1: receives consistent result matching snapshot S
```

`T1` does not read half old values and half new values just because `T2` commits while the query is running. A single SQL read statement has a deterministic consistency point. Subsequent queries can have different points if the transaction is running in `READ COMMITTED` mode.

## 2. SCN and Snapshot Points

Oracle uses the **System Change Number (SCN)** to order changes and define data consistency points. You can think of an SCN as a logical timestamp in database history.

When a `SELECT` starts executing under `READ COMMITTED`, Oracle determines an SCN for that query. Results must reflect changes committed at or before that SCN, together with changes made by the current transaction itself under Oracle's rules.

Example:

1. `T1` begins a query with a snapshot corresponding to SCN `S100`.
2. `T2` updates a row and commits at SCN `S105`.
3. `T1` is still running its initial query.
4. `T1` continues receiving data consistent with `S100`, so it does not see the change committed at `S105`.
5. If `T1` starts a new `SELECT` after `T2` commits, the new query can see the new value.

Exact SCNs are managed internally by Oracle; ordinary applications do not need to compute SCNs manually for consistent reads. The SCN concept explains why two `SELECT` statements in the same transaction can observe two different states under `READ COMMITTED`.

## 3. READ COMMITTED: A Snapshot per Statement

`READ COMMITTED` is Oracle Database's default isolation level. A read statement sees only data committed before that statement began. Oracle does not permit dirty reads.

### Example: Two SELECTs Can See Different Results

Suppose account A has balance `100`.

```text
Session 1 (T1)                    Session 2 (T2)
------------------------------    ------------------------------
SELECT balance FROM accounts
→ 100
                                  UPDATE accounts
                                  SET balance = 150
                                  WHERE account_id = 'A';
                                  COMMIT;

SELECT balance FROM accounts
→ 150
```

Both queries in T1 are consistent, yet they use two different snapshots. T1 can see the balance change between the two statements because T2 committed in between.

### What Does READ COMMITTED Guarantee and Not Guarantee?

| Property | Oracle READ COMMITTED |
|---|---|
| Dirty read | Does not occur |
| Single SELECT reads data consistent as of one point | Yes |
| Re-reading the same row always yields the same result across the transaction | Not guaranteed |
| Two SELECTs can see different committed data | Yes |
| Repeated query can see newly added rows matching predicate | Yes |
| Ordinary readers and writers block each other | No; Oracle uses undo for consistent reads |

Thus, `READ COMMITTED` suits many ordinary transactional workloads. However, if business logic spans multiple read-check-write statements requiring one consistent state throughout, relying solely on each `SELECT` being individually consistent is insufficient.

## 4. Transaction-Level Read Consistency

Oracle can hold the same snapshot across an entire transaction. The two relevant options are `SERIALIZABLE` and `READ ONLY`.

### SERIALIZABLE

In a `SERIALIZABLE` transaction, queries see changes committed before the transaction began, plus changes made by the transaction itself. Later queries do not see changes committed by other transactions after the transaction start point.

Example:

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Subsequent SELECTs in the transaction
-- still use the snapshot established when the transaction began.

COMMIT;
```

`SET TRANSACTION` must be the first statement of the transaction. Once a transaction has executed a SQL statement that starts the transaction, you cannot arbitrarily switch isolation levels mid-transaction.

### READ ONLY

A `READ ONLY` transaction also uses a transaction-level snapshot, but prohibits ordinary DML operations inside that transaction. It suits reports that must query multiple tables and statements against the exact same data state.

```sql
SET TRANSACTION READ ONLY;

SELECT SUM(amount)
FROM orders
WHERE created_at >= DATE '2026-11-01';

SELECT COUNT(*)
FROM customers
WHERE status = 'ACTIVE';

COMMIT;
```

Both queries use the same snapshot even while other transactions keep adding orders or updating customer statuses. A read-only transaction ends with `COMMIT` or `ROLLBACK`.

### Comparing the Three Main Options

| Mode | Snapshot Scope | DML Allowed? | Common Use Case |
|---|---|---|---|
| `READ COMMITTED` | Per statement | Yes | Ordinary application transactions |
| `SERIALIZABLE` | Entire transaction | Yes, may hit `ORA-08177` | Transactions needing a stable snapshot throughout |
| `READ ONLY` | Entire transaction | No | Multi-query reports requiring one point-in-time view |

Oracle does not offer `READ UNCOMMITTED` as an isolation level; the database never allows dirty reads. `REPEATABLE READ` is also not a directly configurable Oracle isolation level name. Needs for transaction-level repeatable reads are typically met using `SERIALIZABLE` or `READ ONLY`, depending on whether the transaction writes data.

## 5. What Is Undo?

When a transaction modifies data, Oracle generates undo records containing the information needed to restore pre-change values. Undo is managed in undo segments within the undo tablespace when using Automatic Undo Management.

Undo serves multiple roles:

1. **Rollback:** restores data when a transaction runs `ROLLBACK` or fails.
2. **Read consistency:** reconstructs older data versions so queries can read as of their snapshot.
3. **Database recovery:** supports undoing uncommitted changes during recovery.
4. **Flashback:** supports querying or recovering data as of an earlier point in time within available undo retention.

Example of an updated row:

```text
Before UPDATE:
  account_id = A
  balance = 100

T2 runs UPDATE balance = 150

Undo record stores the information needed to restore balance = 100
Current data block may contain balance = 150
```

If the transaction rolls back, Oracle uses undo to reverse the change. If a query needs a snapshot from before T2 committed, Oracle can also use undo to reconstruct the `balance = 100` version needed by that query.

### Undo and Redo Are Different

| Information Type | Primary Purpose |
|---|---|
| Undo | Reverses changes, reconstructs older versions for consistent reads, and supports Flashback |
| Redo | Records changes to recover the database after failures |

Undo and redo work together in recovery mechanisms, yet they are not interchangeable. Redo replays needed changes; undo reverses unconfirmed changes or reconstructs earlier states.

## 6. How Does Oracle Reconstruct Consistent Versions?

A data block may have been modified by another transaction after the snapshot SCN a query needs. Oracle does not keep a full copy of the entire database for each query. Instead, the database uses undo to recreate the matching block version.

Conceptual process:

1. The query starts and receives a snapshot SCN.
2. Oracle reads the current data block.
3. If the block contains changes outside the snapshot, Oracle locates the needed undo.
4. Oracle applies the undo information to build a consistent-read version of the block.
5. The query reads the version matching its snapshot.

```text
Current data block
  balance = 150 (modified after snapshot)
          │
          ▼
Undo record
  previous value = 100
          │
          ▼
Consistent-read version
  balance = 100
          │
          ▼
Query receives value matching snapshot SCN
```

Oracle can construct consistent-read clones in the buffer cache for queries to consume. This is part of multiversion read consistency. Applications never need to reconstruct data versions manually in SQL.

## 7. Why Do Readers and Writers Usually Not Block Each Other?

Oracle uses locks to coordinate conflicting writes while using undo to serve read queries.

- An ordinary `SELECT` does not acquire row locks merely for reading a row.
- A transaction modifying a row holds a row lock to prevent another transaction from modifying the same row concurrently.
- A reader can read an older consistent version via undo while a writer is modifying the row.
- A writer trying to modify a row locked by another writer must wait for the lock-holding transaction to commit or roll back.
- `SELECT ... FOR UPDATE` is a special case: the read statement explicitly locks selected rows in preparation for updating.

| Interaction | Normal Behavior |
|---|---|
| Reader vs. writer on the same row | Reader does not block writer; reader uses undo for a consistent version |
| Writer vs. reader on the same row | Writer does not block ordinary SELECTs |
| Writer vs. writer on the same row | Second writer waits for lock release |
| `SELECT FOR UPDATE` vs. another writer | Can contend for locks because this SELECT locks selected rows |

Do not interpret "readers do not block writers" as "Oracle has no locks." Oracle still uses row locks and table locks where appropriate. The difference is that read queries generally do not lock every row they observe.

## 8. SELECT FOR UPDATE When Read Data Must Be Locked

If an application must read a row and then update that exact row, use `SELECT ... FOR UPDATE` to acquire a lock before checking and modifying.

```sql
SET TRANSACTION READ WRITE;

SELECT balance
FROM accounts
WHERE account_id = 'A'
FOR UPDATE;

-- Application verifies balance after acquiring the lock.
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';

COMMIT;
```

The lock is held until the transaction commits or rolls back. Another transaction wanting to modify the same row must wait. `SELECT FOR UPDATE` fits when protecting a specific row across a read-check-update sequence.

However, locking rows already read does not automatically lock future rows that might be added to a result set. If a business rule depends on multiple rows, row counts, or a data range, design locking and constraints covering that exact invariant.

## 9. SERIALIZABLE and ORA-08177

In a `SERIALIZABLE` transaction, Oracle holds a snapshot as of when the transaction began. If the transaction attempts to update or delete a row already modified and committed by another transaction after the current transaction started, Oracle can reject the operation with:

```text
ORA-08177: can't serialize access for this transaction
```

Example:

```text
T1: SET TRANSACTION ISOLATION LEVEL SERIALIZABLE
T1: reads row A at snapshot S

T2: UPDATEs row A
T2: COMMITs

T1: UPDATEs row A
    → ORA-08177 because row was modified and committed
      by another transaction after T1 started
```

This error signals a serialization conflict. The application normally must roll back the current transaction, start a new transaction with a fresh snapshot, re-read the data, and re-run the entire business logic. Never retry only the final `UPDATE` because earlier checks may have relied on the stale snapshot.

Oracle `SERIALIZABLE` provides transaction-level snapshots and detects update conflicts under Oracle's row-versioning rules. For a business invariant spanning multiple distinct rows, do not assume reading a stable snapshot automatically locks every read row. Two transactions can make decisions on the same aggregate condition and then write separate rows. For rules such as "at least one staff member remains on duty" or "total allocation cannot exceed quota," consider locking a shared coordinator row, using appropriate constraints, or designing writes to contend on a common target.

## 10. READ ONLY for Consistent Reports

A report may need to run multiple queries across different tables while reflecting a single point in time. Under `READ COMMITTED`, an earlier query and a later query can see transactions that committed in between.

For instance, a revenue report and an order-count report must reflect the same point in time:

```sql
SET TRANSACTION READ ONLY;

SELECT SUM(total_amount)
FROM orders
WHERE order_date >= DATE '2026-11-01';

SELECT COUNT(*)
FROM orders
WHERE order_date >= DATE '2026-11-01';

COMMIT;
```

With `READ ONLY`, both queries see the same snapshot as of transaction start. Other transactions can continue updating the table; the report reads the matching version using undo.

Because a read-only transaction performs no DML, it avoids `ORA-08177` write conflicts. However, long-running reports still require sufficient undo retention for Oracle to reconstruct older versions.

## 11. ORA-01555: Snapshot Too Old

`ORA-01555: snapshot too old` occurs when Oracle needs undo records to reconstruct an older version for a consistent read, but those records have already been overwritten or are no longer available.

Example:

1. A report query begins and needs a snapshot at SCN `S100`.
2. Other transactions repeatedly update blocks the report needs to read.
3. Oracle needs undo to reconstruct pre-update versions.
4. The required undo was reused before the report reached those blocks.
5. Oracle cannot build the snapshot-consistent version and raises `ORA-01555`.

Factors increasing risk:

- Very long-running queries or read transactions.
- High undo generation rates from heavy DML.
- Undo tablespace too small relative to query duration and write rate.
- Retention settings inadequate for consistent read or Flashback needs.
- LOB operations or specialized workloads with separate retention rules.

### How to Address It

- Identify which queries run long and which blocks/tables generate heavy undo.
- Shorten query runtime, tune execution plans, and read only needed data.
- Monitor undo generation rate and undo tablespace capacity.
- Evaluate growing undo tablespace size or `AUTOEXTEND` headroom.
- Tune `UNDO_RETENTION` based on longest query duration and undo generation rate, after checking space capacity.
- Enable `RETENTION GUARANTEE` only when you understand its impact on write transactions.

Never merely raise `UNDO_RETENTION` without checking space. Without sufficient space, Oracle may be unable to keep all undo required by the retention target.

## 12. UNDO_RETENTION and RETENTION GUARANTEE

`UNDO_RETENTION` is a time parameter (in seconds) indicating how long Oracle attempts to retain old undo for consistent reads and Flashback. Oracle has automatic retention tuning based on undo tablespace setup and system activity.

Example configuration:

```sql
ALTER SYSTEM SET UNDO_RETENTION = 3600;
```

This asks the system to target 3,600 seconds—roughly one hour—of retention. Actual ability to meet it depends on Oracle version, undo tablespace sizing, autoextend, space limits, and workload. Therefore, never treat `UNDO_RETENTION` as an absolute guarantee in all setups.

You can monitor undo statistics via `V$UNDOSTAT`:

```sql
SELECT begin_time,
       end_time,
       tuned_undoretention,
       maxquerylen,
       ssolderrcnt,
       undoblks
FROM v$undostat
ORDER BY begin_time DESC;
```

Useful columns:

- `TUNED_UNDORETENTION`: retention automatically tuned by Oracle during the interval.
- `MAXQUERYLEN`: duration of the longest query during the interval.
- `SSOLDERRCNT`: number of snapshot-too-old errors recorded in that interval.
- `UNDOBLKS`: number of undo blocks consumed in that interval.

### RETENTION GUARANTEE

An undo tablespace can enable retention guarantee:

```sql
ALTER TABLESPACE undotbs1 RETENTION GUARANTEE;
```

When enabled, Oracle refuses to overwrite unexpired undo per the guaranteed retention policy, even if that causes DML transactions to fail because the undo tablespace runs out of space. This makes long queries or Flashback more reliable, at the risk of blocking or failing writes.

Without retention guarantee, Oracle can reuse unexpired undo under space pressure, causing some long queries to hit `ORA-01555`. Treat retention guarantee as a deliberate trade-off between preserving undo history and keeping writes succeeding, not a setting to turn on blindly.

## 13. Comparing READ COMMITTED, SERIALIZABLE, and READ ONLY in Practice

Suppose a manager must count active project members and may simultaneously deactivate a member.

### READ COMMITTED

Each read statement has its own snapshot. If the transaction runs `COUNT(*)`, and another transaction adds/removes a member and commits, the first transaction's next query can see the new count. This fits short operations, yet multi-statement checks require extra protection for aggregate invariants.

### SERIALIZABLE

Queries in the transaction share one snapshot. If the transaction attempts to modify a row already modified by another transaction after it began, Oracle can report `ORA-08177`. The application must roll back and retry per policy.

For invariants spanning multiple rows, assess whether transactions can read the same snapshot yet write different rows. You can use a parent row as a guard and require every operation altering the child set to lock that parent row before checking.

### READ ONLY

Fits when reading multiple tables and queries consistently from one snapshot without modifying data. Do not use for transactions that must update data.

## 14. When Should You Use SELECT FOR UPDATE or Explicit Locking?

Oracle does not lock rows merely because an ordinary SELECT reads them. If business logic must prevent another transaction from altering a specific row while the application checks and updates it, use:

```sql
SELECT status
FROM projects
WHERE project_id = 7
FOR UPDATE;
```

Place this statement inside the same transaction as the check and update. The lock is held until `COMMIT` or `ROLLBACK`.

If an invariant spans multiple child rows, you can lock a representative parent row before reading the child set. All additions, deletions, or child transfers affecting the same invariant must acquire the guard lock following the same protocol. If any write path skips this lock, the rule can still be broken.

Explicit locks increase contention and can create deadlocks. Lock only the necessary scope, acquire multiple locks in a consistent order, keep transactions short, and handle deadlocks/timeouts properly.

## 15. Common Implementation Mistakes

| Misconception or Error | Consequence | Understanding / Remedy |
|---|---|---|
| Assuming two SELECTs in one transaction always see the same data | Under READ COMMITTED, each statement has its own snapshot | Use SERIALIZABLE/READ ONLY or appropriate locking when transaction snapshots are needed |
| Assuming ordinary SELECTs lock rows | Readers do not acquire row locks merely for reading | Use `SELECT FOR UPDATE` when locking rows for updates |
| Assuming writers block all readers | Readers typically use undo to read consistent versions | Distinguish writer row locks from consistent reads |
| Thinking raising UNDO_RETENTION alone solves every ORA-01555 | Undo space may still be insufficient | Check tablespace size, undo generation rate, query duration, and retention guarantee |
| Enabling RETENTION GUARANTEE without checking capacity | DML can fail when the undo tablespace fills up | Evaluate impact on write workloads before enabling |
| Retrying only the UPDATE after ORA-08177 | Earlier decisions may rely on a stale snapshot | Roll back and re-run the entire transaction logic |
| Assuming a stable snapshot automatically locks all read rows | Other transactions can still write; multi-row invariants need proper protection | Use guard rows, constraints, or an explicit locking protocol |

## 16. Self-Check

**Scenario 1:** Under `READ COMMITTED`, T1 runs two `SELECT` statements on the same row. T2 updates and commits in between. Can T1 see two different values?

**Answer:** Yes. Each SELECT has a snapshot as of when that statement begins. The second query can see T2's committed change.

**Scenario 2:** A query is running while T2 updates the same row and commits. Why doesn't the query read a mix of old and new values?

**Answer:** Oracle retains the query's snapshot and uses undo to build block versions matching the snapshot SCN. Thus, the query receives a consistent result as of its start time.

**Scenario 3:** When should you use `SET TRANSACTION READ ONLY`?

**Answer:** When a report needs to run multiple queries against the exact same snapshot and does not need to modify data. Other transactions can continue writing while the report reads consistent data.

**Scenario 4:** A `SERIALIZABLE` transaction hits `ORA-08177` when updating a row modified and committed by another transaction after it started. What should the application do?

**Answer:** Handle the error, roll back the transaction according to DBMS state, and re-run the entire operation in a new transaction to get a fresh snapshot. Never retry only the final UPDATE.

**Scenario 5:** A long report hits `ORA-01555`. What does that say about undo?

**Answer:** Oracle no longer has the undo records needed to reconstruct data versions matching the query's snapshot. Check query runtime, undo generation rate, undo tablespace size, and retention.

**Scenario 6:** `UNDO_RETENTION` is set to one hour. Can you be sure all undo is always kept for a full hour?

**Answer:** You cannot conclude that without inspecting configuration and space. Oracle tries to meet retention, but actual retention depends on undo tablespace capacity and workload. Retention guarantee can protect unexpired undo, though DML can fail if space runs out.

**Scenario 7:** A business rule requires at least one active employee in a team. Two transactions read the same snapshot and then update two different employee rows. Should you assume SERIALIZABLE alone automatically protects all multi-row invariants?

**Answer:** Do not assume that. Oracle provides transaction-level snapshots and detects conflicts when a transaction attempts to modify a row modified by another transaction after its start time. For invariants spanning multiple distinct rows, design a shared write/lock point or appropriate constraint so transactions contend on the same resource.

When working with Oracle, determine whether reads require statement-level or transaction-level consistency. Understand how undo reconstructs older versions, monitor retention to prevent `ORA-01555`, handle `ORA-08177` with a fresh transaction, and use explicit locks when business logic must coordinate writes. MVCC lets readers and writers run concurrently; correctness of business rules must still be designed explicitly.

## Oracle Reference Documentation

- [Data Concurrency and Consistency — Oracle Database 26ai](https://docs.oracle.com/en/database/oracle/oracle-database/26/cncpt/data-concurrency-and-consistency.html)
- [Managing Undo — Oracle Database 26ai](https://docs.oracle.com/en/database/oracle/oracle-database/26/admin/managing-undo.html)
- [SET TRANSACTION — Oracle Database SQL Language Reference](https://docs.oracle.com/en/database/oracle/oracle-database/26/sqlrf/SET-TRANSACTION.html)
- [ORA-01555 — Snapshot too old](https://docs.oracle.com/en/error-help/db/ora-01555/)
