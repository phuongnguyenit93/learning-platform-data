# Inserting, Deleting, and Refreshing Rows via the ResultSet API

In JDBC, `ResultSet` is normally used to **read** data: call `executeQuery()`, move the cursor with `next()`, and retrieve values with `getString()`, `getLong()`, or `getObject()`. However, JDBC also defines an **updatable ResultSet**, which allows editing, **inserting**, **deleting**, and **refreshing** a row directly through the `ResultSet` API when supported by the driver and query.

This lesson belongs to the **Advanced ResultSets** chapter of the **JDBC** module. The focus is `moveToInsertRow()`, `insertRow()`, `deleteRow()`, and `refreshRow()`, while distinguishing these operations from `updateXxx()`/`updateRow()`. Examples use `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and standard JDBC transactions so you understand the **usage conditions, data impact, and practical deployment limitations**.

> **Important rule:** Not every `ResultSet` can modify data. A query returning a `ResultSet` does not mean the driver allows calling `insertRow()` or `deleteRow()`. Always request the proper mode, check support, and keep a fallback using parameterized SQL `INSERT`/`DELETE`.

## 1. How Do Readable and Updatable ResultSets Differ?

JDBC separates two groups of attributes when creating a `Statement` or `PreparedStatement`:

| Group | Typical values | Meaning |
| --- | --- | --- |
| **Cursor type** (*result set type*) | `TYPE_FORWARD_ONLY` | Typically iterates forward via `next()`; lacks backward scrolling like a scrollable cursor. |
| | `TYPE_SCROLL_INSENSITIVE` | Can move back and forth; visibility of changes from other transactions is limited per driver behavior. |
| | `TYPE_SCROLL_SENSITIVE` | Can move back and forth and potentially reflect some changes; actual visibility depends on driver/DBMS. |
| **Updatability** (*concurrency*) | `CONCUR_READ_ONLY` | Disallows row-write operations through the `ResultSet`. |
| | `CONCUR_UPDATABLE` | Allows requesting row edits/inserts/deletes if supported by **the specific query** and driver. |

These two attribute groups are **independent in purpose**. A scrollable `ResultSet` is not automatically updatable; conversely, updatability does not mean it immediately sees all concurrent changes from other connections.

Example requesting a scrollable and updatable `ResultSet`:

```java
String sql = "SELECT id, full_name, email FROM contacts";
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             sql,
             ResultSet.TYPE_SCROLL_INSENSITIVE,
             ResultSet.CONCUR_UPDATABLE);
     ResultSet rs = ps.executeQuery()) {

    System.out.println("Actual type: " + rs.getType());
    System.out.println("Actual concurrency: " + rs.getConcurrency());
}
```

This snippet assumes `dataSource` and required JDBC imports are present. Some drivers may **downgrade** the request to `CONCUR_READ_ONLY` or another type, possibly emit an `SQLWarning`, or throw `SQLException`. Therefore, read `rs.getConcurrency()` and `rs.getType()` rather than treating the two arguments passed to `prepareStatement` as a final guarantee.

### Conditions for a Query to Be Updatable

A simple query selecting columns from a **single table**, containing a **primary key or row identifier** and the columns to edit, generally has a higher chance of driver support:

```sql
SELECT id, full_name, email
FROM contacts
WHERE id = ?;
```

Conversely, the following queries are often unsuitable for an updatable `ResultSet`, depending on the DBMS:

- Multi-table `JOIN`, `UNION`, `DISTINCT`, `GROUP BY`, or aggregate functions;
- Computed columns or expressions that do not map unambiguously to a writable column;
- Missing key/row identifier for the driver to construct the corresponding `UPDATE`/`DELETE`;
- Read-only views or queries restricted by the connection account's privileges.

There is no universal SQL rule that "any single-table `SELECT` is guaranteed updatable." Some drivers require extra syntax such as `FOR UPDATE`, selecting the full primary key, or using a different cursor type; some do not support cursor inserts/deletes even when they support standard queries.

## 2. Checking Support Before Use

`DatabaseMetaData` provides APIs to ask whether the driver/DBMS supports combining a cursor type and updatability:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class UpdatableResultSetSupport {
    public static void inspect(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData md = connection.getMetaData();

            int type = ResultSet.TYPE_SCROLL_INSENSITIVE;
            int concurrency = ResultSet.CONCUR_UPDATABLE;

            System.out.println("Supports cursor type: "
                    + md.supportsResultSetType(type));
            System.out.println("Supports type + concurrency: "
                    + md.supportsResultSetConcurrency(type, concurrency));
            System.out.println("Own cursor updates visible: "
                    + md.ownUpdatesAreVisible(type));
            System.out.println("Own cursor inserts visible: "
                    + md.ownInsertsAreVisible(type));
            System.out.println("Deleted rows detected: "
                    + md.deletesAreDetected(type));
        }
    }
}
```

