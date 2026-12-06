# Offset and Keyset Pagination in JDBC

## 1. Why paginate large-scale queries?

In a **JDBC** application, a `SELECT` statement can return millions of records. If everything is read into a `List`, Java heap usage grows with data volume, response times stretch out, and users usually view only a small fraction. **Pagination** limits the number of rows requested per turn, allowing the UI or API to process data in portions. Two common approaches exist:

- **Offset pagination:** asks to "skip the first N rows and take the next K rows," typically using `LIMIT ... OFFSET ...`.
- **Keyset/seek pagination:** asks to "take K rows after the record with sort key X," typically using column comparison predicates in `WHERE`.

Both use `Connection`, `PreparedStatement`, and `ResultSet` like a normal JDBC query. The difference lies in the **ordering contract, page-positioning method, and SQL cost** — not in the Java API used to read rows.

| Criterion | Offset | Keyset (key-based) |
| --- | --- | --- |
| Page position | Page index or number of rows skipped. | Sort key values of the last row on the previous page. |
| Illustrative SQL | `ORDER BY ... LIMIT ? OFFSET ?`. | `WHERE sort_key < ? ORDER BY ... LIMIT ?`. |
| Jumping directly to page 100 | Convenient when page size is known. | Unnatural; usually requires stepping through successive cursors. |
| Reading very deep pages | The DBMS may have to scan/skip very many rows. | Can seek from the key position using an appropriate index. |
| When rows are inserted/deleted | Prone to duplicates or skips between two requests. | Usually more stable with immutable sort keys, though **not an absolute snapshot**. |
| Suitable UI | Admin tables with page numbers, jumping to a specific page. | News feeds, transaction histories, sync APIs, infinite scroll. |

**Large data does not automatically mean abandoning offset.** If results are small, users need to jump to arbitrary pages, or the dataset is nearly immutable, offset remains simple and effective. Keyset excels when sequentially reading **consecutive pages** over a large dataset with an index and deterministic ordering.

## 2. Example setup: time-ordered list of orders

Suppose an application has a PostgreSQL table for multiple enterprise customers (`tenant`). The order list is filtered by `tenant_id` and `order_status`, then sorted by most recent creation time:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(12, 2) NOT NULL
);

CREATE INDEX idx_orders_tenant_status_created_id
    ON sales_orders (
        tenant_id, order_status, created_at DESC, order_id DESC
    );
```

This is an **illustrative schema**; sensitive data and tenant authorization must still be enforced at the application layer. `created_at` should be treated as **immutable** after creation. `order_id` is a table-wide unique primary key acting as a *tie-breaker* when multiple orders share the same `created_at`.

Every page in this lesson uses a deterministic order:

```sql
ORDER BY created_at DESC, order_id DESC
```

With only `ORDER BY created_at DESC`, two orders with the same creation timestamp can appear in different orders across executions. That causes missing or duplicate rows even without new writes. **Appending a unique key to the end of the sort criteria** is essential for both offset and keyset pagination.

The index `(tenant_id, order_status, created_at DESC, order_id DESC)` matches the equality filters and this ordering, giving the DBMS an opportunity to read rows in index order without sorting the entire set. However, the actual decision belongs to the query planner; verify with an execution plan once data volume is large enough.

### Example result ordering

| Display position | `created_at` (UTC) | `order_id` |
| --- | --- | --- |
| 1 | `2026-10-01T10:00:00Z` | `108` |
| 2 | `2026-10-01T10:00:00Z` | `107` |
| 3 | `2026-10-01T09:00:00Z` | `106` |
| 4 | `2026-10-01T08:00:00Z` | `105` |
| 5 | `2026-10-01T08:00:00Z` | `104` |
| 6 | `2026-10-01T07:00:00Z` | `103` |

Suppose the page size is 3. The first page contains `108, 107, 106`; the next page contains `105, 104, 103`. `order_id` values are not necessarily contiguous in real data: what determines position is the **pair** `(created_at, order_id)`, not just the ID.

## 3. Offset pagination: `LIMIT` and `OFFSET`

In PostgreSQL, a SQL query with JDBC parameters can be written as:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = ? AND order_status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ? OFFSET ?;
```

