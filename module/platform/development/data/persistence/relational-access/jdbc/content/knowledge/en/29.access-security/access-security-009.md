# Limiting Query Time, Row Counts, and Resources

## 1. Why Are Query Limits Part of Access Security?

In a Java application using **JDBC**, even a properly parameterized `SELECT` query can disrupt the system if it reads too many rows, executes too long, consumes excessive memory, or holds a pooled connection for minutes. A user with legitimate search permissions may accidentally—or intentionally—submit an overly broad filter and slow down the entire service.

For example, an API `GET /documents?limit=1000000` fetching a document list:

```text
HTTP request
  -> Controller receives limit = 1,000,000
    -> DAO runs SELECT without proper WHERE/LIMIT
      -> DBMS scans a huge table
        -> JDBC downloads millions of rows
          -> Java builds List<Document> on the heap
            -> Pool connection held for long time, other requests wait
```

To prevent this, the application needs a **multi-layered resource budget**:

- **Time limits:** SQL statements must not occupy resources indefinitely.
- **Row-count limits:** never fetch millions of rows simply because the client asked.
- **Data-size limits:** individual rows must not carry unbounded `CLOB/BLOB` content or load results onto the heap uncontrolled.
- **Connection and concurrency limits:** requests must not monopolize the pool and exhaust DBMS resources.
- **Authorization:** users may only query data and operations they are permitted to access, even when queries run fast.

Resource limits **reduce risks from overly expensive queries or programming bugs**, yet do not replace access control, tenant isolation, SQL parameterization, or API gateway anti-abuse policies.

## 2. Map of Limits: There Is No Single "JDBC Timeout"

The following controls act on different parts of the path from request to DBMS:

| Mechanism | Typical API / location | What does it limit? | What does it NOT guarantee? |
| --- | --- | --- | --- |
| **Query timeout** | `Statement.setQueryTimeout(seconds)` | Statement execution time per driver | Not an absolute deadline for the entire request |
| **Result row cap** | `Statement.setMaxRows(int)` / `setLargeMaxRows(long)` | Max rows a JDBC `ResultSet` allows receiving | Does not prove the DBMS skipped scanning more rows |
| **SQL row limit** | `WHERE ... ORDER BY ... LIMIT ?` | Number of SQL rows selected to return per plan | Does not bound scan/join cost before applying limit |
| **Fetch size** | `Statement.setFetchSize(int)` | Hint for rows fetched per round trip by driver | Does not limit total row count |
| **Field size** | `Statement.setMaxFieldSize(int)` | Byte limit on supported character/binary fields | Not a general memory cap; may silently truncate data |
| **Pool acquire timeout** | E.g., HikariCP `connectionTimeout` | Time spent waiting on `DataSource.getConnection()` | Does not limit SQL execution time |
| **Network timeout** | `Connection.setNetworkTimeout(executor, ms)` | Network I/O wait limit within driver support | Does not determine commit outcome when response is lost |
| **DBMS resource controls** | Statement/lock timeouts, role/resource group/plan limits | Server-side resources per DBMS | Does not replace API limits or Java heap bounds |
| **Request deadline** | HTTP/API/service layer | Overall time for an operation | Does not automatically trigger `Statement.cancel()` or rollback |

```mermaid
flowchart LR
    A["Client: limit, filter"] --> B["API: auth, cap, deadline"]
    B --> C["Pool: connection count and wait time"]
    C --> D["JDBC: queryTimeout, maxRows, fetchSize"]
    D --> E["DBMS: permissions, indexes, timeouts, quotas"]
    E --> F["ResultSet: read and close promptly"]
```

**Never substitute one limit for another.** `setFetchSize(100)` does not mean only 100 rows exist; `setQueryTimeout(3)` does not mean Java memory is bounded; and `connectionTimeout=3000ms` does not terminate a SQL query already underway.

## 3. Limiting SQL Time with `setQueryTimeout`

Standard JDBC API:

```java
import java.sql.PreparedStatement;
import java.sql.SQLException;

// Assume connection is already open.
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT document_id, title FROM tenant_documents WHERE tenant_id = ?")) {
    statement.setLong(1, tenantId);
    statement.setQueryTimeout(3); // Unit is SECONDS.

    try (java.sql.ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Process rows belonging to verified tenant.
        }
    }
}
```

`setQueryTimeout(int seconds)` accepts **seconds**. Per the JDBC contract, `0` usually means no limit for this property. A driver may push the timeout to the DBMS, issue a statement cancel, or apply internal measures; support and accuracy depend on the driver/version.

### What Happens on Timeout?

JDBC defines `SQLTimeoutException`, yet code must not catch only this class and assume all timeouts were cleanly handled:

```java
import java.sql.SQLTimeoutException;
import java.sql.SQLException;

try {
    // An executeQuery() or executeUpdate() configured with timeout.
} catch (SQLTimeoutException timeout) {
    // Driver execution time exceeded.
    // Do NOT assume the entire transaction rolled back.
    throw timeout;
} catch (SQLException failure) {
    // Driver may report timeouts, lock errors, or connection errors
    // via SQLException and specialized SQLState.
    throw failure;
}
```

Upon timeout, the JDBC driver may attempt to cancel the statement, yet **canceling a statement does not mean rolling back the transaction**. If earlier `UPDATE` statements ran in the same transaction, decide to roll back the entire transaction before retrying, subject to connection health and DBMS rules.

Some drivers may also report timeouts while receiving data, or apply them only to specific execution phases. **Do not assume `setQueryTimeout` is an absolute deadline covering iterating a long ResultSet or writing the HTTP response.** Measure on your actual driver.

If DBMS SQL execution can wait long on locks, consider a **separate lock timeout** shorter than the query budget when supported by the DBMS, preventing lock waits from consuming the whole request budget.

## 4. Limiting Row Counts with `setMaxRows` and `setLargeMaxRows`

`Statement.setMaxRows(int max)` limits the maximum number of rows in a `ResultSet` produced by the statement; `0` usually means **no limit**. Since JDBC 4.2, `setLargeMaxRows(long max)` supports `long` limits. Do not confuse `setLargeMaxRows` with `executeLargeBatch()` or `getLargeUpdateCount()`—the latter deal with updated row counts, whereas `setLargeMaxRows` caps **result rows**, not batch size.

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT document_id, title FROM tenant_documents ORDER BY document_id")) {
    ps.setMaxRows(100);

    try (java.sql.ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Per JDBC cap, at most 100 rows are returned via this ResultSet.
        }
    }
}
```

Another example:

```java
// JDBC 4.2+; requires driver support.
statement.setLargeMaxRows(10_000L);
long configured = statement.getLargeMaxRows();
```

**Important points for security and performance:**

1. `setMaxRows` is a **JDBC defense layer**, not a guarantee the DBMS rewrites SQL into an efficient `LIMIT` query. The driver may cap rows sent to the client after the server already performed expensive work.
2. It **does not stop queries intentionally lacking filters** from burning CPU or locking data on the server.
3. This cap can **truncate results legitimately relative to the API**. If business logic requires complete results or failing above a threshold, design counting/warnings or query `pageSize + 1` to detect further pages.
4. `setLargeMaxRows` may depend on the driver's JDBC compliance level; verify rather than assuming setting a huge `long` makes the app safe.
5. Never run an unbounded `SELECT *` hoping `setMaxRows` replaces proper query design.

**Recommendation:** enforce limits **in SQL and in API inputs**, using `setMaxRows` as an extra defense—never reversing that priority.

## 5. `fetchSize` Is a Batching Hint, Not a Row-Count Limit

`Statement.setFetchSize(int rows)` typically provides a **hint** to the driver on how many rows to fetch per trip from the DBMS. It can affect round-trip cost, memory, and cursor behavior:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT document_id, title FROM tenant_documents ORDER BY document_id")) {
    ps.setFetchSize(128);  // Hint in ROWS.
    ps.setMaxRows(1000);   // Max total result rows per JDBC.
    ps.setQueryTimeout(10); // In SECONDS.

    try (java.sql.ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // At most 1000 rows if driver honors maxRows.
        }
    }
}
```

