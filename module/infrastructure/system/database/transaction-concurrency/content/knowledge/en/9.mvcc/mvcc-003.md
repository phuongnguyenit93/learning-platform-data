# Snapshots and Rules for Determining Visible Versions

In a database using MVCC (Multi-Version Concurrency Control), a record can have multiple versions coexisting over a period of time. When a transaction reads data, the DBMS needs to decide which version belongs to the data state that the transaction is permitted to observe. A **snapshot** defines that observation boundary; **visibility rules** decide whether a specific version appears in the read result.

These two concepts explain why a transaction can continue reading an old value while another transaction has already updated and committed a new value. They also help distinguish per-statement snapshots from transaction-wide stable snapshots, while clarifying the limitations of MVCC-based isolation levels.

## 1. How Does MVCC Store Multiple Versions?

With traditional locking, a write operation typically forces conflicting read operations to wait for the lock to be released. MVCC reduces part of this read-write contention by retaining data versions. A read transaction can use a version matching its snapshot, while a write transaction creates a new version.

For example, an account row has a balance changing over time:

| Version | Balance | Creating Transaction | Meaning |
|---|---:|---|---|
| V1 | 1,000 | T10 | Initial value |
| V2 | 800 | T25 | Value after T25 withdraws 200 |
| V3 | 950 | T31 | Value after T31 deposits 150 |

The versions can coexist in physical storage or in the DBMS's undo/version chain structure. A read transaction does not necessarily take the latest version sitting on disk; it looks for the version that is valid for its snapshot.

A conceptual model typically attaches each version to information about the transaction that created it and the transaction that ended its validity, such as an updating or deleting transaction. You can picture the version metadata as follows:

```text
Version V1:
  value       = 1000
  created_by  = T10
  ended_by    = T25

Version V2:
  value       = 800
  created_by  = T25
  ended_by    = T31

Version V3:
  value       = 950
  created_by  = T31
  ended_by    = none
```

This is an explanatory model, not a mandatory storage structure for every DBMS. Some DBMSs use transaction IDs and commit info; some use undo records, read views, or other metadata to reconstruct the appropriate state.

## 2. What Is a Snapshot?

A snapshot is a description of the transaction state that a read is permitted to see. At the time a snapshot is created, the DBMS identifies which transactions have completed, which transactions are still running, and which transactions began after that boundary. When evaluating a version, the DBMS uses this information to decide whether the version belongs to the observed state.

You can think of a snapshot as a logical picture of data at a point-in-time boundary. It is not necessarily a physical copy of the entire database. Instead, a snapshot is usually a set of metadata sufficient to select the right version from existing versions.

For example, at the moment T1 creates a snapshot:

```text
Time --------------------------------------------------------->

T10: BEGIN ---- UPDATE V1 -> V2 ---- COMMIT
                         |
                         +---- T1 creates snapshot

T20: BEGIN ---- UPDATE another row ---- COMMIT
```

If T10 committed before T1's snapshot was established, T1 can see the version created by T10. If T20 started or committed after the snapshot boundary, T20's changes normally do not belong to that snapshot.

The important point is that a snapshot is not just a clock timestamp. A transaction may have started before the snapshot yet still be uncommitted at the moment the snapshot is taken. Therefore, many DBMSs must store a list or range of active transaction states to distinguish committed transactions from still-running transactions.

## 3. Rules Determining Whether a Version Is Visible

In a general MVCC model, consider a version as having two milestones:

- **Creation milestone:** which transaction created this version and whether that transaction has committed.
- **Expiration milestone:** which transaction updated or deleted this version and whether that transaction has committed.

A version is generally visible when it was created by the reading transaction itself or by a transaction that committed before the snapshot, and it has not been ended by a transaction that committed before the snapshot. This phrasing must account for special rules for the reading transaction's own operations and DBMS-specific transaction states.

### 3.1. Version Created by a Transaction Committed Before the Snapshot

If the transaction that created the version committed before the snapshot was established, that version can be visible, provided no update or delete committed before the snapshot has invalidated it.

Example:

```text
T10: BEGIN -> UPDATE balance = 800 -> COMMIT
T20: BEGIN -> take snapshot -> SELECT balance
```

T20 sees `800` because T10's change committed before T20's snapshot.

### 3.2. Version Created by a Transaction Still Active at the Snapshot

If the transaction that created the version had not committed at the time the snapshot was established, a normal read transaction must not see that version. The write transaction committing later does not retroactively alter an already-existing snapshot.