The last two parameters:

- `LIMIT`: maximum number of rows to fetch.
- `OFFSET`: number of leading rows before the starting position that the DBMS must skip.

With **0-based** `pageIndex` and `pageSize > 0`:

```text
offset = pageIndex × pageSize
pageIndex = 0, pageSize = 3 -> OFFSET 0
pageIndex = 1, pageSize = 3 -> OFFSET 3
pageIndex = 2, pageSize = 3 -> OFFSET 6
```

If the UI uses **1-based** page numbers, convert `pageIndex = displayedPage - 1` when building the query. Do not mix the two conventions: off-by-one bugs commonly drop the first page or skip rows.

**Advantages:** easy-to-understand code, convenient in admin tables, and allows jumping directly to a page number. If you need to display "Page 2/120," you can combine it with a count query:

```sql
SELECT COUNT(*)
FROM sales_orders
WHERE tenant_id = ? AND order_status = ?;
```

However, `COUNT(*)` is a **separate query** with its own cost; do not blindly count the entire dataset on every request when row counts are large. The `COUNT(*)` result and the data page read at two different moments can also disagree slightly under concurrent writes.

### Why can large offsets be slow?

With `LIMIT 20 OFFSET 100000`, the DBMS typically still has to scan or locate **very many preceding results** to know how many rows to skip. Even when using an index, the engine may have to scan more than 100,000 index entries before returning 20 rows. Cost depends on the optimizer, filters, data, indexes, and cache; no fixed time formula can be promised, but in principle the amount of rows to skip grows with the offset.

```text
Index on (created_at DESC, order_id DESC):
  [row 1] [row 2] ... [row 100000] [row 100001] ... [row 100020]
  <-------- portion to skip --------> <---- portion to return ---->
```

Do not solve this problem by raising `pageSize` without bound: that increases memory usage, rows sent over the network, and JDBC resource hold time.

## 4. Offset when data changes: duplicate and skipped rows

Suppose the first page returns `108, 107, 106`. Before the user requests the second page, the system inserts a new order whose sort key precedes `108`. The order may now become:

```text
Turn 1: 108, 107, 106 | 105, 104, 103
Insert: 109, 108, 107, 106 | 105, 104, 103
Turn 2 with OFFSET 3: 106, 105, 104
```

**Order `106` is duplicated** because offset only counts current positions and does not know which rows the user has already seen. If a row at the top of the list is deleted before turn 2, a row that should have appeared on the next page may be **skipped**.

This is not a JDBC bug, but a consequence of **positional pagination over a mutating dataset**. `ORDER BY` clearly defines the order at each read, yet does not turn separate requests into a shared snapshot.

If the system requires an export with **no duplicates or omissions** across multiple pages, design for it explicitly: an appropriate snapshot/transaction, versioning, or a stateful export job. Simply switching offset to keyset resolves certain positional shifts, **not every kind of concurrent update**.

## 5. Keyset pagination: using the last row's keys as a cursor

Instead of asking to "skip three rows," keyset asks to "fetch three rows **smaller than the key pair** of the last row seen in descending order." With the example data, the cursor after the first page is:

```text
created_at = 2026-10-01T09:00:00Z
order_id   = 106
```

The SQL for the **first** page does not need a cursor yet:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = ? AND order_status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

From the **next** page onward, PostgreSQL supports comparing a multi-value row:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = ? AND order_status = ?
  AND (created_at, order_id) < (?, ?)
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

The condition `(created_at, order_id) < (cursorCreatedAt, cursorId)` is a **lexicographic** comparison:

1. Rows whose `created_at` is **less than** the cursor's timestamp.
2. Or rows with the same `created_at` whose `order_id` is **less than** the cursor's ID.