`supportsResultSetConcurrency(type, concurrency)` is very useful for checking general capability, but **does not prove a specific query is updatable**. After opening the `ResultSet`, you must still check `getConcurrency()` and handle `SQLException` when calling write methods.

APIs like `ownInsertsAreVisible(type)`, `ownDeletesAreVisible(type)`, `updatesAreDetected(type)`, or `deletesAreDetected(type)` describe the **change visibility/detection capability of the result set**. They are not promises that a record automatically appears at the current iteration position after `insertRow()` or that `rowDeleted()` always returns `true` across every driver.

### Checking Actual Mode

In practical examples, it helps to have a guard helper:

```java
import java.sql.ResultSet;
import java.sql.SQLException;

static void requireUpdatable(ResultSet rs) throws SQLException {
    if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
        throw new SQLException(
                "Actual ResultSet does not support CONCUR_UPDATABLE");
    }
}
```

This is a Java method placed inside a class. If the driver does not support it, the application can fall back to a `PreparedStatement` with SQL `INSERT`, `UPDATE`, or `DELETE`, rather than calling `insertRow()` and failing cryptically.

## 3. Schema and Operations to Distinguish

We use a sample table:

```sql
CREATE TABLE contacts (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL
);
```

The example explicitly supplies `id` on insert so it does not rely on DBMS-specific key-generation rules. In real applications, `id` may be auto-generated, in which case cursor handling on an updatable `ResultSet` and reading generated keys must be checked separately with the driver; do not assume `ResultSet.insertRow()` works like `PreparedStatement.getGeneratedKeys()`.

Methods to remember:

| Operation | API | Cursor position | Main effect |
| --- | --- | --- | --- |
| **Prepare insert** | `moveToInsertRow()` | Moves to the special insert row (*insert row*). | Does not insert into DB yet; prepares value buffer for the new row. |
| **Set columns on insert row** | `updateLong(...)`, `updateString(...)`, ... | On the insert row. | Assigns values to the new row's buffer. |
| **Insert** | `insertRow()` | On the insert row. | Requests the DB to insert a row from the supplied values. |
| **Return to previous cursor** | `moveToCurrentRow()` | After the insert operation. | Returns the cursor to the position prior to `moveToInsertRow()`. |
| **Delete** | `deleteRow()` | Must be on a real row. | Requests the DB to delete the current row. |
| **Refresh** | `refreshRow()` | Must be on a real row, not the insert row. | Attempts to re-fetch the row's values from the DB per driver/isolation semantics. |
| **Edit existing row** | `updateXxx(...)` then `updateRow()` | On a real row. | Prepares modified values, then sends updates for the current row. |

`updateXxx(...)` only sets values in the `ResultSet` buffer. When on the **insert row**, use `insertRow()` to insert; when on the **current row**, use `updateRow()` to apply changes. Calling `updateString()` and omitting `insertRow()`/`updateRow()` **does not persist data**.

