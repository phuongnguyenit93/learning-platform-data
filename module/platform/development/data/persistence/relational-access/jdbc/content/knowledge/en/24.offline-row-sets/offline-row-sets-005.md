# Handling Changes and Conflicts When Synchronizing Data Back with CachedRowSet

## Learning Objectives

In **JDBC**, `Connection`, `PreparedStatement`, and `ResultSet` are normally used to access a relational database while the application stays connected. However, not every user action should hold a connection open continuously: a data-entry screen may load records, disconnect, let the user make edits, and **synchronize back** several minutes later. JDBC provides `javax.sql.rowset.CachedRowSet` to support this *disconnected/offline row set* model.

The hard problem is not modifying a cell in memory, but answering: **if user A edits a record offline while user B has already updated or deleted that record in the database, what must the system do when A synchronizes back?** Calling `acceptChanges()` does not automatically turn a conflict into a valid business outcome. The application must understand original data, local edits, current server data, conflict-resolution policies, and transaction boundaries during writes.

This lesson in the **Offline Row Sets** chapter focuses on tracking and synchronizing `CachedRowSet` changes using standard JDBC APIs, especially `acceptChanges(Connection)`, `SyncProviderException`, and `SyncResolver`. After this lesson, you will be able to:

- Distinguish the **original snapshot**, **local edits**, and **current database data**.
- Perform `updateRow()`, `insertRow()`, and `deleteRow()` on `CachedRowSet` without confusing them with direct writes to the DBMS.
- Call `acceptChanges(Connection)` to request synchronization, then inspect `SyncProviderException` when a conflict is detected.
- Iterate `SyncResolver.nextConflict()`, read `getStatus()`/`getConflictValue()`, and evaluate `setResolvedValue()` carefully.
- Choose between **server wins**, **conditional client wins**, **field-level merge**, or **prompting the user to decide**.
- Examine atomicity, retries, idempotency, version locking, and connection-pool impact when working offline.

## 1. What Does `CachedRowSet` Store?

`CachedRowSet` is a `RowSet` capable of holding a row/column copy of data in memory and supporting operations while **not holding a connection open for user edits**. You can create it via `RowSetProvider`, load data with a query, close the connection, and continue moving the cursor and changing column values in Java.

Three states must be distinguished:

| Term | Data | Who Owns It? | Guaranteed to Match Current Database? |
| --- | --- | --- | --- |
| **Original** | Row values when `CachedRowSet` loaded or after a valid sync | RowSet keeps original values to detect changes | **No** |
| **Local / pending** | Values modified by the application while offline | RowSet in the operating process/machine | **No** |
| **Current database** | Values currently in the database at sync time | DBMS and concurrent transactions | Represents server state; may have changed |

Example of a task row:

| Time | `id` | `title` | `status` |
| --- | ---: | --- | --- |
| RowSet loads original at 09:00 | 42 | Write documentation | OPEN |
| User A edits offline | 42 | Write documentation | DONE |
| User B updates DB at 09:05 | 42 | Write new documentation | IN_PROGRESS |
| User A syncs at 09:10 | 42 | Wants to write DONE | Server differs from original |

User A's edit may conflict with User B's change. Some providers compare original values against current database values; the exact checking policy depends on `SyncProvider`. **You cannot conclude an offline operation is safe solely because the primary key still exists.**

```mermaid
sequenceDiagram
    participant A as Client A / CachedRowSet
    participant DB as Database
    participant B as Client B
    A->>DB: execute(connection): SELECT row 42
    DB-->>A: Original = OPEN
    Note over A: Connection closes, edits status=DONE locally
    B->>DB: UPDATE row 42 (IN_PROGRESS)
    DB-->>B: COMMIT
    A->>DB: acceptChanges(connection)
    DB-->>A: Conflict if provider detects difference
    Note over A: Inspect SyncResolver, apply business policy
```

**Changes in a RowSet are not immediately saved to the DBMS.** `updateRow()` only marks/updates the row locally in preparation for synchronization. Actual writing depends on `acceptChanges(...)` and `SyncProvider`.

## 2. Lifecycle: Load, Edit, Sync, and Close Resources

A typical flow has four phases:

1. **Load snapshot:** use `DataSource.getConnection()`, set a parameterized command, and call `CachedRowSet.execute(connection)`; once the RowSet has received the data, close the loading connection.
2. **Edit offline:** move the cursor to the row, call `updateXXX(...)` then `updateRow()`; or insert/delete rows via RowSet APIs.
3. **Synchronize:** obtain a fresh connection, call `acceptChanges(connection)`; if conflicts arise, inspect `SyncProviderException` and apply a resolution policy.
4. **Finish:** verify database results, refresh data if needed, and close `CachedRowSet` and connections.

```mermaid
flowchart TD
    A["Load CachedRowSet from JDBC"] --> B["Close loading Connection"]
    B --> C["Edit rows in RowSet offline"]
    C --> D["Acquire sync Connection"]
    D --> E["CachedRowSet.acceptChanges(connection)"]
    E --> F{"Outcome?"}
    F -->|Success| G["Confirm and refresh state"]
    F -->|SyncProviderException| H["Iterate SyncResolver, inspect server"]
    H --> I{"Business policy"}
    I --> J["Discard edits / reload"]
    I --> K["Merge / conditional fix / retry"]
    G --> L["Close RowSet and resources"]
    J --> L
    K --> D
```

**Do not keep the connection open while the user is typing.** That exhausts the connection pool, prolongs transactions, and can hold unnecessary locks. The purpose of `CachedRowSet` is to retain **data** after disconnecting, not to stretch a JDBC transaction across a user's editing session.

## 3. Creating `CachedRowSet` via Standard APIs Without Depending on Concrete Implementation Classes

Use `RowSetProvider.newFactory().createCachedRowSet()` to avoid coupling directly to JDK-internal implementation classes.

Assume a test table:

```sql
CREATE TABLE tasks (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(30) NOT NULL
);

INSERT INTO tasks(id, title, status)
VALUES (42, 'Write documentation', 'OPEN');
```

DDL syntax may vary across DBMSs. The table should be created in a test environment outside the data-entry transaction.

### 3.1. Complete Example: Load, Edit, and Request Sync

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;
import javax.sql.rowset.spi.SyncProviderException;
import javax.sql.rowset.spi.SyncResolver;

public final class OfflineTaskEditor {
    private final DataSource dataSource;

    public OfflineTaskEditor(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public CachedRowSet load(long taskId) throws SQLException {
        CachedRowSet rows =
            RowSetProvider.newFactory().createCachedRowSet();
        try {
            rows.setCommand(
                "SELECT id, title, status FROM tasks WHERE id = ?"
            );
            rows.setLong(1, taskId);

            // execute(Connection) loads data into the RowSet.
            // This connection is not held during offline edits.
            try (Connection connection = dataSource.getConnection()) {
                rows.execute(connection);
            }

            // Hints so the provider can identify table and row key.
            // JDBC column positions are 1-based.
            rows.setTableName("tasks");
            rows.setKeyColumns(new int[] {1});
            return rows;
        } catch (SQLException | RuntimeException error) {
            try {
                rows.close();
            } catch (SQLException closeError) {
                error.addSuppressed(closeError);
            }
            throw error;
        }
    }

    public void markDone(CachedRowSet rows) throws SQLException {
        rows.beforeFirst();
        if (!rows.next()) {
            throw new SQLException("Task not found in snapshot");
        }

        rows.updateString("status", "DONE");
        rows.updateRow();  // Modifies local copy only.
    }

    public void synchronize(CachedRowSet rows) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            try {
                rows.acceptChanges(connection);
            } catch (SyncProviderException conflict) {
                reportConflicts(conflict);
                // Do not automatically overwrite server data.
                throw conflict;
            }
        }
    }

    private static void reportConflicts(SyncProviderException problem)
            throws SQLException {
        SyncResolver resolver = problem.getSyncResolver();
        if (resolver == null) {
            return;  // No resolver details to iterate.
        }

        int index = 0;
        while (resolver.nextConflict()) {
            int status = resolver.getStatus();
            System.err.printf(
                "rowConflict=%d, status=%s%n",
                index++, describeStatus(status)
            );
        }
    }

    private static String describeStatus(int status) {
        return switch (status) {
            case SyncResolver.UPDATE_ROW_CONFLICT -> "UPDATE";
            case SyncResolver.DELETE_ROW_CONFLICT -> "DELETE";
            case SyncResolver.INSERT_ROW_CONFLICT -> "INSERT";
            case SyncResolver.NO_ROW_CONFLICT -> "NONE";
            default -> "UNKNOWN(" + status + ")";
        };
    }
}
```

The example uses **Java 17+** for `switch` expressions. `DataSource` must be configured for the target DBMS and passed into the service from initialization. Usage:

```java
OfflineTaskEditor editor = new OfflineTaskEditor(dataSource);