Because both columns are sorted **DESC**, rows with smaller key pairs lie **after** the cursor. An equivalent condition can be written that is easy to adapt when a DBMS does not support row-value comparison:

```sql
AND (
    created_at < ?
    OR (created_at = ? AND order_id < ?)
)
```

With this expanded expression, JDBC must bind the cursor timestamp at **two** different parameter positions. You cannot bind one parameter and expect it to be automatically reused for the second `?`.

**Conditions for this example to be correct:** both sort-key columns are `NOT NULL`, the final tuple is unique thanks to `order_id`, and both criteria are DESC. With mixed ASC/DESC sorting or `NULLS FIRST/LAST`, do not mechanically apply tuple `<` comparison; derive the predicate explicitly for each direction and `NULL` rule.

### Avoiding the "lookahead row cursor" bug

To determine whether a next page exists, applications often query **`pageSize + 1` rows**, while returning only `pageSize` rows to the caller. The cursor must be taken from the **last row actually returned to the caller**, not the `(pageSize + 1)`th lookahead row. If the lookahead row is used as the cursor, that row will be permanently skipped on the next turn.

Example: the query fetches `108, 107, 106, 105` with `pageSize=3`. Return `108, 107, 106` and set the cursor at `106`; row `105` only proves `hasNext=true`.

## 6. Both offset and keyset require safe filtering, sorting, and limits

| Requirement | Implementation |
| --- | --- |
| No cross-tenant data leaks | Always include `WHERE tenant_id = ?` taken from an authenticated authorization context; never trust an arbitrary tenant ID from the client. |
| Keep filters consistent across pages | The cursor must be bound to `order_status` and every other filter; changing filters resets to the first page. |
| No tie-breaking ambiguity | `ORDER BY created_at DESC, order_id DESC`, with the same key pair in the keyset `WHERE` clause. |
| No unbounded page size | Cap `pageSize` at the API boundary, e.g., 1–100 based on operational goals. |
| No SQL string concatenation from input | Use `PreparedStatement` to bind values; column names/sort directions must come from an allowlist. |
| No integer overflow when computing offset | Use `long` and `Math.multiplyExact()`, not unchecked `int` arithmetic. |
| No schema-mismatched cursor injected into query | Validate cursor version, data types, filters, sort direction, and expiration. |
| No holding a connection across requests | Each request borrows/closes a `Connection` within proper scope from `DataSource`; do not rely on a `ResultSet` locator from a prior request. |

An important distinction: **keyset cannot work well without a matching index** and trustworthy cursor values. Conversely, offset also needs deterministic `ORDER BY`, indexed filters, and a page-size cap to avoid heavy queries.

## 7. Complete Java example: repository supporting both pagination modes

The following example uses **Java 17+**, `DataSource`, and PostgreSQL. It assumes the schema in section 2 exists and the driver supports JDBC 4.2 mapping between `TIMESTAMPTZ` and `OffsetDateTime`. Each method borrows its own connection, binds parameters with `PreparedStatement`, reads the `ResultSet`, and closes resources via `try-with-resources`.

