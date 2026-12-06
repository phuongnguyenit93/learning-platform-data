# Using `CachedRowSet` for Offline Data Processing in JDBC

With standard JDBC, an application opens a `Connection`, executes a `PreparedStatement`, and reads rows via a `ResultSet`. This works well when processing data immediately at query time, but a standard `ResultSet` is tied to the statement and connection that created it. If a user interface needs to let a user view or edit a dataset over a long period, keeping the database connection open the entire time wastes resources and increases connection-failure risks.

**`CachedRowSet`** addresses part of this problem by keeping **an in-memory copy of the query result's data and metadata**, allowing the application to navigate, read, and edit that copy even after the original `ResultSet` and `Connection` have closed. When needed, the application can attempt to **synchronize changes** back to the database via the `acceptChanges` mechanism of the *RowSet provider*.

This lesson belongs to the **Offline Row Sets** chapter of the **JDBC** module. We will combine standard APIs—`DataSource`, `PreparedStatement`, `ResultSet`, `RowSetProvider`, `CachedRowSet`, and `SQLException`—distinguish the data copy from real DB state, manage connections, and handle conflict scenarios during synchronization.

After this lesson, you will be able to:

- Create a `CachedRowSet` using `RowSetProvider` and populate it via `populate(ResultSet)`.
- Read populated data **after closing all initial JDBC resources**.
- Edit, insert, or delete rows in the copy without confusing them with committed DB updates.
- Understand the role of `acceptChanges(Connection)`, `setTableName`, and `setKeyColumns` during synchronization.
- Recognize `SyncProviderException`, data conflicts, and provider/driver support limits.
- Decide when `CachedRowSet` is more suitable than mapping `ResultSet` to `List<record>`.

## 1. What Is `CachedRowSet` and Why Is It Called Offline?

`javax.sql.rowset.CachedRowSet` is an interface for a **RowSet that can operate in a disconnected state** (*disconnected RowSet*). It supports many familiar `ResultSet` operations, such as `next()`, `getString()`, `getLong()`, `beforeFirst()`, and the `updateXxx()` methods. Unlike a `ResultSet` reading directly from the DB, `CachedRowSet` data is held in application memory after loading.

```text
             DATA LOADING PHASE

 DataSource -> Connection -> PreparedStatement -> ResultSet
                                          |
                                CachedRowSet.populate(rs)
                                          |
                              Copy of rows + metadata
                                          |
             Close ResultSet, Statement, and Connection

             OFFLINE WORKING PHASE

                 CachedRowSet in memory
                       |            |
                 Navigate / read  Update / insert / delete
                       |            |
                    Display       Mark changes

             SYNCHRONIZATION PHASE (IF NEEDED)

        Open new Connection -> acceptChanges(connection)
                                      |
                        Provider attempts to sync to DB
                                      |
                           Success or conflict
```

Here, **offline** means the populated copy does not need to hold an open JDBC connection for local traversal and editing. It **does not mean** the application automatically gains a durable, encrypted offline database accessible after the program shuts down. `CachedRowSet` is in-memory by default; if persistence across sessions is needed, a separate storage format and synchronization mechanism must be designed.

### Sibling Objects in the RowSet Family

| Interface | Primary Purpose | Characteristics |
| --- | --- | --- |
| `JdbcRowSet` | RowSet-style interface over connected JDBC | Typically uses a live connection when working with data |
| `CachedRowSet` | Work with a disconnected copy of data | Can read/edit in memory; synchronizes if supported by provider |
| `WebRowSet` | Represent a RowSet as XML and read XML back | Extends `CachedRowSet`; XML alone is not an automatic safe sync mechanism |
| `FilteredRowSet` | Apply filtering predicates on a RowSet | Extends result-set manipulation capabilities |
| `JoinRowSet` | Combine data from multiple RowSets | Has specific limits regarding join types and provider support |

This lesson focuses on `CachedRowSet`. Not every CRUD application needs a RowSet: if you simply query, map data into `List<Customer>`, and return it to the business layer, that approach is usually simpler.