Example:

```text
T10: BEGIN -> UPDATE balance = 800 ---------------- COMMIT
T20:                 BEGIN -> take snapshot -> SELECT
```

If T10 is still running when T20 takes its snapshot, T20 continues to see the old version. Even if T10 commits before T20's next read, the outcome still depends on whether T20's snapshot is retained or recreated for that statement.

### 3.3. Version Created After the Snapshot

A version created by a transaction that started after the snapshot does not belong to that snapshot's observed state. A read transaction does not see a version merely because the version exists at the time the statement physically reads the data row.

This is why a stable snapshot can return the same version across multiple reads, even though another transaction committed a new value in between those two reads.

### 3.4. Version Updated or Deleted After the Snapshot

Suppose a version was valid at the time of the snapshot, but another transaction updates or deletes it after that time. A read transaction using the older snapshot can still see the old version, because the expiration operation occurred after the observation boundary.

Example:

```text
T20: take snapshot -------------------------- SELECT
T30:             UPDATE V1 -> V2 -> COMMIT
```

If T30 commits after T20's snapshot was established, T20 continues to see V1. A transaction with a newer snapshot can see V2.

### 3.5. Changes Made by the Reading Transaction Itself

A transaction generally must see the changes it has made itself earlier, even when those changes are not yet committed. If T1 updates a row and then reads that row again, T1 must observe the result of its own write operation under the read-your-own-writes rule.

Therefore, visibility rules cannot consider only the commit times of other transactions. The DBMS must also recognize the current transaction's ID and apply specific rules to versions it created or ended.

## 4. Snapshot Visibility Decision Table

The following table describes conceptual rules for a read transaction T1. Assume the version does not belong to T1's own write operations, unless explicitly stated:

| Creating Transaction State | Timing Relative to Snapshot | Visibility |
|---|---|---|
| Committed | Committed before snapshot | Visible if the version had not expired at the snapshot |
| Active | Running at snapshot | Not visible |
| Started after snapshot | After snapshot | Not visible |
| Rolled back | Any time | Version created by the failed transaction is not visible |
| The reading transaction itself | Change created by T1 before the read | T1 normally sees its own changes |

For the expiration milestone, the corresponding rules apply:

| Updating/Deleting Transaction State | Timing Relative to Snapshot | Old Version State for Snapshot |
|---|---|---|
| Committed | Committed before snapshot | Old version is no longer visible |
| Active | Running at snapshot | Old version can still be visible |
| Committed after snapshot | After snapshot | Old version remains visible to the older snapshot |
| Rolled back | Transaction aborted | Old version remains valid |
| The reading transaction itself | T1 itself updated/deleted before the read | T1 normally sees the result of its own operation |

These tables should not be applied as an implementation specification for every DBMS. They express the core logic of MVCC; detailed rules on transaction IDs, snapshots, read/write operations, and locks can differ by product and isolation level.

## 5. Example of Tracing a Version Chain

Suppose the `Product.stock` row starts at value 20. T10 updates it to 15, then T20 updates it to 12.

```text
V1: stock = 20   created by T0, ended by T10
V2: stock = 15   created by T10, ended by T20
V3: stock = 12   created by T20, not ended
```

Suppose T1 takes a snapshot when T10 has committed but T20 is still running. When T1 reads this row:

1. V1 was ended by T10, and T10 committed before the snapshot, so V1 is no longer the appropriate version.
2. V2 was created by T10, which committed before the snapshot.
3. V2 was ended by T20, but T20 was still active at the snapshot; that ending operation has not taken effect for T1's snapshot.
4. V3 was created by T20 in a transaction still active at the snapshot, so T1 does not see V3.

The result T1 receives is `stock = 15`.

If T20 commits afterward, T1 can still read `15` using its old snapshot. A transaction T2 taking a snapshot after T20 commits can read `12`.

| Transaction | Time Snapshot Was Taken | Visible Version | Value |
|---|---|---|---:|
| T1 | After T10 commits, while T20 is still running | V2 | 15 |
| T2 | After T20 commits | V3 | 12 |

This example shows that the latest physical state and the logical state a transaction is allowed to see can differ. MVCC selects a version based on the snapshot, not simply the version with the newest value.

## 6. Per-Statement Snapshots vs. Per-Transaction Snapshots

An important aspect of MVCC is when the snapshot is created. Two isolation levels can use the same versioning mechanism yet differ in how long the snapshot is held.