The API returns at most `pageSize` records; it fetches **one extra** row to determine `hasNext` without needing `COUNT(*)`.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OrderPager {
    private static final int MAX_PAGE_SIZE = 100;
    private final DataSource source;

    public OrderPager(DataSource source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    public record OrderRow(
        long orderId, OffsetDateTime createdAt, BigDecimal totalAmount
    ) {}

    public record SeekCursor(OffsetDateTime createdAt, long orderId) {
        public SeekCursor {
            Objects.requireNonNull(createdAt, "createdAt");
            if (orderId <= 0) {
                throw new IllegalArgumentException("orderId must be > 0");
            }
        }
    }

    // nextPageIndex is only populated when hasNext=true.
    public record OffsetPage(
        List<OrderRow> rows, boolean hasNext, Long nextPageIndex
    ) {}

    // nextCursor is only populated when hasNext=true.
    public record SeekPage(
        List<OrderRow> rows, boolean hasNext, SeekCursor nextCursor
    ) {}

    public OffsetPage byOffset(
            long tenantId, String status, long pageIndex, int pageSize)
            throws SQLException {
        validateInput(tenantId, status, pageSize);
        if (pageIndex < 0) {
            throw new IllegalArgumentException("pageIndex must be >= 0");
        }

        // Throws ArithmeticException if multiplication overflows long.
        long offset = Math.multiplyExact(pageIndex, (long) pageSize);

        String sql = """
            SELECT order_id, created_at, total_amount
            FROM sales_orders
            WHERE tenant_id = ? AND order_status = ?
            ORDER BY created_at DESC, order_id DESC
            LIMIT ? OFFSET ?
            """;

        try (Connection connection = source.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setString(2, status);
            statement.setInt(3, pageSize + 1);
            statement.setLong(4, offset);

            try (ResultSet rows = statement.executeQuery()) {
                List<OrderRow> fetched = readRows(rows);
                boolean hasNext = fetched.size() > pageSize;
                List<OrderRow> visible = firstPageSize(fetched, pageSize);
                Long next = hasNext ? Math.addExact(pageIndex, 1L) : null;
                return new OffsetPage(visible, hasNext, next);
            }
        }
    }

    public SeekPage byKeyset(
            long tenantId, String status, SeekCursor cursor, int pageSize)
            throws SQLException {
        validateInput(tenantId, status, pageSize);

        String sql = cursor == null
            ? """
              SELECT order_id, created_at, total_amount
              FROM sales_orders
              WHERE tenant_id = ? AND order_status = ?
              ORDER BY created_at DESC, order_id DESC
              LIMIT ?
              """
            : """
              SELECT order_id, created_at, total_amount
              FROM sales_orders
              WHERE tenant_id = ? AND order_status = ?
                AND (created_at, order_id) < (?, ?)
              ORDER BY created_at DESC, order_id DESC
              LIMIT ?
              """;

        try (Connection connection = source.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setString(2, status);

            if (cursor == null) {
                statement.setInt(3, pageSize + 1);
            } else {
                statement.setObject(3, cursor.createdAt());
                statement.setLong(4, cursor.orderId());
                statement.setInt(5, pageSize + 1);
            }

            try (ResultSet rows = statement.executeQuery()) {
                List<OrderRow> fetched = readRows(rows);
                boolean hasNext = fetched.size() > pageSize;
                List<OrderRow> visible = firstPageSize(fetched, pageSize);

                SeekCursor nextCursor = null;
                if (hasNext) {
                    // Cursor of the last RETURNED row, not the lookahead row.
                    OrderRow last = visible.get(visible.size() - 1);
                    nextCursor = new SeekCursor(
                        last.createdAt(), last.orderId());
                }
                return new SeekPage(visible, hasNext, nextCursor);
            }
        }
    }

    private static void validateInput(
            long tenantId, String status, int pageSize) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId must be > 0");
        }
        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException("Invalid status");
        }
        if (pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                "pageSize must be in range 1..100");
        }
    }

    private static List<OrderRow> readRows(ResultSet rows)
            throws SQLException {
        List<OrderRow> result = new ArrayList<>();
        while (rows.next()) {
            result.add(new OrderRow(
                rows.getLong("order_id"),
                rows.getObject("created_at", OffsetDateTime.class),
                rows.getBigDecimal("total_amount")
            ));
        }
        return result;
    }

    private static List<OrderRow> firstPageSize(
            List<OrderRow> fetched, int pageSize) {
        int end = Math.min(pageSize, fetched.size());
        return List.copyOf(fetched.subList(0, end));
    }
}
```

### How to call it

```java
OrderPager pager = new OrderPager(dataSource);

