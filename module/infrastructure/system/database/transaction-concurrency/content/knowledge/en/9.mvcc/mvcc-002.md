# Row Versions, Transaction Identifiers, and Visibility Metadata

MVCC (Multi-Version Concurrency Control) allows a database to maintain multiple versions of the same row over a period of time. When a transaction updates data, the DBMS can create a new version and retain the old version long enough so that transactions reading against an earlier data snapshot continue to see appropriate data.

To select the right version for a query, the DBMS needs to know which transaction created or replaced a version, whether that transaction has completed, and which point-in-time state of the data the reading transaction is looking at. These pieces of information are collectively referred to as **visibility metadata**. A transaction identifier (transaction ID, or TxID) is a key component of that metadata.

DBMSs implement MVCC using different internal structures. This lesson presents the general model first, then compares PostgreSQL, MySQL InnoDB, SQL Server, and Oracle. Internal field names or specific rules of one DBMS are not universal SQL syntax or guarantees.

## 1. A Logical Row Can Have Multiple Versions

Applications typically view a row as an entity with a stable primary key. For example, account `account_id = 101` has a balance that changes over time:

| Point in Time | account_id | balance |
|---|---:|---:|
| Initial | 101 | 1,000,000 |
| After update A | 101 | 900,000 |
| After update B | 101 | 850,000 |

From a business perspective, this is still account 101. However, under MVCC, the DBMS can represent these states with distinct row versions:

```text
Logical row: Account(101)

Version V1: balance = 1,000,000
       |
       | replaced by transaction A
       v
Version V2: balance =   900,000
       |
       | replaced by transaction B
       v
Version V3: balance =   850,000
```

A read transaction that started before A committed may still need V1. A read transaction that started after A committed but before B committed may need V2. A new read transaction after B committed can see V3.

This explains why the DBMS cannot immediately delete old versions upon every update. A version that is no longer the latest state can still be the valid state for an active snapshot.

A **row version** is a specific state of a row at a point in transaction history. It may be stored as a separate physical record, linked to an undo record, or managed via a version store structure. Applications normally only work with logical rows; representing and tracking versions belongs to the DBMS.

## 2. What Is a Transaction Identifier Used For?

The DBMS assigns a transaction an identifier to distinguish it from other transactions. This identifier helps the system determine who created a version, who updated or deleted it, whether the transaction falls within the snapshot under consideration, and whether the transaction's outcome was committed or rolled back.

Illustrative example:

| Transaction | Hypothetical TxID | Work |
|---|---:|---|
| T1 | 500 | Reads account 101 |
| T2 | 501 | Updates account 101 to 900,000 |
| T3 | 502 | Reads account 101 after T2 commits |

TxID `501` lets the DBMS associate the new version with transaction T2. However, knowing the TxID alone is not enough to decide whether the version is visible. The DBMS also needs to know whether T2 committed before or after the reading transaction's snapshot, or whether T2 was still active when the snapshot was taken.

### How TxID Differs from Other Identifiers

| Identifier Type | Purpose | Example |
|---|---|---|
| Primary key | Identifies a business entity | `account_id = 101` |
| Session / connection ID | Identifies a connection session or workflow with the DBMS | An open application session |
| Transaction ID (TxID) | Identifies a transaction in transaction and version management | T2 has TxID 501 in the example |
| Query / statement ID | Tracks a single statement or execution plan | An `UPDATE` statement inside T2 |
| Commit sequence / timestamp | Represents commit order or milestone per the DBMS's mechanism | SCN or internal sequence |

A session can execute many sequential transactions. A transaction can execute many statements. A row's primary key persists across many updates, whereas the TxID of the transaction creating a version changes with each transaction. Internal TxIDs should not be used as business keys or stored as durable row identifiers.

TxIDs are also not necessarily monotonically increasing integers, permanently unique across all replicas, or formatted the same across DBMSs. Some systems use transaction numbers that can wrap around; some use sequence numbers or SCNs to determine order. The uniqueness scope and lifecycle of identifiers depend on the DBMS.

## 3. Visibility Metadata of a Row Version

To decide whether a version may be read, a DBMS typically needs several types of information listed below. Their names and storage locations depend on the DBMS.

| Information | Meaning |
|---|---|
| Creating transaction | The transaction that inserted or created this row state |
| Replacing/deleting transaction | The transaction that updated or deleted the old state |
| Transaction status | Whether the transaction is active, committed, rolled back, or in another relevant state |
| Snapshot / read view | Set of rules and transaction boundaries used to determine what data a read is permitted to see |
| Version link | Pointer or undo information to locate the previous version |
| Statement order | Additional information to distinguish changes within the same transaction when needed by the DBMS |