These three settings serve **three different purposes**:

- `setFetchSize(128)`: affects fetch batching; does **not** stop after 128 rows.
- `setMaxRows(1000)`: bounds the rows provided by the ResultSet.
- `setQueryTimeout(10)`: sets the time threshold for the statement.

Some drivers buffer all data on the client even when fetch size is set; others use cursors only under specific transaction or connection settings. For example, **pgJDBC** typically requires `autoCommit=false`, `TYPE_FORWARD_ONLY`, and a positive fetch size to enable server-cursor batch fetching. Test on your actual DBMS and driver.

## 6. Limiting Per-Column Data Size and Avoiding `SELECT *`

A single row can hold a `CLOB` or `BLOB` of hundreds of MBs. Thus, capping **row counts** does not necessarily cap **byte counts**. `Statement.setMaxFieldSize(int maxBytes)` applies to character/binary fields within JDBC driver support:

```java
// Should not be used as the sole way to bound document content.
statement.setMaxFieldSize(2048); // Bytes, not Unicode code points.
```

This method can cause returned data to be **truncated**, and drivers may restrict which column types it affects. When the app must preserve contents, silent truncation is a business bug. Furthermore, `2048` bytes does not equal `2048` Vietnamese characters: byte counts depend on encoding and DBMS.

For a listing page showing only titles and creation dates: **do not select the large `body` column**:

```sql
-- Good for listings:
SELECT document_id, title, created_at
FROM tenant_documents
WHERE tenant_id = ?
ORDER BY document_id
LIMIT ?;

-- Avoid for listings when body is very large:
SELECT *
FROM tenant_documents
WHERE tenant_id = ?;
```

If only a preview is needed, ask the DBMS for a snippet using character-appropriate syntax and semantics, e.g., PostgreSQL:

```sql
SELECT document_id, title, LEFT(body, 160) AS preview
FROM tenant_documents
WHERE tenant_id = ?
ORDER BY document_id
LIMIT ?;
```

`LEFT(body, 160)` returns a substring per PostgreSQL character-string rules, **not** 160 bytes. If a fixed preview is queried very frequently, consider a precomputed `summary` column rather than reading huge content during page queries.

## 7. Controlled Query Design: Filters, Ordering, Pagination

A listing API should enforce bounds **before** querying the DBMS:

1. Accept only application-supported filter conditions.
2. Verify caller permissions and obtain `tenantId` from a **trusted authentication context**, never taking arbitrary tenants from query strings.
3. Clamp/validate page size: e.g., `1 <= pageSize <= 100`.
4. Choose a stable `ORDER BY` with a unique key for pagination.
5. Use `PreparedStatement` for **values**, including `tenantId`, `lastSeenId`, and `LIMIT`.
6. Select only actually needed columns, ensuring indexes support filters and ordering.

For **keyset pagination**:

```sql
SELECT document_id, title, created_at
FROM tenant_documents
WHERE tenant_id = ?
  AND document_id > ?
ORDER BY document_id
LIMIT ?;
```

The second parameter is the ID of the last document on the previous page. If `document_id` is an increasing unique key, subsequent requests use `> lastSeenId` instead of growing `OFFSET` values. This avoids skipping many rows on deep pages, yet **does not automatically provide a consistent snapshot** under concurrent data mutations.

If the client supplies a sort column, **column names cannot be bound with `?`**. Map the input value to an **allowlist of column names**:

```java
String orderBy = switch (sortKey) {
    case "id" -> "document_id";
    case "created" -> "created_at";
    default -> throw new IllegalArgumentException("Invalid sort");
};

// orderBy is a program-chosen constant, never concatenated raw input.
```

Because `created_at` is non-unique, add `document_id` as a tie-breaker and adjust the pagination predicate accordingly; changing only `ORDER BY` while keeping cursor `document_id > ?` causes skipped or duplicate rows.