## 4. Inserting a Row: moveToInsertRow and insertRow

Standard sequence:

```mermaid
flowchart TD
    A[Open ResultSet with CONCUR_UPDATABLE] --> B[Check getConcurrency]
    B --> C[moveToInsertRow]
    C --> D[updateXxx for columns to write]
    D --> E[insertRow]
    E --> F[moveToCurrentRow]
    F --> G[commit if managing transaction]
```

Concrete example:

```java
String sql = "SELECT id, full_name, email FROM contacts";

try (PreparedStatement ps = connection.prepareStatement(
             sql,
             ResultSet.TYPE_SCROLL_INSENSITIVE,
             ResultSet.CONCUR_UPDATABLE);
     ResultSet rs = ps.executeQuery()) {

    if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
        throw new SQLException("Cursor does not allow row insertion");
    }

    rs.moveToInsertRow();
    rs.updateLong("id", 101L);
    rs.updateString("full_name", "Nguyễn Minh");
    rs.updateString("email", "minh@example.test");
    rs.insertRow();
    rs.moveToCurrentRow();
}
```

This snippet assumes `connection` is open, has `INSERT` privileges, and the `SELECT` query is simple enough for the driver to support an updatable `ResultSet`. It uses an unfiltered query solely for a **small-table practice exercise**; in applications with many rows, consider the cost of loading the `ResultSet` and prefer `INSERT` via `PreparedStatement`.

**Details easily overlooked:**

1. `moveToInsertRow()` moves to the insert-row buffer, **not** to an existing row in the table.
2. Required columns must be given values, unless auto-generated by the DBMS or having appropriate defaults. Violating `NOT NULL`, primary keys, foreign keys, or privileges throws `SQLException`.
3. `insertRow()` performs the insert. If the transaction has `autoCommit=false`, the change remains in the transaction until `commit()`.
4. `moveToCurrentRow()` returns the cursor to its pre-insert position, but does not guarantee the newly inserted row appears in the rows currently being iterated. Visibility/detection of inserted rows depends on `ResultSet` type, DBMS, and driver.
5. After an error in `insertRow()`, resources can be closed via `try-with-resources`; if a transaction is open, you must `rollback()` per caller policy. Do not assume partial results vanish automatically.

When inserting multiple rows or retrieving generated keys, `PreparedStatement` with a parameterized `INSERT` and `Statement.RETURN_GENERATED_KEYS` (when supported by the driver) is usually easier to control.

## 5. Deleting a Row: deleteRow

`deleteRow()` affects the **current row** of the `ResultSet`. To delete specifically contact `id = 202`, query by primary key first and delete only after `rs.next()` has positioned the cursor onto that row:

```java
String sql = "SELECT id, full_name, email "
           + "FROM contacts WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(
             sql,
             ResultSet.TYPE_SCROLL_INSENSITIVE,
             ResultSet.CONCUR_UPDATABLE)) {
    ps.setLong(1, 202L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
            throw new SQLException("Cursor does not allow deleting rows");
        }
        if (rs.next()) {
            rs.deleteRow();
            // If DBMS/transaction permits, row id=202 has been deleted.
        } else {
            // No matching row: do not call deleteRow().
        }
    }
}
```

**Post-delete note:** cursor state immediately after `deleteRow()` can vary by `ResultSet` type and driver. Do not continue assuming `getString(...)` on the deleted row still returns valid data, nor treat `rs.rowDeleted()` as a portable confirmation mechanism across all drivers. If you need to keep iterating, reposition the cursor as supported by the driver or open a new query.

Deleting via `ResultSet` remains subject to DBMS constraints. Foreign keys can prevent deletion; triggers can have side effects; another transaction may hold locks causing waits or failures. When deleting by primary key, explicit SQL is usually easier to express:

```sql
DELETE FROM contacts WHERE id = ?;
```

