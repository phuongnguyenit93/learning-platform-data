# Handling Mutating Data While Reading Multiple Pages

## 1. Why is multi-page reading hard when data changes continuously?

In a Java application using **JDBC** to access a relational database, the data-access layer typically obtains a `Connection` from a `DataSource`, prepares SQL via `PreparedStatement`, and maps each `ResultSet` row into Java objects. When a table has only a few hundred rows, reading the entire result is simple. Yet for millions of orders, transactions, events, or report records, the application usually must **read in multiple pages** to bound memory, connection hold times, and database load.

Trouble arises when pages are not read at the same instant:

1. The application reads page 1.
2. Other users insert, delete, or update rows.
3. The application reads page 2 based on page 1's position.
4. The aggregator or export receives **duplicate rows, missing rows, or values belonging to different points in time**.

This is not merely a SQL performance issue. It is a **consistency problem during data scans**. To solve it properly, first clarify what the application promises:

- **User-facing list browsing:** a row may change status between page turns; the goal is typically avoiding needless duplicates and responding fast.
- **Point-in-time report export:** requires a consistent dataset, avoiding mixing versions or skipping rows belonging to the same snapshot.
- **Resumable background job:** needs checkpoints and idempotency so reprocessing never triggers duplicate side effects.
- **Continuous change synchronization:** may require event streams, change tables, or CDC (*change data capture*), rather than repeatedly scanning a table with SQL.

**Lesson objectives:** understand `OFFSET` skew, design keyset pagination with deterministic ordering, apply boundary watermarks and transaction isolation properly, analyze mutations to sort keys/filters, and apply JDBC, checkpoints, and reconciliation for safe large-scale scans.

## 2. How OFFSET pagination can skip or duplicate rows

Suppose the `orders` table has ordered IDs:

```text
Initial:   [10, 20, 30, 40, 50]
Page size: 2 rows
```

Two common SQL queries:

```sql
-- Page 1:
SELECT id FROM orders ORDER BY id ASC LIMIT 2 OFFSET 0;

-- Page 2:
SELECT id FROM orders ORDER BY id ASC LIMIT 2 OFFSET 2;
```

With **no mutations**, page 1 returns `[10, 20]` and page 2 returns `[30, 40]`.

### 2.1. Deleting a row before the OFFSET position

Between the two reads, another transaction deletes row `10`:

```text
Page 1 already read:  [10, 20]
Data after delete:    [20, 30, 40, 50]
Page 2 OFFSET 2:      [40, 50]
                       ↑
                   Skipped 30
```

`OFFSET 2` means **skip the first two rows of the result at the moment of the second query**, not "resume right after page 1's snapshot." After the deletion, row `30`'s position shifted.

### 2.2. Inserting a row before the OFFSET position

Between pages, a transaction inserts ID `15`:

```text
Page 1 already read:  [10, 20]
Data after insert:    [10, 15, 20, 30, 40, 50]
Page 2 OFFSET 2:      [20, 30]
                       ↑
                  Repeated 20
```

Updates to **columns used in `ORDER BY`** can similarly shift row positions and produce the same bugs.

### 2.3. Missing ORDER BY is even harder to control

```sql
SELECT id, status FROM orders LIMIT 100 OFFSET 100;
```

Without `ORDER BY`, the database does not guarantee a stable row order. Even with no concurrent writes, execution plans and scan orders can change. **Always specify a deterministic order** when paginating, adding a unique column to resolve ties among rows sharing sort values.

`OFFSET` is not always wrong: it suits UIs asking for "page 12," relatively static datasets, or pages read within a single consistent snapshot transaction. For continuously mutating datasets and deep multi-page scans, however, it is unreliable for exactly-once traversal.

## 3. Keyset pagination: using the last row's key instead of position

**Keyset pagination** (also called seek or cursor pagination) selects the next page using the **last sort-key value already read**, rather than counting and skipping `OFFSET` rows.

With a unique, **immutable** `id` key, the SQL looks like:

```sql
-- First page, last_id = 0 (assuming all ids > 0):
SELECT id, status
FROM orders
WHERE id > ?
ORDER BY id ASC
LIMIT ?;

-- Next page, last_id = last id from previous page:
SELECT id, status
FROM orders
WHERE id > ?
ORDER BY id ASC
LIMIT ?;
```

If page 1 returned `[10, 20]` and row `10` is deleted, `id > 20` still picks `[30, 40]`. If ID `15` is inserted, row `20` does not reappear. That is a major advantage over `OFFSET`.