// First offset page (pageIndex is 0-based):
OrderPager.OffsetPage byNumber =
    pager.byOffset(42L, "PAID", 0L, 20);
System.out.println(byNumber.rows());
System.out.println("Next page: " + byNumber.nextPageIndex());

// First keyset page (cursor = null):
OrderPager.SeekPage first = pager.byKeyset(42L, "PAID", null, 20);
System.out.println(first.rows());

if (first.hasNext()) {
    OrderPager.SeekPage second =
        pager.byKeyset(42L, "PAID", first.nextCursor(), 20);
    System.out.println(second.rows());
}
```

In this example, `tenantId=42` is illustrative only; a multi-tenant application must obtain it from the **authenticated context** rather than trusting an arbitrary parameter from the client. `status` must also be validated against an enum or allowed business values. The SQL still uses placeholders, so the contents of `status` are never concatenated into the statement.

### Rationale behind the implementation choices

- `Math.multiplyExact()` prevents **silent overflow** when computing large offsets. The API layer should translate `ArithmeticException` into an appropriate input error.
- `pageSize` is capped at 100 to bound memory and read cost per call; this is an illustrative value, not a universal optimum.
- `LIMIT pageSize + 1` determines whether more data remains without running `COUNT(*)`. The lookahead element is never returned and never used as the cursor.
- `SeekCursor` holds **both** sort-key components. Using only `order_id` as the cursor is incorrect when `ORDER BY` prioritizes `created_at`.
- Result records hold immutable lists created via `List.copyOf()`; neither `ResultSet` nor `Connection` is kept alive after the method returns.
- `OffsetDateTime` relies on JDBC 4.2 mapping for `TIMESTAMPTZ`. On other drivers, verify `getObject(..., OffsetDateTime.class)` and `setObject(...)`; time handling must not lose the precision required by the cursor.
- Both queries use the **same filters and ORDER BY**. When changing status or sort order, start a new keyset sequence.

### Limitations of the example

`SeekCursor` here is an **internal Java value**, not a safe cursor token to send directly to clients. For a public API, design encoding, signing, and cursor validation as discussed in section 9. The example also assumes `created_at` and `order_id` are **never updated** after creation, the columns are `NOT NULL`, and each request uses its own connection. It does not promise that requests at different times see the same data snapshot.

## 8. API design: total page count or `nextCursor`?

With offset, request/response can look like:

```json
{
  "request": {"page": 1, "size": 20, "status": "PAID"},
  "response": {
    "items": ["... at most 20 records ..."],
    "hasNext": true,
    "nextPage": 2
  }
}
```

This is a **structural illustration**, not real data. The API example uses **1-based** page numbers, so the controller layer must convert to `pageIndex=page-1` before calling `OrderPager.byOffset()`.

With keyset, a public API should provide a cursor tied to the previous turn's result:

```json
{
  "request": {"size": 20, "status": "PAID", "cursor": null},
  "response": {
    "items": ["... at most 20 records ..."],
    "hasNext": true,
    "nextCursor": "<opaque-token>"
  }
}
```

A cursor is not a page number, and you cannot by default construct a cursor for page 500 without knowing the starting keys of that page. For infinitely scrolling screens, this is usually a good fit; for admin tables that need to jump to arbitrary pages, offset may be more intuitive.

**Total page count** typically requires `COUNT(*)` or a separately maintained counter. With keyset, most APIs only need `hasNext` and `nextCursor`; total page count is not a natural concept. If the product requires displaying a total count, you must accept the counting cost, update lag, or separately documented consistency rules.

## 9. Public cursors: more than Base64 of keys

Internally, a cursor can be a `(createdAt, orderId)` record. But once sent over HTTP, a client may tamper with it, replay it, or mix a cursor from another filter. A token can carry:

| Field | Purpose |
| --- | --- |
| `version` | Identifies cursor format for controlled upgrades. |
| `createdAt` and `orderId` | Position of the last returned row per `ORDER BY`. |
| `sort`/`direction` | Ensures cursor comparison matches the active ordering. |
| `status` and normalized filters | Prevents using a cursor from one result set on another. |
| `tenant` or data-scope identifier | Binds the cursor to an authorized scope, **without replacing authorization checks**. |
| `issuedAt`/`expiresAt` | Bounds cursor lifetime when policy requires it. |

Do not simply call `Base64.getUrlEncoder()` on JSON and treat that as security: Base64 is a **representation encoding**, not tamper protection. If you need assurance that a cursor has not been altered, sign it with **HMAC** using a server-held secret key, or use an equivalent authenticated token. Upon receipt, verify the signature, version, expiration, data types, sort direction, and filters **before binding into `PreparedStatement`**.

For sensitive data, **signing a token does not hide its contents**: encryption may be needed, or sensitive fields should be omitted from the cursor. Always bound token length, handle malformed parsing cleanly, and return clear input errors instead of leaking stack traces. **Never let a cursor decide which tenant is accessed**: the tenant must continue to come from the authenticated identity and be cross-checked against the token.

Timestamp-based cursors must be serialized with sufficient precision. For instance, if the DB stores microseconds but the API rounds `created_at` to seconds, multiple rows may fall on a different timestamp boundary than the SQL predicate. Use ISO-8601 format with full fractional seconds or a normalized time encoding, and test round-trips on the **actual driver**. `orderId` must also preserve the full `BIGINT` range — avoid 64-bit integer rounding when clients use JavaScript Number.

## 10. Concurrent data changes: what does keyset solve?

Keyset avoids the **offset-shift effect** when new rows are inserted **before the cursor**. For example, after page 1 ends at `106`, if order `109` is inserted at the top of the list, the SQL query with `(created_at, order_id) < (createdAt106, 106)` still fetches orders **following 106**, without repeating `106`.

However, several situations still change the results:

- **Deleting an unseen row:** a deleted row will not appear on later pages. Keyset does not preserve a snapshot of vanished rows.
- **Changing `order_status`:** an order transitioning from `PENDING` to `PAID` may enter the filtered set between two reads; an order transitioning the other way may disappear.
- **Changing `created_at`:** if the sort column is modified, a row can cross the cursor boundary, causing duplicates or omissions. Prefer **immutable** sort keys when designing feeds.
- **Backfilling rows with older timestamps:** if backfilled rows have `created_at` earlier than the current cursor, new rows can appear on subsequent pages. Keyset does not freeze the result set by default.
- **Multiple concurrent updates:** if the product needs an exact point-in-time export, **independent requests under READ COMMITTED do not form a shared snapshot**.

### Bounding the scope with an upper-bound marker

A common technique for feeds is adding a **high-water mark** (e.g., the keys of the top row at the start) and applying the constraint:

```sql
WHERE tenant_id = ? AND order_status = ?
  AND (created_at, order_id) <= (?, ?)   -- upper bound
  AND (created_at, order_id) <  (?, ?)   -- current cursor position
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

