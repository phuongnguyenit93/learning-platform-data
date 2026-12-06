# Evaluating Memory Cost and Portability of Scrollable Cursors

> **Chapter:** Advanced ResultSets  
> **Scope:** Standard JDBC, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` across relational database management systems. Java examples use Java 17+ and JDBC 4.2+.

An administration screen needs to view the 500th record, return to the 20th record, and then jump to the end of the results. JDBC provides **scrollable cursors** (*scrollable result sets*) with `absolute()`, `relative()`, `previous()`, `first()`, and `last()`. However, if a query returns millions of rows, positional jumping can cause the driver to hold the entire result in memory or force the database to hold cursor resources longer. Moreover, **a requested `ResultSet` type does not mean the driver truly supports it or implements it identically across every DBMS**.

This lesson helps answer three design questions:

1. **Is scrolling genuinely needed?** Or does the application only need sequential reading, key lookups, or fetching a single page of data?
2. **Where does the cost live?** Java heap, driver buffers, database memory/server cursors, network, connection hold time, transactions, and database resources?
3. **Is it portable across drivers/DBMSs?** How are support, actual type, post-commit validity, and concurrent update visibility verified through APIs and tests?

The guiding conclusion is: **prefer `TYPE_FORWARD_ONLY` for sequential processing of large datasets; choose a scrollable cursor only when navigation truly requires it and you have measured the cost with the real driver**. This is an evaluation principle, not a rule forbidding scrollable cursors.

## 1. How Does a `ResultSet` Cursor Work?

After `executeQuery()`, a `ResultSet` maintains a logical position relative to the rows in the result. With `ResultSet.TYPE_FORWARD_ONLY`, the application typically uses `next()` to advance forward:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT id, category FROM audit_events ORDER BY id");
     ResultSet rs = statement.executeQuery()) {

    while (rs.next()) {
        long id = rs.getLong("id");
        String category = rs.getString("category");
        // Process each row; no need to move backward.
    }
}
```

Scrollable cursors expand the movement API:

| Method | Purpose | Points to remember |
|---|---|---|
| `next()` | Advance to the next row | Usable with every result set type |
| `previous()` | Move back to the previous row | Requires a scrollable result set |
| `first()` / `last()` | Move to the first/last row | `last()` may force the driver to scan or buffer all results |
| `beforeFirst()` / `afterLast()` | Position before the first / after the last row | Position holds no row to read |
| `absolute(n)` | Move to row `n`; positive counts from 1, negative counts from the end | `absolute(-1)` requires knowing the last row; `absolute(0)` moves before the first row |
| `relative(n)` | Shift `n` rows from the current position | `relative(0)` does not read a new row by itself |
| `getRow()` | Return the current row position, 1-based | Returns `0` when the cursor is not on a valid row; does not mean total row count |
| `isBeforeFirst()` / `isAfterLast()` | Query relative position | Empty-set results must be interpreted per the JDBC contract |
| `isFirst()` / `isLast()` | Query whether the current row is first/last | Some drivers may need extra work to determine the end of the result |

**Cursor movement is not SQL pagination.** `rs.absolute(500000)` navigates **inside the result set the query has already produced**; it does not turn the `SELECT` into a query with a new `WHERE` or `LIMIT` condition. If the initial result is huge, the application may still pay the cost of transferring, storing, or maintaining that result set.

## 2. Three `ResultSet` Types in JDBC

JDBC defines three cursor types via constants on `java.sql.ResultSet`:

| Type | Movement | Sees changes from other transactions? | What the application should expect |
|---|---|---|---|
| `TYPE_FORWARD_ONLY` | Primarily `next()` forward | Does not offer the snapshot/scroll contract of the two types below | Simple, suitable for single-pass processing; does not automatically guarantee unbuffered streaming |
| `TYPE_SCROLL_INSENSITIVE` | Can move forward/backward, jump positions | **Generally does not reflect** external changes occurring after the result set is created | Useful when needing to re-read a relatively stable result set |
| `TYPE_SCROLL_SENSITIVE` | Can move forward/backward, jump positions | Can reflect some external changes, though visibility depends on support/DBMS/isolation | **Must not assume** all concurrent updates/inserts/deletes appear immediately |

`TYPE_SCROLL_SENSITIVE` is not a "live data subscription." Changes from other transactions may remain invisible due to isolation levels, implementation, or driver limits. Even when the driver reports support for this type, do not build business logic that requires seeing all concurrent changes through an open cursor. If you need the latest data, you may need a fresh query or an appropriate event/pagination mechanism.

JDBC also has **concurrency mode**, independent of scroll type:

- `ResultSet.CONCUR_READ_ONLY`: read-only; typically suited for display screens, exports, and reports.
- `ResultSet.CONCUR_UPDATABLE`: some drivers allow updating rows via `ResultSet.updateXxx()` and `updateRow()` when the query/schema meets requirements.

Do not confuse `TYPE_SCROLL_SENSITIVE` with `CONCUR_UPDATABLE`. A result set can be scrollable yet read-only. Requesting cursor-based updates can require extra metadata, locks, or specific query conditions and add overhead, so this lesson prefers `CONCUR_READ_ONLY` when measuring the impact of **scrollability**.

## 3. Requesting a Cursor Type When Creating a Statement

Use the `Connection.prepareStatement()` overload taking type and concurrency parameters:

```java
String sql = """
    SELECT id, category, description
    FROM audit_events
    ORDER BY id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         sql,
         ResultSet.TYPE_SCROLL_INSENSITIVE,
         ResultSet.CONCUR_READ_ONLY
     );
     ResultSet rs = statement.executeQuery()) {

    System.out.println("Actual type = " + rs.getType());
    System.out.println("Actual concurrency = " + rs.getConcurrency());

    if (rs.getType() != ResultSet.TYPE_SCROLL_INSENSITIVE) {
        throw new SQLException("Requested scroll-insensitive ResultSet unavailable");
    }

    if (rs.absolute(5)) {
        System.out.printf("Row 5: id=%d, category=%s%n",
            rs.getLong("id"), rs.getString("category"));
    }

    if (rs.previous()) {
        System.out.printf("Row 4: id=%d%n", rs.getLong("id"));
    }

    if (rs.last()) {
        System.out.printf("Last row: id=%d; cursor row=%d%n",
            rs.getLong("id"), rs.getRow());
    }

    rs.beforeFirst(); // Can iterate from the start again.
    while (rs.next()) {
        // Process each row.
    }
}
```

**Row index differs from primary key.** `rs.absolute(5)` selects the **fifth row in result order**, not the row with `id = 5`. If there are gaps in keys, or filtered/sorted data, `id` and position do not match.

**Do not write code assuming the driver accepted the request.** On some drivers, an unsupported type/concurrency causes `prepareStatement()` to throw `SQLException`; in other cases, the driver may return a downgraded configuration and issue an `SQLWarning`. Check `ResultSet.getType()` and `getConcurrency()` on the **actual result**, not just the passed arguments.

## 4. Checking Support Before Use

JDBC provides `DatabaseMetaData` to query driver/database capabilities:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

static void printCapabilities(Connection connection) throws SQLException {
    DatabaseMetaData meta = connection.getMetaData();

    int[] types = {
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.TYPE_SCROLL_SENSITIVE
    };

    for (int type : types) {
        boolean typeSupported = meta.supportsResultSetType(type);
        boolean readOnlySupported = typeSupported
            && meta.supportsResultSetConcurrency(
                type, ResultSet.CONCUR_READ_ONLY
            );
        boolean updatableSupported = typeSupported
            && meta.supportsResultSetConcurrency(
                type, ResultSet.CONCUR_UPDATABLE
            );

        System.out.printf(
            "type=%d supported=%s readOnly=%s updatable=%s%n",
            type, typeSupported, readOnlySupported, updatableSupported
        );
    }

    System.out.println("Driver: " + meta.getDriverName()
        + " / " + meta.getDriverVersion());
    System.out.println("DBMS: " + meta.getDatabaseProductName()
        + " / " + meta.getDatabaseProductVersion());
}
```

Check type and concurrency **together**, because a driver may support `TYPE_SCROLL_INSENSITIVE` with `CONCUR_READ_ONLY` but not with `CONCUR_UPDATABLE`.

Other related APIs:

| API | Used to check |
|---|---|
| `DatabaseMetaData.supportsResultSetType(type)` | Whether the driver/database reports support for the cursor type |
| `supportsResultSetConcurrency(type, concurrency)` | Support for combining type and concurrency |
| `supportsResultSetHoldability(holdability)` | Support for keeping cursors across commits under a holdability mode |
| `Connection.getHoldability()` | Holdability setting of the connection |
| `ResultSet.getHoldability()` | Actual value of the result set |
| `ResultSet.getType()` / `getConcurrency()` | Type and concurrency of the created result set |
| `Statement.getWarnings()` / `Connection.getWarnings()` | May contain warnings about configuration adjustments or other conditions |

Metadata is a **screening step**, not a guarantee of performance or every runtime behavior. One driver may report support while implementing it by loading the entire result into heap; another driver may downgrade when the query is unsuitable. After checking metadata, you must still **create the result set, check its actual type, and run cursor tests**.

### Reading Warnings to Detect Downgrades

```java
import java.sql.SQLWarning;