```mermaid
flowchart LR
    Start["lastId = 0"] --> Page1["Page 1: 10, 20"]
    Page1 --> Cursor1["lastId = 20"]
    Cursor1 --> Page2["Page 2: id > 20 → 30, 40"]
    Page2 --> Cursor2["lastId = 40"]
    Cursor2 --> Page3["Page 3: id > 40 → 50"]
    Page3 --> End["Empty page: done"]
```

### Conditions for reliable results

- Ordering must be **deterministic**: `ORDER BY id ASC` on unique `id`, or a key tuple ending in a unique key.
- Cursor columns should remain **immutable** throughout the scan. If a row changes its sort key from before the cursor to after it, it can be read twice.
- Essential filter predicates must remain **identical across every page**, such as `tenant_id`, authorization scope, and time bounds.
- Never flip sort direction mid-traversal; for `DESC`, adjust comparison operators accordingly.
- Keyset prevents positional drift, yet **does not create a fixed snapshot**: a row deleted before its turn will not be read; a new qualifying row inserted past the cursor may appear.

| Property | `OFFSET` | Keyset |
|---|---|---|
| Positioning next page | Number of rows to skip | Last key read |
| Effect of inserts/deletes before current page | Shifts positions, causing duplicates/skips | Does not shift cursor based on preceding row count |
| Jumping directly to "page 500" | More natural | Usually requires stepping through cursors or extra indexing |
| Very deep queries | DB may have to scan/skip many rows | Can seek via an appropriate index |
| Snapshot consistency | Not guaranteed automatically | Not guaranteed automatically |
| Sort key requirements | Stable order still required | Explicit sort key and matching cursor required |

## 4. Multi-column orderings require a unique tie-breaker

Many applications sort by `created_at` or `updated_at`. Because two records can carry identical timestamps,

```sql
ORDER BY created_at ASC
```

does not establish deterministic ordering. Use:

```sql
ORDER BY created_at ASC, id ASC
```

After reading a last row with `created_at = :lastCreatedAt` and `id = :lastId`, the next page must fetch rows **greater in lexicographic order**:

```sql
-- Illustrative LIMIT syntax for PostgreSQL/MySQL.
SELECT id, created_at, status
FROM audit_events
WHERE tenant_id = ?
  AND (
        created_at > ?
        OR (created_at = ? AND id > ?)
      )
ORDER BY created_at ASC, id ASC
LIMIT ?;
```

Parameter bindings in order are `tenantId`, `lastCreatedAt`, `lastCreatedAt`, `lastId`, and `pageSize`. In `PreparedStatement`, both timestamp positions must receive the **exact same value** from the last row; `id` breaks ties at that instant.

| Creation time | ID | After cursor `(10:00, 21)`? |
|---|---:|---|
| 09:59 | 90 | No |
| 10:00 | 19 | No |
| 10:00 | 21 | No, already read |
| 10:00 | 22 | Yes |
| 10:01 | 2 | Yes |

Some DBs allow tuple comparisons like `(created_at, id) > (?, ?)`, though syntax and optimizer handling vary across DBMSs. The expanded `OR` expression above states the condition explicitly and is easy to inspect.

**Data-type caveats:**

- `created_at` should be `NOT NULL`, or you need dedicated pagination rules for `NULL`. Standard `>`/`=` comparisons against `NULL` do not behave like ordinary values.
- For timestamps, preserve **exact precision and timezone conventions** when reading and re-binding cursors. Avoid string conversions that truncate precision and cause microsecond-tied rows to be skipped.
- `updated_at` normally **changes** on every write. Using it as a pagination key allows rows to jump past the cursor or reappear a second time. If the goal is processing every record once, use an immutable key or a dedicated change-tracking mechanism.
- If sorting descending on both columns, switch comparisons to `<`, rather than changing `ORDER BY` alone.

## 5. Fixing an upper boundary: high-water mark

Plain keyset will keep seeing newly inserted rows with keys larger than the cursor. For a job aiming to "scan data up to when the job started" without holding a long transaction, you can record an **upper key bound** (*high-water mark*).

Example with a positive primary key `id` that increases on creation:

```sql
SELECT COALESCE(MAX(id), 0)
FROM work_orders
WHERE tenant_id = ?;
```

Suppose the initial bound is `upperId = 5000`. Each page runs:

```sql
SELECT id, status, version
FROM work_orders
WHERE tenant_id = ?
  AND id > ?
  AND id <= ?
ORDER BY id ASC
LIMIT ?;
```

