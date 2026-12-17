# Physical Deletion, Soft Delete Markers, and Query Impacts

A customer requests to close their account. An application can delete the row from the table immediately, or mark the account as deleted to hide it from normal screens and retain it for a period. These two choices create very different behaviors for queries, indexes, foreign keys, recovery, storage size, and retention policies.

In databases, three concepts must be distinguished:

- **Soft delete (marking as deleted):** updating an attribute such as **deleted_at** or **is_deleted**; the row still exists and can be queried if not filtered out.
- **SQL-level hard delete:** using the **DELETE** command to remove the row from the logical results of new transactions. The DBMS may still retain old row versions or space for MVCC and space reuse.
- **Physical erasure on storage media:** making data unrecoverable from devices, copies, or encryption keys. A **DELETE** statement does not guarantee this on its own.

This lesson belongs to the **Data Lifecycle** chapter of the **DATABASE_FUNDAMENTALS** module, connecting knowledge of tables, SQL, indexes, keys and constraints, transactions, storage, and DBMS operations. Examples use PostgreSQL; physical data reclamation mechanisms vary across database management systems and storage layers.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish soft delete, SQL-level hard delete, and erasing data from storage media.
2. Design deletion marker columns and write queries retrieving only active rows.
3. Analyze the impact of soft delete on indexes, unique keys, foreign keys, and aggregate queries.
4. Explain why DELETE in a DBMS may not immediately free bytes.
5. Describe the roles of MVCC, dead tuples, VACUUM, and tombstones.
6. Choose when to delete, restore, or purge data according to business and retention requirements.
7. Execute batched purges to control locks, WAL, replica load, and transaction duration.
8. Identify all data copies that must be accounted for when complete deletion is requested.

## 2. Three Concepts Often Lumped Together as "Delete"

| Concept | Typical Action | Does the row remain in the DBMS? | Are bytes immediately erased from the device? |
|---|---|---|---|
| Soft delete | UPDATE ... SET deleted_at = ... | Yes | No |
| SQL-level hard delete | DELETE FROM ... | No longer visible to new transactions after commit | Not necessarily |
| Physical erasure | Storage or encryption-key erasure/reclamation procedure | Inaccessible per deletion goal | Must be verified by platform and copies |

In much application documentation, "hard delete" only means deleting rows via a SQL DELETE statement. That term is **not synonymous** with overwriting every byte on SSDs, WAL, backups, and replicas.

### 2.1. High-Level Lifecycle

```mermaid
flowchart TD
    A["Active row"] --> B{"Deletion policy"}
    B -->|"Keep recovery option"| C["Soft delete: update deleted_at"]
    B -->|"Retention expired"| D["DELETE in DBMS"]
    C --> E["Hidden from default queries"]
    E --> F{"Restore or retention expired?"}
    F -->|"Restore"| G["Set deleted_at = NULL"]
    F -->|"Purge"| D
    D --> H["DBMS cleanup / VACUUM / compaction"]
    H --> I["Space reusable"]
    I --> J["Manage backups, replicas, and storage lifecycle"]
```

Soft delete is usually a reversible business state. Hard delete removes rows from active logical data. Physical erasure is a broader process that must account for copies and storage mechanisms.

## 3. Soft Delete

### 3.1. Data Model

A common approach is adding a deletion timestamp column:

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    display_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,
    deleted_by BIGINT
);
```

- **deleted_at IS NULL:** row is active.
- **deleted_at IS NOT NULL:** row has been marked as deleted.
- **deleted_by** can store the actor's identifier if the business needs auditing; access to this field should be restricted.

Using TIMESTAMPTZ records the timestamp with a clear timezone. Compared to a boolean is_deleted column, a timestamp also tells when the deletion marker was set and supports retention policies. Simpler systems might only need a boolean; the choice depends on audit and query needs.

### 3.2. Marking as Deleted

```sql
UPDATE app_users
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = 9001
WHERE user_id = 42
  AND deleted_at IS NULL
RETURNING user_id, deleted_at;
```

The condition deleted_at IS NULL makes the operation conditional: it only transitions active rows. RETURNING lets the application know whether any row was actually updated.

If no row is returned, either the row does not exist or it was already marked deleted earlier. The application must decide how to respond according to the API contract.

### 3.3. Restoring

Soft delete can be reversed by clearing the deletion marker:

```sql
UPDATE app_users
SET deleted_at = NULL,
    deleted_by = NULL