## 2. Creating `CachedRowSet` with Standard JDBC APIs

Instead of depending on a specific JDK implementation class, create RowSets via `RowSetProvider`:

```java
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;

CachedRowSet cached = RowSetProvider.newFactory().createCachedRowSet();
```

`RowSetProvider` selects a `RowSetFactory` implementation via Java's provider mechanism. The program uses the `CachedRowSet` interface without importing JDK-internal implementation classes such as `com.sun.rowset.*`. If a project uses the **Java Platform Module System (JPMS)**, module `java.sql.rowset` must be required in the module configuration; this is a standard API in modern Java.

`CachedRowSet` is also a closeable resource; when processing finishes, the caller should call `close()` or use `try-with-resources`:

```java
try (CachedRowSet rows = RowSetProvider.newFactory().createCachedRowSet()) {
    // Load, traverse, or edit data.
}
```

Do not close the RowSet right before returning it from a repository, or the caller will have no usable data left. Ownership of `CachedRowSet` must be clear: **the creating method returns an open RowSet and the receiving method is responsible for closing it**; otherwise, the repository should consume the RowSet itself and return immutable DTOs.

## 3. Example: Populating Data with `populate(ResultSet)`

Suppose a system manages customer notes. Example table:

```sql
CREATE TABLE customer_note (
    note_id     BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    note_text   VARCHAR(200) NOT NULL,
    revision    INTEGER NOT NULL DEFAULT 0
);
```

`note_id` is the primary key; `customer_id` identifies the note owner; `revision` is an application column usable for version control when writing custom update logic. **Having a `revision` column does not automatically cause every `CachedRowSet` provider to enforce optimistic locking on that column.** To guarantee specific versioning rules, an appropriate synchronization mechanism must be designed and tested.

The following repository loads notes only for a single customer, using `PreparedStatement` to bind `customerId` safely:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;

public final class NoteRowSetRepository {
    private static final String SELECT_NOTES = """
            SELECT note_id, customer_id, note_text, revision
            FROM customer_note
            WHERE customer_id = ?
            ORDER BY note_id
            """;

    private final DataSource dataSource;

    public NoteRowSetRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public CachedRowSet loadForCustomer(long customerId) throws SQLException {
        if (customerId <= 0) {
            throw new IllegalArgumentException("customerId must be positive");
        }

        CachedRowSet cached = RowSetProvider.newFactory().createCachedRowSet();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(SELECT_NOTES)) {

            statement.setLong(1, customerId);

            try (ResultSet result = statement.executeQuery()) {
                cached.populate(result);
            }

            // Rows have been copied. No need to retain statement/connection.
        } catch (SQLException | RuntimeException failure) {
            try {
                cached.close();
            } catch (SQLException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }

        return cached; // Caller owns and will close CachedRowSet.
    }
}
```

Usage at the call site:

```java
NoteRowSetRepository repository = new NoteRowSetRepository(dataSource);