try (CachedRowSet rows = editor.load(42L)) {
    editor.markDone(rows);

    // The user may pause here to work offline;
    // meanwhile, the database may have changed.
    editor.synchronize(rows);
}
```

Sync errors are propagated to the caller to display conflicts, reconcile, or run a recovery workflow. Logging with `System.err` here is illustrative only; real systems should use a controlled logger and avoid printing values containing personal data.

### 3.2. What the Example Guarantees and Does Not Guarantee

- `rows.execute(connection)` loads the copy; the loading `Connection` is closed afterward.
- `updateString()` combined with `updateRow()` modifies only the RowSet, **not the database immediately**.
- `setTableName("tasks")` and `setKeyColumns(new int[] {1})` describe the target table and key columns to the provider. With JOINs, composite keys, schema names, or complex SQL queries, **automatic update generation must be tested**; never assume the provider can synchronize arbitrary `SELECT`s.
- `acceptChanges(connection)` asks the provider to write changes to the DBMS. **How the provider uses transactions, orders updates, compares originals, and finishes the transaction depends on the contract/implementation**, so test before combining it with other DML inside the same transaction.
- When `SyncProviderException` is thrown, the example only **logs status and rethrows**, without forcing server/client victory or automatically calling `acceptChanges()` again.
- A provider may not fully support the desired query, keys, data types, or conflict handling. "Having `CachedRowSet` run" **does not equal** reliable automatic synchronization in every environment.

For production systems, you also need snapshot persistence/recovery, access authorization, and reconciliation workflows. RowSet objects hold substantial data in memory; avoid keeping many large snapshots in user sessions by default.

## 4. Which Offline Operations Are Tracked?

`CachedRowSet` supports operations similar to an updatable `ResultSet`:

| Intent | Typical API | Pre-Sync Meaning |
| --- | --- | --- |
| Edit existing row | `updateString(...)`/`updateInt(...)` then `updateRow()` | Records local value and modified row state |
| Insert row | `moveToInsertRow()`, `updateXXX(...)`, `insertRow()`, `moveToCurrentRow()` | Creates row pending insertion on sync |
| Delete row | Move to row then `deleteRow()` | Marks row for deletion |
| Undo local update | `undoUpdate()` on eligible row | Reverts unsynchronized changes on the row |
| Undo local insert | `undoInsert()` on eligible row | Discards newly added row in the RowSet |
| Undo local delete | `undoDelete()` on eligible row | Restores row marked for deletion |
| Restore original snapshot | `restoreOriginal()` | Discards local edits and resets RowSet to stored original |

**Distinguish `restoreOriginal()` from reloading from the server:** this method restores **the original values held by the RowSet**, and does not automatically query the database for the latest data. After a conflict, if current server data is needed, re-query on a fresh connection.

### 4.1. Inspecting Original Values to Assist Merging

On a RowSet row currently selected, `getOriginalRow()` can provide a `ResultSet` containing only that row's original values:

```java
// Assume CachedRowSet rows is positioned on the row to compare.
try (java.sql.ResultSet original = rows.getOriginalRow()) {
    if (original.next()) {
        String oldTitle = original.getString("title");
        String oldStatus = original.getString("status");

        String localTitle = rows.getString("title");
        String localStatus = rows.getString("status");

        // Compare old* with local* to detect what changed on the client.
        // Current database data must be queried separately when needed.
    }
}
```

This snippet only reads **original and local**. It does not reveal what another user wrote to the database after the RowSet was loaded. Therefore, a merge algorithm needs at least:

- **Original:** snapshot at load time.
- **Local:** content the user wants to save.
- **Server:** latest content read within an appropriate sync scope.

If using `getOriginalRow()` in a complex workflow, verify the RowSet cursor, row formatting, deleted-row handling, and provider semantics. Do not treat an unmodified column on the client as proof that the server has not modified that column either.

## 5. Detecting Conflicts with `SyncProviderException`

`CachedRowSet` uses a `SyncProvider` mechanism to read/write data during synchronization. A provider supporting optimistic synchronization may compare original data against database data. When writing cannot complete due to a conflict, `acceptChanges(...)` can throw:

```java
javax.sql.rowset.spi.SyncProviderException
```

This exception belongs to the `SQLException` hierarchy, so you can still inspect `getSQLState()`, `getErrorCode()`, and chained exceptions if provided by the driver.

To obtain detailed information:

```java
try {
    rows.acceptChanges(connection);
} catch (javax.sql.rowset.spi.SyncProviderException error) {
    javax.sql.rowset.spi.SyncResolver resolver =
        error.getSyncResolver();

    if (resolver != null) {
        while (resolver.nextConflict()) {
            int status = resolver.getStatus();
            // Inspect conflicting row/field per business policy.
        }
    }

    throw error; // Never silently treat the outcome as success.
}
```

**Not every sync error is a mergeable business conflict.** Permission errors, invalid SQL, dropped connections, missing tables, or transaction errors must also be distinguished; `SyncResolver` may not provide complete details for every case.

### 5.1. Conflict Statuses

`SyncResolver.getStatus()` represents the type of conflict on a row:

| `SyncResolver` Constant | Usage Meaning | Questions to Verify |
| --- | --- | --- |
| `UPDATE_ROW_CONFLICT` | Could not update as expected, usually because data differs from snapshot | Does the row still exist? Which columns were modified? |
| `DELETE_ROW_CONFLICT` | Could not delete row matching snapshot | Was the row already deleted or modified? |
| `INSERT_ROW_CONFLICT` | Could not insert row, e.g., key or constraint collision | Does the existing row have the same business meaning? |
| `NO_ROW_CONFLICT` | Row reported as having no conflict | No conflict handling needed for that row |

**Do not use the raw integer values of these constants as custom business codes.** Use the API constant names so code remains readable and avoids confusion with `Statement` update counts. `nextConflict()` iterates through conflict entries provided by the resolver; a provider may have limitations in classifying per-column conflicts or explaining database semantics.

### 5.2. Reading Conflict Values

`SyncResolver.getConflictValue(columnIndex)` or `getConflictValue(columnName)` provides the value associated by the resolver with the conflicting column, based on information the provider retrieved from the database.

Example of a deliberate inspection snippet:

```java
SyncResolver resolver = error.getSyncResolver();