Parameters: `tenantId`, `lastId`, `upperId`, `pageSize`. Newly inserted rows with IDs above `5000` stay outside this scan, giving the job a finite end.

However, **a high-water mark is not a snapshot**:

1. Row `id = 2500` may be deleted before the cursor reaches it, so it will not be seen.
2. Row `id = 3200` still exists, yet its `status` may differ from start time; you observe the **newer version**.
3. If IDs are allocated before the inserting transaction commits, a **late commit** of a row with `id <= upperId` can happen after the cursor has already passed that spot; the scan still misses it.
4. If backfilling with IDs below the watermark or mutating primary keys is permitted, `id <= upperId` does not freeze the dataset either.
5. A row falling outside the filter when the cursor passes, and later updated to match the filter, can be missed even though its `id` never changed.

Thus, a high-water mark works well for **bounding the scope and runtime of a best-effort scan**, or in systems with verified ID allocation/commit rules. Never advertise it as guaranteeing "every row existing at time T" on arbitrary DBs.

## 6. Data model and JDBC example paginating by ID

Suppose the application uses this table:

```sql
CREATE TABLE work_orders (
    id         BIGINT PRIMARY KEY,
    tenant_id  BIGINT NOT NULL,
    status     VARCHAR(24) NOT NULL,
    version    BIGINT NOT NULL DEFAULT 0
);

-- Helpful index if actual queries filter by tenant and sort by ID:
CREATE INDEX idx_work_orders_tenant_id
    ON work_orders (tenant_id, id);
```

`CREATE TABLE` syntax and data-type support vary across RDBMSs. The pagination examples below use `LIMIT ?` as in PostgreSQL/MySQL; on SQL Server, Oracle, or others, replace with the matching row-limiting syntax while keeping the keyset predicate intact.

### 6.1. Repository using DataSource, PreparedStatement, and ResultSet

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class WorkOrderPager {
    private static final String UPPER_SQL = """
            SELECT COALESCE(MAX(id), 0)
            FROM work_orders
            WHERE tenant_id = ?
            """;

    private static final String PAGE_SQL = """
            SELECT id, status, version
            FROM work_orders
            WHERE tenant_id = ?
              AND id > ?
              AND id <= ?
            ORDER BY id ASC
            LIMIT ?
            """;

    public record OrderRow(long id, String status, long version) {}

    public record Page(List<OrderRow> rows, long lastId) {
        public Page {
            rows = List.copyOf(rows);
        }
    }

    private final DataSource dataSource;

    public WorkOrderPager(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    // Standalone: borrows a fresh Connection each call.
    public long currentUpperBound(long tenantId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return upperBound(connection, tenantId);
        }
    }

    // Reuses a Connection when the caller manages a snapshot transaction.
    public long upperBound(Connection connection, long tenantId)
            throws SQLException {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        try (PreparedStatement ps = connection.prepareStatement(UPPER_SQL)) {
            ps.setLong(1, tenantId);
            ps.setQueryTimeout(15);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("MAX(id) returned no result row");
                }
                return rs.getLong(1); // COALESCE returns 0 when empty.
            }
        }
    }

    // Standalone: each page is a query on a fresh Connection.
    public Page nextPage(long tenantId, long lastId,
                         long upperId, int pageSize) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return nextPage(connection, tenantId, lastId, upperId, pageSize);
        }
    }

    // Accepts caller's Connection when sharing a transaction snapshot.
    public Page nextPage(Connection connection, long tenantId, long lastId,
                         long upperId, int pageSize) throws SQLException {
        if (tenantId <= 0 || lastId < 0 || upperId < 0 ||
                lastId > upperId || pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException("Invalid page arguments");
        }

        List<OrderRow> rows = new ArrayList<>(pageSize);
        try (PreparedStatement ps = connection.prepareStatement(PAGE_SQL)) {
            ps.setLong(1, tenantId);
            ps.setLong(2, lastId);
            ps.setLong(3, upperId);
            ps.setInt(4, pageSize);
            ps.setFetchSize(pageSize);   // Driver hint, not mandatory.
            ps.setQueryTimeout(15);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    rows.add(new OrderRow(
                            rs.getLong("id"),
                            rs.getString("status"),
                            rs.getLong("version")
                    ));
                }
            }
        }
        long nextLastId = rows.isEmpty()
                ? lastId
                : rows.get(rows.size() - 1).id();
        return new Page(rows, nextLastId);
    }
}
```

Technical properties of the example:

- `Connection` closes via `try-with-resources` in the standalone methods. In the overloads accepting `Connection`, **the caller owns the connection**; the repository closes only `PreparedStatement` and `ResultSet`.
- Never inline `tenantId`, `lastId`, or `upperId` into SQL strings; `PreparedStatement` binds parameters to prevent SQL injection.
- `setFetchSize(pageSize)` is a **hint** to the driver about rows per fetch trip. It does not replace `LIMIT` and does not guarantee incremental transfer across all drivers.
- `Page` holds at most `pageSize` records in memory. Projecting only `id/status/version` avoids pulling unneeded wide columns.
- The cursor is taken from the **last row actually read**; when a page is empty, `lastId` does not advance. Loops must **break on empty pages** to avoid spinning forever.
- `MAX(id)` can be `0` on an empty table; the example assumes IDs are positive and never reused/mutated.

### 6.2. Iterating through multiple pages sequentially

```java
WorkOrderPager pager = new WorkOrderPager(dataSource);
long tenantId = 7L;
long upperId = pager.currentUpperBound(tenantId);
long lastId = 0L;
long scannedRows = 0L;