## 8. Complete Example: JDBC DAO Returning a Page with an Explicit Budget

The following example uses **PostgreSQL** and **Java 17+**. Each request fetches at most 100 metadata records belonging to the authorized tenant, enforces a statement timeout, and closes all JDBC resources. Values are parameterized to avoid SQL injection.

### 8.1. Schema and Index

```sql
CREATE TABLE tenant_documents (
    document_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    body TEXT
);

CREATE INDEX idx_tenant_documents_tenant_doc
    ON tenant_documents (tenant_id, document_id);

INSERT INTO tenant_documents (tenant_id, title, body)
VALUES
    (10, 'Policy A', 'Document A contents'),
    (10, 'Policy B', 'Document B contents'),
    (20, 'Private data', 'Does not belong to tenant 10');
```

The composite index `(tenant_id, document_id)` supports the tenant filter and ID ordering in the example. For other queries, inspect execution plans and real selectivity; adding indexes also carries write and storage costs.

### 8.2. Repository

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class DocumentPageDao {
    private static final int MAX_PAGE_SIZE = 100;
    private static final int QUERY_TIMEOUT_SECONDS = 3;

    public record DocumentSummary(
            long id, String title, LocalDateTime createdAt) {}

    private final DataSource dataSource;

    public DocumentPageDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // tenantId must be supplied by the authentication/authorization layer.
    public List<DocumentSummary> findNextPage(
            long tenantId, long lastSeenId, int pageSize)
            throws SQLException {

        if (tenantId <= 0 || lastSeenId < 0
                || pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("Invalid parameters");
        }

        String sql = """
                SELECT document_id, title, created_at
                FROM tenant_documents
                WHERE tenant_id = ?
                  AND document_id > ?
                ORDER BY document_id
                LIMIT ?
                """;

        List<DocumentSummary> page = new ArrayList<>(pageSize);
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {

            ps.setLong(1, tenantId);
            ps.setLong(2, lastSeenId);
            ps.setInt(3, pageSize);

            // Extra defense layer, does not replace SQL LIMIT.
            ps.setMaxRows(MAX_PAGE_SIZE);
            ps.setQueryTimeout(QUERY_TIMEOUT_SECONDS);
            ps.setFetchSize(32); // Hint; not a row-count limit.

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    page.add(new DocumentSummary(
                            rs.getLong("document_id"),
                            rs.getString("title"),
                            rs.getObject(
                                    "created_at", LocalDateTime.class)));
                }
            }
        }
        return List.copyOf(page);
    }
}
```

Invocation in an authenticated service:

```java
DocumentPageDao dao = new DocumentPageDao(dataSource);

// authTenantId comes from a server-verified principal/session.
long authTenantId = 10L;

List<DocumentPageDao.DocumentSummary> page =
        dao.findNextPage(authTenantId, 0L, 20);

for (DocumentPageDao.DocumentSummary doc : page) {
    System.out.println(doc.id() + " | " + doc.title());
}
```

**Limits guaranteed by design:**

- `pageSize` above 100 is rejected; arbitrary client values are not accommodated.
- SQL includes `WHERE tenant_id = ?`, keyset pagination condition, and `LIMIT ?`.
- Query selects only three small columns, keeping large `body` values off the heap.
- `setMaxRows(100)` adds a row-count safeguard inside JDBC.
- `setQueryTimeout(3)` instructs the driver to enforce a statement time limit.
- `setFetchSize(32)` is merely a hint; the DAO **does not** rely on it to prevent overload.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and returns the `Connection` handle to the pool.

An error during `executeQuery()` or iterating `ResultSet` makes the method **throw `SQLException` rather than returning a partially loaded list as if it succeeded**. For HTTP APIs, translate errors into suitable codes/statuses and limit error details exposed to clients.

**Multi-tenant authorization:** `tenant_id = ?` is safe only when the tenant ID comes from an authenticated source and every related query applies it properly. For multi-tenant systems with high assurance needs, also consider **row-level security** in the DBMS or privilege/schema isolation to reduce risk if one DAO forgets the tenant filter.

## 9. Distinguishing API Page Limits and `setMaxRows` When Detecting "Has Next Page"

A paginated API often needs to return `hasNext`. A common pattern is **requesting `pageSize + 1`** in SQL, then returning only `pageSize` records:

```java
int visibleLimit = 50;
int sqlLimit = visibleLimit + 1; // 51 rows to detect next page.