### 6.1. New Snapshot for Each Statement

At a Read Committed-style isolation level in some DBMSs, each read statement may receive a new snapshot at the start of the statement. If another transaction commits between two `SELECT` statements, the second statement can see newer data than the first.

Example:

```sql
-- T1, Read Committed
BEGIN;
SELECT balance FROM account WHERE id = 7; -- returns 100

-- Meanwhile T2 updates balance = 130 and COMMITs.

SELECT balance FROM account WHERE id = 7; -- may return 130
COMMIT;
```

Because each read statement has its own snapshot, T1 can observe two different committed states within the same transaction. Exact Read Committed behavior depends on the DBMS; the example above illustrates an implementation using per-statement snapshots.

### 6.2. Stable Snapshot Within a Transaction

At Repeatable Read- or Snapshot Isolation-style levels, a snapshot may be held stable for the scope of the transaction or from the first read, depending on the DBMS. Transactions committing after the snapshot is established do not alter read results for that snapshot.

```sql
-- T1, isolation level with a stable snapshot
BEGIN;
SELECT balance FROM account WHERE id = 7; -- returns 100

-- T2 updates balance = 130 and COMMITs.

SELECT balance FROM account WHERE id = 7; -- still returns 100
COMMIT;
```

A stable snapshot makes reads within a transaction more consistent. However, it does not by itself guarantee full serializability; transactions can still encounter write conflicts or anomalies depending on the isolation level and how the DBMS detects them.

### 6.3. Snapshots and Serializable

Serializable requires execution results to be equivalent to some serial ordering of the transactions. Some DBMSs implement Serializable by tracking read-write dependencies, detecting conflict structures, and aborting a transaction when necessary. That mechanism can be built on top of MVCC, but it does not mean every snapshot is Serializable.

Snapshot Isolation typically prevents many forms of inconsistent reads and can detect conflicts when two transactions update the same row. However, it can allow **write skew**: two transactions read the same consistent state, then update two different rows in a combined way that violates a business constraint.

For example, an on-call policy requires at least one doctor to always be on duty:

| Doctor | Initial Status |
|---|---|
| An | On duty |
| Binh | On duty |

T1 reads that both An and Binh are on duty, then turns off An's on-duty status. T2 also reads the same snapshot, then turns off Binh's on-duty status. Because the two transactions update two different rows, a plain Snapshot Isolation mechanism may not detect a direct write conflict. If both commit, no doctor remains on duty.

To protect this rule, the system can use Serializable, appropriate range locks, a shared coordinating row, or a DBMS-enforced constraint. The specific choice must be based on business semantics and DBMS capabilities.

## 7. Do Snapshots Prevent Phantoms?

A phantom occurs when the same conditional query returns a different set of rows because another transaction inserted, deleted, or modified a row so that it starts or stops matching the condition.

For example, T1 queries:

```sql
SELECT *
FROM orders
WHERE total >= 1000;
```

Then T2 inserts an order with `total = 1500` and commits. If T1 reruns the query with a new snapshot, the new row can appear in the result set. If T1 uses a stable snapshot, the row inserted after the snapshot normally does not appear in T1's subsequent read.

That does not mean MVCC automatically prevents all phantoms at every isolation level. You must distinguish:

- A stable snapshot preserves the observed dataset according to a fixed boundary.
- Read Committed may create a new snapshot for each statement, so repeated queries can see new rows.
- Serializable must guarantee serial equivalence, which may require tracking predicates or dependencies to detect transactions causing anomalies.

Phantom prevention and its implementation depend on the isolation level, query type, and DBMS.

## 8. Do Snapshots Eliminate Locks?

No. MVCC reduces the need for standard read operations to wait on write operations, but the DBMS may still use locks for many purposes:

- Write transactions typically need to coordinate with other write transactions on the same row or object.
- DDL and schema-altering operations may require metadata locks or table locks.
- `SELECT ... FOR UPDATE` or equivalent syntax requests locks to protect rows for a subsequent update operation.
- Some isolation levels or Serializable mechanisms use range locks, predicate locks, or dependency tracking.
- Locks are still used to protect integrity and coordinate access to shared resources.

Therefore, when you see a read query running under MVCC, you should not conclude that the query will never wait. It may not wait for a write lock on regular data versions, but it can still wait for metadata locks, explicit locks, internal resources, or other synchronization mechanisms.