static void reportWarnings(PreparedStatement statement)
        throws SQLException {

    for (SQLWarning warning = statement.getWarnings();
         warning != null;
         warning = warning.getNextWarning()) {

        System.err.printf(
            "JDBC warning: state=%s code=%d message=%s%n",
            warning.getSQLState(),
            warning.getErrorCode(),
            warning.getMessage()
        );
    }
}
```

Not every driver emits a warning for the same case. **Absence of warnings does not mean the requested cursor type was fully honored.** Production code should log selectively and avoid logging sensitive SQL parameters.

## 5. Memory Cost: Scrolling Often Requires Holding More State

A forward-reading cursor can discard a row once processed, whereas a cursor allowing backward movement needs a way to **re-access** earlier rows. Drivers/databases can implement this using several strategies:

1. **Client-side buffering:** the driver keeps rows and column data in Java heap or its own buffers. Going backward is fast, but memory grows with row/column count.
2. **Server-side cursors:** the DBMS maintains a cursor, snapshot, temporary space, or query state; the driver fetches portions as needed. Java heap may be lower, but server, network, and connection costs differ.
3. **Hybrid mechanisms:** the driver fetches partially, caches traversed rows, maintains metadata, and fetches in blocks; operations like `last()` can cause the cache to swell.
4. **Database materialization:** queries with `ORDER BY`, `DISTINCT`, or large joins may need to sort/materialize on the server **even when Java uses `TYPE_FORWARD_ONLY`**.

Thus, **you cannot infer from the name `TYPE_SCROLL_INSENSITIVE` that all data definitely lives in Java heap**, nor can you infer from `TYPE_FORWARD_ONLY` that the driver truly streams without buffering. These concepts are **JDBC behavioral contracts**, not specifications of each driver's buffering algorithm.

### A Size Estimate to Frame the Right Questions

Suppose a query returns **100,000 rows**, each having around **2 KiB of binary data**. The raw payload alone is about **195 MiB** (100,000 × 2,048 bytes), excluding Java objects, references, arrays, string decoding, driver buffers, and metadata. If the application itself collects rows into a `List` or the driver materializes everything, the footprint can be considerably higher.

This is an **order-of-magnitude estimate**, not a claim that a specific JDBC setup consumes that exact heap. Actual cost also depends on column count, data types, compression, wire format, and how the driver retains rows.

| Decision | Cost risk |
|---|---|
| `SELECT *` with large `BLOB`/`TEXT` columns | Increases bytes transferred, memory, and materialization time |
| `TYPE_SCROLL_INSENSITIVE` followed immediately by `last()` | May force loading all rows to find the end of the result set |
| Repeatedly calling `absolute(-1)` or `isLast()` | May trigger suboptimal scrolling and fetching |
| `setFetchSize(100)` | May reduce per-trip fetch size if supported by the driver; **does not** limit total rows |
| Reading `ResultSet` and adding every row to an `ArrayList` | **Application materializes everything itself** even if the result set streams |
| Keeping a cursor open while a user slowly views pages | Holds connections, server resources, and potentially long transactions |
| Unnecessarily using `CONCUR_UPDATABLE` | May incur extra metadata/locking overhead or restrict supported queries |

**Two places can consume large amounts of memory independently:** driver-managed buffers and application-created collections. When measuring, check both rather than attributing all heap growth to scrollable cursors.

## 6. `fetchSize` Does Not Guarantee Streaming

`Statement.setFetchSize(int rows)` is a **hint** for how many rows the driver should fetch at a time:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         "SELECT id, category FROM audit_events ORDER BY id",
         ResultSet.TYPE_FORWARD_ONLY,
         ResultSet.CONCUR_READ_ONLY
     )) {

    ps.setFetchSize(256);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            process(rs.getLong("id"), rs.getString("category"));
        }
    }
}
```

In this example, `process(long, String)` is the application's processing function; **do not retain all rows** if the goal is streaming.

`ps.getFetchSize()` returns the configured/reported fetch size per the API, **not proof** that the driver is fetching exactly 256 rows per network round-trip. Streaming behavior depends on the driver:

- **PostgreSQL JDBC (pgJDBC):** cursor-based fetching typically requires the connection to have `autoCommit=false`, `TYPE_FORWARD_ONLY`, and a positive fetch size, along with compatible query/driver conditions. With `autoCommit=true`, the entire result set may be fetched at once regardless of fetch size. Holding a transaction open while scanning many rows increases connection occupancy and may prolong snapshots.
- **MySQL Connector/J:** has cursor-based fetching via driver options (such as `useCursorFetch`) and positive fetch size under matching conditions; other streaming modes have different behaviors/constraints. Do not apply PostgreSQL settings to MySQL or vice versa.
- **Other drivers:** some do not support streaming fetch for all result set types; some use server-side cursors, while others buffer everything.

These details are **items to verify against documentation and integration tests for the target driver version**, not universal JDBC contracts. With `TYPE_SCROLL_INSENSITIVE`, even when `setFetchSize(256)` is accepted, the driver may still need to materialize the entire result set to support `previous()`/`absolute()`.

**Transaction note:** Do not toggle `setAutoCommit()` mid-way while using an open `ResultSet` to try to "enable streaming"; changing auto-commit state can end transactions, close cursors, or alter query semantics. Configure it before executing SQL, and properly finish the transaction after reading.

## 7. Holdability: Does the Cursor Survive `commit()`?

Beyond type and concurrency, JDBC has the **holdability** attribute:

- `ResultSet.CLOSE_CURSORS_AT_COMMIT`: cursors are closed when the transaction commits under this contract.
- `ResultSet.HOLD_CURSORS_OVER_COMMIT`: cursors are kept across commits if supported by the driver/database.

You can request holdability using an overload of `prepareStatement()`:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    int holdability = ResultSet.CLOSE_CURSORS_AT_COMMIT;

    if (!meta.supportsResultSetHoldability(holdability)) {
        throw new SQLException("Requested holdability not supported");
    }

    try (PreparedStatement ps = connection.prepareStatement(
             "SELECT id FROM audit_events ORDER BY id",
             ResultSet.TYPE_SCROLL_INSENSITIVE,
             ResultSet.CONCUR_READ_ONLY,
             holdability
         );
         ResultSet rs = ps.executeQuery()) {

        System.out.println("Actual holdability: " + rs.getHoldability());
        // Run the query within appropriate transaction boundaries.
    }
}
```

Some implementations may not support the requested combination of holdability/scroll type. `HOLD_CURSORS_OVER_COMMIT` is not free: a cursor held across commits may need to retain data or resources longer, and **does not guarantee** handling all concurrent changes. Do not keep a result set open across a chain of user HTTP requests just because holdability permits it: connection pools, database resources, timeouts, and consistency can become major problems.

When the application manages transactions manually, commit/rollback still belongs to the component owning the `Connection`. A DAO should not commit just to test whether a cursor remains readable when a service shares the transaction across multiple operations.

## 8. Safe Navigation Example on a Scrollable Result Set

To illustrate cursor positions without relying on contiguous IDs, use an explicitly ordered table.

### Schema and Sample Data

```sql
CREATE TABLE audit_events (
    id BIGINT PRIMARY KEY,
    category VARCHAR(40) NOT NULL,
    description VARCHAR(2048) NOT NULL
);

INSERT INTO audit_events (id, category, description) VALUES
    (10, 'LOGIN', 'User login'),
    (20, 'ORDER', 'Create order'),
    (40, 'PAYMENT', 'Payment'),
    (70, 'ORDER', 'Cancel order'),
    (90, 'LOGIN', 'User logout');