while (true) {
    WorkOrderPager.Page page =
            pager.nextPage(tenantId, lastId, upperId, 250);
    if (page.rows().isEmpty()) {
        break;
    }

    for (WorkOrderPager.OrderRow row : page.rows()) {
        // Illustrates iteration only; never log sensitive business data.
        scannedRows++;
    }

    lastId = page.lastId();
}
```

With methods that open their own connections, each page can see a different DB state. Therefore, `scannedRows` reflects **the rows actually observed** during the scan, not necessarily the exact row count at a single point in time. `upperId` keeps IDs above the bound out, without locking the dataset.

Production code should add page-count caps, total runtime budgets, timeouts, tenant authorization, `SQLException` handling, and retry logic. When a consistent point-in-time report is needed, see snapshot transactions in section 8.

## 7. Types of mutations that still skew results even with keyset

Keyset with an immutable `id` eliminates `OFFSET`-shift bugs, yet does not prevent all anomalies:

| Mutation between two pages | `OFFSET` | Keyset by immutable ID | Meaning |
|---|---|---|---|
| Row inserted with ID before current position | May cause next page to repeat rows | Never re-reads past rows, though may miss the new record | Decide whether new rows belong in the current scan |
| Read row deleted | May shift positions and skip another row | Does not shift cursor | Historical record of already-read row is not retroactively removed |
| Unread row deleted | May skip another row | Deleted row is no longer there to read | Initial dataset is no longer complete |
| `status` updated on unread row | May see new value | May also see new value | Result set is not necessarily a snapshot |
| Column used in filter predicate updated | Row may appear or vanish | May appear or vanish, even behind the cursor | Keyset does not shield mutable filter predicates |
| `updated_at` sort column modified | May shift positions | If `updated_at` is the keyset, row may jump past cursor | Use immutable keys or change-tracking mechanisms |
| Row inserted with ID > high-water mark | May appear on later pages | Excluded by `id <= upperId` | Bounds post-watermark rows by key |
| Late commit of row with low ID | May shift pages | May be missed if cursor already passed | `MAX(id)` bound does not guarantee a snapshot |

### Filter mutations are easily missed

Suppose you need to process all orders with `status = 'PENDING'`:

```sql
SELECT id, status
FROM work_orders
WHERE tenant_id = ?
  AND status = 'PENDING'
  AND id > ?
ORDER BY id ASC
LIMIT ?;
```

Page 1 has already passed `id = 100`. Then another transaction updates `id = 80` from `DRAFT` to `PENDING`. This scan **never goes back to ID 80**, missing a row that just became eligible. Conversely, a `PENDING` row not yet reached may transition to `DONE` and vanish from the query.

If the requirement is **processing every transition into PENDING**, switching `OFFSET` to keyset is not enough. You need a **change-event model**, such as:

- An event/outbox table written in the same transaction when status changes.
- CDC from the transaction log with managed offsets/positions.
- A monotonically advancing change-sequence column or table consumed with checkpoints.
- Periodic reconciliation re-scans, tolerating latency with idempotency where requirements allow.

Each option has its own contract for commit order, duplicate events, and recovery; never assume `updated_at` is a complete change log by itself.

## 8. When a consistent snapshot is needed: transaction isolation

A report claiming "the state of all orders at the exact same moment" differs from a continuously updating list. If the DB provides a consistent snapshot across multiple `SELECT` statements in a single transaction, you can run **all pages inside one transaction on the same `Connection`**.

### 8.1. Relevant isolation levels

| JDBC Level | Typical behavior across multiple page reads | Limitations to understand |
|---|---|---|
| `TRANSACTION_READ_COMMITTED` | Many DBs give each statement a fresh committed view; later pages see newer commits | No default fixed snapshot across multiple SELECTs |
| `TRANSACTION_REPEATABLE_READ` | Many DBs provide a stable snapshot across reads within one transaction | MVCC/locking and phantom semantics vary by DB; must verify |
| `TRANSACTION_SERIALIZABLE` | DB enforces serializability-equivalent execution | May block, deadlock, or throw serialization failures; requires full-transaction retry policies |
| `TRANSACTION_NONE` | Transactions unsupported | Cannot satisfy multi-statement snapshot requirements |

Checking support:

```java
DatabaseMetaData metadata = connection.getMetaData();
boolean repeatableReadSupported =
        metadata.supportsTransactionIsolationLevel(
                Connection.TRANSACTION_REPEATABLE_READ);