try (CachedRowSet notes = repository.loadForCustomer(42L)) {
    notes.beforeFirst();

    while (notes.next()) {
        long id = notes.getLong("note_id");
        String text = notes.getString("note_text");
        int revision = notes.getInt("revision");

        System.out.printf("%d | %s | rev=%d%n", id, text, revision);
    }

    // By now the Connection used in loadForCustomer is already closed.
    // The RowSet can still reposition its cursor and re-read the copy.
    notes.beforeFirst();
    if (notes.next()) {
        System.out.println("First note: " + notes.getString("note_text"));
    }
}
```

This code uses Java 17+ for SQL text blocks `"""`; on older Java versions, use ordinary strings. `CachedRowSet.populate(result)` must run **while `ResultSet` and the source connection are still open**. Once `populate` completes, data has been loaded into the copy. `Connection.close()` runs via `try-with-resources` even though the method returns a RowSet; there is no need to transfer connection ownership to the caller.

### Why Select Columns Explicitly in `SELECT`?

The SQL statement lists `note_id`, `customer_id`, `note_text`, `revision` instead of `SELECT *`. This keeps column order and names stable and avoids loading unnecessary data. Specifically, in the synchronization section we will configure **the primary key column as column 1**. Arbitrarily changing column order in `SELECT` can break that configuration. When editing a RowSet, you must know the target table and the writable columns clearly.

## 4. Traversing an Offline RowSet Like a `ResultSet`

After `populate`, `CachedRowSet` supports cursor movement methods from the `ResultSet` interface. Being able to re-traverse the copy without contacting the server is a major advantage over keeping a standard `ResultSet` open for a long time.

| API | Effect |
| --- | --- |
| `next()` | Moves to the next row and returns `false` at the end |
| `previous()` | Moves to the previous row if cursor state is valid |
| `beforeFirst()` | Positions cursor before the first row |
| `afterLast()` | Positions cursor after the last row |
| `absolute(n)` | Moves to the row at the corresponding position per API |
| `getString("note_text")` | Reads column at the current row |
| `getLong("note_id")` | Reads primary key of the current row |
| `getMetaData()` | Returns column metadata of the RowSet |

Unlike executing a fresh SQL `SELECT`, calling `notes.beforeFirst()` and looping `next()` **does not automatically refresh data from the DB**. Changes committed by other users after loading will not automatically appear in the copy. If fresh data is needed, you must explicitly **reload** or **reconcile**.

### `NULL` Values Still Follow JDBC Rules

`CachedRowSet` implements JDBC-style typed reads, so you still need to distinguish SQL `NULL` from default primitive values:

```java
long value = notes.getLong("optional_parent_id");
Long parentId = notes.wasNull() ? null : value;
```

This illustration assumes the RowSet has a nullable `optional_parent_id` column, **not** a column from the `customer_note` table used in our example. Reading `getLong` from an SQL `NULL` yields `0`, which must be distinguished with `wasNull()` immediately after the getter. Reference-type getters such as `getString()` normally return `null` directly.

## 5. Editing the Copy Without Writing to the DB Yet

When the provider supplies an updatable RowSet, you can modify a row in memory with the `updateXxx(...)` and `updateRow()` pair:

```java
try (CachedRowSet notes = repository.loadForCustomer(42L)) {
    notes.beforeFirst();

    while (notes.next()) {
        if (notes.getLong("note_id") == 501L) {
            notes.updateString("note_text", "Call customer before delivery");
            notes.updateRow();
            break;
        }
    }

    // You can read the new value from CachedRowSet right now.
    // No sync or commit to the database has occurred yet.
}
```

In this example, `updateString` assigns a new value for the column being edited; `updateRow()` records the update on **the `CachedRowSet` row**. Exiting the block without calling a synchronization mechanism leaves the old value in the DB. Closing the RowSet is not an automatic `UPDATE` or `commit`.

Other local operations:

| Operation | Meaning on the Copy |
| --- | --- |
| `updateString`, `updateInt`, ... | Sets new value for current column |
| `updateRow()` | Records the row update inside the RowSet |
| `moveToInsertRow()` | Moves to the staging row buffer for inserting a new row |
| `insertRow()` | Inserts a new row into the RowSet; does not automatically insert into DB |
| `moveToCurrentRow()` | Returns cursor to its previous position before inserting |
| `deleteRow()` | Marks or processes row deletion per RowSet rules; DB row is not yet deleted |
| `rowUpdated()`, `rowInserted()`, `rowDeleted()` | Checks change status of current row per provider |

Example of adding a row **to the copy**:

```java
notes.moveToInsertRow();
notes.updateLong("note_id", 9001L);
notes.updateLong("customer_id", 42L);
notes.updateString("note_text", "Customer requests e-invoice");
notes.updateInt("revision", 0);
notes.insertRow();
notes.moveToCurrentRow();
```

These calls illustrate RowSet operations and assume `notes` is an open `CachedRowSet` with matching column metadata. ID `9001` is only an assumed value; in systems using **auto-generated keys**, you cannot assign IDs manually and expect the provider to always handle them properly. When creating new records with generated keys and parent-child relationships, it is usually better to use an explicit JDBC repository with `PreparedStatement`, `getGeneratedKeys()`, and transactions rather than relying on generic RowSet synchronization.

### Three States to Distinguish

```text
State 1: RowSet freshly populated         -> copy of DB at read time
State 2: RowSet after updateRow           -> copy has unsynchronized changes
State 3: acceptChanges succeeded          -> provider has synchronized changes
```

A UI displaying edited values **does not prove** the DB has accepted the changes. The application layer needs explicit states such as "edited", "syncing", "saved", or "conflict", rather than displaying the same "saved successfully" message for both `updateRow()` and `acceptChanges()`.

## 6. Synchronizing via `acceptChanges(Connection)`

`CachedRowSet.acceptChanges()` and `acceptChanges(Connection)` instruct the **RowSet provider** to use its synchronization mechanism to write local changes back to the data source. With the `Connection` overload, the caller supplies the connection used for synchronization:

```java
import java.sql.Connection;
import javax.sql.rowset.CachedRowSet;

try (CachedRowSet notes = repository.loadForCustomer(42L)) {
    // Offline operations: find row and call updateXxx + updateRow.
    notes.beforeFirst();
    while (notes.next()) {
        if (notes.getLong("note_id") == 501L) {
            notes.updateString("note_text", "Address confirmed");
            notes.updateRow();
            break;
        }
    }

    // Declare metadata so provider identifies target table and row key.
    notes.setTableName("customer_note");
    notes.setKeyColumns(new int[] { 1 }); // note_id is the 1st SELECT column.

    // When network / database connection is available again:
    try (Connection syncConnection = dataSource.getConnection()) {
        notes.acceptChanges(syncConnection);
    }
}
```

This is a **synchronization pattern**, not a guarantee that every driver can immediately write back after `populate(ResultSet)`. Whether `acceptChanges` succeeds depends on many factors: whether the RowSet provider has an update-capable writer, whether table and keys are sufficiently specified, whether the `SELECT` maps back to the base table, whether DB write permissions suffice, whether rows changed concurrently, and whether the DB supports the transaction operations the provider needs.

A critical point: **`acceptChanges(Connection)` may manage commits or rollbacks on the passed-in connection** under the synchronization mechanism's contract. Therefore, do not pass a `Connection` participating in a larger business transaction while assuming the provider will write without ending that transaction. For application-controlled transactions, verify the provider contract or write explicit SQL `UPDATE`/`DELETE` statements in a repository.

### What Do `setTableName` and `setKeyColumns` Do?

In the example, the RowSet was populated from:

```sql
SELECT note_id, customer_id, note_text, revision
FROM customer_note
WHERE customer_id = ?
ORDER BY note_id;
```

During synchronization, the provider needs to know **which table to modify** and **which row in that table corresponds to a row in the copy**. `setTableName("customer_note")` identifies the table; `setKeyColumns(new int[] {1})` declares column 1 (`note_id`) as the key column. Indices here are **1-based**, not 0-based.

Some providers can infer table/keys from query metadata, but you should not assume that inference is always complete. With multi-table `JOIN`s, complex aliases, computed columns, or projections missing the primary key, generic synchronization may fail or risk targeting the wrong rows. When business logic requires conditional `UPDATE`s and version checks, **explicit SQL** is usually more predictable.

### `acceptChanges()` Without a Connection Argument

The no-argument variant can be used if the RowSet has already been configured with sufficient **connection source, command, credentials, and provider** to acquire a connection itself when needed. If a RowSet was simply created empty and loaded via `populate(ResultSet)`, do not assume it holds connection information for calling no-arg `acceptChanges()`. This example chooses `acceptChanges(syncConnection)` to make **reopening a connection at sync time** explicit instead of letting the RowSet manage login credentials itself.

Avoid embedding usernames/passwords directly in source code or storing them in RowSet copies if the application can use a securely configured `DataSource`.

## 7. Sync Conflicts and Stale Data

Suppose users A and B both load note `note_id = 501` when the text is `"Morning delivery"`:

```text
Time            User A                        User B
-----------     ----------------------------  ----------------------------
t1              Load note: "Morning delivery" Load note: "Morning delivery"
t2              Edit to "Afternoon delivery"  No edit yet
t3              Sync succeeds                 Edit to "Evening delivery"
t4              DB has "Afternoon delivery"   Attempts acceptChanges
                                                |
                                                v
                                         Conflict may occur
```

If the provider uses **optimistic synchronization**, it can compare the originally loaded data with the current DB data before writing. Upon detecting that someone else modified the same row, the provider may throw `SyncProviderException` for the application to handle. The extent of change checking depends on `SyncProvider`, metadata, row keys, and the database; **never assume every provider detects conflicts identically**.

`javax.sql.rowset.spi.SyncProviderException` is a subclass of `SQLException`. It can provide a `SyncResolver` to inspect or resolve conflicts depending on provider support:

```java
import javax.sql.rowset.spi.SyncProviderException;

try (Connection syncConnection = dataSource.getConnection()) {
    notes.acceptChanges(syncConnection);
} catch (SyncProviderException conflict) {
    // Sync failed. Do not tell UI that saving succeeded.
    // Depending on provider, conflict.getSyncResolver() may show details.
    // Safe default policy: report conflict and require reload/reconciliation.
    throw conflict;
}
```

Here `notes` is an open RowSet with pending changes; this snippet illustrates exception classification. A `SyncProviderException` is not necessarily caused only by concurrent modification of the same row: it can also signal that **the provider cannot synchronize** due to technical limitations or constraint violations. Inspect the actual error details before deciding "whose value wins".

### Do Not Automatically Resolve Every Conflict by Overwriting

If one user edits a phone number and another edits an address, the application might want to **merge non-overlapping changes**. But if both edit a balance, selling price, or approval status, automatically overwriting with the newer or older version can lose data or violate business rules. Common policies include:

- **Reject and reload:** suitable for critical data when no reliable merge logic exists.
- **Version comparison:** use a `revision` or `updated_at` column combined with `UPDATE ... WHERE id = ? AND revision = ?`, then check the updated row count; this is an SQL mechanism the application must explicitly design.
- **Field-level merge:** only when the business domain defines which fields can be merged safely.
- **Side priority:** only when an explicit business policy exists and data-loss risk is acceptable.

When you need an absolute guarantee that `revision` increments exactly once per update, explicit SQL is usually easier to control than a generic provider mechanism:

```sql
UPDATE customer_note
SET note_text = ?, revision = revision + 1
WHERE note_id = ? AND revision = ?;
```

When executing that SQL via `PreparedStatement`, `executeUpdate() == 1` means the version condition matched and the row was updated; `0` means the row does not exist or the revision changed. This **is not automatically performed by `CachedRowSet`** simply because the table has a `revision` column. It is an **alternative approach** when transparent, testable conflict rules are desired.

## 8. Roles of `SyncProvider` and `SyncResolver`

`CachedRowSet` is implemented by a **RowSet provider**, with synchronization coordinated through the `javax.sql.rowset.spi` package. Key concepts:

| Component | Responsibility |
| --- | --- |
| `RowSetProvider` / `RowSetFactory` | Creates RowSets based on the selected implementation |
| `CachedRowSet` | Holds data, metadata, and change state in memory |
| `SyncProvider` | Supplies read/write strategies and provider-specific sync capabilities |
| `SyncResolver` | Allows inspecting/resolving sync conflicts when supported by the provider |
| `SyncProviderException` | Signals incomplete synchronization, potentially carrying conflict info |

Synchronization capabilities differ by provider. Just because `RowSetProvider.newFactory().createCachedRowSet()` succeeds does not mean every `insertRow`, `deleteRow`, or `acceptChanges` call works across all query shapes, DBMSs, and JDBC drivers.

To inspect the provider used by a RowSet, an application can call `getSyncProvider()` if the implementation supports it and returns useful info. Still, provider names or advertised capabilities do not replace integration tests covering `UPDATE`, `INSERT`, `DELETE`, and real concurrency conflicts.

### When Observing Modified Rows

On the current row, `rowUpdated()`, `rowInserted()`, and `rowDeleted()` can expose change markers per the RowSet contract. When rows are deleted, some RowSets hide deletion-marked rows during default iteration; `setShowDeleted(true)` makes marked rows visible as supported by the API. Whether a row appears in iteration after `deleteRow()` **is not proof that the DB row was deleted**.

In applications with strict auditing requirements, record an explicit list of business operations (key, old value, new value, actor, timestamp) rather than relying solely on internal RowSet state.

## 9. Large Datasets: Pagination and Memory Limits

The benefit of `CachedRowSet` comes with a cost: all loaded rows occupy **application memory**. If a query returns one million rows, copying all of them into a RowSet can cause allocation pressure, GC pauses, or out-of-memory errors. Do not use `CachedRowSet` to hold an entire large table merely to enable offline interaction.

Common mitigation measures:

1. **Limit result sets in SQL:** `WHERE`, `ORDER BY`, pagination, or filtering by business key.
2. **Select only needed columns:** especially avoid loading large `BLOB`/`CLOB` values when the UI only needs summary fields.
3. **Measure memory and `populate` time:** cost depends on data size and how the provider stores values, not just row count.
4. **Control concurrent live RowSets:** each open tab or user session holding its own copy can rapidly multiply memory usage.
5. **Close RowSets when finished:** especially when data carries auxiliary resources or the provider retains references.

`CachedRowSet` has pagination methods such as `setPageSize(...)`, `nextPage()`, and `previousPage()`, but behavior and data source setup must be configured properly and remain provider-dependent. **Do not assume that merely calling `setPageSize(100)` before `populate(rs)` provides safe server-side pagination without holding connections.** When true pagination is required, querying SQL page by page with `LIMIT/OFFSET` or keyset pagination per DBMS is often clearer.

When paginating, keep a stable `ORDER BY` over a unique key and account for concurrent changes making pages slightly inconsistent across reads. This is not a flaw unique to `CachedRowSet`; it is a query design and isolation-level concern.

## 10. Comparing `CachedRowSet` with `List<record>` and `ResultSet`

| Criterion | Direct `ResultSet` | `CachedRowSet` | `List<record>` |
| --- | --- | --- | --- |
| Needs open connection/JDBC state while traversing? | Usually yes | No after population | No |
| JDBC-style cursor traversal | Yes | Yes | No; standard Java iteration |
| Has JDBC column metadata | Yes | Yes | Usually unnecessary |
| Local data editing | Depends on ResultSet type | Yes via `updateXxx`, `updateRow`, ... if provider supports | Immutable records; create new values instead of mutating in place |
| Sync changes back to DB | Via direct SQL or updatable ResultSet | Has `acceptChanges` depending on provider | Repository writes explicit update SQL |
| Concurrency control | Per query/transaction | Depends on provider and conflict policy | Explicitly determined by repository/SQL |
| Memory cost for many rows | Can stream incrementally per driver | Holds data copy | Holds mapped Java objects |
| JDBC coupling | High | Still uses JDBC-style API | Low, fits domain/service/API layers |

If the user only needs to view an order list after the connection closes, **mapping `ResultSet` to an immutable `List<OrderSummary>`** is usually easier to maintain. `CachedRowSet` shines when the application genuinely wants **a copy with metadata, cursor, and modification state**, such as data tools, desktop screens, or workflows staging multi-row edits prior to sync.

In modern web systems, storing `CachedRowSet` directly in HTTP sessions for many users can cause memory pressure and shared-state bugs. Design DTOs, update APIs, and version checking instead of assuming RowSet is the central data model.

## 11. Common Mistakes and Misconceptions

| Misconception or Bug | Consequence | Fix |
| --- | --- | --- |
| Keeping source `ResultSet` to read after closing connection | Cursor may no longer be valid | Call `cached.populate(rs)` before closing source resources |
| Treating `updateRow()` as a DB update | UI reports save succeeded while DB is unchanged | Distinguish local edit from successful `acceptChanges` |
| Omitting target table or key columns when syncing | Provider cannot identify which row to update | Configure `setTableName`, `setKeyColumns`, or use explicit SQL |
| Using 0-based column index in `setKeyColumns` | JDBC indexes columns starting from 1 | Check SELECT order and use 1-based indices |
| Assuming every provider supports `acceptChanges` | May be rejected or update unexpectedly | Test with exact RowSet provider/driver/schema |
| Passing a Connection from a larger transaction to `acceptChanges` | Provider may commit/rollback unexpectedly | Use an independent transaction or control SQL in repository |
| Two users edit the same row and last write silently wins | Lost updates or unhandled conflicts | Detect conflicts, reconcile, or use explicit version check |
| Populating an entire table into a RowSet | High RAM usage, long load times | Filter queries and paginate explicitly |
| Treating `CachedRowSet` as durable storage | Edits are lost if app stops before sync | Design separate durable offline storage |
| Sharing a mutable RowSet across threads | Cursor and update state race | Do not share mutable RowSets without explicit synchronization |
| Opening a RowSet and forgetting to close it | Retains unnecessary resources | Use `try-with-resources` and define ownership |
| Assuming the copy holds the latest data | DB may have changed while offline | Reload or reconcile versions when synchronizing |

### Information Security for Offline Data

`CachedRowSet` creates an additional copy of data in application memory. For personal or sensitive data, control the queried column set, copy retention duration, application-layer authorization, and export operations. Do not assume RowSet automatically encrypts data or enforces DB access controls once disconnected.

If user A may only view customer A's notes, keeping data in memory does not automatically enforce authorization for subsequent edits or syncs. When writing back to the DB, the system must still validate permissions and data scope per business rules.

## 12. Testing Against a Real DB and RowSet Provider

Mocking `CachedRowSet` to pass `next()` does not prove synchronization works. An integration test suite should include both offline operations and post-sync verification using **a fresh connection**.

| Scenario | Test Action | Expected Outcome |
| --- | --- | --- |
| Load two notes | `populate(rs)` while source connection is open | RowSet holds exact two rows and column metadata |
| Read after closing source connection | Create RowSet, exit repository, call `beforeFirst`/`next` | Loaded values remain readable |
| Edit RowSet without syncing | `updateString` + `updateRow`, then read DB via another connection | Copy has new value; DB still holds old value |
| Edit and sync successfully | Configure table/key, call `acceptChanges(connection)` | Re-reading DB shows change, if provider supports it |
| Sync when DB row was deleted | Populate, delete row on another connection, then `acceptChanges` | Error or conflict detected per provider capability; never pretend success |
| Two users edit one row | Populate two RowSets, sync A then B | Verify real provider conflict detection |
| Missing or wrong key columns | Call sync with wrong key configuration | Error reported; wrong row not updated |
| `NULL` in nullable column | Read/write nullable value per schema | Distinguish `NULL` from default values |
| Load large result set | Measure heap, duration, and GC of `populate` | Understand limits before production rollout |
| No network during sync | Edit copy, then attempt `acceptChanges` while DB is unavailable | Record sync failure; do not report saved |

### Minimal Test Illustrating Disconnection

```java
try (CachedRowSet notes = repository.loadForCustomer(42L)) {
    // Repository has already closed its Connection.
    notes.beforeFirst();

    int count = 0;
    while (notes.next()) {
        count++;
        System.out.println(notes.getString("note_text"));
    }
    System.out.println("Cached rows = " + count);
}
```

This test only verifies **offline reading**. To test synchronization, perform `updateRow()`, call properly configured `acceptChanges`, and re-read the DB through another connection. Also test cases where another party modified data after the RowSet was populated—not just the single-user happy path.

## 13. Self-Check Exercises

**Exercise 1 — Distinguishing two connections.** A repository populates a `CachedRowSet` via `populate(rs)` and then closes `ResultSet`, `PreparedStatement`, and `Connection`. Can the caller still re-read notes from the RowSet using `beforeFirst()` and `next()`? Why?

**Answer:** Yes, provided `populate` succeeded and the RowSet remains open. The rows are already in memory; the RowSet's cursor does not need the source connection to re-traverse them.

**Exercise 2 — Is editing the same as saving?** A user changes `note_text` and calls `updateRow()`, without calling `acceptChanges()`. Is the DB guaranteed to be updated?

**Answer:** No. `updateRow` records the change locally; the DB is modified only by a subsequent synchronization step or an executed and committed SQL statement.

**Exercise 3 — Row key.** A `CachedRowSet` is populated from `SELECT note_id, customer_id, note_text, revision`. To use `note_id` as the key, should you call `setKeyColumns(new int[] {0})` or `setKeyColumns(new int[] {1})`?

**Answer:** Use `{1}` because column indices in JDBC are 1-based. You also need `setTableName` and appropriate provider sync support.

**Exercise 4 — Two editors.** A and B load the same original note, A syncs changes first, and B syncs next. Can B's sync always be assumed to succeed and overwrite A?

**Answer:** No. Conflicts must be handled according to the provider and business policy; when uncertain, reject/reconcile rather than blindly overwriting.

**Exercise 5 — External transaction.** A service is running a transaction updating orders, inventory, and notes. Should you pass that same `Connection` into `CachedRowSet.acceptChanges(connection)` without knowing whether the provider commits?

**Answer:** No. The sync mechanism may manage commit/rollback; verify first or use `PreparedStatement` on the service-owned connection to preserve transaction boundaries.

**Exercise 6 — Choosing a tool.** An API only needs to return a list of `note_id` and `note_text` for display, with no offline editing. Is `CachedRowSet` or an immutable `List<NoteSummary>` usually more suitable?

**Answer:** `List<NoteSummary>` is usually simpler and less coupled to JDBC. `CachedRowSet` makes sense when RowSet-style navigation, metadata retention, or copy editing/syncing is needed.

**Exercise 7 — Pagination.** Why might populating one million rows into `CachedRowSet` be unsuitable even if it avoids keeping a connection open for a long time?

**Answer:** The RowSet holds data in application memory, increasing RAM usage and GC pressure. Limit queries, measure actual load, and use SQL pagination or another processing strategy.

**Exercise 8 — Persistence across sessions.** A user edits a RowSet while offline and closes the application before syncing. Does `CachedRowSet` automatically ensure the changes remain when the app reopens?

**Answer:** No. An in-memory copy is not durable offline storage; working across sessions requires designing dedicated state persistence and synchronization.

## Summary

`CachedRowSet` in JDBC helps **copy data from a `ResultSet` into memory to continue reading and editing after closing the source connection**. Create the RowSet via `RowSetProvider`, populate it with `populate(rs)` while the query result is open, then transfer ownership of the RowSet to the caller and close it when finished. Edits made via `updateXxx`, `updateRow`, `insertRow`, or `deleteRow` remain only on the copy until synchronized successfully. `acceptChanges(Connection)` depends on the RowSet provider, table/key metadata, and DB state; concurrency conflicts must be handled explicitly, especially since the provider may control transactions on the sync connection. Choose `CachedRowSet` when you genuinely need **an offline stateful copy**, whereas for read-only queries or tightly controlled updates, `List<record>` and explicit `PreparedStatement`s are usually easier to maintain.