```

These SQL statements use standard types/expressions; deployment environments may need adjustments for string types or Unicode encoding policies.

### Navigating and Reading

```java
String sql = """
    SELECT id, category, description
    FROM audit_events
    ORDER BY id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         sql, ResultSet.TYPE_SCROLL_INSENSITIVE,
         ResultSet.CONCUR_READ_ONLY
     );
     ResultSet rs = ps.executeQuery()) {

    if (rs.getType() != ResultSet.TYPE_SCROLL_INSENSITIVE) {
        throw new SQLFeatureNotSupportedException(
            "This example requires scroll-insensitive ResultSet"
        );
    }

    if (rs.absolute(3)) {
        System.out.println(rs.getLong("id")); // 40
        System.out.println(rs.getRow());      // 3
    }

    if (rs.previous()) {
        System.out.println(rs.getLong("id")); // 20
    }

    if (rs.last()) {
        System.out.println(rs.getLong("id")); // 90
    }

    if (rs.absolute(-2)) {
        System.out.println(rs.getLong("id")); // 70
    }

    rs.beforeFirst();
    int visited = 0;

    while (rs.next()) {
        visited++;
    }
    System.out.println("Visited: " + visited); // 5
}
```

Add `import java.sql.SQLFeatureNotSupportedException;` for this example snippet.

**Why include `ORDER BY id`?** Row order of a `SELECT` **without `ORDER BY` is not guaranteed**. Calling `absolute(3)` on a query lacking explicit ordering causes the same code to return different rows across runs or DBMSs. Even with `ORDER BY category`, rows sharing the same `category` do not have a stable order; add `id` as a tie-breaker.

When the result is empty, methods like `first()`, `last()`, and `absolute(1)` may return `false`; do not call `getLong()` unless positioned on a valid row. After `beforeFirst()` or `afterLast()`, do not read columns either because the cursor is not on a row.

## 9. Writing Fallback Code Instead of Relying Strictly on Scrollable Cursors

A DAO library used across multiple DBMSs should know exactly **which capabilities are mandatory** and have an alternative strategy when scrollable cursors are unsupported.

Example of the same `SELECT`, **scrolling only if metadata permits and the actual type matches**, otherwise processing sequentially:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

static void inspectEvents(DataSource dataSource) throws SQLException {
    String sql = """
        SELECT id, category
        FROM audit_events
        ORDER BY id
        """;

    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();

        boolean canRequestScroll =
            meta.supportsResultSetType(
                ResultSet.TYPE_SCROLL_INSENSITIVE
            ) &&
            meta.supportsResultSetConcurrency(
                ResultSet.TYPE_SCROLL_INSENSITIVE,
                ResultSet.CONCUR_READ_ONLY
            );

        int requestedType = canRequestScroll
            ? ResultSet.TYPE_SCROLL_INSENSITIVE
            : ResultSet.TYPE_FORWARD_ONLY;

        try (PreparedStatement ps = connection.prepareStatement(
                 sql, requestedType, ResultSet.CONCUR_READ_ONLY
             );
             ResultSet rs = ps.executeQuery()) {

            if (rs.getType() == ResultSet.TYPE_SCROLL_INSENSITIVE) {
                if (rs.last()) {
                    System.out.println(
                        "Last event ID: " + rs.getLong("id")
                    );
                }
                rs.beforeFirst();
            } else {
                System.out.println(
                    "Scrollable ResultSet unavailable; scanning forward"
                );
            }

            while (rs.next()) {
                System.out.printf("%d %s%n",
                    rs.getLong("id"),
                    rs.getString("category"));
            }
        }
    }
}
```

This version provides **graceful degradation when the driver returns a type different from the requested one**. However, if `prepareStatement(...)` **throws immediately when requesting scroll**, it does not automatically retry; that is intentional to **avoid swallowing all SQL errors**. In a real library API, you can catch **specifically** `SQLFeatureNotSupportedException` or driver-verified "unsupported feature" error codes, close the associated statement/connection, and re-prepare the SQL with `TYPE_FORWARD_ONLY`. Do not catch every `SQLException` to fall back, because network errors, permissions, or SQL syntax errors are not missing scroll support.

If the business requirement genuinely needs "go to record 500" rather than simply running a `next()` loop, the forward-only fallback can use **SQL paging** to retrieve the page containing that record without loading the entire result into Java.

## 10. Replacing Scrolling with Keyset Pagination for Large Datasets

The need to "go to the next page" differs from the need to "hold the entire result set and jump anywhere." When querying large results, SQL-side pagination is usually better suited.

### 10.1. Fetching the Next Page with a Stable Key

**PostgreSQL/MySQL** `LIMIT` syntax example:

```sql
SELECT id, category, description
FROM audit_events
WHERE id > ?
ORDER BY id
LIMIT ?;
```

Save `lastSeenId` as the last ID of the previous page; next time, bind that ID to the first `?` and page size to the second `?`. Do not hold a `ResultSet` or connection open between requests; each page is a short query.

Java pattern:

```java
record AuditEvent(long id, String category, String description) {}

static List<AuditEvent> nextPage(
        DataSource dataSource, long lastSeenId, int pageSize
) throws SQLException {

    if (pageSize < 1 || pageSize > 500) {
        throw new IllegalArgumentException("Invalid pageSize");
    }

    String sql = """
        SELECT id, category, description
        FROM audit_events
        WHERE id > ?
        ORDER BY id
        LIMIT ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
             sql, ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY
         )) {

        ps.setLong(1, lastSeenId);
        ps.setInt(2, pageSize);

        try (ResultSet rs = ps.executeQuery()) {
            List<AuditEvent> page = new ArrayList<>(pageSize);

            while (rs.next()) {
                page.add(new AuditEvent(
                    rs.getLong("id"),
                    rs.getString("category"),
                    rs.getString("description")
                ));
            }
            return page;
        }
    }
}
```

Also import `java.util.ArrayList`, `java.util.List`, and the `java.sql`/`javax.sql.DataSource` types used in the example.

**Correctness:** `id` must have a stable, unique order; paginating by `category` requires a tie-breaker such as `(category, id)` with matching keyset conditions. When data is inserted/deleted/updated while paginating across pages, pages may reflect different points in time. To export a consistent snapshot, establish isolation, snapshot, or watermark rules per your DBMS and business requirements. Do not assume keyset pagination inherently "reads a single snapshot" when each page uses a new transaction.

### 10.2. Limits of `OFFSET` and Keyset

`LIMIT ? OFFSET ?` is convenient for "jumping to page 50," but large offsets can force the database to scan/skip many preceding rows and become inefficient. Keyset is usually efficient for "next page" when the sort column is indexed and data is large. Conversely, keyset **does not inherently support jumping to arbitrary page numbers** without key checkpoints or supporting structures.

Do not confuse:

- `rs.absolute(n)`: moving inside an already fetched/open result.
- `LIMIT/OFFSET`: asking the database to return only a slice of the result set in a specified order.
- **Keyset**: querying the next page using the last seen key.

Choosing among them depends on product UX, data volume, snapshot requirements, arbitrary page-jumping needs, and database indexes.

## 11. Do Not Use `last()` to Count Huge Row Sets

A common trick with scrollable cursors:

```java
rs.last();
int totalRows = rs.getRow();
rs.beforeFirst();
```

This can work for small results if the cursor truly scrolls, but it is **unsuitable as a default strategy to count millions of records**:

- `last()` may force the driver to read/materialize the entire result or perform many round-trips with the server.
- `getRow()` uses `int` to represent position; in the API it is not an independent `COUNT(*)` aggregation mechanism, and huge datasets can exceed meaningful bounds.
- After `beforeFirst()`, you iterate over the already read rows to process them; you may both pay the full-load cost and hold results for a long time.

If the UI needs the number of rows matching a filter, consider a separate `SELECT COUNT(*) ...` query:

```sql
SELECT COUNT(*)
FROM audit_events
WHERE category = ?;
```

However, database counting also has cost with complex filters, may reflect a different snapshot from the data page if not in the same isolation/transaction, and is not always necessary for the UI. Many interfaces only need a "Load more" button instead of an exact total page count.

## 12. Designing an Experiment to Measure Heap and Actual Cost

Do not draw conclusions from a single configuration line such as `TYPE_SCROLL_INSENSITIVE` or `setFetchSize(100)`. **Measure and compare on the same data, same driver, same DBMS, and same environment.**

### 12.1. Proposed Scenario Suite

Generate test data matching production scale (e.g., 10,000, 100,000, and 1,000,000 rows). Choose queries containing both small and large columns:

| Scenario | Reading approach | Goal |
|---|---|---|
| A — `TYPE_FORWARD_ONLY`, default fetch size | `while (rs.next())`, without storing all rows | Driver baseline |
| B — `TYPE_FORWARD_ONLY`, positive fetch size and proper driver streaming config | Single-pass scan | Measure impact of fetch size/server cursor |
| C — `TYPE_SCROLL_INSENSITIVE`, single-pass scan | `while (rs.next())` | Measure cost of scrollability alone |
| D — `TYPE_SCROLL_INSENSITIVE`, jump to end then return | `last()`, `beforeFirst()`, scan | Measure navigation/materialization cost |
| E — SQL keyset, fixed page size | Separate query per page, close resources | Evaluate approach without long-lived cursors |
| F — `TYPE_SCROLL_SENSITIVE` (if supported) | Scroll and test concurrent changes | Measure sensitivity/portability; do not assume always available |

**Ensure fair comparisons:** scenarios A/B/C run the same query and process the same rows; D performs an extra operation and must be reported as measuring **a different workflow** (jump to end then scan). Do not claim a cursor type is "X% slower" if you changed SQL, indexes, column counts, or dataset at the same time.

### 12.2. Metrics to Collect

- **Timing:** start of `executeQuery()`, time to read first row, time to read last row, `close()` time, and total use-case duration.
- **Java memory:** peak heap/RSS, object allocations, and GC pauses; with `TYPE_SCROLL_INSENSITIVE`, observe whether memory rises during `executeQuery()` or gradually in the `next()` loop.
- **Database resources:** open sessions/cursors, query memory grants, temporary files, sorts, transaction age, snapshots, and lock duration if any.
- **Network:** bytes transferred, round-trips or network wait time, batch-fetching behavior.
- **Connection pool:** connection hold time and requests waiting for connections.
- **Correctness:** row count and ordering returned, `previous()/absolute()` behavior, concurrent change visibility.

### 12.3. Timing Harness Without Accumulating Data

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

record ScanStats(long rows, long elapsedNanos) {}

static ScanStats scan(
        DataSource dataSource,
        int resultSetType,
        int fetchSize
) throws SQLException {

    long start = System.nanoTime();
    long rows = 0;

    String sql = """
        SELECT id, category, description
        FROM audit_events
        ORDER BY id
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
             sql, resultSetType, ResultSet.CONCUR_READ_ONLY
         )) {

        ps.setFetchSize(fetchSize);

        try (ResultSet rs = ps.executeQuery()) {
            System.out.printf(
                "requested=%d actual=%d fetch=%d%n",
                resultSetType, rs.getType(), ps.getFetchSize()
            );

            while (rs.next()) {
                // Read data sufficiently to simulate a realistic workload.
                rs.getLong("id");
                rs.getString("category");
                rs.getString("description");
                rows++;
            }
        }
    }

    return new ScanStats(rows, System.nanoTime() - start);
}
```

