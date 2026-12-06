# Choosing Between RowSet and Mapping to Application Objects

## 1. Two Ways to Carry Query Results Out of the JDBC Layer

In Java applications using **JDBC** to access relational databases, the repository layer typically obtains a `Connection` from a `DataSource`, executes parameterized SQL with `PreparedStatement`, and reads rows from a `ResultSet`. A design question arises when the business layer, UI, or background task needs to **use the data after the repository has already closed the connection**.

There are two primary approaches:

1. **Offline RowSet (*disconnected RowSet*)**, typically `CachedRowSet`: copies the rows and metadata of a `ResultSet` into an object with a JDBC-like cursor interface. The caller can iterate, move the cursor, and—with some implementations—edit the copy without keeping a DB connection open.
2. **Mapping to application objects**: reads each row and constructs a `record`, DTO, or domain object, such as `List<WorkOrderView>`; the business layer works with Java models rather than column names and `ResultSet` methods.

Both can decouple fetched data from the connection lifecycle. However, they have very different **contracts, overhead, and schema coupling**.

For example, a work-order management system may need to list hundreds of orders for offline viewing, occasionally editing statuses and submitting changes. A generic data administration tool may want to render dynamic columns; a business service needs strong types and state rules. These two needs do not necessarily call for the same return type.

**Lesson objectives:** distinguish `CachedRowSet` from `ResultSet` and `JdbcRowSet`; evaluate choosing a RowSet versus a DTO/domain object; write examples with `DataSource`, `PreparedStatement`, `ResultSet`, and `RowSetProvider`; understand resource lifecycles, memory, stale data, synchronization, and conflicts; and apply a testable decision process.

## 2. What Is RowSet and Which Types Are Truly Offline?

`javax.sql.RowSet` is a JDBC interface extending `java.sql.ResultSet`, enabling components to work with a row-set model. Common implementation interfaces live in the `javax.sql.rowset` package.

| Type | Key Characteristics | Can Disconnect? | Suitable Scenarios |
|---|---|---|---|
| `JdbcRowSet` | Wraps a live connected `ResultSet`, providing the RowSet interface and events | **No** in the sense of an offline snapshot; needs a connection while operating | Components needing a connected JDBC cursor and RowSet listeners |
| `CachedRowSet` | Stores a copy of rows and metadata in memory; allows traversal after closing connection | **Yes** once data is loaded | Small/medium result snapshots, table viewers, temporary edits |
| `WebRowSet` | Extends `CachedRowSet` with XML read/write representation | **Yes** | Exchange under controlled XML contracts; watch sensitive data |
| `FilteredRowSet` | Extends `WebRowSet`, filtering rows in Java via `Predicate` | **Yes** | Display filtering after loading; does not replace `WHERE` for security |
| `JoinRowSet` | Combines RowSets by match columns per implementation support | Usually operates on loaded data | Joining small datasets in support tools; does not replace large-scale SQL JOINs |

The JDK provides RowSet creation via `RowSetProvider.newFactory()`:

```java
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.JdbcRowSet;
import javax.sql.rowset.RowSetFactory;
import javax.sql.rowset.RowSetProvider;

RowSetFactory factory = RowSetProvider.newFactory();
CachedRowSet snapshot = factory.createCachedRowSet();
JdbcRowSet connected = factory.createJdbcRowSet();

// Both newly created objects contain no data yet.
// Close resources promptly after use.
snapshot.close();
connected.close();
```

The standard classes belong to Java module `java.sql.rowset` when using modular Java. Never equate every `RowSet` with an offline snapshot: **`JdbcRowSet` still relies on a connection**, whereas `CachedRowSet` retains copied rows for continued reading after the original `Connection` closes.

### Characteristics of `CachedRowSet`

`CachedRowSet` typically provides:

- Cursor operations such as `next()`, `beforeFirst()`, `absolute()`, and getters like `getString()`, `getBigDecimal()`.
- Column information via `ResultSetMetaData`, letting UI components render dynamic tables without defining a Java type per query.
- A Java-side copy of rows; traversal does not require keeping the initial loading `Connection` open.
- Support for tracking local edits and a sync API via `acceptChanges()` when configured, though syncing **does not happen automatically** on every `updateRow()`.