// WHERE ... ORDER BY ... LIMIT ?
ps.setInt(limitParameterIndex, sqlLimit);
ps.setMaxRows(sqlLimit); // Do not set maxRows=50 on this query.
```

After reading up to 51 rows:

- 51 rows read: `hasNext = true`, return the first 50 rows.
- At most 50 rows read: `hasNext = false` for the result set at query time.

If `setMaxRows(50)` is set while SQL uses `LIMIT 51`, JDBC can drop the 51st row and the program **fails to detect the next page**. Therefore, align `maxRows` caps with API semantics.

With concurrently changing data, `hasNext` reflects only the point of observation; without snapshotting/versioning, it does not guarantee the next page matches the prior page's snapshot.

## 10. When Streaming Many Rows, Other Resource Limits Are Needed

An export feature might need to read 10,000 rows instead of 100. Loading everything into an `ArrayList` before returning grows memory linearly with data. Streaming can fit, yet requires a **total row ceiling**, deadline, transaction duration limit, and controlled output streaming.

Conceptual example with PostgreSQL/pgJDBC when a server cursor is needed:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.function.Consumer;
import javax.sql.DataSource;

public final class BoundedDocumentScan {
    private static final int MAX_EXPORT_ROWS = 10_000;

    public record Row(long id, String title) {}

    private final DataSource dataSource;

    public BoundedDocumentScan(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void scan(
            long tenantId, Consumer<Row> consumer)
            throws SQLException {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        try (Connection c = dataSource.getConnection()) {
            // pgJDBC generally needs manual transaction for cursor fetching
            // instead of buffering the entire result set.
            c.setReadOnly(true);
            c.setAutoCommit(false);

            try {
                String sql = """
                        SELECT document_id, title
                        FROM tenant_documents
                        WHERE tenant_id = ?
                        ORDER BY document_id
                        LIMIT ?
                        """;

                try (PreparedStatement ps = c.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {
                    ps.setLong(1, tenantId);
                    ps.setInt(2, MAX_EXPORT_ROWS);
                    ps.setMaxRows(MAX_EXPORT_ROWS);
                    ps.setFetchSize(128);
                    ps.setQueryTimeout(20);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            consumer.accept(new Row(
                                    rs.getLong("document_id"),
                                    rs.getString("title")));
                        }
                    }
                }
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

This example is for a **pure read query** with `Consumer<Row>`. In real applications:

- If the consumer sends emails, calls external APIs, or writes to an HTTP stream, **do not** assume `rollback()` undoes external side effects. A mid-stream failure can leave a file/HTTP response containing partial data.
- If `commit()` throws an error, the transaction outcome may be indeterminate; this read-only example has no DML to reapply, yet write workflows require different handling.
- `setReadOnly(true)` is a connection hint/property, **not an authorization layer**. With pools, restore `readOnly/autoCommit` state per contract if the connection remains healthy; when transaction completion is uncertain, do not blindly re-enable `autoCommit=true`.
- To avoid holding connections too long, do not perform slow or blocking external operations inside the callback. For large exports, consider **controlled multi-page processing** or monitored jobs.
- `10_000` and `20 seconds` are illustrative budgets; measure real costs. `setQueryTimeout` does not necessarily cover the total loop execution time on all drivers.

## 11. Timeouts at Pool, Network, and DBMS Layers

For a limit to be truly effective, understand **when** it begins:

### 11.1. Pool Acquisition Timeout

HikariCP example:

```java
// Configured at pool creation time, not per query.
config.setMaximumPoolSize(8);
config.setConnectionTimeout(2_000L); // 2,000 ms wait to borrow.
```

If all eight connections are checked out and none becomes available within that window, `DataSource.getConnection()` may throw `SQLException`. **No SQL statement from the failed borrow ran** over a handle it never received. However, do not conclude from this that active transactions on other requests rolled back.

Pool size is a **physical/concurrent connection limit** configured per instance, not a system-wide query quota. With multiple instances, sum them and reserve budget for other services, jobs, migrations, and admin connections.

### 11.2. Network Timeout

JDBC provides `Connection.setNetworkTimeout(Executor executor, int milliseconds)`:

```java
// Syntax example. Use an application-lifecycle-managed Executor
// and verify whether the driver supports setNetworkTimeout.
connection.setNetworkTimeout(networkExecutor, 5_000);
```

`networkExecutor` must be supplied/managed by the application; never create a new executor per query and leak threads. Drivers may not support this method or may behave differently. Once network timeout triggers, the connection may no longer be usable; **never conclude the DBMS did not execute DML or commit** solely from a network error.

### 11.3. DBMS Timeouts

Limits can be placed closest to where resources are consumed. Examples to verify against DBMS/version docs:

| DBMS | Related features | Notes |
| --- | --- | --- |
| PostgreSQL | `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout` | Statement duration, lock wait, and idle transaction time are three distinct limits |
| MySQL | `max_execution_time` for supported `SELECT` forms; `innodb_lock_wait_timeout` | Do not assume one setting governs all DML and commit |
| SQL Server | `SET LOCK_TIMEOUT` and workload management features | Lock timeout is not a total execution limit for every SQL statement |
| Oracle Database | Oracle Database Resource Manager policies and driver/statement timeouts | Configure per version/privileges; do not use PostgreSQL syntax |

PostgreSQL-specific example inside an application-controlled transaction:

```sql
SET LOCAL statement_timeout = '3s';
SET LOCAL lock_timeout = '1s';
```

`SET LOCAL` applies to the current transaction scope; once the transaction ends, it does not persist as a permanent session setting. Using plain `SET` and returning the connection to a pool without resetting can cause subsequent requests to inherit unexpected limits.

In PostgreSQL, a statement timeout inside a transaction can put the transaction into an **aborted** state, requiring `ROLLBACK` before continuing work. Other DBMSs may cancel only the lock-waiting statement while keeping the transaction open. Never infer transaction state generically from the word "timeout."

## 12. Statement Cancellation and Post-Timeout Transaction Handling

JDBC provides `Statement.cancel()` to request canceling an actively executing statement, if supported by driver and DBMS:

```java
// From another control thread holding a reference to the statement:
statement.cancel();
```

The cancel request may arrive after the statement already completed. `cancel()` is not `rollback()`; earlier DML statements in the same transaction may already have executed and must be undone with `Connection.rollback()`.

Sound workflow for a multi-DML transaction:

```mermaid
flowchart TD
    A["Execute JDBC statement"] --> B{"Timeout or cancel?"}
    B -- "No" --> C["Continue business logic"]
    B -- "Yes" --> D{"COMMIT already called?"}
    D -- "No" --> E["Attempt transaction rollback"]
    E --> F{"Rollback confirmed?"}
    F -- "Yes" --> G["May retry whole transaction if safe"]
    F -- "No" --> H["UNKNOWN: close/discard connection and reconcile"]
    D -- "Yes, unconfirmed" --> H
    H --> I["Look up by idempotency key"]