```

**Never assume every DB at `REPEATABLE_READ` produces the exact same snapshot.** For example, PostgreSQL provides a transaction-wide consistent snapshot at `REPEATABLE READ`; other DBs may use locks or distinct read rules. Test concurrent inserts/deletes/updates against your actual driver.

### 8.2. Example reading pages on the same Connection

The example below uses `WorkOrderPager` from section 6. It does not open a new connection per page, and sets isolation **before** the transaction's `SELECT` statements:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public static long countInOneTransaction(
        DataSource dataSource, long tenantId) throws SQLException {
    WorkOrderPager pager = new WorkOrderPager(dataSource);

    try (Connection connection = dataSource.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                    "Example expects a connection outside another transaction");
        }
        DatabaseMetaData metadata = connection.getMetaData();
        if (!metadata.supportsTransactions() ||
                !metadata.supportsTransactionIsolationLevel(
                        Connection.TRANSACTION_REPEATABLE_READ)) {
            throw new SQLException("Required transaction isolation unavailable");
        }

        int previousIsolation = connection.getTransactionIsolation();
        connection.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ);
        connection.setAutoCommit(false);
        boolean ended = false;

        try {
            long upperId = pager.upperBound(connection, tenantId);
            long lastId = 0L;
            long count = 0L;

            while (true) {
                WorkOrderPager.Page page =
                        pager.nextPage(connection, tenantId, lastId, upperId, 250);
                if (page.rows().isEmpty()) {
                    break;
                }
                count += page.rows().size();
                lastId = page.lastId();
            }

            // End the read-only transaction per DB mechanics.
            connection.commit();
            ended = true;
            return count;
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
                ended = true;
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        } finally {
            // Restore state only after transaction has ended.
            // If rollback failed, do not enable auto-commit
            // because it might trigger an unintended commit.
            if (ended) {
                connection.setAutoCommit(true);
                connection.setTransactionIsolation(previousIsolation);
            }
        }
    }
}
```

Notes:

1. **Sharing the same `Connection`** is mandatory for statements to join the same standard JDBC transaction. Never call `pager.nextPage(tenantId, ...)` which opens a separate connection mid-loop.
2. If the DB genuinely provides a stable snapshot under the chosen isolation, pages read from a consistent view, avoiding skew from concurrent inserts/deletes/edits.
3. `commit()` at the end simply closes the read transaction; it does not imply business data was written.
4. For large queries, prolonged transactions can retain old MVCC snapshots/versions, hold locks, consume resources, and pin a connection long. Do not use this by default for multi-hour scans of millions of records.
5. `supportsTransactionIsolationLevel()` only reports capability; verify actual snapshot semantics. Some DBs only give stable snapshots in specific modes, with special transaction initialization or error-handling rules.
6. `SERIALIZABLE` may require retrying the **entire transaction** after concurrency errors; never retry a single page inside a transaction already aborted by the DB.

For very long report exports, consider creating a **materialized/versioned snapshot table**, DB snapshot/export tools, or an analytical warehouse rather than holding an online transaction open too long.

## 9. Keyset with high-water mark vs. snapshot: choosing by goal

| Goal | Typical suitable approach | Realistic guarantee |
|---|---|---|
| User browsing an active list | Keyset over immutable key, fresh query per page | Avoids OFFSET drift, though data may change between pages |
| Job scanning IDs up to a watermark | Keyset + upperId, checkpoints | Finite scope by ID, **not a full snapshot** |
| Consistent point-in-time data export | Tested snapshot transaction or DB snapshot export tool | Data consistent per isolation/snapshot semantics |
| Processing every state transition | Event log/outbox/CDC with offsets | Tracks change events instead of guessing from current state |
| Huge, long-running report | Materialized snapshot or analytics store, partitioned export | Avoids long read transactions and lowers OLTP DB load |
| Near-real-time consistency acceptable | Keyset + re-scan/reconciliation | Simpler; must tolerate late arrivals and idempotent reprocessing |