if (resolver != null) {
    while (resolver.nextConflict()) {
        if (resolver.getStatus() == SyncResolver.UPDATE_ROW_CONFLICT) {
            // Only attempt reading columns per schema and provider details.
            try {
                Object dbStatus =
                    resolver.getConflictValue("status");
                // Compare with original/local and business policy.
                // Do not log sensitive values directly.
            } catch (SQLException unavailable) {
                // Provider may not supply a value for this column.
                // Preserve diagnostics; re-query server if needed.
            }
        }
    }
}
```

This snippet belongs in a method **that already has an `error` variable of type `SyncProviderException` and imports `SyncResolver`**. `getConflictValue(...)` does not necessarily hold a useful value for every column, conflict type, or driver. If the database column is SQL `NULL`, the Java value may be `null`; distinguish that from "information unavailable" using the contract and exceptions.

**Do not automatically write `dbStatus` to logs** because conflict values may contain private data. To display them to the user, re-query under current permissions and expose only fields the user is authorized to see.

## 6. Choosing a Conflict-Resolution Policy

A conflict is not merely a technical error. It is a decision on **whose data is kept**, whether changes can be safely combined, or whether the user must review them.

| Policy | Meaning | When Appropriate | Risk |
| --- | --- | --- | --- |
| **Server wins** | Discard conflicting local change, keep current server state | Critical data already confirmed by another system; client edits can be re-entered | Losing user's unsaved work |
| **Conditional client wins** | Re-apply client intent after inspecting current server state | Explicit override permission; business preconditions still hold | Overwriting someone else's work if used blindly |
| **Field-level merge** | Combine local and server edits on independent fields | Two users edited different fields without breaking invariants | Two fields appearing independent may actually be coupled |
| **Ask user to choose** | Display differences and take user decision | Collaborative documents or data that cannot merge automatically | Requires UX for waiting and re-editing |
| **Reject and reload** | Do not auto-retry on conflict | Finance, inventory, access permissions, or strict atomicity needs | User must repeat the action |
| **Business compensation** | Record a new action instead of overwriting history | Systems requiring audit trails and business invariants | Complex; does not replace concurrent-write control |

### 6.1. Three-Way Merge Example

Suppose values are:

| Field | Original | Local | Server |
| --- | --- | --- | --- |
| `title` | "Write documentation" | "Write documentation" | "Write guide" |
| `status` | `OPEN` | `DONE` | `OPEN` |

User A only changed `status`, User B only changed `title`. A three-way merge might choose:

- `title = "Write guide"` from server.
- `status = "DONE"` from local.

However, if `status=DONE` is only valid after the user has approved the `title` content, the two changes are **not truly independent**. In that case, report a conflict to the user instead of merging automatically.

A starting rule:

```text
For each field:
  if local == original:
      use server (client did not change this field)
  else if server == original:
      use local (server did not change this field)
  else if local == server:
      use the shared value
  else:
      flag conflict, do not auto-decide