With `PreparedStatement.executeUpdate()`, a result of `0` means no rows matched and `1` means one row was reported affected (assuming `id` is the primary key). That provides a clearer contract for a single-record delete API; `ResultSet`-based deletion fits when the application is already working with an updatable cursor for a specific reason.

## 6. Refreshing a Row: refreshRow

`refreshRow()` is used when you need to **ask the driver to refresh the current row's values from the database**. It does not insert, does not delete, and is not an `UPDATE` statement. Example:

```java
String sql = "SELECT id, full_name, email "
           + "FROM contacts WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(
             sql,
             ResultSet.TYPE_SCROLL_INSENSITIVE,
             ResultSet.CONCUR_UPDATABLE)) {
    ps.setLong(1, 101L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            String before = rs.getString("email");
            rs.refreshRow();
            String after = rs.getString("email");

            System.out.println("Before: " + before);
            System.out.println("After refresh: " + after);
        }
    }
}
```

With a driver supporting `refreshRow()`, this call requests refreshing the data of the current row. **Do not claim `after` must differ from `before`**: if there were no changes, or the transaction isolation level still exposes the same snapshot, the two values may be identical. If the row was concurrently deleted, the driver may throw `SQLException` or follow its own rules for observing deleted rows.

### Refresh Is Not "Reload the Entire ResultSet"

| Operation | What gets refreshed? |
| --- | --- |
| `refreshRow()` | **The current row** on which the cursor stands, per driver capability. |
| Re-running `executeQuery()` | Executes a **new query**, potentially receiving a different row set depending on SQL criteria and isolation level. |
| `rowUpdated()`/`rowDeleted()` | Status-reporting API if the driver has detection capability; **does not** reload data itself. |
| `cancelRowUpdates()` | Discards pending buffered changes on the current row; **does not** replace transaction `rollback()`. |

Do not call `refreshRow()` while the cursor is on the `insert row`; it requires a real row. Calling it after `updateString(...)` but **before `updateRow()`** can lose buffered changes, because refresh re-fetches the row's values. Choose deliberately between **canceling the buffer** via `cancelRowUpdates()` and **refreshing from the DB** via `refreshRow()`.

If you need to guarantee reading the **latest committed value**, consider the active isolation level (`READ_COMMITTED`, `REPEATABLE_READ`, etc.) and how the DBMS implements snapshots. `refreshRow()` does not automatically bypass transaction isolation or locking rules.

## 7. Complete Java Example: A Repository Using All Three Operations

The example below groups the three operations into one class. **The caller owns the `Connection` and transaction**, so the repository never calls `commit` or `rollback` on its own. This enables placing multiple operations in a single unit of work, while requiring the caller to end the transaction explicitly.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class UpdatableContactRepository {
    private static final int TYPE = ResultSet.TYPE_SCROLL_INSENSITIVE;
    private static final int MODE = ResultSet.CONCUR_UPDATABLE;

    private static void requireUpdatable(ResultSet rs)
            throws SQLException {
        if (rs.getConcurrency() != MODE) {
            throw new SQLException("ResultSet downgraded to READ_ONLY");
        }
    }

    public void insert(Connection connection, long id,
                       String fullName, String email) throws SQLException {
        Objects.requireNonNull(connection);
        Objects.requireNonNull(fullName);
        Objects.requireNonNull(email);
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        // Unfiltered query only for small contacts table example.
        String sql = "SELECT id, full_name, email FROM contacts";
        try (PreparedStatement ps = connection.prepareStatement(sql, TYPE, MODE);
             ResultSet rs = ps.executeQuery()) {
            requireUpdatable(rs);

            rs.moveToInsertRow();
            rs.updateLong("id", id);
            rs.updateString("full_name", fullName);
            rs.updateString("email", email);
            rs.insertRow();
            rs.moveToCurrentRow();
        }
    }

    public boolean deleteById(Connection connection, long id)
            throws SQLException {
        Objects.requireNonNull(connection);
        String sql = "SELECT id, full_name, email "
                   + "FROM contacts WHERE id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql, TYPE, MODE)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                requireUpdatable(rs);
                if (!rs.next()) {
                    return false;
                }
                rs.deleteRow();
                return true;
            }
        }
    }

    public Optional<Contact> refreshById(Connection connection, long id)
            throws SQLException {
        Objects.requireNonNull(connection);
        String sql = "SELECT id, full_name, email "
                   + "FROM contacts WHERE id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql, TYPE, MODE)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                requireUpdatable(rs);
                if (!rs.next()) {
                    return Optional.empty();
                }
                rs.refreshRow();
                return Optional.of(new Contact(
                        rs.getLong("id"),
                        rs.getString("full_name"),
                        rs.getString("email")));
            }
        }
    }

    public static final class Contact {
        public final long id;
        public final String fullName;
        public final String email;

        public Contact(long id, String fullName, String email) {
            this.id = id;
            this.fullName = fullName;
            this.email = email;
        }
    }
}
```

Service invocation snippet using `DataSource`:

```java
UpdatableContactRepository repository = new UpdatableContactRepository();