WHERE user_id = 42
  AND deleted_at IS NOT NULL
RETURNING user_id;
```

Restoring does not always succeed. While the row was marked deleted, another user might have registered with the same email or business key. If there is a unique constraint applying only to active rows, restoring can violate uniqueness. The application must handle conflicts rather than automatically overwriting new data.

### 3.4. Default Queries Must Filter Out Deleted Rows

```sql
SELECT user_id, email, display_name
FROM app_users
WHERE deleted_at IS NULL;
```

Every business query must explicitly decide whether to include deleted rows. If the predicate is forgotten, soft-deleted rows still appear in:

- Lists and search pages.
- JOINs with other tables.
- COUNT, SUM, and reports.
- Export APIs or data syncs.
- Background jobs and dashboards.

One way to reduce repetitive mistakes is creating a view for the active row set:

```sql
CREATE VIEW active_users AS
SELECT user_id, email, display_name, created_at
FROM app_users
WHERE deleted_at IS NULL;
```

Views help standardize default queries, though they do not replace access controls and testing. Queries needing historical data must still access the base table with explicit conditions.

## 4. Impact of Soft Delete on Indexes and Queries

Soft delete keeps rows in the table. Therefore, even though default queries do not return deleted rows, old data still occupies heap pages and can affect caches, statistics, and storage size.

### 4.1. Partial Index for Active Rows

If most queries work only with non-deleted rows, PostgreSQL can use a partial index:

```sql
CREATE INDEX app_users_active_email_idx
ON app_users (lower(email))
WHERE deleted_at IS NULL;
```

Queries need a matching predicate:

```sql
SELECT user_id, email
FROM app_users
WHERE deleted_at IS NULL
  AND lower(email) = lower($1);