The crucial distinction is that **a bounded set of IDs** is not equivalent to **a set of records captured at time T**. Where finance, audits, or regulatory reporting are involved, document the exact point-in-time contract and test against concurrent mutations.

## 10. Checkpoints to resume after failure without broken duplicates

When a job must read millions of records, it often cannot finish inside a single request or transaction. If it fails after page 2,000, restarting from the beginning can be costly and risky if each row triggers a side effect.

A checkpoint typically stores:

- `job_id`: run identifier for reconciliation or worker coordination.
- `tenant_id` and fixed query filters: prevent resuming a job with a different scope.
- `upper_id`: scan ceiling, kept constant across resumes.
- `last_processed_id`: last ID **successfully processed per contract**, not merely the last fetched ID.
- `status`, `updated_at`, attempt counters, and normalized error info.

Example schema:

```sql
CREATE TABLE scan_checkpoints (
    job_id             VARCHAR(80) PRIMARY KEY,
    tenant_id          BIGINT NOT NULL,
    upper_id           BIGINT NOT NULL,
    last_processed_id  BIGINT NOT NULL DEFAULT 0,
    job_status         VARCHAR(20) NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);
```

**Progress rule:** advance `last_processed_id` only after effects of prior rows are confirmed. Saving the cursor right after `SELECT` before finishing page processing risks permanently skipping unprocessed rows if a crash happens.

### 10.1. Scenarios prone to lost or duplicate work

```text
Checkpoint before run: last_processed_id = 100
Next page:             [120, 130, 150]

Wrong approach:
  1. Save checkpoint = 150.
  2. Emit event for 120 successfully.
  3. Crash before emitting 130 and 150.
  4. Restart from id > 150.
=> 130 and 150 are lost.

Safer approach:
  1. Process and confirm each row or full page.
  2. Save checkpoint after confirmed work.
  3. If crash happens between processing and saving checkpoint,
     some rows may be re-executed.
=> Requires idempotency/deduplication for side effects.
```

If both side effects and checkpoints are mutations **in the same database**, a single JDBC transaction can persist them atomically. If side effects involve HTTP, email, or external systems, DB `commit()` does not cover those systems; consider outbox, idempotency keys, and reconciliation.

### 10.2. Checkpoints with competing workers

When multiple workers might update the same checkpoint, never unconditionally overwrite `last_processed_id`. Use a compare-and-set style update:

```sql
UPDATE scan_checkpoints
SET last_processed_id = ?,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = ?
  AND last_processed_id = ?
  AND job_status = 'RUNNING';
```

Parameters are `newLastProcessedId`, `jobId`, and `expectedOldId`. `executeUpdate() == 1` confirms the checkpoint matched at write time; `0` indicates another worker updated it or the job stopped. Still, this alone **is not enough** to ensure only one worker produces external side effects; add leases/fencing or business locks when exclusive execution is required.

When checkpointing a composite cursor `(created_at, id)`, store **both values** along with sort order and full timestamp precision; storing only `id` cannot restore the exact position.

## 11. Exactly-once or at-least-once processing?

Suppose a worker reads orders and calls an external invoicing service. It sends a request successfully, then crashes **before** updating the checkpoint. On restart, the same order is sent again.

To handle this safely:

1. Derive a business **idempotency key**, such as `invoice:create:order-101:v2`, rather than using page numbers.
2. The receiver or invoicing service must reject or return the cached result for duplicate keys per contract.
3. When both updating the DB and emitting events, write an outbox record in the same transaction; a separate worker relays events and handles retries.
4. Persist checkpoints **after** work is confirmed, embracing safe retries with duplicate protection.
5. Track failed rows separately; never advance the cursor past a row needing retry unless an approved dead-letter/reconciliation path handles it.

Never call keyset pagination or `OFFSET` an **exactly-once** mechanism. They only govern **reading order and windowing**. Exactly-once processing also depends on transactions, checkpoint state, task identity, retry behavior, and destination idempotency.

### Mutating data on resume

If a job using `upperId` and `lastProcessedId` pauses for hours, resuming scans the remaining rows **at the new point in time**. Older rows may have been deleted, had `status` changed, or fallen out of filters. Thus, checkpoint + high-water mark cannot reconstruct the original run's snapshot.