try (Connection connection = dataSource.getConnection()) {
    // This example owns its transaction; do not use inside a transaction
    // already managed by a framework/transaction manager.
    if (!connection.getAutoCommit()) {
        throw new SQLException("Example requires initial autoCommit=true");
    }
    connection.setAutoCommit(false);

    try {
        repository.insert(connection, 101L,
                "Nguyễn Minh", "minh@example.test");

        Optional<UpdatableContactRepository.Contact> current =
                repository.refreshById(connection, 101L);
        if (current.isEmpty()) {
            throw new SQLException("Newly inserted row not found");
        }

        // Separate example: delete an old contact if it exists.
        repository.deleteById(connection, 202L);

        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
```

This is an illustrative method body: `dataSource` is already provided; it assumes the `contacts` table exists, the driver supports the requested cursor type, and ID `101` does not exist yet. If `commit()` loses the connection, the commit outcome may be indeterminate; a subsequent `rollback()` does not conclusively prove all changes went unwritten. In real production systems, use business keys/idempotency and pool connection reset/eviction policies when transaction state is unknown.

**Do not hold a transaction open while a user fills out a form.** The example bundles operations into a short server-side transaction; web applications should not borrow a connection and wait for user input. For simple CRUD operations, parameterized SQL is usually cleaner and gives clearer control over updated row counts.

## 8. When to Choose PreparedStatement SQL Instead of Updatable ResultSet?

Both approaches achieve the same goal with different contracts:

| Criterion | Updatable `ResultSet` | SQL with `PreparedStatement` |
| --- | --- | --- |
| **Operations** | `moveToInsertRow`/`insertRow`, `deleteRow`, `refreshRow`. | Explicit `INSERT`, `DELETE`, `SELECT`, or `UPDATE`. |
| **Driver requirements** | Support for `CONCUR_UPDATABLE` for the cursor type **and the specific query**. | Standard SQL/parameter type support; usually more portable and easier to control. |
| **Determining changed rows** | Primarily relies on cursor position and exceptions; insert/delete APIs return no `int` count. | `executeUpdate()` returns the number of rows reported affected. |
| **Generated keys** | Behavior of inserting and reading auto-generated values depends on driver. | Provides `RETURN_GENERATED_KEYS` when supported by the driver. |
| **Conditional updates by version** | Depends on query conditions and cursor capabilities; does not fit every optimistic locking model. | Easily expresses `UPDATE ... WHERE id=? AND version=?`. |
| **Maintaining a cursor** | Must keep `ResultSet`, `Statement`, and `Connection` open during operations. | Can run each short statement and close resources immediately. |

More portable SQL example for the two operations:

```java
String insertSql = "INSERT INTO contacts (id, full_name, email) "
                 + "VALUES (?, ?, ?)";
try (PreparedStatement ps = connection.prepareStatement(insertSql)) {
    ps.setLong(1, 101L);
    ps.setString(2, "Nguyễn Minh");
    ps.setString(3, "minh@example.test");
    int inserted = ps.executeUpdate();
    if (inserted != 1) {
        throw new SQLException("INSERT did not affect exactly one row");
    }
}

String deleteSql = "DELETE FROM contacts WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(deleteSql)) {
    ps.setLong(1, 202L);
    int deleted = ps.executeUpdate();
    System.out.println("Rows deleted: " + deleted);
}
```

Both snippets assume `connection` is present and its transaction is managed by the caller. `PreparedStatement` does not eliminate concurrency conflicts by itself; for business logic needing version verification, use `WHERE id=? AND version=?` or appropriate SQL constraints.

**When is an updatable ResultSet useful?** When building a desktop application or admin tool backed by a simple row cursor with a tested driver, and wanting to tie actions on the **selected row** directly to DB updates. For high-throughput Java services, primary-key CRUD, and concurrency handling, parameterized SQL is usually the easier-to-operate default.

## 9. Isolation, Data Refreshing, and Concurrency Control

Common misconceptions when using `refreshRow()`:

1. **"Refresh always sees the latest data."** Not true in all transactions. Under `REPEATABLE_READ` or other snapshot mechanisms, the transaction may continue seeing the same data version; with locks, the operation may wait or fail.
2. **"Refresh automatically locks the row to prevent further edits."** Not true. `refreshRow()` re-reads the row per driver semantics; it is not a universal JDBC exclusive-locking contract.
3. **"After insertRow, the new row always appears when calling next()."** Not true. Visibility of newly inserted rows on the current cursor depends on the driver/`ResultSet` type.
4. **"DeleteRow resolves all conflicts."** Not true. If someone else modified or deleted the row, the DBMS/driver may react differently; do not assume optimistic locking is guaranteed.
5. **"Calling updateString has already saved the email."** Not yet. You must call `updateRow()` on a real row or `insertRow()` on the insert row.

When business logic must prevent **lost updates**, prefer conditional updates:

```sql
UPDATE contacts
SET email = ?, version = version + 1
WHERE id = ? AND version = ?;
```

This example requires an additional `version` column on the table; it illustrates a **concurrency control pattern**, not something that runs directly on the initial `contacts` table lacking a `version` column. Checking and incrementing the version in the same `UPDATE` statement detects stale-snapshot update requests via the row count returned by `executeUpdate()`.

Do not try to combine an updatable `ResultSet` with modifying the same row from multiple threads on **the same connection**. A `Connection` and its statement/result set objects generally do not carry a thread-safe concurrent-use contract; coordination of connections, transactions, and locks must be designed explicitly.

## 10. Errors, Limitations, and Testing Checklist

Scenarios to test on the **exact DBMS and driver version** of your deployment environment:

| Test | Expectation or interpretation |
| --- | --- |
| `supportsResultSetConcurrency(TYPE_SCROLL_INSENSITIVE, CONCUR_UPDATABLE)` returns `false`. | Do not use the updatable ResultSet path; switch to parameterized SQL or adjust modes if supported. |
| Requested `CONCUR_UPDATABLE` but `rs.getConcurrency()` is `CONCUR_READ_ONLY`. | The driver returned an unsuitable actual mode; do not call `insertRow()`/`deleteRow()`. |
| Simple single-table `SELECT` with primary key. | Test insert/delete/refresh and inspect data after commit; do not treat it as guaranteed across every driver. |
| Query containing `JOIN` or `GROUP BY`. | Usually non-updatable; check metadata/actual mode and handle `SQLException`. |
| `insertRow()` missing `NOT NULL` column or duplicate primary key. | DBMS may reject with `SQLException`; must roll back if part of a multi-step transaction. |
| `deleteRow()` before the cursor is on a real row. | Invalid; check `rs.next()` first. |
| `refreshRow()` while cursor is on the insert row or after deleting a row. | Invalid / no reliable current row; do not call. |
| Row modified by another transaction between read and refresh. | Outcome depends on isolation/driver; test seeing fresh data or conflict errors. |
| Update or delete followed by `rollback()`. | On transactional DBMSs, uncommitted changes must be undone; verify with a fresh query. |
| No rows in `ResultSet` because `WHERE` matched nothing. | `deleteRow()` cannot delete a non-existent row; `insertRow()` may still work on an updatable cursor if the driver supports inserting on an empty result. |

**When encountering `SQLException`**, record `SQLState` and `getErrorCode()` (if present), not just `getMessage()`. For `SQLWarning` after creating a statement, check `getWarnings()` to see if the driver warned about downgrading result set capabilities; warnings do not replace checking `rs.getConcurrency()`.

A `ResultSet` may hold server resources or snapshots. Avoid keeping updatable cursors open while waiting for user input, making HTTP calls, downloading large files, or running CPU-heavy work. Use `try-with-resources` to close `ResultSet`, `PreparedStatement`, and `Connection` within proper lifecycles; if your application uses a transaction manager, do not manually toggle `autoCommit` on framework-managed connections.

## 11. Practice Exercises

Suppose the database has a table:

```sql
CREATE TABLE tasks (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(30) NOT NULL
);
```

You need to build a JDBC administration tool allowing adding a task, deleting a selected task, and refreshing a task's status on screen.

1. When creating the `PreparedStatement`, which `ResultSet` type and concurrency should you request to navigate back through rows and insert/delete? Which methods must you check after `executeQuery()`?
2. Write the minimal sequence of JDBC calls to insert task `id=501` with `title='Check order'`, `status='OPEN'` using an updatable `ResultSet`.
3. Before `deleteRow()`, what condition must hold for the cursor position? After deletion, can you assert that the cursor still points to a valid row or that `rowDeleted()` is always `true`?
4. How does `refreshRow()` differ from re-running `executeQuery()`? When a transaction uses a snapshot, can you assume refresh always sees updates just committed from another connection?
5. If the driver does not support `CONCUR_UPDATABLE` for your query, write the alternative using `INSERT`/`DELETE` and explain the benefit of `executeUpdate()`'s row count.
6. If three operations—inserting, deleting, and updating the status column—must succeed together, how should `setAutoCommit(false)`, `commit()`, and `rollback()` be used?

**Guided answers:** (1) Request e.g. `TYPE_SCROLL_INSENSITIVE` and `CONCUR_UPDATABLE`, then check `rs.getConcurrency()`, `rs.getType()`, and the query's actual behavior. (2) `moveToInsertRow()` → `updateLong("id", 501L)` → `updateString("title", ...)` → `updateString("status", "OPEN")` → `insertRow()` → `moveToCurrentRow()`. (3) Must be on a real row after `rs.next()`; post-delete state depends on driver. (4) Refresh affects only the current row, whereas a new query can produce a different result set; isolation may restrict observable changes. (5) Use `PreparedStatement` with SQL and `executeUpdate()` to verify row counts. (6) Open a short transaction, commit only after all operations succeed, and roll back on error while preserving the root cause.

**Key takeaway:** To **insert** a row through `ResultSet`, use `moveToInsertRow()` → `updateXxx()` → `insertRow()` → `moveToCurrentRow()`. To **delete**, position on a real row and call `deleteRow()`. To **refresh**, call `refreshRow()` on the current row without assuming it bypasses isolation or re-runs the entire query. All of this works only when the driver/query supports `CONCUR_UPDATABLE`; for most business CRUD operations, `PreparedStatement` with parameterized SQL remains clearer, easier to test, and more portable.