```

**Especially important:** a timeout while `Connection.commit()` awaits a response does not prove commit failed. The DBMS may have committed while the response was lost. For non-idempotent operations (debiting funds, creating orders), require unique request keys and outcome reconciliation before retrying; never retry blindly.

`Connection.isValid(...)` checks connection liveness, **not** prior commit/rollback status. A connection can still be reachable while its transaction is in an error state requiring rollback, or reconnected while the old commit outcome remains unknown.

## 13. Resource Limits Outside JDBC

Even with timeouts and row caps, a system can overload if concurrency is too high or every SQL statement is expensive.

| Layer | Control | Purpose |
| --- | --- | --- |
| API gateway / controller | Rate limits, deadlines, `pageSize` and filter validation | Curb traffic before consuming DB connections |
| Authorization | Role/permission checks, tenant scope, DBMS row-level security if available | Prevent reading unauthorized data |
| SQL | Indexes, selective predicates, indexed `ORDER BY`, `LIMIT`, pagination | Reduce row count and work required |
| JDBC | `PreparedStatement`, `setQueryTimeout`, `setMaxRows`, incremental `ResultSet` reading | Catch accidental bugs and reduce client cost |
| Connection pool | `maximumPoolSize`, acquire timeout, active/pending metrics | Cap total application sessions/connections |
| DBMS | Resource group/role quotas, statement/lock timeouts, account privileges | Control server-side resources and execution scope |
| Service | Bulkheads, concurrent export job caps, memory budgets, circuit breakers where appropriate | Keep one heavy feature from starving the whole service |

**Never treat `setMaxRows(100)` as a SQL injection defense.** Always use `PreparedStatement` and controlled identifier/sort allowlists. If the DB user holds `DROP TABLE` or `SELECT` across unnecessary schemas, setting a query timeout does not compensate for that authorization flaw.

**Least privilege:** the application account should hold only privileges on tables/procedures actually needed. For sensitive multi-tenant data, service-level tenant verification plus DBMS policies provide layered defense rather than relying solely on one `WHERE` clause.

## 14. Instrumentation: Limits Must Be Observable

A seemingly sound configuration without telemetry makes incident diagnosis difficult. Track:

- **Connection borrow wait time** and active/idle/pending connection counts.
- Statement execution time, `p50/p95/p99` latencies, and timeout counts per query.
- Rows returned, response sizes, and enforced page size limits.
- Queries canceled by the DBMS due to statement/lock timeouts; queries still running after client disconnect.
- Requested `Statement.cancel()` counts, actual outcomes, and rollback errors.
- Connection hold time inside transactions and long-idle transactions.
- Heap usage, GC pauses, network bandwidth, DBMS I/O/CPU, and query plans.

Safe logging practice:

```java
catch (SQLException error) {
    System.err.printf(
            "queryName=%s sqlState=%s vendorCode=%d%n",
            "listTenantDocuments",
            error.getSQLState(),
            error.getErrorCode());
    throw error;
}
```

This snippet illustrates placement inside a `try/catch` block. Never log full documents, tokens, passwords, personal data, or SQL interpolated with sensitive parameters. Use fixed query names instead of concatenating user content into logs, and propagate correlation/request IDs managed under logging policy.

**A timed-out query is not necessarily caused by slow SQL.** It may be waiting on locks, waiting on the network, delayed by pool exhaustion beforehand, or starved by DBMS resource saturation. Observe per layer to avoid raising `setQueryTimeout` just to mask deadlocks or connection leaks.

## 15. Testing Resource Boundaries

Integration tests on the exact target DBMS and driver verify that JDBC APIs enforce limits as expected:

| Test case | How to execute | What to verify |
| --- | --- | --- |
| `pageSize = 0` or `> 100` | Call DAO with boundary values | Rejected before opening query |
| Read another tenant | Call with principal A's tenant, tenant B's data | Returns no cross-tenant data; verify DB policy |
| SQL returns > 100 rows | Large test dataset, call DAO | Returns at most `pageSize`, never loads `body` |
| Slow statement | Trigger controlled slow query or lock wait | Driver/DBMS times out per policy; cleans up resources |
| Row cap differs from SQL limit | `LIMIT 51` and `setMaxRows(50)` | Test detects lost `hasNext` info |
| Fetch size 128 | Read many rows via real driver | Verify whether streaming occurs or only a hint |
| Very large LOB value | One row holds huge `body` | Page query does not load that column |
| Pool exhausted | Hold handles equal to pool max in test | `getConnection()` times out, does not hang forever |
| Cancel mid-write transaction | Trigger `cancel`/query timeout after first DML | Rolls back or handles UNKNOWN state |
| Timeout during commit | Simulate lost commit response | Never assumes rollback; invokes reconciliation |
| Client closes HTTP connection | Cancel in-flight request | Cleans up JDBC and never returns connection in error state |
| High concurrency | Ramp load under controlled scenarios | p95, heap, and DBMS sessions stay within budget |

When creating lock contention, use **two independent `Connection`s** and barriers/`CountDownLatch` to confirm one transaction holds the lock before the other waits. Avoid tests relying only on `Thread.sleep` and guessing DBMS state.

Never run heavy load tests against production databases. Deadline/cancellation and network-fault tests belong in monitored, load-controlled, reproducible test environments.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Letting clients pick arbitrary `LIMIT` | Can download millions of rows | Validate `pageSize` and cap server-side |
| Setting only `setMaxRows` with SQL missing `WHERE`/`LIMIT` | DBMS still burns heavy CPU/I/O | Enforce limits in SQL and design indexes |
| Assuming `fetchSize=100` caps total rows at 100 | Results can still contain millions of rows | Use real SQL limits/row caps |
| Reading `SELECT *` with large CLOBs for lists | Wastes heap and network | Select small columns for lists; load large body separately |
| Truncating silently via `setMaxFieldSize` | Data can be cut off silently | Design explicit previews and bound in SQL |
| Treating `setQueryTimeout` as whole-request deadline | Request can linger in other layers | Coordinate deadlines, DBMS timeouts, and cleanup |
| Using `Statement.cancel()` instead of `rollback()` | Transaction may remain open | Perform confirmed rollback and manage connection state |
| Retrying writes immediately after `commit()` timeout | Risk of duplicate writes, double charges | Idempotency keys and outcome reconciliation |
| Using `isValid()` to "prove rollback" | Confuses connection liveness with transaction state | Track commit/rollback phase separately |
| Raising pool size when SQL holds long locks | Adds load without fixing contention | Measure lock waits, query plans, and transaction scope |
| Taking sort column names from clients into SQL | SQL injection / altered query meaning | Allowlist identifiers, bind values |
| Using DB admin rights for read-only DAOs | Excessive blast radius on bugs | Least-privilege accounts, separated roles |

## 17. Implementation Checklist

Before releasing a search, reporting, or export DAO in a JDBC application, confirm:

1. **Authorization before query:** principal, tenant, and roles verified; DB account holds least privilege.
2. **Inputs bounded:** `pageSize`, filters, sorting, and export sizes cannot exceed server limits.
3. **SQL parameterized:** `PreparedStatement` for values, allowlists for column names/dynamic structure.
4. **Purpose-built queries:** select only needed columns, explicit `WHERE`/`ORDER BY`, `LIMIT` or keyset pagination.
5. **Time budget in place:** `setQueryTimeout` and appropriate DBMS/lock timeouts, accounting for pool and network timeouts.
6. **Row counts properly capped:** `setMaxRows` as defense, without breaking `pageSize + 1` for `hasNext`.
7. **Memory controlled:** `fetchSize` treated strictly as a hint; no unbounded materialization of ResultSets or large LOBs.
8. **Short-lived connections:** close `ResultSet/Statement/Connection`, bound pool size and concurrent exports.
9. **Safe cancellation:** cancel is not rollback; reconcile UNKNOWN commits before retrying.
10. **Instrumented and tested:** row counts, durations, pool pending counts, heap, lock waits, timeouts, tenant boundaries, and real driver semantics.

**Key takeaway:** In JDBC, effective resource limiting combines **input bounds + SQL design + JDBC APIs + DBMS/pool policies**. `setQueryTimeout` manages statement time, `setMaxRows` caps result rows, `setFetchSize` merely hints fetch batching, and `setMaxFieldSize` may truncate data by bytes. No single mechanism replaces authorization, `PreparedStatement`, selective queries, explicit transactions, and real observability. Placing budgets at every layer keeps DAOs **correct**, **access-secure**, and **available under load**.