Then:
  validate cross-field constraints
  and write using an operation protected against concurrent overwrites
```

**The last step is crucial:** even after choosing merged values, someone else could still update the server **between your read and your write**. Therefore, applying the merge must use proper concurrency control (such as an optimistic version check) or an appropriate isolation/locking mechanism.

### 6.2. `setResolvedValue` Is Not an "Overwrite Anyway" Button

`SyncResolver.setResolvedValue(columnName, value)` or its column-index overload lets you supply a **resolved value** for a conflicting column under `SyncProvider`'s protocol.

This **is not** an API that automatically guarantees server wins, client wins, permission checks, atomic merge, or final commit. Continuing synchronization after resolving columns depends on the provider and must be verified with integration tests. Do not call `setResolvedValue(...)` blindly with every local value just to make conflicts disappear.

Cautious workflow:

1. Obtain the conflict type and inspectable values from the resolver.
2. Re-read the record from the database when full context is needed, with appropriate permissions and isolation.
3. Reconcile original/local/server per business policy.
4. Call `setResolvedValue(...)` only when you know the provider supports it and understand what the resolved value means.
5. Complete the sync protocol per provider documentation, then **re-read data from the DBMS to verify**.
6. If the provider does not meet requirements, use an explicit conditional write path and reload the RowSet; do not "patch" local state to fool conflict detection.

No call to `setResolvedValue(...)` is by default equivalent to a successful, committed SQL `UPDATE`.

## 7. Conflicts by Operation: UPDATE, DELETE, INSERT

### 7.1. UPDATE: Original Was Modified

When the client updates `status` from `OPEN` to `DONE` while the server already updated the same row, an optimistic provider may report `UPDATE_ROW_CONFLICT`.

You must determine:

- Does the row still exist?
- Which columns changed between original and server?
- Does the user still have permission to edit this row?
- If mergeable, do state constraints still hold?
- How many retries are allowed before handing off to the user?

**Do not apply "last write wins" by default** to order statuses, balances, inventory, or irreversible business decisions.

### 7.2. DELETE: Row Changed or Already Deleted

The client marked `deleteRow()` offline. Meanwhile the server may have:

- Already deleted the same row.
- Modified the row so deleting based on the original snapshot is no longer safe.
- Transitioned the row into a state where deletion is forbidden.

If the business goal is "ensure the row no longer exists", a row already deleted earlier **might** satisfy the intent. But if deletion requires auditing, permission checks, or emitting a once-only event, then "row is gone" **does not prove** the client's operation can be considered successful. Verify against business requirements.

### 7.3. INSERT: Key or Uniqueness Collision

The client added a row with `insertRow()` offline. During sync, another row may already occupy the same primary key or business code.

The fix is not always generating a new ID and retrying: if `request_id` collided because that request already ran, generating a new ID could duplicate the business effect. Distinguish **re-executing the same request** from **a collision between two distinct requests** using an idempotency key or stable key.

For DBMS-generated keys, offline ID allocation rules must be designed explicitly. Do not assume every `CachedRowSet` or `SyncProvider` can reassign keys and fix all related foreign keys automatically after a conflict.

## 8. Distinguishing RowSet Sync APIs from Version-Based Optimistic Locking

`SyncProvider` decides how to compare original values against the database and detect conflicts. In systems with strict concurrency rules, relying on unverified default semantics is risky.

Another persistence-layer option is **explicit optimistic locking** using a `version` column. For instance, the schema adds `version BIGINT NOT NULL` and increments version on each successful update:

```sql
UPDATE tasks
   SET status = ?,
       version = version + 1
 WHERE id = ?
   AND version = ?;