To reproduce a point-in-time report faithfully, use immutable data, saved snapshots/exports, or DB history/versioning features. If the goal is merely processing records still eligible at execution time, document that contract explicitly.

## 12. Performance: indexes, page size, and operational limits

Keyset pagination performs best when the DB has an index matching **filters and ordering**:

```sql
-- Query WHERE tenant_id = ? AND id > ?
-- ORDER BY id, LIMIT ...
CREATE INDEX idx_work_orders_tenant_id
    ON work_orders (tenant_id, id);

-- If traversing by immutable timestamp and ID:
CREATE INDEX idx_audit_events_tenant_created_id
    ON audit_events (tenant_id, created_at, id);
```

These are **illustrative per-table indexes**. Never create duplicate indexes if the schema already has a suitable structure. Depending on the DB, primary keys and table clustering may already cover part or all of the query. Verify with `EXPLAIN` or your DB's plan analyzer.

### Never pick pageSize by gut feeling

| Metric | What it evaluates |
|---|---|
| `pageSize` | Maximum rows per read; drives SQL round trips and RAM |
| P95/P99 page read latency | Oversized pages can exceed timeouts or delay other requests |
| Total scan duration | Includes business processing, checkpoints, and retries |
| Bytes per row | Wide CLOB/BLOB rows can make even small pages memory-heavy |
| Connection/transaction hold time | Affects pool, locks, MVCC retention, and concurrent requests |
| Deep-page read latency | High `OFFSET` may waste work skipping rows; keyset can index-seek |
| Duplicate/missed rows detected | Useful when testing retries, state mutations, and reconciliation |
| Error/serialization/deadlock rate | Critical when holding snapshot transactions alongside concurrent writers |

**Reading more rows per trip is not always optimal.** Test values like 100, 250, 500, or 1,000 rows/page according to record width and DB capacity. Avoid `SELECT *` when only `id` and a few fields are needed; apply query timeouts, memory guards, and consumer backpressure.

`PreparedStatement.setFetchSize(n)` only hints how many rows the driver pulls per trip. It is **not `LIMIT n`** (max rows in a page) and not `OFFSET` (skipped rows). A driver may buffer an entire `ResultSet` despite fetch size; verify with the real driver.

### One streaming ResultSet cursor vs. multi-query pagination

Keeping one `ResultSet` open to stream row by row avoids re-executing multiple `SELECT`s, yet holds a `Connection` and sometimes transactions/locks for the full scan. Multi-query pagination lets you close connections between pages and simplifies checkpointing, at the trade-off of snapshot issues noted above. Choose based on processing duration, driver streaming support, and consistency requirements.

## 13. Designing cursors for multi-page APIs

For an HTTP API returning `nextCursor`, minimal state might look like:

```text
lastId = 250
upperId = 5000
sort = "id_asc"
filterVersion = "tenant-7/work-orders-v1"
```

This illustrates internal structure only, **not a token ready for the public Internet**. Whenever clients send cursors back to the server:

- Authenticate and **bind tenant/permissions** from a trusted context; never trust client-edited `tenantId` values to bypass authorization.
- Verify the cursor matches the query's filters, sort direction, and API version.
- Cap `pageSize`, cursor length, and token lifetime; avoid exposing internal IDs or sensitive metadata unnecessarily.
- Sign (HMAC) or encrypt tokens if architecture requires tamper resistance/confidentiality, remembering signing never replaces authorization checks.
- Never rely on a prior call's `totalCount` to assume current results stay unchanged; totals shift concurrently.
- If a cursor expires or the dataset changes when the API promises a snapshot, return an appropriate error or ask the client to restart; never silently reinterpret old cursors under new rules.

For users clicking "Next page," keyset is intuitive. When users must jump randomly to page 320, use a different design such as offset over a fixed snapshot, precomputed index markers, or search filters instead of page-number jumping.