Metadata does not necessarily reside entirely within the data row itself. Commit status may be stored in a separate transaction management structure; old version contents may live in an undo log or version store; snapshots may be held in transaction memory.

The key point is that the DBMS must combine version information with transaction status and the snapshot. A field recording the creator's TxID does not by itself indicate whether the version is committed or visible.

## 4. Snapshots Determine Which Version Is Visible

A snapshot describes the transaction state that a read uses as its reference point. Depending on the isolation level and DBMS, a snapshot may be created per statement or held throughout the transaction.

Suppose there are three transactions:

1. T1 begins reading and creates snapshot S.
2. T2 updates account 101 from 1,000,000 to 900,000.
3. T2 commits after S was already created.
4. T1 continues reading account 101.

If T1's snapshot rules require viewing data committed before point S, T1 still sees the 1,000,000 version. Transaction T3, starting a new snapshot after T2 commits, can see 900,000.

```text
Time --------------------------------------------------------->

T1: begin read -- create snapshot S ----------------- read row
                         |
T2:                      begin -- UPDATE -- COMMIT

T1 sees via S: old version
T3 creates snapshot after T2's COMMIT: new version
```

A snapshot is not necessarily a physical copy of the entire database. It is usually a set of boundaries or rules for the DBMS to determine which version is valid. When a query reads a row, the DBMS may inspect the current version and then follow the version chain or undo records to find the state matching the snapshot.

### 4.1. Conceptual Visibility Rules

For a version V created by transaction C and possibly later replaced by transaction D, one can reason through the general cases as follows:

- If C committed before the snapshot boundary and the version has not been replaced by another transaction that committed before the snapshot, V can be visible.
- If C was still active when the snapshot was created, V is normally not yet visible to other transactions reading against that snapshot.
- If C rolls back, the version created by C never becomes committed data for other transactions to see.
- If D has only updated or deleted the row without committing yet, a transaction reading against an older snapshot can usually still see V.
- If D committed before the snapshot, V may no longer be valid for that snapshot; the DBMS will select the appropriate newer version.
- A transaction usually has its own rules to see changes made by itself, even when those changes are not yet committed.

This is an explanatory model, not a complete verification algorithm for every DBMS. A DBMS may need to consider the set of active transactions, commit order, statements within the same transaction, range locks, special operations, and query types. Visibility rules should not be implemented simply by comparing two TxID numbers.

### 4.2. Isolation Levels Affect When Snapshots Are Taken

At a `READ COMMITTED`-style isolation level, an MVCC DBMS may create a new snapshot for each read statement. Two `SELECT` statements in the same transaction can therefore see two different committed states.

At `REPEATABLE READ`- or `SNAPSHOT`-style isolation levels, depending on the DBMS, the snapshot may be held longer so repeated reads see the same data state. `SERIALIZABLE` may add conflict checks or locking mechanisms to protect serial execution equivalence.

Identical isolation level names across products do not guarantee identical internal algorithms. You must consult the DBMS documentation to know whether a snapshot is taken at transaction start, at the first statement, or according to another rule.

## 5. Lifecycle of Row Versions

A version chain typically goes through the following stages:

1. **Insert:** a transaction creates the first version of the row.
2. **Commit or rollback:** if committed, the version can become visible data to appropriate snapshots; if rolled back, the change is discarded per DBMS rules.
3. **Update:** the DBMS creates a new state and retains enough information for older snapshots to reconstruct the previous state.
4. **Delete:** the DBMS may mark the version as deleted or create deletion version info, while older snapshots still need to see the row.
5. **Reclamation:** when no active snapshots need an old version anymore, the DBMS can clean up the version data or corresponding undo records.

```text
INSERT V1 -- COMMIT
               |
               v
          UPDATE creates V2 -- COMMIT
               |
               v
          DELETE / mark deleted -- COMMIT
               |
               v
      No snapshots need V1, V2 anymore
               |
               v
       VACUUM / PURGE / version store cleanup
       (mechanism name depends on DBMS)
```

When a version can be reclaimed does not depend solely on whether the updating transaction has committed. A long-running read transaction may still need the old version. Therefore, the DBMS must track active snapshots before cleaning up historical data.

### 5.1. Why Can Long-Running Read Transactions Increase Storage?