```

Meaning:

- `status = ?` is the new value.
- `id = ?` is the record key.
- `version = ?` is the version read when editing began.
- If affected row count is **1**, the UPDATE passed the version check.
- If affected row count is **0**, the row may have been deleted or the version changed; **count alone is not enough** to tell which occurred.

Java example with `PreparedStatement`:

```java
static boolean updateIfUnchanged(
        Connection connection,
        long taskId,
        long expectedVersion,
        String newStatus) throws SQLException {

    String sql = """
        UPDATE tasks
           SET status = ?,
               version = version + 1
         WHERE id = ?
           AND version = ?
        """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, newStatus);
        ps.setLong(2, taskId);
        ps.setLong(3, expectedVersion);

        int count = ps.executeUpdate();
        if (count > 1) {
            throw new SQLException("Unexpected UPDATE modified multiple rows");
        }
        return count == 1;
    }
}
```

This is an illustrative snippet placed inside a class that has imported `java.sql.Connection`, `PreparedStatement`, and `SQLException`, and whose schema **already includes the `version` column** (not the three-column schema from Section 3). The method **does not self-commit**: the layer owning the connection/transaction decides commit/rollback. When returning `false`, handle the conflict and re-read the data; never silently treat it as success.

**Do not confuse the two mechanisms:**

- `CachedRowSet.acceptChanges()` synchronizes under the `SyncProvider` protocol.
- `UPDATE ... WHERE version = ?` is **application-controlled** concurrency checking.

If you choose the version mechanism, do not assume `CachedRowSet` automatically increments `version` or uses `version` in its write condition. Build a version-compatible write path and test it. For operations spanning multiple tables or entities, appropriate transactions are also required to preserve related constraints.

## 9. Transactions, Atomicity, and Errors During `acceptChanges`

A RowSet may contain multiple changes: two updated rows, one inserted row, and one deleted row. During synchronization:

- The provider may generate multiple SQL statements to write.
- A conflict may occur after some statements have already executed.
- You need to know whether the provider uses a transaction, rolls back on error, and how it reports results.
- You must check effects of triggers, locks, constraints, and non-transactional tables.
- If the connection drops right at commit time, the data state may be **indeterminate**.

**Do not infer atomicity just from making a single `acceptChanges()` call.** Actual atomicity depends on the DBMS, provider, transaction boundaries, and failure paths.

### 9.1. `acceptChanges()` vs. `acceptChanges(Connection)`

| API | Characteristics | Points to Verify |
| --- | --- | --- |
| `acceptChanges()` | RowSet/provider uses connection config already held by the RowSet to sync | DataSource/URL/credentials, connection acquisition, errors, and transactions |
| `acceptChanges(Connection c)` | Caller supplies a connection for the sync process | Connection ownership, whether provider commits/rollbacks, interaction with other SQL |

When combining `acceptChanges(Connection)` with other DML statements, **do not assume** the provider will never call commit/rollback. Check the provider contract and transaction boundaries before sharing one connection with other business operations. If complex all-or-nothing guarantees are needed, a service layer using `PreparedStatement` and explicit optimistic locking is usually easier to verify than a generic sync protocol.

### 9.2. Pre-Commit Failures vs. Commit-Time Failures

If writing clearly reports a conflict before data is committed, the application can roll back/recover according to the provider contract. But if the network drops right as commit executes, **the DBMS may have already committed**. Do not retry a high-impact operation using a new request ID merely because a `SQLException` was thrown.

Use a stable request ID, reconcile from a fresh connection, and apply idempotent retry logic. Also distinguish `acceptChanges()` failures from connection-close or pool-return errors: a cleanup failure does not prove earlier changes were rolled back.

### 9.3. Provider and Synchronization Limits

You can inspect the provider a RowSet is using:

```java
javax.sql.rowset.spi.SyncProvider provider =
    rows.getSyncProvider();