```

A partial index stores entries only for rows matching the predicate, which can be smaller than a full-table index. The planner can use the index only when it can deduce that the query condition implies the index predicate. Verify with EXPLAIN (ANALYZE, BUFFERS) instead of assuming the index will definitely be chosen.

### 4.2. Soft Delete Is Still an UPDATE

When updating deleted_at, PostgreSQL creates a new tuple version under MVCC. If an index has the predicate WHERE deleted_at IS NULL, the row leaves the partial index's entry set. The DBMS must maintain index membership.

Changing deleted_at can also affect HOT update eligibility if that column is referenced by an index key, INCLUDE clause, or predicate. Therefore, soft delete is not free with respect to indexes.

### 4.3. Full-Table Index vs. Partial Index

| Indexing Approach | Benefit | Trade-off |
|---|---|---|
| Full-row index | Supports queries on both active and deleted rows | Stores entries even for rows excluded from default queries |
| Partial index WHERE deleted_at IS NULL | Smaller when only part of rows are active; focused on main workload | Historical queries are not served by this index; soft delete/restore must add or remove entries |

Do not create both indexes unless the workload requires it. Measure active-row ratio, query types, storage size, and write cost.

### 4.4. Unique Constraints and Reused Emails

A standard unique constraint on email still counts soft-deleted rows:

```sql
ALTER TABLE app_users
ADD CONSTRAINT app_users_email_uq UNIQUE (email);
```

If a user is soft-deleted, that email remains in the unique index; a new account cannot reuse the email.

If business rules allow reusing an email after deletion, it can be replaced with a partial unique index:

```sql
CREATE UNIQUE INDEX app_users_active_email_uq
ON app_users (lower(email))
WHERE deleted_at IS NULL;
```

A partial unique index enforces uniqueness only among active rows. When restoring an old account, if another active account is already using the same email, the restore will fail. Business rules must define whether to change the email, reject the restore, or merge accounts.

A partial unique index does not satisfy every foreign key requirement; a column set referenced by a foreign key must normally be a PRIMARY KEY or a suitable UNIQUE constraint over the full key set.

## 5. Foreign Keys and Cascading Deletions

Soft delete is an UPDATE, so it does not trigger foreign key ON DELETE CASCADE behavior. The parent row still exists in the DBMS; child rows can still reference it.

Example:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES app_users(user_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

When marking app_users.user_id = 42 as deleted:

- The foreign key remains valid because the parent row still exists.
- Past orders still reference that user.
- JOIN queries may hide those orders if the query filters app_users.deleted_at IS NULL.
- ON DELETE CASCADE does not run automatically because no DELETE command ran on the parent row.

If the business requires hiding child data as well, explicitly define:

1. Hide only the parent entity and keep order history viewable?
2. Mark child rows as deleted in the same transaction?
3. Retain orders while masking user identifying information?
4. When purging the parent, delete children or retain them per retention policy?

Do not automatically soft delete all child tables without defining business semantics and audit requirements.

## 6. Deleting Rows with DELETE (SQL-Level Hard Delete)

### 6.1. The DELETE Statement

```sql
DELETE FROM app_users
WHERE user_id = 42
RETURNING user_id;
```

After the transaction commits, the row no longer appears in normal queries of new transactions. The DBMS must also handle related constraints, triggers, indexes, and foreign keys.

DELETE can:

- Be rejected if the row is referenced by a foreign key that disallows deletion.
- Delete child rows if the foreign key declares ON DELETE CASCADE.
- Fire BEFORE DELETE or AFTER DELETE triggers.
- Write WAL and generate cleanup work.
- Wait on locks or be blocked by another transaction.

### 6.2. DELETE Does Not Mean Bytes Are Immediately Overwritten

In PostgreSQL, MVCC allows running transactions to see older snapshots. On DELETE, a tuple is marked as deleted by the transaction; older snapshots may still need the previous version.

Only after no snapshot needs the old version can VACUUM clean up the dead tuple and its corresponding index entries. Reclaimed space is usually reusable within the relation; file size on the filesystem does not necessarily shrink immediately.

Other DBMSs have different storage and reclamation mechanisms, but avoid equating "DELETE returned success" with "all byte copies have been erased everywhere."

### 6.3. DELETE, TRUNCATE, and DROP

| Statement | Scope | Meaning |
|---|---|---|
| DELETE | Rows matching condition | Deletes rows by predicate; can remove part or all of the rows |
| TRUNCATE | All rows in the table | Quickly removes all table contents via DBMS-specific mechanism; has restrictions on locks, foreign keys, and triggers |
| DROP TABLE | Entire table object | Removes both the table definition and its data |

Do not use TRUNCATE instead of DELETE if row-level filtering, per-row delete triggers, or specific cascade behavior is needed. DROP TABLE also removes the schema object and can break dependent applications.

## 7. MVCC, Dead Tuples, and VACUUM in PostgreSQL

### 7.1. Why Keep Old Versions?

PostgreSQL uses MVCC (Multi-Version Concurrency Control). Each transaction sees row versions consistent with its snapshot. When one transaction deletes or updates a row, the old version may still be needed by another transaction that started earlier.

```mermaid
sequenceDiagram
    participant T1 as Transaction A (REPEATABLE READ)
    participant T2 as Transaction B
    participant DB as PostgreSQL
    T1->>DB: BEGIN ISOLATION LEVEL REPEATABLE READ
    T2->>DB: DELETE row X
    T2->>DB: COMMIT
    T1->>DB: SELECT row X under old snapshot
    DB-->>T1: Can still see old version
    T1->>DB: COMMIT
    Note over DB: VACUUM can clean up versions no longer needed