Comparison example:

```java
ScanStats forward = scan(
    dataSource, ResultSet.TYPE_FORWARD_ONLY, 256
);
ScanStats scroll = scan(
    dataSource, ResultSet.TYPE_SCROLL_INSENSITIVE, 256
);

System.out.println("Forward: " + forward);
System.out.println("Scroll: " + scroll);
```

**Limitations of this harness:**

1. `System.nanoTime()` measures only elapsed time, **not heap or peak memory**. Use Java Flight Recorder (JFR), a profiler, or appropriate JVM/server metrics to measure allocations/GC and RSS.
2. A single run is insufficient to draw conclusions: use warm-up, multiple iterations, and control caching, GC, JIT, and run order.
3. `ps.setFetchSize(256)` **does not guarantee** actual streaming; check driver documentation and settings.
4. If the driver does not support the scrollable type, the test must record unsupported/downgraded rather than comparing measurements as if both types were executed.
5. `getString()` can allocate Strings; if you retain those Strings in a List, you are measuring **application** memory as well, not just driver buffers.
6. Measure `last()/absolute()` in a separate case because they may trigger fetching or materialization that sequential iteration does not require.

## 13. Portability Testing Across Drivers/DBMSs

Portability is not just whether SQL runs. You must test specific cursor contracts:

| Criterion | Test | Question when failing |
|---|---|---|
| Creating `TYPE_SCROLL_INSENSITIVE` | `supportsResultSetType` then `prepareStatement(...)` | Does the driver not support it, or not support the concurrency combination? |
| Actual type | `rs.getType()` and `rs.getConcurrency()` | Did the driver downgrade despite a valid API request? |
| Movement | `first()`, `absolute(3)`, `previous()`, `last()`, `beforeFirst()` | Are boolean return values, positions, and data accurate on sample data? |
| Empty result | Test `first()`, `last()`, `absolute(1)` | Does the code attempt to read columns when not on a valid row? |
| `TYPE_SCROLL_SENSITIVE` | Open cursor, second transaction `UPDATE` then commit | Does the change appear, and under which isolation level? |
| Fetch size | Scan large dataset across various `fetchSize` values | Do heap, time-to-first-row, or server cursors actually change? |
| Holdability | Check metadata, create cursor with mode, and commit | Does the cursor close/stay open per contract? |
| Multiple results/statements | Open another statement on the same connection | Does the driver restrict concurrent result reading? |
| Early cancellation | Close result set or client timeout | Is the connection returned to pool, and is the server cursor released? |
| Large volume | 100,000+ rows, large payloads | Does it exceed heap, time out, or hold DB resources too long? |

**When testing sensitive cursors:** modify a row from a second connection and commit, then on the open result set re-read the affected row. Record the isolation level and driver settings; do not conclude there is a bug if a change is not visible, because the DBMS/driver may not guarantee full sensitivity or the transaction snapshot may retain older data.

**When testing holdability:** do not run `commit()` experiments on a connection belonging to an active service transaction. Create a dedicated test connection; inspect `Connection.getHoldability()`, `ResultSet.getHoldability()`, cursor state before/after commit, and close resources properly.

## 14. Avoiding Common Design Mistakes