System.out.println("Provider ID: " + provider.getProviderID());
System.out.println("Provider grade: " + provider.getProviderGrade());
```

These values help identify the provider, **not prove** how conflicts behave in real scenarios. If selecting another provider via `setSyncProvider(...)`, choose only a provider present in the environment and tested against your database, driver, transactions, and data model. Avoid depending on internal implementation class names outside publicly supported APIs.

## 10. Designing a Sync Flow Resilient to Unstable Networks

A real system may need to preserve edits across disconnections, not just in Java memory of a single run. Key principles:

- **Stable identifiers:** each record has a durable key; each high-impact request carries a request ID / idempotency key.
- **Store the original:** retain the version or snapshot needed to detect conflicts, not just new values.
- **Distinguish local states:** editing, pending sync, syncing, conflicted, confirmed, or needs reconciliation.
- **Do not mark success prematurely:** completing `executeBatch()` or sending a request does not mean committed and reconciled.
- **Limit retries:** repeated conflicts must route to conflict-resolution UX instead of an infinite loop.
- **Protect data:** RowSets may hold sensitive data; if serialized or stored locally, enforce access control, encryption, and retention policies.
- **Re-check permissions on the server:** having read/edit rights at load time does not guarantee the user still has rights at sync time; server authorization is authoritative.
- **Limit size:** a large `CachedRowSet` holds data on the heap; paginate or change models if the dataset is too big.

### 10.1. A Possible Result State Machine

```text
LOAD_COMPLETED
    -> LOCAL_EDITED
    -> SYNC_PENDING
    -> SYNC_IN_PROGRESS
         -> CONFIRMED
         -> CONFLICT_REQUIRES_REVIEW
         -> FAILED_RETRYABLE
         -> OUTCOME_UNKNOWN