Suppose T1 opens a snapshot and reads data, then holds the transaction open for minutes or hours. Meanwhile, T2, T3, and other transactions continuously update the same table. The DBMS may have to keep old versions because T1 might still need them.

Consequences may include:

- Many old versions or undo records cannot be reclaimed yet.
- Increased storage space or version store growth.
- Increased work for vacuum, purge, or corresponding cleanup tasks.
- Increased query latency or pressure on memory and I/O.

This is a practical reason to avoid keeping read transactions open too long, holding transactions open while waiting for user interaction, or performing external network calls. Transaction boundaries should be short and clear, aligned with business consistency requirements.

## 6. PostgreSQL: `xmin`, `xmax`, and `ctid`

PostgreSQL stores MVCC metadata in the tuple (physical record) header. Several system columns allow inspecting this information:

- `xmin`: the transaction ID associated with the transaction that created the tuple version.
- `xmax`: the transaction ID or transaction info related to deleting, replacing, or locking the tuple.
- `ctid`: the physical location of the tuple in the table, represented as a pair of block number and offset.

Example inspection query:

```sql
SELECT
    account_id,
    balance,
    xmin,
    xmax,
    ctid
FROM account
WHERE account_id = 101;
```

These columns are for internal inspection and diagnostics. They are not stable business identifiers for applications to store as primary keys or use as long-term links.

### 6.1. Meaning and Limitations of `xmin`

`xmin` indicates which transaction created the tuple version. When a row is updated, PostgreSQL normally creates a new tuple version; the new tuple has `xmin` set to the updating transaction. The old tuple may still exist to serve older snapshots until cleaned up.

An `xmin` value alone is not enough to conclude a version is committed. PostgreSQL must check transaction status and the snapshot. Commit status is managed in a separate transaction status structure; some status information may be cached in the tuple header using hint bits to speed up checks.

### 6.2. `xmax` Does Not Always Mean a Row Was Deleted

`xmax` is commonly associated with a transaction deleting or updating a tuple version. However, it can also contain information related to row locks, including MultiXact usage when multiple transactions participate in locking a tuple. Special values or bits in the tuple header also affect interpretation.

Therefore, you should not see a non-empty `xmax` and immediately conclude the row was deleted. You must examine transaction status, tuple header flags, and the version's context.

### 6.3. `ctid` and Version Chains

When PostgreSQL updates a tuple, the new version is usually stored at a different physical location. An old tuple's `ctid` can point to the new tuple's location in certain update states, but `ctid` is only the current physical address of the tuple. It can change after updates or operations like `VACUUM FULL` and must not be used as a durable row identifier.

### 6.4. Transaction IDs Can Wrap Around

PostgreSQL uses XIDs with a finite numeric space for much of its traditional MVCC metadata. Because values can wrap around, comparing XIDs is not as simple as comparing endlessly increasing integers. PostgreSQL has mechanisms to prevent transaction ID wraparound and freeze old versions (freezing) to ensure visibility correctness.

This is also why you should not infer absolute age or commit order solely from printed `xmin` values. Use the functions, views, and diagnostic tools appropriate for your PostgreSQL version.

## 7. MySQL InnoDB: `DB_TRX_ID`, `DB_ROLL_PTR`, and Undo Log

InnoDB manages row versions using transaction information in records and undo records. For clustered index records, the hidden system fields are typically described as:

- `DB_TRX_ID`: identifier of the most recent transaction that inserted or modified the record.
- `DB_ROLL_PTR`: pointer to the undo record used to locate the previous state.
- `DB_ROW_ID`: internal row identifier automatically generated by InnoDB when a table has no declared `PRIMARY KEY` and no suitable `UNIQUE NOT NULL` key to serve as the clustered index.

When a transaction updates a row, InnoDB writes the necessary information to the undo log. A consistent read can follow `DB_ROLL_PTR` and undo records to reconstruct the version matching its read view.

### 7.1. Read View

A read view records the state of transactions at the time a snapshot is created. Conceptually, it helps InnoDB determine which transactions completed before the read boundary, which are still active, and which versions need to be reconstructed from the undo log.

Internal fields commonly described in the read view algorithm include transaction boundary markers and the list of active transactions. Field names and implementation details may vary across versions. Applications should not directly read or depend on these internal fields to make business data decisions.

### 7.2. Undo Log and Purge

The undo log serves two key roles: supporting rollbacks and providing old data for consistent reads to reconstruct previous versions. When no transaction or read view needs an undo record anymore, InnoDB can reclaim it through the purge process.