It is a tool for managing **tabular relational data**. It does not automatically turn rows into domain objects, enforce all business rules, or guarantee data stays fresh relative to the DB.

## 3. Direct Comparison: RowSet vs. Application Objects

| Criterion | `CachedRowSet` | `List<DTO>` / `List<record>` / Domain Object |
|---|---|---|
| Access style | Column name/index, JDBC getters, stateful cursor | Strongly typed Java properties/methods |
| SQL schema coupling | Relatively direct: column labels and SQL types travel with snapshot | Mapping layer isolates column changes from upper layers |
| Convenience for dynamic columns | High, includes `ResultSetMetaData` | Requires dynamic DTOs or custom table structures |
| Business invariant validation | Not provided automatically | Can be enforced right in domain object constructors/factories |
| Data after connection closes | Yes, if fully populated | Yes, if all needed values were copied |
| Local data edits | Has `updateXxx()`/`updateRow()`, depending on RowSet | Usually creates new objects or explicit update commands |
| Pushing edits back to DB | Requires `acceptChanges()` and sync setup; driver/provider limits apply | Repository executes business-specific SQL `UPDATE ... WHERE ...` |
| Serialization | Some RowSets support Java serialization/XML, with compatibility and exposure risks | DTOs convert cleanly to JSON/API schemas under explicit contracts |
| Safe sharing | Cursor and edit state are mutable; not thread-safe by default | Immutable records/DTOs are easier to share if fields are also immutable |
| Memory | Stores tabular data, metadata, and possibly original/delta state | Holds only the fields you map, depending on model |
| Stable business API | Easily leaks JDBC details to upper layers | Keeps clean boundary between persistence and domain |
| Very large datasets | Unsuitable if loading everything into RAM | Full `List` is also unsuitable; needs pagination/chunked streaming |

There is no universal rule that "RowSet is always slow" or "records are always better." Cost depends on row count, column count, large column payloads, application logic, sync capability, and how the driver builds `ResultSet`. Still, for typical Java business applications, **application objects are usually easier to control and maintain**, while `CachedRowSet` is useful when the caller genuinely needs a table/cursor model.

## 4. A Shared Data Model for Both Approaches

Assume the database has this table:

```sql
CREATE TABLE work_orders (
    id           BIGINT PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    title        VARCHAR(200) NOT NULL,
    status       VARCHAR(20) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0
);
```

Sample data:

| `id` | `tenant_id` | `title` | `status` | `total_amount` | `version` |
|---:|---:|---|---|---:|---:|
| 101 | 7 | Contract review | `OPEN` | 125.50 | 2 |
| 102 | 7 | Document reconciliation | `IN_REVIEW` | 300.00 | 5 |
| 201 | 8 | Report approval | `OPEN` | 78.00 | 1 |

The application needs **work orders belonging to tenant 7**, selecting only four columns for the list:

```sql
SELECT id, status, total_amount, version
FROM work_orders
WHERE tenant_id = ?
ORDER BY id;
```

The `tenant_id` column is used to **filter in the database**. The RowSet or DTO contains only rows returned by the DB. Never load orders for all tenants and use `FilteredRowSet` or Java `stream().filter(...)` as the **sole authorization mechanism**: unauthorized data would already have been loaded into memory.

From this same `SELECT`, we can choose `CachedRowSet` or `List<WorkOrderView>`.

## 5. Approach A: Using `CachedRowSet` for an Offline Snapshot

The following repository uses a parameterized `PreparedStatement`, reads data from `ResultSet`, and calls `populate(rs)`. Once population finishes, the connection and statement are closed, while `CachedRowSet` is returned to the caller.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;

public final class WorkOrderRepository {
    private static final String LIST_SQL = """
            SELECT id, status, total_amount, version
            FROM work_orders
            WHERE tenant_id = ?
            ORDER BY id
            """;

    private final DataSource dataSource;