```

In the diagram, Transaction A uses REPEATABLE READ and retains its transaction snapshot. Under READ COMMITTED, PostgreSQL takes a new snapshot for each statement; a SELECT running after B commits will normally no longer see the deleted row.

### 7.2. Dead Tuples

A row version no longer needed by any snapshot can become a dead tuple. It continues occupying space in heap pages until cleaned up.

Dead tuples can cause:

- Heap scans needing to read more pages.
- Stale index entries remaining until cleanup.
- Buffer cache holding more pages.
- Relation size growing under continuous update/delete workloads.

### 7.3. Regular VACUUM

Regular VACUUM cleans up unneeded versions and makes space reusable inside the relation. It also helps update the visibility map and maintain transaction ID safety.

```sql
VACUUM (ANALYZE) app_users;
```

Regular VACUUM does not rewrite the whole table to return most space to the filesystem. It typically enables the DBMS to reuse free space on pages for new data.

VACUUM is a standalone maintenance command and cannot run inside a normal transaction block.

### 7.4. VACUUM FULL

VACUUM FULL rewrites the table to compact the relation and can return space to the operating system. It requires a strong lock (ACCESS EXCLUSIVE in PostgreSQL) and sufficient temporary disk space for the rewrite.

Do not reflexively run VACUUM FULL after every DELETE batch. Evaluate bloat levels, lock duration, free disk space, backups, and service impact.

### 7.5. Long-Running Transactions Can Delay Cleanup

Transactions holding old snapshots can prevent VACUUM from removing certain versions. Therefore, monitor xact_start, idle in transaction states, replication slots, and other factors holding back xmin when investigating sustained dead tuple growth.

## 8. Tombstones in Distributed Storage Systems

Some NoSQL databases or LSM-tree-based storage engines do not immediately remove all old records from data files. Instead, the system writes a **tombstone** (deletion marker) to indicate that the key has been deleted.

Tombstones serve to:

- Shadow older values when reading across multiple storage layers.
- Inform the system that older versions are no longer valid.
- Prevent deleted data from reappearing during merge/compaction or replica synchronization.

During compaction, tombstones and older versions can be removed once the system determines no replica or storage layer still needs them. If tombstones are purged too early, a stale replica can cause deleted data to "resurrect" during synchronization.

A tombstone is not synonymous with soft delete using a deleted_at column in a relational table. It is an internal engine mechanism for maintaining correctness when data is distributed across multiple files, storage levels, or replicas.

## 9. Queries, Indexes, and Statistics After Deletion

### 9.1. Soft Delete Changes the Definition of "Total Rows"

The following two queries answer two different questions:

```sql
-- Total active rows
SELECT COUNT(*)
FROM app_users
WHERE deleted_at IS NULL;

-- Total stored rows, including rows marked deleted
SELECT COUNT(*)
FROM app_users;
```

If dashboards, reports, and APIs use different definitions, metrics will disagree. Define clearly which metrics count active rows, deleted rows, and historical totals.

### 9.2. Indexes for Active Queries

Example orders table with soft delete:

```sql
CREATE INDEX orders_active_user_created_idx
ON orders (user_id, created_at DESC)
WHERE deleted_at IS NULL;
```

Queries require the matching predicate:

```sql
SELECT order_id, created_at
FROM orders
WHERE user_id = $1
  AND deleted_at IS NULL
ORDER BY created_at DESC
LIMIT 50;
```

The index helps locate active orders by user and time. If most rows remain active, a partial index may not be much smaller; if deleted rows make up the majority, an active index can save considerable index and cache space.

### 9.3. Statistics After Purge

After deleting a large number of rows, the planner may need updated statistics to estimate selectivity and choose appropriate plans:

```sql
ANALYZE app_users;
```

VACUUM and ANALYZE have different purposes: VACUUM handles unneeded tuple versions and space reuse; ANALYZE gathers statistics for the query planner. They can be combined as VACUUM (ANALYZE) when appropriate.

### 9.4. Inspecting Query Plans

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT user_id, email
FROM app_users
WHERE deleted_at IS NULL
  AND lower(email) = lower('an@example.test');
```

Observe scan type, estimated vs. actual rows, buffer hits/reads, and execution time. Results depend on statistics, cache, active-row ratio, and table size; no single scan type is always optimal.

## 10. Batched Data Purging

When retention expires, deleting millions of rows in a single large transaction can generate heavy WAL, hold locks for a long time, slow replicas, and stress VACUUM. Splitting into small batches is usually easier to control.

### 10.1. Selecting Batches by Primary Key

PostgreSQL example deleting up to 1,000 old events per batch:

```sql
WITH batch AS (
    SELECT event_id
    FROM audit_events
    WHERE created_at < $1
    ORDER BY created_at, event_id
    LIMIT 1000
)
DELETE FROM audit_events AS e
USING batch AS b
WHERE e.event_id = b.event_id
RETURNING e.event_id;
```

The application can loop this statement in separate transactions, committing after each batch and stopping when no rows are returned. Use a stable primary key to identify the batch; do not hold a single transaction open across the entire purge.

A suitable index on the filter/sort columns, such as (created_at, event_id), can assist batch selection. Weigh the maintenance cost of that index and verify with EXPLAIN.

### 10.2. Pacing the Purge

Monitor during execution:

- Duration per batch and number of rows deleted.
- WAL generation and replication lag.
- Lock waits, deadlocks, and application query latency.
- Dead tuples and autovacuum activity.
- Free disk space and storage I/O.

If the system is under heavy load, reduce batch size or pause between batches. Do not assume larger batches are always faster; large batches increase lock duration and WAL volume per transaction.

### 10.3. Partition-Based Purging

For very large historical tables partitioned by time, expiring a data range can be handled by detaching/dropping a partition instead of row-by-row DELETE. This can be faster because it removes the entire relation/partition, but check:

- Does the partition align with retention boundaries?
- Are foreign keys, dependencies, triggers, and queries affected?
- Is archiving needed before dropping?
- Do backups and replicas have separate retention policies?

Dropping a partition is a structural data operation and does not automatically remove any previously created backups or snapshots.

## 11. Deletion in Systems with Backups and Replicas

Deleting on the primary does not mean the data disappears instantly from every copy:

- Replicas may not have replayed the change yet due to replication lag.
- WAL archives may still hold recovery data from before deletion.
- Old physical backups or logical dumps still contain the rows.
- Volume snapshots may preserve pre-purge state.
- Application caches, search indexes, data warehouses, or object storage may still hold copies.
- Logs and audits may contain deleted values.

A deletion process must define the **deletion scope**: hide only in the application, delete from primary, delete from replicas, expire backups per retention, or achieve non-recoverable erasure per organizational policy.

Do not arbitrarily delete backups/WAL as they may be needed for PITR, incident recovery, and retention requirements. Coordinate retention policies, backup schedules, archives, and recoverability.

## 12. Data Deletion and Information Protection Requirements

Soft delete is useful for recovering from accidental deletion, auditing, or pending-purge workflows. However, marking a row deleted **does not mean personal data has been removed from the system**. Rows still exist in tables, indexes, backups, and potentially integrated systems.

When sensitive data must be deleted:

1. Identify which data needs to be deleted or hidden, and which retention basis applies.
2. Locate copies across tables, child tables, indexes, caches, logs, exports, replicas, and analytical stores.
3. Determine whether any subset must be retained for accounting, auditing, or contractual/legal obligations.
4. If history must be kept, consider reducing identifiers or pseudonymizing according to an appropriate design.
5. Purge primary records using safe transactions/batches.
6. Allow old backups to expire per policy or use cryptographic key erasure where architecture permits.
7. Test restore procedures and prevent deleted data from being reloaded from old copies.

Recording an audit does not mean keeping all sensitive content. You may retain only the event ID, timestamp, actor, and outcome under data minimization principles.

### 12.1. Physical Erasure on SSDs and Cloud Storage

SQL DELETE, VACUUM, or overwriting files does not guarantee all physical copies are erased. SSDs use wear leveling, over-provisioning, and flash management; cloud storage may maintain provider-managed snapshots, replicas, or backup tiers.

Depending on the platform, secure reclamation workflows may rely on provider-supported secure erase, crypto-erasure (destroying encryption keys when every copy is encrypted under that key), or verified storage lifecycle policies. Rely on platform documentation and control evidence rather than inferring erasure from a successful SQL DELETE.

## 13. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Forgetting deleted_at IS NULL | Deleted rows still appear in results | Active views, repository helpers, and query tests |
| Using table-wide unique despite wanting email reuse | Cannot create new accounts after soft delete | Define rules and consider a partial unique index |
| Restoring without handling key collisions | Restore fails or causes business conflicts | Check uniqueness and define restore workflows |
| Assuming soft delete triggers ON DELETE CASCADE | Child rows still remain | Define separate logical cascade rules |
| Thinking DELETE overwrites bytes immediately | Misjudges retention and recoverability | Distinguish SQL delete, vacuum, backups, and physical erasure |
| Deleting millions of rows in one transaction | Heavy WAL, long locks, replica lag, bloat | Purge by batch or partition |
| Ignoring backups and replicas | Data persists in old copies | Inventory and apply retention across all copies |
| Keeping soft-deleted rows forever | Tables and indexes grow unbounded | Have purge/archive policies and monitor size |
| Removing tombstones too early in distributed systems | Old values can reappear | Follow storage engine compaction/replica rules |

## 14. Applied Exercises

### Exercise 1. Choosing a Deletion Strategy

An application lets users cancel their accounts with a 30-day recovery window, after which operational data must be purged per policy.