If a read view remains open too long, purge may be unable to clean up undo records behind the boundary still needed by the old snapshot. The history list can grow, increasing storage pressure, I/O, or version reconstruction time.

### 7.3. Consistent Read and Locking Read

A standard `SELECT` in InnoDB running in consistent read mode normally reads using a read view and does not block transactions updating the row in the traditional locking-read manner. Conversely, locking read statements such as `SELECT ... FOR UPDATE` or `SELECT ... FOR SHARE` request locks and use current-read rules suited for coordinating writes.

Therefore, when analyzing read results, you need to know whether the statement is a consistent read or a locking read. Not every `SELECT` statement uses the same visibility execution path.

## 8. SQL Server: Row Versioning and Version Store

SQL Server supports row versioning for modes such as `READ COMMITTED SNAPSHOT` and `SNAPSHOT ISOLATION`. When a row is modified under conditions requiring versioning, the system keeps previous version info and links from the current record to the old version.

A row can contain version link metadata, including a 14-byte tag in relevant row-versioning scenarios. Old versions are stored in the version store. Depending on configuration and architecture, the version store may reside in `tempdb` or in the Persistent Version Store inside the user database when Accelerated Database Recovery (ADR) is enabled.

SQL Server uses sequence numbers and transaction information to determine the version matching a snapshot. With `READ_COMMITTED_SNAPSHOT`, each read statement at `READ COMMITTED` can see a consistent snapshot as of the time the statement starts. With `SNAPSHOT`, reads within a transaction use a snapshot according to that isolation level's rules.

### Do Not Confuse Row Versioning with the `rowversion` Data Type

SQL Server has a `rowversion` data type (commonly known by its older name `timestamp`). This is an auto-incrementing binary value generated when a row with a `rowversion` column is inserted or updated. It is useful for optimistic concurrency control, such as detecting whether a row has changed since the application read it.

The `rowversion` data type is **not** an MVCC row version, does not hold a snapshot of old data, and is not a transaction TxID. The row versioning mechanism and the `rowversion` data type are two different features despite their confusingly similar names.

## 9. Oracle: SCN and Undo Data

Oracle uses the System Change Number (SCN) to represent a consistent logical-time milestone of the database. When a query needs to read data at an SCN, Oracle can use undo data to reconstruct the block or row version matching that milestone.

In this model, the snapshot's SCN determines the data state to be seen. Transaction metadata and undo records help the DBMS determine which changes occurred before or after the read boundary and reconstruct old data when needed.

You should not try to map PostgreSQL's `xmin`/`xmax` directly to a similar pair of columns in Oracle. Oracle has its own transaction tables, undo segments, and read-consistency mechanisms. DBMSs can satisfy the same MVCC requirement using different metadata and algorithms.

## 10. Comparison of Representations Across DBMSs

| DBMS | Key Identifiers / Milestones | How Old Versions Are Found | Key Points to Note |
|---|---|---|---|
| PostgreSQL | `xmin`, `xmax`, XID, and snapshot | Version tuples along with transaction status info | `xmax` has multiple uses; XID has wraparound and freezing mechanisms |
| MySQL InnoDB | `DB_TRX_ID` and read view | `DB_ROLL_PTR` tracing through the undo log | Distinguish consistent read from locking/current read; purge reclaims old undo |
| SQL Server | Sequence numbers and row versioning metadata | Version store (`tempdb` or Persistent Version Store with ADR) | The `rowversion` data type is not an MVCC version |
| Oracle | SCN and transaction metadata | Undo data used to construct consistent reads | SCN is the consistency milestone; internal structure differs from PostgreSQL and InnoDB |

The table above lists only representative concepts. Internal structures can vary by version, configuration, and operation type. When diagnosing production issues, use documentation and tools tailored to the exact DBMS version running.

## 11. MVCC Still Needs Locks and Write Coordination

MVCC enables many transactions to read appropriate versions without waiting for all updates to finish. However, MVCC does not eliminate all locks.

Two transactions updating the same row may still have to wait or conflict. Operations like `SELECT ... FOR UPDATE`, updates, deletes, schema changes, and some condition-protecting queries may still need locks. The DBMS may also use locks or conflict checks to prevent execution schedules that violate isolation levels.

For example, T1 and T2 both read a balance of 1,000,000 from a snapshot and then both want to subtract 100,000. If both simply write based on the old value without proper coordination, an update can be lost. The DBMS must handle write conflicts using locks, version checks, or equivalent mechanisms. A consistent snapshot for reads does not by itself guarantee that all concurrent writes are safe.