## 14. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Paginating without `ORDER BY` | DB provides no order guarantee | Use explicit ordering with a unique tie-breaker |
| Using `OFFSET` for scanning continuously mutating data | Can read duplicates or skip rows | Use keyset and clarify snapshot requirements |
| Using `ORDER BY created_at` when timestamps collide | Cursor can skip tied timestamps | Add `id` and compare composite cursors |
| Using mutable `updated_at` as cursor | Rows can jump past cursor or be re-read | Pick immutable keys or change logs |
| Calling `MAX(id)` once and claiming a snapshot | Late commits, deletes, and updates still skew results | Note high-water only bounds range; use snapshot transactions when needed |
| Changing `tenant_id` or filters across pages | Cursor no longer matches the same dataset | Bind cursor to scope and verify authorization every call |
| Saving last ID right after `SELECT` before processing | Crash can skip unprocessed rows | Checkpoint only after confirmed completion |
| Performing external side effects without idempotency | Retries can cause duplicate side effects | Use business keys, outbox, or deduplication |
| Opening new connections while expecting the same snapshot | Pages leave the shared transaction | Share connection with appropriate isolation or use materialized snapshots |
| Holding snapshot transactions too long unmonitored | Pool exhaustion, MVCC/lock overhead | Bound duration; consider snapshot exports |
| Treating `setFetchSize()` as `LIMIT` | May receive huge row counts or buffer heavily | Cap in SQL and verify driver |
| Using `SELECT *` on tables with large payloads | Inflates I/O, RAM, latency | Project only needed columns |
| Swallowing `SQLException` and continuing cursor | Transaction/page may be invalid | Rollback as needed, classify retries by SQLState and business rules |
| Treating all read rows as from a single instant | Reports may mix versions | Use a snapshot contract or versioned history |

## 15. Self-verification exercises

### Exercise A — Inserts/deletes between pages

1. Populate rows with IDs `10, 20, 30, 40, 50`, page size `2`.
2. Read page 1 with `ORDER BY id LIMIT 2 OFFSET 0`.
3. Delete row `10`, read page 2 with `OFFSET 2`; confirm `30` can be skipped.
4. Restore data, read page 1, then insert `15`; page 2 can repeat `20`.
5. Repeat with keyset `WHERE id > lastId` and compare.

### Exercise B — Keyset with high-water mark

1. Create `work_orders` and rows for tenant 7 with increasing positive IDs.
2. Call `currentUpperBound(7)`, then iterate `nextPage(...)` by `lastId`.
3. Mid-scan, insert a row with ID **greater than `upperId`**; verify it stays outside the scan.
4. Change `status` of an unread row and verify the next page can observe the new value.
5. Simulate a late-committed low-ID row or deleted row; discuss why the upper bound does not create a snapshot.

### Exercise C — Snapshot transaction

1. Check `supportsTransactions()` and `supportsTransactionIsolationLevel(...)`.
2. Run `countInOneTransaction(...)` while another transaction inserts/deletes mid-scan.
3. Record behavior under `READ_COMMITTED` vs. `REPEATABLE_READ`; observe whether the DB uses snapshots, locks, or conflict errors.
4. Measure connection hold duration and transaction cost across many pages.
5. Re-test after switching drivers/DBs: never assume identical isolation semantics.

### Exercise D — Checkpoints and mid-page failures

1. Create checkpoint `last_processed_id = 100`, `upper_id = 1000`.
2. Process rows `120, 130, 150` and simulate failure after `120`.
3. Compare saving the checkpoint before processing (missed rows) vs. after processing (possible duplicates).
4. Add idempotency keys or a processed-tracking table; rerun and verify no duplicate side effects occur.
5. Test concurrent checkpoint updates via `WHERE last_processed_id = ?` across two competing workers.

### Self-assessment questions

- Why can deleting a row before an `OFFSET` position cause the next page to skip data?
- Which problems does keyset with `WHERE id > lastId` solve, and which does it **not** solve?
- Why is `ORDER BY created_at` insufficient when multiple rows share creation timestamps?
- Does `upperId = MAX(id)` prove every row `id <= upperId` committed before the scan started?
- Why can a row in an already-scanned key range that transitions from `DRAFT` to `PENDING` be missed?
- When should multiple pages be read on the same `Connection` and transaction?
- Why must checkpoints save the **last successfully processed row**, not just the last fetched row?
- Can you promise "exactly once" solely with `PreparedStatement` and keyset pagination?

### Takeaways

**Reading multiple pages over mutating data** requires both a positioning strategy and a consistency contract. `LIMIT/OFFSET` suffers positional drift under inserts/deletes; keyset relies on stable sort keys plus a unique tie-breaker to avoid positional duplicates and skips. High-water marks bound key ranges yet **do not create snapshots**; when point-in-time data is required, use tested DB transaction isolation/snapshots or snapshot storage. For long jobs, advance checkpoints only after confirmed processing alongside idempotency, reconciliation, and error handling. With JDBC, combine `DataSource`, `PreparedStatement`, `ResultSet`, transactions, and proper indexes to execute each page efficiently, while always distinguishing **row read**, **row processed**, and **business result committed**.
