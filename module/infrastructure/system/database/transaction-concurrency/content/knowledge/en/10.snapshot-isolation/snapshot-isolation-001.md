# Snapshot Read and Change Validation Model

In database management systems that use MVCC (Multi-Version Concurrency Control), a transaction can read data from a **consistent snapshot**: it sees committed versions that satisfy visibility conditions at a specific point in time. While the transaction is processing, other transactions can still update and commit new versions. The reading transaction continues working with its own snapshot instead of automatically switching to the latest data on each read.

This mechanism helps reduce contention between readers and writers, while allowing queries within the same transaction to return stable results. However, a snapshot only shows what the data looked like at the time of reading. Before writing computed results back to the database, the system still needs to **validate changes** to determine whether the relevant data was modified by another transaction and whether business rules still hold.

These are two related but distinct parts:

- **Snapshot read:** the transaction reads a consistent set of versions according to its point in time.
- **Validation:** the database or application checks whether the intended writes are still valid in the presence of concurrent transactions.

## 1. How Is a Data Snapshot Formed?

### 1.1. MVCC Stores Multiple Versions

If every UPDATE directly overwrote the old value, a reading transaction might have to wait for a writing transaction to finish to avoid seeing uncommitted data. MVCC allows the DBMS to maintain multiple versions of a row over a period of time.

For example, the Account table has an initial balance of 1,000:

~~~text
Time
  |
  |  T1 reads Account.balance
  |  Sees version V1 = 1,000
  |
  |  T2 updates balance = 1,200
  |  T2 COMMIT
  |
  |  T1 reads Account.balance again
  |  Still sees version V1 = 1,000
  |
  |  T1 ends
  |
  +---------------------------------->