## 9. Old Version Management and the Cost of Long Snapshots

For an older snapshot to keep reading the appropriate version, the DBMS must retain versions that cannot yet be safely deleted. Only when no snapshot or transaction can possibly need an old version can the DBMS reclaim its space.

Cleanup mechanisms have different names and implementations:

- PostgreSQL uses VACUUM to reclaim or reuse space from old tuples when they are no longer needed by active snapshots.
- MySQL's InnoDB uses the undo log and purge to remove old version information when no longer needed.
- Oracle uses undo data to provide consistent reads and manage the lifecycle of undo information.

A long-running read transaction can hold onto an old snapshot for a long time. That can force old versions to persist longer, increasing retained data volume, cleanup overhead, and storage pressure. In systems with heavy write workloads, overly long snapshots can contribute to bloat or slow down the purge/cleanup process.

Therefore, avoid opening a transaction and leaving it waiting for user input, calling external services, or performing unnecessarily long work. Keep transactions short and wrap only the data operations that require atomicity and consistency.

## 10. How to Analyze a Snapshot Read Result

When a transaction sees an old value or does not see a row that another transaction has committed, analyze it in the following order:

1. Identify the reading transaction's isolation level and the DBMS in use.
2. Identify whether the snapshot is created at statement start, first read, or transaction start.
3. Identify the transaction that created the version under inspection and its commit/rollback status at the snapshot.
4. Identify the transaction that updated or deleted the previous version, along with that transaction's status at the snapshot.
5. Check whether the version was created by the reading transaction itself; a transaction normally sees its own changes.
6. Trace the version chain to find the newest version still valid for the snapshot.
7. If the result changes between two reads, check whether the DBMS created a new snapshot for the second statement.
8. If the issue involves a business anomaly, check whether the isolation level protects that rule or if locks/constraints/Serializable are needed.

A simple checklist table can help with analysis:

| Question | Information to Look For |
|---|---|
| When did the snapshot start? | Statement start, first read, or transaction start |
| Who created the version? | Transaction ID or corresponding metadata |
| Had the creating transaction committed? | Status at the snapshot boundary |
| Who replaced/deleted the version? | The ending transaction |
| Had the ending transaction committed? | Status at the snapshot boundary |
| Is it the reading transaction's own change? | Transaction ID of the current transaction |
| Is the snapshot refreshed? | Rules by isolation level and DBMS |

## 11. Common Misconceptions

**A snapshot is a physical copy of the entire database.** Normally no. A snapshot is usually metadata describing a visibility boundary; the DBMS uses that metadata to select versions from existing storage structures.

**A transaction always reads the newest version.** False. A transaction reads the version valid for its snapshot. A newer version may already be committed yet still lie outside an older snapshot.

**Once another transaction commits, all my subsequent reads will see the new data.** This depends on when the snapshot is created. With a stable snapshot, a transaction can continue seeing the old state until it ends; with per-statement snapshots, the next statement can see the new data.

**MVCC means there are no locks and no waiting.** False. MVCC reduces certain read-write conflicts, but writes, DDL, explicit locks, and other synchronization mechanisms can still cause waiting.

**Repeatable Read is always the same across all DBMSs.** False. The same isolation level name can be tied to different snapshot behaviors and anomaly protections. Check the documentation for the specific DBMS.

**Snapshot Isolation is equivalent to Serializable.** False. Snapshot Isolation can allow write skew or other anomalies. Serializable requires mechanisms guaranteeing equivalence to a serial order.

**Old versions can be deleted immediately after the new version commits.** False. If any snapshot might still need the old version, the DBMS must keep it until it is safe to reclaim.

## 12. Conclusion on Version Selection

When reading with MVCC, the DBMS does not just ask "what is the newest value?"—it asks "which version is valid for this transaction's snapshot?" To answer, it examines the transaction that created the version, the transaction that updated or deleted the version, the commit status of transactions at the snapshot boundary, and changes made by the reading transaction itself.

The timing of snapshot creation determines the scope of data observed. Per-statement snapshots can allow consecutive statements to see different committed states; stable snapshots help reads keep the same view over a longer period. Higher isolation levels must also handle dependencies and anomalies that consistent version selection alone is not enough to prevent.

When operating or designing applications, accurately identify the DBMS, isolation level, and snapshot creation timing before explaining a read result. That is the basis for tracing versions, understanding why old values remain visible, and choosing protections suited to business rules.