The upper bound filters out new orders with sort keys **higher** than the fixed watermark. However, it does **not** prevent new rows with lower keys or changes to `status`, deletions, or edits. Therefore, a high-water mark is only a **boundary on the traversal range**, not a full transactional snapshot.

When you truly need the same snapshot across multiple pages, consider a transaction with an appropriate isolation level (such as the DBMS's snapshot/`REPEATABLE READ` mechanism) or a stateful background export/materialized result. **Keeping a transaction open across multiple HTTP requests** carries risks of holding resources, hindering MVCC cleanup of old row versions, and causing timeouts. Consider background export workflows or database-level key capture instead of holding connections open by default.

## 11. Indexes and performance measurement

In the example schema, both query styles use equality filters:

```sql
WHERE tenant_id = ? AND order_status = ?
```

and ordering:

```sql
ORDER BY created_at DESC, order_id DESC
```

Thus, a B-tree index starting with `(tenant_id, order_status)` followed by `(created_at DESC, order_id DESC)` can serve **filtering + ordering + seeking**. With keyset, if the DBMS uses a suitable index, it can start near the cursor position instead of skipping tens of thousands of preceding results.

For PostgreSQL, you can inspect the plan on test data:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = 42 AND order_status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

Compare with keyset by substituting concrete cursor values:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = 42 AND order_status = 'PAID'
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-10-01 09:00:00+00', 106)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

**These are only SQL statements for measuring on test data, not a benchmark with guaranteed outcomes.** `EXPLAIN ANALYZE` executes the `SELECT` to measure timing; use an appropriate environment, permissions, and workload. Observe aspects such as Index Scan/Bitmap Scan/Seq Scan, Sort, actual rows read, buffer hits/reads, and execution time. Never conclude keyset is faster merely because the SQL looks shorter; if filters lack indexes or selectivity is poor, the DBMS may still scan a lot of data.

Useful measurements:

| Measurement | What to compare |
| --- | --- |
| Latency of page 1, page 100, page 10,000 | Does increasing offset degrade time? Does keyset stay steadier with an index? |
| `rows examined` and `BUFFERS` | How much data must the DBMS read/skip before returning a page? |
| DB-side CPU, memory, I/O | Which query stresses resources under concurrent requests? |
| End-to-end HTTP-to-JDBC latency | Includes connection checkout wait, query, `ResultSet` mapping, and serialization. |
| Rate of empty pages / inaccurate `hasNext` under mutations | UX behavior under real concurrency conditions. |

### `setFetchSize()` does not replace SQL pagination

`Statement.setFetchSize(int)` is a **hint to the driver** on how many rows to fetch per trip when processing a `ResultSet`, not an equivalent to `LIMIT`. A `SELECT` without `LIMIT` can still return millions of rows, even if the driver transfers them in chunks. For an API to return a bounded page, **limit rows in SQL**.

With PostgreSQL, server-side cursor/streaming via fetch size may require specific `autoCommit` and `ResultSet` type settings; that is a **streaming** problem, distinct from an API fetching one page and closing the connection. Do not conflate fetch size, page size, batch size, and pool size into a single parameter.

## 12. Correctness testing and edge cases

| Scenario | What to verify |
| --- | --- |
| Fewer rows than `pageSize` | Returns all rows, `hasNext=false`, no next cursor. |
| Exact match to `pageSize` | `hasNext=false`; do not mistake an exact count for having another page. |
| `pageSize + 1` rows | Returns `pageSize` rows, `hasNext=true`, and cursor points to the **last returned row**. |
| Multiple rows sharing `created_at` | No duplicates or omissions across keyset pages thanks to `order_id` tie-breaker. |
| Keyset from the final cursor | Empty result when no rows follow. |
| `pageIndex=0` | Offset = 0, returns the first page. |
| `pageIndex < 0`, `pageSize=0`, or exceeding limit | Rejects input before running SQL. |
| `pageIndex × pageSize` overflows `long` | Caught by `Math.multiplyExact()`, never passes negative offset. |
| Row inserted at top before page 2 | Offset may duplicate; keyset with old cursor does not repeat earlier rows. |
| Row deleted before cursor/offset page | Difference between the two mechanisms is accounted for, without assuming a snapshot. |
| Modifying `created_at` or `status` | Verify business policy; keyset does not guarantee immutability by itself. |
| Tampered cursor or reused across filters | API rejects invalid token or filter/tenant mismatch. |
| Microsecond timestamps and large IDs | Cursor encode/decode preserves full precision. |
| Multi-tenant queries | Never returns rows outside the authenticated tenant scope. |
| Driver/DBMS other than PostgreSQL | Verify pagination syntax, row-value comparator, time types, and index plans. |

A helpful integration test: insert multiple orders with the **same `created_at`** and distinct IDs, traverse all keyset pages sequentially, collect every ID into a set, and compare against a verification query **in an environment with no concurrent writes**. Under concurrent writes, replace the assertion criteria with invariants that can actually be guaranteed rather than comparing against an uncoordinated snapshot.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Missing `ORDER BY`. | Page order depends on query plan, prone to duplicates or skips. | Use an explicit, unique ordering. |
| Sorting only by `created_at` when duplicates exist. | Non-deterministic order, broken cursor. | Add `order_id` as a tie-breaker. |
| Cursor contains only ID while sorting by timestamp. | Comparison does not reflect actual sort order. | Include the full sort-key pair in the cursor. |
| Using `<=` for the next cursor. | Last row of the previous page may repeat on the next page. | Use **strict** `<` comparison for DESC ordering. |
| Using the lookahead row as the cursor. | Skips the lookahead row. | Take the cursor from the last **returned** row. |
| Using `<` with ASC or mixed sort directions. | Wrong traversal order. | Design the predicate to match `ORDER BY` precisely. |
| Mixing cursors across filters/tenants. | Wrong data or authorization boundary risk. | Bind filter/tenant in token and verify authorization. |
| Base64-encoding cursor and assuming tamper protection. | Client can alter keys to jump to arbitrary positions. | Sign/validate tokens and enforce authorization in the query. |
| Deep `OFFSET` without checking query plan. | Latency scales with skipped rows. | Consider keyset and indexes when access patterns fit. |
| Computing offset with unchecked `int`. | Overflow, wrong page, or SQL error. | `long` + `Math.multiplyExact()` + input bounds. |
| Treating keyset as an immutable snapshot. | Fails to handle deletes, sort-key updates, or backfills. | Define consistency requirements explicitly. |
| Using `setFetchSize()` instead of `LIMIT`. | Query can still return huge row counts. | Limit rows in SQL; fetch size is only a transport hint. |
| Counting the entire table on every page. | Unnecessary load. | Use `hasNext` when UX does not require total counts. |

## 14. Process for choosing the right approach

1. **Define UX/API behavior.** Does the user need to jump to arbitrary page numbers, or only click "Load more"?
2. **Lock down filters and ordering.** Ensure `ORDER BY` is deterministic; add a unique key as tie-breaker.
3. **Choose the mechanism.** Offset for small tables/page jumping; keyset for sequential traversal on large, indexed datasets.
4. **Design parameterized SQL.** Bind all filters, cursor values, `LIMIT`, and `OFFSET` via `PreparedStatement`; select column/sort names only from a server-side allowlist.
5. **Bound inputs.** Set maximum `pageSize`, 0/1-based convention, overflow detection, and token size limits.
6. **Ensure correct cursor semantics.** Include all sort keys, take it from the last returned row, and preserve types and timestamp precision.
7. **Design consistency.** Decide behavior for inserts/updates/deletes; if an absolute snapshot is required, do not rely on keyset alone.
8. **Design indexes and measure.** Inspect query plans with realistic data; measure shallow/deep pages, rows examined, and DBMS load.
9. **Test across drivers.** Verify `TIMESTAMPTZ`/`OffsetDateTime`, row comparisons, offset binding, and edge cases.

## 15. Takeaways

In **JDBC**, **offset pagination** fetches rows by position via `LIMIT/OFFSET`, making page numbering and jumping easy, though it can be slow at large offsets and is prone to positional shifts under mutating data. **Keyset pagination** fetches rows based on the **sort keys of the last record from the previous page**, often fitting feeds, transaction histories, and multi-page traversal APIs. Both require deterministic `ORDER BY`, parameterized queries, bounded page sizes, and suitable indexes. Keyset requires cursors holding all keys, matching comparison directions, never taking the cursor from a lookahead row, and never treating keyset as an immutable snapshot. Choose the approach matching product requirements, verify correctness under concurrent writes, and measure execution plans on the actual driver/DBMS.