Propose a lifecycle covering soft delete, recovery window, and hard delete. List the copies that need checking.

### Exercise 2. Unique Email

The users table has a unique constraint on email. An account is soft-deleted, and later another person wants to register with the same email.

Why can INSERT still be rejected? Write a partial unique index for active rows' emails and state the risk when restoring the old account.

### Exercise 3. Foreign Keys

A user is soft-deleted, yet orders still reference that user.

Why does ON DELETE CASCADE not run? State two valid policies for handling orders and users in queries.

### Exercise 4. MVCC and VACUUM

After deleting 40% of rows, the table file size remains nearly unchanged.

Explain the roles of dead tuples, old snapshots, and regular VACUUM. When might VACUUM FULL be considered?

### Exercise 5. Batched Purge

An audit table has 20 million expired rows. Why split into batches? Write a PostgreSQL query deleting up to 1,000 rows by primary key and explain why each batch should commit separately.

### Exercise 6. Tombstones and Stale Copies

A distributed storage system writes a tombstone when deleting a key. Why shouldn't the tombstone be removed as soon as one node receives it? What can happen if an old replica resynchronizes?

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** Set deleted_at on user request; default queries select only active rows. Within 30 days, restore is allowed after checking uniqueness and related statuses. After expiration, purge rows by batch or partition while handling child tables, indexes, replicas, backups, caches, exports, and search/data warehouses per policy.

**Exercise 2.** A standard unique constraint still sees the email of the soft-deleted row, so INSERT is rejected. You can use:

```sql
CREATE UNIQUE INDEX users_active_email_uq
ON users (lower(email))
WHERE deleted_at IS NULL;
```

If a new account has already claimed that email, restoring the old account will violate the partial unique index. The application must reject the restore, change the email, or handle account merging per business rules.

**Exercise 3.** Soft delete is an UPDATE and therefore does not trigger ON DELETE CASCADE. You can retain historical orders and display them with a deleted-user label, or mark orders deleted per business rules in the same transaction. JOIN queries must decide whether to filter for active users.

**Exercise 4.** PostgreSQL marks the deleted tuple version; older snapshots may still need that version. Once no snapshot needs it, VACUUM cleans up dead tuples and allows space reuse inside the relation, though it normally does not shrink the file back to the filesystem. VACUUM FULL can be considered when significant rewrite/space reclamation is needed and strong locks plus temporary disk space are acceptable.

**Exercise 5.**

```sql
WITH batch AS (
    SELECT event_id
    FROM audit_events
    WHERE created_at < $1
    ORDER BY created_at, event_id
    LIMIT 1000
)
DELETE FROM audit_events AS e
USING batch AS b
WHERE e.event_id = b.event_id
RETURNING e.event_id;
```

Small batches bound transaction duration, WAL volume, and lock duration. Committing each batch lets replicas and VACUUM make progress and allows pausing under heavy load.

**Exercise 6.** Tombstones shadow older versions across nodes/storage tiers. If deleted too early, a stale replica may send the old value back during sync and cause the data to reappear. Compact/purge tombstones only once the storage engine confirms all relevant replicas and data copies have passed the safe threshold.

</details>

## 15. Summary

- Soft delete is a business state change; rows remain, occupy space, and must be filtered out of default queries.
- SQL-level hard delete removes rows from logical data, but does not mean bytes are overwritten or all copies have vanished.
- Soft delete impacts partial indexes, uniqueness, restores, JOINs, and reports; ON DELETE CASCADE does not fire when only updating a status column.
- In PostgreSQL, MVCC keeps old versions for snapshots that need them; VACUUM cleans up dead tuples and enables page reuse. Regular VACUUM does not shrink files like VACUUM FULL.
- Some distributed systems use tombstones and compaction to prevent deleted data from resurfacing during replica sync.
- Batch or partition purging helps control WAL, locks, replication lag, and system load.
- Complete deletion must account for backups, WAL archives, replicas, snapshots, caches, logs, and integrated systems.
- Physical erasure is a storage/key management procedure and cannot be inferred solely from a SQL DELETE result.

When designing a deletion feature, define clearly whether **the row needs to be hidden, removed from the DBMS, or rendered unrecoverable from any copy**. Each goal requires different implementation, timelines, and verification evidence.