| Mistake | Possible consequence | Solution |
|---|---|---|
| "`TYPE_FORWARD_ONLY` definitely uses no RAM" | Driver may still buffer all rows | Measure heap, verify driver streaming behavior |
| "`TYPE_SCROLL_INSENSITIVE` definitely buffers on the client" | May be implemented with server-side cursors/caches | Measure both client and DBMS; do not infer from type name |
| Requesting scroll type then calling `absolute()` immediately | May be downgraded or unsupported | Check metadata, actual type, and implement fallback |
| `SELECT *` then `last()` to know total rows | Can transfer lots of useless data | Select only needed columns; use `COUNT(*)`/paging when genuinely needed |
| Believing `TYPE_SCROLL_SENSITIVE` reflects all changes in real time | Data display inconsistent with expectations | Verify sensitivity, isolation; re-query when needed |
| Treating `fetchSize` as a row limit | Can still return millions of rows | Use `LIMIT`/paging or business bounds |
| Using `absolute(500000)` to optimize pagination | May have already loaded/held a massive result set | Switch to SQL paging/keyset |
| Keeping a `ResultSet` alive across HTTP requests | Pool exhaustion, stale data, cursor timeout | Close per request; store bookmark/keyset |
| DAO closing a connection borrowed from a service | Multi-DAO transaction breaks | Service owns connection; DAO closes only statement/result set |
| Forgetting `ORDER BY` when testing `absolute(n)` | Data order changes across runs | Define order with key and tie-breaker |
| Using `CONCUR_UPDATABLE` when only reading | Increases query restrictions and unnecessary overhead | Use `CONCUR_READ_ONLY` |
| Calling `rs.getRow()` as "total rows" at any position | Incorrect cursor position semantics | `getRow()` is current row; count with an appropriate query |

## 15. Practice Exercises

1. **Inspect driver capabilities:** print `DatabaseMetaData` for all three `ResultSet` types and both concurrencies; record the JDBC driver and DBMS name/version. Create a scroll-insensitive cursor and verify actual `getType()`/`getConcurrency()`.
2. **Practice positioning:** create five `audit_events` rows as in Section 8; call `absolute(3)`, `previous()`, `last()`, `absolute(-2)`, and `beforeFirst()`. Explain why `absolute(3)` returns `id = 40` instead of `id = 3`.
3. **Ordering trap:** remove `ORDER BY`, re-run the test on different data, and explain why the application must not rely on an accidental observed order.
4. **Fallback:** modify `inspectEvents()` to catch specifically *feature unsupported* errors at statement creation and fall back to forward-only, while rethrowing other network/SQL errors.
5. **Memory comparison:** generate a dataset of around 100,000 rows with large descriptions. Measure `TYPE_FORWARD_ONLY` and `TYPE_SCROLL_INSENSITIVE` under identical conditions; use JFR or a profiler to observe peak heap and allocations.
6. **Cost of jumping to the end:** on scroll-insensitive, compare time and memory between scanning sequentially vs. calling `last()` first and then `beforeFirst()`. Discuss the impact of materialization.
7. **Check `fetchSize`:** run with `0`, `100`, and `1000` on your target driver; record whether heap, time-to-first-row, bandwidth, and connection hold time change. Do not assume `0` has the same execution meaning across drivers.
8. **Holdability and commit:** check `supportsResultSetHoldability()` then run a commit test on a test connection; verify whether the cursor remains readable or closes.
9. **Sensitive cursor:** if supported by the driver, open `TYPE_SCROLL_SENSITIVE` and update a row from another connection. Measure change visibility under the declared isolation level, without assuming all changes must appear.
10. **Pagination design:** replace `absolute(500000)` with a keyset query `WHERE id > ? ORDER BY id LIMIT ?`; analyze trade-offs regarding random jumping, ordering guarantees, and mutating data.

### Decision Checklist Before Choosing a Scrollable Cursor

- **Requirement:** does the user genuinely need to go backward/jump within **the same open result set**, or only fetch the next page?
- **Data:** have maximum row counts and per-row sizes been bounded/measured?
- **Driver:** does it accurately support the requested type, concurrency, and holdability? What does `ResultSet.getType()` return?
- **Memory:** have peak heap, driver/database memory, and the effect of calling `last()` been measured?
- **Lifecycle:** do the cursor and connection close within one request/use case, or stay open long across user interactions?
- **Correctness:** is there an `ORDER BY` with sufficient tie-breakers, empty-result handling, and appropriate isolation?
- **Fallback:** if scrolling is unavailable, can forward-only, `LIMIT/OFFSET`, keyset, or ID-based queries be used?
- **Testing:** have integration tests run on every real driver/DBMS the product supports?

**Completion criteria:** learners accurately distinguish `ResultSet` types and cursor movement APIs; recognize that memory cost can reside on both client and database; verify actual support via `DatabaseMetaData`, `getType()`, `getConcurrency()`, and holdability; do not confuse `fetchSize` with row limits; and design measurements, portability tests, and paginated-query alternatives when processing large result sets.