```

`OUTCOME_UNKNOWN` differs from `FAILED_RETRYABLE`: when commit outcome is uncertain, reconcile via request ID and database state before retrying.

## 11. Testing Conflicts with Two Independent Connections

Integration tests must run against the same DBMS/driver, provider, and configuration as the application environment. Do not draw conclusions just because a simple operation did not throw an error.

### 11.1. Testing UPDATE Conflict

1. Create a test row `tasks(id=42, status='OPEN')`.
2. Load row 42 into `CachedRowSet` using connection A, then close connection A.
3. Update `status='DONE'` in the RowSet via `updateRow()`.
4. Open connection B, use `PreparedStatement` to update the same row to `status='IN_PROGRESS'` and commit.
5. Using connection C, call `rowSet.acceptChanges(connectionC)`.
6. Record whether `SyncProviderException` is thrown, what `SyncResolver.getStatus()` returns, the final database value, and local change state.

Expected result **if the optimistic provider detects server changes** is a conflict requiring resolution. If not detected, inspect the provider, keys, generated SQL, compared columns, and lost-update assumptions. Do not claim every provider must detect conflicts with the same algorithm.

### 11.2. Testing DELETE and INSERT Conflicts

**DELETE:** load a row, call `deleteRow()`, have connection B modify or delete the row first, then sync. Check behavior for both missing rows and modified rows.

**INSERT:** add a new row via `moveToInsertRow()`/`insertRow()`, have connection B insert a row with the same key first, then sync. Observe key errors, `INSERT_ROW_CONFLICT` status if provided, and how the application handles existing records.

### 11.3. Testing the Non-Conflict Case

Load a row, edit locally, **with no concurrent update**, sync, and re-read on a fresh connection. Verify:

- The edited value actually appears.
- Unchanged columns remain intact.
- The RowSet no longer retains unexpected pending sync state.
- Connections return to the pool; no dangling statements/cursors/transactions remain.

### 11.4. Matrix to Record

| Scenario | Outcome to Measure / Reconcile |
| --- | --- |
| Only client edits one field | Sync succeeds; DB matches value |
| Two clients edit same field | Conflict detected or provider limit documented |
| Two clients edit different fields | Check if mergeable; no accidental overwrite |
| Client UPDATE, server DELETE | Handle missing row properly |
| Client DELETE, server UPDATE | Verify delete permission and concurrent change |
| Client INSERT duplicate key | No business duplication on retry |
| RowSet has multiple changed rows, one fails | Verify transaction rollback/partial write per provider |
| Connection drops mid-sync | Reconcile outcome on a new connection |
| SQL NULL, empty rows, composite keys | Metadata and comparisons work correctly |
| Repeated sync/retry | No duplicate records or events created |

Use consistent initial test data, clean up between runs, and record driver, DBMS, `SyncProvider`, and transaction settings. Never run overwrite conflict tests against production tables.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Holding connection open while user edits | Pool exhaustion, held locks, overly long transactions | Load RowSet, close connection, sync with a fresh connection |
| Calling `updateRow()` and reporting "saved to database" | Only edits local copy | Report saved only once sync/commit is confirmed |
| Assuming `acceptChanges()` never conflicts | Lost updates or wrong state | Handle `SyncProviderException` and test provider |
| Ignoring `getSyncResolver()` | Unknown conflicting rows/types | Iterate via `nextConflict()`, classify statuses |
| Defaulting to client wins | Overwrites newer data, breaks business rules | Conditional merge or request user review |
| Automatically calling `setResolvedValue(...)` on all columns | Treats conflicts as formalities | Apply policy and understand provider protocol |
| Treating `restoreOriginal()` as reloading latest server data | Uses stale snapshot | Re-query from the database |
| Not setting table/key properly | Writer fails to find row or updates wrong row | Verify `setTableName` and `setKeyColumns` |
| Using complex SELECT JOIN and expecting auto-sync | No simple write mapping to a single table | Separate read DTOs and explicit business write APIs |
| Storing large RowSets in long-lived sessions | Heap pressure, stale data, security risks | Pagination, TTL, secure offline store |
| Checking only exception message | Misinterprets driver/SQLState errors | Check exception class, SQLState, vendor code, and reconcile |
| Retrying after timeout with a new ID | Can duplicate business actions | Idempotency and explicit outcome states |

## 13. Practice Exercises

**Exercise 1 — Local vs. server.** A loads `status='OPEN'` into a RowSet and calls `updateString("status","DONE")` and `updateRow()`. Has any record in the DBMS changed at that moment?

*Answer:* Not from those two calls alone. They mark changes inside the RowSet; synchronization via `acceptChanges(...)` and verification are required.

**Exercise 2 — Concurrent edit sessions.** A loads `title='Draft'`, B changes `title='New Version'` and commits, A changes `title='Final'` and syncs. Can A automatically win simply because A saved later?

*Answer:* No. A edited a stale snapshot; conflict analysis and business policy must apply. Save timestamp alone does not guarantee correctness.

**Exercise 3 — Original and `restoreOriginal`.** After a conflict, A calls `restoreOriginal()`. Does that guarantee resetting the RowSet to the current server value?

*Answer:* No. It restores the original data stored in the RowSet, which may already be stale. Getting the latest server data requires re-querying.

**Exercise 4 — Classifying conflicts.** `resolver.getStatus()` returns `SyncResolver.INSERT_ROW_CONFLICT`. What should you verify before letting the user retry?

*Answer:* Check for key or constraint collisions, whether the same request was already saved, and the ID-generation strategy. Never blindly issue a new request.

**Exercise 5 — Three-way merge.** Original has `title='A', status='OPEN'`; local changed `status='DONE'`; server changed `title='B'`. What is one possible merge result?

*Answer:* `title='B', status='DONE'` if the fields are truly independent and business rules permit. Write the result using a mechanism that prevents another lost update.

**Exercise 6 — Version check.** `UPDATE ... WHERE id=? AND version=?` returns an update count of 0. Can you conclude the row was deleted?

*Answer:* No. The row might still exist with a changed version. Re-read to distinguish the two cases and handle appropriately.

**Exercise 7 — Connection error at commit.** A RowSet is syncing and the network drops right when the provider may have committed. Should you automatically re-run the entire insert with a new ID?

*Answer:* No. The outcome may be indeterminate; reconcile against the DBMS and use idempotency to avoid duplicate side effects.

## Conclusion

**Synchronizing `CachedRowSet` is more than copying memory back to the database.** The application must understand the difference between **original, local, and current database** values, track pending operations, detect and classify conflicts via `SyncProviderException`/`SyncResolver`, and choose an appropriate business policy. `acceptChanges(Connection)` is useful for the offline model, yet conflict detection and transaction semantics depend on the `SyncProvider`/DBMS/driver and must be tested thoroughly. Never overwrite the server without reconciling, never confuse `restoreOriginal()` with reloading fresh data, and never retry blindly after an indeterminate commit. When strict concurrency control is needed, optimistic locking via `version` and conditional `PreparedStatement`s are strong complementary options. Good design preserves user edits, protects newer server data, and ensures confirmed states remain verifiable.