MVCC also does not mean a transaction always sees the latest version. It sees the version valid according to its snapshot and isolation rules. A long-running read transaction may intentionally see older data than the currently committed state.

## 12. How to Observe and Diagnose

When you need to understand why a query sees a particular value, answer the following questions in sequence:

1. Which transaction and isolation level is the query running under?
2. When was the snapshot/read view created, and is it retained across multiple statements?
3. Which transaction created the current row version?
4. Was the creating transaction committed, active, or rolled back at the snapshot boundary?
5. Was the version updated or deleted by another transaction? Had that transaction committed before the snapshot?
6. Does the DBMS locate old versions via a tuple chain, undo log, or version store?
7. Is the old version still being used by some snapshot, preventing cleanup?

Observation approaches by DBMS:

- **PostgreSQL:** inspect `xmin`, `xmax`, `ctid` on rows; combine with transaction info, `pg_stat_activity`, `pg_locks`, and vacuum statistics to understand state and tuple cleanup pressure. Do not conclude visibility from a single system column alone.
- **MySQL InnoDB:** inspect active transactions, lock info, and history/purge status using system tools appropriate for the version; distinguish consistent reads from locking reads.
- **SQL Server:** check `READ_COMMITTED_SNAPSHOT`, `ALLOW_SNAPSHOT_ISOLATION` settings, active transactions, and version store usage; when ADR is enabled, inspect the Persistent Version Store.
- **Oracle:** inspect SCN, active transactions, and undo information; "snapshot too old" errors can relate to required undo no longer being available.

Specific diagnostic queries and view names can vary across versions, permissions, and configurations. Do not run cleanup commands or change configurations based on a single metric alone; identify the transaction or snapshot holding onto history and evaluate the impact on the application.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| One logical row has only one physical version. | MVCC can retain multiple versions so different snapshots read the right state. |
| TxID is the row's primary key. | TxID identifies a transaction; the primary key identifies a business entity. |
| Knowing `xmin` means knowing the row is committed. | Transaction status and snapshot must be checked; `xmin` only links the version to its creating transaction. |
| A non-empty `xmax` always means the row was deleted. | In PostgreSQL, `xmax` can also relate to locks or MultiXact and must be interpreted with the tuple header. |
| A snapshot is a physical copy of the entire database. | A snapshot is typically a milestone and set of rules to select valid versions. |
| Once an update transaction commits, old versions are deleted immediately. | Old versions are only reclaimed when no snapshot needs them and cleanup mechanisms allow it. |
| MVCC eliminates locks. | MVCC reduces certain read/write conflicts, but write coordination, locks, and conflict checks are still needed. |
| SQL Server `rowversion` is an MVCC version. | `rowversion` is an auto-incrementing binary value for optimistic concurrency control; the version store is a separate mechanism. |
| TxIDs increase forever and can be compared like plain integers. | Some DBMSs have finite identifier spaces or specific sequence mechanisms; DBMS rules must be followed. |

## 14. Summary Example: Two Snapshots Reading the Same Row

Suppose initially `Account(101).balance = 1,000,000`. T1 and T2 start at different times:

| Step | Activity | Related Version |
|---:|---|---|
| 1 | T1 creates snapshot S1 | V1 = 1,000,000 |
| 2 | T2 updates to 900,000 | Creates V2 |
| 3 | T2 commits | V2 is committed after S1 already existed |
| 4 | T3 creates snapshot S2 | S2 is created after T2's commit |
| 5 | T1 reads account 101 | S1 selects V1 |
| 6 | T3 reads account 101 | S2 selects V2 |

```text
                 T2 creates V2 and commits
                         |
                         v
Time ---------+----------+------------------------------>
              |
T1            +-- Snapshot S1 ------------------ reads V1
                         |
T3                       +-- Snapshot S2 ------ reads V2

V1 = 1,000,000
V2 =   900,000
```

T1 is not reading wrong data. It reads the exact version that snapshot S1 permits it to see. T3 also reads correctly because snapshot S2 was created after T2 committed. Both results are consistent with the MVCC rules of their respective snapshots.

After T1 finishes and no snapshot needs V1 anymore, the DBMS can reclaim the old version through vacuum, purge, version-store cleanup, or the corresponding mechanism. Cleanup happens according to the DBMS's policies and cycles, not necessarily at the exact moment T1 commits.

When reading MVCC metadata, always connect three elements: **the row version**, **the transaction creating/replacing the version**, and **the reading transaction's snapshot**. The TxID tells you which transaction a version relates to; transaction status and the snapshot determine whether that version is visible.