    public WorkOrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public CachedRowSet loadSnapshot(long tenantId)
            throws SQLException {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        CachedRowSet snapshot =
                RowSetProvider.newFactory().createCachedRowSet();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                     connection.prepareStatement(LIST_SQL)) {
            ps.setLong(1, tenantId);

            try (ResultSet rs = ps.executeQuery()) {
                snapshot.populate(rs);
            }
            return snapshot;
        } catch (SQLException | RuntimeException failure) {
            try {
                snapshot.close();
            } catch (SQLException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }
}
```

**Resource sequence:**

1. `RowSetProvider` creates an empty `CachedRowSet`.
2. `ps.setLong(1, tenantId)` binds the verified tenant to the `SELECT`.
3. `executeQuery()` returns a `ResultSet` still attached to `Connection`.
4. `snapshot.populate(rs)` copies **the entire required query result** into the RowSet.
5. `ResultSet`, `PreparedStatement`, and `Connection` close upon exiting `try-with-resources`.
6. The caller receives `snapshot` to keep iterating **without the old connection**; the caller is responsible for closing `snapshot` when done.

Reading the loaded data:

```java
try (CachedRowSet rows = repository.loadSnapshot(7L)) {
    while (rows.next()) {
        long id = rows.getLong("id");
        String status = rows.getString("status");
        java.math.BigDecimal amount =
                rows.getBigDecimal("total_amount");
        long version = rows.getLong("version");

        // Display / compute using current copy of data.
    }

    rows.beforeFirst(); // Re-traverse if needed.
}
```

This snippet assumes `repository` is an initialized `WorkOrderRepository`. Snapshot rows remain **tabular rows**: the caller must know column names `"id"`, `"status"`, `"total_amount"`, and `"version"`. For nullable columns read with primitive getters like `getLong()`, call `wasNull()` right after the getter; in our example, `id` and `version` are declared `NOT NULL`.

### 5.1. RowSet Is Helpful When Columns Can Vary

In an SQL result-viewer tool used by authorized operations staff, column counts and names may vary across reports. `CachedRowSet` preserves `ResultSetMetaData`, making it possible to render tables without defining a new record per query:

```java
java.sql.ResultSetMetaData columns = rows.getMetaData();
int numberOfColumns = columns.getColumnCount();

for (int i = 1; i <= numberOfColumns; i++) {
    String label = columns.getColumnLabel(i);
    int jdbcType = columns.getColumnType(i);
    // Use label/type to configure UI rendering component.
}
```

However, metadata only describes query results and **does not automatically filter sensitive data**. Control allowed SQL queries, column lists, tenant scope, permissions, and row limits **before `populate`**.

### 5.2. Never Treat RowSet as the Latest Data

Suppose tenant 7 loads order `101` with `status = OPEN` and `version = 2`, then closes the connection. While the user edits, another transaction transitions the order to `CANCELLED` and increments version to `3`. The `CachedRowSet` copy still reflects the snapshot at load time; cursor scrollability does not make it observe DB changes.

> **An offline snapshot does not guarantee freshness.** Whenever using a snapshot to decide an update, re-verify business preconditions when writing to the database.

## 6. Approach B: Mapping `ResultSet` to a Record or DTO

If upper layers need explicit properties and should remain unaware of JDBC syntax, convert rows into Java objects directly inside the repository.

```java
import java.math.BigDecimal;
import java.util.Objects;

public record WorkOrderView(
        long id,
        String status,
        BigDecimal totalAmount,
        long version) {

    public WorkOrderView {
        if (id <= 0 || version < 0) {
            throw new IllegalArgumentException("Invalid order identity");
        }
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(totalAmount, "totalAmount");
    }
}
```

`WorkOrderView` is a **read model/DTO**, not an object directly responsible for all business operations. Here `String` and `BigDecimal` fields are immutable, so the record passes safely across layers without carrying a mutable cursor. If you want a full domain object, use a status enum and add methods enforcing invariants and state transitions.

Continuing in `WorkOrderRepository` from the previous section, add a method:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public List<WorkOrderView> loadViews(long tenantId)
        throws SQLException {
    if (tenantId <= 0) {
        throw new IllegalArgumentException("Invalid tenantId");
    }

    List<WorkOrderView> results = new ArrayList<>();
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps =
                 connection.prepareStatement(LIST_SQL)) {
        ps.setLong(1, tenantId);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                results.add(new WorkOrderView(
                        rs.getLong("id"),
                        rs.getString("status"),
                        rs.getBigDecimal("total_amount"),
                        rs.getLong("version")
                ));
            }
        }
    }
    return List.copyOf(results);
}
```

When the method returns, `ResultSet`, `PreparedStatement`, and `Connection` are already closed. The business layer handles the `WorkOrderView` list as plain Java data:

```java
List<WorkOrderView> orders = repository.loadViews(7L);

for (WorkOrderView order : orders) {
    if ("OPEN".equals(order.status())) {
        // Use mapped data for display/business rules.
    }
}
```

**Benefits of mapping:**

- The caller does not depend on column names such as `"total_amount"`; SQL -> Java conversion stays inside the repository.
- Provides a central place to handle `NULL`, `BigDecimal`, dates/times, enums, and validation.
- Clearer service APIs: `List<WorkOrderView>` expresses data semantics better than a generic cursor.
- Distinct DTOs can be tailored for list views, detail views, or APIs without exposing extra sensitive columns.
- Business logic is easy to unit-test with hand-constructed records/DTOs without mocking a `ResultSet`.

**Trade-offs:** you must maintain mapping code and update DTOs when business requirements evolve. If rendering a report with hundreds of dynamic columns, defining a new record per query may be impractical; in such cases a RowSet or dynamic table model may be more convenient.

### 6.1. Do Not Equate a DTO with a Domain Entity

A DTO merely captures data for display; a domain object may need to enforce business rules. For example:

```java
enum WorkOrderStatus {
    OPEN, IN_REVIEW, APPROVED, CANCELLED
}

public record WorkOrder(
        long id,
        WorkOrderStatus status,
        BigDecimal totalAmount,
        long version) {

    public WorkOrder {
        if (id <= 0 || version < 0) {
            throw new IllegalArgumentException("Invalid order identity");
        }
        Objects.requireNonNull(status);
        Objects.requireNonNull(totalAmount);
        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
    }

    public boolean canApprove() {
        return status == WorkOrderStatus.IN_REVIEW;
    }
}
```

This snippet illustrates partial domain invariants. The repository can convert `rs.getString("status")` via `WorkOrderStatus.valueOf(...)`, and should define a policy if the DB contains an unrecognized status. Java-side checks catch invalid data, yet **never replace DB constraints** or conditional SQL updates.

## 7. Offline Updates: Local Changes Differ Completely from DB Commits

`CachedRowSet` provides an editing API:

```java
try (CachedRowSet rows = repository.loadSnapshot(7L)) {
    rows.beforeFirst();
    while (rows.next()) {
        if (rows.getLong("id") == 101L) {
            rows.updateString("status", "APPROVED");
            rows.updateRow();
            break;
        }
    }

    // APPROVED is currently a change inside the offline RowSet;
    // the database has not been updated by this updateRow().

    rows.restoreOriginal(); // Discards local RowSet changes.
}
```

**Do not confuse this with an updatable connected `ResultSet`:** on a disconnected `CachedRowSet`, `updateRow()` writes edits into the RowSet's buffer/change tracker and **does not immediately execute SQL against the DB**. `restoreOriginal()` restores original values inside the RowSet per implementation contract; it does not roll back any prior DB transaction.

To push changes back to the data source, `CachedRowSet` offers `acceptChanges()` or `acceptChanges(Connection)`. However, this mechanism relies on **`SyncProvider`** and data-source metadata/capabilities:

- The RowSet must have enough metadata to identify the base table, keys, or columns to sync; a snapshot created via `populate(ResultSet)` does not automatically guarantee the provider can construct and send valid updates.
- The provider may need a connection, command configuration, or matching write permissions.
- When DB data changed since load time, syncing can detect a conflict and throw `SyncProviderException`. Detection depends on the provider, record, and configuration.
- Do not treat calling `acceptChanges()` as enforcing all application state rules, tenant authorization, or optimistic locking.
- Verify how the provider manages commit, rollback, and connections before mixing it into a larger business transaction; never assume seamless coordination with other transaction steps.

Therefore, in business applications, you can **use RowSet for temporary viewing/editing**, then translate user-confirmed edits into an explicit update command via `PreparedStatement`. This keeps `WHERE` conditions and transaction scope readable, controllable, and easy to test.

### 7.1. Using the Old Version for Safe Updates

For example, when submitting a status change for order `101`, the application keeps `version = 2` read initially:

```sql
UPDATE work_orders
SET status = ?,
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND status = 'IN_REVIEW'
  AND version = ?;
```

The SQL enforces three conditions: target record, authorized tenant, and expected prior status/version. If the order already changed to `CANCELLED` or version became `3`, the statement matches no rows; under certain isolation levels, transaction conflict errors may also occur and must be handled separately.

```java
// Method in WorkOrderRepository executing an independent SQL operation.
public boolean approveIfUnchanged(
        long id, long tenantId, long expectedVersion)
        throws SQLException {
    String sql = """
            UPDATE work_orders
            SET status = 'APPROVED',
                version = version + 1
            WHERE id = ?
              AND tenant_id = ?
              AND status = 'IN_REVIEW'
              AND version = ?
            """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, id);
        ps.setLong(2, tenantId);
        ps.setLong(3, expectedVersion);

        int count = ps.executeUpdate();
        if (count > 1) {
            throw new SQLException("Unexpected update count: " + count);
        }
        return count == 1;
    }
}
```

This simple code assumes a `Connection` in auto-commit mode for a standalone operation. If part of a multi-step transaction, the transaction management layer must share one connection and confirm business success only after `commit()` succeeds. When `count == 0`, you cannot tell from the count alone that "the record does not exist": tenant, status, or version may have mismatched.

Similarly, when sending changes from a DTO back to the DB, never read the latest version and overwrite it with stale content under the new version. Doing so defeats overwrite detection because the user's snapshot was actually stale.

## 8. Choosing by Need: A Decision Flowchart

```mermaid
flowchart TD
    Start["Need JDBC data after closing Connection"] --> Huge{"Row count or payload too big for RAM?"}
    Huge -->|Yes| Stream["Paginate/keyset or process ResultSet incrementally"]
    Huge -->|No| Dynamic{"Does caller need dynamic columns and ResultSet-style cursor?"}
    Dynamic -->|Yes| Cached["Consider CachedRowSet, capping rows/columns"]
    Dynamic -->|No| Model["Map to record/DTO/domain object"]
    Cached --> Sync{"Need to edit and push data back to DB?"}
    Sync -->|No| Done["Use read-only snapshot, close RowSet after use"]
    Sync -->|Yes| Update["Prefer conditional/versioned UPDATE; use acceptChanges only with a tested provider"]
```

Common choices:

| Practical Need | Recommended Option | Reason |
|---|---|---|
| API returning normalized order list | `List<WorkOrderView>` | Clear typed contract without leaking JDBC details |
| Business logic for state transitions | Domain object/command + conditional SQL | Protects invariants and detects conflicts |
| Internal data grid with query-dependent columns | `CachedRowSet` or controlled dynamic table model | Provides column metadata and cursor API |
| Offline editing UI then sync | Versioned DTO/command is usually easier to control; RowSet if `SyncProvider` is tested | Requires conflict resolution and validation |
| Legacy RowSet/XML representation contract | `WebRowSet` when XML is truly required | Do not use XML as default public interchange |
| Multi-million-row reports | Incremental row processing, pagination, or streaming export | Do not hold all rows in `CachedRowSet` or `List` |
| Complex SQL table joins | SQL `JOIN` then map to suitable DTO | DB filters/joins first, avoiding excessive data copying |
| Read-only cached data with expiration | Immutable DTO, or snapshot if cursor is truly needed | Easy to enforce TTL and prevent accidental mutation |

Focus on **the API contract required by the caller**—neither picking RowSet just because it "comes built into JDBC" nor creating dozens of records when a tool genuinely needs to explore dynamic column structures.

## 9. Large Datasets, Memory, and Resource Lifecycle

`CachedRowSet.populate(rs)` copies results into application memory. If a result has one million rows, many `BLOB`/`CLOB` columns, or long strings, the RowSet can consume substantial memory; it may also retain metadata and original state to support updates/sync.

Yet `List<WorkOrderView>` does not magically save memory when loading one million objects into RAM either. For very large results, change **the loading strategy**:

```java
String sql = """
        SELECT id, status, total_amount, version
        FROM work_orders
        WHERE tenant_id = ?
        ORDER BY id
        """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setFetchSize(200); // Driver hint; does not guarantee streaming.

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            WorkOrderView row = new WorkOrderView(
                    rs.getLong("id"),
                    rs.getString("status"),
                    rs.getBigDecimal("total_amount"),
                    rs.getLong("version")
            );
            processOneRow(row); // Application-provided per-row callback sketch.
        }
    }
}
```

`processOneRow(...)` is an application callback/method, not a JDBC API. For truly large datasets, apply primary-key limits/pagination, timeouts, access checks, and verify driver latency/streaming behavior. `setFetchSize()` is only a hint; some drivers need specific cursor or transaction settings to fetch in batches.

### Lifecycle Rules

- Never return `ResultSet` directly from a method that already closed `Connection`; that cursor is no longer valid under the standard JDBC contract.
- When returning `CachedRowSet`, the receiver is responsible for calling `close()` after use; never share a mutable cursor across concurrent threads without explicit synchronization.
- When returning `List<record>`, ensure fields were copied independently of `ResultSet`. For LOB data, do not retain `Blob`, `Clob`, or streams still tied to a closed connection without proper lifecycle handling.
- Avoid holding transactions open while users edit forms. Read data, close the connection, then open a **new** transaction when writing with version/conditions.
- For snapshots, always define how long data remains trustworthy and when to refresh; a RowSet does not automatically know when external DB data changed.

## 10. Security and Compatibility

### 10.1. RowSet Does Not Replace Query-Level Authorization

`FilteredRowSet` can filter rows in memory for display, but if multi-tenant rows were loaded beforehand, the program has already pulled unauthorized data into memory. Apply `WHERE tenant_id = ?`, check permissions from the authenticated context, and select only needed columns **before populating or mapping**.

Furthermore, a RowSet may hold sensitive values like emails, account numbers, tokens, or file contents in selected columns. Never log `CachedRowSet` or entire DTOs wholesale; log only operation IDs, `SQLState`, and controlled technical metadata.

### 10.2. Do Not Serialize RowSets Arbitrarily

Offline RowSets support Java serialization or XML exchange (especially `WebRowSet`). That does not mean you should put Java-serialized objects into public APIs, sessions, or caches without controls:

- Can expose all rows, column names, and metadata unnecessary for the recipient.
- Class/provider/JDK changes can cause cross-version compatibility issues.
- Deserializing untrusted Java data carries security risks; never accept arbitrary serialized objects from clients.
- An edited RowSet carries both original and modified state, potentially leaking stale or unintended sensitive data.

For public APIs, prefer mapping to DTOs with controlled JSON/Protobuf schemas exporting only authorized fields. If `WebRowSet`/XML is mandated by legacy integration, enforce column filtering, size limits, authentication, and transport security.

### 10.3. Portability Does Not Guarantee Identical Sync

`CachedRowSet` is a standard API, yet sync providers, `acceptChanges()` behavior, primary-key detection, and conflict handling are not always identical. Before relying on sync features, test your exact JDK version, `SyncProvider`, JDBC driver, schema, write permissions, and application transaction constraints.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning `ResultSet` outside connection `try-with-resources` | Caller receives a closed cursor | Copy to `CachedRowSet` or map to DTO before closing |
| Treating `JdbcRowSet` as offline | Still requires a connection for data operations | Use `CachedRowSet` when a disconnected cursor is genuinely needed |
| Using `CachedRowSet` for unbounded row counts | High RAM usage, OOM risk | Paginate, limit columns/rows, or process incrementally |
| Using `List` assuming it always uses less RAM | List still retains the entire dataset | Measure actual size and switch to streaming/paging when needed |
| Reading a snapshot and assuming state never changes | Overwrites newer data or acts on stale rules | Store versions and check inside `UPDATE ... WHERE ...` |
| Assuming `CachedRowSet.updateRow()` writes to DB | Changes stay only in the snapshot | Distinguish local edits from sync/SQL updates |
| Calling `acceptChanges()` without conflict handling | Incorrect writes or hard-to-handle sync failures | Test `SyncProvider`, permissions, keys, and conflict policy |
| Returning RowSet directly across business APIs | Leaks SQL structure and hinders invariant enforcement | Use strongly typed records/DTOs/domain objects |
| Using `FilteredRowSet` instead of SQL authorization | Unauthorized data already loaded into application | Filter/authorize prior to querying |
| Keeping mutable cursors in multi-threaded shared caches | Cursor position races, wrong-row edits | Use immutable snapshots or separate lifecycles |
| Passing connection-bound `CLOB`/`BLOB` out of RowSet | Unreadable once connection closes | Copy data safely or use scoped streaming |
| Logging whole RowSets | May leak all rows and metadata | Log operation IDs and approved technical fields |

## 12. Self-Verification Practice

Run against a test database, `DataSource`, and `work_orders` matching the model in Section 4:

1. **Create snapshot:** call `repository.loadSnapshot(7L)`, closing the connection via `try-with-resources` inside the repository; in the caller use `rows.next()` and `beforeFirst()` to re-traverse. Verify it remains readable without reopening a connection.
2. **Read DTOs:** call `repository.loadViews(7L)`. Compare the two rows with the RowSet result, verifying ordering, `BigDecimal` values, and versions match.
3. **Compare cost:** populate 100, 10,000, and 100,000 synthetic rows in a test environment; measure populate/mapping time, memory used, and connection hold time. Do not generalize from a single dataset.
4. **Local edits:** call `updateString()` then `updateRow()` on `CachedRowSet`; query the DB on another connection to verify values did not change automatically. Call `restoreOriginal()` to observe snapshot restoration.
5. **Simulate conflict:** A reads order `102` at `version = 5`; B updates status and increments version to `6`. A attempts approval via `approveIfUnchanged(102, 7, 5)`; the update is not applied and does not overwrite `version = 6`.
6. **Check authorization:** load tenant 7 and verify no tenant 8 rows appear. Test a Java-side filter screen and explain why SQL tenant filtering is still required.
7. **Read very large datasets:** use a `ResultSet.next()` loop with `setFetchSize()`; compare with loading everything into a RowSet/List. Verify actual driver streaming behavior.
8. **Investigate sync:** if your project truly requires offline editing, build a test table and inspect provider `acceptChanges(Connection)` behavior, key metadata, reaction when DB data changed, and `SyncProviderException` output. Never test directly against production data.

### Self-Assessment Questions

- How do `JdbcRowSet` and `CachedRowSet` differ regarding connection lifecycle?
- When are `ResultSetMetaData` and a dynamic cursor preferable to a fixed-type record?
- Why does `CachedRowSet.updateRow()` not mean a DB transaction has committed?
- When another user modifies data while your snapshot is offline, what conditions should be checked on write?
- Does `CachedRowSet` always save RAM compared to `List<DTO>`? If not, how should one million rows be handled?
- Why must `FilteredRowSet` never serve as an access-control layer between tenants?
- When should you choose an immutable DTO instead of returning a RowSet across an API?

### Key Takeaway

**`CachedRowSet`** fits when you need **a relational snapshot with a cursor and column metadata** usable after closing the connection. **Records/DTOs/domain objects** fit when you need **explicit Java contracts, business invariant protection, and decoupling upper layers from JDBC**. Both retain read data that can become stale, and both can consume heavy RAM if too many rows are loaded. For large datasets, paginate or process incrementally; for offline updates, separate local edits from DB writes, enforce version/status/permission checks via conditional SQL, and manage transactions until commit succeeds. The best choice satisfies the caller's contract with the lowest complexity and synchronization risk.