Versions:
  V1: balance = 1,000  (visible to T1)
  V2: balance = 1,200  (committed after T1's snapshot point)
~~~

T1 continues to see V1 because V2 was committed after T1's snapshot point. Once T1 finishes and no other transaction needs the old version, the DBMS can reclaim that version according to the product's version/undo management mechanism.

A snapshot is not necessarily a physical copy of the entire database. Typically, the DBMS combines current data with the chain of old versions, transaction metadata, and visibility timestamps to reconstruct the values the transaction is permitted to see.

### 1.2. Version Visibility Rules

A snapshot is usually based on a timestamp or transaction ordering. When reading a row, the DBMS selects the version matching the snapshot:

- A version committed before the snapshot point can be visible.
- A version created by another transaction that had not committed at the snapshot point is not treated as committed data.
- A version committed after the snapshot point does not appear in the current snapshot.
- A transaction typically sees changes made by itself, following the DBMS's read-your-own-writes rules.

As a result, a transaction does not read uncommitted data from another transaction. Repeated reads within the same snapshot also do not change simply because another transaction has just committed.

A snapshot should be distinguished from an immutable copy created manually by the application. A snapshot is a read rule enforced by the database; it can be reconstructed from multiple versions and combined with write operations, locks, and conflict checks.

## 2. What Time Scope Does a Snapshot Have?

An important point is that **a snapshot can be created per statement or for the entire transaction**, depending on the isolation level and DBMS. Therefore, two SELECT statements in the same transaction do not always see the same data point in time.

| DBMS and mode | Typical read snapshot scope |
|---|---|
| SQL Server with READ_COMMITTED_SNAPSHOT | Each READ COMMITTED statement reads from a snapshot as of when the statement begins |
| SQL Server with SNAPSHOT | A consistent snapshot at the transaction level |
| PostgreSQL READ COMMITTED | Each statement gets its own snapshot |
| PostgreSQL REPEATABLE READ | The snapshot is kept stable for the transaction, established when the transaction begins executing the first eligible statement |
| MySQL InnoDB READ COMMITTED | Each consistent read creates a new snapshot |
| MySQL InnoDB REPEATABLE READ | Consistent reads typically use the snapshot established by the first consistent read of the transaction |
| Oracle READ COMMITTED | Each statement reads with consistency as of the point when the statement begins |
| Oracle SERIALIZABLE | The transaction reads from a consistent transaction-level snapshot, along with Oracle's write conflict detection rules |

This table describes common behaviors of the listed modes. Always verify the exact version, statement type, and specific configuration before relying on them in application design.

### 2.1. Statement-Level Snapshot

Suppose T1 runs two SELECT statements under READ COMMITTED with row versioning:

~~~text
T1: SELECT balance       -> sees 1,000
T2: UPDATE balance = 1,200; COMMIT
T1: SELECT balance       -> sees 1,200
~~~

T1's two SELECT statements use two different snapshots. T1 does not read uncommitted data, but the results between the two statements can differ because T2 committed in between.

This is the typical behavior of READ COMMITTED when using row versioning in SQL Server, PostgreSQL READ COMMITTED, InnoDB READ COMMITTED, and Oracle READ COMMITTED.

### 2.2. Transaction-Level Snapshot

With a transaction-level snapshot, T1 continues reading the same snapshot:

~~~text
T1: BEGIN; create snapshot S1
T1: SELECT balance       -> sees 1,000
T2: UPDATE balance = 1,200; COMMIT
T1: SELECT balance       -> still sees 1,000
T1: COMMIT
~~~

T1 has a stable view throughout the entire transaction. This is useful when reading across multiple tables, computing, and making decisions based on the same data state.

However, a stable snapshot does not mean all data T1 read is still the latest when T1 writes. T2 may have committed a new version while T1 was computing. Change validation handles that gap between read time and write time.

## 3. How Does a Snapshot Read Differ from a Locking Read?

With MVCC, a consistent read can read an older version matching the snapshot without waiting for a writer creating a new version. The writer can also continue updating while the reader is reading the older version.

~~~text
Reader T1                         Writer T2
---------                         ---------
Read version V1
                                  Create version V2
Continue reading V1
                                  COMMIT V2
Continue reading V1
COMMIT
~~~

The benefit is reduced blocking between readers and writers. However, you should not infer that MVCC eliminates all locks:

- Write operations still need coordination to protect updates and data structures.
- Two transactions writing to the same row can conflict.
- Certain locking read statements actively request the current version and lock resources.
- DDL, table locks, index locks, and other internal mechanisms can still cause waiting.
- Long-running transactions can keep old versions alive longer.

An important difference appears in locking read statements. In MySQL InnoDB, a normal consistent read uses a snapshot, whereas SELECT ... FOR UPDATE and SELECT ... FOR SHARE are locking reads that read the current data and acquire locks. PostgreSQL SELECT ... FOR UPDATE also locks the selected rows and may have to wait for a transaction currently updating them. SQL Server provides lock hints such as UPDLOCK and HOLDLOCK to alter lock acquisition. Do not mix results from snapshot reads and locking reads without understanding the DBMS semantics.

## 4. Why Validate Changes After a Snapshot Read?

Consider an inventory management application. One transaction reads the item quantity as 10, then calculates that 3 items can be sold. While the application is processing, another transaction sells 8 items and commits.

~~~text
Initial: quantity = 10

T1 reads snapshot: quantity = 10
T1 calculates: 10 - 3 = 7

T2 reads/updates and COMMITs:
quantity = 2

T1 wants to write quantity = 7
~~~

If T1 overwrites with the value 7 without proper checks, T2's update can be lost. The result becomes 7 even though only 2 items actually remained before T1 wrote.

This is why you cannot rely solely on an old SELECT result to write an absolute value. Before writing, the system must establish one of the following:

1. The row has not been modified by another transaction since T1 read it.
2. The update is performed atomically based on the current value and business condition.
3. A conflict is detected and the transaction must abort or retry.
4. The business rule is protected by stronger isolation, appropriate locks, or constraints.

How validation works depends on the type of change. An update to the same row can often be detected via a version column or write-write conflict. A rule spanning multiple rows requires broader protection.

## 5. Validating Write-Write Conflicts

In many snapshot isolation implementations, if T1 and T2 both modify the same row based on an old snapshot, the DBMS applies write conflict detection rules. One transaction may have to fail instead of overwriting the result of a previously committed transaction. The exact detection mechanism and timing vary across DBMSs.

For example:

~~~text
Initial value: balance = 1,000

T1 reads V1 = 1,000
T2 reads V1 = 1,000

T1 writes balance = 1,100
T1 COMMIT

T2 attempts to write balance = 900
DBMS detects the row was modified by T1
T2 receives a conflict error and must ROLLBACK
~~~

This mechanism is commonly called first-committer-wins or a variant of write conflict detection. It prevents two transactions from updating the same old version of the same row and silently overwriting each other.

However, this rule only protects conflicts that the DBMS recognizes. If two transactions modify two different rows that both depend on the same business condition, both may still commit. This scenario is called **write skew**.

### 5.1. Example: Validation Using a Version Column

A common approach at the application layer is to add a `version` or `row_version` column. On read, the application stores the current version value. On write, the UPDATE statement succeeds only if the version in the database still equals the value that was read.

Suppose the Product table has columns ProductId, Price, and Version:

~~~sql
UPDATE dbo.Product
SET Price = @newPrice,
    Version = Version + 1
WHERE ProductId = @productId
  AND Version = @versionRead;
~~~

The application checks the affected row count immediately after the UPDATE:

- If exactly one row was updated, the version still matched at the time of update; the operation can proceed to COMMIT.
- If zero rows were updated, the record may have been deleted or the version changed. The application must reload the data, report a conflict, or retry the entire operation.

Full example in T-SQL:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.Product
SET Price = @newPrice,
    Version = Version + 1
WHERE ProductId = @productId
  AND Version = @versionRead;

IF @@ROWCOUNT = 0
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Product was changed by another transaction.', 1;
END;

COMMIT TRANSACTION;
~~~

The version condition creates a database-level compare-and-swap operation: modify the row only if it still carries the version the application read. Incrementing Version must be in the same UPDATE statement so two concurrent transactions cannot both succeed against an old version.

In practice, distinguish the case where ProductId is not found from the case where the version mismatches if the application needs different error messages. If using SQL Server `rowversion`, that column is a binary value automatically updated by the database; the application compares the read value rather than incrementing an integer itself.

Version checking is especially useful when:

- Multiple users edit the same record or document concurrently.
- A request reads data, processes outside the database, and only then sends an update command.
- You do not want to hold locks for the entire time a user keeps an edit screen open.
- You need to return a "data has changed, please reload" message instead of silently overwriting.

A version column protects the rows that are checked. It does not automatically protect business rules spanning multiple rows or multiple tables.

### 5.2. Validation Using an Atomic Update Condition

If the business rule can be expressed directly in the UPDATE statement, place the condition directly in the statement so the database checks it at the same time as the write.

Example of deducting inventory while preventing negative quantity:

~~~sql
UPDATE dbo.Inventory
SET Quantity = Quantity - @requested
WHERE ProductId = @productId
  AND Quantity >= @requested;
~~~

After the statement, the application checks the affected row count:

- One row updated: the sufficient-stock condition was true at the moment the database performed the operation.
- Zero rows updated: the product does not exist or the current quantity is insufficient.

This statement is better than SELECTing the quantity, computing the new value in the application, and then UPDATEing with an absolute number, because the condition and subtraction are executed as a single database operation. However, if the business rule also depends on multiple tables or multiple rows, additional concurrency rules must be defined.

## 6. Write Skew: A Stable Snapshot Can Still Violate Business Rules

Snapshot isolation typically prevents dirty reads and provides a stable view. It does not automatically guarantee that all concurrently executing transactions are equivalent to a single serial order.

Consider the rule: an on-call shift must always have at least one doctor on call. Initially, two doctors A and B are both on call.

~~~text
Initial state:
Doctor A: on_call = TRUE
Doctor B: on_call = TRUE

T1 (processes Doctor A)           T2 (processes Doctor B)
-----------------------           -----------------------
Reads snapshot: 2 doctors on call Reads snapshot: 2 doctors on call
Decides A can go off call         Decides B can go off call
UPDATE A = FALSE                  UPDATE B = FALSE
COMMIT                            COMMIT

Result:
Doctor A: on_call = FALSE
Doctor B: on_call = FALSE
Number of doctors on call = 0
~~~

T1 and T2 modify two different rows. Because their write sets do not overlap, same-row write conflict detection may not detect the issue. Each transaction sees two doctors on call in its snapshot and concludes that letting one go off call is valid.

This is write skew: transactions read data related to the same invariant but write to different rows. When both commit, the overall state violates the invariant.

Similar examples:

- A shift scheduling system must always have at least one employee on duty.
- The combined credit limit across multiple accounts must not exceed a cap.
- The number of booked seats must not exceed capacity.
- A patient must not have two appointments in overlapping time slots, even if two requests write to two different tables or rows.
- A resource group must always have at least one active member.

Therefore, distinguish two types of conflicts:

| Type | Example | Typical handling |
|---|---|---|
| Write-write conflict | Two transactions modify the same ProductId | Snapshot isolation can detect and abort one transaction |
| Write skew | Two transactions modify different DoctorIds but jointly violate the minimum-one-on-call rule | Protect the invariant using SERIALIZABLE, locks/guard row, suitable constraints, or atomic update design |

Do not use "no write conflict error occurred" as proof that business rules are still preserved.

## 7. Ways to Protect Multi-Row Invariants

### 7.1. Use SERIALIZABLE When Serial Order Is Required

The SERIALIZABLE isolation level requires the outcome of concurrent transactions to be equivalent to a valid serial execution order. The DBMS may use range locks, predicate locking, or conflict detection mechanisms to prevent transactions from both committing if they would produce a non-serializable outcome.

Conceptual example:

~~~sql
-- Illustrative syntax based on SQL Server
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT DoctorId
FROM dbo.Doctor
WHERE OnCall = 1;

-- Check the rule and update the on-call doctor in the same transaction.

COMMIT TRANSACTION;
~~~

Specific implementations depend on the DBMS:

- SQL Server SERIALIZABLE may use key-range locks to protect the entire queried data range.
- PostgreSQL SERIALIZABLE uses Serializable Snapshot Isolation (SSI) to detect dangerous dependency structures; a transaction may be aborted with a serialization failure and need to be retried.
- MySQL InnoDB SERIALIZABLE changes reading and locking behavior compared to normal consistent reads; behavior also depends on transaction type and configuration.
- Oracle SERIALIZABLE provides transaction-level read consistency and can raise an error when a transaction cannot proceed under serializable rules.

SERIALIZABLE can increase blocking, transaction aborts, or processing overhead. Use it only for scopes that truly need strong invariants, then measure under representative concurrent load.

### 7.2. Use a Guard Row

If multiple transactions need to change the same aggregate rule, you can create a row representing that resource or business group. Every transaction must lock this row before reading and updating member rows.

For example, a Shift row has ShiftId and shift status information. Operations that change on-call staff in the same shift all lock the corresponding Shift row before checking the remaining on-call count.

On DBMSs supporting SELECT FOR UPDATE:

~~~sql
BEGIN;

SELECT ShiftId
FROM Shift
WHERE ShiftId = :shift_id
FOR UPDATE;

-- Read the list of on-call doctors, check the invariant,
-- then update the doctor going off call.

COMMIT;
~~~

In SQL Server, you can use an appropriate locking mechanism such as UPDLOCK on the guard row, combined with transactions and range conditions when needed. Syntax and protection level must be verified against the execution plan, indexes, and isolation level.

A guard row creates an explicit serialization point for transactions in the same group. In return, operations on the same group must pass through that row sequentially. If the guard lock is too coarse, throughput can drop; if the wrong scope is locked, write skew can still occur.

### 7.3. Use Constraints When the Rule Can Be Expressed in the Database

Constraints are an important layer of protection because every write path must obey them, including other applications or batch jobs.

For example:

- UNIQUE ensures key values are not duplicated.
- CHECK enforces a single-row condition, such as `Quantity >= 0`.
- FOREIGN KEY ensures valid referential relationships.
- PostgreSQL exclusion constraints can protect certain non-overlapping rules over data ranges.

Single-row constraints generally cannot express aggregate rules such as "at least one doctor in the group must be on call." In such cases, use an appropriate table/aggregate design, guard row, trigger with proper concurrency handling, or SERIALIZABLE. Do not simply write a COUNT query and assume the constraint is protected; two transactions can still read the same stale result.

### 7.4. Turn the Rule into an Atomic Update

Some invariants can be modeled with an aggregate row containing a counter or balance. Instead of having every transaction read multiple rows and recompute, the application updates a single aggregate row using an atomic condition.

For example, if bookings must be capped at a maximum of 100 seats:

~~~sql
UPDATE dbo.EventCapacity
SET Reserved = Reserved + @requested
WHERE EventId = @eventId
  AND Reserved + @requested <= Capacity;
~~~

The application confirms the reservation only if one row is updated. Transactions for the same event contend on a single aggregate row, allowing the database to coordinate updates. Ensure the aggregate data stays consistent with reservation records and handle failures occurring between steps.

## 8. Snapshot Isolation and Optimistic Concurrency Control

Snapshot isolation and optimistic concurrency control (OCC) are related but are not the same concept.

**Snapshot isolation** describes the read semantics and conflict handling of an isolation level: a transaction reads a consistent snapshot and the DBMS handles conflicting updates according to its rules.

**OCC** is an optimistic way of structuring concurrency control. A classic OCC model has three phases:

1. **Read phase:** the transaction reads data and computes in a private workspace.
2. **Validation phase:** checks whether data or conditions the transaction relies on conflict with committed transactions.
3. **Write phase:** if validation succeeds, changes are written and committed; if it fails, the transaction is aborted or retried.

~~~text
             +------------------+
             |   Read phase     |
             | Read & compute   |
             +--------+---------+
                      |
                      v
             +------------------+
             | Validation phase |
             | Check conflicts  |
             +--------+---------+
                      |
              +-------+-------+
              |               |
            Valid          Conflict
              |               |
              v               v
      +---------------+   +----------------+
      | Write/COMMIT  |   | Abort / Retry  |
      +---------------+   +----------------+
~~~

MVCC DBMSs may perform part of the check during UPDATE, during COMMIT, or via other internal mechanisms. Not every system maintains a full read set and runs the exact three phases of the textbook OCC model.

From an application design perspective, optimistic thinking is very useful: allow multiple requests to read the same data, but check versions, conditions, or invariants when writing. When a conflict occurs, handle it explicitly rather than silently overwriting.

## 9. Differences Across Popular DBMSs

Do not assume identical isolation level names across products guarantee the same internal semantics.

| DBMS | Snapshot read and change validation |
|---|---|
| SQL Server | READ_COMMITTED_SNAPSHOT provides statement-level snapshots under READ COMMITTED; SNAPSHOT provides transaction-level snapshots when the database enables ALLOW_SNAPSHOT_ISOLATION. Updating a row modified by another transaction after the snapshot can cause an update conflict, commonly identified by error 3960. |
| PostgreSQL | READ COMMITTED uses statement-level snapshots; REPEATABLE READ keeps a transaction-level snapshot and can raise a serialization failure when two transactions concurrently update the same row. SERIALIZABLE adds SSI to detect dangerous dependencies, including write skew scenarios. |
| MySQL InnoDB | Consistent reads use MVCC; READ COMMITTED creates a new snapshot for each consistent read, while REPEATABLE READ keeps the snapshot for the transaction's consistent reads. Locking reads such as FOR UPDATE have current-read and locking semantics; be careful when mixing both read types. |
| Oracle | READ COMMITTED provides statement-level read consistency; SERIALIZABLE provides a consistent transaction-level snapshot. If a transaction cannot continue under serializable rules, Oracle may raise ORA-08177. |

Some common error codes help applications identify conflicts:

- SQL Server SNAPSHOT: error 3960 when updating a row changed since the snapshot began.
- PostgreSQL: SQLSTATE 40001 for serialization failure; retries must be handled at the proper transaction scope.
- Oracle SERIALIZABLE: ORA-08177 when unable to serialize access.
- MySQL InnoDB: deadlock or lock wait timeout may require rollback and retry; distinguish lock errors from business errors.

Error codes, trigger conditions, and transaction state after an error must be verified against the documentation for the running DBMS version. Do not write a generic retry handler based solely on the isolation level name.

## 10. Conflict Handling Workflow in the Application

When a transaction fails during validation, the application needs to decide whether to retry or ask the user to resolve it.

A typical workflow:

1. Start a transaction with the chosen isolation level.
2. Read data from the snapshot and record the necessary version or business conditions.
3. Compute the changes.
4. Execute a conditional UPDATE or let the DBMS check for conflicts.
5. If update and commit succeed, return success.
6. If a conflict is detected, roll back the entire transaction.
7. If the error is retryable, start a new transaction, read a fresh snapshot, and recompute.

**You must re-read and recompute on a fresh snapshot.** Do not take results computed from an old snapshot and resend the write command, because the input data may have changed.

For example, when two users edit product details concurrently:

- User A reads Version 5 and edits Price.
- User B also reads Version 5 and edits Description.
- A updates successfully; Version becomes 6.
- B sends an UPDATE with condition `Version = 5`; zero rows are updated.
- The application reloads Version 6, compares the changed fields, and decides whether it can auto-merge or needs the user to choose.

If two users edit two independent fields, the application can implement a merge policy. If both edit the same field, it usually needs to report a conflict to avoid data loss.

### 10.1. Retries Must Be Bounded

Do not retry indefinitely. A practical policy needs:

- Retry only recognized transient conflict errors.
- Limit the number of attempts.
- Use exponential backoff and jitter when many requests contend concurrently.
- Create a new transaction and re-read data on each retry.
- Ensure the operation is safe to retry, especially for payments, sending emails, calling APIs, or emitting events.
- Perform external side effects only after commit, or use an outbox/idempotency key for reliable coordination.

If a transaction has already sent an email or called a payment service and then hits a commit error, retrying the entire transaction can produce duplicate side effects. Processing outside the database requires its own idempotency design.

## 11. Long Transactions and Old Version Retention Cost

Snapshot reads allow readers to avoid waiting for writers in many cases, but overly long read transactions can increase version retention overhead.

The DBMS can only reclaim old versions when no snapshot still needs to read them. Consequently:

- SQL Server may grow the version store in tempdb, or the Persistent Version Store when using Accelerated Database Recovery.
- PostgreSQL may keep old tuples longer and slow down VACUUM space reclamation.
- MySQL InnoDB may retain undo history longer and increase purge pressure.
- Oracle depends on undo retention and consistent read demand; insufficient undo can cause consistent read errors.

Ways to reduce impact:

- Keep transactions short and do not wait on users or external services inside a transaction.
- Paginate and read in chunks when business logic allows.
- Monitor longest transaction age, version/undo space usage, and cleanup metrics.
- Do not open a snapshot transaction just to hold a user screen open for minutes or hours; use an application-level version token when you need to detect data changes.

The longer the snapshot, the more history the DBMS must retain to reconstruct old views. This is a cost to account for when choosing transaction-level snapshots.

## 12. Choosing Validation by Requirement Type

| Requirement | Suitable approach to consider | Notes |
|---|---|---|
| User edits a single record | Version or rowversion column and conditional UPDATE | Detects records changed since the form was loaded |
| Non-negative inventory deduction | Atomic UPDATE with `Quantity >= amount to deduct` | Avoids reading then writing back an absolute value |
| Updating multiple independent rows | Snapshot isolation and write conflict handling | Requires whole-transaction retry design |
| Protecting multi-row rules | SERIALIZABLE, guard row, range locks, or suitable constraints | Prevents write skew |
| Reporting reads needing stable data | Transaction-level snapshot or corresponding read consistency mechanism | Monitor snapshot lifetime and version retention cost |
| Concurrent document editing by multiple users | Optimistic version check and merge/conflict policy | Do not overwrite newer changes from others |

No single isolation level solves every requirement best. Identify what data is read, what data is written, which invariants must hold, and which types of conflicts the application can tolerate.

## 13. Principles to Remember

- Snapshot reads give a transaction a consistent view of committed data at a specific point in time.
- Snapshots can be statement-level or transaction-level; READ COMMITTED and SNAPSHOT/REPEATABLE READ are not identical across DBMSs.
- MVCC reduces many cases where readers must wait for writers, but write operations still require coordination and can conflict.
- When data changes after a snapshot, the transaction must be validated before writing computed results.
- A version column and conditional UPDATE are common ways to detect stale updates at the row level.
- Snapshot isolation can detect write-write conflicts on the same row, but can still let write skew slip through across different rows.
- SERIALIZABLE, guard rows, range locks, and suitable constraints help protect multi-row invariants.
- When serialization or optimistic validation fails, roll back and recompute on a fresh snapshot.
- Long-lived snapshot transactions increase old version retention time and database cleanup overhead.

The snapshot read model enables transactions to work with consistent data while the system continues serving concurrent operations. Change validation is the bridge between that stable view and the database state at write time, helping applications detect conflicts and protect business rules.
